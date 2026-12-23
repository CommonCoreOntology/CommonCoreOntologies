"""Fill a separate bridge working directory with verified publisher files."""

import argparse
import tempfile
from pathlib import Path
from urllib.request import Request, urlopen
from zipfile import ZipFile

from build import GEOLOCK, PROFILES, PUBLISHERS, digest, external, folder, need, raw


def members(part, source):
    if part == "GeoSPARQL":
        data = raw(source)
        need(digest(data) == GEOLOCK["files"]["external/GeoSPARQL/geo.ttl"], "Wrong OGC input")
        return {"geo.ttl": data}
    spec = PUBLISHERS[part]
    if "zip_sha256" in spec:
        need(digest(raw(source)) == spec["zip_sha256"], "Unexpected publisher archive")
    result = {}
    with ZipFile(source) as archive:
        for filename, expected in spec["members"].items():
            found = [
                info
                for info in archive.infolist()
                if not info.is_dir() and Path(info.filename).name == filename
            ]
            need(
                len(found) == 1 and found[0].file_size <= 180_000_000,
                "Missing or ambiguous member " + filename,
            )
            result[filename] = archive.read(found[0])
            need(digest(result[filename]) == expected, "Publisher file changed " + filename)
    return result


def download(part, target):
    spec = GEOLOCK if part == "GeoSPARQL" else PUBLISHERS[part]
    with (
        urlopen(
            Request(spec["asset"], headers={"User-Agent": "CCO-bundle-inputs"}), timeout=90
        ) as response,
        target.open("xb") as out,
    ):
        need(response.status == 200 and response.geturl().startswith("https://"), "Expected HTTPS")
        for chunk in iter(lambda: response.read(1048576), b""):
            need(out.tell() + len(chunk) < 600_000_000, "Publisher download too large")
            out.write(chunk)


def hydrate(bridges, profiles, dest, cache=None):
    """Copy the selected guides, notices, mapping and queries, then add pinned external TTLs."""
    need(not dest.exists() and not dest.is_symlink(), "Provide a new bridge output folder")
    need(len(profiles) == len(set(profiles)), "Duplicate input")
    dest.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.TemporaryDirectory(dir=dest.parent) as tmp:
        tmp = Path(tmp)
        outputs = tmp / "bridges"
        official = {}
        for key in profiles:
            part = PROFILES[key]["parts"][2]
            if part not in official:
                filename = part + (".ttl" if part == "GeoSPARQL" else ".zip")
                source = (cache or tmp) / filename
                if cache is None:
                    download(part, source)
                official[part] = members(part, source)
            for name, data in folder(bridges / key).items():
                destination = outputs / key / name
                destination.parent.mkdir(parents=True, exist_ok=True)
                destination.write_bytes(data)
            ext = outputs / key / "external" / part
            ext.mkdir(parents=True, exist_ok=True)
            for filename, data in official[part].items():
                member = ext / filename
                if member.exists():
                    need(raw(member) == data, "Pre-existing file differs from official source")
                else:
                    member.write_bytes(data)
            external(key, outputs)
            print("Verified publisher input for", key)
        outputs.rename(dest)


if __name__ == "__main__":
    cli = argparse.ArgumentParser(description=__doc__)
    choices = [k for k, p in PROFILES.items() if p["kind"] == "external"]
    cli.add_argument("--profile", choices=choices, action="append", required=True)
    cli.add_argument(
        "--bridges", type=Path, required=True, help="Input directory of versioned adapters and notices"
    )
    cli.add_argument("--out", type=Path, required=True)
    cli.add_argument(
        "--cache", type=Path, help="Offline publisher inputs named Gist.zip, QUDT.zip, GeoSPARQL.ttl"
    )
    args = cli.parse_args()
    hydrate(args.bridges, args.profile, args.out, args.cache)
