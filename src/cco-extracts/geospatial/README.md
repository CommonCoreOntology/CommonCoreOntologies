# Geospatial Extension Ontology

This optional CCO extract contains 20 classes and seven named individuals. Projects that use these terms should load the extract alongside their CCO modules. Existing data can keep the original identifiers.

| Group | Source module | Terms |
|---|---|---:|
| Administrative regions | Agent | 11 |
| Land use and settlement | Geospatial | 5 |
| Spatial reference catalog | Information Entity | 7 |
| Major, Minor, Semi-Major and Semi-Minor Axis | Geospatial | 4 |

Coordinate System Axis and its x-Axis, y-Axis and z-Axis subclasses stay in Information Entity. The extract contains the Earth-Centered Earth-Fixed Coordinate System (ECEF) and preserves its definition of the directions specified by those axes.

Pitch Axis, Roll Axis and Yaw Axis stay in Geospatial because the corresponding Orientation definitions in Quality refer to them.

## Loading

Open [GeospatialExtensionOntology.ttl](GeospatialExtensionOntology.ttl) with the adjacent [XML catalog](catalog-v001.xml). The catalog resolves the three direct imports and their dependencies from the same CCO checkout. Preserve the relative layout of the directories under `src`. Loading the eleven core modules alone excludes these 27 terms.

To produce a local file containing the extract and its import closure, run this command from the repository root with ROBOT installed.

```sh
robot merge --catalog src/cco-extracts/geospatial/catalog-v001.xml \
  --input src/cco-extracts/geospatial/GeospatialExtensionOntology.ttl \
  --collapse-import-closure true --output geospatial-with-imports.ttl
```

## Migration

The [term inventory](terms.csv) records each term's type, group, identifier, source ontology and destination. Labels, definitions, logical axioms, examples and citations remain unchanged. Each term's `is curated in ontology` annotation (`ont00001760`) points to `https://www.commoncoreontologies.org/GeospatialExtensionOntology`, the ontology containing its definition. Queries filtering on the previous curating ontology should use this value for the transferred terms.

The extract imports Agent, Geospatial and Information Entity. No core module imports the extract. Clients using a premerged release should avoid loading older copies of the moved records alongside the extract, since that can introduce two curation values for each term.
