import java.io.File;
import java.util.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;

/**
 * Run on a merged, import-free candidate with ROBOT on the classpath.
 * Use --require-983 before merging. The standalone run can diagnose the two
 * legacy property chains, but cannot certify integration while they remain.
 */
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
    private static boolean chain(OWLOntology o, String first, String second, String result) {
        for (OWLSubPropertyChainOfAxiom ax : o.getAxioms(AxiomType.SUB_PROPERTY_CHAIN_OF)) {
            if (ax.getSuperProperty().equals(prop(result))
                    && ax.getPropertyChain().equals(List.of(prop(first), prop(second)))) return true;
        }
        return false;
    }
    private static void retirement(OWLOntology o, OWLClass old, OWLClass replacement) {
        IRI id = old.getIRI();
        Set<OWLAnnotationAssertionAxiom> notes = o.getAnnotationAssertionAxioms(id);
        check(!o.containsEntityInSignature(id), "Retired axis has an active declaration or logical use: " + id);
        check(notes.contains(DF.getOWLAnnotationAssertionAxiom(DF.getOWLDeprecated(), id, DF.getOWLLiteral(true))),
              "Missing owl:deprecated true on " + id);
        check(notes.contains(DF.getOWLAnnotationAssertionAxiom(DF.getRDFSSeeAlso(), id, replacement.getIRI())),
              "Missing successor link from " + id + " to " + replacement);
        check(notes.stream().anyMatch(a -> a.getProperty().getIRI().equals(
                IRI.create("http://www.w3.org/2004/02/skos/core#changeNote"))
                && a.getValue() instanceof OWLLiteral text && !text.getLiteral().isBlank()),
              "Missing skos:changeNote on " + id);
        check(o.getAnnotationAssertionAxioms(replacement.getIRI()).stream().noneMatch(a -> a.isDeprecatedIRIAssertion()),
              "The new coordinate axis class must be active: " + replacement);
    }
    // Test only the legacy axis hierarchy and two representative uses.
    // Keep this separate from the candidate so no 2.2 axioms enter the release.
    private static void legacyAxes(OWLOntology o, List<OWLClass> retired) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        OWLOntology mixed = manager.createOntology(o.getAxioms());
        OWLClass previous = retired.get(0);
        manager.addAxiom(mixed, DF.getOWLSubClassOfAxiom(previous, cls("BFO_0000026")));
        for (OWLClass a : retired.subList(1, retired.size()))
            manager.addAxiom(mixed, DF.getOWLSubClassOfAxiom(a, previous));
        OWLNamedIndividual ecef = DF.getOWLNamedIndividual(iri("ont00001648"));
        OWLNamedIndividual line = DF.getOWLNamedIndividual(IRI.create("urn:cco:test:legacyAxis"));
        OWLNamedIndividual name = DF.getOWLNamedIndividual(IRI.create("urn:cco:test:legacyIdentifier"));
        manager.addAxiom(mixed, DF.getOWLClassAssertionAxiom(cls("ont00001351"), ecef));
        manager.addAxiom(mixed, DF.getOWLClassAssertionAxiom(retired.get(1), line));
        manager.addAxiom(mixed, DF.getOWLClassAssertionAxiom(cls("ont00000390"), name));
        manager.addAxiom(mixed, DF.getOWLObjectPropertyAssertionAxiom(prop("ont00001916"), name, line));
        OWLReasoner r = factory().createReasoner(mixed);
        try {
            check(r.isConsistent(), "Legacy spatial-axis assertions conflict with the revised coordinate system.");
            check(r.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty(),
                  "Combining the 2.2 spatial-axis hierarchy with the candidate makes a named class unsatisfiable.");
        } finally {
            r.dispose();
        }
    }
    public static void main(String[] args) throws Exception {
        List<String> paths = new ArrayList<>(Arrays.asList(args));
        boolean require983 = paths.remove("--require-983");
        if (paths.size() != 1 || paths.get(0).startsWith("--"))
            throw new IllegalArgumentException("Usage: GeospatialCoreTest.java <merged.owl> [--require-983]");
        OWLOntology o = OWLManager.createOWLOntologyManager().loadOntologyFromOntologyDocument(new File(paths.get(0)));
        check(o.getImportsDeclarations().isEmpty(), "Use a merged ontology with the full import closure.");
        OWLObjectProperty assigns = prop("ont00002091"), relative = prop("ont00002092"), bounds = prop("ont00002093");
        OWLClass surface = cls("ont00002094"), identifier = cls("ont00002095");
        OWLClass axis = cls("ont00002102"), xAxis = cls("ont00002103"), yAxis = cls("ont00002104"), zAxis = cls("ont00002105");
        List<OWLClass> retired = List.of(cls("ont00000161"), cls("ont00000365"), cls("ont00000801"), cls("ont00000163"));
        List<OWLClass> successors = List.of(axis, xAxis, yAxis, zAxis);
        for (int i = 0; i < retired.size(); ++i) retirement(o, retired.get(i), successors.get(i));
        OWLClass performance = cls("ont00000127");
        check(!o.containsEntityInSignature(iri("ont00002096")), "Retired Axis Specification remains in use.");
        for (OWLClass x : List.of(surface, identifier, performance, axis, xAxis, yAxis, zAxis))
            check(o.getClassesInSignature().contains(x), "Missing class " + x);
        OWLObjectProperty partOf = prop("BFO_0000176"), designatedBy = prop("ont00001879");
        for (OWLObjectProperty p : List.of(assigns, relative, bounds, partOf, designatedBy,
                prop("ont00001980"), prop("ont00001884")))
            check(o.getObjectPropertiesInSignature().contains(p), "Missing property " + p);
        OWLClass site = cls("ont00000472"), line = cls("ont00000207"), government = cls("ont00001152");
        OWLClass fiatLine = cls("BFO_0000142"), region = cls("BFO_0000006");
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

            // Either chain can classify a system containing a descriptive axis
            // as a Performance Specification. Both must be absent for #983.
            boolean forward = chain(o, "BFO_0000178", "ont00001982", "ont00001980");
            boolean inverse = chain(o, "ont00001917", "BFO_0000176", "ont00001884");
            check(forward == inverse, "Partial #983 correction. Remove both condition chains.");
            check(!require983 || !forward, "BLOCKED on #983. Remove both condition chains before merging.");

            entails(spatialReference, some(hasPart, axis));
            permits(and(ice, some(partOf, spatialReference)), no(axis));
            permits(axis, some(about, region), no(descriptive), no(prescriptive), no(designative));
            permits(axis, some(designatedBy, designative), no(xAxis), no(yAxis), no(zAxis));
            boolean mixedICE = reasoner.isSatisfiable(and(descriptive, prescriptive));
            boolean mixedAxis = reasoner.isSatisfiable(and(axis, some(describes, region), some(prescribes, region)));
            check(mixedAxis == mixedICE, "Axis and general ICE rules disagree on mixed use (#956).");

            for (OWLClass a : List.of(axis, xAxis, yAxis, zAxis)) {
                entails(a, ice);
                entails(a, some(partOf, spatialReference));
                excludes(a, region);
                permits(a, no(descriptive), no(prescriptive), no(designative));
                entails(and(a, some(prescribes, region)), prescriptive);
                if (!a.equals(axis)) {
                    entails(a, axis);
                    entails(a, some(designatedBy, designative));
                    for (OWLClass other : List.of(xAxis, yAxis, zAxis))
                        if (!a.equals(other)) permits(a, no(other));
                }
                OWLClassExpression describing = and(a, some(describes, region));
                OWLClassExpression system = and(spatialReference, some(hasPart, describing));
                if (forward) {
                    // With #956 the contradiction disappears, but the spurious
                    // Performance Specification inference still needs #983.
                    excludes(system, no(performance));
                    if (mixedICE) entails(system, performance);
                    else excludes(describing);
                } else {
                    entails(describing, descriptive);
                    permits(system, no(performance));
                }
            }
            legacyAxes(o, retired);
            if (forward)
                System.out.println("BLOCKED on #983. " + checks + " standalone geospatial checks passed. "
                    + "Both legacy condition chains remain.");
            else
                System.out.println("PASS " + checks + " geospatial checks. #983 chain removal verified. "
                    + "Mixed axis description and prescription permitted = " + mixedAxis);
        } finally {
            reasoner.dispose();
        }
    }
}
