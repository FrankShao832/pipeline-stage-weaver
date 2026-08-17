"""assemble_batch.py — farm-friendly batch assembly (P3W3).

Reads shot specs from a CSV (show,seq,shot[,out_root]) or command-line
triplets; runs `stage-weaver assemble` per shot, reports per-shot results,
and NEVER stops on a single failure (farm semantics).

Usage:
    python scripts/assemble_batch.py shots.csv [--dry-run]
    python scripts/assemble_batch.py --shot CyberPunk seq001_city cy_city_0010 \\
                                     --shot DragonLand seq001_forest dl_for_0010 \\
                                     [--dry-run]
"""

from __future__ import annotations

import argparse
import csv
import subprocess
import sys
from pathlib import Path

REPO = Path(__file__).resolve().parent.parent
BIN = REPO / "env" / "bin" / "stage-weaver"


def _run_one(show: str, seq: str, shot: str, dry_run: bool) -> tuple[bool, str]:
    cmd = [
        str(BIN),
        "assemble",
        "--show", show,
        "--seq", seq,
        "--shot", shot,
    ]
    if dry_run:
        cmd.append("--dry-run")
    try:
        proc = subprocess.run(cmd, capture_output=True, text=True, timeout=120)
        ok = proc.returncode == 0
        output = (proc.stdout or "").strip().splitlines()
        tail = output[-1] if output else proc.stderr.strip()
        return ok, tail
    except subprocess.TimeoutExpired:
        return False, f"TIMEOUT {show}/{seq}/{shot}"


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("csv", nargs="?", default=None,
                        help="CSV file with show,seq,shot[,out_root] rows")
    parser.add_argument("--shot", action="append", nargs=3, metavar=("SHOW", "SEQ", "SHOT"),
                        help="explicit shot triplets (repeatable)")
    parser.add_argument("--dry-run", action="store_true")
    args = parser.parse_args(argv)

    jobs: list[tuple[str, str, str]] = []
    if args.csv:
        with open(args.csv, newline="", encoding="utf-8") as f:
            for row in csv.reader(f):
                row = [c.strip() for c in row if c.strip()]
                if not row or row[0].startswith("#"):
                    continue
                if len(row) >= 3:
                    jobs.append((row[0], row[1], row[2]))
    if args.shot:
        jobs.extend(tuple(t) for t in args.shot)

    if not jobs:
        print("No jobs (provide a CSV or --shot triplets).", file=sys.stderr)
        return 2

    ok_count = 0
    print(f"BATCH: {len(jobs)} shots" + (" (dry-run)" if args.dry_run else ""))
    for show, seq, shot in jobs:
        ok, tail = _run_one(show, seq, shot, args.dry_run)
        ok_count += ok
        print(f"  [{'OK ' if ok else 'FAIL'}] {show}/{seq}/{shot}: {tail}")

    print(f"DONE: {ok_count}/{len(jobs)} ok")
    return 0 if ok_count == len(jobs) else 1


if __name__ == "__main__":
    sys.exit(main())
