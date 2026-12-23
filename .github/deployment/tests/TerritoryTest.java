import java.io.File;
import java.util.List;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;

/** Run with ROBOT on the classpath and one merged, import-free CCO ontology. */
public final class TerritoryTest {
    private static final OWLDataFactory DF = OWLManager.getOWLDataFactory();
    private static int checks;

    private static IRI iri(String name) {
        String ns = name.startsWith("BFO_") ? "http://purl.obolibrary.org/obo/" : "https://www.commoncoreontologies.org/";
        return IRI.create(ns + name);
    }
    private static OWLClass cls(String name) { return DF.getOWLClass(iri(name)); }
    private static OWLClassExpression and(OWLClassExpression... xs) { return DF.getOWLObjectIntersectionOf(xs); }
    private static OWLClassExpression not(OWLClassExpression x) { return DF.getOWLObjectComplementOf(x); }
    private static void check(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
        ++checks;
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
        check(o.getImportsDeclarations().isEmpty(), "Merge the complete import closure first.");
        OWLClass portion = cls("ont00001341"), territory = cls("ont00000662"), countryTerritory = cls("ont00000631");
        OWLClass domain = cls("ont00001152"), countryDomain = cls("ont00000139");
        OWLObjectProperty located = DF.getOWLObjectProperty(iri("BFO_0000171"));
        for (OWLClass c : List.of(portion, territory, countryTerritory, domain, countryDomain))
            check(o.getClassesInSignature().contains(c), "Missing class " + c);
        check(o.getObjectPropertiesInSignature().contains(located), "Missing located in.");
        OWLClassExpression inDomain = DF.getOWLObjectSomeValuesFrom(located, domain);
        OWLClassExpression inCountry = DF.getOWLObjectSomeValuesFrom(located, countryDomain);
        OWLReasoner r = factory().createReasoner(o);
        try {
            check(r.isConsistent(), "Inconsistent ontology.");
            check(r.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty(), "Unsatisfiable named class.");

            check(!r.isSatisfiable(and(countryDomain, not(domain))),
                  "A Domain of a Country must be a Government Domain.");

            // The inverse implications would classify a parcel of air or a municipality's territory as a whole territory.
            check(r.isSatisfiable(and(portion, inDomain, not(territory))),
                  "A portion located in a government domain need not constitute its material territory.");
            check(r.isSatisfiable(and(portion, inCountry, not(territory), not(countryTerritory))),
                  "A parcel in a country can fall outside both territory classes.");
            check(r.isSatisfiable(and(territory, inCountry, not(countryTerritory))),
                  "A local government's territory within a country need not be a country's territory.");

            // Positive classifications must still be possible and must entail the retained restrictions.
            check(r.isSatisfiable(and(countryTerritory, portion, inCountry)), "Country territory must remain possible.");
            check(!r.isSatisfiable(and(countryTerritory, not(territory))), "Lost government territory parent.");
            check(!r.isSatisfiable(and(territory, not(portion))), "Lost portion of geosphere parent.");
            check(!r.isSatisfiable(and(territory, not(inDomain))), "Missing government domain location.");
            check(!r.isSatisfiable(and(countryTerritory, not(inCountry))), "Missing country domain location.");
            System.out.println("PASS " + checks + " territory checks.");
        } finally {
            r.dispose();
        }
    }
}
