#!/usr/bin/env python3
"""Fetch source packages that Debian's mirrors no longer have from snapshot.debian.org.

Usage: snapshot_sources.py MISSING FOLDER. MISSING has "name=version" lines.
Stops with an error if any package cannot be found, so a release never lacks source.
"""
import hashlib
import json
import sys
import time
import urllib.parse
import urllib.request
from pathlib import Path

SNAPSHOT = "https://snapshot.debian.org"


def get(url, tries=5):
    for attempt in range(tries):
        try:
            with urllib.request.urlopen(url, timeout=300) as answer:
                return answer.read()
        except OSError:
            if attempt == tries - 1:
                raise
            time.sleep(10 * (attempt + 1))


def fetch(name, version, folder):
    address = f"{SNAPSHOT}/mr/package/{urllib.parse.quote(name)}/{urllib.parse.quote(version)}/srcfiles?fileinfo=1"
    about = json.loads(get(address))
    for entry in about["result"]:
        digest = entry["hash"]
        names = {info["name"] for info in about["fileinfo"][digest]}
        target = folder / sorted(names)[0]
        if target.exists():
            continue
        data = get(f"{SNAPSHOT}/file/{digest}")
        if hashlib.sha1(data).hexdigest() != digest:
            raise ValueError(f"{target.name} came back changed")
        target.write_bytes(data)


def main():
    missing, folder = Path(sys.argv[1]), Path(sys.argv[2])
    wanted = [line.split("=", 1) for line in missing.read_text().split() if line]
    failed = []
    for name, version in wanted:
        try:
            fetch(name, version, folder)
            print(f"From snapshot.debian.org: {name} {version}", flush=True)
        except (OSError, ValueError, KeyError) as problem:
            failed.append(f"{name} {version}: {problem}")
    if failed:
        sys.exit("Could not find the source of:\n  " + "\n  ".join(failed))


if __name__ == "__main__":
    main()
