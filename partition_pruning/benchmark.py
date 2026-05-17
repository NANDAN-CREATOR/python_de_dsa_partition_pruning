"""
partition_pruning/benchmark.py
===============================
Benchmark: Binary Search Pruning vs Naive Scan.

Simulates Delta Lake partition pruning across 5 years of data
and shows exactly how much faster binary search is.

Run:
    python -m partition_pruning.benchmark
    python -m partition_pruning.benchmark --years 5 --files-per-day 3
"""

import argparse
import sys
from datetime import date, timedelta

from .partition_store import PartitionStore


def run_benchmark(
    years:         int = 5,
    files_per_day: int = 1,
    rows_per_file: int = 125_000,
) -> None:

    start_date = date(2020, 1, 1)
    end_date   = date(2020, 1, 1) + timedelta(days=365 * years - 1)

    print(f"\n{'=' * 64}")
    print(f"  Delta Lake Partition Pruning — Binary Search vs Naive Scan")
    print(f"{'=' * 64}")
    print(f"  Date range     : {start_date} → {end_date}")
    print(f"  Years of data  : {years}")
    print(f"  Files per day  : {files_per_day}")
    print(f"  Rows per file  : {rows_per_file:,}")
    print()

    # Build partition store
    print("  Building partition metadata store...")
    store = PartitionStore(
        start_date    = start_date,
        end_date      = end_date,
        files_per_day = files_per_day,
        rows_per_file = rows_per_file,
    )
    store.print_summary()

    # Define query ranges
    queries = [
        ("Single day",      date(2023, 6, 15),  date(2023, 6, 15)),
        ("Single week",     date(2023, 6, 1),   date(2023, 6, 7)),
        ("Single month",    date(2023, 6, 1),   date(2023, 6, 30)),
        ("Single quarter",  date(2023, 1, 1),   date(2023, 3, 31)),
        ("Single year",     date(2023, 1, 1),   date(2023, 12, 31)),
        ("Two years",       date(2022, 1, 1),   date(2023, 12, 31)),
        ("Full range",      start_date,          end_date),
        ("Future (no data)",date(2030, 1, 1),   date(2030, 12, 31)),
    ]

    print(f"  {'Query':<20} {'Files':>8} {'Scanned':>8} {'Skipped':>8} "
          f"{'Skip%':>7} {'Binary':>10} {'Naive':>10} {'Speedup':>8}")
    print(f"  {'─' * 90}")

    for label, q_start, q_end in queries:
        result = store.prune(q_start, q_end)

        print(
            f"  {label:<20} "
            f"{result.total_partitions:>8,} "
            f"{result.scanned_partitions:>8,} "
            f"{result.skipped_partitions:>8,} "
            f"{result.skip_rate * 100:>6.1f}% "
            f"{result.pruning_secs * 1000:>8.3f}ms "
            f"{result.naive_secs * 1000:>8.3f}ms "
            f"{result.speedup:>7.1f}x"
        )

    print(f"\n  Key insight:")
    print(f"  Binary search always uses ~{int(__import__('math').log2(store.total_files))} comparisons")
    print(f"  Naive scan always uses {store.total_files:,} comparisons")
    print(f"  Regardless of query range size — binary search cost is CONSTANT")
    print(f"{'=' * 64}\n")


def main(argv=None) -> int:
    p = argparse.ArgumentParser(
        prog="partition-benchmark",
        description="Benchmark binary search partition pruning vs naive scan."
    )
    p.add_argument("--years",         "-y", type=int, default=5)
    p.add_argument("--files-per-day", "-f", type=int, default=1)
    p.add_argument("--rows-per-file", "-r", type=int, default=125_000)
    args = p.parse_args(argv)

    run_benchmark(
        years         = args.years,
        files_per_day = args.files_per_day,
        rows_per_file = args.rows_per_file,
    )
    return 0


if __name__ == "__main__":
    sys.exit(main())
