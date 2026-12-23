import java.io.File;
import java.util.List;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;

/** Run with ROBOT on the classpath and one merged, import-free CCO ontology. */
public final class AltitudeTest {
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
        OWLClass altitude = cls("ont00002101"), relational = cls("BFO_0000145");
        OWLClass height = cls("ont00000967"), extent = cls("ont00001367"), size = cls("ont00001202");
        OWLClass independent = cls("BFO_0000004"), material = cls("BFO_0000040"), site = cls("BFO_0000029");
        OWLObjectProperty depends = DF.getOWLObjectProperty(iri("BFO_0000195"));
        for (OWLClass c : List.of(altitude, relational, height, extent, size, independent, material, site))
            check(o.getClassesInSignature().contains(c), "Missing class " + c);
        check(o.getObjectPropertiesInSignature().contains(depends), "Missing specifically depends on.");
        IRI retired = iri("ont00000787");
        check(!o.containsEntityInSignature(retired), "Retired Altitude must have no active declaration or logical uses.");
        check(o.getAnnotationAssertionAxioms(retired).contains(DF.getOWLAnnotationAssertionAxiom(
                DF.getOWLDeprecated(), retired, DF.getOWLLiteral(true))), "Missing deprecation of the old Altitude identifier.");
        check(o.getAnnotationAssertionAxioms(retired).contains(DF.getOWLAnnotationAssertionAxiom(
                DF.getRDFSSeeAlso(), retired, altitude.getIRI())), "Missing reference to the new Altitude class.");
        check(o.getAnnotationAssertionAxioms(altitude.getIRI()).stream().noneMatch(a -> a.isDeprecatedIRIAssertion()),
              "The new Altitude class must be active.");

        OWLReasoner r = factory().createReasoner(o);
        try {
            check(r.isConsistent(), "Inconsistent ontology.");
            check(r.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty(), "Unsatisfiable named class.");

            check(!r.isSatisfiable(and(altitude, not(relational))), "Altitude must be a relational quality.");
            for (OWLClass prior : List.of(height, extent, size))
                check(r.isSatisfiable(and(altitude, not(prior))), "Altitude still requires " + prior);
            check(r.isSatisfiable(and(altitude, height)), "Reclassification should preserve possible overlap with Height.");

            // Two distinct independent continuants are required. The material target need not be the subject.
            OWLClassExpression one = DF.getOWLObjectMaxCardinality(1, depends, independent);
            OWLClassExpression hasMaterial = DF.getOWLObjectSomeValuesFrom(depends, material);
            check(!r.isSatisfiable(and(altitude, one)), "Altitude must depend on two distinct independent continuants.");
            check(!r.isSatisfiable(and(altitude, not(hasMaterial))), "Altitude requires a material dependence target.");
            check(!r.isSatisfiable(and(altitude, DF.getOWLObjectAllValuesFrom(depends, site))),
                  "Sites alone cannot supply both dependence targets.");
            check(r.isSatisfiable(and(altitude, hasMaterial, DF.getOWLObjectSomeValuesFrom(depends, site),
                                      DF.getOWLObjectMaxCardinality(2, depends, independent))),
                  "One site and one material entity must be sufficient as dependence targets.");
            check(r.isSatisfiable(and(altitude, DF.getOWLObjectMinCardinality(2, depends, material),
                                      DF.getOWLObjectAllValuesFrom(depends, material))),
                  "Two material entities must be possible without a separate site.");
            check(r.isSatisfiable(and(altitude, DF.getOWLObjectMinCardinality(3, depends, independent))),
                  "A minimum of two should permit more than two.");
            System.out.println("PASS " + checks + " altitude checks.");
        } finally {
            r.dispose();
        }
    }
}
