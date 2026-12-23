import java.util.*;
import org.apache.jena.query.*;
import org.apache.jena.rdf.model.*;
import org.apache.jena.riot.RDFDataMgr;
import org.apache.jena.vocabulary.OWL;
import org.apache.jena.vocabulary.RDF;
import org.apache.jena.vocabulary.RDFS;

/** Run with ROBOT 1.9.5 on the classpath. All test edits are in memory. */
public class MediaContentTest {
    static final String C = "https://www.commoncoreontologies.org/";
    static final Property DEF = ResourceFactory.createProperty("http://www.w3.org/2004/02/skos/core#definition");
    static final Resource MEDIA = c(2001);
    // Independently reviewed CCO media descendants. New classes need no entry
    // to be checked by the SPARQL rule. Extend these regression cases on review.
    static final int[] REQUIRED = {
        2002,2003,2004,2005,2006,2007,2008,2009,2010,2011,2012,2013,2014,
        2037,2038,2039,2040,2041,2042,2043,2044,2045
    };

    static Resource c(int number) {
        return ResourceFactory.createResource(C + String.format(Locale.ROOT,"ont%08d",number));
    }
    static void require(boolean test, String reason) {
        if (!test) throw new AssertionError(reason);
    }
    static Set<Resource> hits(Query rule, Model model) {
        Set<Resource> results = new HashSet<>();
        try (QueryExecution qe = QueryExecutionFactory.create(rule, model)) {
            ResultSet rows = qe.execSelect();
            while (rows.hasNext()) results.add(rows.next().getResource("class"));
        }
        return results;
    }
    // Check the graph independently of the English wording or the query.
    static boolean reaches(Model g, Resource node, Resource target) {
        Set<Resource> seen = new HashSet<>();
        Deque<Resource> queue = new ArrayDeque<>();
        queue.add(node);
        while (!queue.isEmpty()) {
            Resource next = queue.removeFirst();
            if (target.equals(next)) return true;
            if (seen.add(next)) {
                for (RDFNode parent : g.listObjectsOfProperty(next, RDFS.subClassOf).toList())
                    if (parent.isURIResource()) queue.add(parent.asResource());
            }
        }
        return false;
    }
    static void sample(Model g, int id, String label, String definition) {
        g.add(c(id), RDF.type, OWL.Class);
        g.add(c(id), RDFS.label, g.createLiteral(label,"en"));
        g.add(c(id), DEF, g.createLiteral(definition,"en"));
    }
    public static void main(String[] args) {
        require(args.length == 2,"Pass a merged CCO Turtle file and the media SPARQL query.");
        Model g = RDFDataMgr.loadModel(args[0]);
        Query q = QueryFactory.read(args[1]);
        require(g.contains(MEDIA,RDF.type,OWL.Class),"Merged input lacks Media Content Entity");
        Set<Resource> baseline = hits(q,g);
        System.out.println("Baseline review findings " + baseline);
        Model slice = ModelFactory.createDefaultModel();
        for (int id : REQUIRED) {
            Resource node = c(id);
            require(g.contains(node,RDF.type,OWL.Class) && reaches(g,node,MEDIA),"Missing media path for " + node);
            require(!baseline.contains(node),"Correctly placed class flagged " + node);
            slice.add(g.listStatements(node,null,(RDFNode)null));
        }
        require(reaches(g,c(2043),c(2039)), "Report lost its path to Document Content Entity");
        slice.add(g.listStatements(MEDIA,null,(RDFNode)null));
        require(hits(q,slice).isEmpty(),"Unexpected finding in the intact media controls");
        System.out.println("PASS 22 reviewed media paths, including Report through Document Content Entity");
        for (int id : REQUIRED) {
            Model trial = ModelFactory.createDefaultModel().add(slice);
            // Remove all direct and materialized paths out of this class.
            trial.removeAll(c(id), RDFS.subClassOf, null);
            require(!reaches(trial,c(id),MEDIA),"Defect was not introduced");
            require(hits(q,trial).equals(Set.of(c(id))),"Did not isolate the broken path for " + c(id));
            trial.close();
        }
        System.out.println("PASS 22 single-class disconnections, including loss of Document Content Entity's parent");
        // A direct edge to Media is insufficient for the reviewed Report hierarchy.
        Model shortcut = ModelFactory.createDefaultModel().add(slice);
        shortcut.removeAll(c(2043), RDFS.subClassOf, null);
        shortcut.add(c(2043), RDFS.subClassOf, MEDIA);
        require(reaches(shortcut,c(2043),MEDIA) && !reaches(shortcut,c(2043),c(2039)),
                "Failed to distinguish a missing intermediate parent");
        shortcut.close();
        System.out.println("PASS direct media membership cannot replace the Report path through Document Content Entity");
        // Use a private model so these synthetic identifiers cannot enter CCO.
        Model trial = ModelFactory.createDefaultModel().add(slice);
        sample(trial,99999991,"Measurement Value Report","A Descriptive Information Content Entity that expresses a measurement value.");
        sample(trial,99999992,"Material Copy of a Report","A Material Artifact that bears a report.");
        sample(trial,99999993,"Act of Pilgrimage","An Act of Travel that has a religious purpose.");
        sample(trial,99999994,"Full Motion Video Camera","A Video Camera that records moving images.");
        sample(trial,99999995,"Quarterly Summary","A Report that summarizes a quarter.");
        sample(trial,99999996,"X","An  IMAGE   which depicts the sample.");
        sample(trial,99999997,"Other","A Document Content Entity that conveys observations.");
        sample(trial,99999998,"Measurement Value Report","A Media Content Entity that summarizes reports.");
        sample(trial,2087,"Observation","A Media Content Entity that summarizes reports.");
        require(hits(q,trial).equals(Set.of(c(99999995),c(99999996),c(99999997),c(99999998),c(2087))),
                "Names, whitespace, or identifiers determined the result");
        trial.add(c(99999995),RDFS.subClassOf,c(2043));
        trial.add(c(99999996),RDFS.subClassOf,c(2004));
        trial.add(c(99999997),RDFS.subClassOf,c(2039));
        trial.add(c(99999998),RDFS.subClassOf,MEDIA);
        trial.add(c(2087),RDFS.subClassOf,MEDIA);
        require(hits(q,trial).isEmpty(),"A restored path was not recognized");
        System.out.println("PASS nine synthetic controls and five restored paths, including identical labels and changed definitions");
        if (g.contains(c(2087),RDF.type,OWL.Class)) {
            require(!baseline.contains(c(2087)),"Unexpected finding for actual Measurement Value Report");
            System.out.println("PASS actual Measurement Value Report does not trigger the media rule");
        }
        trial.close();
        slice.close();
        g.close();
    }
}
