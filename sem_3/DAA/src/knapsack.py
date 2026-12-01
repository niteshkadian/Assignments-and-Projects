"""Phase 2B: Box Filling & Optimal Parcel Selection (0/1 Knapsack DP).

Selects the subset of parcels that maximizes total delivery value without
exceeding the courier vehicle's integer weight capacity.
"""

from __future__ import annotations

from .models import Parcel


def knapsack_dp_2d(
    parcels: list[Parcel],
    capacity: int,
    keep_table: bool = True,
) -> tuple[list[Parcel], list[Parcel], int, int, list[list[int]] | None]:
    """Solve 0/1 Knapsack using bottom-up 2D Dynamic Programming.

    Recurrence:
        dp[i][w] = dp[i - 1][w]                                      if w_i > w
        dp[i][w] = max(dp[i - 1][w], v_i + dp[i - 1][w - w_i])      if w_i <= w

    Time Complexity:  O(n * W), where n = len(parcels), W = capacity.
    Space Complexity: O(n * W) for the full DP table used in reconstruction.

    Returns:
        (selected_parcels, deferred_parcels, total_weight, total_value, dp_table)
    """
    if capacity < 0:
        raise ValueError(f"Capacity cannot be negative, got {capacity}")

    n = len(parcels)
    if n == 0 or capacity == 0:
        empty_table = [[0] * (capacity + 1) for _ in range(n + 1)] if keep_table else None
        return [], list(parcels), 0, 0, empty_table

    # Build (n + 1) x (capacity + 1) DP table.
    dp: list[list[int]] = [[0] * (capacity + 1) for _ in range(n + 1)]

    for i in range(1, n + 1):
        parcel = parcels[i - 1]
        wt = parcel.weight
        val = parcel.value
        prev_row = dp[i - 1]
        curr_row = dp[i]

        for w in range(capacity + 1):
            if wt <= w:
                include_val = val + prev_row[w - wt]
                exclude_val = prev_row[w]
                curr_row[w] = include_val if include_val > exclude_val else exclude_val
            else:
                curr_row[w] = prev_row[w]

    # Backtrack to find which parcels were chosen.
    selected_indices: set[int] = set()
    w = capacity
    for i in range(n, 0, -1):
        if dp[i][w] != dp[i - 1][w]:
            selected_indices.add(i - 1)
            w -= parcels[i - 1].weight

    selected: list[Parcel] = []
    deferred: list[Parcel] = []
    for idx, parcel in enumerate(parcels):
        if idx in selected_indices:
            selected.append(parcel)
        else:
            deferred.append(parcel)

    total_weight = sum(p.weight for p in selected)
    total_value = dp[n][capacity]
    return selected, deferred, total_weight, total_value, (dp if keep_table else None)


def knapsack_dp_1d_value(parcels: list[Parcel], capacity: int) -> int:
    """Space-optimized O(W) 1D Dynamic Programming for 0/1 Knapsack max value.

    Iterates capacity backwards (W down to w_i) so each parcel is used at most once.
    Useful in Phase 4 to compare memory footprint and cache locality vs 2D DP.

    Time Complexity:  O(n * W)
    Space Complexity: O(W)
    """
    if capacity <= 0 or not parcels:
        return 0

    dp = [0] * (capacity + 1)
    for parcel in parcels:
        wt = parcel.weight
        val = parcel.value
        if wt > capacity:
            continue
        for w in range(capacity, wt - 1, -1):
            candidate = dp[w - wt] + val
            if candidate > dp[w]:
                dp[w] = candidate
    return dp[capacity]


def knapsack_bruteforce(parcels: list[Parcel], capacity: int) -> tuple[int, list[Parcel]]:
    """Exact O(2^n) recursive check for unit-testing small knapsack instances."""
    n = len(parcels)

    def solve(idx: int, rem: int) -> tuple[int, list[int]]:
        if idx == n or rem == 0:
            return 0, []
        best_val, best_pick = solve(idx + 1, rem)
        p = parcels[idx]
        if p.weight <= rem:
            inc_val, inc_pick = solve(idx + 1, rem - p.weight)
            inc_val += p.value
            if inc_val > best_val:
                return inc_val, [idx] + inc_pick
        return best_val, best_pick

    val, picks = solve(0, capacity)
    return val, [parcels[i] for i in picks]
