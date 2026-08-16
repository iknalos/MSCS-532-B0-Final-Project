"""Experiments 4-5: the two mechanisms that make layout matter.

Experiment 4 (cache line) sweeps the access stride while holding the number of
elements touched constant. It exposes the granularity of a transfer: the cache
moves whole 64-byte lines, so a kernel that uses one 8-byte value per line pays
for the seven it discarded. This is the mechanism behind the AoS penalty in
Experiment 2, measured directly.

Experiment 5 (blocking) applies the same principle to a working set instead of
a single access. An all-pairs particle kernel is computed first as one
monolithic N x N broadcast, whose intermediates are far larger than last-level
cache, and then in row tiles sized so each tile's intermediates stay resident.
This is the "tuning computational kernel size" and "improve register/cache
utilisation via blocking" optimisation from Azad et al. (2023).

Writes results/stride_sweep.csv and results/blocking.csv.
"""

import csv
import os
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from bench_layout import best_of, write_csv

CACHE_LINE_B = 64
F8 = 8                      # bytes in a float64

# Experiment 4: touch this many elements no matter what the stride is.
TOUCHED = 1 << 18           # 262,144 elements
STRIDES = [1, 2, 4, 8, 16, 32, 64]

# Experiment 5: all-pairs kernel over N particles, tiled by row block.
N_PARTICLES = 4096
BLOCK_SIZES = [2, 4, 8, 16, 32, 64, 128, 256, 512, 1024, 2048, 4096]
SOFTENING = 1e-3


# --------------------------------------------------- experiment 4: stride

def experiment_stride():
    """Sum TOUCHED elements spaced `stride` apart, for each stride.

    Element count and arithmetic are identical in every row; only the distance
    between consecutive accesses changes. Once the stride reaches 8 doubles the
    accesses land one per cache line, and the cost per element stops growing
    because there is no further locality left to lose.
    """
    max_span = TOUCHED * max(STRIDES)
    buffer = np.ones(max_span, dtype=np.float64)
    rows = []
    for stride in STRIDES:
        view = buffer[:TOUCHED * stride:stride]
        assert view.size == TOUCHED

        t = best_of(lambda v=view: float(v.sum()))

        # A stride of s doubles skips s*8 bytes, so it needs one line per
        # element once s*8 >= 64, and 1/(64/(s*8)) = s*8/64 lines before that.
        lines_per_element = min(1.0, stride * F8 / CACHE_LINE_B)
        bytes_fetched = TOUCHED * lines_per_element * CACHE_LINE_B
        rows.append({
            "stride_elements": stride,
            "stride_bytes": stride * F8,
            "elements_touched": TOUCHED,
            "useful_bytes": TOUCHED * F8,
            "lines_per_element": round(lines_per_element, 4),
            "est_bytes_fetched": int(bytes_fetched),
            "time_s": round(t, 6),
            "ns_per_element": round(t / TOUCHED * 1e9, 3),
            "useful_gib_s": round(TOUCHED * F8 / t / 2**30, 3),
        })
    return rows


# ------------------------------------------------- experiment 5: blocking

def _pairwise_potential_tiled(x, y, block):
    """Sum of 1/r from every other particle, computed in row tiles of `block`.

    Each tile materialises intermediates of shape (block, n). Choosing block so
    that those intermediates fit in cache keeps the inner work resident; setting
    block = n reproduces the monolithic version whose intermediates are hundreds
    of megabytes and must stream through DRAM.
    """
    n = x.size
    out = np.empty(n, dtype=np.float64)
    for i0 in range(0, n, block):
        i1 = min(i0 + block, n)
        dx = x[i0:i1, None] - x[None, :]
        dy = y[i0:i1, None] - y[None, :]
        r2 = dx * dx + dy * dy + SOFTENING
        out[i0:i1] = np.sum(1.0 / np.sqrt(r2), axis=1)
    return out


def experiment_blocking():
    rng = np.random.default_rng(532)
    x = rng.random(N_PARTICLES) * 100.0
    y = rng.random(N_PARTICLES) * 100.0

    reference = _pairwise_potential_tiled(x, y, 256)
    rows = []
    for block in BLOCK_SIZES:
        got = _pairwise_potential_tiled(x, y, block)
        assert np.allclose(got, reference, rtol=1e-10), \
            f"block {block} changed the result"

        # More repeats than elsewhere: each call allocates and frees hundreds
        # of megabytes of intermediates, so page-fault and allocator noise is
        # large and only the minimum is trustworthy.
        t = best_of(lambda b=block: _pairwise_potential_tiled(x, y, b),
                    repeats=7)
        # Live intermediates per tile: dx, dy, r2 and the reciprocal-sqrt temp.
        tile_bytes = 4 * block * N_PARTICLES * F8
        rows.append({
            "block": block,
            "n": N_PARTICLES,
            "tile_intermediate_mib": round(tile_bytes / 2**20, 3),
            "time_s": round(t, 6),
            "gflop_equiv": round(N_PARTICLES ** 2 * 8 / t / 1e9, 3),
        })
    baseline = next(r for r in rows if r["block"] == N_PARTICLES)["time_s"]
    for r in rows:
        r["speedup_vs_monolithic"] = round(baseline / r["time_s"], 3)
    return rows


def main():
    print(f"Cache line assumed {CACHE_LINE_B} B | float64 = {F8} B\n")

    print(f"Experiment 4: cost vs. access stride "
          f"({TOUCHED:,} elements touched at every stride)")
    rows = experiment_stride()
    write_csv("stride_sweep.csv", rows)
    hdr = (f"{'stride':>7} {'bytes':>7} {'lines/elem':>11} "
           f"{'ns/element':>11} {'useful GiB/s':>13}")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['stride_elements']:>7} {r['stride_bytes']:>7} "
              f"{r['lines_per_element']:>11.3f} {r['ns_per_element']:>11.3f} "
              f"{r['useful_gib_s']:>13.3f}")

    print(f"\n\nExperiment 5: cache blocking on an all-pairs kernel "
          f"(N = {N_PARTICLES:,})")
    rows = experiment_blocking()
    write_csv("blocking.csv", rows)
    hdr = (f"{'block':>7} {'tile temp MiB':>14} {'time ms':>10} "
           f"{'speedup':>8}")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        tag = "  <- monolithic" if r["block"] == N_PARTICLES else ""
        print(f"{r['block']:>7} {r['tile_intermediate_mib']:>14.2f} "
              f"{r['time_s'] * 1e3:>10.2f} {r['speedup_vs_monolithic']:>8.2f}"
              f"{tag}")

    best = max(rows, key=lambda r: r["speedup_vs_monolithic"])
    print(f"\nBest block size {best['block']} "
          f"({best['speedup_vs_monolithic']:.2f}x over the monolithic form)")


if __name__ == "__main__":
    main()
