#!/usr/bin/env python3
"""Exact 0/1 knapsack solver (make.fun Knapsack Blitz).

Reads a batch of cases from /input/<id>.in and writes one answer per
case to /output/<id>.out. Input: first line T, then per case a line
"N W" followed by N lines "weight value". Every answer is the exact
maximum total value of a subset of items whose total weight is at
most W.

Method choice per case (the rules guarantee every case meets at least
one of the four bounds, so the chosen method is always fast):

* nothing usable -> 0; every usable item fits -> sum of values.
  (No "dominance" pruning: in 0/1 knapsack a pairwise-dominated
  item can still belong to the optimum together with its dominator,
  so dropping it would be wrong.)
* n <= 30 -> meet in the middle (subset sums, sorted + pruned).
* else DP over capacities when n*W is small, DP over values (min
  weight for each value) when n*total_value is small. Both are
  plain descending loops; the capacity DP only scans up to the
  weight reachable so far, which cuts the work sharply when the
  items' total weight is far below W. (Benchmarked against a
  C-level map(max/min) formulation: the loop was faster on every
  shape tried, because the map version allocates several large
  temporary lists per item.)
* Pareto frontier as a safety net if no bound applies.

Pure Python 3.13 standard library, no network. Output files are
written with the default umask (022) so they stay world-readable.
"""

import os
import sys
from bisect import bisect_right
from operator import itemgetter

INF = 1 << 62


NEG = -(1 << 60)


def dp_capacity(items, W):
    """Max value with capacity W; items are (weight, value).

    dp[c] is the best value of a subset weighing EXACTLY c, or NEG
    when no subset weighs exactly c. The loop only scans up to the
    weight reachable so far (cur), which cuts the work sharply when
    the items' total weight is far below W. (An earlier version kept
    "best value with weight at most c" and bounded the loop the same
    way; that was WRONG: entries past cur stay stale instead of flat,
    so later items read too-small dp[c-w]. Exact weights have no
    such tail: every read stays inside the reachable region.)
    """
    dp = [NEG] * (W + 1)
    dp[0] = 0
    cur = 0
    for w, v in items:
        hi = cur + w
        if hi > W:
            hi = W
        for c in range(hi, w - 1, -1):
            nv = dp[c - w] + v
            if nv > dp[c]:
                dp[c] = nv
        cur = hi
    return max(dp)


def dp_value(items, W, total_v):
    """Max value with capacity W, via min weight for each value."""
    dp = [INF] * (total_v + 1)
    dp[0] = 0
    for w, v in items:
        for vv in range(total_v, v - 1, -1):
            nw = dp[vv - v] + w
            if nw < dp[vv]:
                dp[vv] = nw
    for ans in range(total_v, -1, -1):
        if dp[ans] <= W:
            return ans
    return 0


def _subsets(part, W):
    """Pareto-pruned subset sums of part: sorted (weight, value),
    strictly increasing in both coordinates."""
    sums = [(0, 0)]
    for w, v in part:
        sums += [(a + w, b + v) for a, b in sums if a + w <= W]
    sums.sort()
    out = []
    best = -1
    for a, b in sums:
        if b > best:
            if out and out[-1][0] == a:
                out[-1] = (a, b)
            else:
                out.append((a, b))
            best = b
    return out


def meet_in_middle(items, W):
    """Exact solver for small n via meet in the middle."""
    half = len(items) // 2
    left = _subsets(items[:half], W)
    right = _subsets(items[half:], W)
    rw = [a for a, _ in right]
    rv = [b for _, b in right]
    ans = 0
    for a, b in left:
        i = bisect_right(rw, W - a) - 1
        if i >= 0:
            tot = b + rv[i]
            if tot > ans:
                ans = tot
    return ans


def frontier(items, W):
    """Pareto-frontier solver: keeps the list of (weight, value)
    pairs no other pair beats; exact, and fast while the frontier
    stays small. Safety net for cases no other method covers."""
    fr = [(0, 0)]
    for w, v in items:
        cand = [(a + w, b + v) for a, b in fr if a + w <= W]
        if not cand:
            continue
        merged = sorted(fr + cand)
        out = []
        best = -1
        for a, b in merged:
            if b > best:
                if out and out[-1][0] == a:
                    out[-1] = (a, b)
                else:
                    out.append((a, b))
                best = b
        fr = out
    return fr[-1][1]


def solve_case(items, W):
    """items: usable (weight, value) pairs with value > 0."""
    n = len(items)
    if n == 0:
        return 0
    total_w = sum(map(itemgetter(0), items))
    if total_w <= W:
        return sum(map(itemgetter(1), items))
    total_v = sum(map(itemgetter(1), items))
    # Pick the cheapest exact method by estimated work.
    best_cost = None
    method = None
    if W <= 2000000:
        best_cost = n * W
        method = "cap"
    if total_v <= 2000000:
        c = n * total_v
        if best_cost is None or c < best_cost:
            best_cost = c
            method = "val"
    if n <= 34:
        c = (1 << (n // 2)) * 10
        if best_cost is None or c < best_cost:
            best_cost = c
            method = "mitm"
    if method == "cap":
        return dp_capacity(items, W)
    if method == "val":
        return dp_value(items, W, total_v)
    if method == "mitm":
        return meet_in_middle(items, W)
    return frontier(items, W)


def solve(nums):
    """nums: all integers of the input. Returns answer lines."""
    out = []
    p = 0
    t = nums[0]
    p = 1
    for _ in range(t):
        n = nums[p]
        W = nums[p + 1]
        p += 2
        if n == 0:
            out.append("0")
            continue
        ws = nums[p:p + 2 * n:2]
        vs = nums[p + 1:p + 2 * n:2]
        p += 2 * n
        items = [(w, v) for w, v in zip(ws, vs) if w <= W and v > 0]
        out.append(str(solve_case(items, W)))
    return out


def main(argv):
    os.umask(0o022)
    if len(argv) >= 3:
        in_path, out_path = argv[1], argv[2]
    else:
        names = os.listdir("/input")
        in_path = os.path.join("/input", names[0])
        stem = names[0]
        if stem.endswith(".in"):
            stem = stem[:-3]
        out_path = os.path.join("/output", stem + ".out")
        os.makedirs("/output", exist_ok=True)
    with open(in_path, "rb") as f:
        nums = list(map(int, f.read().split()))
    if not nums:
        return
    lines = solve(nums)
    with open(out_path, "w") as f:
        f.write("\n".join(lines))
        if lines:
            f.write("\n")


if __name__ == "__main__":
    main(sys.argv)
