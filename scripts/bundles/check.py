#!/usr/bin/env python3
"""Read-only development check. Build local CCO previews from a source checkout."""
import argparse
import os
from pathlib import Path
import subprocess
import sys
from tempfile import TemporaryDirectory

import build
import geoview
import sourcefiles as src

HERE = Path(__file__).resolve().parent


def robot(path, download, work):
    if download:
        path = work / "robot.jar"
        subprocess.run(["curl", "-q", "--fail", "--location", "--silent", "--show-error",
                        "--proto", "=https", "--proto-redir", "=https", "--retry", "2",
                        "--max-time", "240", "--output", str(path), src.ROBOT_URL], check=True)
    path = path.expanduser().resolve()
    src.need(src.digest(src.raw(path)) == src.ROBOT_HASH, "Expected the verified ROBOT 1.9.5 jar")
    return path


def available(root):
    """Select only the CCO-owned inputs available on this branch."""
    extracts = root / "src/cco-extracts"
    keys = sorted(k for k in src.EXTRACTS if (extracts / k).exists())
    parts = {"Core", "BFO"} | {p for p, k in build.COPIES.items() if k in keys}
    if "geospatial" in keys:
        parts.update(geoview.GROUPS)
        parts.add("WKTCompatibility")
    profiles = [k for k, row in build.PROFILES.items()
                if row["kind"] in ("core", "extract") and set(row["parts"]) <= parts]
    src.need(profiles and profiles[0] == "Core", "Missing default Core")
    return keys, profiles


def snapshot(root, dest, keys):
    """Copy only build inputs. Leave the checkout's prior standalone file intact."""
    paths = list(src.documents(root, keys).values()) + [root / "LICENSE"]
    for key in keys:
        folder = root / "src/cco-extracts" / key
        if key in ("geospatial", "measurement-unit-catalog"):
            paths.append(folder / "terms.csv")
        if (folder / "LICENSE").is_file():
            paths.append(folder / "LICENSE")
    for path in paths:
        rel = path.relative_to(root)
        src.need(path.resolve().is_relative_to(root), "Source outside checkout " + str(rel))
        copy = dest / rel
        copy.parent.mkdir(parents=True, exist_ok=True)
        copy.write_bytes(src.raw(path))


def input_case(directory, source, keys):
    """Create an internal import check, never a published download choice."""
    data, records, lookup = source
    selected = [src.EXTRACTS[k][0] for k in keys]
    names = src.MODULES | {src.ALL, "bfo-core.ttl"} | set(selected)
    directory.mkdir()
    for name in sorted(names):
        src.need(src.closure(name, lookup, records) <= names, "Missing dependency for " + name)
        (directory / name).write_bytes(data[name])
    aliases = {n: [records[n]["iri"], records[n]["version_iri"]] for n in sorted(names)}
    (directory / src.CATALOG).write_bytes(build.aliases(aliases))
    if selected:
        imports = ", ".join("<" + records[n]["iri"] + ">" for n in [src.ALL] + selected)
        (directory / "Bundle.ttl").write_text(
            "@prefix owl: <http://www.w3.org/2002/07/owl#> .\n"
            "[] a owl:Ontology ; owl:imports " + imports + " .\n", encoding="utf-8")
    return directory


def prepare(root, dest, keys, jar, work):
    snapshot(root, dest, keys)
    source = src.read_sources(dest, keys)
    core = input_case(work / "Core", source, [])
    previous = root / "src/cco-merged" / src.MERGED
    if previous.exists():
        src.need(previous.resolve().is_relative_to(root), "Standalone outside checkout")
        (core / src.MERGED).write_bytes(src.raw(previous))
    # Also exercise the original, unsplit geographic extract and the combination of
    # all available sources. These are integration tests, not extra public bundles.
    cases = [core]
    if "geospatial" in keys:
        subprocess.run([sys.executable, "-B", HERE / "test_geoview.py",
                        dest / "src/cco-extracts/geospatial"], check=True)
        cases.append(input_case(work / "GeospatialSource", source, ["geospatial"]))
        if "measurement-unit-catalog" in keys and len(keys) > 2:
            cases.append(input_case(work / "UnitsAndPlaces", source,
                                    ["geospatial", "measurement-unit-catalog"]))
    if len(keys) > 1:
        cases.append(input_case(work / "CombinedSources", source, keys))
    merged = dest / "src/cco-merged" / src.MERGED
    cmd = ["java", "-Xmx2g", "-Dfile.encoding=UTF-8", "-cp", jar, HERE / "BundleCheck.java",
           "--merge-review", merged, *cases]
    result = subprocess.run(cmd, check=True, stdout=subprocess.PIPE, text=True)
    print(result.stdout, flush=True, end="")
    return result.stdout


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--source", type=Path, default=HERE.parents[1])
    cli.add_argument("--out", type=Path, required=True, help="New directory for review artifacts")
    deps = cli.add_mutually_exclusive_group()
    deps.add_argument("--robot", type=Path, default=Path(os.environ.get("ROBOT_JAR", "build/lib/robot.jar")))
    deps.add_argument("--fetch-robot", action="store_true", help="Download and verify ROBOT 1.9.5")
    args = cli.parse_args()
    root = args.source.expanduser().resolve()
    out = args.out.expanduser().absolute()
    src.need(not out.exists() and not out.is_symlink(), "Choose a new output directory")
    src.need(not out.resolve().is_relative_to(root / "src"), "Keep generated files outside src")
    keys, profiles = available(root)
    print("Local CCO profiles", ", ".join(profiles), flush=True)
    out.parent.mkdir(parents=True, exist_ok=True)
    with TemporaryDirectory(dir=out.parent, prefix="cco-check-") as tmp:
        work = Path(tmp).resolve()
        jar = robot(args.robot, args.fetch_robot, work)
        dest = work / "checkout"
        log = prepare(root, dest, keys, jar, work)
        preview = work / "preview"
        cmd = [sys.executable, "-B", HERE / "build.py", "preview", "--source", dest,
               "--robot", jar, "--out", preview]
        for profile in profiles:
            cmd.extend(["--profile", profile])
        subprocess.run(cmd, check=True)
        (preview / "source-checks.log").write_text(log, encoding="utf-8")
        src.need(not out.exists() and not out.is_symlink(), "Output appeared while checking")
        preview.rename(out)
    print("Review artifacts", out)
    print("For publication, stage the actual versioned sources and standalone file separately.")


if __name__ == "__main__":
    main()
