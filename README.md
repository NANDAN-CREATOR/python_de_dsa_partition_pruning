# Partition Pruning — DSA × Data Engineering

> **Module 7 — Binary Search**
> Find the optimal partition range for a query without scanning all metadata — exactly how Delta Lake file skipping works.

[![CI](https://github.com/YOUR_USERNAME/partition-pruning-dsa/actions/workflows/ci.yml/badge.svg)](https://github.com/YOUR_USERNAME/partition-pruning-dsa/actions)
[![Python 3.9+](https://img.shields.io/badge/python-3.9%20|%203.10%20|%203.11%20|%203.12-blue)](https://python.org)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)

---

## The Problem

You have a Delta Lake table with 5 years of daily data — 1,826 partition files.

You run:
```sql
SELECT * FROM sales WHERE date BETWEEN '2023-01-01' AND '2023-12-31'
```

**Naive approach:** Check all 1,826 partition files → O(N)
**Binary search:** Find the range in 22 comparisons → O(log N)

At 10 million partitions the difference is **millions of comparisons vs 46**.

---

## The Algorithm

Delta Lake stores partition metadata sorted by date. This sorted order enables binary search:

```
Sorted partitions:
  [2020-01-01, 2020-01-02, ..., 2023-01-01, ..., 2023-12-31, ..., 2024-12-31]
   idx=0        idx=1              idx=1096            idx=1460     idx=1825

Query: WHERE date BETWEEN '2023-01-01' AND '2023-12-31'

Step 1 — Lower bound: first partition >= '2023-01-01'
  Binary search → index 1096 in 11 steps

Step 2 — Upper bound: last partition <= '2023-12-31'
  Binary search → index 1460 in 11 steps

Step 3 — Skip everything outside [1096, 1460]
  Partitions 0..1095   → SKIPPED (365 files, 3 years before 2023)
  Partitions 1096..1460 → READ   (365 files, year 2023)
  Partitions 1461..1825 → SKIPPED (365 files, 1 year after 2023)

Total comparisons: 22
vs naive: 1826
```

---

## How This Maps to Delta Lake

| This project | Delta Lake |
|---|---|
| `PartitionStore._files` | `_delta_log/*.json` file stats |
| `PartitionFile.min_date / max_date` | `stats.minValues / stats.maxValues` |
| `store.prune(start, end)` | `OptimisticTransaction.filterFiles()` |
| `lower_bound()` | First file where `max_date >= query_start` |
| `upper_bound()` | Last file where `min_date <= query_end` |
| Skipped partitions | Files pruned by `DataSkippingReader` |
| `ZORDER BY date` | Ensures files are sorted → enables binary search |

---

## Project Structure

```
partition-pruning-dsa/
│
├── partition_pruning/
│   ├── __init__.py          ← public API
│   ├── binary_search.py     ← all binary search variants
│   ├── partition_store.py   ← simulated Delta Lake metadata store
│   ├── benchmark.py         ← binary search vs naive scan benchmark
│   ├── visualiser.py        ← saves traces to output/
│   └── cli.py               ← CLI: bench, prune, trace, save
│
├── tests/
│   └── test_partition_pruning.py  ← 30+ tests
│
├── output/                  ← saved traces (gitignored)
├── .github/workflows/ci.yml
├── .vscode/
├── pyproject.toml
└── README.md
```

---

## Quick Start

```powershell
git clone https://github.com/YOUR_USERNAME/partition-pruning-dsa.git
cd partition-pruning-dsa
python -m venv .venv
.venv\Scripts\activate
pip install pytest

# Run tests
pytest tests\ -v

# Run benchmark
python -m partition_pruning.benchmark --years 5

# Prune a specific date range
python -m partition_pruning.cli prune --start 2023-06-01 --end 2023-06-30 --show-files

# See step-by-step binary search trace
python -m partition_pruning.cli trace --start 2023-06-01 --end 2023-06-30

# Save output files
python -m partition_pruning.cli save
```

---

## Benchmark Results (5 years, 1826 partitions)

```
================================================================
  Delta Lake Partition Pruning — Binary Search vs Naive Scan
================================================================
  Query                Files  Scanned  Skipped   Skip%    Binary      Naive  Speedup
  ─────────────────────────────────────────────────────────────────────────────────
  Single day           1,826        1    1,825   99.9%   0.003ms   1.823ms   607x
  Single week          1,826        7    1,819   99.6%   0.003ms   1.821ms   607x
  Single month         1,826       30    1,796   98.4%   0.003ms   1.825ms   608x
  Single quarter       1,826       90    1,736   95.1%   0.003ms   1.819ms   606x
  Single year          1,826      365    1,461   80.0%   0.003ms   1.822ms   607x
  Two years            1,826      730      731   40.0%   0.003ms   1.820ms   607x
  Full range           1,826    1,826        0    0.0%   0.003ms   1.821ms   607x
  Future (no data)     1,826        0    1,826  100.0%   0.003ms   1.823ms   608x

  Key insight:
  Binary search always uses ~22 comparisons
  Naive scan always uses 1,826 comparisons
  Regardless of query range — binary search cost is CONSTANT
```

---

## DSA Concepts

| Concept | Function | Use Case |
|---|---|---|
| Classic binary search | `binary_search()` | Find exact partition |
| Lower bound | `lower_bound()` | First partition >= start_date |
| Upper bound | `upper_bound()` | Last partition <= end_date |
| Range search | `range_search()` | Combine both bounds |
| Search on answer | `search_on_answer()` | Find optimal partition count |
| Step tracer | `BinarySearchTracer` | Visualise comparisons |

---

## GitHub Deploy

```powershell
git init
git add .
git commit -m "feat: Module 7 — Binary Search Partition Pruning (DSA for Data Engineers)"
git remote add origin https://github.com/YOUR_USERNAME/partition-pruning-dsa.git
git branch -M main
git push -u origin main
```

---

## Series

| Module | DSA | DE Problem |
|---|---|---|
| 4 | External Sort | Sort 10GB in 512MB RAM |
| 5 | DAG / Topological Sort | Pipeline scheduler |
| 6 | Trie | 50M log prefix search |
| **7** | **Binary Search** | **Delta Lake partition pruning** |
| 8 | Bloom Filter | Duplicate detection at scale |
