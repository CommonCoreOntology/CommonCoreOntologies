#!/usr/bin/env python3
"""Check and package CCO from local sources. No changes to the source tree or GitHub."""
import argparse
import csv
import datetime
import hashlib
import io
import json
import os
from pathlib import Path
import re
import subprocess
import sys
import tempfile
from xml.etree import ElementTree as ET
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

from rdflib import Graph, URIRef
from rdflib.namespace import OWL, RDF, RDFS

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
BASE = "https://www.commoncoreontologies.org/"
BFO = "http://purl.obolibrary.org/obo/bfo.owl"
BFO_VERSION = "http://purl.obolibrary.org/obo/bfo/2020/bfo-core.ttl"
OWNER = URIRef(BASE + "ont00001760")
ALL = "AllCoreOntology.ttl"
MERGED = "CommonCoreOntologiesMerged.ttl"
CATALOG = "catalog-v001.xml"
MODULES = {k + "Ontology.ttl" for k in (
    "Agent", "Artifact", "CurrencyUnit", "Event", "ExtendedRelation", "Facility",
    "Geospatial", "InformationEntity", "Quality", "Time", "UnitsOfMeasure")}
# Explicit sources only. Never infer membership from a directory of candidate ontologies.
EXTRACTS = {
    "barcode": ("BarcodeOntology.ttl", "Barcode"),
    "familial-relations": ("FamilialRelationsOntology.ttl", "Familial Relations"),
    "geospatial": ("GeospatialExtensionOntology.ttl", "Geospatial Extension"),
    "measurement-unit-catalog": ("MeasurementUnitCatalogOntology.ttl", "Measurement Unit Catalog"),
    "modal-relations": ("ModalRelationOntology.ttl", "Modal Relations"),
}
ROBOT_HASH = "21e96a9f6ac90dacdb6fa1303ac9b49b0d2be3594ecacf4c0e3d0e68e86def57"
ROBOT_URL = "https://github.com/ontodev/robot/releases/download/v1.9.5/robot.jar"
NOTICE = """Common Core Ontologies. Copyright (c) 2017, CUBRC, INC.
See LICENSE for the BSD 3-Clause terms.

Basic Formal Ontology (BFO) 2020, credited to the contributors named in bfo-core.ttl.
http://purl.obolibrary.org/obo/bfo/2020/bfo-core.ttl
Creative Commons Attribution 4.0 International
https://creativecommons.org/licenses/by/4.0/
The BFO source is unchanged. The standalone merged distribution combines its axioms
with those of the eleven CCO modules and supplies a new ontology header.
"""


def need(ok, reason):
    if not ok:
        raise ValueError(reason)


def raw(path):
    need(path.is_file() and not path.is_symlink(), "Missing or linked input " + str(path))
    return path.read_bytes()


def digest(blob):
    return hashlib.sha256(blob).hexdigest()


def encode(obj):
    return (json.dumps(obj, sort_keys=True, ensure_ascii=False, indent=2) + "\n").encode()


def checksum(files):
    return "".join(digest(b) + "  " + n + "\n" for n, b in sorted(files.items())).encode()


def documents(root, selections):
    src = root / "src"
    modules = src / "cco-modules"
    need({f.name for f in modules.glob("*.ttl")} == MODULES, "Expected the eleven CCO module files")
    paths = {n: modules / n for n in sorted(MODULES)}
    paths[ALL] = src / "cco-merged" / ALL
    paths["bfo-core.ttl"] = src / "cco-imports/bfo-core.ttl"
    for key in selections:
        n = EXTRACTS[key][0]
        paths[n] = src / "cco-extracts" / key / n
    return paths


def inventory(data, owned, graph, key):
    rows = list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))
    if key == "measurement-unit-catalog":
        additions = {BASE + f"ont{i:08d}" for i in range(2097, 2101)}
        need(not owned & additions or additions <= owned, "Partial catalog correction")
        original = sorted(r["IRI"] + "," + r["OWL type"] for r in rows if r["IRI"] not in additions)
        need(digest("\n".join(original).encode()) ==
             "434e3f165bee17ca1f08c1758f6c852ef7d17858fa2f23f49daa1141476b933a",
             "Changed IRI or OWL type in the original 170 catalog terms")
        need(all(r["OWL type"] == "Class" for r in rows if r["IRI"] in additions),
             "The four new catalog terms must be classes")
    need(len(rows) == len(owned) and {row["IRI"] for row in rows} == owned,
         "Missing, extra or duplicate identifiers in " + key + " inventory")
    for row in rows:
        subject = URIRef(row["IRI"])
        typ = row.get("OWL type", row.get("Type"))
        if typ == "Named individual":  # geospatial inventory
            typ = "NamedIndividual"
        need(typ in ("Class", "NamedIndividual", "AnnotationProperty") and
             (subject, RDF.type, OWL[typ]) in graph, "Wrong type for " + row["IRI"])
        labels = {str(label) for label in graph.objects(subject, RDFS.label)}
        need(row["Label"] in labels, "Incorrect inventory label for " + row["IRI"])


def one(items, name):
    values = list(items)
    need(len(values) == 1 and isinstance(values[0], URIRef), "Expected one IRI for " + name)
    return str(values[0])


def metadata(name, data, version, date, stamp):
    g = Graph().parse(data=data, format="turtle", publicID=BASE + name[:-4])
    iri = one(g.subjects(RDF.type, OWL.Ontology), name)
    me = URIRef(iri)
    bfo = name == "bfo-core.ttl"
    need(iri == (BFO if bfo else BASE + name[:-4]), "Wrong ontology IRI in " + name)
    version_iri = one(g.objects(me, OWL.versionIRI), name + " version")
    labels = sorted(str(v) for v in g.objects(me, OWL.versionInfo))
    if bfo:
        need(version_iri == BFO_VERSION, "Unexpected BFO version")
    else:
        need(labels and re.fullmatch(re.escape(BASE) + r"\d{4}-\d{2}-\d{2}/" + name[:-4], version_iri),
             "Missing or invalid version information in " + name)
        if version:
            need(not any("dev" in label.lower() for label in labels),
                 "Development metadata in " + name)
        if version and stamp:
            need(version_iri == BASE + date + "/" + name[:-4] and
                 [v for v in labels if v.startswith("Version ")] == ["Version " + version],
                 "Unstamped or mismatched release input " + name)
    deps = sorted(str(i) for i in g.objects(me, OWL.imports))
    need(all(s == me and isinstance(v, URIRef) for s, v in g.subject_objects(OWL.imports)),
         "Malformed imports in " + name)
    owned = {str(s) for s in g.subjects(OWNER, me)}
    return g, owned, dict(file=name, iri=iri, version_iri=version_iri, version_info=labels,
                           imports=deps, terms=len(owned), sha256=digest(data))


def closure(start, lookup, records):
    pending, seen = [start], set()
    while pending:
        name = pending.pop()
        if name in seen:
            continue
        seen.add(name)
        for iri in records[name]["imports"]:
            need(iri in lookup, "Unresolved import in " + name + " " + iri)
            pending.append(lookup[iri])
    return seen


def read_sources(root, choices, version=None, date=None):
    files, records, lookup, owners = {}, {}, {}, {}
    by_name = {EXTRACTS[key][0]: key for key in choices}
    for name, path in documents(root, choices).items():
        data = files[name] = raw(path)
        key = by_name.get(name)
        stamped = key in (None, "measurement-unit-catalog", "geospatial")
        g, owned, meta = metadata(name, data, version, date, stamped)
        for alias in (meta["iri"], meta["version_iri"]):
            need(alias not in lookup, "Ambiguous local IRI " + alias)
            lookup[alias] = name
        records[name] = meta
        if key or name in MODULES:
            need(all(str(v) == meta["iri"] for v in g.objects(None, OWNER)),
                 "Incorrect curated-in ontology in " + name)
        for term in owned:
            need(term not in owners, "More than one owner for " + term)
            owners[term] = name
        if key:
            need(owned, "No curated terms in " + name)
            if key in ("measurement-unit-catalog", "geospatial"):
                csv_data = raw(path.with_name("terms.csv"))
                inventory(csv_data, owned, g, key)
                files[key + "-terms.csv"] = csv_data
            if key == "measurement-unit-catalog":
                need(BASE + "ont00001525" in owned and
                     BASE + "UnitsOfMeasureOntology" in meta["imports"], "Missing newton or Units of Measure")
            if path.with_name("LICENSE").is_file():
                files[key + "-LICENSE"] = raw(path.with_name("LICENSE"))
    need(closure(ALL, lookup, records) == MODULES | {ALL, "bfo-core.ttl"},
         "AllCore must resolve exactly the eleven modules and BFO, without any extracts")
    files["LICENSE"] = raw(root / "LICENSE")
    files["NOTICE.txt"] = NOTICE.encode()
    return files, records, lookup


def package(source, keys, version):
    files, records, lookup = source
    selected = [EXTRACTS[k][0] for k in keys]
    names = MODULES | {ALL, "bfo-core.ttl"} | set(selected)
    bundle = {n: files[n] for n in names | {"LICENSE", "NOTICE.txt"}}
    for key, name in zip(keys, selected):
        need(closure(name, lookup, records) <= names, "Missing dependency for " + key)
        for suffix in ("-terms.csv", "-LICENSE"):
            if key + suffix in files:
                bundle[key + suffix] = files[key + suffix]
    xml = ET.Element("catalog", xmlns="urn:oasis:names:tc:entity:xmlns:xml:catalog", prefer="public")
    for alias, name in sorted(lookup.items()):
        if name in names:
            ET.SubElement(xml, "uri", name=alias, uri=name)
    ET.indent(xml)
    bundle[CATALOG] = ET.tostring(xml, encoding="utf-8", xml_declaration=True) + b"\n"
    entry = ALL
    if selected:
        entry = "Bundle.ttl"
        imports = ",\n        ".join("<" + records[n]["iri"] + ">" for n in [ALL] + selected)
        bundle[entry] = ("@prefix owl: <http://www.w3.org/2002/07/owl#> .\n" +
                         "[] a owl:Ontology ;\n    owl:imports " + imports + " .\n").encode()
    title = "CCO " + (version or "development build") + "".join(" + " + EXTRACTS[k][1] for k in keys)
    text = title + "\n\n"
    if not version:
        text += ("For review only. These files retain their source version annotations, which may refer to "
                 "earlier releases. Keep the folder separate from published versions.\n\n")
    text += (f"Unzip the entire folder. Open {entry} with the adjacent XML catalog enabled. "
             "Keep the files together. This loads the eleven CCO modules and BFO locally.\n")
    if selected:
        text += ("The entry file also loads " + ", ".join(selected) + ". "
                 "Applications may import the ontology IRIs in Bundle.ttl directly. "
                 "AllCoreOntology.ttl alone does not load the extracts.\n")
    if "measurement-unit-catalog" in keys:
        text += ("Use the existing unit identifiers. The newton remains ont00001525. "
                 "For queries by curator, use " + BASE + "MeasurementUnitCatalogOntology.\n")
    if "geospatial" in keys:
        text += "The geospatial extract includes City, Park and the named spatial reference systems.\n"
    if "modal-relations" in keys and "familial-relations" not in keys:
        text += "Include Familial Relations as well if you need the underlying family relations.\n"
    text += ("\nCheck file integrity with shasum -a 256 -c SHA256SUMS in this folder. "
             "See manifest.json for the exact ontology versions and import graph. "
             "External mappings have a separate distribution.\n")
    bundle["README.txt"] = text.encode()
    manifest = dict(schema=1, title=title, status="release-candidate" if version else "development",
                    version=version, entry=entry, modules=sorted(MODULES), extracts=list(keys),
                    documents=[records[n] for n in sorted(names)],
                    sha256={n: digest(b) for n, b in bundle.items()})
    bundle["manifest.json"] = encode(manifest)
    bundle["SHA256SUMS"] = checksum(bundle)
    return bundle, manifest


def write_zip(file, contents, target):
    with ZipFile(file, "w") as z:
        for name, data in sorted(contents.items()):
            need(name == Path(name).name and name not in (".", ".."), "Invalid member name")
            info = ZipInfo(name)
            info.create_system = 3
            info.external_attr = 0o100644 << 16
            z.writestr(info, data, compress_type=ZIP_DEFLATED, compresslevel=9)
    target.mkdir()
    with ZipFile(file) as z:
        need(z.namelist() == sorted(contents), "Unexpected files in " + file.name)
        for name, expected in contents.items():
            actual = z.read(name)
            need(actual == expected, "Archive mismatch " + name)
            (target / name).write_bytes(actual)


def verify_release(root, version, date):
    need(bool(version) == bool(date), "Supply both --release and --date or neither")
    if version:
        need(re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", version) and
             datetime.date.fromisoformat(date).isoformat() == date, "Invalid version or release date")
        data = raw(root / "src/cco-merged" / MERGED)
        _, _, info = metadata(MERGED, data, version, date, True)
        need(not info["imports"], "The submitted single-file release must have no imports")
        return data
    return None


def select(root, requested, every):
    available = root / "src/cco-extracts"
    if every:
        choices = sorted(k for k in EXTRACTS if (available / k).exists())
        need(choices, "No CCO extracts found. Omit --all for CCO alone.")
        profiles = [(k,) for k in choices]
        pair = ("geospatial", "measurement-unit-catalog")
        if set(pair) < set(choices):
            profiles.append(pair)
        if len(choices) > 1:
            profiles.append(tuple(choices))
    else:
        choices = sorted(set(requested))
        need(len(choices) == len(requested), "Duplicate selection")
        profiles = [tuple(choices)] if choices else []
    return choices, [()] + profiles


def robot(path, download, work):
    if download:
        path = work / "robot.jar"
        subprocess.run(["curl", "-q", "--fail", "--location", "--silent", "--show-error",
                        "--proto", "=https", "--proto-redir", "=https", "--retry", "2",
                        "--max-time", "240", "--output", str(path), ROBOT_URL], check=True)
    need(digest(raw(path)) == ROBOT_HASH, "Expected the verified ROBOT 1.9.5 jar")
    return path


def build(args):
    root = args.source.resolve()
    version, date = args.release, args.date
    out = args.output.expanduser().absolute()
    need(not out.exists() and not out.is_symlink(), "Choose a new output directory " + str(out))
    release_data = verify_release(root, version, date)
    choices, profiles = select(root, args.extract, args.all)
    source = read_sources(root, choices, version, date)
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent, prefix="cco-build-") as tmp:
        work = Path(tmp).resolve()
        jar = robot(args.robot.resolve(), args.fetch_robot, work)
        dist = work / "dist"
        dist.mkdir()
        prefix = "CCO-" + (version or "review")
        manifest = dict(schema=1, version=version, date=date, status="release-candidate" if version
                        else "development", packages=[], mappings=[], robot="1.9.5")
        targets = []
        for keys in profiles:
            data, info = package(source, keys, version)
            suffix = "-".join(keys) if keys else "modules"
            if set(keys) == set(EXTRACTS):
                suffix = "all-five-extracts"
            elif keys == ("geospatial", "measurement-unit-catalog"):
                suffix = "units-and-places"
            name = prefix + "-" + suffix
            archive = dist / (name + ".zip")
            target = work / name
            write_zip(archive, data, target)
            targets.append(str(target))
            manifest["packages"].append(dict(file=archive.name, entry=info["entry"],
                                              extracts=keys, sha256=digest(raw(archive))))
        merged = dist / MERGED
        if release_data:
            merged.write_bytes(release_data)
        mode = "release" if version else "review"
        subprocess.run(["java", "-Xmx2g", "-Dfile.encoding=UTF-8", "-cp", str(jar),
                        str(HERE / "BundleCheck.java"), mode, str(merged), *targets], check=True)
        manifest["standalone"] = dict(file=MERGED, sha256=digest(raw(merged)), extracts=[])
        (dist / "bundles.json").write_bytes(encode(manifest))
        for name in ("LICENSE", "NOTICE.txt"):
            (dist / name).write_bytes(source[0][name])
        (dist / "SHA256SUMS").write_bytes(checksum({p.name: raw(p) for p in dist.iterdir()}))
        # Never expose a partially validated candidate.
        need(not out.exists() and not out.is_symlink(), "Output appeared while building")
        dist.rename(out)
    print("Verified files", out)


def main():
    parser = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    parser.add_argument("--source", type=Path, default=ROOT, help="Source checkout, default this repository")
    parser.add_argument("--output", type=Path, required=True, help="New directory for checked artifacts")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--extract", action="append", choices=sorted(EXTRACTS), default=[],
                       help="Include an extract. Repeat to combine several in a single archive.")
    group.add_argument("--all", action="store_true",
                       help="Build all supported extracts present separately, together, and the units and places pair if available")
    deps = parser.add_mutually_exclusive_group()
    deps.add_argument("--robot", type=Path, default=Path(os.environ.get("ROBOT_JAR", ROOT / "build/lib/robot.jar")))
    deps.add_argument("--fetch-robot", action="store_true", help="Fetch and verify ROBOT in temporary storage")
    parser.add_argument("--release", metavar="VERSION", help="Validate stamped release inputs, e.g. 3.0")
    parser.add_argument("--date", metavar="YYYY-MM-DD", help="Expected release date in each CCO version IRI")
    args = parser.parse_args()
    try:
        build(args)
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as exc:
        sys.exit("Stopped. " + str(exc))


if __name__ == "__main__":
    main()
