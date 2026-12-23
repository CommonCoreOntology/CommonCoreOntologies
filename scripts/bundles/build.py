"""Build and validate CCO release packages. Never publish or edit the source tree."""

from __future__ import annotations

import argparse
import json
import os
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from pathlib import Path
from xml.etree import ElementTree as ET

HERE = Path(__file__).resolve().parent
CONFIG = HERE.parents[1] / "config/bundles"
import geoview
import validate_catalog as gate
from index_terms import PREF
from rdflib import OWL, RDF, RDFS, Graph, URIRef
from sourcefiles import (
    ALL,
    BASE,
    CATALOG,
    EXTRACTS,
    MERGED,
    MODULES,
    ROBOT_HASH,
    ROBOT_URL,
    checksum,
    digest,
    encode,
    need,
    raw,
    read_sources,
    verify_release,
)


def read(path):
    return json.loads(raw(path))


CAT = gate.validate(read(CONFIG / "catalog.json"))
VER = CAT["version"]
BFO = "modules/bfo-core.ttl"
PACKAGE = "CCO-" + VER + "-"
PROFILES = {p["id"]: p for p in CAT["profiles"]}
COPIES = {
    "UnitsOfMeasure": "measurement-unit-catalog",
    "Barcode": "barcode",
    "ModalRelations": "modal-relations",
    "FamilialRelations": "familial-relations",
}
BFO_SOURCE = "https://raw.githubusercontent.com/BFO-ontology/BFO-2020/e29b15ad8f21b9961048c809023a77daa794c7a0/21838-2/owl/bfo-core.ttl"
BFO_RELEASE = "128f5fe1dab7ee804a3037a836813e5953c846eeeefee883a47d5db0b37a106b"
CCO = "https://github.com/CommonCoreOntology/CommonCoreOntologies/"
WKT = "http://www.opengis.net/ont/geosparql#asWKT"
PUBLISHERS = read(CONFIG / "reference-inputs.json")
GEOLOCK = read(CONFIG / "geo-lock.json")


def choose(wanted):
    """Packages are approved as whole rows. Core is always built for the site."""
    if not wanted:
        return ["Core"]
    need(set(wanted) <= PROFILES.keys() and len(wanted) == len(set(wanted)), "Unknown or repeated choice")
    return [k for k in PROFILES if k in wanted or k == "Core"]


def safe(name):
    need(
        all(re.fullmatch("[A-Za-z0-9][A-Za-z0-9._+-]*", s) for s in name.split("/")),
        "Unexpected file path " + name,
    )


def folder(path):
    need(path.is_dir() and not path.is_symlink(), "Missing directory " + str(path))
    files = {}
    for f in sorted(path.rglob("*")):
        need(not f.is_symlink(), "Linked input " + str(f))
        if f.is_file():
            name = f.relative_to(path).as_posix()
            safe(name)
            files[name] = raw(f)
    return files


def shas(files):
    return {n: digest(data) for n, data in sorted(files.items())}


def archive(path, files, unpack):
    need(len(set(n.casefold() for n in files)) == len(files), "Path collision")
    with zipfile.ZipFile(path, "x") as z:
        for n, b in sorted(files.items()):
            safe(n)
            need(b, "Empty " + n)
            m = zipfile.ZipInfo(n)
            m.create_system = 3
            m.external_attr = 0o100644 << 16
            z.writestr(m, b, compress_type=zipfile.ZIP_DEFLATED, compresslevel=9)
    with zipfile.ZipFile(path) as z:
        need(z.namelist() == sorted(files), "Wrong archive inventory")
        for name, original in files.items():
            data = z.read(name)
            need(original == data, "Byte mismatch " + name)
            dst = unpack / name
            dst.parent.mkdir(parents=True, exist_ok=True)
            dst.write_bytes(data)
    return digest(raw(path))


def aliases(docs):
    root = ET.Element("catalog", xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog", prefer="public")
    lookup = {}
    for name, iris in docs.items():
        for iri in iris:
            need(iri and iri not in lookup, "Invalid or duplicate import " + str(iri))
            lookup[iri] = name
    for iri, name in sorted(lookup.items()):
        ET.SubElement(root, "uri", name=iri, uri=name)
    ET.indent(root)
    return ET.tostring(root, encoding="UTF-8", xml_declaration=True) + b"\n"


def compatibility(source):
    # The saved Standard row explicitly lists this historical declaration.
    # Repeat only two already asserted triples. There is no new data range.
    g = Graph().parse(data=source, format="turtle")
    p = URIRef(WKT)
    need((p, RDF.type, OWL.DatatypeProperty) in g, "Review WKT compatibility after the declaration moves")
    label = next(o for o in g.objects(p, RDFS.label) if o.language == "en")
    iri = "urn:cco:bundle:" + VER + ":WKTCompatibility"
    return iri, (
        f"<{iri}> a <{OWL.Ontology}> .\n<{WKT}> a <{OWL.DatatypeProperty}> .\n"
        f"<{WKT}> <{RDFS.label}> {label.n3()} .\n"
    ).encode()


def external(key, bridges):
    part = PROFILES[key]["parts"][2]
    need(
        bridges and bridges.is_dir() and not bridges.is_symlink(),
        "Provide a verified bridge input directory with --bridges",
    )
    files = folder(bridges / key)
    guide = files.pop("GUIDE.md").decode()
    notice = {"Gist": "LICENSE.txt", "QUDT": "LICENSE", "GeoSPARQL": "NOTICE.md"}[part]
    need(
        guide.strip() and files.get("external/" + part + "/" + notice),
        "Missing guide or upstream notice for " + key,
    )
    need(
        all(
            Path(n).suffix.lower()
            in (".ttl", ".rq", ".sparql", ".csv", ".md", ".txt", ".json", ".cff", "")
            for n in files
        ),
        "Unexpected bridge file type",
    )

    need(
        all(n.startswith(("external/" + part + "/", "mappings/", "queries/")) for n in files),
        "Unexpected content in " + key,
    )
    official = {n: b for n, b in files.items() if n.startswith("external/") and n.endswith(".ttl")}
    ref = GEOLOCK if part == "GeoSPARQL" else PUBLISHERS[part]
    wanted = (
        ref["files"]
        if part == "GeoSPARQL"
        else {"external/" + part + "/" + n: h for n, h in ref["members"].items()}
    )
    need(
        shas(official) == wanted and ref["version"] == CAT["pins"][part]["version"],
        "Publisher bytes differ " + key,
    )
    need(
        all(
            "owl:imports" not in b.decode()
            and not any(Graph().parse(data=b, format="turtle").triples((None, OWL.imports, None)))
            for n, b in files.items()
            if n.startswith("mappings/") and n.endswith(".ttl")
        ),
        "Unexpected mapping import",
    )
    return files, guide, {**CAT["pins"][part], "asset": ref["asset"], "files": wanted}


def collect(root, keys, stamp=None, bridges=None):
    parts = {part for k in keys for part in PROFILES[k]["parts"]}
    selected = {COPIES[k] for k in parts if k in COPIES}
    if set(geoview.GROUPS) & parts:
        selected.add("geospatial")
    version = VER if stamp else None
    merged = verify_release(root, version, stamp) if stamp else raw(root / "src/cco-merged" / MERGED)
    data, records, _ = read_sources(root, sorted(selected), version, stamp)
    shared = {ALL: data[ALL], MERGED: merged, BFO: data["bfo-core.ttl"]}
    shared.update({"modules/" + n: data[n] for n in sorted(MODULES)})
    bfo_hash = digest(shared[BFO])
    need(
        bfo_hash == BFO_RELEASE,
        "BFO differs from the recorded source. Reconcile the CCO dependency and the independent BFO pin before staging.",
    )
    docs = {n: [records[Path(n).name][k] for k in ("iri", "version_iri")] for n in shared if n != MERGED}
    views = geoview.split(root / "src/cco-extracts/geospatial", VER) if "geospatial" in selected else {}
    groups = {}
    for p in sorted(parts - {"Core", "BFO"}):
        if p in COPIES:
            name = EXTRACTS[COPIES[p]][0]
            groups[p] = (
                "extracts/" + name,
                data[name],
                [records[name][n] for n in ("iri", "version_iri")],
            )
        if p in views:
            groups[p] = ("extracts/" + p + ".ttl", views[p], ["urn:cco:bundle:" + VER + ":" + p])
        if p == "WKTCompatibility":
            iri, wkt = compatibility(data["GeospatialOntology.ttl"])
            groups[p] = ("extracts/LegacyWKT.ttl", wkt, [iri])
    pins = {"BFO": {**CAT["pins"]["BFO"], "files": {BFO: bfo_hash}}}
    pins["BFO"]["asset"] = BFO_SOURCE
    supplies = {}
    for key in keys:
        p = PROFILES[key]
        if p["kind"] == "external":
            part = p["parts"][2]
            files, guide, ref = external(key, bridges)
            need(part not in pins or pins[part] == ref, "External dependency changed")
            supplies[key] = (files, guide)
            pins[part] = ref
    lock = dict(
        version=VER,
        coreFiles=shas(shared),
        upstream=pins,
        extracts={p: {n: digest(b)} for p, (n, b, _) in groups.items()},
        mappings={
            k: shas({**files, "GUIDE.md": guide.encode()}) for k, (files, guide) in supplies.items()
        },
    )
    return shared, docs, groups, supplies, lock, data["LICENSE"], data["NOTICE.txt"]


def package(key, src, stamp):
    shared, docs, groups, supplies, lock, license, notice = src
    profile = PROFILES[key]
    draft = not stamp
    files = {**shared, "notices/LICENSE": license, "notices/NOTICE.txt": notice}
    routes = docs.copy()
    imports = [BASE + "AllCoreOntology"]
    parts = profile["parts"]
    specs = {}
    for part in parts:
        if part in lock["upstream"]:
            ref = lock["upstream"][part]
            specs[part] = dict(
                version=ref["version"],
                tag=ref["tag"],
                release=ref["url"],
                files=ref["files"],
                steward=ref["publisher"],
                official=(part != "BFO" or digest(shared[BFO]) == BFO_RELEASE),
                evidence=ref["url"],
            )
        elif part == "Core":
            specs[part] = dict(
                files={MERGED: digest(shared[MERGED])},
                version=VER,
                steward="CCO",
                evidence=CCO + "releases/tag/v" + VER,
            )
        else:
            n, b, iris = groups[part]
            files[n] = b
            routes[n] = iris
            imports.append(iris[0])
            srcname = COPIES.get(part, "geospatial")
            srcpath = (
                "src/cco-modules/GeospatialOntology.ttl"
                if part == "WKTCompatibility"
                else "src/cco-extracts/" + srcname
            )
            part_version = VER
            if part in ("Barcode", "FamilialRelations", "ModalRelations"):
                g = Graph().parse(data=b, format="turtle")
                versions = [str(v) for v in g.objects(URIRef(iris[0]), OWL.versionInfo)]
                match = (
                    re.fullmatch(r"(?:Version |v)?([0-9]+(?:[.-][0-9]+)*)", versions[0])
                    if len(versions) == 1
                    else None
                )
                need(match, "Missing version in " + part)
                part_version = match.group(1)
            specs[part] = dict(
                files={n: digest(b)},
                version=part_version,
                steward="CCO",
                evidence=CCO + "tree/v" + VER + "/" + srcpath,
            )
    if draft:
        for part in parts:
            if part not in CAT["pins"]:
                specs[part].pop("evidence", None)
                specs[part]["sourceStatus"] = "Local integration snapshot"

    files[CATALOG] = aliases(routes)
    lines = ["# " + profile["name"], ""]
    if draft:
        lines.extend(
            [
                "**Local preview of proposed changes.** These files preserve development headers. Keep them separate from released versions.",
                "",
            ]
        )
    guide = ""
    if profile["kind"] == "extract":
        files["Bundle.ttl"] = (
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n[] a owl:Ontology ;\n   owl:imports "
            + ",\n               ".join("<" + i + ">" for i in imports)
            + " .\n"
        ).encode()
        lines += [
            "**Open Bundle.ttl.** It loads the eleven CCO modules and BFO together with the following selection.",
            "",
        ]
        lines += ["- " + CAT["sources"][p] for p in parts[2:]]
        if set(parts) & geoview.GROUPS.keys():
            lines += [
                "",
                "The geographic files contain selections from the Geospatial Extension Ontology. They keep the original term identifiers and curation annotations.",
            ]
        if key == "Standard":
            lines += [
                "",
                "The earlier map declaration is also present in this version of Core. Repeating it adds no new constraint.",
            ]
    else:
        lines += ["**Open AllCoreOntology.ttl** to load the eleven modules and BFO."]
        if key in supplies:
            extras, guide = supplies[key]
            files.update(extras)
            lines += [
                "",
                "The external vocabulary and mapping are separate. Loading CCO leaves them out of its OWL imports. See the worked example below.",
            ]
    lines += [
        "",
        "## Loading Core",
        "",
        "Keep this folder together. Use the adjacent catalog-v001.xml to resolve imports locally. For Core alone, open AllCoreOntology.ttl or open CommonCoreOntologiesMerged.ttl as a standalone file. Choose one form per project.",
        "",
        "CCO and BFO notices are in the notices folder. Check the included files with \u0060shasum -a 256 -c SHA256SUMS\u0060 from this directory.",
        "",
    ]
    if guide:
        lines.append(guide.strip() + "\n")
    files["README.md"] = "\n".join(lines).encode()
    files["SHA256SUMS"] = checksum(files)
    meta = dict(
        id=key,
        version=VER,
        entryPoints=[ALL, MERGED],
        closure=parts,
        components=specs,
        coreFiles={k: digest(shared[k]) for k in (ALL, MERGED)},
        filename=PACKAGE + key + ".zip",
        open="Bundle.ttl" if profile["kind"] == "extract" else ALL,
        date=stamp,
        build="candidate" if stamp else "local-preview",
        files=shas(files),
    )
    return files, meta


def run_checks(keys, work, robot, review=False):
    need(digest(raw(robot)) == ROBOT_HASH, "Expected ROBOT 1.9.5 from " + ROBOT_URL)
    log = []

    def run(*cmd):
        p = subprocess.run(
            list(map(str, cmd)), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True
        )
        lines = p.stdout.replace(str(work), "packages").strip()
        print(lines, flush=True)
        need(p.returncode == 0, "Verification failed " + str(cmd[-1]))
        log.append(lines)

    run(
        "java",
        "-Xmx2g",
        "-Dfile.encoding=UTF-8",
        "-cp",
        robot,
        HERE / "BundleCheck.java",
        *(["--review"] if review else []),
        *[work / key for key in keys],
    )
    for k in keys:
        if k in ("GistMeasurements", "QUDT", "GeoSPARQL", "RCC8"):
            test = "check_measure.py" if k in ("GistMeasurements", "QUDT") else "check_geo.py"
            run(sys.executable, "-B", HERE / "tests" / test, work / k)
    return ("\n".join(log) + "\n").encode()


def inventory(records, assets, lock):
    data = {**CAT, "profiles": [PROFILES[a["id"]] for a in records], "published": records}
    return gate.verify_files(data, assets, lock)


def public_catalog(records, assets, lock, date):
    need(records and records[0]["id"] == "Core", "Missing approved Core")
    need(
        [r["id"] for r in records] == [k for k in PROFILES if any(r["id"] == k for r in records)],
        "Invalid publication order",
    )
    data = {**CAT, "profiles": [PROFILES[a["id"]] for a in records], "published": records}
    gate.validate(data)
    gate.check_publisher_inputs(data, lock)
    index = inventory(records, assets, lock)
    need(all(index.get(k) for p in data["profiles"] for k in p["parts"]), "Unindexed component")
    fields = "id version url filename manifest sha256 maintainer closure state".split()
    entries = []
    for r in records:
        name = Path(r["filename"]).with_suffix(".manifest.json")
        side = raw(assets / name)
        need(
            json.loads(side) == r and r["date"] == date and r["build"] == "candidate",
            "Mismatched manifest",
        )
        entries.append({**{k: r[k] for k in fields}, "manifestSHA256": digest(side)})
    return dict(
        schema=1,
        version=VER,
        date=date,
        default="Core",
        profiles=data["profiles"],
        sources=data["sources"],
        pins=data["pins"],
        index=index,
        prefixes=PREF,
        published=entries,
    )


def plan(keys, src, stamp, dest, robot, scratch):
    assets = dest / "assets"
    assets.mkdir()
    records = []
    for key in keys:
        files, a = package(key, src, stamp)
        a["sha256"] = archive(assets / a["filename"], files, scratch / key)
        records.append(a)
    logs = run_checks(keys, scratch, robot, review=not stamp)
    for a in records:
        path = assets / a["filename"]
        need(digest(raw(path)) == a["sha256"], "Package changed during checks")
        need(a["files"] == shas(folder(scratch / a["id"])), "Unexpected changes during tests")
        a.update(tests="passed", testedDigest=a["sha256"])
        path.with_suffix(".manifest.json").write_bytes(encode(a))
    counts = {key: len(rows) for key, rows in inventory(records, assets, src[4]).items()}
    reports = dest / "maintenance"
    reports.mkdir()
    (reports / "checks.log").write_bytes(logs)
    (reports / "build.json").write_bytes(
        encode(
            dict(
                version=VER,
                status="candidate" if stamp else "local-preview",
                default="Core",
                date=stamp,
                terms=counts,
                packages=[
                    dict(
                        id=a["id"],
                        filename=a["filename"],
                        sha256=a["sha256"],
                        manifestSHA256=digest(
                            raw((assets / a["filename"]).with_suffix(".manifest.json"))
                        ),
                    )
                    for a in records
                ],
            )
        )
    )
    if stamp:
        blank = {}
        for a in records:
            row = {
                "approval": "",
                "maintainer": "",
                "approvedDigest": "",
                "manifestSHA256": "",
                "state": "pending",
            }
            if PROFILES[a["id"]]["kind"] == "external":
                row["semanticReview"] = {
                    k: False
                    for k in [
                        "isolatedSources",
                        "mappingScope",
                        "positiveCases",
                        "negativeCases",
                        "licenseReview",
                    ]
                }
                if a["id"] in ("GistMeasurements", "QUDT"):
                    row["semanticReview"]["roundTrip"] = False
                row["semanticReview"].update(packageSHA256="", evidence="")
            blank[a["id"]] = row
        (reports / "decisions-template.json").write_bytes(encode(dict(version=VER, profiles=blank)))
    print("Validated", len(records), "separate choices. Default: Core.")


def evidence(meta, decision, side):
    k = meta["id"]
    need(k in PROFILES and meta["closure"] == PROFILES[k]["parts"], "Wrong profile contents")
    need(
        meta["build"] == "candidate"
        and meta["date"]
        and meta["version"] == VER
        and meta["tests"] == "passed",
        "Draft inputs cannot be promoted",
    )
    h = meta["sha256"]
    need(
        meta["testedDigest"] == decision["approvedDigest"] == h
        and decision["manifestSHA256"] == digest(side),
        "Decision does not match tested files for " + k,
    )
    need(
        decision["state"] == "approved"
        and decision["maintainer"].strip()
        and gate.secure(decision["approval"]),
        "No approval for " + k,
    )
    url = gate.ROOT + "v" + VER + "/" + meta["filename"]
    record = {
        **meta,
        "state": "approved",
        "maintainer": decision["maintainer"],
        "approval": decision["approval"],
        "approvedDigest": h,
        "url": url,
        "manifest": url[:-4] + ".manifest.json",
    }
    if PROFILES[k]["kind"] == "external":
        sem = decision["semanticReview"]
        need(
            sem["packageSHA256"] == h
            and gate.secure(sem["evidence"])
            and all(
                sem.get(f) is True
                for f in (
                    "isolatedSources",
                    "mappingScope",
                    "positiveCases",
                    "negativeCases",
                    "licenseReview",
                )
            ),
            "Incomplete external review for " + k,
        )
        if k in ("QUDT", "GistMeasurements"):
            need(sem.get("roundTrip") is True, "Missing round-trip review for " + k)
        fields = [
            "packageSHA256",
            "evidence",
            "isolatedSources",
            "mappingScope",
            "positiveCases",
            "negativeCases",
            "licenseReview",
        ]
        if k in ("GistMeasurements", "QUDT"):
            fields.append("roundTrip")
        record["semanticReview"] = {field: sem[field] for field in fields}
    if PROFILES[k]["kind"] == "extract":
        for part in meta["closure"][2:]:
            record["components"][part]["reviewedExtract"] = True
    return record


def export(args, dest):
    """Turn a trusted decision export into the precise input format of the saved chooser."""
    decisions = read(args.decisions)
    summary = read(args.build / "maintenance/build.json")
    need(
        summary["status"] == "candidate" and summary["version"] == decisions["version"] == VER,
        "Expected a tested candidate",
    )
    profiles = decisions["profiles"]
    need(
        set(profiles) <= PROFILES.keys() and set(profiles) <= {i["id"] for i in summary["packages"]},
        "Unknown selection",
    )
    need(
        all(p["state"] in ("pending", "withheld", "rejected", "approved") for p in profiles.values()),
        "Unknown decision state",
    )
    keys = [k for k in PROFILES if k in profiles and profiles[k]["state"] == "approved"]
    need("Core" in keys and keys[0] == "Core", "The default must be approved separately")
    lock = read(args.lock)
    need(
        lock["version"] == VER and lock["upstream"]["BFO"]["files"] == {BFO: BFO_RELEASE},
        "Wrong reference",
    )
    out = dest / "assets"
    out.mkdir()
    records = []
    for key in keys:
        path = args.build / "assets" / (PACKAGE + key + ".zip")
        side = raw(path.with_suffix(".manifest.json"))
        meta = json.loads(side)
        need(
            meta["id"] == key and meta["filename"] == path.name and meta["date"] == summary["date"],
            "Wrong asset",
        )
        need(digest(raw(path)) == meta["sha256"], "ZIP changed after testing")
        active = next(a for a in summary["packages"] if a["id"] == key)
        need(
            active["sha256"] == meta["sha256"] and active["manifestSHA256"] == digest(side),
            "Different build",
        )
        # Check the bound decision and revalidate the staged bytes and release headers.
        result = evidence(meta, profiles[key], side)
        with zipfile.ZipFile(path) as z:
            need(set(z.namelist()) == meta["files"].keys(), "File missing from approved inventory")
            for n, h in meta["files"].items():
                safe(n)
                need(digest(z.read(n)) == h, "Bad member " + n)
            for n in [ALL, MERGED] + ["modules/" + f for f in sorted(MODULES)]:
                from sourcefiles import metadata

                metadata(Path(n).name, z.read(n), VER, summary["date"], True)
            for part in PROFILES[key]["parts"][2:]:
                spec = meta["components"][part]
                if part not in CAT["pins"]:
                    need(spec["files"] == lock["extracts"][part], "Different extract " + part)
                else:
                    expected = lock["mappings"][key]
                    extras = {
                        n: meta["files"][n]
                        for n in meta["files"]
                        if n.startswith(("mappings/", "queries/", "external/"))
                    }
                    need(
                        extras == {n: h for n, h in expected.items() if n != "GUIDE.md"},
                        "Changed application data " + key,
                    )
        shutil.copyfile(path, out / path.name)
        (out / path.with_suffix(".manifest.json").name).write_bytes(encode(result))
        records.append(result)
    catalog = public_catalog(records, out, lock, summary["date"])
    public = encode(catalog)
    name = PACKAGE + "catalog.json"
    (out / name).write_bytes(public)
    print("Verified", len(records), "release packages. No upload.")
    print("Website catalog SHA-256", digest(public))


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    modes = cli.add_subparsers(dest="mode", required=True)
    for mode in ("preview", "reference", "stage", "export"):
        p = modes.add_parser(mode)
        p.add_argument("--out", type=Path, required=True, help="A new output path")
        if mode != "export":
            p.add_argument("--source", type=Path, required=mode != "preview", default=HERE.parents[1])
            p.add_argument("--bridges", type=Path, help="Verified external inputs outside the repository")
            p.add_argument(
                "--profile",
                action="append",
                choices=list(PROFILES),
                help="Build Core and this row. Repeat for more rows. Default is Core only.",
            )
        if mode in ("stage", "reference"):
            p.add_argument("--date", required=True)
        if mode in ("preview", "stage"):
            p.add_argument(
                "--robot", type=Path, default=os.environ.get("ROBOT_JAR"), help="Local ROBOT 1.9.5 JAR"
            )
        if mode in ("stage", "export"):
            p.add_argument("--lock", type=Path, required=True)
        if mode == "export":
            for s in ("build", "decisions"):
                p.add_argument("--" + s, type=Path, required=True)
    args = cli.parse_args()
    dest = args.out.absolute()
    need(not dest.exists() and not dest.is_symlink(), "Choose a new output path")
    dest.parent.mkdir(exist_ok=True, parents=True)
    if args.mode != "export":
        keys = choose(args.profile)
        stamp = getattr(args, "date", None)
        root = args.source.resolve()
        need(
            not dest.resolve().is_relative_to(root / "src"),
            "Keep generated files outside the ontology source tree",
        )
        src = collect(root, keys, stamp, args.bridges)
        if args.mode == "reference":
            with dest.open("xb") as f:
                f.write(encode(src[4]))
            return
        if stamp:
            need(src[4] == read(args.lock), "Inputs differ from independent reference")
        need(args.robot, "Set ROBOT_JAR or use --robot with the file from " + ROBOT_URL)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        work = Path(tmp)
        stage = work / "stage"
        stage.mkdir()
        if args.mode == "export":
            export(args, stage)
        else:
            plan(keys, src, stamp, stage, args.robot.resolve(), work / "unpacked")
        need(not dest.exists() and not dest.is_symlink(), "Output already created")
        stage.rename(dest)
    print("Ready", dest)


if __name__ == "__main__":
    try:
        main()
    except (ValueError, OSError, KeyError, TypeError, StopIteration, subprocess.CalledProcessError) as e:
        raise SystemExit("Stopped. " + str(e))
