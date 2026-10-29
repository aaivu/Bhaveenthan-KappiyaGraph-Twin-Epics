#!/usr/bin/env python3
"""Download the Project Madurai e-texts listed in config/sources.json, or check the copies in data/raw.

The repository already contains the four HTML files (Project Madurai allows free distribution with
the header kept). Use this script to check them, or to fetch them again from the source:

    python3 scripts/download_texts.py --check   # compare data/raw/*.html with the recorded SHA-256
    python3 scripts/download_texts.py           # download again, then compare

If a downloaded file does not match, Project Madurai has changed the e-text since 2026-10-22, and the
line numbers and record ids of this release may no longer line up with it.
"""
import hashlib
import json
import pathlib
import sys
import time
import urllib.request

ROOT = pathlib.Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"
USER_AGENT = "KappiyaGraph-research/1.0 (academic corpus building)"


def fetch(url: str) -> bytes:
    req = urllib.request.Request(url, headers={"User-Agent": USER_AGENT})
    with urllib.request.urlopen(req, timeout=60) as r:
        return r.read()


def main() -> int:
    check_only = "--check" in sys.argv
    cfg = json.loads((ROOT / "config" / "sources.json").read_text(encoding="utf-8"))
    RAW.mkdir(parents=True, exist_ok=True)
    bad = 0
    for t in cfg["texts"]:
        name = t["utf8"].rsplit("/", 1)[-1]
        path = RAW / name
        if not check_only:
            path.write_bytes(fetch(t["utf8"]))
            time.sleep(1.0)  # be polite to the server
        if not path.exists():
            print(f"{name}: missing")
            bad += 1
            continue
        sha = hashlib.sha256(path.read_bytes()).hexdigest()
        ok = sha == t["sha256"]
        bad += not ok
        print(f"{name}: {'OK' if ok else 'DIFFERENT from the recorded version'}  sha256={sha[:16]}")
    return 1 if bad else 0


if __name__ == "__main__":
    sys.exit(main())
