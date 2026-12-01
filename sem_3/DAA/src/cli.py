"""Command-line interface and formatted trace printer for Mini-Courier Planner."""

from __future__ import annotations

import argparse
import io
import math
from contextlib import redirect_stdout
from pathlib import Path

from .graph_routing import held_karp_exact_tsp, route_length, two_opt_improve
from .models import CourierPlan, Parcel, load_scenario
from .planner import plan_deliveries


def _format_parcels_table(parcels: list[Parcel], title: str) -> str:
    lines = [f"\n--- {title} ({len(parcels)} parcels) ---"]
    if not parcels:
        lines.append("  (none)")
        return "\n".join(lines)

    header = f"{'ID':<6} {'Destination':<16} {'Prio':>4} {'Deadline':>8} {'Wt(kg)':>7} {'Value':>7} {'Description'}"
    lines.append(header)
    lines.append("-" * len(header))
    for p in parcels:
        lines.append(
            f"{p.parcel_id:<6} {p.destination:<16} {p.priority:>4} "
            f"{p.deadline:>7}h {p.weight:>7} {p.value:>7} {p.description}"
        )
    return "\n".join(lines)


def _format_dp_table(dp_table: list[list[int]], parcels: list[Parcel], max_cols: int = 26) -> str:
    """Format the 0/1 Knapsack DP table neatly for viva and Phase 2 evidence."""
    rows = len(dp_table)
    cols = len(dp_table[0]) if rows else 0
    if cols > max_cols:
        return (
            f"\n[DP Table: {rows} rows x {cols} cols — omitted from console because capacity > {max_cols - 1}; "
            f"optimal dp[{rows - 1}][{cols - 1}] = {dp_table[-1][-1]}]"
        )

    lines = ["\n--- Phase 2B: 0/1 Knapsack DP Table (rows = items 0..n, cols = capacity 0..W) ---"]
    col_header = f"{'Item':<10} | " + " ".join(f"{w:>3}" for w in range(cols))
    lines.append(col_header)
    lines.append("-" * len(col_header))
    for i, row in enumerate(dp_table):
        label = "0 (none)" if i == 0 else f"{parcels[i - 1].parcel_id}(w={parcels[i - 1].weight})"
        lines.append(f"{label:<10} | " + " ".join(f"{val:>3}" for val in row))
    return "\n".join(lines)


def format_plan_report(
    plan: CourierPlan,
    show_dp_table: bool = False,
    compare_tsp: bool = False,
) -> str:
    """Render a complete human-readable execution trace for a CourierPlan."""
    out: list[str] = []
    out.append("=" * 78)
    out.append("MINI-COURIER PLANNER — INTEGRATED DAA EXECUTION TRACE")
    out.append(
        f"Dataset: {plan.dataset_name} | Depot: {plan.depot} | Truck Capacity: {plan.capacity} kg"
    )
    out.append(
        f"Sort Algorithm: {plan.packing.sort_algorithm} | TSP Mode: {plan.route.tsp_algorithm}"
    )
    out.append("=" * 78)

    # Phase 2A
    out.append(_format_parcels_table(plan.packing.sorted_parcels, "Phase 2A: Sorted Parcels (Urgency & Deadline)"))

    # Phase 2B
    if show_dp_table and plan.packing.dp_table is not None:
        out.append(_format_dp_table(plan.packing.dp_table, plan.packing.sorted_parcels))

    out.append(_format_parcels_table(plan.packing.selected_parcels, "Phase 2B: Optimal Packed Parcels (0/1 Knapsack DP)"))
    out.append(_format_parcels_table(plan.packing.deferred_parcels, "Deferred Parcels (Next Trip)"))
    out.append(
        f"\nPacking Summary: Weight = {plan.packing.total_weight}/{plan.capacity} kg "
        f"({plan.packing.utilization_pct:.2f}% utilized) | Total Value = {plan.packing.total_value}"
    )

    # Phase 3A: Distance Matrix
    out.append("\n--- Phase 3A: Dijkstra Shortest-Path Distance Matrix (km) ---")
    nodes = list(plan.route.distance_matrix.keys())
    if len(nodes) <= 12:
        col_w = max(8, max((len(n) for n in nodes), default=8) + 1)
        header = f"{'From \\ To':<{col_w}} " + " ".join(f"{n:>{col_w}}" for n in nodes)
        out.append(header)
        out.append("-" * len(header))
        for u in nodes:
            row_vals = []
            for v in nodes:
                d = plan.route.distance_matrix[u][v]
                row_vals.append(f"{'INF':>{col_w}}" if math.isinf(d) else f"{d:>{col_w}.2f}")
            out.append(f"{u:<{col_w}} " + " ".join(row_vals))
    else:
        out.append(f"  [Matrix size {len(nodes)}x{len(nodes)} computed via {len(nodes)} Dijkstra runs]")

    # Phase 3B: Route
    out.append("\n--- Phase 3B: Ordered Delivery Route (Nearest-Neighbor TSP) ---")
    out.append(f"Stop Sequence      : {' -> '.join(plan.route.stop_sequence)}")
    out.append(f"Full Road Traversal: {' -> '.join(plan.route.detailed_road_path)}")
    out.append("\nLeg-by-Leg Breakdown:")
    for idx, (u, v, dist, subpath) in enumerate(plan.route.leg_distances, start=1):
        out.append(f"  Leg {idx:02d}: {u} -> {v} | {dist:.2f} km | Path: {' -> '.join(subpath)}")
    out.append(f"\nTotal Tour Distance: {plan.route.total_distance:.2f} km")

    if compare_tsp and len(plan.route.stop_sequence) > 4:
        nn_dist = plan.route.total_distance
        opt2_route = two_opt_improve(plan.route.stop_sequence, plan.route.distance_matrix)
        opt2_dist = route_length(opt2_route, plan.route.distance_matrix)
        out.append("\n--- Phase 4 Route Comparison ---")
        out.append(f"Nearest-Neighbor TSP : {nn_dist:.2f} km")
        out.append(f"NN + 2-Opt Local Srch: {opt2_dist:.2f} km ({' -> '.join(opt2_route)})")
        unique_stops = [s for s in dict.fromkeys(plan.route.stop_sequence) if s != plan.depot]
        if len(unique_stops) <= 12:
            exact_dist, exact_route = held_karp_exact_tsp(
                plan.depot, unique_stops, plan.route.distance_matrix
            )
            ratio = nn_dist / exact_dist if exact_dist > 0 else 1.0
            out.append(
                f"Held-Karp Exact TSP  : {exact_dist:.2f} km ({' -> '.join(exact_route)}) "
                f"[NN/Exact ratio = {ratio:.3f}x]"
            )

    # Phase 4: Timings
    out.append("\n--- Phase 4: Execution Runtime Breakdown ---")
    out.append(f"  Sorting ({plan.packing.sort_algorithm:<10}): {plan.timings_ms['sorting_ms']:8.4f} ms")
    out.append(f"  0/1 Knapsack DP     : {plan.timings_ms['knapsack_dp_ms']:8.4f} ms")
    out.append(f"  Dijkstra + TSP      : {plan.timings_ms['dijkstra_and_tsp_ms']:8.4f} ms")
    out.append(f"  Total End-to-End    : {plan.timings_ms['total_ms']:8.4f} ms")
    out.append("=" * 78)
    return "\n".join(out)


def build_arg_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Mini-Courier Planner (DAA Capstone Assignment - ETCCDA302)"
    )
    parser.add_argument(
        "--dataset",
        type=str,
        default="datasets/small_sample.json",
        help="Path to scenario JSON file (default: datasets/small_sample.json)",
    )
    parser.add_argument(
        "--capacity",
        type=int,
        default=None,
        help="Override truck weight capacity in kg",
    )
    parser.add_argument(
        "--sort",
        type=str,
        default="merge",
        choices=["merge", "quick", "insertion", "timsort"],
        help="Sorting algorithm for Phase 2A parcel prioritization",
    )
    parser.add_argument(
        "--show-dp-table",
        action="store_true",
        help="Print the 0/1 Knapsack DP table (best for small capacity <= 25)",
    )
    parser.add_argument(
        "--2opt",
        dest="apply_2opt",
        action="store_true",
        help="Apply 2-Opt local search refinement on top of Nearest-Neighbor TSP",
    )
    parser.add_argument(
        "--compare-tsp",
        action="store_true",
        help="Compare Nearest-Neighbor TSP vs 2-Opt and Held-Karp exact TSP (when <= 12 stops)",
    )
    parser.add_argument(
        "--export-trace",
        type=str,
        default=None,
        help="Optional path to save the formatted execution trace text",
    )
    return parser


def main(argv: list[str] | None = None) -> int:
    parser = build_arg_parser()
    args = parser.parse_args(argv)

    name, depot, default_cap, parcels, graph = load_scenario(args.dataset)
    capacity = args.capacity if args.capacity is not None else default_cap

    plan = plan_deliveries(
        parcels=parcels,
        graph=graph,
        depot=depot,
        capacity=capacity,
        dataset_name=name,
        sort_algorithm=args.sort,
        keep_dp_table=args.show_dp_table,
        apply_2opt=args.apply_2opt,
    )
    report = format_plan_report(
        plan,
        show_dp_table=args.show_dp_table,
        compare_tsp=args.compare_tsp,
    )
    print(report)

    if args.export_trace:
        out_path = Path(args.export_trace)
        out_path.parent.mkdir(parents=True, exist_ok=True)
        out_path.write_text(report + "\n", encoding="utf-8")

    return 0


if __name__ == "__main__":
    raise SystemExit(main())
