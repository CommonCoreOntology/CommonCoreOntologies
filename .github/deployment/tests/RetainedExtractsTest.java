import java.io.File;
import java.util.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;

/** Run from the repository root with Java 17+ and ROBOT on the classpath.
 * The test application imports CCO and each requested extract without changing their source axioms.
 */
public final class RetainedExtractsTest {
    private static final String NS = "https://www.commoncoreontologies.org/";
    private static final IRI CURATOR = IRI.create(NS + "ont00001760");
    private static final IRI BFO = IRI.create("http://purl.obolibrary.org/obo/bfo.owl");
    private static final File DIRECTORY = new File("src/cco-extracts");
    private static final String[] NAMES = {
        "Agent", "Artifact", "CurrencyUnit", "Event", "ExtendedRelation", "Facility",
        "Geospatial", "InformationEntity", "Quality", "Time", "UnitsOfMeasure"
    };

    private static void require(boolean ok, String reason) {
        if (!ok) throw new AssertionError(reason);
    }

    private static IRI id(OWLOntology file) {
        return file.getOntologyID().getOntologyIRI().get();
    }

    private static OWLOntologyManager offlineManager() throws Exception {
        File xml = new File("src/cco-merged/catalog-v001.xml");
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setNamespaceAware(true);
        var nodes = factory.newDocumentBuilder().parse(xml).getElementsByTagNameNS("*", "uri");
        Map<IRI, IRI> local = new HashMap<>();
        for (int i = 0; i < nodes.getLength(); ++i) {
            Element entry = (Element) nodes.item(i);
            IRI key = IRI.create(entry.getAttribute("name"));
            File source = new File(xml.getParentFile(), entry.getAttribute("uri")).getCanonicalFile();
            require(source.isFile(), "Missing mapped document " + source);
            require(local.put(key, IRI.create(source)) == null, "Duplicate XML mapping for " + key);
        }
        var manager = OWLManager.createOWLOntologyManager();
        manager.getIRIMappers().clear();
        manager.getIRIMappers().add(iri -> {
            if (iri.toString().equals("urn:cco:retained-extracts:test")) return iri;
            require(local.containsKey(iri), "Unmapped import " + iri + " (network disabled)");
            return local.get(iri);
        });
        return manager;
    }

    private static Set<IRI> closure(OWLOntology o) {
        Set<IRI> result = new HashSet<>();
        for (OWLOntology part : o.getImportsClosure())
            require(result.add(id(part)), "Multiple versions of " + id(part));
        return result;
    }

    private static Set<IRI> owned(OWLOntology file) {
        Set<IRI> terms = new HashSet<>();
        for (var a : file.getAxioms(AxiomType.ANNOTATION_ASSERTION)) {
            if (!a.getProperty().getIRI().equals(CURATOR)) continue;
            require(a.getValue().equals(id(file)) && a.getSubject() instanceof IRI, "Wrong owner " + a);
            terms.add((IRI) a.getSubject());
        }
        return terms;
    }

    private static OWLOntology load(OWLOntologyManager manager, Set<IRI> occupied, String directory,
            String name, int classes, int objects, int data, int individuals, int annotations) throws Exception {
        File source = new File(new File(DIRECTORY, directory), name + ".ttl");
        require(source.isFile(), "Missing retained file " + source);
        OWLOntology o = manager.loadOntologyFromOntologyDocument(source);
        require(id(o).equals(IRI.create(NS + name)), "Unexpected ontology IRI for " + source);
        Set<IRI> terms = owned(o);
        int[] expected = { classes, objects, data, individuals, annotations };
        int[] found = new int[5];
        for (IRI term : terms) {
            require(occupied.add(term), "Unexpected term overlap with CCO or another extract " + term);
            Set<OWLEntity> entities = o.getEntitiesInSignature(term);
            require(entities.size() == 1, "Ambiguous or missing declaration " + term);
            OWLEntity e = entities.iterator().next();
            require(!o.getDeclarationAxioms(e).isEmpty(), "Missing explicit declaration " + term);
            if (e.isOWLClass()) ++found[0];
            else if (e.isOWLObjectProperty()) ++found[1];
            else if (e.isOWLDataProperty()) ++found[2];
            else if (e.isOWLNamedIndividual()) ++found[3];
            else if (e.isOWLAnnotationProperty()) ++found[4];
            else throw new AssertionError("Unexpected term kind " + term);
        }
        require(Arrays.equals(found, expected), name + " has unexpected inventory " + Arrays.toString(found));
        System.out.println("Inventory " + name + " " + terms.size() + " owned IRIs");
        return o;
    }

    private static void check(OWLOntology cco, String title, OWLOntology... extracts) throws Exception {
        OWLOntologyManager manager = cco.getOWLOntologyManager();
        OWLOntology app = manager.createOntology(IRI.create("urn:cco:retained-extracts:test"));
        Set<IRI> expected = closure(cco);
        try {
            ArrayList<OWLOntology> sources = new ArrayList<>(Arrays.asList(extracts));
            sources.add(cco);
            for (OWLOntology source : sources) {
                expected.add(id(source));
                manager.applyChange(new AddImport(app, manager.getOWLDataFactory().getOWLImportsDeclaration(id(source))));
            }
            expected.add(id(app));
            require(closure(app).equals(expected), title + " unexpected import closure " + closure(app));
            var report = new OWL2DLProfile().checkOntology(app);
            require(report.isInProfile(), title + " OWL 2 DL violations " + report.getViolations().size()
                    + " " + report.getViolations().stream().findFirst());
            var reasoner = new ReasonerFactory().createReasoner(app);
            try {
                require(reasoner.isConsistent(), title + " is inconsistent");
                var unsat = reasoner.getUnsatisfiableClasses().getEntitiesMinusBottom();
                require(unsat.isEmpty(), title + " unsatisfiable named classes " + unsat);
            } finally { reasoner.dispose(); }
            System.out.println("PASS " + title + " (OWL 2 DL, consistent, coherent)");
        } finally { manager.removeOntology(app); }
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 0, "Run RetainedExtractsTest.java from the repository root");
        var manager = offlineManager();
        var cco = manager.loadOntologyFromOntologyDocument(new File("src/cco-merged/AllCoreOntology.ttl"));
        Set<IRI> wanted = new HashSet<>(List.of(BFO, IRI.create(NS + "AllCoreOntology")));
        for (String name : NAMES) wanted.add(IRI.create(NS + name + "Ontology"));
        require(closure(cco).equals(wanted), "Unexpected AllCore imports " + closure(cco));
        Set<IRI> occupied = new HashSet<>();
        for (var o : cco.getImportsClosure())
            for (var e : o.getSignature()) occupied.add(e.getIRI());
        check(cco, "CCO alone");
        var b = load(manager, occupied, "barcode", "BarcodeOntology", 44, 0, 0, 0, 0);
        var f = load(manager, occupied, "familial-relations", "FamilialRelationsOntology", 0, 87, 0, 0, 0);
        var m = load(manager, occupied, "modal-relations", "ModalRelationOntology", 0, 268, 11, 0, 0);
        check(cco, "CCO + Barcode", b);
        check(cco, "CCO + Familial Relations", f);
        check(cco, "CCO + Modal Relations", m);
        check(cco, "CCO + Familial and Modal Relations", f, m);
        check(cco, "CCO + all three retained extracts", b, f, m);
        var units = manager.getOntology(IRI.create(NS + "UnitsOfMeasureOntology"));
        boolean catalog = new File(DIRECTORY, "measurement-unit-catalog").exists();
        if (catalog || owned(units).size() == 22) {
            var u = load(manager, occupied, "measurement-unit-catalog", "MeasurementUnitCatalogOntology",
                    27, 0, 0, 141, 2);
            check(cco, "CCO + Measurement Unit Catalog", u);
            check(cco, "CCO + all four retained extracts", b, f, m, u);
        }
        require(closure(cco).equals(wanted), "An extract entered the CCO import closure");
    }
}
