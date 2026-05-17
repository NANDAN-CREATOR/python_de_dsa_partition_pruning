"""
partition_pruning/partition_store.py
=====================================
PartitionStore — simulates Delta Lake partition metadata.

What Delta Lake Actually Stores
--------------------------------
Every Delta Lake table has a transaction log (_delta_log/).
For each data file, Delta stores statistics:

    {
      "path": "part-00000-abc.parquet",
      "partitionValues": {"date": "2023-06-15"},
      "stats": {
        "numRecords": 125000,
        "minValues": {"date": "2023-06-15", "customer_id": 1001},
        "maxValues": {"date": "2023-06-15", "customer_id": 9999},
        "nullCount": {"date": 0, "customer_id": 0}
      }
    }

When you run:
    SELECT * FROM table WHERE date = '2023-06-15'

Delta's optimizer:
  1. Reads all file stats from the transaction log
  2. For each file: can min_date <= '2023-06-15' <= max_date?
  3. If NO  → skip this file (file skipping)
  4. If YES → read this file

Naive approach: check all N files — O(N)
Binary search:  because files are sorted by date, binary search — O(log N)

This module simulates that exact behaviour.
"""

from __future__ import annotations

import random
import time
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import List, Optional, Tuple

from .binary_search import BinarySearchTracer, lower_bound, upper_bound


# ─────────────────────────────────────────────────────────────────────────────
# Partition metadata
# ─────────────────────────────────────────────────────────────────────────────

@dataclass
class PartitionFile:
    """
    Metadata for one partition file — mirrors Delta Lake's file stats.

    In real Delta Lake this comes from the _delta_log JSON files.
    In this simulation we generate it synthetically.
    """
    file_id:     int
    path:        str
    partition_date: date          # partition column value
    min_date:    date             # min value of date column IN this file
    max_date:    date             # max value of date column IN this file
    num_records: int              # row count
    size_bytes:  int              # file size


@dataclass
class PruningResult:
    """Result of a partition pruning operation."""
    query_start:        date
    query_end:          date
    total_partitions:   int
    scanned_partitions: int
    skipped_partitions: int
    matched_files:      List[PartitionFile]
    total_records:      int       = 0
    pruning_secs:       float     = 0.0
    naive_secs:         float     = 0.0
    binary_search_steps: int      = 0

    @property
    def skip_rate(self) -> float:
        if self.total_partitions == 0:
            return 0.0
        return self.skipped_partitions / self.total_partitions

    @property
    def speedup(self) -> float:
        if self.pruning_secs == 0:
            return float("inf")
        return self.naive_secs / self.pruning_secs


# ─────────────────────────────────────────────────────────────────────────────
# Partition Store
# ─────────────────────────────────────────────────────────────────────────────

class PartitionStore:
    """
    Simulates a Delta Lake partition metadata store.

    Stores partition file metadata in a sorted array (sorted by partition_date).
    Uses binary search to prune partitions for date range queries.

    Parameters
    ----------
    start_date  : first date in the table
    end_date    : last date in the table
    files_per_day: number of parquet files per partition date (default 1)
    rows_per_file: average rows per file (default 125,000)
    seed        : random seed for reproducibility

    Example
    -------
    >>> store = PartitionStore(
    ...     start_date   = date(2020, 1, 1),
    ...     end_date     = date(2024, 12, 31),
    ...     files_per_day = 2,
    ... )
    >>> result = store.prune(date(2023, 1, 1), date(2023, 12, 31))
    >>> print(f"Scanned {result.scanned_partitions} of {result.total_partitions}")
    """

    def __init__(
        self,
        start_date:    date  = date(2020, 1, 1),
        end_date:      date  = date(2024, 12, 31),
        files_per_day: int   = 1,
        rows_per_file: int   = 125_000,
        seed:          int   = 42,
    ):
        self.start_date    = start_date
        self.end_date      = end_date
        self.files_per_day = files_per_day
        self.rows_per_file = rows_per_file
        self._rng          = random.Random(seed)
        self._files: List[PartitionFile] = []

        self._build_metadata()

    # ── Build ─────────────────────────────────────────────────────────────────

    def _build_metadata(self) -> None:
        """
        Generate synthetic partition metadata.
        Sorted by partition_date — this is the key invariant that
        makes binary search possible.
        """
        current = self.start_date
        file_id = 0

        while current <= self.end_date:
            for _ in range(self.files_per_day):
                rows      = int(self._rng.gauss(self.rows_per_file, self.rows_per_file * 0.1))
                rows      = max(1000, rows)
                size      = int(rows * self._rng.uniform(80, 120))  # bytes per row

                self._files.append(PartitionFile(
                    file_id        = file_id,
                    path           = f"part-{file_id:05d}-{current}.parquet",
                    partition_date = current,
                    min_date       = current,
                    max_date       = current,
                    num_records    = rows,
                    size_bytes     = size,
                ))
                file_id += 1

            current += timedelta(days=1)

    # ── Partition Dates (sorted array for binary search) ──────────────────────

    @property
    def partition_dates(self) -> List[date]:
        """Sorted list of partition dates — the array we binary search over."""
        return [f.partition_date for f in self._files]

    @property
    def total_files(self) -> int:
        return len(self._files)

    # ── Pruning Methods ───────────────────────────────────────────────────────

    def prune(
        self,
        query_start: date,
        query_end:   date,
    ) -> PruningResult:
        """
        Use binary search to find all partition files that overlap [query_start, query_end].

        Algorithm:
          1. Binary search for first file where partition_date >= query_start  (lower_bound)
          2. Binary search for last  file where partition_date <= query_end    (upper_bound)
          3. All files in [start_idx, end_idx] are relevant
          4. Everything outside is skipped

        Time:  O(log N + K) where K = matching files
        vs naive O(N) scan

        Returns PruningResult with full stats.
        """
        dates   = self.partition_dates
        t_start = time.perf_counter()

        # Binary search — O(log N)
        start_idx = lower_bound(dates, query_start)
        end_idx   = upper_bound(dates, query_end)

        pruning_secs = time.perf_counter() - t_start

        # Naive scan for comparison — O(N)
        t_naive = time.perf_counter()
        naive_matches = [
            f for f in self._files
            if f.partition_date >= query_start and f.partition_date <= query_end
        ]
        naive_secs = time.perf_counter() - t_naive

        # Collect matched files
        if start_idx > end_idx or end_idx == -1 or start_idx == len(self._files):
            matched = []
        else:
            matched = self._files[start_idx:end_idx + 1]

        total_records = sum(f.num_records for f in matched)
        total_size    = sum(f.size_bytes  for f in matched)

        # Binary search steps = log2(N) * 2 (two searches)
        import math
        steps = int(math.log2(max(len(self._files), 1))) * 2

        return PruningResult(
            query_start         = query_start,
            query_end           = query_end,
            total_partitions    = len(self._files),
            scanned_partitions  = len(matched),
            skipped_partitions  = len(self._files) - len(matched),
            matched_files       = matched,
            total_records       = total_records,
            pruning_secs        = pruning_secs,
            naive_secs          = naive_secs,
            binary_search_steps = steps,
        )

    def prune_naive(
        self,
        query_start: date,
        query_end:   date,
    ) -> PruningResult:
        """
        Naive O(N) scan — checks every partition file.
        Used as baseline for benchmark comparison.
        """
        t_start = time.perf_counter()

        matched = [
            f for f in self._files
            if f.partition_date >= query_start and f.partition_date <= query_end
        ]

        elapsed = time.perf_counter() - t_start

        return PruningResult(
            query_start         = query_start,
            query_end           = query_end,
            total_partitions    = len(self._files),
            scanned_partitions  = len(matched),
            skipped_partitions  = len(self._files) - len(matched),
            matched_files       = matched,
            total_records       = sum(f.num_records for f in matched),
            pruning_secs        = elapsed,
            naive_secs          = elapsed,
            binary_search_steps = len(self._files),   # had to check all
        )

    # ── Visualisation ─────────────────────────────────────────────────────────

    def print_summary(self) -> None:
        """Print a summary of the partition store."""
        total_rows  = sum(f.num_records for f in self._files)
        total_bytes = sum(f.size_bytes  for f in self._files)
        print(f"\n  Partition Store")
        print(f"  {'─' * 40}")
        print(f"  Date range    : {self.start_date} → {self.end_date}")
        print(f"  Total files   : {len(self._files):,}")
        print(f"  Total rows    : {total_rows:,}")
        print(f"  Total size    : {total_bytes / 1_073_741_824:.2f} GB")
        print(f"  Files per day : {self.files_per_day}")
        print()

    def trace_pruning(
        self,
        query_start: date,
        query_end:   date,
    ) -> None:
        """
        Print a detailed step-by-step trace of the binary search.
        Shows every comparison made during pruning.
        """
        dates   = self.partition_dates
        tracer  = BinarySearchTracer(dates)

        print(f"\n  Binary Search Trace — [{query_start} → {query_end}]")
        print(f"  Array size: {len(dates)} partition dates")
        print()

        # Lower bound trace
        print(f"  STEP 1: Find first partition >= {query_start}")
        idx1, steps1 = tracer.lower_bound_traced(query_start)
        for i, s in enumerate(steps1, 1):
            print(f"    Step {i}: lo={s['lo']:4d} hi={s['hi']:4d} mid={s['mid']:4d} "
                  f"val={s['mid_val']}  → {s['decision']}")
        result1 = dates[idx1] if idx1 < len(dates) else "NONE"
        print(f"  → Found at index {idx1}: {result1}")
        print()

        # Upper bound trace
        print(f"  STEP 2: Find last partition <= {query_end}")
        idx2, steps2 = tracer.upper_bound_traced(query_end)
        for i, s in enumerate(steps2, 1):
            print(f"    Step {i}: lo={s['lo']:4d} hi={s['hi']:4d} mid={s['mid']:4d} "
                  f"val={s['mid_val']}  → {s['decision']}")
        result2 = dates[idx2] if idx2 >= 0 else "NONE"
        print(f"  → Found at index {idx2}: {result2}")
        print()

        total_steps = len(steps1) + len(steps2)
        print(f"  Total comparisons: {total_steps} (binary search)")
        print(f"  vs linear scan   : {len(dates)} comparisons")
        print(f"  Savings          : {len(dates) - total_steps} comparisons skipped")
        print()
