# Measurement Unit Catalog Ontology

CCO maintains this optional extract in `src/cco-extracts/measurement-unit-catalog/`. The eleven modules can be used without the catalog. The ontology supplies 27 unit classes, 141 named individuals and the two SI annotation properties. The original 170 term IRIs and their axioms are retained. Only their curating ontology changes. No terms are deprecated.

| Resource | Ontology IRI |
|---|---|
| Units of Measure Ontology | `https://www.commoncoreontologies.org/UnitsOfMeasureOntology` |
| Measurement Unit Catalog Ontology | `https://www.commoncoreontologies.org/MeasurementUnitCatalogOntology` |

## Which file to open

For general measurement reporting, open CCO as usual. For named units such as the newton, use [the catalog](MeasurementUnitCatalogOntology.ttl). It imports Units of Measure, which supplies the general vocabulary. To use all eleven CCO modules and the catalog, load the [AllCore entry point](../../cco-merged/AllCoreOntology.ttl) and the catalog in the same application ontology.

For example, save this Turtle alongside the catalog and resolve imports using [catalog-v001.xml](catalog-v001.xml).

```turtle
@prefix owl: <http://www.w3.org/2002/07/owl#> .
@prefix cco: <https://www.commoncoreontologies.org/> .

<urn:example:measurements> a owl:Ontology ;
    owl:imports cco:AllCoreOntology, cco:MeasurementUnitCatalogOntology .
```

Use the two development sources from the same checkout. The mapping file resolves imports locally. The catalog has a new ontology IRI and requires a separate public route before release. The checked-in merged release and the dated historical files remain unchanged. Avoid mixing 2.2 files and this development catalog in the same import closure.

## Migration

Applications that previously obtained named units through Units of Measure or AllCore must add the catalog import. Keep existing term IRIs. In queries filtered by `cco:ont00001760`, use the catalog IRI for the 170 transferred terms. [The inventory](terms.csv) lists those terms with labels and OWL types. The remaining 22 terms stay in Units of Measure.

## Release and maintenance

Submit changes to this directory in the CCO repository. When packaging the catalog, include the [CCO license](LICENSE), a compatible CCO release and matching local import mappings. Regenerate the legacy term documents from the catalog, preserve historical identifiers and verify all resolver routes before distribution. This change leaves existing unit classifications in place. Unit corrections, external mappings and bundle generation have separate reviews.
