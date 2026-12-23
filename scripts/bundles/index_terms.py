"""Build a searchable inventory from explicit RDF labels and declarations. No import lookup."""

from collections import defaultdict

O = "http://www.w3.org/2002/07/owl#"
R = "http://www.w3.org/2000/01/rdf-schema#"
T = "http://www.w3.org/1999/02/22-rdf-syntax-ns#type"
K = "http://www.w3.org/2004/02/skos/core#"
C = "https://www.commoncoreontologies.org/"
G = "http://www.opengis.net/ont/geosparql#"
Q = "http://qudt.org/"
PREF = {
    "mro": C + "mro/",
    "cco": C,
    "bfo": "http://purl.obolibrary.org/obo/BFO_",
    "geo": G,
    "gist": "https://w3id.org/semanticarts/ns/ontology/gist/",
    "gistd": "https://w3id.org/semanticarts/ns/data/gist/",
    "unit": Q + "vocab/unit/",
    "qudt": Q + "schema/qudt/",
    "quantitykind": Q + "vocab/quantitykind/",
    "qkdv": Q + "vocab/dimensionvector/",
    "draft": "https://example.org/cco/review/",
    "record": "https://example.org/cco/spatial-records/terms/",
}
LABELS = [K + "prefLabel", R + "label", "https://schema.org/name", "http://schema.org/name"]
ALT = {K + "altLabel", K + "notation", Q + "schema/qudt/symbol", Q + "schema/qudt/ucumCode"}


def turtle(data):
    from rdflib import Graph, Literal, URIRef

    g = Graph().parse(data=data, format="turtle", publicID="urn:bundle:index:")
    for s, p, o in g:
        if isinstance(s, URIRef) and isinstance(o, (URIRef, Literal)):
            yield str(s), str(p), str(o), str(getattr(o, "language", "") or "")


def compact(s):
    for p, n in PREF.items():
        if s.startswith(n):
            return p + ":" + s[len(n) :]
    return s


def extract(triples):
    types = defaultdict(set)
    labels = defaultdict(list)
    alt = defaultdict(set)
    old = set()
    for s, p, o, lang in triples:
        if p == T:
            types[s].add(o)
        if p in [O + "deprecated", Q + "schema/qudt/deprecated"] and o in ["true", "1"]:
            old.add(s)
        if p in LABELS and o.strip():
            lang = lang.lower()
            rank = 0 if lang == "en" else (1 if not lang else 2 if lang.startswith("en-") else 3)
            labels[s].append((rank, LABELS.index(p), " ".join(o.split())))
        if p in ALT and o.strip():
            alt[s].add(" ".join(o.split()))
    rows = []
    for s in sorted(labels):
        ts = types[s]
        if O + "Ontology" in ts:
            continue
        tag = compact(s)
        if O + "ObjectProperty" in ts:
            k = "Relation"
        elif O + "DatatypeProperty" in ts:
            k = "Data property"
        elif O + "AnnotationProperty" in ts:
            k = "Annotation"
        elif O + "Class" in ts or R + "Class" in ts:
            k = "Class"
        elif R + "Datatype" in ts:
            k = "Data type"
        elif Q + "schema/qudt/Unit" in ts:
            k = "Unit"
        elif Q + "schema/qudt/QuantityKind" in ts:
            k = "Quantity kind"
        elif O + "NamedIndividual" in ts or ts:
            k = "Individual"
        else:
            continue
        top = min(labels[s])[2]
        other = (alt[s] | {x[2] for x in labels[s] if x[0] < 3}) - {top}
        rows.append([tag, top, k, sorted(other), int(s in old)])
    return sorted(rows, key=lambda x: (x[1].casefold(), x[0]))
