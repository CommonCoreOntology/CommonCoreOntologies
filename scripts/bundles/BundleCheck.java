// Source-file mode with JDK 17+ and ROBOT 1.9.5 on the classpath.
import java.io.*;
import java.nio.file.*;
import java.util.*;
import java.util.stream.*;
import org.obolibrary.robot.CatalogXmlIRIMapper;
import org.semanticweb.HermiT.ReasonerFactory;
import org.semanticweb.owlapi.apibinding.OWLManager;
import org.semanticweb.owlapi.formats.TurtleDocumentFormat;
import org.semanticweb.owlapi.model.*;
import org.semanticweb.owlapi.profiles.OWL2DLProfile;

class BundleCheck {
    static final String BASE = "https://www.commoncoreontologies.org/";
    static void require(boolean ok, String reason) {
        if (!ok) throw new IllegalStateException(reason);
    }

    // Use the shipped catalog, including the BFO version IRI, with no network fallback.
    static OWLOntology load(Path dir, String start) throws Exception {
        var m = OWLManager.createOWLOntologyManager();
        var map = new CatalogXmlIRIMapper(dir.resolve("catalog-v001.xml").toFile());
        m.getIRIMappers().clear();
        m.getIRIMappers().add(iri -> {
            IRI local = map.getDocumentIRI(iri);
            require(local != null && "file".equals(local.toURI().getScheme())
                    && Path.of(local.toURI()).normalize().startsWith(dir),
                    "No local document for " + iri);
            return local;
        });
        var o = m.loadOntologyFromOntologyDocument(dir.resolve(start).toFile());
        var loaded = o.getImportsClosure().stream().map(m::getOntologyDocumentIRI)
                .map(i -> Path.of(i.toURI()).normalize()).collect(Collectors.toSet());
        try (var files = Files.walk(dir)) {
            var ttls = files.filter(p -> p.toString().endsWith(".ttl")
                    && !p.equals(dir.resolve("CommonCoreOntologiesMerged.ttl"))
                    && !p.startsWith(dir.resolve("mappings"))
                    && !p.startsWith(dir.resolve("external"))).collect(Collectors.toSet());
            require(loaded.equals(ttls), "Catalog did not load exactly the selected files in " + dir);
        }
        return o;
    }

    static Set<OWLAxiom> union(OWLOntology o) {
        var result = new HashSet<OWLAxiom>();
        for (var part : o.getImportsClosure()) result.addAll(part.getAxioms());
        return result;
    }

    static boolean review;
    static final Set<String> LEGACY = Set.of("ont00001765", "ont00001767", "ont00001768",
            "ont00001769", "ont00001770", "ont00001772", "ont00001773");

    static void check(String name, OWLOntology o) {
        var dl = new OWL2DLProfile().checkOntology(o);
        // Only the seven specific undeclared changeNote uses in unmodified develop are known.
        if (!dl.isInProfile()) {
            var seen = new HashSet<String>();
            for (var v : dl.getViolations()) {
                require(review && v.getClass().getSimpleName().equals("UseOfUndeclaredAnnotationProperty")
                        && v.getAxiom() instanceof OWLAnnotationAssertionAxiom,
                        name + " outside OWL 2 DL " + v);
                var a = (OWLAnnotationAssertionAxiom) v.getAxiom();
                var id = a.getSubject().toString();
                require(a.getProperty().getIRI().toString().equals("http://www.w3.org/2004/02/skos/core#changeNote")
                        && id.startsWith(BASE) && LEGACY.contains(id.substring(BASE.length())) && seen.add(id),
                        "Unexpected profile finding " + v);
            }
            System.out.println("REVIEW ONLY " + name + " | inherited skos:changeNote findings " + seen.size());
        }
        var r = new ReasonerFactory().createReasoner(o);
        try {
            require(r.isConsistent(), name + " is inconsistent");
            var empty = r.getUnsatisfiableClasses().getEntitiesMinusBottom();
            require(empty.isEmpty(), name + " unsatisfiable classes " + empty);
        } finally {
            r.dispose();
        }
        System.out.println("PASS " + name + " | documents " + o.getImportsClosure().size()
                + " | axioms " + union(o).size() + (dl.isInProfile() ? " | OWL 2 DL" : " | profile findings above")
                + " | consistent, no unsatisfiable named classes");
    }

    static void annotate(OWLOntology o, String key, String value) {
        var m = o.getOWLOntologyManager();
        var f = m.getOWLDataFactory();
        var p = f.getOWLAnnotationProperty(IRI.create(key));
        m.applyChange(new AddOntologyAnnotation(o, f.getOWLAnnotation(p, f.getOWLLiteral(value, "en"))));
    }

    // Generate a fresh standalone development artifact. Release mode checks the real staged file instead.
    static void merge(Path output, Set<OWLAxiom> expected) throws Exception {
        var m = OWLManager.createOWLOntologyManager();
        var o = m.createOntology(expected, IRI.create(BASE + "CommonCoreOntologiesMerged"));
        annotate(o, "http://www.w3.org/2000/01/rdf-schema#label", "Common Core Ontologies Merged");
        annotate(o, "http://www.w3.org/2002/07/owl#versionInfo", "Development build for review only");
        annotate(o, "http://purl.org/dc/terms/rights", "CUBRC Inc., see the CCO license. BFO 2020 is included under CC BY 4.0.");
        annotate(o, "http://purl.org/dc/terms/license", "https://github.com/CommonCoreOntology/CommonCoreOntologies/blob/master/LICENSE");
        annotate(o, "http://www.w3.org/2000/01/rdf-schema#comment", "BFO 2020 contributors, http://purl.obolibrary.org/obo/bfo/2020/bfo-core.ttl, https://creativecommons.org/licenses/by/4.0/");
        var format = new TurtleDocumentFormat();
        format.setAddMissingTypes(false);
        format.setPrefix("cco:", BASE);
        format.setPrefix("obo:", "http://purl.obolibrary.org/obo/");
        format.setPrefix("skos:", "http://www.w3.org/2004/02/skos/core#");
        format.setPrefix("dcterms:", "http://purl.org/dc/terms/");
        m.saveOntology(o, format, IRI.create(output.toFile()));
    }

    static OWLOntology standalone(Path file) throws Exception {
        var m = OWLManager.createOWLOntologyManager();
        m.getIRIMappers().clear();
        m.getIRIMappers().add(i -> {throw new IllegalStateException("Unexpected import " + i);});
        var o = m.loadOntologyFromOntologyDocument(file.toFile());
        require(o.getOntologyID().getOntologyIRI().get().toString().equals(BASE + "CommonCoreOntologiesMerged")
                && o.getImportsDeclarations().isEmpty(), "Incorrect merged identity or imports");
        return o;
    }

    static void preparePreview(Path dir, Path output, Set<OWLAxiom> expected) throws Exception {
        require(!Files.exists(output, LinkOption.NOFOLLOW_LINKS), "Temporary merge must be new");
        Path input = dir.resolve("CommonCoreOntologiesMerged.ttl");
        if (Files.isRegularFile(input)) {
            var actual = standalone(input).getAxioms();
            if (actual.equals(expected)) {
                Files.copy(input, output);
                System.out.println("Standalone matches modular closure. Reusing the supplied file.");
                return;
            }
            var missing = new HashSet<>(expected);
            missing.removeAll(actual);
            var extra = new HashSet<>(actual);
            extra.removeAll(expected);
            System.out.println("REVIEW ONLY stale standalone | missing " + missing.size()
                    + " | extra " + extra.size() + " axioms");
        } else {
            System.out.println("REVIEW ONLY no standalone file supplied");
        }
        System.out.println("Using a temporary standalone for review. Regenerate and validate before release.");
        merge(output, expected);
    }

    static void compare(Path file, Set<OWLAxiom> expected) throws Exception {
        var o = standalone(file);
        var actual = o.getAxioms();
        for (var pair : List.of(List.of(expected, actual), List.of(actual, expected))) {
            var delta = new HashSet<>(pair.get(0));
            delta.removeAll(pair.get(1));
            require(delta.isEmpty(), "Standalone file " + (pair.get(0) == expected ? "missing " : "added ")
                    + delta.size() + " axioms " + delta.stream().limit(3).collect(Collectors.toList()));
        }
        check("CommonCoreOntologiesMerged.ttl", o);
    }

    public static void main(String[] args) throws Exception {
        require(args.length > 0, "Supply at least one package");
        boolean prepare = args[0].equals("--merge-review");
        review = prepare || args[0].equals("--review");
        int first = prepare ? 2 : review ? 1 : 0;
        require(args.length > first, "Missing Core");
        Set<OWLAxiom> base = null;
        for (int i = first; i < args.length; i++) {
            Path dir = Path.of(args[i]).toAbsolutePath().normalize();
            String entry = Files.exists(dir.resolve("Bundle.ttl")) ? "Bundle.ttl" : "AllCoreOntology.ttl";
            var o = load(dir, entry);
            String name = dir.getFileName().toString();
            if (i == first) {
                require(name.equals("Core") && entry.equals("AllCoreOntology.ttl")
                        && o.getImportsClosure().size() == 13, "Missing core");
                base = union(o);
                if (prepare) {
                    preparePreview(dir, Path.of(args[1]).toAbsolutePath().normalize(), base);
                    continue; // build.py checks the resulting archive in a separate invocation.
                }
                compare(dir.resolve("CommonCoreOntologiesMerged.ttl"), base);
            } else if (entry.equals("Bundle.ttl")) {
                require(union(o).containsAll(base), "Missing core axioms");
            } else {
                require(o.getImportsClosure().size() == 13 && union(o).equals(base), "Mapping changed CCO");
            }
            check(name, o);
        }
    }
}
