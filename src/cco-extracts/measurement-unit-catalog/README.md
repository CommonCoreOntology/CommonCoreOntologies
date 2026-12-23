# Measurement Unit Catalog Ontology

CCO maintains this optional extract in `src/cco-extracts/measurement-unit-catalog/`. The eleven modules can be used without the catalog. The ontology supplies 31 unit classes, 141 named individuals and two SI annotation properties. The original extraction preserved 170 identifiers and their axioms apart from the change of curator. The corrections below retain those identifiers and add four classes. No terms are deprecated.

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

Applications that previously obtained named units through Units of Measure or AllCore must add the catalog import. Keep existing term IRIs. In queries filtered by `cco:ont00001760`, use the catalog IRI for the 170 transferred terms. [The inventory](terms.csv) lists all 174 catalog terms with labels and OWL types. The remaining 22 terms stay in Units of Measure.

## Classification changes after extraction

Queries that filter on the former classifications can return different results. All existing identifiers remain in use.

| Unit | Current treatment |
|---|---|
| Joule, erg, calorie and British thermal unit | Energy and work. Power requires a rate. |
| Horsepower | Power. A numerical conversion requires the horsepower convention. |
| Volt and milliampere | Electric potential difference and electric current, respectively. |
| Volt ampere and kilovolt ampere | Apparent power. A numerical value in VA alone does not determine active power in W. |
| Decibel isotropic | Antenna gain relative to an isotropic radiator. |
| Newton second per kilogram | Measurement Unit. Its dimension is length divided by time. The legacy record does not establish a more specific quantity kind. |
| Barye | Pressure. The earlier spelling Bayre Measurement Unit remains a searchable alternative. |
| Quartic meter | Area moment of inertia. The revised definition concerns the distribution of area about an axis. |

The temperature and work definitions now distinguish temperature from thermal energy and work from displacement. The four new classes are direct subclasses of Measurement Unit. No disjointness or conversion rules are added. Use the [NIST conversion tables](https://www.nist.gov/pml/special-publication-811/nist-guide-si-appendix-b-conversion-factors/nist-guide-si-appendix-b9) to distinguish conventions for the calorie, British thermal unit and horsepower.

## Release and maintenance

Submit changes to this directory in the CCO repository. When packaging the catalog, include the [CCO license](LICENSE), a compatible CCO release and matching local import mappings. Regenerate the legacy term documents from the catalog, preserve historical identifiers and verify all resolver routes before distribution. External mappings and bundle generation have separate reviews.
