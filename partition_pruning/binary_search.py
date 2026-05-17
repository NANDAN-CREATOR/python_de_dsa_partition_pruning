"""
partition_pruning/binary_search.py
===================================
Binary Search — all variants used in partition pruning.

Why Binary Search for Partition Pruning?
-----------------------------------------
A Delta Lake table partitioned by date stores metadata like this:

    Partition 0:  min_date=2020-01-01  max_date=2020-01-01
    Partition 1:  min_date=2020-01-02  max_date=2020-01-02
    ...
    Partition 1826: min_date=2024-12-31  max_date=2024-12-31

This is a SORTED array of partition metadata.

When you run:
    SELECT * FROM table WHERE date BETWEEN '2023-01-01' AND '2023-12-31'

Instead of scanning all 1826 partitions to check which ones overlap:
  → Binary search for the FIRST partition where max_date >= '2023-01-01'
  → Binary search for the LAST  partition where min_date <= '2023-12-31'
  → Skip everything outside that range

O(log N) instead of O(N). For 1826 partitions: 11 comparisons vs 1826.

DSA Concepts
------------
1. Classic binary search         — find exact value
2. Lower bound (leftmost)        — find first position where value >= target
3. Upper bound (rightmost)       — find last  position where value <= target
4. Search on answer              — binary search on the answer space, not the array
5. Range search                  — combine lower + upper bound

These are the exact algorithms inside:
  - Delta Lake file skipping
  - Databricks ZORDER pruning
  - PostgreSQL B-tree index range scans
  - Apache Parquet row group filtering
"""

from __future__ import annotations

from typing import Any, Callable, List, Optional, Tuple, TypeVar

T = TypeVar("T")


# ─────────────────────────────────────────────────────────────────────────────
# 1. Classic Binary Search
# ─────────────────────────────────────────────────────────────────────────────

def binary_search(arr: List[Any], target: Any) -> int:
    """
    Find the index of target in a sorted array.
    Returns -1 if not found.

    Time:  O(log N)
    Space: O(1)

    Example
    -------
    >>> binary_search([1, 3, 5, 7, 9], 5)
    2
    >>> binary_search([1, 3, 5, 7, 9], 4)
    -1
    """
    lo, hi = 0, len(arr) - 1

    while lo <= hi:
        mid = lo + (hi - lo) // 2   # avoids integer overflow (matters in Java/C++)

        if arr[mid] == target:
            return mid
        elif arr[mid] < target:
            lo = mid + 1
        else:
            hi = mid - 1

    return -1


# ─────────────────────────────────────────────────────────────────────────────
# 2. Lower Bound — first position where arr[i] >= target
# ─────────────────────────────────────────────────────────────────────────────

def lower_bound(arr: List[Any], target: Any) -> int:
    """
    Find the leftmost index i such that arr[i] >= target.
    Returns len(arr) if all elements are < target.

    This is the DE partition pruning question:
    "Find the FIRST partition whose max_date >= query_start_date"

    Time:  O(log N)
    Space: O(1)

    Example
    -------
    >>> lower_bound([1, 3, 3, 5, 7], 3)
    1   # first position where value >= 3
    >>> lower_bound([1, 3, 3, 5, 7], 4)
    3   # first position where value >= 4 (which is 5)
    >>> lower_bound([1, 3, 5], 10)
    3   # all elements < 10, returns len(arr)
    """
    lo, hi = 0, len(arr)   # hi = len(arr) so we can return it as "not found"

    while lo < hi:
        mid = lo + (hi - lo) // 2
        if arr[mid] < target:
            lo = mid + 1   # answer is to the right
        else:
            hi = mid        # arr[mid] >= target, but might not be leftmost

    return lo   # lo == hi == first index where arr[i] >= target


# ─────────────────────────────────────────────────────────────────────────────
# 3. Upper Bound — last position where arr[i] <= target
# ─────────────────────────────────────────────────────────────────────────────

def upper_bound(arr: List[Any], target: Any) -> int:
    """
    Find the rightmost index i such that arr[i] <= target.
    Returns -1 if all elements are > target.

    This is the DE partition pruning question:
    "Find the LAST partition whose min_date <= query_end_date"

    Time:  O(log N)
    Space: O(1)

    Example
    -------
    >>> upper_bound([1, 3, 3, 5, 7], 3)
    2   # last position where value <= 3
    >>> upper_bound([1, 3, 3, 5, 7], 4)
    2   # last position where value <= 4 (which is 3)
    >>> upper_bound([5, 7, 9], 3)
    -1  # all elements > 3
    """
    lo, hi = 0, len(arr) - 1
    result = -1

    while lo <= hi:
        mid = lo + (hi - lo) // 2
        if arr[mid] <= target:
            result = mid    # arr[mid] is a valid answer, but might not be rightmost
            lo = mid + 1    # search right for a later valid answer
        else:
            hi = mid - 1

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 4. Range Search — combine lower + upper bound
# ─────────────────────────────────────────────────────────────────────────────

def range_search(arr: List[Any], lo_val: Any, hi_val: Any) -> Tuple[int, int]:
    """
    Find [start, end] indices of elements in arr that fall within [lo_val, hi_val].

    Returns (start_idx, end_idx) inclusive.
    Returns (-1, -1) if no elements fall in the range.

    This is the CORE of partition pruning:
    Given sorted partition metadata, find which partitions overlap a query range.

    Time:  O(log N) — two binary searches
    Space: O(1)

    Example
    -------
    >>> range_search([1, 2, 3, 4, 5, 6, 7], 3, 5)
    (2, 4)  # elements at indices 2,3,4 are [3,4,5]
    """
    start = lower_bound(arr, lo_val)
    end   = upper_bound(arr, hi_val)

    if start > end or start == len(arr) or end == -1:
        return (-1, -1)   # no overlap

    return (start, end)


# ─────────────────────────────────────────────────────────────────────────────
# 5. Search on Answer — binary search on the answer space
# ─────────────────────────────────────────────────────────────────────────────

def search_on_answer(
    lo:        int,
    hi:        int,
    condition: Callable[[int], bool],
) -> int:
    """
    Binary search on the ANSWER SPACE, not on an array.

    Find the smallest value x in [lo, hi] such that condition(x) is True,
    assuming condition is monotone: False...False...True...True

    This is used for:
      - Finding optimal chunk size for a given memory budget
      - Finding the minimum number of partitions needed
      - Finding when a metric first exceeds a threshold

    Returns hi+1 if no value satisfies the condition.

    Time:  O(log(hi-lo) × cost_of_condition)
    Space: O(1)

    Example — find minimum partitions so each has <= 1000 rows:
    -------
    >>> total_rows = 50_000
    >>> search_on_answer(
    ...     lo=1, hi=total_rows,
    ...     condition=lambda n_parts: total_rows // n_parts <= 1000
    ... )
    50   # minimum 50 partitions needed
    """
    result = hi + 1   # default: no value found

    while lo <= hi:
        mid = lo + (hi - lo) // 2
        if condition(mid):
            result = mid    # mid satisfies condition, but maybe smaller also does
            hi = mid - 1    # search left for smaller satisfying value
        else:
            lo = mid + 1    # mid doesn't satisfy, search right

    return result


# ─────────────────────────────────────────────────────────────────────────────
# 6. Key comparison count tracker (for visualisation)
# ─────────────────────────────────────────────────────────────────────────────

class BinarySearchTracer:
    """
    Traced version of binary search that records every comparison.
    Used to visualise exactly how many steps were needed vs linear scan.

    Example
    -------
    >>> tracer = BinarySearchTracer([1, 2, 3, ..., 1826])
    >>> idx, steps = tracer.lower_bound("2023-01-01")
    >>> print(f"Found in {steps} steps vs {1826} linear steps")
    """

    def __init__(self, arr: List[Any]):
        self.arr   = arr
        self.steps = []

    def lower_bound_traced(self, target: Any) -> Tuple[int, List[dict]]:
        """Lower bound with full step trace."""
        arr    = self.arr
        lo, hi = 0, len(arr)
        steps  = []

        while lo < hi:
            mid = lo + (hi - lo) // 2
            step = {
                "lo":       lo,
                "hi":       hi,
                "mid":      mid,
                "mid_val":  arr[mid] if mid < len(arr) else None,
                "target":   target,
                "decision": "go right" if arr[mid] < target else "go left (keep mid)",
            }
            steps.append(step)

            if arr[mid] < target:
                lo = mid + 1
            else:
                hi = mid

        return lo, steps

    def upper_bound_traced(self, target: Any) -> Tuple[int, List[dict]]:
        """Upper bound with full step trace."""
        arr    = self.arr
        lo, hi = 0, len(arr) - 1
        result = -1
        steps  = []

        while lo <= hi:
            mid = lo + (hi - lo) // 2
            step = {
                "lo":       lo,
                "hi":       hi,
                "mid":      mid,
                "mid_val":  arr[mid],
                "target":   target,
                "decision": "go right (keep mid)" if arr[mid] <= target else "go left",
            }
            steps.append(step)

            if arr[mid] <= target:
                result = mid
                lo = mid + 1
            else:
                hi = mid - 1

        return result, steps
