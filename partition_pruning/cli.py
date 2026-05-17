"""
partition_pruning/cli.py
=========================
CLI entry point.

    python -m partition_pruning.cli bench
    python -m partition_pruning.cli prune --start 2023-01-01 --end 2023-12-31
    python -m partition_pruning.cli trace --start 2023-06-01 --end 2023-06-30
    python -m partition_pruning.cli save
"""

import argparse
import sys
from datetime import date

from .benchmark import run_benchmark
from .partition_store import PartitionStore
from .visualiser import main as save_outputs


def _parse_date(s: str) -> date:
    return date.fromisoformat(s)


def cmd_bench(args) -> int:
    run_benchmark(years=args.years, files_per_day=args.files_per_day)
    return 0


def cmd_prune(args) -> int:
    q_start = _parse_date(args.start)
    q_end   = _parse_date(args.end)

    store = PartitionStore(
        start_date    = date(2020, 1, 1),
        end_date      = date(2024, 12, 31),
        files_per_day = args.files_per_day,
    )
    store.print_summary()

    result = store.prune(q_start, q_end)

    print(f"  Query: {q_start} → {q_end}")
    print(f"  {'─' * 40}")
    print(f"  Total partitions  : {result.total_partitions:,}")
    print(f"  Scanned           : {result.scanned_partitions:,}")
    print(f"  Skipped           : {result.skipped_partitions:,}  ({result.skip_rate*100:.1f}%)")
    print(f"  Total records     : {result.total_records:,}")
    print(f"  Binary search     : {result.pruning_secs*1000:.4f}ms")
    print(f"  Naive scan        : {result.naive_secs*1000:.4f}ms")
    print(f"  Speedup           : {result.speedup:.1f}x")

    if args.show_files and result.matched_files:
        print(f"\n  Matched files (first 10):")
        for f in result.matched_files[:10]:
            print(f"    {f.path}  rows={f.num_records:,}")
    return 0


def cmd_trace(args) -> int:
    q_start = _parse_date(args.start)
    q_end   = _parse_date(args.end)

    store = PartitionStore(start_date=date(2020, 1, 1), end_date=date(2024, 12, 31))
    store.trace_pruning(q_start, q_end)
    return 0


def cmd_save(args) -> int:
    return save_outputs()


def _build_parser() -> argparse.ArgumentParser:
    p = argparse.ArgumentParser(
        prog="partition-pruning",
        description="Delta Lake partition pruning — binary search simulation."
    )
    sub = p.add_subparsers(dest="command")

    b = sub.add_parser("bench", help="Run full benchmark")
    b.add_argument("--years",         "-y", type=int, default=5)
    b.add_argument("--files-per-day", "-f", type=int, default=1)

    pr = sub.add_parser("prune", help="Prune partitions for a date range")
    pr.add_argument("--start",        "-s", required=True, help="Start date YYYY-MM-DD")
    pr.add_argument("--end",          "-e", required=True, help="End date   YYYY-MM-DD")
    pr.add_argument("--files-per-day","-f", type=int, default=1)
    pr.add_argument("--show-files",   action="store_true")

    tr = sub.add_parser("trace", help="Show step-by-step binary search trace")
    tr.add_argument("--start", "-s", required=True)
    tr.add_argument("--end",   "-e", required=True)

    sub.add_parser("save", help="Save outputs to output/ folder")
    return p


def main(argv=None) -> int:
    args = _build_parser().parse_args(argv)
    dispatch = {
        "bench": cmd_bench,
        "prune": cmd_prune,
        "trace": cmd_trace,
        "save":  cmd_save,
    }
    if args.command not in dispatch:
        _build_parser().print_help()
        return 0
    return dispatch[args.command](args)


if __name__ == "__main__":
    sys.exit(main())
