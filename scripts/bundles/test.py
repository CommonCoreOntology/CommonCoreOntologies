"""Fast structural and negative tests against this checkout. The build adds OWL tests."""
from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase, main
from xml.etree import ElementTree as ET

import build


class PackageTests(TestCase):
    @classmethod
    def setUpClass(cls):
        cls.base = build.read_sources(build.ROOT, ())
        cls.files, cls.manifest = build.package(cls.base, [], None)

    def test_eleven_modules(self):
        self.assertEqual(len(self.manifest["modules"]), 11)
        self.assertEqual(self.manifest["entry"], build.ALL)
        self.assertEqual(len(self.manifest["documents"]), 13)
        self.assertEqual(self.manifest["extracts"], [])
        self.assertEqual({k for k in self.files if k.endswith(".ttl")},
                         build.MODULES | {build.ALL, "bfo-core.ttl"})

    def test_exact_catalog(self):
        xml = ET.fromstring(self.files[build.CATALOG])
        rows = {x.attrib["name"]: x.attrib["uri"] for x in xml}
        self.assertEqual(len(xml), 26)
        self.assertEqual(rows, self.base[2])
        for n in rows.values():
            self.assertIn(n, self.files)
            self.assertEqual(n, Path(n).name)
        self.assertEqual(rows[build.BFO_VERSION], "bfo-core.ttl")

    def test_no_unresolved_imports(self):
        lookup = self.base[2].copy()
        del lookup[build.BASE + "UnitsOfMeasureOntology"]
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            build.closure(build.ALL, lookup, self.base[1])

    def test_distinct_versions(self):
        with self.assertRaisesRegex(ValueError, "mismatched"):
            build.metadata(build.ALL, self.files[build.ALL], "99.2", "2099-01-01", True)
        with self.assertRaisesRegex(ValueError, "both"):
            build.verify_release(build.ROOT, "99.2", None)

    def test_wrong_module(self):
        with self.assertRaisesRegex(ValueError, "Wrong ontology IRI"):
            build.metadata(build.ALL, self.files["UnitsOfMeasureOntology.ttl"], None, None, True)

    def test_selection(self):
        with TemporaryDirectory() as name:
            root = Path(name)
            for item in (*build.EXTRACTS, "independent-review", "other-mapping"):
                (root / "src/cco-extracts" / item).mkdir(parents=True)
            keys, profiles = build.select(root, [], True)
            self.assertEqual(set(keys), set(build.EXTRACTS))
            self.assertIn(("geospatial", "measurement-unit-catalog"), profiles)
            self.assertEqual(len(profiles), 8)
            with self.assertRaisesRegex(ValueError, "Duplicate"):
                build.select(root, ["barcode", "barcode"], False)
            with self.assertRaisesRegex(ValueError, "Missing"):
                build.raw(root / "src/cco-extracts/geospatial/GeospatialExtensionOntology.ttl")

    def test_checksums_and_readback(self):
        with TemporaryDirectory() as name:
            folder = Path(name)
            one, two = folder / "one.zip", folder / "two.zip"
            for out in (one, two):
                build.write_zip(out, self.files, out.with_suffix(""))
            self.assertEqual(one.read_bytes(), two.read_bytes())
            hashes = {n: build.digest(b) for n, b in self.files.items()
                      if n not in ("manifest.json", "SHA256SUMS")}
            self.assertEqual(hashes, self.manifest["sha256"])
            self.assertEqual(build.checksum({k: v for k, v in self.files.items() if k != "SHA256SUMS"}),
                             self.files["SHA256SUMS"])

    def test_declared_extract(self):
        # A small local ontology exercises the wrapper before any extract PR lands.
        key = "barcode"
        n = build.EXTRACTS[key][0]
        iri = build.BASE + "BarcodeOntology"
        data = (f"<{iri}> a <{build.OWL.Ontology}> ; "
                f"<{build.OWL.versionIRI}> <{build.BASE}2099-01-01/BarcodeOntology> ; "
                f'<{build.OWL.versionInfo}> "Version 1.0" .').encode()
        _, _, record = build.metadata(n, data, None, None, False)
        files, records, lookup = (x.copy() for x in self.base)
        files[n] = data
        records[n] = record
        lookup.update({iri: n, record["version_iri"]: n})
        payload, info = build.package((files, records, lookup), [key], None)
        recipe = build.Graph().parse(data=payload["Bundle.ttl"], format="turtle")
        self.assertEqual({str(v) for v in recipe.objects(None, build.OWL.imports)},
                         {build.BASE + "AllCoreOntology", iri})
        self.assertEqual(info["entry"], "Bundle.ttl")
        self.assertEqual(payload[build.ALL], self.files[build.ALL])
        self.assertNotIn(n, self.files)
        record["imports"] = ["https://example.org/missing"]
        with self.assertRaisesRegex(ValueError, "Unresolved"):
            build.package((files, records, lookup), [key], None)


if __name__ == "__main__":
    main()
