import java.io.File;
import java.util.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;

/** Run with ROBOT's classpath on the merged, import-free candidate ontology. */
public final class GeospatialCoreTest {
    private static final String NS = "https://www.commoncoreontologies.org/";
    private static final OWLDataFactory DF = OWLManager.getOWLDataFactory();
    private static OWLReasoner reasoner;
    private static int checks;

    private static IRI iri(String id) {
        return IRI.create(id.startsWith("BFO_") ? "http://purl.obolibrary.org/obo/" + id : NS + id);
    }
    private static OWLClass cls(String id) { return DF.getOWLClass(iri(id)); }
    private static OWLObjectProperty prop(String id) { return DF.getOWLObjectProperty(iri(id)); }
    private static OWLClassExpression some(OWLObjectProperty p, OWLClassExpression c) {
        return DF.getOWLObjectSomeValuesFrom(p, c);
    }
    private static OWLClassExpression no(OWLClassExpression x) { return DF.getOWLObjectComplementOf(x); }
    private static OWLClassExpression and(OWLClassExpression... xs) { return DF.getOWLObjectIntersectionOf(xs); }
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
        ++checks;
    }
    private static void entails(OWLClassExpression x, OWLClassExpression y) {
        check(reasoner.isSatisfiable(x), "Empty premise " + x);
        check(!reasoner.isSatisfiable(and(x, no(y))), "Missing entailment " + x + " -> " + y);
    }
    private static void permits(OWLClassExpression... xs) {
        check(reasoner.isSatisfiable(and(xs)), "Unexpectedly excluded " + Arrays.toString(xs));
    }
    private static void excludes(OWLClassExpression... xs) {
        check(!reasoner.isSatisfiable(and(xs)), "Unexpectedly admitted " + Arrays.toString(xs));
    }
    private static OWLReasonerFactory factory() throws ReflectiveOperationException {
        try {
            return (OWLReasonerFactory) Class.forName("org.semanticweb.HermiT.ReasonerFactory").getDeclaredConstructor().newInstance();
        } catch (ClassNotFoundException legacy) {
            return (OWLReasonerFactory) Class.forName("org.semanticweb.HermiT.Reasoner$ReasonerFactory").getDeclaredConstructor().newInstance();
        }
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Supply one merged CCO ontology.");
        OWLOntology o = OWLManager.createOWLOntologyManager().loadOntologyFromOntologyDocument(new File(args[0]));
        check(o.getImportsDeclarations().isEmpty(), "Use a merged ontology with the full import closure.");
        OWLObjectProperty assigns = prop("ont00002091"), relative = prop("ont00002092"), bounds = prop("ont00002093");
        OWLClass surface = cls("ont00002094"), identifier = cls("ont00002095"), specification = cls("ont00002096");
        for (OWLClass x : List.of(surface, identifier, specification))
            check(o.getClassesInSignature().contains(x), "Missing class " + x);
        for (OWLObjectProperty p : List.of(assigns, relative, bounds))
            check(o.getObjectPropertiesInSignature().contains(p), "Missing property " + p);
        OWLClass site = cls("ont00000472"), line = cls("ont00000207"), government = cls("ont00001152");
        OWLClass fiatLine = cls("BFO_0000142"), region = cls("BFO_0000006"), axis = cls("ont00000161");
        OWLClass spatialReference = cls("ont00000275"), ice = cls("ont00000958"), designative = cls("ont00000686");
        OWLClass descriptive = cls("ont00000853"), prescriptive = cls("ont00000965");
        OWLObjectProperty about = prop("ont00001808"), designates = prop("ont00001916");
        OWLObjectProperty describes = prop("ont00001982"), prescribes = prop("ont00001942");
        OWLObjectProperty occupies = prop("BFO_0000210");
        reasoner = factory().createReasoner(o);
        try {
            check(reasoner.isConsistent(), "Inconsistent candidate.");
            check(reasoner.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty(), "Unsatisfiable named class.");
            entails(site, cls("BFO_0000029"));
            entails(cls("ont00000373"), cls("BFO_0000147"));
            excludes(site, region);
            entails(line, some(bounds, site));
            entails(and(fiatLine, some(bounds, site)), line);
            permits(fiatLine, some(bounds, cls("BFO_0000029")), no(line));
            OWLClass dim1 = cls("BFO_0000026");
            entails(line, some(occupies, dim1));
            entails(line, DF.getOWLObjectAllValuesFrom(occupies, dim1));
            excludes(line, some(occupies, cls("BFO_0000028")));

            OWLClass border = cls("ont00000685"), country = cls("ont00000139");
            entails(border, some(bounds, government));
            entails(and(fiatLine, some(bounds, government)), border);
            // The local and national domains are distinct by construction.
            OWLClassExpression local = and(government, no(country));
            OWLClassExpression nationalLine = and(fiatLine, some(bounds, country));
            OWLClassExpression localLine = and(fiatLine, some(bounds, local));
            OWLObjectProperty hasPart = prop("BFO_0000178");
            entails(localLine, border);
            // A shared segment bounds both domains. The whole national border need not bound the local one.
            permits(nationalLine, no(some(bounds, local)), some(hasPart, and(localLine, nationalLine)));
            // Parthood alone supplies no common time or boundary assertion for an arbitrary segment.
            permits(nationalLine, some(hasPart, and(fiatLine, no(some(bounds, country)))));

            OWLClass fiatSurface = cls("BFO_0000146");
            entails(and(fiatSurface, some(bounds, site)), surface);
            permits(fiatSurface, some(bounds, cls("BFO_0000029")), no(surface));
            entails(surface, some(bounds, site));
            entails(surface, some(occupies, cls("BFO_0000009")));
            entails(and(some(bounds, site), some(occupies, cls("BFO_0000009"))), surface);
            permits(surface, no(cls("BFO_0000146")));
            excludes(surface, fiatLine);
            excludes(surface, cls("BFO_0000147"));
            excludes(surface, some(occupies, cls("BFO_0000028")));
            excludes(cls("BFO_0000040"), some(bounds, site));
            excludes(DF.getOWLThing(), some(bounds, region));
            entails(cls("ont00001081"), some(prop("BFO_0000171"), site));
            entails(cls("ont00000188"), some(prop("ont00001855"), cls("ont00000070")));
            OWLClass material = cls("BFO_0000040"), object = cls("BFO_0000030");
            OWLObjectProperty participant = prop("BFO_0000057");
            OWLClassExpression noObject = no(some(participant, object));
            OWLClass aggregate = cls("BFO_0000027"), fiatPart = cls("BFO_0000024");
            for (String motion : List.of("ont00000368", "ont00000789")) {
                entails(cls(motion), some(participant, material));
                permits(cls(motion), some(participant, material), noObject);
                permits(cls(motion), some(participant, aggregate), noObject);
                permits(cls(motion), some(participant, fiatPart), noObject);
            }
            // Revolving, Spinning, Curvilinear and Rectilinear Motion inherit the material requirement.
            for (String motion : List.of("ont00001285", "ont00001184", "ont00000773", "ont00000384")) {
                entails(cls(motion), some(participant, material));
                permits(cls(motion), noObject);
            }
            entails(some(assigns, site), some(about, site));
            permits(some(about, site), no(some(assigns, DF.getOWLThing())));
            entails(some(relative, spatialReference), ice);
            excludes(ice, some(relative, no(spatialReference)));
            permits(some(relative, spatialReference), no(some(about, spatialReference)));
            entails(identifier, designative);
            excludes(identifier, some(designates, region));
            OWLClassExpression empty = no(some(designates, DF.getOWLThing()));
            check(reasoner.isSatisfiable(and(identifier, empty)) == reasoner.isSatisfiable(and(designative, empty)),
                "The site identifier added its own existence requirement.");
            entails(specification, ice);
            excludes(specification, axis);
            permits(specification, no(descriptive), no(prescriptive), no(designative));
            permits(specification, some(about, axis), no(descriptive), no(prescriptive));
            entails(and(specification, some(describes, axis)), descriptive);
            entails(and(specification, some(prescribes, axis)), prescriptive);
            entails(and(specification, some(designates, axis)), designative);
            boolean mixed = reasoner.isSatisfiable(and(specification, some(describes, axis), some(prescribes, axis)));
            check(mixed == reasoner.isSatisfiable(and(descriptive, prescriptive)),
                "Axis specification and general ICE rules disagree on mixed use.");
            System.out.println("PASS " + checks + " geospatial checks. Mixed axis description and prescription permitted = " + mixed);
        } finally {
            reasoner.dispose();
        }
    }
}
