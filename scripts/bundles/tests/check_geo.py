"""Check one extracted spatial profile. The built-in geometry evaluator is limited to the exact teaching fixtures."""

import argparse
import csv
import hashlib
import json
import re
from pathlib import Path

from rdflib import OWL, RDF, RDFS, Graph, Literal, Namespace, URIRef
from rdflib.plugins.sparql.operators import (
    register_custom_function,
    unregister_custom_function,
)

APP = Namespace("urn:example:footprint:")
GEO = Namespace("http://www.opengis.net/ont/geosparql#")
GEOF = Namespace("http://www.opengis.net/def/function/geosparql/")
SITE = URIRef("https://www.commoncoreontologies.org/ont00000472")
PIN = json.loads((Path(__file__).resolve().parents[3] / "config/bundles/geo-lock.json").read_text())[
    "files"
]["external/GeoSPARQL/geo.ttl"]
REL = {
    "dc": "separate",
    "ec": "touching",
    "po": "overlap",
    "eq": "sameOutline",
    "tpp": "outerTouching",
    "ntpp": "outerClear",
    "tppi": "innerTouching",
    "ntppi": "innerClear",
}
PATTERNS = dict(
    dc="FFTFFTTTT",
    ec="FFTFTTTTT",
    po="TTTTTTTTT",
    eq="TFFFTFFFT",
    tpp="TFFTTFTTT",
    ntpp="TFFTFFTTT",
    tppi="TTTFTTFFT",
    ntppi="TTTFFTFFT",
)


def require(ok, why):
    if not ok:
        raise ValueError(why)


def fixture(wkt):
    """Parse only these axis-aligned rectangle, horizontal segment and point examples."""
    require(wkt.datatype == GEO.wktLiteral, "Explicit WKT type required")
    text = str(wkt)
    if text == "POINT (3 3)":
        return (3, 3, 3, 3)
    if text == "POINT (6 6)":
        return (6, 6, 6, 6)
    if text == "LINESTRING (1 3, 5 3)":
        return (1, 3, 5, 3)
    require(
        re.fullmatch(r"POLYGON \(\((?:[0-9.]+ [0-9.]+, ){4}[0-9.]+ [0-9.]+\)\)", text),
        "Example rectangle",
    )
    points = [tuple(map(float, p.split())) for p in text[10:-2].split(", ")]
    x, y = points[0]
    xx, yy = points[2]
    require(
        points == [(x, y), (xx, y), (xx, yy), (x, yy), (x, y)] and x < xx and y < yy,
        "Rectangular footprint",
    )
    return x, y, xx, yy


def relation(a, b):
    ax, ay, aX, aY = a
    bx, by, bX, bY = b
    if a == b:
        return "eq"
    dx, dy = min(aX, bX) - max(ax, bx), min(aY, bY) - max(ay, by)
    if dx < 0 or dy < 0:
        return "dc"
    if dx == 0 or dy == 0:
        return "ec"
    if ax >= bx and ay >= by and aX <= bX and aY <= bY:
        return "ntpp" if ax > bx and ay > by and aX < bX and aY < bY else "tpp"
    if ax <= bx and ay <= by and aX >= bX and aY >= bY:
        return "ntppi" if ax < bx and ay < by and aX > bX and aY > bY else "tppi"
    return "po"


def extension(name, use_geos):
    def evaluate(x, y):
        a, b = fixture(x), fixture(y)
        if name == "sfIntersects":
            hit = relation(a, b) != "dc"
        else:
            hit = relation(a, b) == name[4:]
        if use_geos:
            from shapely import from_wkt

            f, g = from_wkt(str(x)), from_wkt(str(y))
            require(f.is_valid and g.is_valid, "Invalid example geometry")
            actual = (
                f.intersects(g) if name == "sfIntersects" else f.relate_pattern(g, PATTERNS[name[4:]])
            )
            require(actual == hit, "GEOS disagrees with the fixture interval check")
        return Literal(hit)

    return evaluate


def check(root, use_geos=False):
    (module,) = root.rglob("GeospatialOntology.ttl")
    cco = Graph().parse(module, format="turtle")
    require(
        (SITE, RDF.type, OWL.Class) in cco
        and (SITE, RDFS.label, Literal("Geospatial Site", lang="en")) in cco,
        "Unexpected CCO site identifier or label",
    )
    source = root / "external/GeoSPARQL/geo.ttl"
    require(hashlib.sha256(source.read_bytes()).hexdigest() == PIN, "Unexpected GeoSPARQL release")
    geo = Graph().parse(source, format="turtle")
    for term in [GEO.hasGeometry] + [GEO["rcc8" + k] for k in REL]:
        require((term, RDF.type, OWL.ObjectProperty) in geo, "Missing property " + str(term))
    require((GEO.asWKT, RDF.type, OWL.DatatypeProperty) in geo, "Missing WKT")
    mappings = root / "mappings"
    queries = root / "queries"

    def query(name):
        return (queries / (name + ".rq")).read_text(encoding="utf-8")

    demo = Graph().parse(mappings / "sites.ttl", format="turtle")
    rcc = (queries / "classify.rq").exists()
    code = (mappings / "footprints.rq").read_text(encoding="utf-8")
    out = demo.query(code).graph
    expected = set(REL.values()) if rcc else {"entrance", "remote", "corridor"}
    expected.add("reference")
    require(len(out) == 5 * len(expected), "Unexpected output triples")
    for key in expected:
        site, feature, geometry = APP[key], APP[key + "Feature"], APP[key + "Geometry"]
        value = demo.value(geometry, APP.validatedWKT, any=False)
        fixture(value)
        require(
            all(
                t in out
                for t in [
                    (feature, RDF.type, GEO.Feature),
                    (feature, APP.representsSite, site),
                    (feature, GEO.hasGeometry, geometry),
                    (geometry, RDF.type, GEO.Geometry),
                    (geometry, GEO.asWKT, value),
                ]
            ),
            "Missing or altered geometry projection",
        )
    # Invalid local records must never create a geometry in the output.
    f, g = APP.referenceFeature, APP.referenceGeometry
    old = demo.value(g, APP.validatedWKT)
    invalid = [
        (None, (f, APP.representsSite, APP.x)),
        (None, (f, APP.footprint, APP.y)),
        (None, (g, APP.validatedWKT, Literal("ambiguous"))),
        ((APP.reference, RDF.type, SITE), None),
        ((g, APP.validatedWKT, old), (g, APP.validatedWKT, Literal(str(old)))),
        ((f, APP.representsSite, APP.reference), (f, APP.representsSite, f)),
    ]
    if rcc:
        invalid.append(
            (
                (g, APP.validatedWKT, old),
                (g, APP.validatedWKT, Literal("POINT (3 3)", datatype=GEO.wktLiteral)),
            )
        )
    for remove, add in invalid:
        modified = Graph() + demo
        if remove:
            modified.remove(remove)
        if add:
            modified.add(add)
        trial = modified.query(code).graph
        require(
            len(trial) == len(out) - 5 and not list(trial.triples((f, None, None))),
            "Invalid record leaked into mapped output",
        )
    names = ["rcc8" + s for s in REL] if rcc else ["sfIntersects"]
    for name in names:
        register_custom_function(GEOF[name], extension(name, use_geos))
    try:
        if rcc:
            result = out.query(query("classify")).graph
            require(
                len(result) == 8
                and all((g, GEO["rcc8" + k], APP[v + "Geometry"]) in result for k, v in REL.items()),
                "Unexpected topology",
            )
            rows = [list(map(str, r)) for r in (out + result).query(query("relations"))]
            with (queries / "expected.csv").open(encoding="utf-8") as stream:
                require(rows == list(csv.reader(stream))[1:], "RCC8 result mismatch")
            require(
                not list(out.query(query("relations"))),
                "A missing assertion cannot count as disconnected",
            )
        else:
            require(len(list(out.query(query("inventory")))) == 4, "Inventory mismatch")
            require(
                [r.site for r in out.query(query("intersects"))] == [APP.corridor, APP.entrance],
                "Unexpected intersections",
            )
    finally:
        for name in names:
            unregister_custom_function(GEOF[name])
    print(
        "PASS",
        "RCC8 8 area relations" if rcc else "GeoSPARQL 4 mapped footprints, 2 intersections",
        "|",
        len(invalid),
        "negative records |",
        "fixture and GEOS" if use_geos else "fixture geometry functions",
    )


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("root", type=Path)
    cli.add_argument(
        "--geos", action="store_true", help="Independently compare Shapely/GEOS with the fixture tests"
    )
    opts = cli.parse_args()
    check(opts.root, opts.geos)
