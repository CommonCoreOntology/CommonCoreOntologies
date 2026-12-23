import java.io.File;
import java.util.*;
import javax.xml.parsers.DocumentBuilderFactory;
import org.w3c.dom.Element;
import org.w3c.dom.NodeList;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.profiles.OWLProfileReport;
import org.semanticweb.owlapi.reasoner.OWLReasoner;

/** Run from the repository root against a freshly generated merge, using ROBOT's classpath. */
public final class MeasurementModuleTest {
    private static final String CCO = "https://www.commoncoreontologies.org/";
    private static final IRI INFORMATION = IRI.create(CCO + "InformationEntityOntology");
    private static final IRI BFO = IRI.create("http://purl.obolibrary.org/obo/bfo.owl");
    private static final IRI CURATED = IRI.create(CCO + "ont00001760");
    private static final IRI UNITS = IRI.create(CCO + "UnitsOfMeasureOntology");
    private static final IRI CATALOG = IRI.create(CCO + "MeasurementUnitCatalogOntology");
    private static final File CATALOG_DIR = new File("src/cco-extracts/measurement-unit-catalog");
    private static final File MERGED = new File("src/cco-merged");
    private static final File MODULES = new File("src/cco-modules");
    private static final OWLDataFactory DF = OWLManager.getOWLDataFactory();
    private static final OWLClass REPORT = DF.getOWLClass(IRI.create(CCO + "ont00002087"));
    private static final OWLObjectProperty REPORTS = DF.getOWLObjectProperty(IRI.create(CCO + "ont00002088"));
    private static final OWLObjectProperty UNIT = DF.getOWLObjectProperty(IRI.create(CCO + "ont00002089"));
    private static final OWLDataProperty NUMBER = DF.getOWLDataProperty(IRI.create(CCO + "ont00002090"));
    private static final OWLClass GENERIC = DF.getOWLClass(IRI.create(CCO + "ont00000120"));
    private static final OWLClass RESULT = DF.getOWLClass(IRI.create(CCO + "ont00001163"));

    private static final List<OWLEntity> TERMS = Arrays.asList(GENERIC, RESULT, REPORT, REPORTS, UNIT, NUMBER);

    private static final OWLNamedIndividual NEWTON = DF.getOWLNamedIndividual(code(1525));
    private static final OWLNamedIndividual FORCE_REPORT = DF.getOWLNamedIndividual(IRI.create("urn:example:cco:forceReport"));

    private static void require(boolean ok, String message) {
        if (!ok) throw new AssertionError(message);
    }

    private static Map<IRI, File> catalog(File dir) throws Exception {
        DocumentBuilderFactory factory = DocumentBuilderFactory.newInstance();
        factory.setFeature("http://apache.org/xml/features/disallow-doctype-decl", true);
        factory.setNamespaceAware(true);
        File xml = new File(dir, "catalog-v001.xml");
        NodeList entries = factory.newDocumentBuilder().parse(xml).getElementsByTagNameNS("*", "uri");
        Map<IRI, File> result = new HashMap<>();
        for (int i = 0; i < entries.getLength(); ++i) {
            Element entry = (Element) entries.item(i);
            File file = new File(dir, entry.getAttribute("uri")).getCanonicalFile();
            IRI id = IRI.create(entry.getAttribute("name"));
            require(file.isFile(), xml + " has a missing target " + file);
            require(result.put(id, file) == null, xml + " has duplicate mapping " + id);
        }
        for (IRI module : modules()) {
            File expected = new File(MODULES, module.toString().substring(CCO.length()) + ".ttl");
            require(expected.getCanonicalFile().equals(result.get(module)),
                    xml + " must map " + module + " to " + expected);
        }
        return result;
    }

    // Isolate each route so previously loaded modules cannot mask broken imports.
    private static OWLOntologyManager manager(Map<IRI, File> local) {
        OWLOntologyManager m = OWLManager.createOWLOntologyManager();
        m.getIRIMappers().clear();
        m.getIRIMappers().add(id -> {
            if (id.toString().equals("urn:example:cco-qudt:cco")) return id;
            File target = local.get(id);
            require(target != null, "Unmapped import " + id + " (network resolution disabled)");
            return IRI.create(target);
        });
        return m;
    }

    private static IRI id(OWLOntology o) {
        return o.getOntologyID().getOntologyIRI().get();
    }

    private static Set<OWLAxiom> axioms(OWLOntology root, boolean logical) {
        Set<OWLAxiom> result = new HashSet<>();
        for (OWLOntology o : root.getImportsClosure()) {
            if (logical) result.addAll(o.getLogicalAxioms());
            else result.addAll(o.getAxioms());
        }
        return result;
    }

    private static <T> void same(Set<T> expected, Set<T> actual, String label) {
        if (expected.equals(actual)) return;
        Set<T> missing = new HashSet<>(expected), extra = new HashSet<>(actual);
        missing.removeAll(actual);
        extra.removeAll(expected);
        throw new AssertionError(label + " missing " + missing.size() + " e.g. " + missing.stream().findFirst()
                + ", extra " + extra.size() + " e.g. " + extra.stream().findFirst());
    }

    private static Set<IRI> modules() {
        Set<IRI> ids = new HashSet<>();
        for (String name : Arrays.asList("Agent", "Artifact", "CurrencyUnit", "Event", "ExtendedRelation",
                "Facility", "Geospatial", "InformationEntity", "Quality", "Time", "UnitsOfMeasure"))
            ids.add(IRI.create(CCO + name + "Ontology"));
        return ids;
    }

    private static void imports(OWLOntology root, Set<IRI> expected) {
        Set<IRI> actual = new HashSet<>();
        // A reciprocal compatibility import may include the root in the traversal.
        for (OWLOntology o : root.getImportsClosure())
            if (!o.equals(root)) actual.add(id(o));
        same(expected, actual, id(root) + " transitive imports");
        require(root.getImportsClosure().size() == expected.size() + 1,
                id(root) + " imported duplicate ontology versions");
    }

    private static void direct(OWLOntology root, IRI dependency) {
        require(root.getImportsDeclarations().contains(DF.getOWLImportsDeclaration(dependency)),
                id(root) + " missing direct import of " + dependency);
    }

    private static IRI code(int n) {
        return IRI.create(CCO + String.format(Locale.ROOT, "ont%08d", n));
    }

    // Keep the original 170 identifiers and OWL entity types independent of the extraction.
    private static Set<OWLEntity> catalogTerms() {
        Set<OWLEntity> required = new HashSet<>();
        for (int n : new int[]{61, 74, 140, 198, 217, 229, 239, 374, 444, 497, 502, 527, 659, 707,
                770, 844, 852, 940, 959, 969, 1004, 1090, 1290, 1307, 1317, 1345, 1357})
            required.add(DF.getOWLClass(code(n)));
        for (int n : new int[]{1388, 1390, 1391, 1393, 1397, 1402, 1407, 1411, 1413, 1416, 1418, 1422,
                1423, 1425, 1428, 1429, 1432, 1433, 1437, 1438, 1442, 1444, 1445, 1450, 1451, 1453,
                1456, 1459, 1462, 1463, 1466, 1469, 1470, 1471, 1472, 1474, 1475, 1477, 1478, 1483,
                1486, 1489, 1493, 1494, 1495, 1496, 1499, 1502, 1504, 1511, 1522, 1523, 1525, 1526,
                1528, 1530, 1533, 1536, 1538, 1543, 1544, 1549, 1551, 1552, 1555, 1557, 1559, 1560,
                1563, 1564, 1566, 1567, 1568, 1569, 1571, 1572, 1573, 1574, 1576, 1579, 1583, 1585,
                1587, 1589, 1596, 1598, 1602, 1604, 1606, 1608, 1609, 1611, 1612, 1613, 1629, 1636,
                1637, 1641, 1642, 1643, 1644, 1645, 1646, 1647, 1651, 1653, 1656, 1659, 1663, 1664,
                1667, 1669, 1672, 1675, 1676, 1677, 1678, 1680, 1681, 1682, 1683, 1685, 1686, 1687,
                1689, 1694, 1696, 1697, 1698, 1706, 1707, 1709, 1711, 1713, 1714, 1715, 1724, 1728,
                1729, 1730, 1733})
            required.add(DF.getOWLNamedIndividual(code(n)));
        for (int n : new int[]{1738, 1740}) required.add(DF.getOWLAnnotationProperty(code(n)));
        require(required.size() == 170, "Expected the original 170 unit terms");
        // Additional classes introduced after the lossless transfer.
        for (int n : new int[]{2097, 2098, 2099, 2100})
            require(required.add(DF.getOWLClass(code(n))), "Catalog class IRI collision " + n);
        return required;
    }

    private static Set<IRI> catalogIdentifiers() {
        Set<IRI> ids = new HashSet<>();
        for (OWLEntity term : catalogTerms()) ids.add(term.getIRI());
        return ids;
    }

    private static Set<IRI> measurement(OWLOntology module) {
        require(module != null && id(module).equals(UNITS), "Missing Units of Measure Ontology");
        require(module.getAnnotations().contains(DF.getOWLAnnotation(DF.getRDFSLabel(),
                DF.getOWLLiteral("Units of Measure Ontology", "en"))), "Units of Measure label changed");
        direct(module, INFORMATION);
        Set<OWLEntity> required = new HashSet<>();
        for (int n : new int[]{120, 1163, 293, 1010, 1364, 1022}) required.add(DF.getOWLClass(code(n)));
        for (int n : new int[]{1811, 1863, 1868, 1877, 1904, 1914, 1961, 1963, 1964, 1965, 1966, 1983})
            required.add(DF.getOWLObjectProperty(code(n)));
        required.addAll(TERMS);
        require(required.size() == 22, "Expected 22 general measurement terms");
        return ownership(module, required);
    }

    private static Set<IRI> ownership(OWLOntology module, Set<OWLEntity> required) {
        IRI owner = id(module);
        Set<IRI> expected = new HashSet<>();
        for (OWLEntity term : required) {
            expected.add(term.getIRI());
            require(module.containsAxiom(DF.getOWLDeclarationAxiom(term)), "Missing declaration " + term);
            for (OWLOntology dep : module.getImportsClosure())
                if (!dep.equals(module)) require(dep.getAnnotationAssertionAxioms(term.getIRI()).stream()
                    .noneMatch(a -> a.getProperty().getIRI().equals(CURATED)), "Duplicate term curator " + term);
        }
        require(expected.size() == required.size(), "Term collision in " + owner);
        Set<IRI> actual = new HashSet<>();
        for (OWLAnnotationAssertionAxiom a : module.getAxioms(AxiomType.ANNOTATION_ASSERTION)) {
            if (!a.getProperty().getIRI().equals(CURATED)) continue;
            require(a.getValue().equals(owner) && a.getSubject() instanceof IRI, "Unexpected curator " + a);
            actual.add((IRI) a.getSubject());
        }
        same(expected, actual, owner + " ownership");
        return expected;
    }

    private static void verify(OWLOntology root, String label, Set<IRI> units, boolean qudt) {
        OWLProfileReport profile = new OWL2DLProfile().checkOntology(root);
        require(profile.isInProfile(), label + " fails OWL 2 DL " + profile.getViolations().stream().findFirst());
        Set<IRI> present = new HashSet<>();
        for (OWLOntology o : root.getImportsClosure()) {
            for (OWLEntity e : o.getSignature()) present.add(e.getIRI());
        }
        require(present.stream().anyMatch(i -> i.toString().startsWith("http://qudt.org/")) == qudt,
                label + " unexpected QUDT vocabulary exposure");
        Set<IRI> extracted = catalogIdentifiers();
        Set<IRI> inventory = new HashSet<>(extracted);
        inventory.addAll(units);
        present.retainAll(inventory);
        same(units, present, label + " measurement terms");
        boolean withCatalog = units.contains(NEWTON.getIRI());
        require(root.getImportsClosure().stream().anyMatch(o -> id(o).equals(CATALOG)) == withCatalog,
                label + " unexpected catalog import status");
        for (OWLOntology o : root.getImportsClosure()) {
            for (OWLAnnotationAssertionAxiom a : o.getAxioms(AxiomType.ANNOTATION_ASSERTION)) {
                if (!a.getProperty().getIRI().equals(CURATED) || !inventory.contains(a.getSubject())) continue;
                require(units.contains(a.getSubject()), label + " unexpected curated term " + a);
                IRI expected = extracted.contains(a.getSubject()) ? CATALOG : UNITS;
                require(expected.equals(a.getValue()), label + " wrong term curator " + a);
            }
        }

        Set<OWLAxiom> all = axioms(root, false);
        for (OWLEntity term : TERMS)
            require(all.contains(DF.getOWLDeclarationAxiom(term)), label + " missing declaration " + term);
        for (OWLAxiom a : Arrays.asList(
                DF.getOWLSubClassOfAxiom(REPORT, DF.getOWLObjectSomeValuesFrom(REPORTS, RESULT)),
                DF.getOWLObjectPropertyDomainAxiom(REPORTS, REPORT),
                DF.getOWLObjectPropertyRangeAxiom(REPORTS, RESULT),
                DF.getOWLObjectPropertyDomainAxiom(UNIT, REPORT),
                DF.getOWLObjectPropertyRangeAxiom(UNIT, GENERIC),
                DF.getOWLSubDataPropertyOfAxiom(NUMBER, DF.getOWLDataProperty(code(2084))),
                DF.getOWLDataPropertyDomainAxiom(NUMBER, REPORT)))
            require(all.contains(a), label + " missing reporting axiom " + a);

        OWLReasoner r = new ReasonerFactory().createReasoner(root);
        try {
            require(r.isConsistent(), label + " is inconsistent");
            Set<OWLClass> unsat = r.getUnsatisfiableClasses().getEntitiesMinusBottom();
            require(unsat.isEmpty(), label + " unsatisfiable classes " + unsat);
            if (withCatalog) {
                correctedUnits(root.getOWLOntologyManager().getOntology(CATALOG), r);
                require(r.isEntailed(DF.getOWLClassAssertionAxiom(GENERIC, NEWTON)),
                        label + " does not recognize the catalog Newton as a Measurement Unit");
                if (!id(root).equals(CATALOG)) {
                    require(r.isEntailed(DF.getOWLClassAssertionAxiom(REPORT, FORCE_REPORT)),
                            label + " reporting 0.2 N did not infer a Measurement Value Report");
                    require(r.isEntailed(DF.getOWLDataPropertyAssertionAxiom(DF.getOWLDataProperty(code(2084)),
                            FORCE_REPORT, DF.getOWLLiteral(0.2))), label + " generic value missing for 0.2 N");
                }
            }
            if (qudt) {
                for (String item : Arrays.asList("angstromReport", "nanometreReport", "grade")) {
                    OWLNamedIndividual report = DF.getOWLNamedIndividual(IRI.create("urn:example:cco-qudt:salt:" + item));
                    require(r.isEntailed(DF.getOWLClassAssertionAxiom(REPORT, report)),
                            item + " not inferred to be a Measurement Value Report");
                }
            }
        } finally {
            r.dispose();
        }
        System.out.println("PASS " + label + " (OWL 2 DL, consistent, coherent, " + present.size() + " measurement terms)");
    }

    // Check direct assignments and the consequences of the entire import closure.
    private static void checkUnit(OWLOntology catalog, OWLReasoner reasoner, int number, int... categories) {
        OWLNamedIndividual unit = DF.getOWLNamedIndividual(code(number));
        Set<OWLClassExpression> expected = new HashSet<>();
        for (int n : categories) expected.add(DF.getOWLClass(code(n)));
        Set<OWLClassExpression> asserted = new HashSet<>();
        for (OWLClassAssertionAxiom ax : catalog.getClassAssertionAxioms(unit))
            asserted.add(ax.getClassExpression());
        same(expected, asserted, "Direct unit types " + number);

        Set<OWLClass> kinds = new HashSet<>();
        for (OWLEntity term : catalogTerms()) if (term.isOWLClass()) kinds.add(term.asOWLClass());
        kinds.add(GENERIC);
        Set<OWLClassExpression> inferred = new HashSet<>(reasoner.getTypes(unit, false).getFlattened());
        inferred.retainAll(kinds);
        expected.add(GENERIC);
        same(expected, inferred, "Entailed unit types " + number);
    }

    private static void correctedUnits(OWLOntology catalog, OWLReasoner r) {
        for (int n : new int[]{1391, 1560, 1653, 1689}) checkUnit(catalog, r, n, 444, 852);
        checkUnit(catalog, r, 1563, 229);
        checkUnit(catalog, r, 1450, 2097);
        checkUnit(catalog, r, 1451, 2098);
        for (int n : new int[]{1613, 1729}) checkUnit(catalog, r, n, 2099);
        checkUnit(catalog, r, 1502, 2100);
        checkUnit(catalog, r, 1585, 120);
        checkUnit(catalog, r, 1587, 1090);
        checkUnit(catalog, r, 1709, 502);
        // Independent controls for power, force, impulse and momentum.
        checkUnit(catalog, r, 1566, 229);
        checkUnit(catalog, r, 1525, 497);
        checkUnit(catalog, r, 1656, 1345);
        checkUnit(catalog, r, 1528, 940);
        require(catalog.containsAxiom(DF.getOWLAnnotationAssertionAxiom(DF.getRDFSLabel(),
                code(1587), DF.getOWLLiteral("Barye Measurement Unit", "en"))), "Barye label");
        for (int n : new int[]{2097, 2098, 2099, 2100}) {
            OWLClass kind = DF.getOWLClass(code(n));
            require(catalog.containsAxiom(DF.getOWLSubClassOfAxiom(kind, GENERIC)), "Missing unit parent " + n);
        }
        System.out.println("PASS 13 reviewed units and four controls, asserted and inferred");
    }

    private static OWLOntology merged(String path) throws Exception {
        File file = new File(path).getCanonicalFile();
        require(!file.toPath().startsWith(MERGED.getCanonicalFile().toPath()),
                "Provide a newly generated test merge outside " + MERGED + ", got " + file);
        OWLOntology o = manager(Collections.emptyMap()).loadOntologyFromOntologyDocument(file);
        require(o.getImportsDeclarations().isEmpty(), file + " still declares imports");
        return o;
    }

    public static void main(String[] args) throws Exception {
        require(args.length == 1 || args.length == 3,
                "Usage: MeasurementModuleTest FULL_MERGE [QUDT_SUBSET DIRECT_EXAMPLE]");
        Map<IRI, File> local = catalog(MERGED);
        Map<IRI, File> modules = catalog(MODULES);
        OWLOntology full = manager(local).loadOntologyFromOntologyDocument(new File(MERGED, "AllCoreOntology.ttl"));
        require(id(full).equals(IRI.create(CCO + "AllCoreOntology")), "AllCoreOntology changed IRI");
        Set<IRI> completeImports = modules();
        completeImports.add(BFO);
        imports(full, completeImports);
        direct(full, UNITS);
        OWLOntology units = full.getOWLOntologyManager().getOntology(UNITS);
        Set<IRI> terms = measurement(units);
        OWLOntology standalone = manager(modules).loadOntologyFromOntologyDocument(modules.get(UNITS));
        measurement(standalone);
        Set<IRI> dependencies = new HashSet<>(Arrays.asList(INFORMATION, BFO, IRI.create(CCO + "TimeOntology"),
                IRI.create(CCO + "GeospatialOntology"), IRI.create(CCO + "ExtendedRelationOntology")));
        imports(standalone, dependencies);
        same(units.getAxioms(), standalone.getAxioms(), "Direct Units vs AllCore Units");
        verify(standalone, "Direct Units of Measure", terms, false);

        OWLOntology info = manager(modules).loadOntologyFromOntologyDocument(modules.get(INFORMATION));
        direct(info, UNITS);
        same(axioms(standalone, false), axioms(info, false), "Direct Information Entity vs Units of Measure");
        verify(info, "Direct Information Entity", terms, false);
        IRI currencyId = IRI.create(CCO + "CurrencyUnitOntology");
        OWLOntology currency = manager(modules).loadOntologyFromOntologyDocument(modules.get(currencyId));
        direct(currency, INFORMATION);
        dependencies.add(UNITS);
        imports(currency, dependencies);
        verify(currency, "Direct Currency Unit", terms, false);

        OWLOntology flat = merged(args[0]);
        same(axioms(full, true), axioms(flat, true), "AllCore modular vs fresh merged logic");
        verify(full, "AllCore with eleven modules", terms, false);
        verify(flat, "Fresh merge", terms, false);

        Map<IRI, File> paths = catalog(CATALOG_DIR);
        File source = new File(CATALOG_DIR, "MeasurementUnitCatalogOntology.ttl").getCanonicalFile();
        require(source.equals(paths.get(CATALOG)), "Catalog ontology XML mapping is missing or incorrect");
        OWLOntology extracted = manager(paths).loadOntologyFromOntologyDocument(source);
        require(id(extracted).equals(CATALOG), "Catalog ontology IRI changed");
        require(extracted.getAnnotations().contains(DF.getOWLAnnotation(DF.getRDFSLabel(),
                DF.getOWLLiteral("Measurement Unit Catalog Ontology", "en"))), "Catalog label changed");
        direct(extracted, UNITS);
        require(extracted.getImportsDeclarations().size() == 1, "The catalog must import only Units of Measure");
        imports(extracted, dependencies);
        Set<OWLEntity> declarations = new HashSet<>();
        for (OWLDeclarationAxiom ax : extracted.getAxioms(AxiomType.DECLARATION))
            if (ax.getEntity().getIRI().toString().startsWith(CCO)) declarations.add(ax.getEntity());
        same(catalogTerms(), declarations, "Local catalog declarations");
        Set<IRI> restored = new HashSet<>(terms);
        restored.addAll(ownership(extracted, catalogTerms()));
        require(restored.size() == 196 && extracted.getIndividualsInSignature().size() == 141,
                "The 174 catalog terms and 22 measurement terms must be disjoint");
        require(extracted.containsAxiom(DF.getOWLClassAssertionAxiom(DF.getOWLClass(code(497)), NEWTON)),
                "The catalog must retain the Newton Measurement Unit as a unit of force");
        verify(extracted, "Direct Measurement Unit Catalog", restored, false);

        // Load both official entry points into a fresh manager. Keep the examples in memory.
        OWLOntologyManager combined = manager(paths);
        OWLOntology cco = combined.loadOntologyFromOntologyDocument(new File(MERGED, "AllCoreOntology.ttl"));
        OWLOntology unitsCatalog = combined.loadOntologyFromOntologyDocument(source);
        same(axioms(full, false), axioms(cco, false), "Loading the catalog altered CCO");
        same(axioms(extracted, false), axioms(unitsCatalog, false), "Direct vs combined catalog");
        OWLOntology bundle = combined.createOntology(IRI.create("urn:example:cco-qudt:cco"));
        combined.applyChange(new AddImport(bundle, DF.getOWLImportsDeclaration(id(cco))));
        combined.applyChange(new AddImport(bundle, DF.getOWLImportsDeclaration(CATALOG)));
        Set<IRI> bundled = new HashSet<>(completeImports);
        bundled.add(id(cco));
        bundled.add(CATALOG);
        imports(bundle, bundled);
        combined.addAxiom(bundle, DF.getOWLDeclarationAxiom(FORCE_REPORT));
        combined.addAxiom(bundle, DF.getOWLObjectPropertyAssertionAxiom(UNIT, FORCE_REPORT, NEWTON));
        combined.addAxiom(bundle, DF.getOWLDataPropertyAssertionAxiom(NUMBER, FORCE_REPORT, DF.getOWLLiteral(0.2)));
        verify(bundle, "AllCore with catalog and a 0.2 N report", restored, false);

        if (args.length == 3) {
            OWLOntologyManager q = full.getOWLOntologyManager();
            OWLOntology wrapper = q.createOntology(IRI.create("urn:example:cco-qudt:cco"));
            OWLOntology subset = q.loadOntologyFromOntologyDocument(new File(args[1]));
            q.applyChange(new AddImport(wrapper, DF.getOWLImportsDeclaration(id(full))));
            q.applyChange(new AddImport(wrapper, DF.getOWLImportsDeclaration(id(subset))));
            OWLOntology example = q.loadOntologyFromOntologyDocument(new File(args[2]));
            require(example.getImportsClosure().contains(full) && example.getImportsClosure().contains(subset),
                    "Direct example did not import CCO and the reviewed QUDT subset via the wrapper");
            verify(example, "AllCore with reviewed QUDT subset", terms, true);

            OWLOntology vocabulary = combined.loadOntologyFromOntologyDocument(new File(args[1]));
            combined.applyChange(new AddImport(bundle, DF.getOWLImportsDeclaration(id(vocabulary))));
            OWLOntology all = combined.loadOntologyFromOntologyDocument(new File(args[2]));
            require(all.getImportsClosure().containsAll(Arrays.asList(cco, unitsCatalog, vocabulary)),
                    "Combined example must import CCO, the unit catalog and the reviewed QUDT subset");
            verify(all, "AllCore with catalog and reviewed QUDT subset", restored, true);
        }
    }
}
