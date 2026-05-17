"""
partition_pruning/visualiser.py
================================
Save partition pruning results and binary search traces to output files.

Run:
    python -m partition_pruning.visualiser
"""

import math
import os
import sys
from datetime import date, timedelta

from .binary_search import BinarySearchTracer, lower_bound, upper_bound
from .partition_store import PartitionStore


def save_binary_search_trace(output_path: str = "output/binary_search_trace.txt") -> None:
    """Save a step-by-step binary search trace to a text file."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    # Build a 5-year partition store
    start_date = date(2020, 1, 1)
    end_date   = date(2024, 12, 31)
    store      = PartitionStore(start_date=start_date, end_date=end_date)
    dates      = store.partition_dates
    tracer     = BinarySearchTracer(dates)

    query_start = date(2023, 6, 1)
    query_end   = date(2023, 6, 30)

    lines = []
    lines.append("=" * 64)
    lines.append("BINARY SEARCH TRACE — Delta Lake Partition Pruning")
    lines.append("=" * 64)
    lines.append("")
    lines.append(f"Table date range  : {start_date} → {end_date}")
    lines.append(f"Total partitions  : {len(dates):,}")
    lines.append(f"Query range       : {query_start} → {query_end}")
    lines.append("")
    lines.append("WHAT DELTA LAKE DOES:")
    lines.append("  Instead of checking all partitions one by one,")
    lines.append("  it uses binary search to find the partition range in O(log N).")
    lines.append("")

    # Step 1 — lower bound
    lines.append(f"STEP 1: Find FIRST partition >= {query_start}")
    lines.append(f"        (lower bound search)")
    lines.append(f"{'─' * 56}")
    lines.append(f"  {'Step':<6} {'lo':>6} {'hi':>6} {'mid':>6} {'mid_value':>12}  Decision")
    lines.append(f"  {'─' * 52}")

    idx1, steps1 = tracer.lower_bound_traced(query_start)
    for i, s in enumerate(steps1, 1):
        lines.append(
            f"  {i:<6} {s['lo']:>6} {s['hi']:>6} {s['mid']:>6} "
            f"{str(s['mid_val']):>12}  {s['decision']}"
        )
    result1 = dates[idx1] if idx1 < len(dates) else "NOT FOUND"
    lines.append(f"  → Result: index={idx1}, date={result1}")
    lines.append(f"  → Steps taken: {len(steps1)}")
    lines.append("")

    # Step 2 — upper bound
    lines.append(f"STEP 2: Find LAST partition <= {query_end}")
    lines.append(f"        (upper bound search)")
    lines.append(f"{'─' * 56}")
    lines.append(f"  {'Step':<6} {'lo':>6} {'hi':>6} {'mid':>6} {'mid_value':>12}  Decision")
    lines.append(f"  {'─' * 52}")

    idx2, steps2 = tracer.upper_bound_traced(query_end)
    for i, s in enumerate(steps2, 1):
        lines.append(
            f"  {i:<6} {s['lo']:>6} {s['hi']:>6} {s['mid']:>6} "
            f"{str(s['mid_val']):>12}  {s['decision']}"
        )
    result2 = dates[idx2] if idx2 >= 0 else "NOT FOUND"
    lines.append(f"  → Result: index={idx2}, date={result2}")
    lines.append(f"  → Steps taken: {len(steps2)}")
    lines.append("")

    # Summary
    total_steps = len(steps1) + len(steps2)
    skipped     = len(dates) - (idx2 - idx1 + 1) if idx2 >= idx1 else len(dates)
    lines.append("=" * 64)
    lines.append("SUMMARY")
    lines.append("=" * 64)
    lines.append(f"  Total partitions        : {len(dates):,}")
    lines.append(f"  Partitions in range     : {max(0, idx2 - idx1 + 1):,}")
    lines.append(f"  Partitions SKIPPED      : {skipped:,}")
    lines.append(f"  Binary search steps     : {total_steps}")
    lines.append(f"  Naive scan would need   : {len(dates):,} steps")
    lines.append(f"  Steps saved             : {len(dates) - total_steps:,}")
    lines.append(f"  log2({len(dates)}) ≈ {math.log2(len(dates)):.1f} — "
                 f"that is why binary search only needed ~{total_steps} steps")
    lines.append("=" * 64)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"✅ Binary search trace saved → {output_path}")


def save_pruning_report(output_path: str = "output/pruning_report.txt") -> None:
    """Save a full pruning benchmark report to a text file."""
    os.makedirs(os.path.dirname(output_path), exist_ok=True)

    start_date = date(2020, 1, 1)
    end_date   = date(2024, 12, 31)
    store      = PartitionStore(start_date=start_date, end_date=end_date)

    queries = [
        ("Single day",       date(2023, 6, 15), date(2023, 6, 15)),
        ("Single week",      date(2023, 6, 1),  date(2023, 6, 7)),
        ("Single month",     date(2023, 6, 1),  date(2023, 6, 30)),
        ("Single quarter",   date(2023, 1, 1),  date(2023, 3, 31)),
        ("Single year",      date(2023, 1, 1),  date(2023, 12, 31)),
        ("Two years",        date(2022, 1, 1),  date(2023, 12, 31)),
        ("Full range",       start_date,         end_date),
        ("No data (future)", date(2030, 1, 1),  date(2030, 12, 31)),
    ]

    lines = []
    lines.append("=" * 72)
    lines.append("PARTITION PRUNING REPORT — Delta Lake File Skipping")
    lines.append("=" * 72)
    lines.append("")
    lines.append(f"Table date range : {start_date} → {end_date}")
    lines.append(f"Total partitions : {store.total_files:,}")
    lines.append(f"Binary search    : ~{int(math.log2(store.total_files)) * 2} comparisons per query")
    lines.append(f"Naive scan       : {store.total_files:,} comparisons per query")
    lines.append("")
    lines.append(
        f"{'Query':<22} {'Total':>7} {'Scanned':>8} {'Skipped':>8} "
        f"{'Skip%':>7} {'BS(ms)':>8} {'Naive(ms)':>10} {'Speedup':>8}"
    )
    lines.append("─" * 84)

    for label, q_start, q_end in queries:
        r = store.prune(q_start, q_end)
        lines.append(
            f"{label:<22} {r.total_partitions:>7,} {r.scanned_partitions:>8,} "
            f"{r.skipped_partitions:>8,} {r.skip_rate * 100:>6.1f}% "
            f"{r.pruning_secs * 1000:>8.4f} {r.naive_secs * 1000:>10.4f} "
            f"{r.speedup:>7.1f}x"
        )

    lines.append("─" * 84)
    lines.append("")
    lines.append("KEY OBSERVATIONS:")
    lines.append("  1. Binary search uses the SAME number of steps for any query size")
    lines.append(f"     ~{int(math.log2(store.total_files)) * 2} steps whether querying 1 day or 5 years")
    lines.append("  2. Naive scan always checks ALL partitions — cost grows with table size")
    lines.append("  3. Selectivity affects how many files to READ, not how many to CHECK")
    lines.append("  4. This is EXACTLY how Delta Lake file skipping works internally")
    lines.append("")
    lines.append("DELTA LAKE CONNECTION:")
    lines.append("  Delta stores min/max stats per file in the transaction log (_delta_log/)")
    lines.append("  When you filter WHERE date = '2023-06-15':")
    lines.append("    → Delta reads stats, binary searches sorted metadata")
    lines.append("    → Files where max_date < '2023-06-15' are SKIPPED")
    lines.append("    → Files where min_date > '2023-06-15' are SKIPPED")
    lines.append("    → Only overlapping files are read from storage")
    lines.append("=" * 72)

    with open(output_path, "w", encoding="utf-8") as f:
        f.write("\n".join(lines))

    print(f"✅ Pruning report saved     → {output_path}")


def main(argv=None) -> int:
    os.makedirs("output", exist_ok=True)
    save_binary_search_trace("output/binary_search_trace.txt")
    save_pruning_report("output/pruning_report.txt")
    print(f"\n  Output files in output/")
    print(f"    binary_search_trace.txt — step by step binary search")
    print(f"    pruning_report.txt      — full benchmark comparison")
    return 0


if __name__ == "__main__":
    sys.exit(main())
