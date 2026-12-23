"""Run with python3 -B test_geoview.py path/to/src/cco-extracts/geospatial."""

import shutil
import sys
import tempfile
import unittest
from pathlib import Path

from geoview import CURATOR, GROUPS, IMPORTS, SOURCE, split
from rdflib import Graph, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF


class ViewTests(unittest.TestCase):
    def setUp(self):
        tmp = tempfile.TemporaryDirectory()
        self.addCleanup(tmp.cleanup)
        self.folder = Path(tmp.name)
        self.ttl = self.folder / "GeospatialExtensionOntology.ttl"
        self.csv = self.folder / "terms.csv"
        for dest in (self.ttl, self.csv):
            shutil.copyfile(source / dest.name, dest)

    def test_regrouping(self):
        parts = split(self.folder, "3.0")
        self.assertEqual(parts, split(self.folder, "3.0"))
        self.assertEqual(set(parts), set(GROUPS))
        original = Graph().parse(data=self.ttl.read_bytes(), format="turtle")
        original.remove((SOURCE, None, None))
        combined = Graph()
        seen = set()
        for key, data in parts.items():
            view = Graph().parse(data=data, format="turtle")
            iri = URIRef("urn:cco:bundle:3.0:" + key)
            self.assertEqual(set(view.subjects(RDF.type, OWL.Ontology)), {iri})
            self.assertEqual(set(view.objects(iri, OWL.imports)), IMPORTS)
            self.assertIn((iri, DCTERMS.rights, None), view)
            terms = set(view.subjects(CURATOR, SOURCE))
            self.assertEqual(len(terms), GROUPS[key][1])
            self.assertTrue(terms.isdisjoint(seen))
            seen |= terms
            view.remove((iri, None, None))
            combined += view
        self.assertEqual(len(seen), 27)
        self.assertTrue(isomorphic(original, combined))

    def test_spelling(self):
        extra = (
            b'\ncco:ont00000221 rdfs:comment "0001.2300"^^xsd:decimal, '
            b'"2026-12-22T10:12:13Z"^^xsd:dateTime .\n'
        )
        self.ttl.write_bytes(self.ttl.read_bytes() + extra)
        result = split(self.folder, "3.0")
        self.assertEqual([k for k, v in result.items() if extra in v], ["SpecializedGeometryAndFrames"])

    def test_dependency(self):
        self.ttl.write_bytes(
            self.ttl.read_bytes() + b"\ncco:ont00000221 rdfs:subClassOf cco:ont00000887 .\n"
        )
        with self.assertRaisesRegex(ValueError, "cross-group"):
            split(self.folder, "3.0")

    def test_wrong_inventory(self):
        self.csv.write_bytes(
            self.csv.read_bytes().replace(
                b",City,Class,Administrative Regions,", b",City,Class,Land Use and Settlement,"
            )
        )
        with self.assertRaises(ValueError):
            split(self.folder, "3.0")

    def test_unassigned_statement(self):
        self.ttl.write_bytes(self.ttl.read_bytes() + b"\ncco:ont00009999 a owl:Class .\n")
        with self.assertRaisesRegex(ValueError, "subjects"):
            split(self.folder, "3.0")

    def test_bad_version(self):
        with self.assertRaisesRegex(ValueError, "version"):
            split(self.folder, "../3.0")


if __name__ == "__main__":
    if len(sys.argv) != 2:
        raise SystemExit(__doc__)
    source = Path(sys.argv.pop())
    unittest.main(verbosity=2)
