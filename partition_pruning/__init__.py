"""
partition_pruning
=================
Binary search-based partition pruning — simulates Delta Lake file skipping.

DSA:  Binary search variants (lower bound, upper bound, range search)
DE:   Delta Lake partition pruning, Databricks ZORDER file skipping

Quick start
-----------
    >>> from partition_pruning import PartitionStore
    >>> from datetime import date
    >>>
    >>> store  = PartitionStore(start_date=date(2020,1,1), end_date=date(2024,12,31))
    >>> result = store.prune(date(2023,1,1), date(2023,12,31))
    >>> print(f"Scanned {result.scanned_partitions} of {result.total_partitions} partitions")
    >>> print(f"Skipped {result.skip_rate*100:.1f}%  |  Speedup {result.speedup:.0f}x")
"""

from .binary_search import (
    BinarySearchTracer,
    binary_search,
    lower_bound,
    range_search,
    search_on_answer,
    upper_bound,
)
from .partition_store import PartitionFile, PartitionStore, PruningResult

__all__ = [
    "PartitionStore", "PartitionFile", "PruningResult",
    "binary_search", "lower_bound", "upper_bound",
    "range_search", "search_on_answer", "BinarySearchTracer",
]
__version__ = "1.0.0"
__author__  = "Aman"
