import java.io.File;
import java.util.*;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.io.FileDocumentSource;
import org.semanticweb.owlapi.model.*;

/** Compare only the source axioms. Import closures and reasoning are checked separately. */
public final class MeasurementCatalogParityTest {
    private static final String CCO = "https://www.commoncoreontologies.org/";
    private static final IRI UNITS = IRI.create(CCO + "UnitsOfMeasureOntology");
    private static final IRI CATALOG = IRI.create(CCO + "MeasurementUnitCatalogOntology");
    private static final IRI INFORMATION = IRI.create(CCO + "InformationEntityOntology");
    private static final IRI BFO = IRI.create("http://purl.obolibrary.org/obo/bfo/2020/bfo-core.ttl");
    private static final IRI CURATOR = IRI.create(CCO + "ont00001760");
    private static final OWLDataFactory DF = OWLManager.getOWLDataFactory();

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static OWLOntology read(String filename, IRI expected) throws Exception {
        OWLOntologyManager manager = OWLManager.createOWLOntologyManager();
        manager.getIRIMappers().clear();
        manager.getIRIMappers().add(id -> { throw new AssertionError("Unmapped import " + id); });
        OWLOntologyLoaderConfiguration cfg = new OWLOntologyLoaderConfiguration();
        for (IRI iri : List.of(UNITS, INFORMATION, BFO)) cfg = cfg.addIgnoredImport(iri);
        OWLOntology o = manager.loadOntologyFromOntologyDocument(new FileDocumentSource(new File(filename)), cfg);
        require(expected.equals(o.getOntologyID().getOntologyIRI().get()), "Wrong ontology IRI in " + filename);
        return o;
    }

    private static Set<IRI> owned(OWLOntology file, int expected) {
        IRI iri = file.getOntologyID().getOntologyIRI().get();
        Set<IRI> result = new HashSet<>();
        for (OWLAnnotationAssertionAxiom a : file.getAxioms(AxiomType.ANNOTATION_ASSERTION)) {
            if (!CURATOR.equals(a.getProperty().getIRI())) continue;
            require(iri.equals(a.getValue()) && a.getSubject() instanceof IRI, "Wrong curator " + a);
            require(result.add((IRI) a.getSubject()), "Repeated curator " + a);
        }
        require(result.size() == expected, iri + " curates " + result.size() + " terms, expected " + expected);
        return result;
    }

    // Normalize the replacement owner only. Preserve every axiom annotation, including citations.
    private static OWLAxiom original(OWLAxiom axiom) {
        if (axiom instanceof OWLAnnotationAssertionAxiom a && CURATOR.equals(a.getProperty().getIRI()))
            return DF.getOWLAnnotationAssertionAxiom(a.getProperty(), a.getSubject(), UNITS, a.getAnnotations());
        return axiom;
    }

    private static void same(Set<OWLAxiom> expected, Set<OWLAxiom> actual, String label) {
        if (expected.equals(actual)) return;
        Set<OWLAxiom> missing = new HashSet<>(expected), extra = new HashSet<>(actual);
        missing.removeAll(actual);
        extra.removeAll(expected);
        throw new AssertionError(label + " missing " + missing.size() + " " + missing.stream().findFirst()
                + ", extra " + extra.size() + " " + extra.stream().findFirst());
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 3, "Usage: MeasurementCatalogParityTest BEFORE_UNITS AFTER_UNITS CATALOG");
        OWLOntology before = read(args[0], UNITS);
        OWLOntology after = read(args[1], UNITS);
        OWLOntology catalog = read(args[2], CATALOG);
        require(before.getImportsDeclarations().equals(after.getImportsDeclarations()), "Units imports changed");
        require(catalog.getImportsDeclarations().contains(DF.getOWLImportsDeclaration(UNITS)),
                "Catalog must directly import Units of Measure");
        Set<IRI> old = owned(before, 192), retained = owned(after, 22), moved = owned(catalog, 170);
        require(Collections.disjoint(retained, moved) && old.containsAll(retained) && old.containsAll(moved),
                "The two files must partition the original 192 IRIs");

        Set<OWLAxiom> restored = new HashSet<>(after.getAxioms());
        for (OWLAxiom ax : catalog.getAxioms()) {
            OWLAxiom normalized = original(ax);
            if (!restored.add(normalized)) {
                // The original file also declared the shared Measurement Unit class twice.
                require(ax instanceof OWLDeclarationAxiom && !ax.isAnnotated(),
                        "Unexpected duplicate axiom " + ax);
            }
        }
        same(before.getAxioms(), restored, "PR #983 vs recombined sources");

        // Verify placement independently of union equality. Annotation subjects can be absent
        // from the OWL signature. A catalog axiom may refer to a retained superclass.
        for (OWLAxiom ax : before.getAxioms()) {
            if (ax instanceof OWLDeclarationAxiom d && !old.contains(d.getEntity().getIRI())) continue;
            if (ax instanceof OWLAnnotationAssertionAxiom a) {
                if (CURATOR.equals(a.getProperty().getIRI())) continue;
                require((moved.contains(a.getSubject()) ? catalog : after).containsAxiom(ax),
                        "Term annotation is in the wrong file " + ax);
            } else {
                boolean inCatalog = ax.getSignature().stream().anyMatch(e -> moved.contains(e.getIRI()));
                require((inCatalog ? catalog : after).containsAxiom(ax), "Axiom is in the wrong file " + ax);
            }
        }
        System.out.println("PASS 22 retained and 170 transferred IRIs, no ownership overlap");
        System.out.println("PASS " + restored.size() + " original OWL axioms including "
                + before.getLogicalAxiomCount() + " logical axioms and "
                + before.getAxiomCount(AxiomType.ANNOTATION_ASSERTION)
                + " annotation assertions, normalizing only the 170 curator changes");
    }
}
