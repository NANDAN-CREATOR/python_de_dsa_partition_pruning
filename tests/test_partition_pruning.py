"""
tests/test_partition_pruning.py
================================
Full test suite — binary search variants, partition store, pruning logic.
"""

import math
from datetime import date, timedelta

import pytest

from partition_pruning import (
    PartitionStore,
    PruningResult,
    binary_search,
    lower_bound,
    range_search,
    search_on_answer,
    upper_bound,
)


# ─────────────────────────────────────────────────────────────────────────────
# Binary Search — classic
# ─────────────────────────────────────────────────────────────────────────────

class TestBinarySearch:

    def test_found_in_middle(self):
        assert binary_search([1, 3, 5, 7, 9], 5) == 2

    def test_found_at_start(self):
        assert binary_search([1, 3, 5, 7, 9], 1) == 0

    def test_found_at_end(self):
        assert binary_search([1, 3, 5, 7, 9], 9) == 4

    def test_not_found(self):
        assert binary_search([1, 3, 5, 7, 9], 4) == -1

    def test_empty_array(self):
        assert binary_search([], 5) == -1

    def test_single_element_found(self):
        assert binary_search([42], 42) == 0

    def test_single_element_not_found(self):
        assert binary_search([42], 1) == -1

    def test_large_array(self):
        arr = list(range(0, 10_000, 2))   # even numbers 0..9998
        assert binary_search(arr, 5000) == 2500
        assert binary_search(arr, 5001) == -1

    def test_string_values(self):
        arr = ["ERROR", "INFO", "WARN"]
        assert binary_search(arr, "INFO") == 1
        assert binary_search(arr, "DEBUG") == -1


# ─────────────────────────────────────────────────────────────────────────────
# Lower Bound
# ─────────────────────────────────────────────────────────────────────────────

class TestLowerBound:

    def test_exact_match(self):
        assert lower_bound([1, 3, 5, 7, 9], 5) == 2

    def test_between_values(self):
        # First value >= 4 is 5 at index 2
        assert lower_bound([1, 3, 5, 7, 9], 4) == 2

    def test_all_less_than_target(self):
        # Returns len(arr) when all elements < target
        assert lower_bound([1, 3, 5], 10) == 3

    def test_target_less_than_all(self):
        # First value >= 0 is 1 at index 0
        assert lower_bound([1, 3, 5], 0) == 0

    def test_duplicates_returns_first(self):
        assert lower_bound([1, 3, 3, 3, 5], 3) == 1

    def test_empty_array(self):
        assert lower_bound([], 5) == 0

    def test_date_values(self):
        dates = [date(2023, 1, i) for i in range(1, 32)]
        # First date >= Jan 15
        idx = lower_bound(dates, date(2023, 1, 15))
        assert dates[idx] == date(2023, 1, 15)


# ─────────────────────────────────────────────────────────────────────────────
# Upper Bound
# ─────────────────────────────────────────────────────────────────────────────

class TestUpperBound:

    def test_exact_match(self):
        assert upper_bound([1, 3, 5, 7, 9], 5) == 2

    def test_between_values(self):
        # Last value <= 4 is 3 at index 1
        assert upper_bound([1, 3, 5, 7, 9], 4) == 1

    def test_all_greater_than_target(self):
        assert upper_bound([5, 7, 9], 3) == -1

    def test_target_greater_than_all(self):
        assert upper_bound([1, 3, 5], 10) == 2

    def test_duplicates_returns_last(self):
        assert upper_bound([1, 3, 3, 3, 5], 3) == 3

    def test_empty_array(self):
        assert upper_bound([], 5) == -1

    def test_date_values(self):
        dates = [date(2023, 1, i) for i in range(1, 32)]
        idx   = upper_bound(dates, date(2023, 1, 15))
        assert dates[idx] == date(2023, 1, 15)


# ─────────────────────────────────────────────────────────────────────────────
# Range Search
# ─────────────────────────────────────────────────────────────────────────────

class TestRangeSearch:

    def test_range_in_middle(self):
        start, end = range_search([1, 2, 3, 4, 5, 6, 7], 3, 5)
        assert start == 2
        assert end   == 4

    def test_exact_match(self):
        start, end = range_search([1, 3, 5, 7, 9], 5, 5)
        assert start == end == 2

    def test_no_overlap(self):
        assert range_search([1, 3, 5], 10, 20) == (-1, -1)

    def test_full_range(self):
        arr = [1, 2, 3, 4, 5]
        start, end = range_search(arr, 1, 5)
        assert start == 0
        assert end   == 4

    def test_date_range(self):
        dates      = [date(2023, 1, i) for i in range(1, 32)]
        start, end = range_search(dates, date(2023, 1, 10), date(2023, 1, 20))
        assert dates[start] == date(2023, 1, 10)
        assert dates[end]   == date(2023, 1, 20)
        assert end - start + 1 == 11  # 11 days inclusive


# ─────────────────────────────────────────────────────────────────────────────
# Search on Answer
# ─────────────────────────────────────────────────────────────────────────────

class TestSearchOnAnswer:

    def test_minimum_partitions(self):
        total_rows = 50_000
        # Find minimum partitions so each has <= 1000 rows
        result = search_on_answer(
            lo=1, hi=total_rows,
            condition=lambda n: total_rows // n <= 1000
        )
        assert result == 50

    def test_condition_never_true(self):
        # No value satisfies condition
        result = search_on_answer(
            lo=1, hi=10,
            condition=lambda x: x > 100
        )
        assert result == 11  # hi + 1

    def test_condition_always_true(self):
        result = search_on_answer(
            lo=1, hi=10,
            condition=lambda x: True
        )
        assert result == 1  # smallest satisfying value

    def test_threshold_detection(self):
        # Find first x where x*x > 100  →  x=11
        result = search_on_answer(
            lo=1, hi=1000,
            condition=lambda x: x * x > 100
        )
        assert result == 11


# ─────────────────────────────────────────────────────────────────────────────
# PartitionStore
# ─────────────────────────────────────────────────────────────────────────────

class TestPartitionStore:

    def _small_store(self):
        return PartitionStore(
            start_date = date(2023, 1, 1),
            end_date   = date(2023, 12, 31),
        )

    def test_store_creates_correct_file_count(self):
        store = self._small_store()
        assert store.total_files == 365

    def test_files_per_day(self):
        store = PartitionStore(
            start_date    = date(2023, 1, 1),
            end_date      = date(2023, 1, 31),
            files_per_day = 3,
        )
        assert store.total_files == 31 * 3

    def test_partition_dates_sorted(self):
        store = self._small_store()
        dates = store.partition_dates
        assert dates == sorted(dates)

    def test_prune_single_day(self):
        store  = self._small_store()
        result = store.prune(date(2023, 6, 15), date(2023, 6, 15))
        assert result.scanned_partitions == 1
        assert result.skipped_partitions == 364
        assert result.skip_rate > 0.99

    def test_prune_full_year(self):
        store  = self._small_store()
        result = store.prune(date(2023, 1, 1), date(2023, 12, 31))
        assert result.scanned_partitions == 365
        assert result.skipped_partitions == 0
        assert result.skip_rate == 0.0

    def test_prune_no_match(self):
        store  = self._small_store()
        result = store.prune(date(2030, 1, 1), date(2030, 12, 31))
        assert result.scanned_partitions == 0
        assert result.skipped_partitions == 365
        assert result.matched_files == []

    def test_prune_month(self):
        store  = self._small_store()
        result = store.prune(date(2023, 6, 1), date(2023, 6, 30))
        assert result.scanned_partitions == 30
        assert result.skipped_partitions == 335

    def test_prune_matches_naive(self):
        """Binary search result must match naive scan result."""
        store  = self._small_store()
        q_start, q_end = date(2023, 3, 1), date(2023, 5, 31)
        bs     = store.prune(q_start, q_end)
        naive  = store.prune_naive(q_start, q_end)
        assert bs.scanned_partitions == naive.scanned_partitions
        assert bs.total_records      == naive.total_records

    def test_pruning_result_fields(self):
        store  = self._small_store()
        result = store.prune(date(2023, 6, 1), date(2023, 6, 30))
        assert isinstance(result, PruningResult)
        assert result.total_partitions   > 0
        assert result.pruning_secs       >= 0
        assert result.total_records      > 0
        assert 0 <= result.skip_rate <= 1

    def test_binary_search_faster_than_naive(self):
        """
        With 5 years of data, binary search should use far fewer 'comparisons'
        than naive scan. We verify via binary_search_steps.
        """
        store = PartitionStore(
            start_date = date(2020, 1, 1),
            end_date   = date(2024, 12, 31),
        )
        result = store.prune(date(2023, 6, 1), date(2023, 6, 30))
        max_bs_steps = int(math.log2(store.total_files)) * 2 + 2
        assert result.binary_search_steps <= max_bs_steps

    def test_five_year_store(self):
        store = PartitionStore(
            start_date = date(2020, 1, 1),
            end_date   = date(2024, 12, 31),
        )
        assert store.total_files >= 365 * 5
        result = store.prune(date(2023, 1, 1), date(2023, 12, 31))
        assert result.scanned_partitions == 365
        assert result.skip_rate > 0.8   # skips > 80%


# ─────────────────────────────────────────────────────────────────────────────
# CLI
# ─────────────────────────────────────────────────────────────────────────────

class TestCLI:

    def test_bench(self):
        from partition_pruning.cli import main
        rc = main(["bench", "--years", "1"])
        assert rc == 0

    def test_prune(self):
        from partition_pruning.cli import main
        rc = main(["prune", "--start", "2023-06-01", "--end", "2023-06-30"])
        assert rc == 0

    def test_trace(self):
        from partition_pruning.cli import main
        rc = main(["trace", "--start", "2023-06-01", "--end", "2023-06-30"])
        assert rc == 0

    def test_save(self, tmp_path, monkeypatch):
        import os
        monkeypatch.chdir(tmp_path)
        from partition_pruning.cli import main
        rc = main(["save"])
        assert rc == 0
        assert (tmp_path / "output" / "binary_search_trace.txt").exists()
        assert (tmp_path / "output" / "pruning_report.txt").exists()
