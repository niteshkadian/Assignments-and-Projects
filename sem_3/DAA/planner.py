"""Integrated Mini-Courier Planner pipeline combining Phases 2 and 3 with timing telemetry."""

from __future__ import annotations

import time

from .graph_routing import build_route_result
from .knapsack import knapsack_dp_2d
from .models import CourierPlan, DeliveryGraph, PackingResult, Parcel
from .sorting import sort_parcels


def plan_deliveries(
    parcels: list[Parcel],
    graph: DeliveryGraph,
    depot: str,
    capacity: int,
    dataset_name: str = "Custom",
    sort_algorithm: str = "merge",
    keep_dp_table: bool = True,
    apply_2opt: bool = False,
) -> CourierPlan:
    """Run the full Mini-Courier Planner pipeline.

    Stages:
        1. Phase 2A (Sorting): Prioritize parcels by urgency tier, deadline, and value.
        2. Phase 2B (0/1 Knapsack DP): Select optimal subset fitting within vehicle capacity.
        3. Phase 3A (Dijkstra): Compute shortest road paths between depot & selected stops.
        4. Phase 3B (Nearest-Neighbor TSP): Generate ordered delivery tour & distance.
    """
    t_total_start = time.perf_counter()

    # Phase 2A: Parcel Prioritization
    t0 = time.perf_counter()
    sorted_parcels = sort_parcels(parcels, algorithm=sort_algorithm)
    t_sort_ms = (time.perf_counter() - t0) * 1000.0

    # Phase 2B: Box Filling (0/1 Knapsack DP)
    t0 = time.perf_counter()
    selected, deferred, total_weight, total_value, dp_table = knapsack_dp_2d(
        sorted_parcels,
        capacity=capacity,
        keep_table=keep_dp_table,
    )
    t_knapsack_ms = (time.perf_counter() - t0) * 1000.0

    utilization = round((total_weight / capacity) * 100.0, 2) if capacity > 0 else 0.0
    packing = PackingResult(
        sorted_parcels=sorted_parcels,
        selected_parcels=selected,
        deferred_parcels=deferred,
        capacity=capacity,
        total_weight=total_weight,
        total_value=total_value,
        utilization_pct=utilization,
        dp_table=dp_table,
        sort_algorithm=sort_algorithm,
    )

    # Phase 3: Dijkstra Shortest Paths + Nearest-Neighbor TSP Approximation
    t0 = time.perf_counter()
    selected_stops = [p.destination for p in selected]
    route = build_route_result(
        graph=graph,
        depot=depot,
        stops=selected_stops,
        apply_2opt=apply_2opt,
    )
    t_routing_ms = (time.perf_counter() - t0) * 1000.0
    t_total_ms = (time.perf_counter() - t_total_start) * 1000.0

    return CourierPlan(
        dataset_name=dataset_name,
        depot=depot,
        capacity=capacity,
        packing=packing,
        route=route,
        timings_ms={
            "sorting_ms": round(t_sort_ms, 4),
            "knapsack_dp_ms": round(t_knapsack_ms, 4),
            "dijkstra_and_tsp_ms": round(t_routing_ms, 4),
            "total_ms": round(t_total_ms, 4),
        },
    )
