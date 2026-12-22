import java.io.File;
import java.util.*;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;
import org.semanticweb.owlapi.reasoner.OWLReasoner;
import org.semanticweb.owlapi.util.SimpleIRIMapper;

/** Open the source modules locally. Optionally add the reviewed QUDT subset and an example. */
public final class MeasurementReportingTest {
    static final String CCO = "https://www.commoncoreontologies.org/";
    static final String OBO = "http://purl.obolibrary.org/obo/";
    static final OWLOntologyManager m = OWLManager.createOWLOntologyManager();
    static final OWLDataFactory d = m.getOWLDataFactory();
    static OWLReasoner r;
    static int count;
    static OWLClass c(String id) { return d.getOWLClass(IRI.create(CCO + id)); }
    static OWLObjectProperty p(String id) { return d.getOWLObjectProperty(IRI.create(CCO + id)); }
    static OWLClass b(String id) { return d.getOWLClass(IRI.create(OBO + "BFO_" + id)); }
    static OWLClassExpression and(OWLClassExpression... xs) { return d.getOWLObjectIntersectionOf(xs); }
    static OWLClassExpression some(OWLObjectProperty p, OWLClassExpression x) {
        return d.getOWLObjectSomeValuesFrom(p, x);
    }
    static OWLClassExpression none(OWLObjectProperty p) {
        return d.getOWLObjectAllValuesFrom(p, d.getOWLNothing());
    }
    static void check(boolean pass, String message) {
        if (!pass) throw new AssertionError(message);
        System.out.println("PASS " + (++count) + "  " + message);
    }
    static boolean sat(OWLClassExpression x) { return r.isSatisfiable(x); }
    static boolean implies(OWLClassExpression x, OWLClassExpression y) {
        return r.isEntailed(d.getOWLSubClassOfAxiom(x, y));
    }
    static void link(OWLOntology root, IRI imported) {
        m.applyChange(new AddImport(root, d.getOWLImportsDeclaration(imported)));
    }
    static void source(String iri, File f) {
        m.getIRIMappers().add(new SimpleIRIMapper(IRI.create(iri), IRI.create(f.getAbsoluteFile())));
    }
    static final OWLClass report = c("ont00002087"), result = c("ont00001163"),
        descriptive = c("ont00000853"), spec = c("ont00000127"), carrier = c("ont00000253");
    static final OWLObjectProperty reports = p("ont00002088"), describes = p("ont00001982"),
        about = p("ont00001808"), measures = p("ont00001966"), uses = p("ont00001863"),
        condition = p("ont00001980"), inverse = p("ont00001884"),
        part = d.getOWLObjectProperty(IRI.create(OBO + "BFO_0000178"));

    static final OWLObjectProperty reportedUnit = p("ont00002089");
    static final OWLDataProperty reportedNumber = d.getOWLDataProperty(IRI.create(CCO + "ont00002090"));
    static final OWLDataProperty value = d.getOWLDataProperty(IRI.create(CCO + "ont00002084"));
    static final OWLNamedIndividual localUnit = d.getOWLNamedIndividual(IRI.create("urn:example:cco:unit")),
        target = d.getOWLNamedIndividual(IRI.create("urn:example:cco:target")),
        forceReport = d.getOWLNamedIndividual(IRI.create("urn:example:cco:forceReport")),
        forceResult = d.getOWLNamedIndividual(IRI.create("urn:example:cco:forceResult"));
    static OWLDatatype xsd(String local) {
        return d.getOWLDatatype(IRI.create("http://www.w3.org/2001/XMLSchema#" + local));
    }

    // Use a local unit to exercise CCO without loading the catalog. The module suite also tests the catalog Newton.
    static void addExample(OWLOntology root) {
        m.addAxiom(root, d.getOWLDeclarationAxiom(localUnit));
        m.addAxiom(root, d.getOWLDeclarationAxiom(forceReport));
        m.addAxiom(root, d.getOWLDeclarationAxiom(forceResult));
        m.addAxiom(root, d.getOWLDeclarationAxiom(target));
        m.addAxiom(root, d.getOWLObjectPropertyAssertionAxiom(measures, forceResult, target));
        m.addAxiom(root, d.getOWLObjectPropertyAssertionAxiom(reports, forceReport, forceResult));
        m.addAxiom(root, d.getOWLObjectPropertyAssertionAxiom(reportedUnit, forceReport, localUnit));
        m.addAxiom(root, d.getOWLDataPropertyAssertionAxiom(reportedNumber, forceReport,
            d.getOWLLiteral("0.2", xsd("decimal"))));
    }

    static void nativeReporting() {
        check(implies(some(reportedUnit, d.getOWLThing()), report), "Reported unit has report domain");
        check(implies(d.getOWLObjectSomeValuesFrom(reportedUnit.getInverseProperty(), d.getOWLThing()),
                      c("ont00000120")), "Reported unit has Measurement Unit range");
        check(implies(d.getOWLDataSomeValuesFrom(reportedNumber, d.getTopDatatype()), report),
              "Reported number has report domain");
        for (String datatype : List.of("decimal", "integer", "float", "double")) {
            check(sat(and(report, d.getOWLDataSomeValuesFrom(reportedNumber, xsd(datatype)))),
                  "Reported number accepts " + datatype);
        }
        check(!sat(d.getOWLDataSomeValuesFrom(reportedNumber, xsd("string"))),
              "A text string cannot supply a reported number");
        OWLLiteral magnitude = d.getOWLLiteral("0.2", xsd("decimal"));
        OWLClassExpression number = d.getOWLDataHasValue(reportedNumber, magnitude);
        OWLClassExpression generic = d.getOWLDataHasValue(value, magnitude);
        OWLClassExpression text = d.getOWLDataHasValue(value, d.getOWLLiteral("Grade II"));
        OWLClassExpression noNumber = d.getOWLDataMaxCardinality(0, reportedNumber);
        check(r.isEntailed(d.getOWLDataPropertyAssertionAxiom(value, forceReport, magnitude)),
              "A reported number entails the corresponding generic value");
        check(sat(and(report, generic, noNumber)), "A generic number need not be a reported number");
        check(sat(and(generic, d.getOWLObjectComplementOf(report))), "A generic number does not force report status");
        check(sat(and(report, number, text)), "A reported number and separate generic text may coexist");
        check(sat(and(report, some(reports, c("ont00001010")), text, none(reportedUnit), noNumber)),
              "An ordinal Grade II report can have a generic string without a reported number or unit");
        check(r.isEntailed(d.getOWLClassAssertionAxiom(c("ont00000120"), localUnit)),
              "A locally supplied unit is inferred to be a Measurement Unit");
        check(r.isEntailed(d.getOWLClassAssertionAxiom(report, forceReport)) &&
              r.isEntailed(d.getOWLClassAssertionAxiom(result, forceResult)),
              "The example distinguishes the numerical report from its result");
        check(r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(about, forceReport, forceResult)),
              "The report is about the result");
        check(r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(about, forceResult, target)),
              "The result is about the measured entity");
        check(!r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(about, forceReport, target)),
              "Aboutness does not propagate from the report to the measured entity");
        check(!r.isEntailed(d.getOWLClassAssertionAxiom(carrier, forceReport)),
              "Reporting a value does not classify the report as an information bearer");
        check(sat(and(report, some(reports, c("ont00001010")), none(reportedUnit),
                      d.getOWLDataMaxCardinality(0, reportedNumber))),
              "An ordinal report can omit both the unit and the number");
    }

    static void measurementModule() {
        IRI id = IRI.create(CCO + "UnitsOfMeasureOntology");
        OWLOntology module = m.getOntology(id);
        OWLOntology info = m.getOntology(IRI.create(CCO + "InformationEntityOntology"));
        check(module != null, "Units of Measure Ontology retains its import IRI");
        check(module.getDirectImports().contains(info), "Units of Measure imports Information Entity");
        check(info.getDirectImports().contains(module), "Information Entity imports Units of Measure");
        check(module.getImportsClosure().stream().anyMatch(o -> o.containsAxiom(d.getOWLDeclarationAxiom(value))),
              "The generic has value data property is declared");
        check(module.containsAxiom(d.getOWLSubDataPropertyOfAxiom(reportedNumber, value)),
              "The reported number specializes has value");
        OWLDataRange numeric = d.getOWLDataUnionOf(xsd("decimal"), xsd("float"), xsd("double"));
        check(module.containsAxiom(d.getOWLDataPropertyRangeAxiom(reportedNumber, numeric)),
              "The reported number has range decimal, float or double");
        OWLAnnotationProperty curator = d.getOWLAnnotationProperty(IRI.create(CCO + "ont00001760"));
        for (OWLEntity term : List.of(c("ont00000120"), result, report, reports, reportedUnit, reportedNumber))
            check(module.containsAxiom(d.getOWLDeclarationAxiom(term)) &&
                  module.containsAxiom(d.getOWLAnnotationAssertionAxiom(curator, term.getIRI(), id)),
                  "Declared and curated in Units of Measure " + term.getIRI());

        OWLObjectProperty partOf = d.getOWLObjectProperty(IRI.create(OBO + "BFO_0000176"));
        List<OWLSubPropertyChainOfAxiom> removed = List.of(
                d.getOWLSubPropertyChainOfAxiom(List.of(part, describes), condition),
                d.getOWLSubPropertyChainOfAxiom(List.of(p("ont00001917"), partOf), inverse));
        for (OWLSubPropertyChainOfAxiom chain : removed)
            check(m.getOntologies().stream().noneMatch(o -> o.containsAxiomIgnoreAnnotations(chain)),
                  "Removed condition chain remains absent for " + chain.getSuperProperty());
        Set<IRI> owned = new HashSet<>();
        for (OWLAnnotationAssertionAxiom ax : module.getAxioms(AxiomType.ANNOTATION_ASSERTION)) {
            if (ax.getProperty().getIRI().equals(IRI.create(CCO + "ont00001760")) &&
                ax.getValue().equals(id) && ax.getSubject() instanceof IRI)
                owned.add((IRI) ax.getSubject());
        }
        check(owned.size() == 22, "Units of Measure curates 18 transferred and four reporting terms");
        check(module.getIndividualsInSignature().isEmpty(), "Units of Measure has no catalog individuals");
        check(m.getOntology(IRI.create(CCO + "MeasurementUnitCatalogOntology")) == null,
              "The eleven CCO modules do not import the Measurement Unit Catalog Ontology");
    }

    static void core(OWLOntology root, boolean ice) {
        check(root.getClassesInSignature(org.semanticweb.owlapi.model.parameters.Imports.INCLUDED).contains(report),
              "Report class present in closure");
        check(implies(report, descriptive), "A value report is descriptive content");
        check(implies(report, some(reports, result)), "A value report requires a measurement result");
        check(!sat(and(report, none(about))), "A value report cannot lack a subject");
        check(implies(some(reports, d.getOWLThing()), report), "Reporting link classifies its source");
        check(implies(d.getOWLObjectSomeValuesFrom(reports.getInverseProperty(), d.getOWLThing()), result),
              "Reporting link classifies its target");
        check(r.isEntailed(d.getOWLSubObjectPropertyOfAxiom(reports, describes)), "Reporting entails description");
        check(r.isEntailed(d.getOWLSubObjectPropertyOfAxiom(reports, about)), "Reporting entails aboutness");
        check(sat(and(report, d.getOWLObjectComplementOf(c("ont00002001")))),
              "Reporting a value does not require a canonical media format");
        check(sat(and(descriptive, some(describes, result), none(reports))),
              "A description of a result need not report it");
        check(sat(and(report, d.getOWLObjectComplementOf(result), none(measures))),
              "The report need not be a measurement of anything");
        check(sat(and(result, d.getOWLObjectComplementOf(report), none(reports))),
              "Measurement results need not themselves report another value");
        check(sat(and(report, d.getOWLObjectMinCardinality(2, reports, result))),
              "No global one-result limit is imposed");
        check(sat(and(result, d.getOWLObjectMinCardinality(2, reports.getInverseProperty(), report))),
              "Two distinct reports can express one measurement result");
        check(sat(and(report, some(reports, result), none(uses))),
              "The report does not require a carrier-unit link");
        check(!sat(and(report, some(uses, c("ont00000120")))), "Content cannot use the carrier-only unit predicate");
        check(sat(and(carrier, some(uses, c("ont00000120")))), "A physical carrier can still use a measurement unit");
        for (String id : new String[]{"ont00000293","ont00001010","ont00001364","ont00001022"}) {
            check(sat(and(report, some(reports, c(id)))), "Report accepts scale class " + id);
        }
        for (String id : new String[]{"0000019","0000016","0000015","0000144"}) {
            check(sat(and(report, some(reports, and(result, some(measures,b(id)))))),
                  "Reported result can measure BFO_" + id);
        }
        check(sat(and(result, d.getOWLObjectMinCardinality(2, measures, b("0000001")))),
              "A result can have multiple targets");
        check(sat(and(report, some(reports, and(result, none(measures))))) == ice,
              "A result with no measurement target follows the selected ICE semantics");
        OWLClassExpression table = and(descriptive, some(part, report));
        check(sat(table), "A descriptive table can have a value report as a continuant part");
        check(!implies(some(part, report), spec), "A report part does not force a Performance Specification");
        check(sat(and(table, none(condition))), "A descriptive table need not describe a performance condition");
        check(implies(some(condition, b("0000001")), spec), "Explicit condition links retain their domain");
        check(implies(d.getOWLObjectSomeValuesFrom(inverse.getInverseProperty(), d.getOWLThing()), spec),
              "Inverse condition links retain their range");
        check(r.isEntailed(d.getOWLInverseObjectPropertiesAxiom(condition, inverse)), "Inverse condition relation preserved");
        check(sat(and(spec, some(condition, b("0000001")))), "Performance conditions remain possible");
    }

    public static void main(String[] args) throws Exception {
        if (args.length != 2 && args.length != 4)
            throw new IllegalArgumentException("Use <src> develop|ice [<QUDT subset> <example>]");
        if (!Set.of("develop", "ice").contains(args[1])) throw new IllegalArgumentException(args[1]);
        File src = new File(args[0]);
        File[] modules = new File(src, "cco-modules").listFiles((dir, name) -> name.endsWith(".ttl"));
        check(modules != null && modules.length == 11, "Eleven CCO modules including Units of Measure");
        Arrays.sort(modules);
        File bfo = new File(src, "cco-imports/bfo-core.ttl");
        source(OBO + "bfo/2020/bfo-core.ttl", bfo);
        for (File f : modules) source(CCO + f.getName().replace(".ttl", ""), f);
        m.loadOntologyFromOntologyDocument(bfo);
        OWLOntology root = m.createOntology(IRI.create("urn:example:cco-qudt:cco"));
        for (File f : modules) {
            IRI id = IRI.create(CCO + f.getName().replace(".ttl", ""));
            if (m.getOntology(id) == null) m.loadOntologyFromOntologyDocument(f);
            link(root, id);
        }
        check(root.getImportsClosure().size() == modules.length + 2, "All CCO modules and BFO Core loaded");
        measurementModule();
        if (args.length == 4) {
            OWLOntology subset = m.loadOntologyFromOntologyDocument(new File(args[2]));
            link(root, subset.getOntologyID().getOntologyIRI().get());
            OWLOntology example = m.loadOntologyFromOntologyDocument(new File(args[3]));
            check(example.getImportsClosure().size() == modules.length + 4, "Example imports CCO and QUDT subset");
            root = example;
        }
        addExample(root);
        var violations = new OWL2DLProfile().checkOntology(root).getViolations();
        check(violations.isEmpty(), "OWL 2 DL profile, findings " + violations.size());
        r = new ReasonerFactory().createReasoner(root);
        try {
            check(r.isConsistent(), "Import closure is consistent");
            check(r.getUnsatisfiableClasses().getEntitiesMinusBottom().isEmpty(), "No unsatisfiable named classes");
            core(root, args[1].equals("ice"));
            nativeReporting();
            if (args.length == 4) {
                String ns = "urn:example:cco-qudt:salt:";
                OWLNamedIndividual value = d.getOWLNamedIndividual(IRI.create(ns + "result"));
                OWLNamedIndividual spacing = d.getOWLNamedIndividual(IRI.create(ns + "spacing"));
                for (String name : List.of("angstromReport", "nanometreReport")) {
                    OWLNamedIndividual a = d.getOWLNamedIndividual(IRI.create(ns + name));
                    check(r.isEntailed(d.getOWLClassAssertionAxiom(report, a)), name + " inferred as a report");
                    check(r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(describes, a, value)), name + " describes the result");
                    check(!r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(about, a, spacing)), name + " has no automatic transitive aboutness");
                    check(!r.isEntailed(d.getOWLClassAssertionAxiom(carrier, a)), name + " is not classified as a carrier");
                }
                check(r.isEntailed(d.getOWLObjectPropertyAssertionAxiom(about, value, spacing)), "The result is about the spacing");
            }
        } finally { r.dispose(); }
    }
}
