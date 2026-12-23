"""Prepare an isolated release input tree. Never change the checkout or mint term IRIs."""

import argparse
import datetime
import re
import tempfile
from pathlib import Path

import build
from rdflib import OWL, RDF, BNode, Graph, Literal, URIRef
from sourcefiles import (
    ALL,
    BASE,
    MERGED,
    MODULES,
    documents,
    metadata,
    need,
    raw,
    read_sources,
    verify_release,
)


class InSourceOrder(Graph):
    """Compare two copies of the same Turtle file without changing blank-node identity.

    Only the version annotations can move. Give each blank node a distinct name
    on first use so the two triple sets can be checked directly, even on large
    sets of repeated, otherwise indistinguishable anonymous restrictions.
    """

    def __init__(self):
        super().__init__()
        self.ids = {}

    def add(self, triple):
        def relabel(term):
            if isinstance(term, BNode):
                return self.ids.setdefault(term, BNode(str(len(self.ids))))
            return term

        return super().add(tuple(map(relabel, triple)))


def stamp(name, data, date):
    """Change the two version annotations on this ontology and check graph identity."""
    subject = URIRef(BASE + name[:-4])
    old = InSourceOrder().parse(data=data, format="turtle", publicID=str(subject))
    need(set(old.subjects(RDF.type, OWL.Ontology)) == {subject}, "Unexpected header in " + name)
    text = data.decode("utf-8")
    labels = list(old.objects(subject, OWL.versionInfo))
    targets = list(old.objects(subject, OWL.versionIRI))
    need(len(labels) == 1 and len(targets) <= 1, "Ambiguous version metadata in " + name)
    need(targets or name == MERGED, "Missing version IRI in " + name)
    current = labels[0]
    need(isinstance(current, Literal), "Expected one version string in " + name)
    old_label = "owl:versionInfo"
    # Preserve existing whitespace, entity order and every axiom outside the header.
    rx = r"(\b" + old_label + r"\s+)" + re.escape(current.n3())
    target = URIRef(BASE + date + "/" + name[:-4])
    label = Literal("Version " + build.VER, lang="en")
    text, count = re.subn(rx, lambda m: m[1] + label.n3(), text)
    need(count == 1, "Review versionInfo formatting in " + name)
    if targets:
        rx = r"(\bowl:versionIRI\s+)" + re.escape(targets[0].n3())
        text, count = re.subn(rx, lambda m: m[1] + target.n3(), text)
        need(count == 1, "Review versionIRI formatting in " + name)
    else:
        text += "\n" + subject.n3() + " owl:versionIRI " + target.n3() + " .\n"
    old.set((subject, OWL.versionInfo, label))
    old.set((subject, OWL.versionIRI, target))
    result = text.encode("utf-8")
    metadata(name, result, build.VER, date, True)
    check = InSourceOrder().parse(data=result, format="turtle", publicID=str(subject))
    need(set(old) == set(check), "Non-version edit in " + name)
    return result


def prepare(root, out, date, keys):
    need(datetime.date.fromisoformat(date).isoformat() == date, "Use YYYY-MM-DD")
    need(not out.exists() and not out.is_symlink(), "Choose a new destination")
    parts = {part for k in keys for part in build.PROFILES[k]["parts"]}
    choices = {build.COPIES[p] for p in parts if p in build.COPIES}
    if parts & set(build.geoview.GROUPS):
        choices.add("geospatial")
    choices = sorted(choices)
    read_sources(root, choices)
    paths = documents(root, choices)
    paths[MERGED] = root / "src/cco-merged" / MERGED
    to_stamp = MODULES | {
        ALL,
        MERGED,
        "MeasurementUnitCatalogOntology.ttl",
        "GeospatialExtensionOntology.ttl",
    }
    out.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=out.parent) as tmp:
        tree = Path(tmp) / "inputs"
        tree.mkdir()
        (tree / "LICENSE").write_bytes(raw(root / "LICENSE"))
        for name, src in sorted(paths.items()):
            dst = tree / src.relative_to(root)
            dst.parent.mkdir(parents=True, exist_ok=True)
            source = raw(src)
            dst.write_bytes(stamp(name, source, date) if name in to_stamp else source)
            if "cco-extracts" in src.parts:
                for extra in ("terms.csv", "LICENSE"):
                    if src.with_name(extra).exists():
                        dst.with_name(extra).write_bytes(raw(src.with_name(extra)))
        read_sources(tree, choices, build.VER, date)
        verify_release(tree, build.VER, date)
        need(not out.exists(), "Output already exists")
        tree.rename(out)
    print("Prepared release inputs in", out, "Review and run stage before export.")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--source", required=True, type=Path)
    parser.add_argument("--out", required=True, type=Path)
    parser.add_argument("--date", required=True)
    parser.add_argument("--profile", action="append", choices=list(build.PROFILES))
    args = parser.parse_args()
    prepare(args.source.resolve(), args.out.absolute(), args.date, build.choose(args.profile))
