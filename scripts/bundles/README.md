# CCO distribution checks

Run these checks in an integration checkout before assembling release assets. The program reads source files and creates a new output folder. It leaves the checkout, public identifiers, tags and releases unchanged.

## Choose files

| Need | File to open |
|---|---|
| CCO in one file, including BFO | `CommonCoreOntologiesMerged.ttl` |
| Eleven modules with local imports | Unzip the modules archive and open `AllCoreOntology.ttl`. |
| CCO with one or more extracts | Unzip the selected archive and open `Bundle.ttl`. |

Keep each archive in its own directory. Use an OWL loader with the adjacent `catalog-v001.xml`. A plain RDF parser only reads the triples in the entry file. The standalone file is an alternative way to load the same eleven modules and BFO. Avoid loading it alongside the modular files.

`Bundle.ttl` is an anonymous import document. It loads AllCore and the selected extracts without changing the IRI or imports of any existing ontology. Applications can use those same import statements. The package includes a local catalog for both ontology and version IRIs, source files, notices, a manifest and checksums. For the two proposed transfers it includes the applicable inventories.

## Build review files

Use Python 3.9 or later, pip and a JDK with source-file support (17 or later). From the repository root, create a disposable environment.

```sh
work="$(mktemp -d)"
python3 -m venv "$work/env"
py="$work/env/bin/python"
"$py" -m pip install --only-binary=:all: --no-deps --require-hashes -r scripts/bundles/requirements.txt
"$py" -B scripts/bundles/test.py -v
"$py" -B scripts/bundles/build.py --fetch-robot --output "$work/cco"
```

The last command downloads ROBOT 1.9.5 into temporary storage and checks its digest. For a fully local build with dependencies installed, replace `--fetch-robot` with `--robot /path/to/robot.jar`. The workflow uses the same builder. No ontology imports require network access.

Use these additional commands only in a checkout that contains the relevant extract source files.

```sh
"$py" -B scripts/bundles/build.py --fetch-robot --output "$work/choices" --all
"$py" -B scripts/bundles/build.py --fetch-robot --output "$work/pair" \
  --extract measurement-unit-catalog --extract geospatial
```

Each build includes the modular distribution and the standalone file. Repeat `--extract` for a custom set. The supported names are `barcode`, `familial-relations`, `geospatial`, `measurement-unit-catalog` and `modal-relations`. An explicit missing choice fails. The `--all` option tests recognized extracts present in `src/cco-extracts/` individually and together, plus the units and places pair when available. It fails when none are present. Check the list in `bundles.json` against the release decision. File presence cannot establish that a proposal has been accepted.

## What the checks establish

- Build from the source modules, even when the repository's last merged artifact belongs to a previous release. Verify file identities, version IRIs, import closure, unique term ownership and inventories. Both directions of the Information Entity and Units of Measure dependency can resolve through the catalog.
- Load the actual unzipped package in OWLAPI via ROBOT's XML catalog mapper. Reject fallback to a remote import. Verify the exact set of loaded documents. Use HermiT to test consistency and unsatisfiable named classes.
- Compare the standalone OWL axiom set against the union of the eleven modules and BFO. Ontology headers are separate from that comparison. Exclude extracts from both base entry points.
- Check the 170 original catalog identifiers and OWL types, with either all four added classes from #994 or none. Run the independent migration and domain tests on the relevant branches too. These checks do not establish unchanged inferences.
- Report the known undeclared `skos:changeNote` findings on seven legacy data properties in development builds only. All other profile failures stop the build. Release validation requires OWL 2 DL throughout.

The review output preserves source header values for modules and extracts. The generated review merge carries a development label. Do not distribute review files as dated releases.

## Validate a staged release

After release preparation, supply both `--release VERSION` and `--date YYYY-MM-DD` with the actual intended values. For example, substitute the staged version and date in this command.

```sh
"$py" -B scripts/bundles/build.py --fetch-robot --output "$work/candidate" \
  --all --release "$VERSION" --date "$DATE"
(cd "$work/candidate" && shasum -a 256 -c SHA256SUMS)
```

This mode reads the staged standalone file and verifies its content. It checks the matching version and date on the eleven modules, AllCore, the standalone file and the new measurement and geospatial extracts when selected. Barcode, Familial Relations and Modal Relations keep their own versions. Review the versions recorded in each manifest. The builder neither stamps the files nor publishes them. Preserve all historical release assets. Verify public identifier routes independently after publication.

The output index is for release tooling. Website listings should use published assets only. Independently maintained ontologies and mappings have their own release process. The builder leaves the mappings list empty and never scans candidate projects, pulls external ontologies or adds QUDT, gist or GeoSPARQL imports.
