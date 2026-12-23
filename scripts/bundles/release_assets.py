"""Check an export. Only --upload-draft can write, exclusively to the existing CCO v3.0 draft."""

import argparse
import json
import subprocess
from pathlib import Path
from urllib.parse import urlsplit

from build import (
    PACKAGE,
    PROFILES,
    VER,
    digest,
    encode,
    need,
    public_catalog,
    raw,
    read,
)

REPO = "CommonCoreOntology/CommonCoreOntologies"
TAG = "v" + VER
NAME = PACKAGE + "catalog.json"


def verified(assets, lock, expected):
    data = raw(assets / NAME)
    need(digest(data) == expected, "Catalog differs from the reviewed export")
    catalog = json.loads(data)
    rows = catalog["published"]
    names = [r["id"] for r in rows]
    need(
        names and names[0] == "Core" and names == [k for k in PROFILES if k in names],
        "Unexpected order or package",
    )
    paths = []
    records = []
    for key in names:
        base = assets / (PACKAGE + key)
        path = Path(str(base) + ".zip")
        side = path.with_suffix(".manifest.json")
        rec = read(side)
        need(
            rec["id"] == key and rec["filename"] == path.name and digest(raw(path)) == rec["sha256"],
            "Package identity or hash mismatch",
        )
        records.append(rec)
        paths += [path, side]
    rebuilt = public_catalog(records, assets, lock, catalog["date"])
    need(encode(rebuilt) == data, "Catalog does not reproduce from the approved archives")
    paths.append(assets / NAME)
    need(
        set(paths) == set(assets.iterdir()),
        "Unexpected assets. Only verified downloads and metadata belong here.",
    )
    return records, paths


def uploadable(records):
    for r in records:
        evidence = [r["approval"]]
        if "semanticReview" in r:
            evidence.append(r["semanticReview"]["evidence"])
        for link in evidence:
            host = urlsplit(link).hostname
            need(
                host
                and "." in host
                and not host.endswith((".invalid", ".test", ".example", ".localhost"))
                and host not in ("example.com", "example.net", "example.org"),
                "A real public decision link is required. Test fixtures cannot be uploaded.",
            )


def upload(paths, records, release_id, run=subprocess.check_output):
    uploadable(records)
    need(release_id > 0, "Expected a draft release ID")

    def check_draft():
        r = json.loads(
            run(["gh", "api", "--hostname", "github.com", f"repos/{REPO}/releases/{release_id}"])
        )
        need(
            r["id"] == release_id
            and r["draft"] is True
            and r["tag_name"] == TAG
            and not r.get("published_at"),
            "Expected the existing unpublished CCO draft for " + TAG,
        )
        return {a["name"]: a for a in r["assets"]}

    remote = check_draft()
    wanted = {p.name: p for p in paths}

    def same(asset):
        local = raw(wanted[asset["name"]])
        need(
            asset["state"] == "uploaded"
            and asset.get("digest") == "sha256:" + digest(local)
            and asset["size"] == len(local),
            "Existing asset differs or lacks a verified digest. Review " + asset["name"],
        )

    for n, a in remote.items():
        if n in wanted:
            same(a)
        else:
            need(not n.startswith(PACKAGE), "Unexpected bundle asset already on the draft " + n)
    # A retry can reuse matching assets. Never delete, overwrite or publish.
    for path in paths:
        current = check_draft()
        if path.name in current:
            same(current[path.name])
            continue
        run(["gh", "release", "upload", TAG, str(path.resolve()), "--repo", "github.com/" + REPO])
        same(check_draft()[path.name])
        print("Verified draft asset", path.name)
    print("The release remains a draft. Review the release on GitHub.")


def main():
    cli = argparse.ArgumentParser(description=__doc__, allow_abbrev=False)
    cli.add_argument("--assets", type=Path, required=True)
    cli.add_argument("--lock", type=Path, required=True)
    cli.add_argument("--sha256", required=True, help="Digest printed by the reviewed export")
    cli.add_argument(
        "--upload-draft",
        type=int,
        metavar="RELEASE_ID",
        help="Explicitly attach to the existing GitHub draft",
    )
    args = cli.parse_args()
    records, paths = verified(args.assets, read(args.lock), args.sha256)
    print("Verified", len(records), "packages and the release catalog.")
    if args.upload_draft is not None:
        upload(paths, records, args.upload_draft)
    else:
        print("Offline validation only. Nothing was uploaded.")


if __name__ == "__main__":
    try:
        main()
    except (OSError, ValueError, KeyError, subprocess.CalledProcessError) as error:
        raise SystemExit("Release check stopped. " + str(error))
