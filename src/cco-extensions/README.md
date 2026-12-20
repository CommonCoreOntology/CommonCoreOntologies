# CCO extensions

Barcode, Familial Relations, and the Modal Relation Ontology (MRO) are moving
to separate source repositories. All three retain their ontology and term IRIs.
This move does not deprecate any of the three extensions. The CCO core build
no longer generates MRO.

## Published ontology files

Use the links below to open the Turtle files in this repository. The dated
links identify the August 13, 2026 snapshots.

| Extension | Publication file | Dated snapshot |
|---|---|---|
| Barcode | [BarcodeOntology.ttl](../cco-iris/BarcodeOntology.ttl) | [2026-08-13](../cco-iris/2026-08-13/BarcodeOntology.ttl) |
| Familial Relations | [FamilialRelationsOntology.ttl](../cco-iris/FamilialRelationsOntology.ttl) | [2026-08-13](../cco-iris/2026-08-13/FamilialRelationsOntology.ttl) |
| Modal Relation | [ModalRelationOntology.ttl](../cco-iris/ModalRelationOntology.ttl) | [2026-08-13](../cco-iris/2026-08-13/ModalRelationOntology.ttl) |

The published MRO includes the modal counterparts of Familial Relations and
BFO properties. The complete distribution remains available.

## Updating an existing project

- **Ontology imports.** Keep your existing ontology and term IRIs. If a local
  catalog maps an IRI to a file under `src/cco-extensions/`, update the file
  location. For example, the published Barcode ontology is in
  `src/cco-iris/BarcodeOntology.ttl`.
- **File paths and raw URLs.** The former development paths are absent from
  this revision. A published file may differ from the development source.
  To reproduce an earlier build, pin the CCO revision you used and keep its
  source files and dependency versions together. Pin imported ontologies
  separately where an import uses an unversioned IRI.
- **MRO builds.** The former `make build-mro` target, its generator scripts,
  and `ModalRelationOntologyAdditions.ttl` belong to the MRO source project.
  The additions file is a build input. Use the complete MRO file above for
  the published ontology.

The three development sources and MRO build inputs remain in CCO history
at commit `5bbcfed7feb9184b459319e0797f2f7123a6e6b9`. Public source
repository links will be added when the destinations are confirmed.

## Candidate extensions

The [candidate directory](candidates/README.md) contains the
[Arguments](candidates/ArgumentsOntology/) and
[Military Ranks](candidates/MilitaryRanksOntology/) projects and their checks.
These candidates are outside the eleven CCO core modules.
