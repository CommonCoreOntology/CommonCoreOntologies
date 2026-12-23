"""Offline structural and failure tests. check.py adds OWLAPI and HermiT checks."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from xml.etree import ElementTree as ET

import build
import check
import geoview
import sourcefiles as src


class PackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.root = Path(__file__).resolve().parents[2]
        cls.base = src.read_sources(cls.root, ())
        cls.inputs = build.collect(cls.root, ["Core"])
        cls.files, cls.manifest = build.package("Core", cls.inputs, None)

    def test_eleven_modules(self):
        self.assertEqual(self.manifest["closure"], ["Core", "BFO"])
        self.assertEqual(self.manifest["open"], src.ALL)
        self.assertEqual(self.manifest["entryPoints"], [src.ALL, src.MERGED])
        self.assertEqual({k for k in self.files if k.endswith(".ttl")},
                         {"modules/" + n for n in src.MODULES} | {src.ALL, src.MERGED, build.BFO})
        self.assertEqual(set(self.manifest["components"]), {"Core", "BFO"})

    def test_exact_catalog(self):
        xml = ET.fromstring(self.files[src.CATALOG])
        rows = {x.attrib["name"]: x.attrib["uri"] for x in xml}
        self.assertEqual(len(xml), 26)
        self.assertEqual(rows, {iri: n if n == src.ALL else "modules/" + n
                                for iri, n in self.base[2].items()})
        for n in rows.values():
            self.assertIn(n, self.files)
        self.assertEqual(rows[src.BFO_VERSION], build.BFO)

    def test_no_unresolved_imports(self):
        lookup = self.base[2].copy()
        del lookup[src.BASE + "UnitsOfMeasureOntology"]
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            src.closure(src.ALL, lookup, self.base[1])
        with self.assertRaisesRegex(ValueError, "duplicate"):
            build.aliases({"a.ttl": [src.BFO], "b.ttl": [src.BFO]})

    def test_distinct_versions(self):
        with self.assertRaisesRegex(ValueError, "mismatched|Development metadata"):
            src.metadata(src.ALL, self.files[src.ALL], "99.2", "2099-01-01", True)
        with self.assertRaisesRegex(ValueError, "both"):
            src.verify_release(self.root, "99.2", None)

    def test_wrong_module(self):
        with self.assertRaisesRegex(ValueError, "Wrong ontology IRI"):
            src.metadata(src.ALL, self.files["modules/UnitsOfMeasureOntology.ttl"], None, None, True)

    def test_default_and_selection(self):
        self.assertEqual(build.choose(None), ["Core"])
        self.assertEqual(build.choose(["Barcode"]), ["Core", "Barcode"])
        self.assertEqual(build.choose(["Standard"]), ["Core", "Standard"])
        for invalid in (["Barcode", "Barcode"], ["ARGO"], ["MilitaryRanks"]):
            with self.assertRaises(ValueError):
                build.choose(invalid)

    def test_source_availability(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            extracts = root / "src/cco-extracts"
            for item in ("independent-review", "other-mapping"):
                (extracts / item).mkdir(parents=True)
            self.assertEqual(check.available(root), ([], ["Core"]))
            (extracts / "geospatial").mkdir()
            self.assertEqual(set(check.available(root)[1]), {"Core", *geoview.GROUPS})
            with self.assertRaisesRegex(ValueError, "Missing"):
                src.raw(extracts / "geospatial/GeospatialExtensionOntology.ttl")
            for item in src.EXTRACTS:
                (extracts / item).mkdir(exist_ok=True)
            keys, profiles = check.available(root)
            self.assertEqual(set(keys), set(src.EXTRACTS))
            self.assertEqual(set(profiles), {"Core", "Standard", *build.COPIES, *geoview.GROUPS})
            self.assertEqual(len(profiles), 10)

    def test_checksums_and_readback(self):
        with TemporaryDirectory() as name:
            folder = Path(name)
            one, two = folder / "one.zip", folder / "two.zip"
            for out in (one, two):
                recovered = out.with_suffix("")
                digest = build.archive(out, self.files, recovered)
                self.assertEqual(digest, src.digest(out.read_bytes()))
                self.assertEqual(build.folder(recovered), self.files)
            self.assertEqual(one.read_bytes(), two.read_bytes())
            self.assertEqual(build.shas(self.files), self.manifest["files"])
            self.assertEqual(src.checksum({k: v for k, v in self.files.items() if k != "SHA256SUMS"}),
                             self.files["SHA256SUMS"])

    def test_unsafe_archive_names(self):
        for name in ("../escape.ttl", "/absolute.ttl", "dir/../escaped.ttl", "dir\\a.ttl"):
            with self.assertRaises(ValueError):
                build.safe(name)

    def test_declared_extract(self):
        # A small local ontology exercises the wrapper before the first extract lands.
        n = src.EXTRACTS["barcode"][0]
        iri = src.BASE + "BarcodeOntology"
        data = (f"<{iri}> a <{src.OWL.Ontology}> ; "
                f"<{src.OWL.versionIRI}> <{src.BASE}2099-01-01/BarcodeOntology> ; "
                f'<{src.OWL.versionInfo}> "Version 1.0" .').encode()
        _, _, record = src.metadata(n, data, None, None, False)
        shared, docs, _, supplies, lock, license, notice = self.inputs
        groups = {"Barcode": ("extracts/" + n, data, [iri, record["version_iri"]])}
        inputs = shared, docs, groups, supplies, lock, license, notice
        payload, info = build.package("Barcode", inputs, None)
        recipe = src.Graph().parse(data=payload["Bundle.ttl"], format="turtle")
        self.assertEqual({str(v) for v in recipe.objects(None, src.OWL.imports)},
                         {src.BASE + "AllCoreOntology", iri})
        self.assertEqual(info["open"], "Bundle.ttl")
        self.assertEqual(info["closure"], ["Core", "BFO", "Barcode"])
        self.assertEqual(payload["extracts/" + n], data)
        for name in shared:
            self.assertEqual(payload[name], self.files[name])
        self.assertNotIn("extracts/" + n, self.files)
        record["imports"] = ["https://example.org/missing"]
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            src.closure(n, self.base[2], {**self.base[1], n: record})


if __name__ == "__main__":
    main()
