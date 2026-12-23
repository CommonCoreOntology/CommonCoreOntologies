// JDK 17+, ROBOT 1.9.5. Use three import-collapsed ROBOT merges in the same format.
// java -Xmx3g -cp "$ROBOT_JAR" SpatialRelationsExtractionTest.java before.owl core.owl restored.owl
import java.io.File;
import java.util.*;
import java.util.stream.Collectors;
import org.semanticweb.HermiT.Configuration;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.reasoner.OWLReasoner;

public final class SpatialRelationsExtractionTest {
    private static final String CCO = "https://www.commoncoreontologies.org/";
    private static final String BFO = "http://purl.obolibrary.org/obo/BFO_";
    private static final OWLDataFactory D = OWLManager.getOWLDataFactory();
    private static IRI id(int n) { return IRI.create(CCO + String.format(Locale.ROOT, "ont%08d", n)); }
    private static OWLObjectProperty prop(int n) { return D.getOWLObjectProperty(id(n)); }
    private static final OWLAnnotationProperty OWNER = D.getOWLAnnotationProperty(id(1760));
    private static final Set<OWLObjectProperty> MOVED = Set.of(
        prop(1791), prop(1796), prop(1797), prop(1827), prop(1838), prop(1909), prop(1931), prop(1989));
    private static final OWLObjectProperty CONNECTED = prop(1810), PART = prop(1944), HAS_PART = prop(1855);

    private static void check(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static OWLOntology load(String file) throws Exception {
        var m = OWLManager.createOWLOntologyManager();
        m.getIRIMappers().clear();
        m.getIRIMappers().add(i -> { throw new IllegalArgumentException("Unresolved import " + i); });
        var o = m.loadOntologyFromOntologyDocument(new File(file));
        check(o.getImportsDeclarations().isEmpty(), "Collapse the import closure of " + file);
        return o;
    }

    private static <T> void same(String label, Set<T> expected, Set<T> actual) {
        if (expected.equals(actual)) return;
        var missing = new HashSet<>(expected);
        missing.removeAll(actual);
        var added = new HashSet<>(actual);
        added.removeAll(expected);
        throw new AssertionError(label + " missing " + missing.stream().limit(3).toList()
            + " added " + added.stream().limit(3).toList());
    }

    // Every removed logical axiom must hold when all eight fresh relations are empty.
    // Construct the precise expected set to reject even an extra restriction or chain.
    private static Set<OWLAxiom> spatialAxioms() {
        var axioms = new HashSet<OWLAxiom>();
        var immaterial = D.getOWLClass(IRI.create(BFO + "0000141"));
        for (var p : MOVED) {
            axioms.add(D.getOWLObjectPropertyDomainAxiom(p, immaterial));
            axioms.add(D.getOWLObjectPropertyRangeAxiom(p, immaterial));
        }
        for (var p : List.of(prop(1791), prop(1797), prop(1931)))
            axioms.add(D.getOWLSubObjectPropertyOfAxiom(p, CONNECTED));
        for (var pair : List.of(List.of(prop(1796), prop(1909)), List.of(prop(1827), prop(1989)))) {
            axioms.add(D.getOWLSubObjectPropertyOfAxiom(pair.get(0), PART));
            axioms.add(D.getOWLSubObjectPropertyOfAxiom(pair.get(1), HAS_PART));
            axioms.add(D.getOWLInverseObjectPropertiesAxiom(pair.get(0), pair.get(1)));
        }
        return axioms;
    }

    private static void compareAxioms(OWLOntology before, OWLOntology core, OWLOntology restored) {
        var retained = new HashSet<>(before.getAxioms());
        var reassembled = new HashSet<>(retained);
        var moved = new HashSet<OWLAxiom>();
        for (var a : before.getLogicalAxioms()) {
            if (Collections.disjoint(a.getObjectPropertiesInSignature(), MOVED)) continue;
            moved.add(a.getAxiomWithoutAnnotations());
            retained.remove(a);
        }
        same("Spatial axioms", spatialAxioms(), moved);
        for (var p : MOVED) {
            check(retained.remove(D.getOWLDeclarationAxiom(p)), "Missing declaration " + p);
            var annotations = before.getAnnotationAssertionAxioms(p.getIRI());
            retained.removeAll(annotations);
            var owners = annotations.stream().filter(a -> a.getProperty().equals(OWNER)).toList();
            check(owners.size() == 1 && owners.get(0).getValue().equals(IRI.create(CCO + "GeospatialOntology")),
                "Unexpected original curator for " + p);
            var old = owners.get(0);
            reassembled.remove(old);
            reassembled.add(D.getOWLAnnotationAssertionAxiom(OWNER, p.getIRI(),
                IRI.create(CCO + "SpatialRelationsOntology"), old.getAnnotations()));
            check(!core.containsEntityInSignature(p.getIRI()), "Core still references " + p);
        }
        // OWLAPI axiom sets include declarations, axiom annotations and term annotations.
        // The three root ontology headers are intentionally different.
        same("Reduced core", retained, core.getAxioms());
        same("Restored closure", reassembled, restored.getAxioms());
    }

    private static Map<String, Long> findings(OWLOntology o) {
        return new OWL2DLProfile().checkOntology(o).getViolations().stream().collect(
            Collectors.groupingBy(v -> v.getClass().getSimpleName() + " " + v.getAxiom(), Collectors.counting()));
    }

    private static void checkCommitment(OWLReasoner r, OWLSubClassOfAxiom ax) {
        var some = (OWLObjectSomeValuesFrom) ax.getSuperClass();
        boolean part = some.getProperty().equals(PART);
        var inverse = (part ? HAS_PART : PART).getInverseProperty();
        var bfo = D.getOWLObjectProperty(IRI.create(BFO + (part ? "0000176" : "0000178")));
        for (var p : List.of(some.getProperty(), inverse, bfo, CONNECTED, CONNECTED.getInverseProperty())) {
            var consequence = D.getOWLSubClassOfAxiom(ax.getSubClass(), D.getOWLObjectSomeValuesFrom(p, some.getFiller()));
            check(r.isEntailed(consequence), "Lost path or track commitment " + consequence);
        }
    }

    private static Set<OWLAxiom> classify(String name, OWLOntology o, List<OWLSubClassOfAxiom> commitments,
                                          Map<String, Long> baseline) {
        var findings = findings(o);
        findings.forEach((k, n) -> check(n <= baseline.getOrDefault(k, 0L), name + " new OWL 2 DL finding " + k));
        var config = new Configuration();
        config.ignoreUnsupportedDatatypes = false;
        var r = new ReasonerFactory().createReasoner(o, config);
        try {
            check(r.isConsistent(), name + " inconsistent");
            var empty = r.getUnsatisfiableClasses().getEntitiesMinusBottom();
            check(empty.isEmpty(), name + " unsatisfiable " + empty);
            for (var ax : commitments) checkCommitment(r, ax);
            var h = new HashSet<OWLAxiom>();
            for (var x : o.getClassesInSignature()) {
                for (var y : r.getSuperClasses(x, false).getFlattened()) h.add(D.getOWLSubClassOfAxiom(x, y));
                for (var y : r.getEquivalentClasses(x).getEntities())
                    if (!x.equals(y)) h.add(D.getOWLEquivalentClassesAxiom(x, y));
            }
            for (var x : o.getObjectPropertiesInSignature()) {
                for (var y : r.getSuperObjectProperties(x, false).getFlattened())
                    h.add(D.getOWLSubObjectPropertyOfAxiom(x, y));
                for (var y : r.getEquivalentObjectProperties(x).getEntities())
                    if (!x.equals(y)) h.add(D.getOWLEquivalentObjectPropertiesAxiom(x, y));
            }
            for (var x : o.getDataPropertiesInSignature()) {
                for (var y : r.getSuperDataProperties(x, false).getFlattened())
                    h.add(D.getOWLSubDataPropertyOfAxiom(x, y));
                for (var y : r.getEquivalentDataProperties(x).getEntities())
                    if (!x.equals(y)) h.add(D.getOWLEquivalentDataPropertiesAxiom(x, y));
            }
            System.out.printf("%s consistent, 0 unsatisfiable, %d OWL 2 DL findings, %d logical axioms%n",
                name, findings.values().stream().mapToLong(Long::longValue).sum(), o.getLogicalAxiomCount());
            return h;
        } finally {
            r.dispose();
        }
    }

    public static void main(String[] args) throws Exception {
        check(args.length == 3, "Expected before.owl core.owl restored.owl");
        var before = load(args[0]);
        var core = load(args[1]);
        var restored = load(args[2]);
        compareAxioms(before, core, restored);
        // Ground Track gains its restriction in the geospatial revision. Follow the actual PR base.
        var commitments = before.getAxioms(AxiomType.SUBCLASS_OF).stream()
            .filter(a -> a.getSuperClass() instanceof OWLObjectSomeValuesFrom s
                && (s.getProperty().equals(PART) || s.getProperty().equals(HAS_PART))).toList();
        for (int n : List.of(68, 122, 170, 205, 904))
            check(commitments.stream().anyMatch(a -> a.getSubClass().equals(D.getOWLClass(id(n)))),
                "Missing original path or track restriction on " + id(n));
        var warnings = findings(before);
        var original = classify("Before", before, commitments, warnings);
        var reduced = classify("Core", core, commitments, warnings);
        same("Restored hierarchy", original, classify("Restored", restored, commitments, warnings));
        original.removeIf(a -> !Collections.disjoint(a.getObjectPropertiesInSignature(), MOVED));
        same("Retained hierarchy", original, reduced);
        System.out.printf("PASS 8 properties moved, 25 logical axioms isolated, %d restrictions preserved, "
            + "restored axioms and term annotations verified%n", commitments.size());
    }
}
