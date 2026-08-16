"""Experiments 1-3: how memory layout changes the cost of the same computation.

Experiment 1 (end-to-end) times every layout on the same two kernels. It shows
the speedup a developer actually sees, but it confounds two effects: better
locality and less Python interpreter work.

Experiment 2 (controlled) removes the confound. It compares the NumPy
structured array against the NumPy columnar arrays. Both run the identical
vectorised expression over the identical element count through the identical
C loops inside NumPy, so the only remaining difference is where the bytes sit.
Sizes are chosen to walk the working set from inside L1 out to main memory.

Experiment 3 measures the memory footprint each layout needs per particle.

Writes results/layout_kernels.csv, results/controlled_layout.csv, and
results/memory_footprint.csv.
"""

import csv
import os
import sys
import time
import tracemalloc

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from particle_layouts import (ALL_LAYOUTS, CONTROLLED_PAIR, RECORD_BYTES,
                              ParticleSoA, ParticleStructAoS, reference_data)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")

DT = 0.01

# Python-object layouts get smaller sizes: one Python object per particle at
# 4M particles would spend the whole run in the allocator.
PYTHON_SIZES = [10_000, 100_000, 1_000_000]
# The controlled NumPy pair scales further, to cross out of last-level cache.
NUMPY_SIZES = [1_000, 10_000, 100_000, 1_000_000, 4_000_000]

REPEATS = 7
MIN_SAMPLE_S = 0.05


def best_of(fn, repeats=REPEATS, min_sample=MIN_SAMPLE_S):
    """Per-call wall time, taken as the minimum over `repeats` samples.

    The minimum is the least noisy estimator available: scheduler interference,
    turbo-clock transitions and background load only ever add time. One warm-up
    call runs first so page faults and NumPy's dispatch caches are not billed to
    the measurement, and fast kernels are run in an auto-sized inner loop so
    every sample clears `min_sample` and the timer's resolution stops mattering.
    """
    fn()                                    # warm-up, not timed

    iters = 1
    while True:
        t0 = time.perf_counter()
        for _ in range(iters):
            fn()
        elapsed = time.perf_counter() - t0
        if elapsed >= min_sample or iters >= 1 << 22:
            break
        iters = max(iters * 2, int(iters * min_sample / max(elapsed, 1e-9)) + 1)

    best = elapsed / iters
    for _ in range(repeats - 1):
        t0 = time.perf_counter()
        for _ in range(iters):
            fn()
        best = min(best, (time.perf_counter() - t0) / iters)
    return best


def write_csv(name, rows):
    path = os.path.join(RESULTS, name)
    os.makedirs(RESULTS, exist_ok=True)
    with open(path, "w", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0].keys()))
        w.writeheader()
        w.writerows(rows)
    return path


# --------------------------------------------- experiment 1: all five layouts

def experiment_end_to_end():
    rows = []
    for n in PYTHON_SIZES:
        data = reference_data(n)
        for name, cls in ALL_LAYOUTS.items():
            system = cls(data)
            t_ke = best_of(system.kinetic_energy)
            t_adv = best_of(lambda s=system: s.advance(DT))
            rows.append({
                "n": n,
                "layout": name,
                "kinetic_energy_s": round(t_ke, 6),
                "advance_s": round(t_adv, 6),
                "ke_ns_per_particle": round(t_ke / n * 1e9, 2),
                "advance_ns_per_particle": round(t_adv / n * 1e9, 2),
            })
            del system
    return rows


# ------------------------- experiment 2: layout only, interpreter held fixed

def experiment_controlled():
    """AoS vs SoA with everything except the byte layout held constant.

    Both branches execute the same NumPy expression on n float64 values. The
    structured array reads its fields with a 48-byte stride; the columnar
    arrays read contiguously. Any difference is locality.
    """
    rows = []
    for n in NUMPY_SIZES:
        data = reference_data(n)
        aos = ParticleStructAoS(data)
        soa = ParticleSoA(data)

        t_aos_ke = best_of(aos.kinetic_energy)
        t_soa_ke = best_of(soa.kinetic_energy)
        t_aos_adv = best_of(lambda: aos.advance(DT))
        t_soa_adv = best_of(lambda: soa.advance(DT))

        # Bytes the kernel actually needs vs. bytes the cache must fetch.
        useful = 3 * 8 * n                     # mass, vx, vy
        aos_fetched = RECORD_BYTES * n         # whole records get pulled in
        rows.append({
            "n": n,
            "payload_mib": round(RECORD_BYTES * n / 2**20, 3),
            "aos_ke_s": round(t_aos_ke, 6),
            "soa_ke_s": round(t_soa_ke, 6),
            "ke_speedup": round(t_aos_ke / t_soa_ke, 3),
            "aos_advance_s": round(t_aos_adv, 6),
            "soa_advance_s": round(t_soa_adv, 6),
            "advance_speedup": round(t_aos_adv / t_soa_adv, 3),
            "soa_useful_fraction": round(useful / useful, 3),
            "aos_useful_fraction": round(useful / aos_fetched, 3),
            "soa_ke_gib_s": round(useful / t_soa_ke / 2**30, 2),
        })
        del aos, soa, data
    return rows


# ------------------------------------------ experiment 3: memory footprint

def experiment_memory():
    """Bytes needed to hold 100,000 particles in each layout.

    Two measurement methods, because one tool does not cover both worlds.
    NumPy layouts report `nbytes`, the exact size of the buffers they own;
    tracemalloc would under-report them because NumPy allocates large buffers
    outside CPython's tracked allocator. Python-object layouts report the
    tracemalloc peak, which does capture object headers, __dict__ tables and
    boxed floats. Both are compared against the 48-byte payload a particle
    actually carries.
    """
    n = 100_000
    data = reference_data(n)
    rows = []
    for name, cls in ALL_LAYOUTS.items():
        if hasattr(cls, "nbytes"):
            system = cls(data)
            measured = system.nbytes()
            method = "numpy nbytes"
        else:
            tracemalloc.start()
            tracemalloc.reset_peak()
            system = cls(data)
            _, measured = tracemalloc.get_traced_memory()
            tracemalloc.stop()
            method = "tracemalloc peak"
        rows.append({
            "layout": name,
            "n": n,
            "measured_bytes": measured,
            "method": method,
            "bytes_per_particle": round(measured / n, 1),
            "payload_bytes_per_particle": RECORD_BYTES,
            "overhead_factor": round(measured / n / RECORD_BYTES, 2),
        })
        del system
    return rows


def main():
    print(f"NumPy {np.__version__} | record = {RECORD_BYTES} B/particle\n")

    print("Experiment 1: end-to-end cost of each layout "
          "(locality + interpreter, confounded)")
    rows = experiment_end_to_end()
    write_csv("layout_kernels.csv", rows)
    hdr = f"{'n':>9} {'layout':22s} {'KE ns/part':>11} {'advance ns/part':>16}"
    print(hdr)
    print("-" * len(hdr))
    last_n = None
    for r in rows:
        if last_n is not None and r["n"] != last_n:
            print()
        last_n = r["n"]
        print(f"{r['n']:>9} {r['layout']:22s} {r['ke_ns_per_particle']:>11.2f} "
              f"{r['advance_ns_per_particle']:>16.2f}")

    print(f"\n\nExperiment 2: layout only ({CONTROLLED_PAIR[0]} vs "
          f"{CONTROLLED_PAIR[1]}), same NumPy code path")
    rows = experiment_controlled()
    write_csv("controlled_layout.csv", rows)
    hdr = (f"{'n':>9} {'payload MiB':>12} {'AoS ms':>9} {'SoA ms':>9} "
           f"{'speedup':>8} {'AoS useful':>11} {'SoA GiB/s':>10}")
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['n']:>9} {r['payload_mib']:>12.2f} "
              f"{r['aos_ke_s'] * 1e3:>9.3f} {r['soa_ke_s'] * 1e3:>9.3f} "
              f"{r['ke_speedup']:>8.2f} {r['aos_useful_fraction']:>11.2f} "
              f"{r['soa_ke_gib_s']:>10.2f}")

    print("\n\nExperiment 3: memory footprint at 100,000 particles")
    rows = experiment_memory()
    write_csv("memory_footprint.csv", rows)
    hdr = f"{'layout':22s} {'bytes/particle':>15} {'vs payload':>11}  method"
    print(hdr)
    print("-" * len(hdr))
    for r in rows:
        print(f"{r['layout']:22s} {r['bytes_per_particle']:>15.1f} "
              f"{r['overhead_factor']:>10.2f}x  {r['method']}")

    print(f"\nWrote CSVs to {RESULTS}")


if __name__ == "__main__":
    main()
