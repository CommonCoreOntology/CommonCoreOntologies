#!/usr/bin/env python3
"""Check and package CCO from local sources. No changes to the source tree or GitHub."""

import csv
import datetime
import hashlib
import io
import json
import re
from pathlib import Path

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
MODULES = {
    k + "Ontology.ttl"
    for k in (
        "Agent",
        "Artifact",
        "CurrencyUnit",
        "Event",
        "ExtendedRelation",
        "Facility",
        "Geospatial",
        "InformationEntity",
        "Quality",
        "Time",
        "UnitsOfMeasure",
    )
}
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
        need(
            digest("\n".join(original).encode())
            == "434e3f165bee17ca1f08c1758f6c852ef7d17858fa2f23f49daa1141476b933a",
            "Changed IRI or OWL type in the original 170 catalog terms",
        )
        need(
            all(r["OWL type"] == "Class" for r in rows if r["IRI"] in additions),
            "The four new catalog terms must be classes",
        )
    need(
        len(rows) == len(owned) and {row["IRI"] for row in rows} == owned,
        "Missing, extra or duplicate identifiers in " + key + " inventory",
    )
    for row in rows:
        subject = URIRef(row["IRI"])
        typ = row.get("OWL type", row.get("Type"))
        if typ == "Named individual":  # geospatial inventory
            typ = "NamedIndividual"
        need(
            typ in ("Class", "NamedIndividual", "AnnotationProperty")
            and (subject, RDF.type, OWL[typ]) in graph,
            "Wrong type for " + row["IRI"],
        )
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
        need(
            labels and re.fullmatch(re.escape(BASE) + r"\d{4}-\d{2}-\d{2}/" + name[:-4], version_iri),
            "Missing or invalid version information in " + name,
        )
        if version:
            need(not any("dev" in label.lower() for label in labels), "Development metadata in " + name)
        if version and stamp:
            need(
                version_iri == BASE + date + "/" + name[:-4]
                and [v for v in labels if v.startswith("Version ")] == ["Version " + version],
                "Unstamped or mismatched release input " + name,
            )
    deps = sorted(str(i) for i in g.objects(me, OWL.imports))
    need(
        all(s == me and isinstance(v, URIRef) for s, v in g.subject_objects(OWL.imports)),
        "Malformed imports in " + name,
    )
    owned = {str(s) for s in g.subjects(OWNER, me)}
    return (
        g,
        owned,
        dict(
            file=name,
            iri=iri,
            version_iri=version_iri,
            version_info=labels,
            imports=deps,
            terms=len(owned),
            sha256=digest(data),
        ),
    )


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
            need(
                all(str(v) == meta["iri"] for v in g.objects(None, OWNER)),
                "Incorrect curated-in ontology in " + name,
            )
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
                need(
                    BASE + "ont00001525" in owned and BASE + "UnitsOfMeasureOntology" in meta["imports"],
                    "Missing newton or Units of Measure",
                )
            if path.with_name("LICENSE").is_file():
                files[key + "-LICENSE"] = raw(path.with_name("LICENSE"))
    need(
        closure(ALL, lookup, records) == MODULES | {ALL, "bfo-core.ttl"},
        "AllCore must resolve exactly the eleven modules and BFO, without any extracts",
    )
    files["LICENSE"] = raw(root / "LICENSE")
    files["NOTICE.txt"] = NOTICE.encode()
    return files, records, lookup


def verify_release(root, version, date):
    need(bool(version) == bool(date), "Supply both --release and --date or neither")
    if version:
        need(
            re.fullmatch(r"[0-9]+\.[0-9]+(?:\.[0-9]+)?", version)
            and datetime.date.fromisoformat(date).isoformat() == date,
            "Invalid version or release date",
        )
        data = raw(root / "src/cco-merged" / MERGED)
        _, _, info = metadata(MERGED, data, version, date, True)
        need(not info["imports"], "The submitted single-file release must have no imports")
        return data
    return None
