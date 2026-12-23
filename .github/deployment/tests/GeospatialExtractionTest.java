import java.io.File;
import java.util.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.reasoner.OWLReasonerFactory;

/** Compare three import-free CCO merges with HermiT. Run with JDK 17+ and ROBOT on the classpath. */
public final class GeospatialExtractionTest {
    private static final OWLDataFactory DF = OWLManager.getOWLDataFactory();
    private static IRI iri(int id) {
        return IRI.create(String.format(Locale.ROOT, "https://www.commoncoreontologies.org/ont%08d", id));
    }
    private static Set<OWLClass> classes(int... ids) {
        Set<OWLClass> out = new HashSet<>();
        for (int id : ids) out.add(DF.getOWLClass(iri(id)));
        return out;
    }
    private static Set<OWLNamedIndividual> individuals(int... ids) {
        Set<OWLNamedIndividual> out = new HashSet<>();
        for (int id : ids) out.add(DF.getOWLNamedIndividual(iri(id)));
        return out;
    }
    private static final Set<OWLClass> MOVED_CLASSES = classes(
        887, 934, 1164, 126, 473, 460, 46, 405, 134, 71, 718, // administrative regions
        1037, 489, 72, 400, 224,                             // settlement and land use
        218, 17, 911, 221);                                  // major, minor and semi-axes
    private static final Set<OWLNamedIndividual> MOVED_SYSTEMS =
        individuals(1648, 1398, 1660, 1581, 1582, 1630, 1584);
    private static final Set<OWLClass> RETAINED_AXES = classes(
        1035, 1106, 393,     // pitch, roll, yaw
        2102, 2103, 2104, 2105); // Coordinate System Axis, x, y, z
    private static final IRI EXTENSION = IRI.create("https://www.commoncoreontologies.org/GeospatialExtensionOntology");

    private record Link(OWLEntity subject, OWLEntity target) {}
    private record Model(Set<OWLClass> classes, Set<OWLNamedIndividual> individuals,
                         Set<OWLObjectProperty> properties, Set<OWLLogicalAxiom> axioms,
                         Set<Link> hierarchy, Set<Link> types, Set<Link> propertyLinks,
                         Set<OWLAnnotationAssertionAxiom> records) {}

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }
    private static OWLReasonerFactory factory() throws ReflectiveOperationException {
        try {
            return (OWLReasonerFactory) Class.forName("org.semanticweb.HermiT.ReasonerFactory").getDeclaredConstructor().newInstance();
        } catch (ClassNotFoundException legacy) {
            return (OWLReasonerFactory) Class.forName("org.semanticweb.HermiT.Reasoner$ReasonerFactory").getDeclaredConstructor().newInstance();
        }
    }
    // Logical axioms alone cannot detect stale text copied from an earlier core.
    private static Set<OWLAnnotationAssertionAxiom> records(OWLOntology o) {
        Set<OWLEntity> moved = new HashSet<>(MOVED_CLASSES);
        moved.addAll(MOVED_SYSTEMS);
        Set<OWLAnnotationAssertionAxiom> result = new HashSet<>();
        for (OWLEntity term : moved) result.addAll(o.getAnnotationAssertionAxioms(term.getIRI()));
        return result;
    }
    private static void compareRecords(Model before, Model reduced, Model restored) {
        require(reduced.records().isEmpty(), "Transferred annotations remain in the reduced core.");
        Set<OWLAnnotationAssertionAxiom> expected = new HashSet<>();
        Set<OWLAnnotationSubject> curated = new HashSet<>();
        for (OWLAnnotationAssertionAxiom a : before.records()) {
            if (a.getProperty().getIRI().equals(iri(1760))) {
                require(curated.add(a.getSubject()), "Duplicate source curation for " + a.getSubject());
                expected.add(DF.getOWLAnnotationAssertionAxiom(a.getProperty(), a.getSubject(), EXTENSION,
                    a.getAnnotations()));
            } else expected.add(a);
        }
        require(curated.size() == 27, "Expected one curation annotation per transferred term.");
        same("Restored term annotations", expected, restored.records());
    }
    private static Model classify(String path, String stage) throws Exception {
        OWLOntology o = OWLManager.createOWLOntologyManager().loadOntologyFromOntologyDocument(new File(path));
        require(o.getImportsDeclarations().isEmpty(), stage + " has unresolved imports. Merge the import closure first.");
        Set<OWLClass> cs = new HashSet<>(o.getClassesInSignature());
        cs.removeIf(c -> c.isOWLThing() || c.isOWLNothing());
        require(cs.containsAll(RETAINED_AXES), stage + " is missing an orientation or coordinate system axis.");
        Set<Link> hierarchy = new HashSet<>(), types = new HashSet<>(), properties = new HashSet<>();
        OWLReasoner r = factory().createReasoner(o);
        try {
            require(r.isConsistent(), stage + " is inconsistent.");
            Set<OWLClass> unsat = r.getUnsatisfiableClasses().getEntitiesMinusBottom();
            require(unsat.isEmpty(), stage + " has unsatisfiable named classes " + unsat);
            for (OWLClass c : cs) {
                Set<OWLClass> supers = new HashSet<>(r.getSuperClasses(c, false).getFlattened());
                supers.addAll(r.getEquivalentClasses(c).getEntities());
                for (OWLClass s : supers)
                    if (!s.equals(c) && !s.isOWLThing()) hierarchy.add(new Link(c, s));
            }
            for (OWLNamedIndividual i : o.getIndividualsInSignature())
                for (OWLClass t : r.getTypes(i, false).getFlattened())
                    if (!t.isOWLThing()) types.add(new Link(i, t));
            for (OWLObjectProperty p : o.getObjectPropertiesInSignature()) {
                Set<OWLObjectPropertyExpression> supers = new HashSet<>(r.getSuperObjectProperties(p, false).getFlattened());
                supers.addAll(r.getEquivalentObjectProperties(p).getEntities());
                for (OWLObjectPropertyExpression s : supers)
                    if (!s.isAnonymous() && !s.isOWLTopObjectProperty() && !s.equals(p))
                        properties.add(new Link(p, s.asOWLObjectProperty()));
            }
            System.out.printf("%s  %d classes, %d individuals, %d class links, %d types, %d property links%n",
                stage, cs.size(), o.getIndividualsInSignature().size(), hierarchy.size(), types.size(), properties.size());
            return new Model(cs, o.getIndividualsInSignature(), o.getObjectPropertiesInSignature(),
                o.getLogicalAxioms(), hierarchy, types, properties, records(o));
        } finally {
            r.dispose();
        }
    }
    private static <T> void same(String label, Set<T> expected, Set<T> actual) {
        for (T x : expected) if (!actual.contains(x)) throw new AssertionError(label + " missing " + x);
        for (T x : actual) if (!expected.contains(x)) throw new AssertionError(label + " unexpected " + x);
    }
    private static void compare(Model before, Model after, Set<OWLEntity> moved, String stage) {
        Set<OWLClass> classes = new HashSet<>(before.classes());
        Set<OWLNamedIndividual> individuals = new HashSet<>(before.individuals());
        classes.removeAll(moved);
        individuals.removeAll(moved);
        same(stage + " classes", classes, after.classes());
        same(stage + " individuals", individuals, after.individuals());
        same(stage + " properties", before.properties(), after.properties());
        Set<OWLLogicalAxiom> axioms = new HashSet<>(before.axioms());
        axioms.removeIf(a -> !Collections.disjoint(a.getSignature(), moved));
        same(stage + " asserted logical axioms", axioms, after.axioms());
        Set<Link> hierarchy = new HashSet<>(before.hierarchy()), types = new HashSet<>(before.types());
        hierarchy.removeIf(l -> moved.contains(l.subject()) || moved.contains(l.target()));
        types.removeIf(l -> moved.contains(l.subject()) || moved.contains(l.target()));
        same(stage + " class hierarchy", hierarchy, after.hierarchy());
        same(stage + " individual types", types, after.types());
        same(stage + " object property hierarchy", before.propertyLinks(), after.propertyLinks());
    }
    public static void main(String[] args) throws Exception {
        if (args.length != 3) throw new IllegalArgumentException("Supply original.owl reduced.owl restored.owl");
        Model before = classify(args[0], "Original");
        require(MOVED_CLASSES.size() == 20 && before.classes().containsAll(MOVED_CLASSES),
            "Expected all 20 transferred classes in the original.");
        require(MOVED_SYSTEMS.size() == 7 && before.individuals().containsAll(MOVED_SYSTEMS),
            "Expected all seven named spatial reference individuals in the original.");
        Set<OWLEntity> moved = new HashSet<>(MOVED_CLASSES);
        moved.addAll(MOVED_SYSTEMS);
        Model reduced = classify(args[1], "Reduced");
        Model restored = classify(args[2], "Restored");
        compare(before, reduced, moved, "Reduced");
        compare(before, restored, Set.of(), "Restored");
        compareRecords(before, reduced, restored);
        System.out.println("PASS 27-term geospatial extraction.");
    }
}
