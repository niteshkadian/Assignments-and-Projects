"""Data models and dataset I/O utilities for the Mini-Courier Planner.

Defines core structures for parcels, the weighted delivery road network,
packing output (0/1 Knapsack), routing output (Dijkstra + Nearest-Neighbor TSP),
and end-to-end execution timing metrics.
"""

from __future__ import annotations

import json
import random
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any


@dataclass(frozen=True)
class Parcel:
    """Represents a single courier parcel awaiting dispatch.

    Attributes:
        parcel_id: Unique identifier (e.g., "P01").
        destination: Graph node ID of the delivery point (e.g., "Sector_14").
        weight: Integer weight in kilograms (used as capacity cost in Knapsack).
        value: Priority/revenue score (maximized in 0/1 Knapsack DP).
        deadline: Delivery deadline in hours from dispatch (smaller = more urgent).
        priority: Priority tier where 1 is highest urgency (1=Critical .. 5=Low).
        description: Optional human-readable label.
    """

    parcel_id: str
    destination: str
    weight: int
    value: int
    deadline: int
    priority: int = 3
    description: str = ""

    def __post_init__(self) -> None:
        if self.weight <= 0:
            raise ValueError(f"Parcel {self.parcel_id}: weight must be positive, got {self.weight}")
        if self.value < 0:
            raise ValueError(f"Parcel {self.parcel_id}: value cannot be negative, got {self.value}")
        if self.deadline <= 0:
            raise ValueError(f"Parcel {self.parcel_id}: deadline must be positive, got {self.deadline}")


class DeliveryGraph:
    """Weighted graph representing road intersections and delivery locations.

    Uses an adjacency list mapping each node to a list of (neighbor, distance_km)
    tuples. Supports undirected (two-way roads) and directed edges.
    """

    def __init__(self, directed: bool = False) -> None:
        self.directed = directed
        self.adj: dict[str, list[tuple[str, float]]] = {}
        self.coords: dict[str, tuple[float, float]] = {}

    def add_node(self, node: str, coord: tuple[float, float] | None = None) -> None:
        """Register a node in the graph with optional (x, y) coordinates."""
        if node not in self.adj:
            self.adj[node] = []
        if coord is not None:
            self.coords[node] = coord

    def add_edge(self, u: str, v: str, weight: float) -> None:
        """Add a weighted road segment between u and v (non-negative weight)."""
        if weight < 0:
            raise ValueError(f"Edge ({u}, {v}) weight must be non-negative for Dijkstra, got {weight}")
        self.add_node(u)
        self.add_node(v)
        self.adj[u].append((v, float(weight)))
        if not self.directed and u != v:
            self.adj[v].append((u, float(weight)))

    @property
    def nodes(self) -> list[str]:
        """Return all node identifiers in insertion order."""
        return list(self.adj.keys())

    @property
    def num_nodes(self) -> int:
        return len(self.adj)

    @property
    def num_edges(self) -> int:
        total = sum(len(neighbors) for neighbors in self.adj.values())
        return total if self.directed else total // 2

    def neighbors(self, node: str) -> list[tuple[str, float]]:
        """Return outgoing (neighbor, weight) pairs for a node."""
        return self.adj.get(node, [])

    @classmethod
    def from_dict(cls, data: dict[str, Any]) -> "DeliveryGraph":
        """Construct a DeliveryGraph from parsed JSON dictionary."""
        graph = cls(directed=bool(data.get("directed", False)))
        for node_info in data.get("nodes", []):
            if isinstance(node_info, str):
                graph.add_node(node_info)
            else:
                coord = node_info.get("coord")
                coord_tuple = (float(coord[0]), float(coord[1])) if coord else None
                graph.add_node(node_info["id"], coord_tuple)
        for edge in data.get("edges", []):
            graph.add_edge(edge["u"], edge["v"], float(edge["weight"]))
        return graph


@dataclass
class PackingResult:
    """Output of Phase 2: Parcel prioritization and 0/1 Knapsack packing."""

    sorted_parcels: list[Parcel]
    selected_parcels: list[Parcel]
    deferred_parcels: list[Parcel]
    capacity: int
    total_weight: int
    total_value: int
    utilization_pct: float
    dp_table: list[list[int]] | None = None
    sort_algorithm: str = "merge_sort"


@dataclass
class RouteResult:
    """Output of Phase 3: Shortest-path matrix and TSP delivery route."""

    depot: str
    stop_sequence: list[str]
    detailed_road_path: list[str]
    leg_distances: list[tuple[str, str, float, list[str]]]
    total_distance: float
    distance_matrix: dict[str, dict[str, float]] = field(default_factory=dict)
    tsp_algorithm: str = "nearest_neighbor"


@dataclass
class CourierPlan:
    """Complete integrated output across all phases with timing telemetry."""

    dataset_name: str
    depot: str
    capacity: int
    packing: PackingResult
    route: RouteResult
    timings_ms: dict[str, float]


def load_scenario(path: str | Path) -> tuple[str, str, int, list[Parcel], DeliveryGraph]:
    """Load a courier scenario JSON file into domain objects."""
    file_path = Path(path)
    with file_path.open("r", encoding="utf-8") as f:
        raw = json.load(f)

    name = raw.get("name", file_path.stem)
    depot = raw["depot"]
    capacity = int(raw["capacity"])
    graph = DeliveryGraph.from_dict(raw["graph"])
    parcels = [
        Parcel(
            parcel_id=p["parcel_id"],
            destination=p["destination"],
            weight=int(p["weight"]),
            value=int(p["value"]),
            deadline=int(p["deadline"]),
            priority=int(p.get("priority", 3)),
            description=p.get("description", ""),
        )
        for p in raw["parcels"]
    ]
    return name, depot, capacity, parcels, graph


def generate_synthetic_scenario(
    num_nodes: int,
    num_parcels: int,
    capacity: int,
    edge_density: float = 0.25,
    seed: int = 42,
) -> tuple[str, str, int, list[Parcel], DeliveryGraph]:
    """Generate a connected synthetic road graph and random parcels for benchmarking."""
    rng = random.Random(seed)
    graph = DeliveryGraph(directed=False)

    depot = "Hub_Depot"
    node_names = [depot] + [f"Zone_{i:03d}" for i in range(1, num_nodes)]
    for name in node_names:
        graph.add_node(name, (round(rng.uniform(0, 50), 2), round(rng.uniform(0, 50), 2)))

    # First build a random spanning tree to guarantee full graph connectivity.
    for i in range(1, num_nodes):
        parent = rng.randrange(0, i)
        dist = round(rng.uniform(1.5, 12.0), 2)
        graph.add_edge(node_names[i], node_names[parent], dist)

    # Add extra cross-edges up to desired density.
    existing = set()
    for u, nbrs in graph.adj.items():
        for v, _ in nbrs:
            existing.add(tuple(sorted((u, v))))

    max_possible = (num_nodes * (num_nodes - 1)) // 2
    target_edges = min(max_possible, max(num_nodes - 1, int(max_possible * edge_density)))
    attempts = 0
    while len(existing) < target_edges and attempts < target_edges * 5:
        attempts += 1
        u, v = rng.sample(node_names, 2)
        key = tuple(sorted((u, v)))
        if key not in existing:
            existing.add(key)
            graph.add_edge(u, v, round(rng.uniform(2.0, 18.0), 2))

    delivery_zones = node_names[1:] if num_nodes > 1 else [depot]
    parcels: list[Parcel] = []
    for idx in range(1, num_parcels + 1):
        weight = rng.randint(1, max(2, min(15, capacity // 3)))
        priority = rng.randint(1, 5)
        deadline = rng.randint(1, 24)
        # Higher priority and tighter deadlines yield slightly higher business value.
        value = rng.randint(15, 60) + (6 - priority) * 12
        parcels.append(
            Parcel(
                parcel_id=f"P{idx:03d}",
                destination=rng.choice(delivery_zones),
                weight=weight,
                value=value,
                deadline=deadline,
                priority=priority,
                description=f"Generated parcel #{idx}",
            )
        )

    return f"Synthetic_{num_nodes}N_{num_parcels}P", depot, capacity, parcels, graph
