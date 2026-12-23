#!/usr/bin/env python3
"""Rebuild a local preview using the legacy MRO procedure, without updating any release files."""

import argparse
import datetime
from pathlib import Path
import subprocess
import sys
import tempfile


HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
SCRIPTS = HERE / "scripts"
MODULES = ROOT / "src" / "cco-modules"
OUTPUT = ROOT / "build" / "artifacts" / "mro-preview"


def run(*args):
    subprocess.run(list(map(str, args)), cwd=ROOT, check=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--robot", type=Path, default=ROOT / "build" / "lib" / "robot.jar")
    parser.add_argument("--version", default="3.0-dev")
    parser.add_argument("--date", type=datetime.date.fromisoformat, default=datetime.date.today())
    args = parser.parse_args()
    try:
        from rdflib import Graph, Namespace, OWL, RDF
    except ImportError:
        parser.error("This optional preview requires rdflib. Install it in your Python environment.")
    robot = args.robot.resolve()
    if not robot.is_file():
        parser.error("Provide a local ROBOT jar using --robot PATH.")
    java = ["java", "-Xmx2g", "-jar", robot]
    modules = sorted(MODULES.glob("*.ttl"))
    if len(modules) != 11:
        parser.error("Expected eleven CCO modules. Review the preview inputs.")
    inputs = modules + [
        ROOT / "src/cco-imports/bfo-core.ttl",
        HERE.parent / "familial-relations/FamilialRelationsOntology.ttl",
        HERE / "ModalRelationOntologyAdditions.ttl",
    ]
    # Publish only a validated preview. Leave all checked-in files untouched.
    OUTPUT.mkdir(parents=True, exist_ok=True)
    destination = OUTPUT / "ModalRelationOntology.ttl"
    with tempfile.TemporaryDirectory(dir=OUTPUT) as work:
        merged, filtered, mapping, renamed, final = [
            Path(work) / f for f in ["merged.ttl", "filtered.ttl", "rename.csv", "renamed.ttl", "final.ttl"]
        ]
        run(*java, "merge", *(item for f in inputs for item in ("--input", f)),
            "--catalog", MODULES / "catalog-v001.xml", "--collapse-import-closure", "true", "--output", merged)
        run(sys.executable, SCRIPTS / "mro_extract.py", "--input", merged, "--output", filtered)
        run(*java, "query", "--input", filtered, "--query", SCRIPTS / "mro_rename.sparql", mapping)
        run(*java, "rename", "--input", filtered, "--mappings", mapping, "--output", renamed)
        run(sys.executable, SCRIPTS / "mro_postprocess.py", "--input", renamed, "--output", final,
            "--version", args.version, "--date", args.date.isoformat())

        graph = Graph().parse(final, format="turtle")
        cco = Namespace("https://www.commoncoreontologies.org/")
        mro = Namespace(str(cco) + "mro/")
        objects = set(graph.subjects(RDF.type, OWL.ObjectProperty))
        data = set(graph.subjects(RDF.type, OWL.DatatypeProperty))
        if set(graph.subjects(RDF.type, OWL.Ontology)) != {cco.ModalRelationOntology}:
            raise ValueError("Expected the Modal Relation Ontology IRI")
        if mro.mro00000001 not in objects or not data or objects.intersection(data):
            raise ValueError("Check object and data property declarations")
        for term in objects | data:
            if not str(term).startswith(str(mro)) or set(graph.objects(term, cco.ont00001760)) != {cco.ModalRelationOntology}:
                raise ValueError(f"Unexpected term or owner for {term}")
        retained = Graph().parse(HERE / "ModalRelationOntology.ttl", format="turtle")
        for role, present in [(OWL.ObjectProperty, objects), (OWL.DatatypeProperty, data)]:
            missing = set(retained.subjects(RDF.type, role)) - present
            if missing:
                raise ValueError(f"Preview would lose {len(missing)} properties of type {role}")
        run(*java, "validate-profile", "--input", final, "--profile", "DL",
            "--output", Path(work) / "profile.txt")
        final.replace(destination)
    print(f"Preview contains {len(objects)} object properties and {len(data)} data properties in {destination}")


if __name__ == "__main__":
    main()
