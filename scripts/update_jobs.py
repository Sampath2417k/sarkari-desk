#!/usr/bin/env python3
"""Run all automated source scrapers, then rebuild data/jobs.json.

Usage:
    python scripts/update_jobs.py                 # all automated sources
    python scripts/update_jobs.py --source freejobalert
    python scripts/update_jobs.py --list

The source registry lives in data/sources.json.  Each scraper writes
data/scraped/<source-id>.json (git-ignored staging data) and the normalizer
scripts/build_jobs.py produces the published data/jobs.json.
"""
from __future__ import annotations

import argparse
import importlib
import json
import os
import subprocess
import sys
import time
import traceback
from datetime import datetime, timedelta, timezone

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SCRIPTS_DIR = os.path.join(ROOT, "scripts")
if SCRIPTS_DIR not in sys.path:
    sys.path.insert(0, SCRIPTS_DIR)

from scrapers.common import now_iso, today_ist, write_source_output  # noqa: E402

REGISTRY_PATH = os.path.join(ROOT, "data", "sources.json")
STATUS_PATH = os.path.join(ROOT, "data", "scrape_status.json")
JOBS_PATH = os.path.join(ROOT, "data", "jobs.json")


def load_registry() -> dict:
    with open(REGISTRY_PATH, encoding="utf-8") as f:
        return json.load(f)


def load_status() -> dict:
    if os.path.exists(STATUS_PATH):
        try:
            with open(STATUS_PATH, encoding="utf-8") as f:
                return json.load(f)
        except Exception:
            pass
    return {"lastRun": None, "sources": {}}


def run_source(src: dict) -> dict:
    t0 = time.time()
    result = {"status": "error", "count": 0, "durationSeconds": 0, "error": None}
    try:
        module = importlib.import_module(f"scrapers.{src['module']}")
        jobs = module.scrape()
        if not isinstance(jobs, list) or not jobs:
            raise RuntimeError("scraper returned no jobs")
        # Normalize identity fields in case a scraper forgot them.
        for job in jobs:
            if isinstance(job, dict):
                job["source"] = src["name"]
                if not job.get("lastVerified"):
                    job["lastVerified"] = today_ist().isoformat()
        write_source_output(src["id"], src["name"], jobs)
        result["status"] = "ok"
        result["count"] = len(jobs)
    except Exception as exc:  # keep other sources running if one fails
        result["error"] = f"{type(exc).__name__}: {exc}"
        print(f"  ! {src['id']} failed: {result['error']}", file=sys.stderr)
        traceback.print_exc()
    result["durationSeconds"] = round(time.time() - t0, 1)
    result["finishedAt"] = now_iso()
    return result


def main() -> int:
    parser = argparse.ArgumentParser(description="Update Sarkari Desk job dataset")
    parser.add_argument("--source", action="append", help="Run only this source id (repeatable)")
    parser.add_argument("--list", action="store_true", help="List registered automated sources and exit")
    parser.add_argument("--no-build", action="store_true", help="Skip rebuilding data/jobs.json")
    args = parser.parse_args()

    registry = load_registry()
    sources = [s for s in registry.get("sources", []) if s.get("automated")]
    if args.list:
        for s in sources:
            print(f"{s['id']:16s} {s['name']:18s} {s['module']}")
        return 0

    if args.source:
        wanted = set(args.source)
        unknown = wanted - {s["id"] for s in sources}
        if unknown:
            print(f"Unknown source id(s): {', '.join(sorted(unknown))}", file=sys.stderr)
            return 2
        sources = [s for s in sources if s["id"] in wanted]

    print(f"Updating {len(sources)} source(s) on {today_ist().isoformat()} (IST)")
    status = load_status()
    status.setdefault("sources", {})

    successes = 0
    failures = 0
    for src in sources:
        print(f"\n==> {src['name']} ({src['id']})")
        result = run_source(src)
        status["sources"][src["id"]] = {
            "name": src["name"],
            **result,
        }
        if result["status"] == "ok":
            successes += 1
            print(f"    ok: {result['count']} active listings in {result['durationSeconds']}s")
        else:
            failures += 1

    status["lastRun"] = now_iso()
    status["cutoffDate"] = today_ist().isoformat()

    if successes == 0:
        print("\nNo source succeeded; leaving data/jobs.json untouched.", file=sys.stderr)
        with open(STATUS_PATH, "w", encoding="utf-8", newline="\n") as f:
            json.dump(status, f, ensure_ascii=False, indent=2)
            f.write("\n")
        return 1

    if not args.no_build:
        print("\n==> Rebuilding data/jobs.json")
        build = subprocess.run(
            [sys.executable, os.path.join(SCRIPTS_DIR, "build_jobs.py")],
            cwd=ROOT,
        )
        if build.returncode != 0:
            print("build_jobs.py failed", file=sys.stderr)
            return build.returncode
        try:
            with open(JOBS_PATH, encoding="utf-8") as f:
                data = json.load(f)
            status["totalActiveJobs"] = data.get("total")
            status["generatedAt"] = data.get("generatedAt")
        except Exception:
            pass

    with open(STATUS_PATH, "w", encoding="utf-8", newline="\n") as f:
        json.dump(status, f, ensure_ascii=False, indent=2)
        f.write("\n")

    print(f"\nDone: {successes} source(s) ok, {failures} failed. Status -> data/scrape_status.json")
    # Partial success still publishes fresh data; failures are recorded in scrape_status.json.
    return 0 if successes > 0 else 1


if __name__ == "__main__":
    raise SystemExit(main())
