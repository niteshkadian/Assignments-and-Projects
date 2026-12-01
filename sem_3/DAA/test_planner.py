"""Unit and integration test suite for Mini-Courier Planner (pytest)."""

from __future__ import annotations

import math
import random
from pathlib import Path

import pytest

from src.graph_routing import (
    build_route_result,
    build_shortest_path_matrix,
    dijkstra,
    held_karp_exact_tsp,
    nearest_neighbor_tsp,
    reconstruct_path,
    route_length,
    two_opt_improve,
)
from src.knapsack import knapsack_bruteforce, knapsack_dp_1d_value, knapsack_dp_2d
from src.models import DeliveryGraph, Parcel, generate_synthetic_scenario, load_scenario
from src.planner import plan_deliveries
from src.sorting import insertion_sort, merge_sort, parcel_priority_key, quick_sort, sort_parcels


ROOT = Path(__file__).resolve().parent.parent


# ---------------------------------------------------------------------------
# Phase 2A: Sorting Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize("algo", ["merge", "quick", "insertion", "timsort"])
def test_sorting_correctness_and_edge_cases(algo: str) -> None:
    p1 = Parcel("P1", "A", weight=5, value=50, deadline=4, priority=2)
    p2 = Parcel("P2", "B", weight=3, value=80, deadline=2, priority=1)
    p3 = Parcel("P3", "C", weight=2, value=40, deadline=2, priority=1)
    p4 = Parcel("P4", "D", weight=7, value=90, deadline=6, priority=3)
    p5 = Parcel("P5", "E", weight=4, value=80, deadline=2, priority=1)

    assert sort_parcels([], algorithm=algo) == []
    assert sort_parcels([p1], algorithm=algo) == [p1]

    result = sort_parcels([p1, p2, p3, p4, p5], algorithm=algo)
    expected = sorted([p1, p2, p3, p4, p5], key=parcel_priority_key)
    assert result == expected


def test_merge_and_insertion_sort_stability() -> None:
    items = [(2, "first"), (1, "a"), (2, "second"), (1, "b"), (2, "third")]
    assert merge_sort(items, key=lambda x: x[0]) == [
        (1, "a"),
        (1, "b"),
        (2, "first"),
        (2, "second"),
        (2, "third"),
    ]
    assert insertion_sort(items, key=lambda x: x[0]) == [
        (1, "a"),
        (1, "b"),
        (2, "first"),
        (2, "second"),
        (2, "third"),
    ]
    # Quick sort should match key order even on duplicate-heavy input.
    qs = quick_sort(items, key=lambda x: x[0])
    assert [x[0] for x in qs] == [1, 1, 2, 2, 2]


# ---------------------------------------------------------------------------
# Phase 2B: 0/1 Knapsack DP Tests
# ---------------------------------------------------------------------------


def test_knapsack_edge_cases() -> None:
    parcels = [
        Parcel("P1", "A", weight=10, value=60, deadline=2),
        Parcel("P2", "B", weight=20, value=100, deadline=3),
    ]
    sel, def_, wt, val, table = knapsack_dp_2d(parcels, capacity=0)
    assert sel == [] and wt == 0 and val == 0 and len(def_) == 2 and table is not None

    sel, def_, wt, val, _ = knapsack_dp_2d([], capacity=15)
    assert sel == [] and def_ == [] and wt == 0 and val == 0

    # All items heavier than capacity
    sel, def_, wt, val, _ = knapsack_dp_2d(parcels, capacity=5)
    assert sel == [] and wt == 0 and val == 0 and len(def_) == 2


def test_knapsack_matches_bruteforce_randomized() -> None:
    rng = random.Random(12345)
    for _ in range(25):
        n = rng.randint(1, 12)
        cap = rng.randint(5, 30)
        parcels = [
            Parcel(
                parcel_id=f"P{i}",
                destination="Z1",
                weight=rng.randint(1, 12),
                value=rng.randint(5, 100),
                deadline=rng.randint(1, 10),
            )
            for i in range(n)
        ]
        sel, deferred, wt, val, _ = knapsack_dp_2d(parcels, cap, keep_table=True)
        bf_val, _ = knapsack_bruteforce(parcels, cap)
        val_1d = knapsack_dp_1d_value(parcels, cap)

        assert val == bf_val
        assert val_1d == bf_val
        assert wt == sum(p.weight for p in sel)
        assert wt <= cap
        assert len(sel) + len(deferred) == n


# ---------------------------------------------------------------------------
# Phase 3: Dijkstra & TSP Routing Tests
# ---------------------------------------------------------------------------


def test_dijkstra_shortest_paths_and_unreachable() -> None:
    g = DeliveryGraph(directed=False)
    g.add_edge("Depot", "A", 4)
    g.add_edge("Depot", "B", 2)
    g.add_edge("B", "A", 1)
    g.add_edge("A", "C", 5)
    g.add_edge("B", "C", 8)
    g.add_node("Isolated")

    dists, parent = dijkstra(g, "Depot")
    assert dists["Depot"] == 0.0
    assert dists["B"] == 2.0
    assert dists["A"] == 3.0  # via B (2 + 1 < 4)
    assert dists["C"] == 8.0  # Depot -> B -> A -> C
    assert math.isinf(dists["Isolated"])

    assert reconstruct_path(parent, "Depot", "C") == ["Depot", "B", "A", "C"]
    assert reconstruct_path(parent, "Depot", "Isolated") == []


def test_tsp_nearest_neighbor_and_two_opt() -> None:
    _, depot, _, parcels, graph = load_scenario(ROOT / "datasets" / "small_sample.json")
    nodes = [depot] + list({p.destination for p in parcels})
    dist_matrix, _ = build_shortest_path_matrix(graph, nodes)

    stops = list({p.destination for p in parcels if p.destination != depot})
    nn_route = nearest_neighbor_tsp(depot, stops, dist_matrix)
    assert nn_route[0] == depot and nn_route[-1] == depot
    assert set(nn_route[1:-1]) == set(stops)
    assert len(nn_route) == len(stops) + 2

    opt2_route = two_opt_improve(nn_route, dist_matrix)
    nn_len = route_length(nn_route, dist_matrix)
    opt2_len = route_length(opt2_route, dist_matrix)
    exact_len, _ = held_karp_exact_tsp(depot, stops, dist_matrix)

    assert opt2_len <= nn_len + 1e-9
    assert exact_len <= opt2_len + 1e-9
    assert exact_len <= nn_len + 1e-9


# ---------------------------------------------------------------------------
# End-to-End Integration Tests
# ---------------------------------------------------------------------------


@pytest.mark.parametrize(
    "dataset_rel",
    [
        "datasets/small_sample.json",
        "datasets/medium_city.json",
        "datasets/large_stress.json",
    ],
)
def test_end_to_end_scenarios(dataset_rel: str) -> None:
    name, depot, cap, parcels, graph = load_scenario(ROOT / dataset_rel)
    plan = plan_deliveries(
        parcels=parcels,
        graph=graph,
        depot=depot,
        capacity=cap,
        dataset_name=name,
        sort_algorithm="merge",
        keep_dp_table=(cap <= 50),
    )

    assert plan.packing.total_weight <= cap
    assert plan.packing.total_value > 0
    assert plan.route.stop_sequence[0] == depot
    assert plan.route.stop_sequence[-1] == depot
    expected_stops = {p.destination for p in plan.packing.selected_parcels if p.destination != depot}
    assert set(plan.route.stop_sequence[1:-1]) == expected_stops
    assert plan.route.total_distance > 0


def test_synthetic_scenario_runs_cleanly() -> None:
    name, depot, cap, parcels, graph = generate_synthetic_scenario(
        num_nodes=25, num_parcels=60, capacity=80, seed=99
    )
    plan = plan_deliveries(parcels, graph, depot, cap, dataset_name=name, keep_dp_table=False)
    assert plan.packing.total_weight <= cap
    assert plan.route.total_distance > 0
