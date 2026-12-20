import java.io.File;
import java.util.*;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.reasoner.OWLReasoner;

/** Run on a merged, import-free CCO file using the OWLAPI and HermiT in ROBOT. */
public final class IceAboutnessTest {
    private static final OWLDataFactory df = OWLManager.getOWLDataFactory();
    private static final OWLClass ICE = cco(958), GDC = bfo(31), ARTIFACT = cco(995), PROCESS = bfo(15);
    private static final OWLObjectProperty ABOUT = prop(1808), PRESCRIBES = prop(1942);
    private static final OWLObjectProperty HAS_PART = bfoProp(178), PART_OF = bfoProp(176);
    private static final List<String> failures = new ArrayList<>();
    private static OWLReasoner reasoner;

    private static IRI iri(int n) {
        return IRI.create(String.format(Locale.ROOT, "https://www.commoncoreontologies.org/ont%08d", n));
    }
    private static IRI bfoIri(int n) {
        return IRI.create(String.format(Locale.ROOT, "http://purl.obolibrary.org/obo/BFO_%07d", n));
    }
    private static OWLClass cco(int n) { return df.getOWLClass(iri(n)); }
    private static OWLClass bfo(int n) { return df.getOWLClass(bfoIri(n)); }
    private static OWLObjectProperty prop(int n) { return df.getOWLObjectProperty(iri(n)); }
    private static OWLObjectProperty bfoProp(int n) { return df.getOWLObjectProperty(bfoIri(n)); }
    private static OWLClassExpression some(OWLObjectProperty p, OWLClassExpression c) {
        return df.getOWLObjectSomeValuesFrom(p, c);
    }
    private static OWLClassExpression only(OWLObjectProperty p, OWLClassExpression c) {
        return df.getOWLObjectAllValuesFrom(p, c);
    }
    private static OWLClassExpression and(OWLClassExpression... xs) {
        return df.getOWLObjectIntersectionOf(xs);
    }
    private static void check(boolean ok, String message) {
        if (!ok) failures.add(message);
    }
    private static void entails(OWLClassExpression lhs, OWLClassExpression rhs) {
        OWLAxiom axiom = df.getOWLSubClassOfAxiom(lhs, rhs);
        check(reasoner.isEntailed(axiom), "Missing entailment " + axiom);
    }

    // Former sufficient directions from CCO develop a38b4e2. Every premise must remain possible.
    private static void direction(OWLClass result, OWLClassExpression premise) {
        check(reasoner.isSatisfiable(premise), "Impossible premise for " + result);
        entails(premise, result);
    }
    private static void checkClassifications() {
        OWLClass entity = bfo(1), regulation = cco(1324), measurement = cco(1163);
        OWLObjectProperty designates = prop(1916);
        direction(ICE, and(GDC, some(ABOUT, entity)));
        direction(cco(686), and(ICE, some(designates, entity)));
        direction(cco(853), and(ICE, some(prop(1982), entity)));
        direction(cco(965), and(ICE, some(PRESCRIBES, entity)));
        direction(cco(1069), and(ICE, some(prop(1938), entity)));

        direction(cco(292), and(cco(686), some(designates, ARTIFACT)));
        direction(cco(1103), and(cco(686), some(designates, cco(1045))));
        direction(cco(390), and(cco(686), some(designates, bfo(6))));
        direction(cco(399), and(cco(686), some(designates, bfo(8))));
        direction(cco(73), and(cco(399), some(designates, bfo(38))));
        direction(cco(540), and(cco(399), some(designates, bfo(203))));
        direction(cco(529), and(cco(73), some(designates, cco(800))));
        direction(cco(827), and(cco(540), some(designates, cco(223))));

        direction(cco(553), and(regulation, some(prop(1800), PROCESS)));
        direction(cco(751), and(regulation, some(prop(1910), PROCESS)));
        direction(cco(1224), and(regulation, some(prop(1974), PROCESS)));
        direction(cco(575), and(cco(965), some(PRESCRIBES, bfo(19))));
        direction(cco(118), and(some(PART_OF, cco(1045)), some(PRESCRIBES, cco(323))));
        check(reasoner.isSatisfiable(and(some(PRESCRIBES, cco(323)), df.getOWLObjectComplementOf(cco(118)))),
              "Prescribing an Artifact Function alone must not imply Artifact Function Specification");

        direction(measurement, and(cco(853), some(prop(1966), entity)));
        direction(cco(293), and(measurement, some(prop(1868), entity)));
        direction(cco(1010), and(measurement, some(prop(1811), entity)));
        direction(cco(1022), and(measurement, some(prop(1983), entity)));
        direction(cco(1364), and(measurement, some(prop(1877), entity)));
    }

    private static void checkHierarchy() {
        OWLClassExpression zero = only(ABOUT, df.getOWLNothing());
        check(reasoner.isSatisfiable(and(ICE, zero)),
              "Information Content Entity must permit instances without individual aboutness targets");
        entails(ICE, GDC);
        entails(some(ABOUT, df.getOWLThing()), ICE);
        entails(df.getOWLThing(), only(ABOUT, bfo(1)));
        check(reasoner.isSatisfiable(and(GDC, df.getOWLObjectComplementOf(ICE), zero)),
              "A GDC without targets must be possible outside ICE");
        entails(cco(626), cco(853));  // Predictive ICE remains descriptive.
        entails(cco(319), cco(965));  // Artifact Design remains prescriptive.
        // Preserve the five structural existentials independently of aboutness.
        entails(cco(974), some(HAS_PART, cco(476)));
        entails(cco(833), some(HAS_PART, cco(589)));
        entails(cco(833), some(HAS_PART, cco(749)));
        entails(cco(118), some(PART_OF, cco(1045)));
        entails(cco(2038), some(PART_OF, cco(2039)));

        Set<OWLClass> family = new HashSet<>(reasoner.getSubClasses(ICE, false).getFlattened());
        family.addAll(reasoner.getEquivalentClasses(ICE).getEntities());
        family.add(ICE);
        family.remove(df.getOWLNothing());
        int permittingZeroTargets = 0;
        Set<String> requiringTargets = new TreeSet<>();
        for (OWLClass type : family) {
            if (reasoner.isSatisfiable(and(type, zero))) {
                permittingZeroTargets++;
            } else {
                requiringTargets.add(type.getIRI().toString());
            }
        }
        System.out.printf("Named ICE classes (including ICE): %d%n", family.size());
        System.out.printf("ICE classes permitting zero aboutness targets: %d%n", permittingZeroTargets);
        System.out.printf("ICE classes requiring one or more aboutness targets: %d%n", requiringTargets.size());
        System.out.println("IRIs requiring targets: "
                + (requiringTargets.isEmpty() ? "(none)" : String.join(", ", requiringTargets)));
    }

    private static void checkSpecificTargets() {
        // Test each restriction that narrows the property range. An empty
        // target set alone would pass every universal, so also test a link.
        OWLObjectProperty designates = prop(1916);
        int[][] identifiers = {
            {73,-38}, {292,995}, {390,-6}, {399,-8}, {529,800},
            {540,-203}, {749,498}, {827,223}, {833,359}, {1103,1045}
        };
        for (int[] pair : identifiers) {
            OWLClass target = pair[1] < 0 ? bfo(-pair[1]) : cco(pair[1]);
            entails(cco(pair[0]), only(designates, target));
            check(reasoner.isSatisfiable(and(cco(pair[0]), some(designates, target))),
                  "No permitted designation for " + cco(pair[0]));
        }
        entails(cco(118), only(PRESCRIBES, cco(323)));
        entails(cco(575), only(PRESCRIBES, bfo(19)));
        check(!reasoner.isSatisfiable(and(some(designates, ARTIFACT), some(designates, cco(800)))),
              "A single designator must not designate both a Material Artifact and a Day");
    }

    private static void checkDesign() {
        OWLClass design = cco(319);
        OWLClassExpression engine = some(HAS_PART, cco(210));
        OWLClassExpression vehicle = and(cco(618), engine);
        OWLClassExpression civicDesign = and(design, only(PRESCRIBES, df.getOWLObjectUnionOf(vehicle, PROCESS)));
        entails(design, only(PRESCRIBES, df.getOWLObjectUnionOf(ARTIFACT, PROCESS)));
        check(reasoner.isSatisfiable(and(civicDesign, only(PRESCRIBES, df.getOWLNothing()))),
              "A design may prescribe no vehicle or process");
        check(reasoner.isSatisfiable(and(civicDesign, some(PRESCRIBES, ARTIFACT), some(PRESCRIBES, PROCESS))),
              "One design may prescribe both a material artifact and a process");
        check(reasoner.isSatisfiable(and(civicDesign, some(PRESCRIBES, PROCESS),
                                      only(PRESCRIBES, PROCESS))),
              "A process link may occur without a product link");
        check(reasoner.isSatisfiable(and(civicDesign, some(PRESCRIBES, ARTIFACT),
                                      only(PRESCRIBES, ARTIFACT))),
              "A product link may occur without a process link");
        check(!reasoner.isSatisfiable(and(design, only(PRESCRIBES, vehicle), some(PRESCRIBES, PROCESS))),
              "A local vehicle-only condition still excludes process targets");
        // A counterexample to the conditional must be impossible for prescribes and possible for represents.
        OWLClassExpression missingEngine = and(ARTIFACT, df.getOWLObjectComplementOf(engine));
        check(reasoner.isSatisfiable(and(civicDesign, some(prop(1938), missingEngine),
                                      only(PRESCRIBES, df.getOWLNothing()))),
              "Representation alone must allow an engine-free artifact without any prescription");
        check(!reasoner.isSatisfiable(and(civicDesign, some(PRESCRIBES, and(ARTIFACT, df.getOWLObjectComplementOf(vehicle))))),
              "Every prescribed artifact in the example must be a Ground Vehicle with an Engine");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 1) throw new IllegalArgumentException("Expected a merged CCO Turtle file");
        OWLOntology o = OWLManager.createOWLOntologyManager().loadOntologyFromOntologyDocument(new File(args[0]));
        if (!o.getImportsDeclarations().isEmpty()) throw new IllegalArgumentException("Use the import-free merged file");
        reasoner = new ReasonerFactory().createReasoner(o);
        try {
            if (!reasoner.isConsistent()) throw new AssertionError("Inconsistent ontology");
            Set<OWLClass> unsat = reasoner.getUnsatisfiableClasses().getEntitiesMinusBottom();
            if (!unsat.isEmpty()) throw new AssertionError("Unsatisfiable named classes " + unsat);
            checkHierarchy();
            checkClassifications();
            checkSpecificTargets();
            checkDesign();
            if (!failures.isEmpty()) throw new AssertionError(String.join("\n", failures));
            System.out.println("PASS: ICE hierarchy, structural requirements, 23 positive classifications and design cases");
        } finally {
            reasoner.dispose();
        }
    }
}
