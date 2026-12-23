# CCO extracts

CCO maintains these optional ontologies here. The eleven modules can be used on their own. Import the extracts your application needs alongside the matching version of CCO.

| Extract | Development source | When to use it |
|---|---|---|
| Barcode | [BarcodeOntology.ttl](barcode/BarcodeOntology.ttl) | Describe barcodes and their representations. |
| Familial Relations | [FamilialRelationsOntology.ttl](familial-relations/FamilialRelationsOntology.ttl) | Describe family relationships. |
| Modal Relations | [ModalRelationOntology.ttl](modal-relations/ModalRelationOntology.ttl) | Use the modal counterparts of relations. Include Familial Relations for its corresponding source relations. |

The [Measurement Unit Catalog change](https://github.com/CommonCoreOntology/CommonCoreOntologies/pull/984) supplies the fourth extract under `measurement-unit-catalog/`. It preserves the legacy unit vocabulary. See the Units of Measure entry in the [module list](../README.md) for the applicable version.

## Imports

Keep existing ontology and term IRIs. If you used a source path under `src/cco-extensions/`, point your loader at the corresponding file above. The XML catalogs beside these files resolve CCO and BFO from the same checkout. Published documents and historical versions remain under [cco-iris](../cco-iris/). Use the [AllCore entry point](../cco-merged/AllCoreOntology.ttl) to load all eleven modules.

## Modal Relations preview

The retained ontology is the original source. Its generation procedure includes BFO and Familial Relations. The additions file contains build input. Keep it out of application imports. To generate a preview from the local sources, use a Python environment with RDFLib, Java 17 or later and ROBOT 1.9.5. From the repository root, run

```sh
python3 src/cco-extracts/modal-relations/build_preview.py --robot build/lib/robot.jar --version 3.0-dev
```

The preview is written to `build/artifacts/mro-preview/ModalRelationOntology.ttl`. Review new modal relations before publishing. The standard eleven-module build does not regenerate this file.

## Review

Run the extract checks from the repository root with the same ROBOT jar.

```sh
java -Xmx3g -cp build/lib/robot.jar .github/deployment/tests/RetainedExtractsTest.java
```

The test checks the import closure, term ownership, the OWL 2 DL profile, consistency and satisfiability. It exercises the four extracts together when the Measurement Unit Catalog is present. ARGO and Military Ranks remain independent candidates.
