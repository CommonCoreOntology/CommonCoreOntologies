"""Generate four local CCO chooser views from one maintained geospatial extract.

Call split(Path("src/cco-extracts/geospatial"), "3.0"). The result maps each
chooser part to Turtle bytes. Map urn:cco:bundle:3.0:<part> to the corresponding
local file in the XML catalog. The full source ontology never takes that IRI.
"""

from __future__ import annotations

import csv
import re
from pathlib import Path

from rdflib import BNode, Graph, Literal, URIRef
from rdflib.compare import isomorphic
from rdflib.namespace import DCTERMS, OWL, RDF, RDFS

BASE = "https://www.commoncoreontologies.org/"
SOURCE = URIRef(BASE + "GeospatialExtensionOntology")
CURATOR = URIRef(BASE + "ont00001760")
GROUPS = {
    "AdministrativeRegions": ("Administrative Regions", 11),
    "LandUseAndSettlement": ("Land Use and Settlement", 5),
    "SpatialReferenceCatalog": ("Spatial Reference Catalog", 7),
    "SpecializedGeometryAndFrames": ("Specialized Geometry and Frames", 4),
}
IMPORTS = {URIRef(BASE + name + "Ontology") for name in ("Agent", "Geospatial", "InformationEntity")}


def _require(condition, message):
    if not condition:
        raise ValueError("Geospatial bundle view: " + message)


def split(folder: Path, version: str) -> dict[str, bytes]:
    """Return deterministic views. Fail on a changed inventory or unsafe partition."""
    _require(re.fullmatch(r"[0-9][0-9A-Za-z._-]*", version), "invalid version")
    source = (folder / "GeospatialExtensionOntology.ttl").read_bytes()
    g = Graph().parse(data=source, format="turtle")
    _require(set(g.subjects(RDF.type, OWL.Ontology)) == {SOURCE}, "source identity")
    _require(set(g.objects(SOURCE, OWL.imports)) == IMPORTS, "source dependencies")
    _require(
        all((SOURCE, p, None) in g for p in (DCTERMS.rights, DCTERMS.license)),
        "missing source rights or license",
    )
    with (folder / "terms.csv").open(encoding="utf-8-sig", newline="") as f:
        inventory = list(csv.DictReader(f))
    group_of = {}
    for row in inventory:
        term = URIRef(row["IRI"])
        declared = OWL.NamedIndividual if row["Group"] == "Spatial Reference Catalog" else OWL.Class
        _require(
            row["Type"] == ("Class" if declared == OWL.Class else "Named individual")
            and (term, RDF.type, declared) in g,
            "type mismatch for " + str(term),
        )
        _require(
            re.fullmatch("ont[0-9]{8}", row["Identifier"])
            and str(term) == BASE + row["Identifier"]
            and term not in group_of,
            "invalid or duplicate term " + str(term),
        )
        _require(
            row["Extract ontology"] == str(SOURCE) and set(g.objects(term, CURATOR)) == {SOURCE},
            "curation mismatch for " + str(term),
        )
        _require(row["Label"] in map(str, g.objects(term, RDFS.label)), "label mismatch for " + str(term))
        group_of[term] = row["Group"]
    _require(
        set(group_of) == set(g.subjects(CURATOR, SOURCE))
        and len(group_of) == sum(n for _, n in GROUPS.values()),
        "term inventory mismatch",
    )

    # Keep term blocks verbatim, including numeric spelling, escaped strings and
    # multiline definitions. Check the resulting graphs rather than trusting headings.
    start = re.search(
        rb"(?m)^<https://www\.commoncoreontologies\.org/GeospatialExtensionOntology>\s", source
    )
    _require(start, "source header not found")
    preamble = source[: start.start()]
    markers = list(re.finditer(rb"(?m)^###+\r?\n# +([^\r\n]+)\r?\n###+[ \t]*\r?\n", source))
    _require(
        [m.group(1).decode().strip() for m in markers] == [title for title, _ in GROUPS.values()],
        "source sections changed, review group boundaries",
    )
    keep = {
        OWL.imports,
        DCTERMS.license,
        DCTERMS.rights,
        DCTERMS.creator,
        DCTERMS.contributor,
        DCTERMS.publisher,
        DCTERMS.rightsHolder,
    }
    original = Graph()
    for triple in g:
        if triple[0] != SOURCE:
            original.add(triple)
    result, combined = {}, Graph()
    for i, (part, (title, count)) in enumerate(GROUPS.items()):
        terms = {term for term, group in group_of.items() if group == title}
        _require(len(terms) == count, "unexpected term count for " + part)
        iri = URIRef(f"urn:cco:bundle:{version}:{part}")
        header = {(p, o) for p, o in g.predicate_objects(SOURCE) if p in keep}
        header.update(
            {
                (RDF.type, OWL.Ontology),
                (RDFS.label, Literal(title, lang="en")),
                (
                    RDFS.comment,
                    Literal(
                        "Local selection from "
                        + str(SOURCE)
                        + ". Term identifiers and axioms are unchanged.",
                        lang="en",
                    ),
                ),
            }
        )
        lines = sorted(f"{iri.n3()} {p.n3()} {o.n3()} .\n" for p, o in header)
        end = markers[i + 1].start() if i + 1 < len(markers) else len(source)
        data = preamble + "".join(lines).encode() + b"\n" + source[markers[i].start() : end]
        view = Graph().parse(data=data, format="turtle")
        _require(
            set(view.subjects(RDF.type, OWL.Ontology)) == {iri}
            and set(view.predicate_objects(iri)) == header,
            "unexpected header in " + part,
        )
        _require(
            {s for s in view.subjects() if not isinstance(s, BNode)} == terms | {iri},
            "unexpected or missing subjects in " + part,
        )
        reachable, pending = set(terms), list(terms)
        while pending:
            for obj in view.objects(pending.pop()):
                if isinstance(obj, BNode) and obj not in reachable:
                    reachable.add(obj)
                    pending.append(obj)
        _require(set(view.subjects()) <= reachable | {iri}, "orphaned graph in " + part)
        for s, p, o in view:
            _require(not ({p, o} & (group_of.keys() - terms)), "cross-group dependency in " + part)
            if s != iri:
                combined.add((s, p, o))
        result[part] = data
    _require(isomorphic(original, combined), "regrouped terms differ from the original graph")
    return result
