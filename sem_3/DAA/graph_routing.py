"""Phase 3: Graph Processing, Dijkstra's Shortest Path, and TSP Route Approximation.

Implements:
- Dijkstra's single-source shortest path algorithm using a binary min-heap (heapq)
- Path reconstruction and all-required-pairs shortest-path metric closure
- Nearest-Neighbor TSP heuristic for ordered courier route planning
- 2-Opt local search refinement (Phase 4 optimization)
- Held-Karp exact DP TSP (for small stop counts to measure approximation ratio)
"""

from __future__ import annotations

import heapq
import math
from typing import Iterable

from .models import DeliveryGraph, RouteResult


def dijkstra(
    graph: DeliveryGraph,
    source: str,
) -> tuple[dict[str, float], dict[str, str | None]]:
    """Compute shortest-path distances and predecessor tree from `source`.

    Time Complexity:  O((V + E) log V) using binary min-heap.
    Space Complexity: O(V) for distance, predecessor, and heap entries.
    """
    if source not in graph.adj:
        raise ValueError(f"Source node '{source}' does not exist in graph.")

    dist: dict[str, float] = {node: math.inf for node in graph.adj}
    parent: dict[str, str | None] = {node: None for node in graph.adj}
    dist[source] = 0.0

    min_heap: list[tuple[float, str]] = [(0.0, source)]
    while min_heap:
        curr_d, u = heapq.heappop(min_heap)
        # Skip stale heap entries whose better distance was already finalized.
        if curr_d > dist[u]:
            continue

        for v, weight in graph.neighbors(u):
            cand = curr_d + weight
            if cand < dist[v]:
                dist[v] = cand
                parent[v] = u
                heapq.heappush(min_heap, (cand, v))

    return dist, parent


def reconstruct_path(
    parent: dict[str, str | None],
    source: str,
    target: str,
) -> list[str]:
    """Reconstruct shortest node sequence from `source` to `target`."""
    if source == target:
        return [source]
    if parent.get(target) is None:
        return []

    path: list[str] = []
    curr: str | None = target
    while curr is not None:
        path.append(curr)
        if curr == source:
            break
        curr = parent.get(curr)

    if not path or path[-1] != source:
        return []
    path.reverse()
    return path


def build_shortest_path_matrix(
    graph: DeliveryGraph,
    required_nodes: Iterable[str],
) -> tuple[dict[str, dict[str, float]], dict[str, dict[str, list[str]]]]:
    """Run Dijkstra from each required node to obtain shortest distances and road paths.

    Time Complexity: O(k * (V + E) log V) where k = len(unique required_nodes).
    """
    unique_nodes = list(dict.fromkeys(required_nodes))
    for node in unique_nodes:
        if node not in graph.adj:
            raise ValueError(f"Delivery node '{node}' is not present in road graph.")

    dist_matrix: dict[str, dict[str, float]] = {}
    path_matrix: dict[str, dict[str, list[str]]] = {}

    for u in unique_nodes:
        dists, parents = dijkstra(graph, u)
        dist_matrix[u] = {}
        path_matrix[u] = {}
        for v in unique_nodes:
            dist_matrix[u][v] = dists[v]
            path_matrix[u][v] = reconstruct_path(parents, u, v)

    return dist_matrix, path_matrix


def route_length(route: list[str], dist_matrix: dict[str, dict[str, float]]) -> float:
    """Compute total travel distance along an ordered closed/open route."""
    if len(route) <= 1:
        return 0.0
    return round(
        sum(dist_matrix[route[i]][route[i + 1]] for i in range(len(route) - 1)),
        4,
    )


def nearest_neighbor_tsp(
    depot: str,
    stops: Iterable[str],
    dist_matrix: dict[str, dict[str, float]],
) -> list[str]:
    """Approximate the Traveling Salesperson route via the Nearest-Neighbor heuristic.

    Starts at `depot`, greedily moves to the closest unvisited delivery stop
    using the precomputed Dijkstra shortest-path distance matrix, and returns to `depot`.

    Time Complexity:  O(k^2) where k is the number of unique delivery stops.
    Space Complexity: O(k) for tracking unvisited stops and the tour sequence.
    """
    unvisited = sorted({s for s in stops if s != depot})
    if not unvisited:
        return [depot]

    route = [depot]
    current = depot

    while unvisited:
        # Select closest unvisited stop; break ties alphabetically for determinism.
        next_stop = min(
            unvisited,
            key=lambda cand: (dist_matrix[current][cand], cand),
        )
        if math.isinf(dist_matrix[current][next_stop]):
            raise ValueError(
                f"Stop '{next_stop}' is unreachable from '{current}' in the road graph."
            )
        route.append(next_stop)
        unvisited.remove(next_stop)
        current = next_stop

    if math.isinf(dist_matrix[current][depot]):
        raise ValueError(f"Return path from '{current}' back to depot '{depot}' does not exist.")
    route.append(depot)
    return route


def two_opt_improve(
    route: list[str],
    dist_matrix: dict[str, dict[str, float]],
    max_iterations: int = 500,
) -> list[str]:
    """Refine a closed TSP tour using 2-Opt edge-swap local search.

    Keeps `route[0]` and `route[-1]` (depot) fixed and reverses sub-segments
    whenever doing so strictly shortens total tour distance.
    """
    if len(route) <= 4:
        return list(route)

    best = list(route)
    improved = True
    iters = 0

    while improved and iters < max_iterations:
        improved = False
        iters += 1
        n = len(best)
        for i in range(1, n - 2):
            for j in range(i + 1, n - 1):
                a, b = best[i - 1], best[i]
                c, d = best[j], best[j + 1]
                current_cost = dist_matrix[a][b] + dist_matrix[c][d]
                swapped_cost = dist_matrix[a][c] + dist_matrix[b][d]
                if swapped_cost + 1e-9 < current_cost:
                    best[i : j + 1] = reversed(best[i : j + 1])
                    improved = True

    return best


def held_karp_exact_tsp(
    depot: str,
    stops: Iterable[str],
    dist_matrix: dict[str, dict[str, float]],
) -> tuple[float, list[str]]:
    """Compute exact optimal TSP tour using Held-Karp bitmask DP (O(k^2 * 2^k)).

    Intended for small stop sets (k <= 12) to evaluate the Nearest-Neighbor
    approximation ratio during Phase 4 performance evaluation.
    """
    stop_list = sorted({s for s in stops if s != depot})
    k = len(stop_list)
    if k == 0:
        return 0.0, [depot]
    if k > 14:
        raise ValueError(f"Held-Karp exact TSP is limited to <= 14 stops (got {k}).")

    # dp[(mask, last_idx)] = (min_cost, prev_idx)
    dp: dict[tuple[int, int], tuple[float, int]] = {}
    for i in range(k):
        dp[(1 << i, i)] = (dist_matrix[depot][stop_list[i]], -1)

    for mask in range(1, 1 << k):
        for last in range(k):
            if not (mask & (1 << last)):
                continue
            prev_mask = mask ^ (1 << last)
            if prev_mask == 0:
                continue
            best_cost = math.inf
            best_prev = -1
            for prev in range(k):
                if not (prev_mask & (1 << prev)):
                    continue
                cand = dp[(prev_mask, prev)][0] + dist_matrix[stop_list[prev]][stop_list[last]]
                if cand < best_cost:
                    best_cost = cand
                    best_prev = prev
            dp[(mask, last)] = (best_cost, best_prev)

    full_mask = (1 << k) - 1
    best_tour_cost = math.inf
    last_node = -1
    for i in range(k):
        cand = dp[(full_mask, i)][0] + dist_matrix[stop_list[i]][depot]
        if cand < best_tour_cost:
            best_tour_cost = cand
            last_node = i

    # Reconstruct optimal stop sequence.
    ordered_stops: list[str] = []
    mask = full_mask
    curr = last_node
    while curr != -1:
        ordered_stops.append(stop_list[curr])
        _, prev = dp[(mask, curr)]
        mask ^= 1 << curr
        curr = prev
    ordered_stops.reverse()

    return round(best_tour_cost, 4), [depot] + ordered_stops + [depot]


def build_route_result(
    graph: DeliveryGraph,
    depot: str,
    stops: Iterable[str],
    apply_2opt: bool = False,
) -> RouteResult:
    """Execute Phase 3 end-to-end: Dijkstra APSP + Nearest-Neighbor TSP (+ optional 2-opt)."""
    unique_stops = list(dict.fromkeys(s for s in stops if s != depot))
    required_nodes = [depot] + unique_stops
    dist_matrix, path_matrix = build_shortest_path_matrix(graph, required_nodes)

    stop_sequence = nearest_neighbor_tsp(depot, unique_stops, dist_matrix)
    tsp_algo = "nearest_neighbor"
    if apply_2opt and len(stop_sequence) > 4:
        stop_sequence = two_opt_improve(stop_sequence, dist_matrix)
        tsp_algo = "nearest_neighbor_2opt"

    leg_distances: list[tuple[str, str, float, list[str]]] = []
    detailed_road_path: list[str] = []

    if len(stop_sequence) == 1:
        detailed_road_path = [depot]
    else:
        for idx in range(len(stop_sequence) - 1):
            u = stop_sequence[idx]
            v = stop_sequence[idx + 1]
            leg_dist = round(dist_matrix[u][v], 4)
            road_subpath = path_matrix[u][v]
            leg_distances.append((u, v, leg_dist, road_subpath))
            if not detailed_road_path:
                detailed_road_path.extend(road_subpath)
            else:
                detailed_road_path.extend(road_subpath[1:])

    total_dist = round(sum(leg[2] for leg in leg_distances), 4)
    return RouteResult(
        depot=depot,
        stop_sequence=stop_sequence,
        detailed_road_path=detailed_road_path,
        leg_distances=leg_distances,
        total_distance=total_dist,
        distance_matrix=dist_matrix,
        tsp_algorithm=tsp_algo,
    )
