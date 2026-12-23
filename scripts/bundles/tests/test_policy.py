"""Run from the unpacked project. Uses in-memory decisions for failure tests only."""

import copy
import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import build as b


class ReleaseBoundary(unittest.TestCase):
    def setUp(self):
        self.meta = dict(
            id="QUDT",
            closure=["Core", "BFO", "QUDT"],
            version=b.VER,
            filename=b.PACKAGE + "QUDT.zip",
            build="local-preview",
            tests="passed",
            testedDigest="1" * 64,
            sha256="1" * 64,
        )
        self.side = b.encode(self.meta)
        h = self.meta["sha256"]
        self.choice = dict(
            state="approved",
            approval="https://example.invalid/review",
            maintainer="test",
            manifestSHA256=b.digest(self.side),
            approvedDigest=h,
            semanticReview=dict(
                packageSHA256=h,
                evidence="https://example.invalid/results",
                isolatedSources=True,
                mappingScope=True,
                positiveCases=True,
                negativeCases=True,
                roundTrip=True,
                licenseReview=True,
            ),
        )

    def synthetic(self):
        self.meta.update(build="candidate", date="2099-01-01")
        self.side = b.encode(self.meta)
        self.choice["manifestSHA256"] = b.digest(self.side)

    def test_preview(self):
        with self.assertRaisesRegex(ValueError, "Draft"):
            b.evidence(self.meta, self.choice, self.side)

    def test_digest_binding(self):
        self.synthetic()
        for key in ("approvedDigest", "manifestSHA256"):
            with self.subTest(key=key), self.assertRaisesRegex(ValueError, "match"):
                b.evidence(self.meta, {**self.choice, key: "0" * 64}, self.side)

    def test_checks(self):
        self.synthetic()
        for k, v in self.choice["semanticReview"].items():
            d = copy.deepcopy(self.choice)
            d["semanticReview"][k] = False if isinstance(v, bool) else ""
            with self.subTest(key=k), self.assertRaises(ValueError):
                b.evidence(self.meta, d, self.side)

    def test_pending(self):
        self.synthetic()
        with self.assertRaises(ValueError):
            b.evidence(self.meta, {**self.choice, "state": "pending"}, self.side)

    def test_no_substitution(self):
        self.synthetic()
        self.meta["closure"].append("UnitsOfMeasure")
        with self.assertRaisesRegex(ValueError, "profile"):
            b.evidence(self.meta, self.choice, self.side)

    def test_rows(self):
        self.assertEqual(b.choose(["QUDT"]), ["Core", "QUDT"])
        self.assertEqual(b.PROFILES["QUDT"]["parts"], ["Core", "BFO", "QUDT"])
        for value in (["QUDT", "QUDT"], ["Core+QUDT"], ["../path"], ["Any"]):
            with self.assertRaises(ValueError):
                b.choose(value)

    def test_unsafe_members(self):
        for name in ("../x", "/absolute", "x/./a", "x//name", "x\\name"):
            with self.assertRaises(ValueError):
                b.safe(name)


from tempfile import TemporaryDirectory

import prepare
import release_assets as publish
from rdflib import OWL, Graph


class ExportChecks(unittest.TestCase):
    def test_default_is_core(self):
        self.assertEqual(b.choose(None), ["Core"])
        self.assertEqual(
            b.choose(["AdministrativeRegions", "UnitsOfMeasure"]),
            ["Core", "UnitsOfMeasure", "AdministrativeRegions"],
        )
        self.assertEqual(b.PROFILES["Core"]["parts"], ["Core", "BFO"])
        self.assertEqual(len(b.PROFILES), 14)

    def test_no_bridges_in_core(self):
        with self.assertRaisesRegex(ValueError, "verified bridge"):
            b.external("GistMeasurements", None)

    def test_release_preparation(self):
        data = b.raw(b.HERE.parents[1] / "src/cco-merged" / b.ALL)
        result = prepare.stamp(b.ALL, data, "2099-01-01")
        a = Graph().parse(data=data, format="turtle")
        c = Graph().parse(data=result, format="turtle")
        for g in (a, c):
            g.remove((None, OWL.versionInfo, None))
            g.remove((None, OWL.versionIRI, None))
        self.assertEqual(set(a), set(c))

    def test_default_no_actions_or_previews(self):
        with self.assertRaisesRegex(ValueError, "Missing approved Core"):
            b.public_catalog([], None, None, "2099-01-01")
        with self.assertRaisesRegex(ValueError, "Test fixtures"):
            publish.upload(
                [],
                [{"approval": "https://example.invalid/decision"}],
                1,
                lambda cmd: self.fail("Called GitHub"),
            )

    def test_real_release_never_modified(self):
        def read_only(cmd):
            self.assertEqual(cmd[1], "api")
            return b.encode(dict(id=123, draft=False, tag_name="v3.0", assets=[]))

        with self.assertRaisesRegex(ValueError, "unpublished"):
            publish.upload([], [], 123, read_only)

    def test_draft_retry_no_overwrite(self):
        with TemporaryDirectory() as tmp:
            target = Path(tmp) / "CCO-3.0-Core.zip"
            target.write_bytes(b"payload")
            remote = dict(id=123, draft=True, tag_name="v3.0", assets=[])
            uploads = []

            def fake(cmd):
                if cmd[1] == "api":
                    return b.encode(remote)
                self.assertEqual(cmd[1:4], ["release", "upload", "v3.0"])
                self.assertNotIn("--clobber", cmd)
                remote["assets"].append(
                    dict(
                        name=target.name,
                        state="uploaded",
                        size=7,
                        digest="sha256:" + b.digest(b"payload"),
                    )
                )
                uploads.append(cmd)

            publish.upload([target], [], 123, fake)
            publish.upload([target], [], 123, fake)
            self.assertEqual(len(uploads), 1)
            target.write_bytes(b"changed")
            with self.assertRaisesRegex(ValueError, "digest"):
                publish.upload([target], [], 123, fake)
            self.assertEqual(len(uploads), 1)


if __name__ == "__main__":
    unittest.main()
