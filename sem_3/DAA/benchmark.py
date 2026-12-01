"""Phase 4: Performance Benchmarking & Visualization Generator.

Measures empirical runtimes across sorting algorithms, 0/1 Knapsack DP (2D vs 1D),
Dijkstra + Nearest-Neighbor TSP vs 2-Opt vs Held-Karp exact TSP, and end-to-end
pipeline stages. Generates publication-quality matplotlib charts and JSON/CSV telemetry.
"""

from __future__ import annotations

import csv
import json
import sys
import time
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np

ROOT = Path(__file__).resolve().parent.parent
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from src.graph_routing import (
    build_shortest_path_matrix,
    held_karp_exact_tsp,
    nearest_neighbor_tsp,
    route_length,
    two_opt_improve,
)
from src.knapsack import knapsack_dp_1d_value, knapsack_dp_2d
from src.models import generate_synthetic_scenario, load_scenario
from src.planner import plan_deliveries
from src.sorting import sort_parcels


CHARTS_DIR = ROOT / "outputs" / "charts"
OUTPUTS_DIR = ROOT / "outputs"


def _avg_time_ms(fn, repeats: int = 3) -> float:
    durations: list[float] = []
    for _ in range(repeats):
        t0 = time.perf_counter()
        fn()
        durations.append((time.perf_counter() - t0) * 1000.0)
    return round(sum(durations) / len(durations), 4)


def benchmark_sorting() -> list[dict]:
    sizes = [50, 100, 250, 500, 1000, 2000, 3500]
    algos = ["insertion", "quick", "merge", "timsort"]
    rows: list[dict] = []

    for n in sizes:
        _, _, _, parcels, _ = generate_synthetic_scenario(
            num_nodes=20, num_parcels=n, capacity=100, seed=100 + n
        )
        entry: dict = {"n": n}
        for algo in algos:
            entry[f"{algo}_ms"] = _avg_time_ms(lambda a=algo, p=parcels: sort_parcels(p, algorithm=a), repeats=3)
        rows.append(entry)
    return rows


def benchmark_knapsack() -> dict:
    # Part A: Vary parcel count n at fixed capacity W = 200
    n_values = [25, 50, 100, 200, 400]
    vary_n: list[dict] = []
    for n in n_values:
        _, _, _, parcels, _ = generate_synthetic_scenario(
            num_nodes=15, num_parcels=n, capacity=200, seed=200 + n
        )
        t_2d = _avg_time_ms(lambda p=parcels: knapsack_dp_2d(p, 200, keep_table=False), repeats=3)
        t_1d = _avg_time_ms(lambda p=parcels: knapsack_dp_1d_value(p, 200), repeats=3)
        vary_n.append({"n": n, "capacity": 200, "dp_2d_ms": t_2d, "dp_1d_ms": t_1d})

    # Part B: Vary capacity W at fixed n = 100
    w_values = [50, 100, 250, 500, 1000]
    _, _, _, fixed_parcels, _ = generate_synthetic_scenario(
        num_nodes=15, num_parcels=100, capacity=200, seed=305
    )
    vary_w: list[dict] = []
    for cap in w_values:
        t_2d = _avg_time_ms(lambda c=cap: knapsack_dp_2d(fixed_parcels, c, keep_table=False), repeats=3)
        t_1d = _avg_time_ms(lambda c=cap: knapsack_dp_1d_value(fixed_parcels, c), repeats=3)
        vary_w.append({"n": 100, "capacity": cap, "dp_2d_ms": t_2d, "dp_1d_ms": t_1d})

    return {"vary_n": vary_n, "vary_w": vary_w}


def benchmark_routing_and_tsp() -> dict:
    # Part A: Graph scaling (Dijkstra APSP + NN-TSP + 2-opt)
    node_counts = [10, 25, 50, 100, 200, 350]
    graph_scaling: list[dict] = []
    for v_cnt in node_counts:
        _, depot, _, parcels, graph = generate_synthetic_scenario(
            num_nodes=v_cnt, num_parcels=max(20, v_cnt), capacity=120, edge_density=0.18, seed=400 + v_cnt
        )
        stops = list(dict.fromkeys(p.destination for p in parcels))[: min(15, v_cnt - 1)]
        required = [depot] + stops

        def run_dijkstra():
            return build_shortest_path_matrix(graph, required)

        t_dijk = _avg_time_ms(run_dijkstra, repeats=3)
        dist_mat, _ = build_shortest_path_matrix(graph, required)
        t_nn = _avg_time_ms(lambda: nearest_neighbor_tsp(depot, stops, dist_mat), repeats=5)
        nn_route = nearest_neighbor_tsp(depot, stops, dist_mat)
        t_2opt = _avg_time_ms(lambda: two_opt_improve(nn_route, dist_mat), repeats=5)

        graph_scaling.append(
            {
                "nodes": v_cnt,
                "edges": graph.num_edges,
                "stops": len(stops),
                "dijkstra_apsp_ms": t_dijk,
                "nn_tsp_ms": t_nn,
                "two_opt_ms": t_2opt,
            }
        )

    # Part B: Tour Quality & Exact Held-Karp vs Heuristic Comparison (k = 4..12 stops)
    stop_counts = [4, 6, 8, 10, 12]
    _, depot, _, _, big_graph = generate_synthetic_scenario(
        num_nodes=25, num_parcels=30, capacity=100, edge_density=0.35, seed=777
    )
    all_candidates = [n for n in big_graph.nodes if n != depot]
    tsp_quality: list[dict] = []
    for k in stop_counts:
        stops = all_candidates[:k]
        dist_mat, _ = build_shortest_path_matrix(big_graph, [depot] + stops)

        t0 = time.perf_counter()
        nn_route = nearest_neighbor_tsp(depot, stops, dist_mat)
        t_nn = (time.perf_counter() - t0) * 1000.0
        nn_len = route_length(nn_route, dist_mat)

        t0 = time.perf_counter()
        opt2_route = two_opt_improve(nn_route, dist_mat)
        t_2opt = (time.perf_counter() - t0) * 1000.0
        opt2_len = route_length(opt2_route, dist_mat)

        t0 = time.perf_counter()
        exact_len, _ = held_karp_exact_tsp(depot, stops, dist_mat)
        t_exact = (time.perf_counter() - t0) * 1000.0

        tsp_quality.append(
            {
                "stops": k,
                "nn_dist": round(nn_len, 2),
                "two_opt_dist": round(opt2_len, 2),
                "exact_dist": round(exact_len, 2),
                "nn_ratio": round(nn_len / exact_len, 4) if exact_len > 0 else 1.0,
                "two_opt_ratio": round(opt2_len / exact_len, 4) if exact_len > 0 else 1.0,
                "nn_ms": round(t_nn, 4),
                "two_opt_ms": round(t_2opt, 4),
                "exact_ms": round(t_exact, 4),
            }
        )

    return {"graph_scaling": graph_scaling, "tsp_quality": tsp_quality}


def benchmark_pipeline_stages() -> list[dict]:
    scenarios = [
        ("Small\n(7N, 8P, W=20)", *load_scenario(ROOT / "datasets" / "small_sample.json")),
        ("Medium\n(12N, 18P, W=45)", *load_scenario(ROOT / "datasets" / "medium_city.json")),
        ("Large\n(60N, 200P, W=150)", *load_scenario(ROOT / "datasets" / "large_stress.json")),
        ("X-Large\n(150N, 500P, W=300)", *generate_synthetic_scenario(150, 500, 300, edge_density=0.12, seed=900)),
    ]
    results: list[dict] = []
    for label, name, depot, cap, parcels, graph in scenarios:
        # Warm run + timed average
        runs = [
            plan_deliveries(parcels, graph, depot, cap, dataset_name=name, keep_dp_table=False)
            for _ in range(3)
        ]
        results.append(
            {
                "label": label,
                "name": name,
                "nodes": graph.num_nodes,
                "parcels": len(parcels),
                "capacity": cap,
                "sorting_ms": round(sum(r.timings_ms["sorting_ms"] for r in runs) / 3, 4),
                "knapsack_dp_ms": round(sum(r.timings_ms["knapsack_dp_ms"] for r in runs) / 3, 4),
                "dijkstra_and_tsp_ms": round(sum(r.timings_ms["dijkstra_and_tsp_ms"] for r in runs) / 3, 4),
                "total_ms": round(sum(r.timings_ms["total_ms"] for r in runs) / 3, 4),
            }
        )
    return results


# ---------------------------------------------------------------------------
# Plotting Helpers
# ---------------------------------------------------------------------------


def _style_axes(ax) -> None:
    ax.grid(True, linestyle="--", alpha=0.35)
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)


def plot_sorting_chart(rows: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(9, 5.2), dpi=180)
    ns = [r["n"] for r in rows]
    ax.plot(ns, [r["insertion_ms"] for r in rows], marker="o", linewidth=2.2, color="#d62728", label="Insertion Sort O(n^2)")
    ax.plot(ns, [r["quick_ms"] for r in rows], marker="s", linewidth=2.2, color="#ff7f0e", label="Quick Sort 3-Way O(n log n)")
    ax.plot(ns, [r["merge_ms"] for r in rows], marker="^", linewidth=2.2, color="#1f77b4", label="Merge Sort (Stable) O(n log n)")
    ax.plot(ns, [r["timsort_ms"] for r in rows], marker="D", linewidth=2.0, linestyle="--", color="#2ca02c", label="Python Timsort (Built-in)")

    ax.set_yscale("log")
    ax.set_title("Phase 4: Sorting Algorithm Runtime Comparison (Log Scale)", fontsize=13, fontweight="bold", pad=10)
    ax.set_xlabel("Number of Parcels (n)", fontsize=11)
    ax.set_ylabel("Runtime (ms, log scale)", fontsize=11)
    ax.legend(frameon=True)
    _style_axes(ax)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "01_sorting_comparison.png", dpi=180)
    plt.close(fig)


def plot_knapsack_chart(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12, 4.8), dpi=180)

    vn = data["vary_n"]
    ax1.plot([r["n"] for r in vn], [r["dp_2d_ms"] for r in vn], marker="o", linewidth=2.2, color="#1f77b4", label="2D Table DP (O(nW) space)")
    ax1.plot([r["n"] for r in vn], [r["dp_1d_ms"] for r in vn], marker="s", linewidth=2.2, color="#2ca02c", label="1D Space-Opt DP (O(W) space)")
    ax1.set_title("Knapsack DP Scaling vs Parcel Count (W = 200)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Number of Parcels (n)")
    ax1.set_ylabel("Runtime (ms)")
    ax1.legend(frameon=True)
    _style_axes(ax1)

    vw = data["vary_w"]
    ax2.plot([r["capacity"] for r in vw], [r["dp_2d_ms"] for r in vw], marker="o", linewidth=2.2, color="#9467bd", label="2D Table DP (O(nW) space)")
    ax2.plot([r["capacity"] for r in vw], [r["dp_1d_ms"] for r in vw], marker="s", linewidth=2.2, color="#ff7f0e", label="1D Space-Opt DP (O(W) space)")
    ax2.set_title("Knapsack DP Scaling vs Truck Capacity (n = 100)", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Truck Capacity W (kg)")
    ax2.set_ylabel("Runtime (ms)")
    ax2.legend(frameon=True)
    _style_axes(ax2)

    fig.suptitle("Phase 4: 0/1 Knapsack Dynamic Programming Pseudo-Polynomial Scaling", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "02_knapsack_scaling.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_routing_and_tsp_chart(data: dict) -> None:
    fig, (ax1, ax2) = plt.subplots(1, 2, figsize=(12.2, 4.9), dpi=180)

    gs = data["graph_scaling"]
    ax1.plot([r["nodes"] for r in gs], [r["dijkstra_apsp_ms"] for r in gs], marker="o", linewidth=2.2, color="#1f77b4", label="Dijkstra APSP (k=15 stops)")
    ax1.plot([r["nodes"] for r in gs], [r["nn_tsp_ms"] for r in gs], marker="^", linewidth=2.0, color="#2ca02c", label="Nearest-Neighbor TSP")
    ax1.plot([r["nodes"] for r in gs], [r["two_opt_ms"] for r in gs], marker="s", linewidth=2.0, color="#ff7f0e", label="2-Opt Refinement")
    ax1.set_title("Graph Routing Runtime vs Network Vertices (V)", fontsize=11.5, fontweight="bold")
    ax1.set_xlabel("Road Graph Vertices (V)")
    ax1.set_ylabel("Runtime (ms)")
    ax1.legend(frameon=True)
    _style_axes(ax1)

    tq = data["tsp_quality"]
    x = np.arange(len(tq))
    width = 0.26
    ax2.bar(x - width, [r["nn_dist"] for r in tq], width, color="#ff7f0e", label="Nearest-Neighbor TSP")
    ax2.bar(x, [r["two_opt_dist"] for r in tq], width, color="#1f77b4", label="NN + 2-Opt")
    ax2.bar(x + width, [r["exact_dist"] for r in tq], width, color="#2ca02c", label="Held-Karp Exact TSP")
    ax2.set_xticks(x)
    ax2.set_xticklabels([f"k={r['stops']}" for r in tq])
    ax2.set_title("TSP Tour Distance: Heuristic vs 2-Opt vs Exact", fontsize=11.5, fontweight="bold")
    ax2.set_xlabel("Unique Delivery Stops (k)")
    ax2.set_ylabel("Total Route Distance (km)")
    ax2.legend(frameon=True)
    _style_axes(ax2)

    fig.suptitle("Phase 4: Dijkstra Graph Scaling & TSP Approximation Quality", fontsize=13, fontweight="bold", y=1.02)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "03_routing_and_tsp_quality.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def plot_pipeline_breakdown(rows: list[dict]) -> None:
    fig, ax = plt.subplots(figsize=(9.5, 5.2), dpi=180)
    labels = [r["label"] for r in rows]
    sort_vals = np.array([r["sorting_ms"] for r in rows])
    kp_vals = np.array([r["knapsack_dp_ms"] for r in rows])
    route_vals = np.array([r["dijkstra_and_tsp_ms"] for r in rows])

    x = np.arange(len(labels))
    w = 0.52
    ax.bar(x, sort_vals, w, label="Phase 2A: Merge Sort", color="#2ca02c")
    ax.bar(x, kp_vals, w, bottom=sort_vals, label="Phase 2B: 0/1 Knapsack DP", color="#1f77b4")
    ax.bar(x, route_vals, w, bottom=sort_vals + kp_vals, label="Phase 3: Dijkstra + NN-TSP", color="#ff7f0e")

    totals = sort_vals + kp_vals + route_vals
    for xi, tot in zip(x, totals):
        ax.text(xi, tot + max(totals) * 0.02, f"{tot:.2f} ms", ha="center", va="bottom", fontsize=9.5, fontweight="bold")

    ax.set_xticks(x)
    ax.set_xticklabels(labels)
    ax.set_ylim(0, max(totals) * 1.18)
    ax.set_title("Phase 4: End-to-End Pipeline Stage Runtime Breakdown", fontsize=13, fontweight="bold", pad=10)
    ax.set_ylabel("Average Execution Time (ms)", fontsize=11)
    ax.legend(frameon=True)
    _style_axes(ax)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "04_pipeline_breakdown.png", dpi=180)
    plt.close(fig)


def plot_route_maps() -> None:
    fig, axes = plt.subplots(1, 2, figsize=(13.5, 5.8), dpi=180)
    configs = [
        ("Small Sample (W=20 kg, NN Route)", ROOT / "datasets" / "small_sample.json", False),
        ("Medium Gurugram City (W=45 kg, NN + 2-Opt)", ROOT / "datasets" / "medium_city.json", True),
    ]

    for ax, (title, ds_path, use_2opt) in zip(axes, configs):
        _, depot, cap, parcels, graph = load_scenario(ds_path)
        plan = plan_deliveries(parcels, graph, depot, cap, keep_dp_table=False, apply_2opt=use_2opt)
        selected_stops = set(plan.route.stop_sequence)

        # Draw all road edges faintly
        drawn = set()
        for u, nbrs in graph.adj.items():
            for v, w in nbrs:
                key = tuple(sorted((u, v)))
                if key in drawn:
                    continue
                drawn.add(key)
                ux, uy = graph.coords[u]
                vx, vy = graph.coords[v]
                ax.plot([ux, vx], [uy, vy], color="#cbd5e1", linewidth=1.3, zorder=1)
                mx, my = (ux + vx) / 2, (uy + vy) / 2
                ax.text(mx, my, f"{w:g}", fontsize=7.2, color="#64748b", ha="center", va="center",
                        bbox=dict(boxstyle="round,pad=0.12", fc="white", ec="none", alpha=0.7))

        # Highlight actual road path traversal
        road = plan.route.detailed_road_path
        for idx in range(len(road) - 1):
            u, v = road[idx], road[idx + 1]
            ux, uy = graph.coords[u]
            vx, vy = graph.coords[v]
            ax.annotate(
                "",
                xy=(vx, vy),
                xytext=(ux, uy),
                arrowprops=dict(arrowstyle="-|>", color="#2563eb", lw=2.2, alpha=0.85, shrinkA=6, shrinkB=6),
                zorder=2,
            )

        # Plot nodes
        for node in graph.nodes:
            nx, ny = graph.coords[node]
            if node == depot:
                ax.scatter(nx, ny, s=180, color="#dc2626", marker="s", zorder=4, edgecolors="black", linewidth=1.0, label="Depot" if node == depot else "")
            elif node in selected_stops:
                ax.scatter(nx, ny, s=120, color="#16a34a", marker="o", zorder=4, edgecolors="black", linewidth=0.9)
            else:
                ax.scatter(nx, ny, s=85, color="#94a3b8", marker="o", zorder=3, edgecolors="#475569", linewidth=0.8)
            ax.text(nx, ny + 0.55, node, fontsize=8, fontweight="bold" if node in selected_stops else "normal",
                    ha="center", va="bottom", color="#0f172a", zorder=5)

        ax.set_title(
            f"{title}\nTotal Dist: {plan.route.total_distance:.2f} km | Packed: {plan.packing.total_weight}/{cap} kg (Val: {plan.packing.total_value})",
            fontsize=10.5,
            fontweight="bold",
        )
        ax.set_xlabel("X Coordinate (km)")
        ax.set_ylabel("Y Coordinate (km)")
        ax.margins(0.14)
        _style_axes(ax)

    fig.suptitle("Phase 3: Road Network Graph & Optimal Delivery Route Visualization", fontsize=13, fontweight="bold", y=1.01)
    fig.tight_layout()
    fig.savefig(CHARTS_DIR / "05_route_map_visualization.png", dpi=180, bbox_inches="tight")
    plt.close(fig)


def main() -> None:
    CHARTS_DIR.mkdir(parents=True, exist_ok=True)
    OUTPUTS_DIR.mkdir(parents=True, exist_ok=True)

    print("Running Phase 4 benchmarks...")
    sorting_rows = benchmark_sorting()
    knapsack_data = benchmark_knapsack()
    routing_data = benchmark_routing_and_tsp()
    pipeline_rows = benchmark_pipeline_stages()

    summary = {
        "sorting": sorting_rows,
        "knapsack": knapsack_data,
        "routing": routing_data,
        "pipeline_stages": pipeline_rows,
    }
    with (OUTPUTS_DIR / "benchmark_results.json").open("w", encoding="utf-8") as f:
        json.dump(summary, f, indent=2)

    with (OUTPUTS_DIR / "sorting_benchmark.csv").open("w", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=sorting_rows[0].keys())
        writer.writeheader()
        writer.writerows(sorting_rows)

    plot_sorting_chart(sorting_rows)
    plot_knapsack_chart(knapsack_data)
    plot_routing_and_tsp_chart(routing_data)
    plot_pipeline_breakdown(pipeline_rows)
    plot_route_maps()

    print("Benchmarks complete! Charts written to outputs/charts/.")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
