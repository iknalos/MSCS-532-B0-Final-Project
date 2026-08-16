"""Run the whole prototype end to end: tests, then all five experiments.

    python src/run_all.py

Regenerates every CSV in results/. Takes a few minutes, most of it in the
blocking sweep, which allocates and frees hundreds of megabytes per sample.
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import bench_blocking
import bench_layout
import particle_layouts


def rule(title):
    print("\n" + "=" * 74)
    print(title)
    print("=" * 74)


def main():
    rule("Step 1 of 3: correctness and layout property tests")
    particle_layouts.main()

    rule("Step 2 of 3: layout experiments (1-3)")
    bench_layout.main()

    rule("Step 3 of 3: locality mechanism experiments (4-5)")
    bench_blocking.main()

    rule("Done")
    print("All CSVs written to results/. Rebuild the figures with:")
    print("    python tools/make_figures.py")


if __name__ == "__main__":
    main()
