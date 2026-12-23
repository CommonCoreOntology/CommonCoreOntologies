# Build CCO bundles

Core is the default. Each selection produces one ZIP with the same eleven modules, BFO, two Core entry points, catalog and notices. The website displays the choices approved for that release. The release catalog and per-package manifests carry the download addresses and checksums.

| Selection | What to open | Contents beyond Core |
|---|---|---|
| Core | `AllCoreOntology.ttl` or `CommonCoreOntologiesMerged.ttl` | None |
| UnitsOfMeasure | `Bundle.ttl` | Measurement Unit Catalog. The Units of Measure Ontology stays in Core. |
| AdministrativeRegions, LandUseAndSettlement, SpatialReferenceCatalog or SpecializedGeometryAndFrames | `Bundle.ttl` | One of four groups from the single Geospatial Extension Ontology |
| Standard | `Bundle.ttl` | Optional legacy combination of the catalog, all four groups and the earlier WKT declaration |
| Barcode, FamilialRelations or ModalRelations | `Bundle.ttl` | The selected CCO extract |
| QUDT, GistMeasurements, GeoSPARQL or RCC8 | `README.md` | The selected bridge, queries and its pinned external inputs |

Opening either Core file loads Core alone. Resolve imports with the adjacent XML catalog. The modular and merged files are alternative entry points. The optional import document preserves the identifiers and imports of the source ontologies. Geographic views have distinct package identifiers. The splitter checks their union against the source graph and keeps the original term identifiers. None of the external ontologies or mapping examples enter the Core import closure.

## Review a checkout

Run from the repository root with Python 3.10 or later, curl and a JDK (17 or later). The examples use Bash. Keep the workspace outside Git and use a new output path for each build.

```bash
set -euo pipefail
work="$(mktemp -d)"
python3 -m venv "$work/env"
py="$work/env/bin/python"
tools=scripts/bundles
"$py" -m pip install --only-binary=:all: --no-deps --require-hashes -r "$tools/requirements.txt"
"$py" -B "$tools/test.py" -v
"$py" -B -m unittest discover -s "$tools/tests" -p 'test_*.py'
"$py" -B "$tools/check.py" --source . --fetch-robot --out "$work/review"
```

The last command checks the ROBOT 1.9.5 digest. Use `--robot "$ROBOT_JAR"` to use a local copy. The read-only workflow checks Core and every available CCO selection from the five allowlisted extracts. Its internal tests also load the unsplit geographic source and available combined sources. External review issues never generate bundles.

If the checkout has a stale standalone file, the review log reports the axiom difference and the checker assembles a temporary copy for development tests. Only the seven inherited undeclared skos:changeNote uses in the development baseline are tolerated during review. The release checks reject any such findings. Review the original standalone file and correct its source before publishing. The checkout is left intact.

## Prepare a release after ontology review

Run the ordinary CCO quality controls and generate the accepted standalone merge first. This packaging step runs alongside the main release process. It reads the accepted checkout, including the paths introduced for CCO extracts, and produces a separate versioned copy. It does not regenerate the Modal Relation Ontology, modify the source tree or run the main release script. Verify the release tag and ontology sources separately.

Select explicit profiles from [the configuration](../../config/bundles/catalog.json). The following example starts with Core only. To include the unit catalog, use `profiles=(--profile UnitsOfMeasure)`. Repeat the flag for more selections. The builder always adds Core. Keep the selections identical for the reference and stage steps.

```bash
: "${RELEASE_DATE:?YYYY-MM-DD}" "${ROBOT_JAR:?Verified local ROBOT JAR}"
profiles=()
bridges=()
"$py" -B "$tools/prepare.py" --source . --date "$RELEASE_DATE" "${profiles[@]}" --out "$work/inputs"
```

Check the versioned copy. The preparer verifies that only the two ontology version annotations change on the eleven modules, AllCore, the standalone merge and the selected CCO-versioned extracts. Barcode, Familial Relations, Modal Relations and BFO retain their own versions. The release team must compare these outputs against the proposed release sources. Use a separately verified, identically versioned distribution for the reference.

```bash
: "${REFERENCE:?Independently checked input tree}"
"$py" -B "$tools/build.py" reference --source "$REFERENCE" --date "$RELEASE_DATE" \
  "${profiles[@]}" "${bridges[@]}" --out "$work/reference.json"
"$py" -B "$tools/build.py" stage --source "$work/inputs" --date "$RELEASE_DATE" \
  "${profiles[@]}" "${bridges[@]}" --lock "$work/reference.json" \
  --robot "$ROBOT_JAR" --out "$work/candidate"
```

Stage opens the actual package contents through the local import catalog, compares OWL axioms, checks OWL 2 DL, consistency and unsatisfiable named classes, and runs any selected mapping examples. Inspect `maintenance/checks.log`, `build.json` and the ZIPs. Approval is bound to exact ZIP and manifest bytes. A development preview cannot be promoted.

## Optional bridge inputs

Use the exact independently reviewed bridge version outside this repository. Put each adapter under its profile ID with `GUIDE.md`, `mappings/`, `queries/` and the supplied license, citation and provenance files in `external/<publisher key>/`. Publisher keys are QUDT, Gist and GeoSPARQL. Include LICENSE for QUDT, LICENSE.txt for gist and NOTICE.md for OGC. Retain all applicable notices. The measurement and geospatial tests describe the expected adapters and example data. Review those tests and pins together when upgrading a bridge.

For example, add QUDT to the selections before preparation. Before building the reference and candidate, run the following to retrieve and verify the publisher files.

```bash
: "${ADAPTERS:?Reviewed bridge working directory}"
"$py" -B "$tools/fetch_inputs.py" --profile QUDT --bridges "$ADAPTERS" --out "$work/bridges"
bridges=(--bridges "$work/bridges")
```

Repeat the profile flag for additional bridges. For offline operation add `--cache "$CACHE"` with the relevant QUDT.zip, Gist.zip and GeoSPARQL.ttl files. A complete verified input directory can also be used directly. Keep the prepared bridges, upstream sources and checksums outside the checkout. The worked examples test limited exchanges and spatial operations. They do not demonstrate universal compatibility. For spatial queries the fixture functions are limited to the test geometries. An optional independent check uses Shapely 2.1.2 and `tests/check_geo.py PATH --geos`.

## Export approved packages

Use `candidate/maintenance/decisions-template.json` to record the actual review decisions. All profiles start pending. Mark approved profiles with `state` set to `approved`. Include a public HTTPS decision link in `approval`, the maintainer name, and the reviewed SHA-256 of the ZIP and manifest in `approvedDigest` and `manifestSHA256`. The build summary lists these values. Core must be approved. Pending, withheld, rejected and omitted selections remain unavailable. Each bridge requires a separate semantic review bound to the ZIP, covering the mapping scope, source isolation, positive and negative cases and licenses. The measurement bridges also require a round trip. Approval and evidence links appear in the public manifests. Keep private notes separate.

```bash
: "${DECISIONS:?Reviewed decision file}"
"$py" -B "$tools/build.py" export --build "$work/candidate" --lock "$work/reference.json" \
  --decisions "$DECISIONS" --out "$work/export"
```

Keep the printed catalog SHA-256 with the independently reviewed release record. Check the export offline before uploading. Only files under `export/assets/` belong on the GitHub release. Keep the reference, decision inputs and temporary build files out of Git and the public download.

```bash
: "${CATALOG_SHA256:?Reviewed digest}"
"$py" -B "$tools/release_assets.py" --assets "$work/export/assets" \
  --lock "$work/reference.json" --sha256 "$CATALOG_SHA256"
```

The command above has no network side effects. When authorized, add `--upload-draft "$RELEASE_ID"` to attach the files to an existing draft tagged v3.0 using the signed-in GitHub CLI. Use the numeric release ID. This separate step checks existing assets, refuses conflicting names or unverified digests, and uploads the catalog last. It never publishes a release. Confirm every asset and the release notes on GitHub before publication.

## Connect the website

The [website repository](https://github.com/CommonCoreOntology/cco-webpage) owns rendering and the archive links. Before release, point its `scripts/sync_bundles.py` at the local export with `--assets "$work/export/assets" --sha256 "$CATALOG_SHA256"` for a read-only rehearsal. After publication run the following in the website release branch.

```bash
python3 -B scripts/sync_bundles.py --sha256 "$CATALOG_SHA256"
```

The sync verifies the catalog, manifests, ZIPs and their contents. Update the website release and vocabulary records together, run the website checks and review the PR. Until that switch, the current 2.2 links remain available and the 3.0 choices have no download buttons. No CCO workflow needs website write credentials.
