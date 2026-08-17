"""StageWeaver CLI — headless personality (P3W3, ADR-004 dual personality).

Subcommands:
    assemble --show S --seq Q --shot S [--out-root DIR] [--dry-run]
    history  [--show S] [--seq Q] [--shot S]
    pin      --list --show S [--seq Q] [--shot S]

Exit codes:
    0 success (assemble partial success = 0, failures reported per ref)
    2 DB unreachable / bad usage
    3 assembly failure
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

from config.settings import get_settings
from stage_weaver.core.domain.assembly import AssemblySpec
from stage_weaver.core.pipeline.paths import shot_output_path
from stage_weaver.core.services.assembly_service import AssemblyService
from stage_weaver.dal.asset_reader import (
    PostgresAssetCatalogReader,
    create_asset_reader,
)
from stage_weaver.dal.database import (
    init_schema,
    is_db_available,
    new_session,
)
from stage_weaver.dal.repositories.assembly_repo import AssemblyRepo
from stage_weaver.dal.repositories.pin_repo import PinRepo


def _reader_or_die() -> PostgresAssetCatalogReader:
    if not is_db_available():
        print(
            "error: asset_manager PostgreSQL DB unreachable "
            "(start postgres or check SW_DB_* env)",
            file=sys.stderr,
        )
        raise SystemExit(2)
    return PostgresAssetCatalogReader()


def cmd_assemble(args: argparse.Namespace) -> int:
    reader = _reader_or_die()
    # Default output root is the sim root (never the real publish root
    # before P5; --out-root overrides, e.g. farm staging dirs).
    out_root = Path(args.out_root) if args.out_root else get_settings().sim_root
    service = AssemblyService(reader=reader, publish_root=out_root)
    spec = AssemblySpec(show=args.show, seq=args.seq, shot=args.shot)

    refs = service.query.list_assets(args.show, args.seq, args.shot)
    out_path = shot_output_path(args.show, args.seq, args.shot, out_root)
    print(f"{args.show}/{args.seq}/{args.shot}: {len(refs)} refs")

    if args.dry_run:
        for ref in refs:
            mark = "outdated" if ref.status == "outdated" else "ok"
            print(f"  [{mark}] {ref.name} v{ref.version_num}")
        print(f"  → would write: {out_path}")
        return 0

    result = service.assemble(spec)
    print(result.summary())
    if not result.success:
        return 3

    # Persist history + pins (stage_weaver schema, idempotent).
    init_schema()
    session = new_session()
    try:
        AssemblyRepo(session).add(
            show=args.show,
            seq=args.seq,
            shot=args.shot,
            status="success" if not result.missing else "partial",
            refs_total=len(result.refs),
            refs_missing=len(result.missing),
            refs_outdated=len(result.outdated),
            output_path=str(result.output_path or ""),
        )
        pin_repo = PinRepo(session)
        for ref in result.refs:
            pin_repo.upsert(
                show=args.show,
                seq=args.seq,
                shot=args.shot,
                asset_id=ref.id,
                asset_name=ref.name,
                pinned_version=ref.version_num,
                status="outdated" if ref.status == "outdated" else "current",
            )
    finally:
        session.close()
    return 0


def cmd_history(args: argparse.Namespace) -> int:
    if not is_db_available():
        print("error: asset_manager DB unreachable", file=sys.stderr)
        return 2
    init_schema()
    session = new_session()
    try:
        rows = AssemblyRepo(session).list(
            show=args.show, seq=args.seq, shot=args.shot
        )
        if not rows:
            print("No assembly history.")
            return 0
        for r in rows:
            print(
                f"{r.created_at:%Y-%m-%d %H:%M:%S}  "
                f"{r.show}/{r.seq}/{r.shot}  {r.status}  "
                f"refs={r.refs_total} missing={r.refs_missing} "
                f"outdated={r.refs_outdated}"
            )
    finally:
        session.close()
    return 0


def cmd_pin(args: argparse.Namespace) -> int:
    if not is_db_available():
        print("error: asset_manager DB unreachable", file=sys.stderr)
        return 2
    if not args.list:
        print("error: use --list (only listing is implemented)", file=sys.stderr)
        return 2
    init_schema()
    session = new_session()
    try:
        if args.show and args.seq and args.shot:
            rows = PinRepo(session).list_for_shot(args.show, args.seq, args.shot)
            title = f"{args.show}/{args.seq}/{args.shot}"
        else:
            # All pins across shows (limit to avoid huge output)
            from sqlalchemy import select

            from stage_weaver.dal.models import PinRecordDB

            stmt = select(PinRecordDB).order_by(
                PinRecordDB.show, PinRecordDB.shot, PinRecordDB.asset_name
            )
            rows = list(session.scalars(stmt))
            title = "all shows"
        if not rows:
            print(f"No pins for {title}.")
            return 0
        print(f"Pins ({title}):")
        for r in rows:
            mark = "⚠" if r.status == "outdated" else "✓"
            print(
                f"  {mark} {r.show}/{r.seq}/{r.shot}  "
                f"{r.asset_name} v{r.pinned_version}  [{r.status}]"
            )
    finally:
        session.close()
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="stage-weaver",
        description="StageWeaver — Shot assembler (headless)",
    )
    sub = parser.add_subparsers(dest="command", required=True)

    p_assemble = sub.add_parser("assemble", help="assemble a shot stage")
    p_assemble.add_argument("--show", required=True)
    p_assemble.add_argument("--seq", required=True)
    p_assemble.add_argument("--shot", required=True)
    p_assemble.add_argument("--out-root", default=None, help="output publish root")
    p_assemble.add_argument("--dry-run", action="store_true",
                            help="print plan, write nothing")
    p_assemble.set_defaults(func=cmd_assemble)

    p_history = sub.add_parser("history", help="list assembly history")
    p_history.add_argument("--show", default=None)
    p_history.add_argument("--seq", default=None)
    p_history.add_argument("--shot", default=None)
    p_history.set_defaults(func=cmd_history)

    p_pin = sub.add_parser("pin", help="list pinned asset versions")
    p_pin.add_argument("--list", action="store_true")
    p_pin.add_argument("--show", default=None)
    p_pin.add_argument("--seq", default=None)
    p_pin.add_argument("--shot", default=None)
    p_pin.set_defaults(func=cmd_pin)

    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_parser()
    args = parser.parse_args(argv)
    return args.func(args)
