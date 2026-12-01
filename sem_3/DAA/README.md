# Mini-Courier Planner — DAA Capstone Assignment

**University:** K.R. Mangalam University, Gurugram, Haryana  
**Course:** Design & Analysis of Algorithms (`ETCCDA302`)  
**Student Name:** Nitesh  
**Roll No:** `2501410001`  
**Branch & Semester:** B.Tech CSE (Cybersecurity) — 3rd Semester  

---

## 1. Problem Statement & System Overview

The **Mini-Courier Planner** is an integrated Python application that models a single-vehicle courier dispatch system. Given a list of pending parcels (each with destination, weight, value, deadline, and urgency tier), a truck capacity $W$, and a weighted road network graph $G = (V, E)$, the planner computes:

1. **Parcel Prioritization (Sorting):** Orders parcels by urgency tier, delivery deadline, and value using a stable $O(n \log n)$ Merge Sort (with Quick Sort, Insertion Sort, and Timsort available for benchmarking).
2. **Optimal Packing Plan (Dynamic Programming):** Solves the **0/1 Knapsack Problem** via bottom-up DP to select the maximum-value subset of parcels that fits within truck capacity $W$.
3. **Shortest-Path Road Network Processing (Graph Algorithm):** Runs **Dijkstra's Algorithm** from the hub depot and each selected delivery stop to construct a shortest-path distance matrix and exact hop-by-hop road paths.
4. **Delivery Route Sequencing (Approximation Technique):** Applies the **Nearest-Neighbor TSP** heuristic over the shortest-path metric to produce a round-trip delivery tour starting and ending at the depot (with optional **2-Opt** local search improvement and **Held-Karp** exact comparison for small stop counts).

---

## 2. Project Structure

```text
DAA/
├── main.py                              # CLI entry point
├── pyproject.toml                       # Pytest configuration
├── requirements.txt                     # Python dependencies
├── README.md                            # Project documentation
├── 2501410001_Nitesh_DAA_Capstone_Report.docx  # Complete Phase 1–5 report
├── src/
│   ├── __init__.py
│   ├── models.py                        # Parcel, DeliveryGraph, dataset I/O & generator
│   ├── sorting.py                       # Merge Sort, Quick Sort (3-way), Insertion Sort, Timsort
│   ├── knapsack.py                      # 2D 0/1 Knapsack DP (with backtracking) & 1D space-opt DP
│   ├── graph_routing.py                 # Dijkstra, path reconstruction, NN-TSP, 2-Opt, Held-Karp
│   ├── planner.py                       # End-to-end pipeline orchestrator & timing telemetry
│   └── cli.py                           # CLI parser & formatted trace output
├── datasets/
│   ├── small_sample.json                # 7 nodes, 8 parcels, W=20 kg (hand-traceable)
│   ├── medium_city.json                 # 12 Gurugram nodes, 18 parcels, W=45 kg
│   └── large_stress.json                # 60 nodes, 200 parcels, W=150 kg
├── benchmarks/
│   ├── benchmark.py                     # Scaling experiments & chart generator
│   ├── render_screenshots.py            # Terminal screenshot & trace exporter
│   └── build_report_docx.py             # Generates the formatted .docx report
├── tests/
│   └── test_planner.py                  # Pytest unit & integration tests (13 test cases)
└── outputs/
    ├── benchmark_results.json
    ├── sorting_benchmark.csv
    ├── charts/                          # 5 runtime & route map PNGs
    ├── screenshots/                     # 4 terminal execution PNGs
    └── traces/                          # Saved text traces
```

---

## 3. Algorithm Selection & Complexity Analysis

| Phase | Component | Algorithm Used | Time Complexity | Space Complexity | Role in System |
| :--- | :--- | :--- | :--- | :--- | :--- |
| 2A | Parcel Prioritization | **Merge Sort** (stable) | $O(n \log n)$ | $O(n)$ | Orders parcels by `(priority, deadline, -value, weight)` |
| 2A (Alt) | Baseline Comparison | Quick Sort / Insertion Sort | $O(n \log n)$ avg / $O(n^2)$ | $O(n)$ | Empirical scaling comparison in Phase 4 |
| 2B | Box Filling | **0/1 Knapsack (2D DP)** | $O(n \cdot W)$ | $O(n \cdot W)$ | Maximizes parcel value within capacity $W$ + backtracking |
| 2B (Opt) | Space Optimization | 1D Rolling Array DP | $O(n \cdot W)$ | $O(W)$ | Reduces DP memory footprint for large $n$ |
| 3A | Shortest Paths | **Dijkstra (Min-Heap)** | $O(k \cdot (V + E) \log V)$ | $O(V + k^2)$ | Computes shortest road paths among depot + $k$ stops |
| 3B | Tour Sequencing | **Nearest-Neighbor TSP** | $O(k^2)$ | $O(k)$ | Greedily builds closed delivery tour from depot |
| 4 (Opt) | Tour Refinement | **2-Opt Local Search** | $O(I \cdot k^2)$ | $O(k)$ | Eliminates crossing tour legs to approach exact optimum |

---

## 4. Setup & Execution Steps

```bash
# 1. Create virtual environment and install dependencies
uv venv .venv
uv pip install --python .venv/bin/python -r requirements.txt

# 2. Run unit & integration tests
.venv/bin/pytest -v

# 3. Run the planner on the hand-traceable small dataset (with DP table & TSP comparison)
.venv/bin/python main.py --dataset datasets/small_sample.json --show-dp-table --compare-tsp

# 4. Run on the medium Gurugram city dataset with 2-Opt route refinement
.venv/bin/python main.py --dataset datasets/medium_city.json --2opt --compare-tsp

# 5. Run on the large stress dataset (60 nodes, 200 parcels)
.venv/bin/python main.py --dataset datasets/large_stress.json --2opt

# 6. Reproduce all Phase 4 benchmarks, charts, screenshots, and Word report
.venv/bin/python benchmarks/benchmark.py
.venv/bin/python benchmarks/render_screenshots.py
.venv/bin/python benchmarks/build_report_docx.py
```

---

## 5. Observed Results Summary

### Scenario Execution Summary
| Dataset | Nodes / Parcels / Cap | Packed Weight (Util %) | Total Value | NN Route Dist | 2-Opt Route Dist | Total Time |
| :--- | :--- | :--- | :--- | :--- | :--- | :--- |
| `small_sample.json` | 7 / 8 / 20 kg | 20/20 kg (100.00%) | 310 | 33.50 km | 31.50 km (Exact!) | 0.0749 ms |
| `medium_city.json` | 12 / 18 / 45 kg | 45/45 kg (100.00%) | 740 | 74.20 km | 68.70 km (Exact: 65.40 km) | 0.1461 ms |
| `large_stress.json` | 60 / 200 / 150 kg | 150/150 kg (100.00%) | 4332 | 229.59 km (with 2-Opt) | 229.59 km | 3.6675 ms |

### Phase 4 Visualizations
- [Sorting Comparison](file:///Users/nitesh/Developer/Uni/Assignments/DAA/outputs/charts/01_sorting_comparison.png)
- [Knapsack DP Scaling](file:///Users/nitesh/Developer/Uni/Assignments/DAA/outputs/charts/02_knapsack_scaling.png)
- [Routing & TSP Approximation Quality](file:///Users/nitesh/Developer/Uni/Assignments/DAA/outputs/charts/03_routing_and_tsp_quality.png)
- [End-to-End Pipeline Breakdown](file:///Users/nitesh/Developer/Uni/Assignments/DAA/outputs/charts/04_pipeline_breakdown.png)
- [Route Map Visualization](file:///Users/nitesh/Developer/Uni/Assignments/DAA/outputs/charts/05_route_map_visualization.png)
