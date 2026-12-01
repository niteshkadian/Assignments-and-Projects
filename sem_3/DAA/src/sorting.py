"""Phase 2A: Parcel Prioritization & Sorting Algorithms.

Implements from-scratch sorting algorithms studied in DAA Labs:
- Merge Sort: O(n log n) guaranteed, stable (ideal for multi-key parcel sorting)
- Quick Sort: O(n log n) expected using randomized 3-way partitioning
- Insertion Sort: O(n^2) baseline for small-dataset comparison
- Timsort wrapper: Python's built-in hybrid sort for Phase 4 benchmarking
"""

from __future__ import annotations

import random
from typing import Callable, TypeVar

from .models import Parcel

T = TypeVar("T")


def parcel_priority_key(parcel: Parcel) -> tuple[int, int, int, int, str]:
    """Composite sort key ordering parcels by urgency and business value.

    Order:
        1. Priority tier ascending (1 = Critical before 5 = Low)
        2. Delivery deadline ascending (earlier deadline first)
        3. Value descending (-value so higher-value parcels appear earlier)
        4. Weight ascending (lighter parcels break ties)
        5. Parcel ID ascending (deterministic tie-breaker)
    """
    return (parcel.priority, parcel.deadline, -parcel.value, parcel.weight, parcel.parcel_id)


def merge_sort(items: list[T], key: Callable[[T], object] | None = None) -> list[T]:
    """Sort items using stable top-down Merge Sort.

    Time Complexity:  O(n log n) in best, average, and worst cases.
    Space Complexity: O(n) auxiliary space for merge buffers.
    Stability:        Stable (uses <= when picking from the left half).
    """
    n = len(items)
    if n <= 1:
        return list(items)

    key_fn = key if key is not None else (lambda x: x)
    keyed = [(key_fn(item), item) for item in items]
    sorted_keyed = _merge_sort_recursive(keyed)
    return [pair[1] for pair in sorted_keyed]


def _merge_sort_recursive(arr: list[tuple[object, T]]) -> list[tuple[object, T]]:
    if len(arr) <= 1:
        return arr
    mid = len(arr) // 2
    left = _merge_sort_recursive(arr[:mid])
    right = _merge_sort_recursive(arr[mid:])
    return _merge(left, right)


def _merge(left: list[tuple[object, T]], right: list[tuple[object, T]]) -> list[tuple[object, T]]:
    merged: list[tuple[object, T]] = []
    i = 0
    j = 0
    while i < len(left) and j < len(right):
        # '<=' preserves relative order of equal keys, ensuring stability.
        if left[i][0] <= right[j][0]:  # type: ignore[operator]
            merged.append(left[i])
            i += 1
        else:
            merged.append(right[j])
            j += 1
    if i < len(left):
        merged.extend(left[i:])
    if j < len(right):
        merged.extend(right[j:])
    return merged


def quick_sort(
    items: list[T],
    key: Callable[[T], object] | None = None,
    seed: int = 42,
) -> list[T]:
    """Sort items using randomized 3-way Quick Sort.

    Time Complexity:  O(n log n) expected, O(n^2) worst case.
    Space Complexity: O(log n) expected recursion depth (O(n) with list slices).
    Stability:        Not guaranteed stable.
    """
    if len(items) <= 1:
        return list(items)

    key_fn = key if key is not None else (lambda x: x)
    rng = random.Random(seed)
    keyed = [(key_fn(item), item) for item in items]
    sorted_keyed = _quick_sort_3way(keyed, rng)
    return [pair[1] for pair in sorted_keyed]


def _quick_sort_3way(
    arr: list[tuple[object, T]],
    rng: random.Random,
) -> list[tuple[object, T]]:
    if len(arr) <= 1:
        return arr
    pivot_key = arr[rng.randrange(len(arr))][0]
    less: list[tuple[object, T]] = []
    equal: list[tuple[object, T]] = []
    greater: list[tuple[object, T]] = []
    for entry in arr:
        if entry[0] < pivot_key:  # type: ignore[operator]
            less.append(entry)
        elif entry[0] > pivot_key:  # type: ignore[operator]
            greater.append(entry)
        else:
            equal.append(entry)
    return _quick_sort_3way(less, rng) + equal + _quick_sort_3way(greater, rng)


def insertion_sort(items: list[T], key: Callable[[T], object] | None = None) -> list[T]:
    """Sort items using stable Insertion Sort (O(n^2) baseline).

    Time Complexity:  O(n) best case (already sorted), O(n^2) avg/worst case.
    Space Complexity: O(n) for the output copy (O(1) extra in-place).
    """
    n = len(items)
    if n <= 1:
        return list(items)

    key_fn = key if key is not None else (lambda x: x)
    keyed = [(key_fn(item), item) for item in items]
    for i in range(1, n):
        current = keyed[i]
        j = i - 1
        while j >= 0 and keyed[j][0] > current[0]:  # type: ignore[operator]
            keyed[j + 1] = keyed[j]
            j -= 1
        keyed[j + 1] = current
    return [pair[1] for pair in keyed]


def sort_parcels(parcels: list[Parcel], algorithm: str = "merge") -> list[Parcel]:
    """Sort parcels by urgency/deadline using the requested sorting algorithm."""
    algo = algorithm.lower().strip()
    if algo in ("merge", "merge_sort"):
        return merge_sort(parcels, key=parcel_priority_key)
    if algo in ("quick", "quick_sort"):
        return quick_sort(parcels, key=parcel_priority_key)
    if algo in ("insertion", "insertion_sort"):
        return insertion_sort(parcels, key=parcel_priority_key)
    if algo in ("timsort", "builtin", "python"):
        return sorted(parcels, key=parcel_priority_key)
    raise ValueError(f"Unsupported sorting algorithm: {algorithm}")
