"""Check the approved inventory and index the actual files, offline."""

import hashlib
import json
import re
import zipfile
from pathlib import Path
from urllib.parse import urlsplit

from index_terms import extract, turtle

P = Path(__file__).resolve().parent
S = P.parents[1] / "config/bundles"
ROOT = "https://github.com/CommonCoreOntology/CommonCoreOntologies/releases/download/"
FILENAMES = ["AllCoreOntology.ttl", "CommonCoreOntologiesMerged.ttl"]


def require(ok, msg):
    if not ok:
        raise ValueError(msg)


def secure(url):
    x = urlsplit(url)
    return (
        x.scheme == "https"
        and x.hostname
        and not (x.username or x.password or any(c.isspace() for c in url))
    )


EXTRACTS = set(
    "UnitsOfMeasure AdministrativeRegions LandUseAndSettlement SpatialReferenceCatalog SpecializedGeometryAndFrames WKTCompatibility Barcode FamilialRelations ModalRelations".split()
)


def digest(v):
    return isinstance(v, str) and bool(re.fullmatch("[a-f0-9]{64}", v))


def validate(d):
    ver = d["version"]
    require(bool(re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", ver)), "Version")
    official = json.loads((S / "upstream-releases.json").read_text())
    require(d["pins"].keys() == official.keys(), "Missing official releases")
    for k, v in official.items():
        require(
            all(d["pins"][k][f] == value for f, value in v.items()), "Changed official release for " + k
        )
        if "standard" in d["pins"][k]:
            require(secure(d["pins"][k]["standard"]), "Standard URL")
    ids = {}
    for p in d["profiles"]:
        key = p["id"]
        require(re.fullmatch("[A-Za-z0-9]+", key) and key not in ids, "Invalid or duplicate profile")
        for field in ["name", "kind", "task", "note", "icon", "keywords"]:
            require(isinstance(p[field], str) and p[field].strip(), "Missing " + field)
        require(
            p["parts"][:2] == ["Core", "BFO"] and set(p["parts"]) <= d["sources"].keys(),
            "Missing inventory",
        )
        rest = p["parts"][2:]
        if key == "Core":
            require(p["kind"] == "core" and not rest, "Core must contain only CCO and BFO")
        elif p["kind"] == "external":
            required = {
                "RCC8": "GeoSPARQL",
                "GeoSPARQL": "GeoSPARQL",
                "GistMeasurements": "Gist",
                "QUDT": "QUDT",
            }
            require(key in required and rest == [required[key]], "Wrong external release")
        else:
            require(p["kind"] == "extract" and rest and set(rest) <= EXTRACTS, "Invalid CCO extract")
        require(len(p["parts"]) == len(set(p["parts"])), "Duplicate component")
        require(
            not set(p).intersection({"url", "download", "filename"}), "No unapproved URLs in proposals"
        )
        ids[key] = p
    require(bool(ids), "No profiles")
    seen = set()
    for a in d["published"]:
        key = a["id"]
        require(key in ids and key not in seen, "Invalid release profile")
        seen.add(key)
        require(a["version"] == ver and a["state"] == "approved", "Unapproved version")
        require(a["maintainer"].strip() and secure(a["approval"]), "Stewardship")
        require(a["entryPoints"] == FILENAMES, "Both canonical filenames are required")
        require(
            a["filename"] == f"CCO-{ver}-{key}.zip" and a["url"] == ROOT + f"v{ver}/" + a["filename"],
            "Wrong asset",
        )
        require(a["manifest"] == a["url"][:-4] + ".manifest.json", "Manifest URL")
        require(bool(re.fullmatch("[a-f0-9]{64}", a["sha256"])), "Missing SHA-256")
        require(
            a["tests"] == "passed" and a["closure"] == ids[key]["parts"],
            "Unverified or unexpected components",
        )
        require(
            a["approvedDigest"] == a["sha256"] == a["testedDigest"], "Different approved or tested bytes"
        )
        require(a["components"].keys() == set(ids[key]["parts"]), "Wrong component set")
        require(
            set(a["coreFiles"]) == set(FILENAMES) and all(map(digest, a["coreFiles"].values())),
            "Missing core file pins",
        )
        for component, spec in a["components"].items():
            require(
                re.fullmatch(r"(?:[0-9]+(?:[.-][0-9]+)*|[0-9a-f]{40})", spec["version"]),
                "Missing component pin",
            )
            files = spec["files"]
            require(
                files and all(n.endswith(".ttl") and digest(h) for n, h in files.items()),
                "Missing component files",
            )
            if component == "Core":
                require(
                    spec["version"] == ver and files == {FILENAMES[1]: a["coreFiles"][FILENAMES[1]]},
                    "Wrong core",
                )
            elif component in d["pins"]:
                pin = d["pins"][component]
                require(
                    spec["official"] is True
                    and spec["version"] == pin["version"]
                    and spec["tag"] == pin["tag"]
                    and spec["release"] == pin["url"],
                    "Official release required for " + component,
                )
            else:
                require(component in EXTRACTS and spec["reviewedExtract"] is True, "Unreviewed extract")
            require(spec["steward"].strip() and secure(spec["evidence"]), "Missing component review")
    require(not seen or "Core" in seen, "Include the approved core as the reference package")
    require(
        list(ids)[0] == "Core" and (not seen or list(ids) == [a["id"] for a in d["published"]]),
        "Core must be first and rows must match approvals",
    )
    return d


def sha(data):
    return hashlib.sha256(data).hexdigest()


def check_publisher_inputs(d, lock):
    """Require the pinned publisher files as well as the board's independent reference."""
    expected = json.loads((S / "reference-inputs.json").read_text())
    active = {k for item in d["published"] for k in item["components"]}
    for k, spec in expected.items():
        if k not in active:
            continue
        ref = lock["upstream"][k]
        require(
            ref["version"] == spec["version"] and ref.get("asset") == spec["asset"],
            "Wrong publisher asset for " + k,
        )
        require(
            sorted(spec["members"].values()) == sorted(ref["files"].values()),
            "Expected exact release member digests for " + k,
        )
    for record in d["published"]:
        if record["id"] in ("GistMeasurements", "QUDT"):
            report = record.get("semanticReview", {})
            require(
                report.get("packageSHA256") == record["sha256"] and secure(report.get("evidence", "")),
                "Missing mapping review for " + record["id"],
            )
            require(
                all(
                    report.get(f) is True
                    for f in (
                        "isolatedSources",
                        "mappingScope",
                        "positiveCases",
                        "negativeCases",
                        "roundTrip",
                        "licenseReview",
                    )
                ),
                "Incomplete mapping review",
            )


def verify_files(d, assets, lock, parser=turtle):
    """Read only approved assets. Compare all shared files with independent release evidence."""
    ids = {p["id"]: p for p in d["profiles"]}
    require(lock["version"] == d["version"], "Incorrect reference lock")
    reference = lock["coreFiles"]
    modules = [n for n in reference if n not in FILENAMES]
    require(
        set(FILENAMES) <= set(reference)
        and len(modules) == 12
        and all(n.endswith(".ttl") for n in modules),
        "Expected eleven modules and BFO in the modular copy",
    )
    known = {}
    index = {}
    for a in d["published"]:
        profile = ids[a["id"]]
        bundle = assets / a["filename"]
        require(sha(bundle.read_bytes()) == a["sha256"], "ZIP digest does not match approval")
        m = json.loads((assets / (bundle.stem + ".manifest.json")).read_text())
        for field in ["id", "version", "entryPoints", "sha256", "components", "closure", "coreFiles"]:
            require(m[field] == a[field], "Manifest disagrees on " + field)
        with zipfile.ZipFile(bundle) as z:
            names = z.namelist()
            require(len(names) == len(set(n.casefold() for n in names)), "Duplicate entry")
            for ent in z.infolist():
                n = ent.filename
                require(
                    "\\" not in n
                    and ":" not in n
                    and not n.startswith("/")
                    and not {"", ".", ".."}.intersection(n.rstrip("/").split("/")),
                    "Unsafe ZIP path",
                )
                require((ent.external_attr >> 16) & 0o170000 != 0o120000, "Unexpected symlink")

            def read(n):
                require(n in names and z.getinfo(n).file_size > 0, "Missing or empty " + n)
                return z.read(n)

            for n, h in reference.items():
                require(sha(read(n)) == h, "Altered shared file " + n)
            require(a["coreFiles"] == {n: reference[n] for n in FILENAMES}, "Inconsistent core hashes")
            covered = set(reference)
            if profile["kind"] == "extract":
                read("Bundle.ttl")
                covered.add("Bundle.ttl")
            if profile["kind"] == "external":
                read("README.md")
                mappings = [
                    n
                    for n in names
                    if n.startswith("mappings/") and n.endswith((".ttl", ".rq", ".sparql", ".csv"))
                ]
                require(mappings and all(read(n) for n in mappings), "No mapping supplied")
                covered.update(mappings)
                if a["id"] in ["RCC8", "QUDT"]:
                    require(
                        any(
                            n.startswith("queries/") and n.endswith((".rq", ".sparql")) and read(n)
                            for n in names
                        ),
                        "Missing promised queries",
                    )
            for key, spec in a["components"].items():
                files = spec["files"]
                if key in d["pins"]:
                    pin = d["pins"][key]
                    record = lock["upstream"][key]
                    require(
                        all(record[k] == pin[k] for k in ("tag", "version", "url"))
                        and files == record["files"],
                        "Different official input for " + key,
                    )
                    if key == "BFO":
                        require(len(files) == 1 and set(files) <= set(modules), "Missing BFO from core")
                if key not in ("Core", "BFO"):
                    require(not covered.intersection(files), "Component collides with another file")
                covered.update(files)
                require(all(sha(read(n)) == h for n, h in files.items()), "Component byte mismatch")
                signature = spec["version"], files
                if key in known:
                    require(known[key] == signature, "Conflicting shared component " + key)
                    continue
                known[key] = signature
                rows = extract(t for n in files for t in parser(read(n)))
                require(rows, "No labeled entities in " + key)
                if key == "GeoSPARQL":
                    required = {
                        "geo:rcc8" + suffix
                        for suffix in ("dc", "ec", "po", "eq", "tpp", "tppi", "ntpp", "ntppi")
                    }
                    require(
                        required <= {r[0] for r in rows if r[2] == "Relation"},
                        "Incomplete RCC8 vocabulary",
                    )
                index[key] = rows
            require(
                all(
                    n in covered
                    for n in names
                    if n.lower().endswith((".ttl", ".owl", ".rdf", ".nt", ".trig", ".jsonld", ".nq"))
                ),
                "Unlisted ontology input",
            )
    # CCO's Event Ontology supplies Process Profile under a BFO identifier.
    # Deduplicate only terms actually present in the bundled BFO release.
    if "Core" in index:
        bfo_terms = {r[0] for r in index["BFO"]}
        index["Core"] = [r for r in index["Core"] if r[0] not in bfo_terms]
        require(index["Core"], "No independent Core terms")
    return index
