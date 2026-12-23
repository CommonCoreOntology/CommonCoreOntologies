"""Run offline against an extracted mapping ZIP, or the two source payloads in this folder."""

import hashlib
import json
import sys
from decimal import localcontext
from pathlib import Path

import rdflib as r
from rdflib import OWL, RDF, Graph, Namespace, URIRef

r.NORMALIZE_LITERALS = False
C = Namespace("https://www.commoncoreontologies.org/")
P = Namespace("urn:example:context:")
G = Namespace("https://w3id.org/semanticarts/ns/ontology/gist/")
Q = Namespace("http://qudt.org/schema/qudt/")
U = Namespace("http://qudt.org/vocab/unit/")
pins = json.loads(
    (Path(__file__).resolve().parents[3] / "config/bundles/reference-inputs.json").read_text()
)


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def parse(g, file):
    g.parse(data=file.read_bytes(), format="turtle", publicID="urn:example:base:")


def verify(folder, key):
    ext = folder / "external" / key
    g = Graph()
    check({p.name for p in ext.glob("*.ttl")} == set(pins[key]["members"]), "External input set")
    for name, sha in pins[key]["members"].items():
        file = ext / name
        check(hashlib.sha256(file.read_bytes()).hexdigest() == sha, "External input changed")
        parse(g, file)

    if key == "QUDT":
        from check_qudt import verify as verify_qudt
        return verify_qudt(folder, g)

    def rq(p):
        return (folder / p).read_text(encoding="utf-8")

    src = Graph()
    parse(src, folder / "mappings/example.ttl")
    check(not list(src.triples((None, OWL.imports, None))), "Unexpected imports")
    ns = Namespace("urn:example:salt:")
    reject = {ns.grade, ns.difference}
    for name in ["UnitGroup", "Aspect", "Magnitude", "UnitOfMeasure"]:
        check((G[name], RDF.type, OWL.Class) in g, "Missing gist class " + name)
    for name in ["hasMagnitude", "hasAspect", "hasUnitGroup", "hasUnitOfMeasure", "isMemberOf"]:
        check((G[name], RDF.type, OWL.ObjectProperty) in g, "Missing gist property " + name)
    check((G.numericValue, RDF.type, OWL.DatatypeProperty) in g, "Missing gist data property")
    graph = src
    export = rq("mappings/to-gist.rq")
    view = src.query(export).graph
    hits = list(view.query(rq("queries/magnitudes.rq")))
    check(
        len(hits) == 5 and sorted(str(x.symbol) for x in hits) == sorted(["Å", "Å", "nm", "°C", "s"]),
        "Magnitude inventory",
    )
    for x in hits:
        v = view.value(x.value, P.sourceUnit)
        check(str(x.unit).replace(":gist-unit:", ":local-unit:") == str(v), "Magnitude unit mismatch")
    print("gistCore 14.1.0 | 5 magnitudes | grade and temperature difference withheld")
    expected = set(src.subjects(RDF.type, C.ont00002087)) - reject
    check(expected == set(view.objects(None, P.sourceReport)), "Exported report mismatch")
    check(len(set(view.objects(None, P.sourceResult))) == len(expected) - 1, "Measurement result count")
    check(
        set(view.objects(None, P.sourceResult))
        == set(src.objects(None, C.ont00002088)) - set(src.value(x, C.ont00002088) for x in reject),
        "Result identities",
    )
    back = view.query(rq("queries/recover.rq")).graph
    skip = reject | {src.value(x, C.ont00002088) for x in reject}
    kept = {t for t in src if t[0] not in skip}
    check(set(back) == kept, "Recovered statements differ")
    print(key + " |", len(back), "source statements recovered")
    graph.add((ns.spacingA, C.ont00002090, r.Literal("5.50", datatype=r.XSD.decimal)))
    bad = graph.query(export).graph
    check(
        set(bad.objects(None, P.sourceReport)) == expected - {ns.spacingA},
        "Ambiguous number must be excluded",
    )
    print(key + " | second number rejected")


def main(root):
    seen = 0
    for sub, key in [("GistMeasurements", "Gist"), ("QUDT", "QUDT")]:
        folder = root / sub if (root / sub).is_dir() else root
        if (folder / "external" / key).is_dir():
            verify(folder, key)
            seen += 1
    check(seen, "Provide the two profiles together or the extracted folder of one")


if __name__ == "__main__":
    with localcontext() as ctx:
        ctx.prec = 75
        main(Path(sys.argv[1]) if len(sys.argv) > 1 else Path(__file__).resolve().parent)
