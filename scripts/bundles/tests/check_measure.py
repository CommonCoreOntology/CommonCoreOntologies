"""Run offline against an extracted mapping ZIP, or the two source payloads in this folder."""

import csv
import hashlib
import json
import sys
from decimal import localcontext
from fractions import Fraction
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

    def rq(p):
        return (folder / p).read_text(encoding="utf-8")

    src = Graph()
    parse(src, folder / "mappings/example.ttl")
    check(not list(src.triples((None, OWL.imports, None))), "Unexpected imports")
    if key == "QUDT":
        ns = Namespace("urn:demo:")
        reject = {ns.grade, ns.unclearReport}
        rows = list(csv.DictReader(rq("mappings/units.csv").splitlines()))
        check(len(rows) == 147 and len({row["applicationUnit"] for row in rows}) == 99, "Local unit list")
        rule = Graph()
        parse(rule, folder / "mappings/units.ttl")
        check(not list(rule.triples((None, OWL.imports, None))), "Unexpected imports")
        for row in rows:
            a = URIRef("urn:cco-qudt:rule:" + row["scope"] + "-" + row["applicationUnit"].split(":")[-1])
            b = Namespace("urn:cco-qudt:rule:")
            k = URIRef("http://qudt.org/vocab/quantitykind/" + row["kind"])
            unit = U[row["unit"]]
            dim = URIRef("http://qudt.org/vocab/dimensionvector/" + row["dimension"])
            for triple in (
                (a, b.unit, URIRef(row["applicationUnit"])),
                (a, b.kind, k),
                (a, b.qudt, unit),
                (a, b.scope, P[row["scope"]]),
                (a, b.vector, dim),
            ):
                check(triple in rule, "Crosswalk differs " + str(triple))
            for triple in (
                (unit, RDF.type, Q.Unit),
                (k, Q.applicableUnit, unit),
                (unit, Q.hasDimensionVector, dim),
                (k, Q.hasDimensionVector, dim),
            ):
                check(triple in g, "Unexpected publisher data " + str(triple))
            check(
                {Fraction(str(l)) for l in g.objects(unit, Q.conversionMultiplier)}
                == {Fraction(row["factor"])},
                "Multiplier",
            )
        g += rule
        g += src
        expected = {
            "acReport": 2500,
            "distanceReport": "0.9144",
            "electricHorsepowerReport": 746,
            "energyReport": 1,
            "forceReport": "9.80665",
            "freezingReport": 0,
            "imperialGallonReport": "4.54609",
            "itCalorieReport": "4.1868",
            "massReport": 1000,
            "meanGregorianMonthReport": 2629746,
            "meanJulianMonthReport": 2629800,
            "metricHorsepowerReport": "735.49875",
            "pressureReport": 1,
            "repeatA": "0.280",
            "saltAmountReport": 1,
            "spacingA": "0.280",
            "spacingNm": "2.80",
            "thCalorieReport": "4.184",
            "timeReport": "1/60",
            "usGallonReport": "3.785411784",
            "workReport": 10000000,
        }
        result = list(g.query(rq("queries/convert.rq")))
        check(len(result) == len(expected) == 21, "Conversion count")
        check({x.report for x in result} == {ns[k] for k in expected}, "Unexpected conversion")
        for x in result:
            actual = Fraction(str(x.dividend)) / Fraction(str(x.divisor))
            check(actual == Fraction(expected[str(x.report).split(":")[-1]]), str(x.report))
            check(abs(actual - Fraction(str(x.converted))) < Fraction(1, 10**16), "Rounded conversion")
        export = rq("queries/to-qudt.rq")
        view = g.query(export).graph
        check(len(set(view.subjects(RDF.type, Q.QuantityValue))) == 21, "Quantity value count")
        for x in result:
            values = set(view.subjects(P.sourceReport, x.report))
            check(
                len(values) == 1 and set(view.objects(next(iter(values)), Q.hasUnit)) == {x.source},
                "Export unit",
            )
        graph = g
        print("QUDT 3.5.5 | 147 rows matched | 21 conversions | missing scope and grade withheld")
    else:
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
