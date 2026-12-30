#!/usr/bin/env python3
# SPDX-License-Identifier: Apache-2.0
"""Publishes signed builds of one device: uploads the ZIPs, checks them, then updates the feeds.

Run it from the top of the tree after build.sh has written the feeds to the OTA checkout.
The feeds go out last, so that nobody is offered an update that cannot be downloaded yet.
"""
import argparse
import hashlib
import importlib.util
import json
from pathlib import Path
import shlex
import subprocess
import sys

FLAVORS = ("gapps", "vanilla")
SERVER = "frs.sourceforge.net"
PROJECT = "/home/frs/project/arcvelleos"


def run(command, dry_run=False, **options):
    print("+", shlex.join(map(str, command)))
    return None if dry_run else subprocess.run(command, check=True, **options)


def git(ota, *command):
    return subprocess.run(["git", "-C", str(ota), *command], check=True, text=True,
                          stdout=subprocess.PIPE).stdout.strip()


def sha256(path):
    digest = hashlib.sha256()
    with path.open("rb") as stream:
        for chunk in iter(lambda: stream.read(4 << 20), b""):
            digest.update(chunk)
    return digest.hexdigest()


def load_checker(ota):
    spec = importlib.util.spec_from_file_location("check_feeds", ota / "check_feeds.py")
    module = importlib.util.module_from_spec(spec)
    sys.dont_write_bytecode = True
    spec.loader.exec_module(module)
    return module


def changed_releases(ota, device, flavors, zips):
    """The releases of this device that are not on GitHub yet, with their local ZIPs."""
    releases = []
    for flavor in flavors:
        feed = ota / device / f"{flavor}.json"
        if not feed.exists() or not git(ota, "status", "--porcelain", "--", str(feed.relative_to(ota))):
            continue
        entries = json.loads(feed.read_text())
        if not entries:
            print(f"{flavor}: the update is withdrawn")
            continue
        file = entries[0]["files"][0]
        package = zips / file["filename"]
        if not package.is_file():
            raise SystemExit(f"{package} is missing")
        if package.stat().st_size != file["size"] or sha256(package) != file["sha256"]:
            raise SystemExit(f"{package.name} is not the build in {feed.name}. Build it again.")
        folder = file["url"].split("/project/arcvelleos/", 1)[1].rsplit("/", 1)[0]
        releases.append((package, folder))
        print(f"{flavor}: {package.name} matches its feed")
    return releases


def upload(releases, user, dry_run):
    target = f"{user}@{SERVER}"
    folders = {}
    for package, folder in releases:
        parts = folder.split("/")
        for i in range(1, len(parts) + 1):
            folders.setdefault("/".join(parts[:i]))
    # "-" lets sftp go on when a folder exists already.
    batch = "".join(f"-mkdir {PROJECT}/{folder}\n" for folder in folders)
    run(["sftp", "-b", "-", target], dry_run, input=batch, text=True)
    for package, folder in releases:
        run(["rsync", "--times", "--partial", "--progress", "-e", "ssh", str(package),
             f"{target}:{PROJECT}/{folder}/"], dry_run)
        # Compares checksums and must find nothing left to send.
        command = ["rsync", "--checksum", "--dry-run", "--itemize-changes", "-e", "ssh", str(package),
                   f"{target}:{PROJECT}/{folder}/"]
        result = run(command, dry_run, stdout=subprocess.PIPE, text=True)
        if result and result.stdout.startswith("<f"):
            raise SystemExit(f"{package.name} is damaged on SourceForge. Run this again.")


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("device")
    parser.add_argument("--user", help="your SourceForge name, for the SSH login")
    parser.add_argument("--flavor", choices=FLAVORS, action="append", help="only this build type")
    parser.add_argument("--zips", type=Path, default=Path.cwd(), help="folder with the signed ZIPs")
    parser.add_argument("--ota", type=Path, default=Path.cwd() / "OTA", help="checkout of the OTA repository")
    parser.add_argument("--dry-run", action="store_true", help="check only, upload and push nothing")
    args = parser.parse_args()
    ota, device = args.ota.resolve(), args.device
    if not args.dry_run and not args.user:
        parser.error("--user is needed to upload")

    releases = changed_releases(ota, device, args.flavor or FLAVORS, args.zips)
    paths = [f"{device}/{name}" for name in ("changelog.txt", *(f"{f}.json" for f in args.flavor or FLAVORS))
             if (ota / device / name).exists()]
    if not paths or not git(ota, "status", "--porcelain", "--", *paths):
        raise SystemExit(f"Nothing new for {device}. Build a signed release first.")

    checker = load_checker(ota)
    git(ota, "fetch", "--quiet", "arcvelle", "vertex")
    if git(ota, "rev-parse", "HEAD") != git(ota, "rev-parse", "FETCH_HEAD"):
        raise SystemExit("The OTA repository changed on GitHub. Run repo sync OTA, then try again.")
    errors, _ = checker.check(ota, "HEAD", online=False)
    if errors:
        raise SystemExit("\n".join(["Fix these first:", *errors]))

    if releases:
        upload(releases, args.user or "USER", args.dry_run)
    if args.dry_run:
        print("Dry run: nothing was uploaded or pushed")
        return
    # New files need a moment to reach the download servers.
    errors, warnings = checker.check(ota, "HEAD")
    if errors or warnings:
        raise SystemExit("\n".join(["The feeds were not published:", *errors, *warnings,
                                    "New uploads can take a few minutes. Run this again."]))

    git(ota, "add", "--", *paths)
    print(git(ota, "diff", "--cached", "--stat", "--", *paths))
    print(git(ota, "diff", "--cached", "--", *paths))
    if input(f"Publish this for every {device} user? [y/N] ").strip().lower() != "y":
        git(ota, "reset", "--quiet", "--", *paths)
        raise SystemExit("Not published. The ZIPs stay on SourceForge.")
    git(ota, "commit", "--quiet", "-m", f"OTA: {device}", "--", *paths)
    # Refused by GitHub if someone else published in the meantime.
    try:
        run(["git", "-C", str(ota), "push", "arcvelle", "HEAD:refs/heads/vertex"])
    except subprocess.CalledProcessError:
        git(ota, "reset", "--soft", "HEAD^")
        raise SystemExit("GitHub refused the feeds, so nothing was published. The ZIPs stay on SourceForge.")
    print("Published. Phones see it within a few minutes.")


if __name__ == "__main__":
    main()
