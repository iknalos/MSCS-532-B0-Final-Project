"""Build the report figures from the measured CSVs and the paper's published counts.

    python tools/make_figures.py

Writes 300-dpi PNGs into figures/. Every data figure reads results/*.csv, so a
re-run of the benchmarks propagates into the report without hand-editing.

Palette: slots 1-3 of the validated categorical set (blue/orange/aqua). The set
was checked with the data-viz validator under --pairs all in light mode; aqua
sits below 3:1 contrast on a light surface, so it is only ever used with a
direct label or legend entry beside it.
"""

import csv
import os

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.patches import Rectangle

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(ROOT, "figures")

BLUE = "#2a78d6"
ORANGE = "#eb6834"
AQUA = "#1baf7a"
INK = "#0b0b0b"
MUTED = "#52514e"
GRID = "#d8d8d4"

# Machine under test (AMD Ryzen 9 5900HS, Zen 3).
L1_B = 32 * 1024
L2_B = 512 * 1024
L3_B = 16 * 1024 * 1024

plt.rcParams.update({
    "font.family": "serif",
    "font.serif": ["Times New Roman", "DejaVu Serif"],
    "font.size": 10,
    "axes.edgecolor": MUTED,
    "axes.labelcolor": INK,
    "text.color": INK,
    "xtick.color": MUTED,
    "ytick.color": MUTED,
    "axes.grid": True,
    "grid.color": GRID,
    "grid.linewidth": 0.6,
    "figure.facecolor": "white",
    "axes.facecolor": "white",
    "savefig.facecolor": "white",
})


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return list(csv.DictReader(f))


def finish(fig, name):
    os.makedirs(FIGURES, exist_ok=True)
    path = os.path.join(FIGURES, name)
    fig.savefig(path, dpi=300, bbox_inches="tight")
    plt.close(fig)
    print(f"  wrote {os.path.relpath(path, ROOT)}")


def tidy(ax):
    """Recessive frame: keep the two axes that carry meaning, drop the rest."""
    ax.spines["top"].set_visible(False)
    ax.spines["right"].set_visible(False)
    ax.set_axisbelow(True)


# ------------------------------------------------- Figure 1: paper taxonomy

def figure_taxonomy():
    """Root causes of the 186 confirmed HPC performance bugs (Azad et al., 2023).

    One series, so no legend; the category names are the identity. The two bars
    the prototype targets are drawn in orange and directly labelled.
    """
    categories = [
        ("Algorithm / data structure", 73, False),
        ("Micro-architectural", 58, True),
        ("Inefficient parallelization", 15, False),
        ("Memory management", 13, False),
        ("Missing parallelism", 12, False),
        ("Missed compiler optimization", 9, False),
        ("Concurrency control", 7, False),
        ("Logical error", 3, False),
        ("I/O", 2, False),
        ("Communication overhead", 2, False),
    ]
    categories.reverse()
    labels = [c[0] for c in categories]
    counts = [c[1] for c in categories]
    colors = [ORANGE if c[2] else BLUE for c in categories]

    fig, ax = plt.subplots(figsize=(6.4, 3.6))
    bars = ax.barh(labels, counts, color=colors, height=0.68)
    for bar, count in zip(bars, counts):
        ax.text(count + 1.2, bar.get_y() + bar.get_height() / 2,
                f"{count}  ({count / 186 * 100:.1f}%)",
                va="center", fontsize=8.5, color=MUTED)

    ax.set_xlabel("Commits (of 186 confirmed performance bugs)")
    ax.set_xlim(0, 96)
    ax.grid(axis="y", visible=False)
    tidy(ax)
    ax.annotate("data locality: 36 of these 58\n(cache 18, GPU memory 18)",
                xy=(58, len(labels) - 2), xytext=(64, len(labels) - 4.6),
                fontsize=8.5, color=ORANGE,
                arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.0))
    finish(fig, "fig1_taxonomy.png")


# --------------------------------------------- Figure 2: layout schematic

def figure_layout_schematic():
    """Illustration, not measurement: where the bytes sit under each layout.

    Six fields per particle at 8 bytes each; the cache line is 64 bytes, so it
    spans 8 slots. The shaded fields are the three the kinetic-energy kernel
    reads. Under AoS a line delivers at most a few useful values; under SoA
    every value in the line is used.
    """
    fig, axes = plt.subplots(2, 1, figsize=(6.6, 3.0))
    field_names = ["x", "y", "vx", "vy", "m", "q"]
    used = {"vx", "vy", "m"}
    slot_w, slot_h = 1.0, 1.0

    def draw(ax, sequence, title, line_len=8):
        for i, label in enumerate(sequence):
            is_used = label in used
            ax.add_patch(Rectangle((i, 0), slot_w, slot_h,
                                   facecolor=ORANGE if is_used else "#eef1f4",
                                   edgecolor="white", linewidth=1.4,
                                   alpha=1.0 if is_used else 1.0))
            ax.text(i + 0.5, 0.5, label, ha="center", va="center",
                    fontsize=7.5,
                    color="white" if is_used else MUTED)
        # cache-line boundaries every 8 slots (64 bytes)
        for b in range(0, len(sequence) + 1, line_len):
            ax.plot([b, b], [-0.28, 1.28], color=INK, lw=1.4)
        for b in range(0, len(sequence), line_len):
            ax.text(b + line_len / 2, 1.42, "64 B cache line",
                    ha="center", fontsize=7, color=MUTED)
        ax.set_xlim(-0.2, len(sequence) + 0.2)
        ax.set_ylim(-0.5, 1.9)
        ax.axis("off")
        ax.set_title(title, fontsize=9.5, loc="left", color=INK, pad=2)

    aos_seq = (field_names * 4)[:24]
    draw(axes[0], aos_seq,
         "Array of structures: fields interleaved, useful values scattered "
         "across every line")

    soa_seq = ["m"] * 8 + ["vx"] * 8 + ["vy"] * 8
    draw(axes[1], soa_seq,
         "Structure of arrays: one field per buffer, every value in the line "
         "is used")

    fig.tight_layout()
    finish(fig, "fig2_layout_schematic.png")


# ------------------------------------ Figure 3: controlled AoS vs SoA timing

def figure_controlled():
    """The measurement that isolates layout: same NumPy code, same element
    count, only the byte layout differs."""
    rows = load("controlled_layout.csv")
    n = [int(r["n"]) for r in rows]
    aos = [float(r["aos_ke_s"]) / int(r["n"]) * 1e9 for r in rows]
    soa = [float(r["soa_ke_s"]) / int(r["n"]) * 1e9 for r in rows]
    speedup = [float(r["ke_speedup"]) for r in rows]

    fig, (ax, ax2) = plt.subplots(1, 2, figsize=(6.8, 2.9))

    ax.plot(n, aos, "-o", color=ORANGE, lw=2, ms=5, label="AoS (interleaved)")
    ax.plot(n, soa, "-o", color=BLUE, lw=2, ms=5, label="SoA (columnar)")
    ax.set_xscale("log")
    ax.set_xlabel("Particles")
    ax.set_ylabel("Nanoseconds per particle")
    ax.legend(frameon=False, fontsize=8.5, loc="lower right")
    tidy(ax)

    # Where the AoS working set leaves each cache level (48 B per particle).
    # Labels sit on the floor of the axes so they cannot collide with the
    # legend or the series.
    lo, hi = ax.get_ylim()
    label_y = lo + 0.08 * (hi - lo)
    for cap, name in ((L2_B, "L2"), (L3_B, "L3")):
        x = cap / 48
        if min(n) < x < max(n):
            ax.axvline(x, color=MUTED, lw=0.9, ls=":")
            ax.text(x, label_y, f" {name}", fontsize=7.5, color=MUTED,
                    va="bottom", ha="left")

    ax2.plot(n, speedup, "-o", color=BLUE, lw=2, ms=5)
    ax2.axhline(2.0, color=ORANGE, lw=1.4, ls="--")
    ax2.text(n[0], 2.03, " theoretical 2.0x (half the bytes fetched)",
             fontsize=8, color=ORANGE, va="bottom")
    for xi, yi in zip(n, speedup):
        ax2.annotate(f"{yi:.2f}", (xi, yi), textcoords="offset points",
                     xytext=(0, -13), ha="center", fontsize=7.5, color=MUTED)
    ax2.set_xscale("log")
    ax2.set_xlabel("Particles")
    ax2.set_ylabel("SoA speedup over AoS")
    ax2.set_ylim(0.9, 2.3)
    tidy(ax2)

    fig.tight_layout()
    finish(fig, "fig3_controlled_layout.png")


# ---------------------------------------------- Figure 4: cache-line stride

def figure_stride():
    """Cost per element as the access stride grows, with element count fixed."""
    rows = load("stride_sweep.csv")
    stride = [int(r["stride_elements"]) for r in rows]
    ns = [float(r["ns_per_element"]) for r in rows]

    fig, ax = plt.subplots(figsize=(6.0, 3.1))
    ax.plot(stride, ns, "-o", color=BLUE, lw=2, ms=6)
    ax.set_xscale("log", base=2)
    ax.set_xticks(stride)
    ax.set_xticklabels([str(s) for s in stride])
    ax.set_xlabel("Stride (float64 elements between accesses)")
    ax.set_ylabel("Nanoseconds per element")
    tidy(ax)

    ax.axvline(8, color=ORANGE, lw=1.4, ls="--")
    ax.annotate("stride 8 = 64 B:\none cache line per element",
                xy=(8, ns[stride.index(8)]),
                xytext=(1.35, max(ns) * 0.80),
                fontsize=8.5, color=ORANGE,
                arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.0))
    for xi, yi in zip(stride, ns):
        ax.annotate(f"{yi:.2f}", (xi, yi), textcoords="offset points",
                    xytext=(0, 8), ha="center", fontsize=7.5, color=MUTED)
    ax.set_ylim(0, max(ns) * 1.22)
    finish(fig, "fig4_stride.png")


# -------------------------------------------------- Figure 5: cache blocking

def figure_blocking():
    """Runtime of an identical all-pairs kernel against the tile size."""
    rows = load("blocking.csv")
    block = [int(r["block"]) for r in rows]
    ms = [float(r["time_s"]) * 1e3 for r in rows]
    tile_mib = [float(r["tile_intermediate_mib"]) for r in rows]

    fig, ax = plt.subplots(figsize=(6.2, 3.2))
    ax.plot(block, ms, "-o", color=BLUE, lw=2, ms=6)
    ax.set_xscale("log", base=2)
    ax.set_xticks(block)
    ax.set_xticklabels([str(b) for b in block], fontsize=8)
    ax.set_xlabel("Row-block size (particles per tile)")
    ax.set_ylabel("Kernel runtime (ms)")
    tidy(ax)

    best_i = min(range(len(ms)), key=lambda i: ms[i])
    ax.plot([block[best_i]], [ms[best_i]], "o", color=ORANGE, ms=10,
            markeredgecolor="white", markeredgewidth=1.6, zorder=5)
    # Annotation goes in the empty region below the curve so it crosses no data.
    ax.annotate(f"best: block {block[best_i]}, "
                f"{tile_mib[best_i]:.2f} MiB of live tile data\n"
                f"{ms[-1] / ms[best_i]:.2f}x faster than the monolithic form",
                xy=(block[best_i], ms[best_i]),
                xytext=(48, max(ms) * 0.13),
                fontsize=8.5, color=ORANGE,
                arrowprops=dict(arrowstyle="->", color=ORANGE, lw=1.0))

    # The tile size at which live intermediates stop fitting in L2.
    l2_block = L2_B / (4 * 4096 * 8)
    if min(block) < l2_block < max(block):
        ax.axvline(l2_block, color=MUTED, lw=0.9, ls=":")
        ax.text(l2_block * 1.12, max(ms) * 1.06,
                "tiles beyond this size exceed L2",
                fontsize=7.5, color=MUTED, va="top")
    ax.set_ylim(0, max(ms) * 1.12)
    finish(fig, "fig5_blocking.png")


# ------------------------------------------------ Figure 6: memory footprint

def figure_memory():
    """Bytes actually spent per particle, against the 48 bytes of payload."""
    rows = load("memory_footprint.csv")
    order = ["AoS (objects)", "linked list", "AoS (__slots__)",
             "AoS (NumPy struct)", "SoA (NumPy columns)"]
    by_name = {r["layout"]: r for r in rows}
    labels = [n for n in order if n in by_name]
    values = [float(by_name[n]["bytes_per_particle"]) for n in labels]
    colors = [BLUE if v > 100 else ORANGE for v in values]

    fig, ax = plt.subplots(figsize=(6.2, 3.0))
    bars = ax.bar(range(len(labels)), values, color=colors, width=0.62)
    for bar, v in zip(bars, values):
        ax.text(bar.get_x() + bar.get_width() / 2, v + 6,
                f"{v:.0f} B\n({v / 48:.1f}x)", ha="center", fontsize=8,
                color=MUTED)
    ax.axhline(48, color=MUTED, lw=1.2, ls="--")
    # Anchored at the left edge: the right-hand bars carry their own labels
    # right at this height.
    ax.text(-0.42, 56, "48 B of actual payload", fontsize=8, color=MUTED,
            ha="left", va="bottom")
    ax.set_xticks(range(len(labels)))
    ax.set_xticklabels([l.replace(" (", "\n(") for l in labels], fontsize=8.5)
    ax.set_ylabel("Bytes per particle")
    ax.set_ylim(0, max(values) * 1.28)
    ax.grid(axis="x", visible=False)
    tidy(ax)
    finish(fig, "fig6_memory.png")


def main():
    print("Building figures")
    figure_taxonomy()
    figure_layout_schematic()
    figure_controlled()
    figure_stride()
    figure_blocking()
    figure_memory()
    print("Done.")


if __name__ == "__main__":
    main()
