# Spatial Relations Ontology

Select this optional CCO module to use the eight object properties in [terms.csv](terms.csv). Their identifiers, definitions, scope notes and axioms are preserved. The curator value now points to `https://www.commoncoreontologies.org/SpatialRelationsOntology`.

Geospatial Ontology retains connected with (`ont00001810`), spatial part of (`ont00001944`) and has spatial part (`ont00001855`). Paths and tracks use the parthood pair. Each direction implies connection.

| Property | Identifier |
|---|---|
| disconnected with | ont00001838 |
| externally connects with | ont00001931 |
| partially overlaps with | ont00001797 |
| coincides with | ont00001791 |
| tangential part of | ont00001796 |
| has tangential part | ont00001909 |
| nontangential part of | ont00001827 |
| has nontangential part | ont00001989 |

Both arguments of each property are BFO immaterial entities. The module preserves the existing CCO interpretations. It imposes no requirement for exactly one relation per pair, contains no geometry functions and imports no GeoSPARQL vocabulary. A computed relation between two geometries alone provides insufficient evidence to assert the corresponding CCO property between their subjects.

## Loading

Open [SpatialRelationsOntology.ttl](SpatialRelationsOntology.ttl) with the adjacent [catalog](catalog-v001.xml). Preserve the repository layout under `src`. The module imports Geospatial Ontology. None of the eleven core modules imports this extract. The optional Geospatial Extension Ontology can be selected independently.

Projects using the transferred identifiers should load this module with the matching core. The identifiers in instance data remain valid. Queries filtering by curator should use the new value. An older core that still declares the eight properties can supply conflicting curator values.

To create a local file containing the module and its imports from the repository root, run

```sh
module=src/cco-extracts/spatial-relations
robot merge --catalog "$module/catalog-v001.xml" \
  --input "$module/SpatialRelationsOntology.ttl" \
  --collapse-import-closure true --output spatial-relations-with-imports.ttl
```

## Testing the extraction

Use JDK 17 or later with `ROBOT_JAR` pointing to ROBOT 1.9.5. Run the following from this branch with the original base revision available locally. For a rebased change set `BASE` to the actual commit immediately preceding the extraction.

```sh
(
  set -eu
  base=${BASE:-be687aea4bde17d61ed9c1b2390ca2a934a5825b}
  work=$(mktemp -d)
  git archive --output="$work/source.tar" "$base" src/cco-modules src/cco-imports src/cco-merged
  tar -xf "$work/source.tar" -C "$work"
  merge_cco() {
    catalog=$1
    input=$2
    output=$3
    shift 3
    java -jar "$ROBOT_JAR" merge --catalog "$catalog" --input "$input" "$@" \
      --collapse-import-closure true --output "$output"
  }
  core=src/cco-merged
  module=src/cco-extracts/spatial-relations
  merge_cco "$work/$core/catalog-v001.xml" "$work/$core/AllCoreOntology.ttl" "$work/before.owl"
  merge_cco "$core/catalog-v001.xml" "$core/AllCoreOntology.ttl" "$work/core.owl"
  merge_cco "$module/catalog-v001.xml" "$core/AllCoreOntology.ttl" "$work/restored.owl" \
    --input "$module/SpatialRelationsOntology.ttl"
  java -Xmx3g -cp "$ROBOT_JAR" .github/deployment/tests/SpatialRelationsExtractionTest.java \
    "$work/before.owl" "$work/core.owl" "$work/restored.owl"
  printf 'Comparison files are in %s\n' "$work"
)
```

The test compares axioms and annotations, checks the expected 25 logical axioms in the extract and classifies all three closures. It checks that the retained paths and tracks still imply the appropriate BFO parthood and connection relations. It also compares the class and property hierarchies and rejects new OWL 2 DL findings.
