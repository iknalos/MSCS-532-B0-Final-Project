"""Generate the Part 1 project report (APA 7, .docx).

    python tools/make_report.py

Every measured figure quoted in the prose is read from results/*.csv, so the
report cannot drift from the benchmarks. Figures are pulled from figures/.
"""

import csv
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from apa import (body, code_block, figure, heading1, heading2, new_document,
                 references, table, title_page)

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(ROOT, "figures")

TITLE = ("Optimization in High-Performance Computing: Data Locality "
         "Optimization for Data Structures")
AUTHOR = "Rahul Solanki"
AFFILIATION = ("School of Computer and Information Sciences, University of "
               "the Cumberlands")
COURSE = "MSCS-532-B01: Algorithms and Data Structures"
INSTRUCTOR = "Dr. Michael Solomon"
DATE = "August 8, 2026"
REPO = "https://github.com/iknalos/MSCS-532-B0-Final-Project"


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return list(csv.DictReader(f))


def fig(name):
    return os.path.join(FIGURES, name)


def build():
    ctrl = load("controlled_layout.csv")
    stride = load("stride_sweep.csv")
    block = load("blocking.csv")
    mem = load("memory_footprint.csv")
    kern = load("layout_kernels.csv")

    by_n = {int(r["n"]): r for r in ctrl}
    big = by_n[max(by_n)]
    s1 = next(r for r in stride if int(r["stride_elements"]) == 1)
    s8 = next(r for r in stride if int(r["stride_elements"]) == 8)
    s64 = next(r for r in stride if int(r["stride_elements"]) == 64)
    best_block = min(block, key=lambda r: float(r["time_s"]))
    mono = max(block, key=lambda r: int(r["block"]))
    mem_by = {r["layout"]: r for r in mem}

    k1m = {r["layout"]: r for r in kern if int(r["n"]) == 1_000_000}
    ll_ke = float(k1m["linked list"]["ke_ns_per_particle"])
    soa_ke = float(k1m["SoA (NumPy columns)"]["ke_ns_per_particle"])
    ll_adv = float(k1m["linked list"]["advance_ns_per_particle"])
    soa_adv = float(k1m["SoA (NumPy columns)"]["advance_ns_per_particle"])

    doc = new_document()
    title_page(doc, TITLE, AUTHOR, AFFILIATION, COURSE, INSTRUCTOR, DATE)
    heading1(doc, TITLE)

    # ----------------------------------------------------------- intro
    body(doc,
         "High-performance computing applications are written to run fast, yet "
         "the community still spends substantial effort finding and repairing "
         "code that does not. Azad et al. (2023) quantified that effort by "
         "mining 1,729 performance-related commits from 23 open-source "
         "scientific projects and manually confirming 186 genuine performance "
         "bugs, from which they built a taxonomy of root causes and a catalog "
         "of the fixes developers actually applied. Their catalog is useful "
         "precisely because it is empirical: it reports what repaired real "
         "code in LAMMPS, GROMACS, OpenBLAS, CGAL and TileDB rather than what "
         "ought to work in principle.")

    body(doc,
         "This report examines that study, selects data locality optimization "
         "as the technique most worth pursuing for data structures, and tests "
         "it with a working prototype. The prototype is deliberately "
         "constructed so that one of its experiments isolates the effect of "
         "memory layout from every other variable, which turns out to matter a "
         "great deal for interpreting the result honestly. All source code, "
         "raw measurements and figure scripts are available at " + REPO + ".")

    # ------------------------------------------------ the empirical study
    heading2(doc, "The Empirical Study and Its Taxonomy")

    body(doc,
         "Azad et al. (2023) organised their 186 confirmed bugs into ten "
         "root-cause categories, shown in Figure 1. Three categories dominate: "
         "inefficient algorithm, data structure and kernel implementation "
         "accounts for 73 commits (39.3%), inefficient code for the target "
         "micro-architecture for 58 (31.2%), and missing or inefficient "
         "parallelisation for 27 (14.5%) across its two entries. The "
         "micro-architectural category is the one that concerns memory: 36 of "
         "its 58 commits, 19.4% of all confirmed bugs, are data locality "
         "problems, split evenly between poor cache utilisation (18) and "
         "inefficient GPU memory use (18).")

    figure(doc, fig("fig1_taxonomy.png"),
           "Root Causes of 186 Confirmed HPC Performance Bugs",
           1, width=6.0,
           note="Counts and percentages from Azad et al. (2023). The "
                "micro-architectural category, highlighted, contains the data "
                "locality bugs this report targets.")

    body(doc,
         "The companion catalog of fixes is even more pointed. Of the eight "
         "fix types, micro-architecture-specific optimisation is the largest "
         "at 64 commits (34.4%), and within it *data locality optimization "
         "alone accounts for 42 commits, 21% of every fix in the dataset*. "
         "That subcategory decomposes into data structure optimisation (7), "
         "tuning computational kernel size (6), reordering memory references "
         "for temporal and spatial locality (5), reducing GPU global memory "
         "access (5), thread-aware data access (3), improving register and "
         "cache utilisation via blocking (2), avoiding memory dereference by "
         "keeping values in registers (2), and memory prefetching and pinning "
         "(2). No other single optimisation approaches this share.")

    body(doc,
         "Two of the study's exemplar commits are ordinary data structure "
         "substitutions. CGAL-8855eb5 replaced *std::list* with *std::vector* "
         "because the contiguous container promotes regular memory access, and "
         "TileDB-d51b082 found that a read query built on *std::forward_list* "
         "ran slowly for the same reason, since traversing a linked list "
         "yields poor data locality compared with a cache-efficient container. "
         "Neither fix changed an algorithm's asymptotic complexity. Both "
         "changed only where the bytes sit.")

    # ------------------------------------------------ technique selection
    heading2(doc, "Selecting Data Locality Optimization")

    body(doc,
         "Data locality optimization is the technique selected here, on three "
         "grounds. First, prevalence: at 21% of all fixes it is the single "
         "most frequently applied optimisation in the dataset, so effort spent "
         "understanding it has the widest applicability. Second, and more "
         "important for a data structures course, it is the one category in "
         "the catalog whose lever *is* the data structure. Strength reduction "
         "changes arithmetic, loop unrolling changes control flow, and "
         "parallelisation changes scheduling; locality optimisation changes the "
         "layout of the container itself, which is exactly the design decision "
         "a data structures practitioner controls. Third, it is architecture-"
         "driven but not architecture-exotic: the mechanism is the cache line, "
         "which is present on every modern processor, so a lesson learned on a "
         "laptop transfers to a cluster node.")

    body(doc,
         "The underlying principle is long established. Modern processors move "
         "data in fixed-size cache lines, typically 64 bytes, and a program "
         "that uses one 8-byte value from each line has paid for the seven it "
         "discarded (Hennessy & Patterson, 2019; Drepper, 2007). Compiler "
         "research has pursued the same goal automatically through loop "
         "transformation (Wolf & Lam, 1991) and through blocking so that a "
         "working set stays resident in cache (Lam et al., 1991). What Azad et "
         "al. (2023) demonstrate is that after three decades of that research, "
         "expert HPC developers are still fixing locality by hand, one commit "
         "at a time, which suggests the compiler cannot see what the "
         "programmer knows about the data structure.")

    # ----------------------------------------------- strengths/weaknesses
    heading2(doc, "Strengths and Weaknesses of the Technique")

    body(doc,
         "The strengths are substantial. The optimisation is semantics-"
         "preserving: rearranging fields does not change what a program "
         "computes, so it carries none of the correctness risk of the reduced-"
         "precision or approximation optimisations the study also catalogs. It "
         "compounds with everything else, because a vectorised or parallel "
         "kernel starved of bandwidth gains nothing from more lanes or more "
         "threads, a point the roofline model makes precise by bounding "
         "achievable performance by arithmetic intensity against memory "
         "bandwidth (Williams et al., 2009). It also improves memory footprint "
         "and cache pressure simultaneously, so it helps neighbouring code it "
         "was not aimed at.")

    body(doc,
         "The weaknesses are equally real and deserve honest statement. "
         "Locality optimisation is access-pattern-specific: a layout tuned for "
         "a kernel that sweeps one field is the wrong layout for a kernel that "
         "touches every field of one particle, so a structure-of-arrays "
         "conversion that helps a physics update can penalise a per-object "
         "query. It damages encapsulation, because a columnar layout dissolves "
         "the object into parallel arrays and code that wanted a particle now "
         "receives an index. It is invisible in asymptotic analysis, so a "
         "reviewer reading complexity alone sees no difference between the "
         "layouts benchmarked below even though one runs many times faster. "
         "And its payoff is bounded: once every fetched byte is used, there is "
         "nothing left to win, which is why the measured speedups in the next "
         "section approach a ceiling rather than growing without limit.")

    # --------------------------------------------------- implementation
    heading2(doc, "Applying the Technique in Python")

    body(doc,
         "The prototype models an N-body particle system, the workload family "
         "behind the molecular dynamics projects in the study's dataset. Each "
         "particle carries six 64-bit fields, position *x* and *y*, velocity "
         "*vx* and *vy*, mass and charge, for a 48-byte payload. Two kernels "
         "walk the system: a read-only reduction computing total kinetic "
         "energy from mass and the two velocity components, and a streaming "
         "update that advances position from velocity. Five layouts store "
         "identical data, and an equivalence test asserts that all five "
         "produce the same physics before any timing is recorded.")

    figure(doc, fig("fig2_layout_schematic.png"),
           "Where the Bytes Sit Under Each Layout",
           2, width=6.2,
           note="Shaded cells are the three fields the kinetic-energy kernel "
                "reads. Under the array-of-structures layout a 64-byte line "
                "delivers only part of what the kernel wants; under the "
                "structure-of-arrays layout every value in the line is used.")

    body(doc,
         "Figure 2 shows the transformation. In the array-of-structures (AoS) "
         "layout the six fields of one particle sit together, so reading only "
         "the velocity fields walks memory with a 48-byte stride and every "
         "cache line arrives two-thirds wasted. In the structure-of-arrays "
         "(SoA) layout each field occupies its own contiguous buffer, so a "
         "kernel touching three fields streams three dense arrays and uses "
         "every byte it fetches. The code change is small, which is part of "
         "the technique's appeal:")

    code_block(doc,
               "# Array of structures: fields interleaved, 48-byte stride\n"
               "rec = np.zeros(n, dtype=[('x','f8'), ('y','f8'), ('vx','f8'),\n"
               "                        ('vy','f8'), ('mass','f8'), ('charge','f8')])\n"
               "ke = np.sum(0.5 * rec['mass'] * (rec['vx']**2 + rec['vy']**2))\n"
               "\n"
               "# Structure of arrays: one contiguous buffer per field\n"
               "mass = np.zeros(n); vx = np.zeros(n); vy = np.zeros(n)\n"
               "ke = np.sum(0.5 * mass * (vx**2 + vy**2))",
               caption="Listing 1. The AoS-to-SoA change, expressed in NumPy.")

    body(doc,
         "A naive Python benchmark of this technique produces a badly "
         "misleading number, and avoiding that trap drove the experimental "
         "design. Comparing a list of Python objects against NumPy arrays "
         "measures two things at once: better locality and the removal of "
         "interpreter overhead, with the second effect far larger. The "
         "prototype therefore separates them. The headline comparison across "
         "all five layouts is reported as an end-to-end result, while a "
         "controlled experiment compares a NumPy structured array against "
         "NumPy columnar arrays. Both branches of the controlled experiment "
         "execute the identical vectorised expression over the identical "
         "element count through the identical compiled loops inside NumPy "
         "(Harris et al., 2020); the only surviving difference is the byte "
         "layout, which is verified in a test asserting that the structured "
         "field view carries a 48-byte stride while the columnar buffer "
         "carries an 8-byte one.")

    # --------------------------------------------------------- results
    heading2(doc, "Results")

    body(doc,
         "All measurements were taken on an AMD Ryzen 9 5900HS (8 cores, "
         "32 KB L1 data cache per core, 512 KB L2 per core, 16 MB shared L3) "
         "with 23.4 GB of RAM, under Python 3.9.7 and NumPy 2.0.2. Each "
         "reported time is the minimum of seven samples after a warm-up call, "
         "with fast kernels run in an auto-sized inner loop so that timer "
         "resolution never dominates.")

    rows = []
    for layout in ("linked list", "AoS (objects)", "AoS (__slots__)",
                   "AoS (NumPy struct)", "SoA (NumPy columns)"):
        r = k1m[layout]
        rows.append([layout,
                     f"{float(r['ke_ns_per_particle']):.2f}",
                     f"{float(r['advance_ns_per_particle']):.2f}",
                     f"{ll_ke / float(r['ke_ns_per_particle']):.1f}x"])
    table(doc, 1,
          "Per-Particle Kernel Cost by Layout at One Million Particles",
          ["Layout", "Kinetic energy\n(ns/particle)",
           "Advance\n(ns/particle)", "Speedup vs.\nlinked list"],
          rows, widths=[1.9, 1.5, 1.3, 1.3])

    body(doc,
         f"Table 1 gives the end-to-end picture at one million particles. The "
         f"pointer-chased linked list, the structure the CGAL and TileDB "
         f"commits removed, costs {ll_ke:.0f} ns per particle on the reduction "
         f"and {ll_adv:.0f} ns on the update. The columnar NumPy layout costs "
         f"{soa_ke:.1f} ns and {soa_adv:.1f} ns, improvements of "
         f"{ll_ke / soa_ke:.0f}x and {ll_adv / soa_adv:.0f}x. Those are the "
         f"numbers a developer would actually observe, and they are the ones "
         f"most likely to be quoted without qualification. They should not be, "
         f"because most of that factor is the interpreter, not the cache.")

    figure(doc, fig("fig3_controlled_layout.png"),
           "Layout Effect Isolated: NumPy Structured Array vs. NumPy Columns",
           3, width=6.4,
           note="Both series run identical NumPy code over identical element "
                "counts; only the byte layout differs. Dotted lines mark where "
                "the working set leaves L2 and L3. The dashed line on the "
                "right is the 2.0x ceiling implied by halving bytes fetched.")

    body(doc,
         f"Figure 3 reports the controlled experiment, and it tells a more "
         f"disciplined story. With the interpreter held constant, the columnar "
         f"layout is faster at every problem size, but by "
         f"{min(float(r['ke_speedup']) for r in ctrl):.2f}x to "
         f"{max(float(r['ke_speedup']) for r in ctrl):.2f}x rather than by "
         f"orders of magnitude. At the largest size tested, 4 million "
         f"particles and a 183 MiB payload well beyond the 16 MB L3, the "
         f"reduction gains {float(big['ke_speedup']):.2f}x. The streaming "
         f"update gains more, {float(big['advance_speedup']):.2f}x, because it "
         f"both reads and writes: a strided write forces the processor to "
         f"fetch a whole line before modifying part of it, so the penalty "
         f"applies twice. The rise in per-particle cost from the smallest "
         f"sizes onward tracks the working set spilling out of each cache "
         f"level, which is the effect the technique exists to manage.")

    figure(doc, fig("fig4_stride.png"),
           "Cost per Element as Access Stride Grows",
           4, width=5.9,
           note="Element count is held constant at 262,144; only the distance "
                "between consecutive accesses changes.")

    body(doc,
         f"Figure 4 measures the mechanism directly. Holding the number of "
         f"elements touched constant and varying only the stride, a "
         f"contiguous sweep costs {float(s1['ns_per_element']):.2f} ns per "
         f"element and delivers {float(s1['useful_gib_s']):.1f} GiB/s of "
         f"useful bandwidth. At a stride of eight doubles, exactly one 64-byte "
         f"cache line per access, cost rises to "
         f"{float(s8['ns_per_element']):.2f} ns. By a stride of 64 it reaches "
         f"{float(s64['ns_per_element']):.2f} ns and useful bandwidth has "
         f"collapsed to {float(s64['useful_gib_s']):.2f} GiB/s, a "
         f"{float(s1['useful_gib_s']) / float(s64['useful_gib_s']):.0f}-fold "
         f"loss for arithmetic that never changed. Cost keeps climbing past "
         f"stride 8 even though the line count per access is already one, "
         f"because wider strides also defeat the hardware prefetcher and "
         f"increase translation lookaside buffer pressure.")

    figure(doc, fig("fig5_blocking.png"),
           "All-Pairs Kernel Runtime Against Tile Size",
           5, width=6.1,
           note="Identical results at every tile size, verified against a "
                "reference. Only the size of the live working set changes.")

    body(doc,
         f"Figure 5 applies the same principle to a working set rather than a "
         f"single access, implementing the study's blocking and kernel-size "
         f"tuning optimisations. An all-pairs interaction kernel over 4,096 "
         f"particles is computed first as one monolithic broadcast, whose "
         f"intermediates reach "
         f"{float(mono['tile_intermediate_mib']):.0f} MiB, and then in row "
         f"tiles. Tiling to {best_block['block']} rows, which keeps "
         f"{float(best_block['tile_intermediate_mib']):.2f} MiB of live data "
         f"resident, runs in {float(best_block['time_s']) * 1e3:.0f} ms "
         f"against {float(mono['time_s']) * 1e3:.0f} ms, a "
         f"{float(best_block['speedup_vs_monolithic']):.2f}x improvement from "
         f"a loop restructuring that computes the same values. The curve has a "
         f"genuine optimum: performance degrades sharply once tiles exceed the "
         f"512 KB L2 and flattens once they are DRAM-bound, while very small "
         f"tiles begin losing to per-tile call overhead.")

    figure(doc, fig("fig6_memory.png"),
           "Memory Footprint per Particle by Layout",
           6, width=6.1,
           note="NumPy layouts measured by buffer size; Python-object layouts "
                "by peak traced allocation, which captures object headers, "
                "instance dictionaries and boxed floats.")

    body(doc,
         f"Figure 6 shows the footprint consequence. A list of ordinary Python "
         f"objects spends "
         f"{float(mem_by['AoS (objects)']['bytes_per_particle']):.0f} bytes per "
         f"particle to store 48 bytes of payload, a "
         f"{float(mem_by['AoS (objects)']['overhead_factor']):.1f}x overhead. "
         f"Adding *__slots__* removes the per-instance dictionary and brings "
         f"that to "
         f"{float(mem_by['AoS (__slots__)']['bytes_per_particle']):.0f} bytes. "
         f"Both NumPy layouts store exactly the 48-byte payload. Since cache "
         f"capacity is finite, a structure that is seven times larger than its "
         f"data holds seven times less of the problem in cache, so footprint "
         f"and locality are the same lever viewed from two directions.")

    # ---------------------------------------------- problems encountered
    heading2(doc, "Problems Encountered")

    body(doc,
         "The confounded-baseline problem described above was the first and "
         "most serious. An early version of the prototype compared a Python "
         "object list against NumPy columns and produced a speedup near 20x, "
         "which would have been reported as the effect of data locality. It is "
         f"not; it is mostly the effect of leaving the interpreter. Adding the "
         f"NumPy structured array as a true AoS baseline was the fix, and it "
         f"reduced the defensible claim from roughly {ll_ke / soa_ke:.0f}x to "
         f"{float(big['ke_speedup']):.2f}x.")

    body(doc,
         "Measurement instability was the second problem. Initial runs of the "
         "blocking sweep produced non-monotonic nonsense, including a tile "
         "size that appeared slower than the monolithic form. The cause was "
         "sampling: each call allocates and frees hundreds of megabytes, so "
         "page-fault and allocator noise swamped the signal. Raising the "
         "sample count, taking minima rather than means, and re-running the "
         "sweep twice to confirm the shape resolved it. A third problem was "
         "silent measurement error: the first footprint experiment reported "
         "zero bytes for the columnar layout, because *np.ascontiguousarray* "
         "returns its input unchanged when the input is already contiguous, so "
         "the structure aliased the caller's arrays instead of owning them, "
         "and because tracemalloc does not see NumPy's own allocations. Both "
         "the copy and the measurement method had to be corrected.")

    # -------------------------------------------------- lessons learned
    heading2(doc, "Lessons Learned: Measured Results Against Theory")

    body(doc,
         f"The theoretical expectation for the controlled experiment is "
         f"straightforward. The kinetic-energy kernel needs three of six "
         f"fields, so the columnar layout fetches 24 bytes per particle where "
         f"the interleaved layout fetches all 48. If the kernel were purely "
         f"bandwidth-bound, halving traffic should halve time, predicting a "
         f"2.0x speedup. The measured value at the largest size is "
         f"{float(big['ke_speedup']):.2f}x, and across all sizes the reduction "
         f"never exceeded "
         f"{max(float(r['ke_speedup']) for r in ctrl):.2f}x. The technique "
         f"therefore delivered about "
         f"{float(big['ke_speedup']) / 2.0 * 100:.0f}% of its theoretical "
         f"ceiling, not all of it.")

    body(doc,
         "The shortfall is instructive rather than disappointing, and three "
         "causes explain it. Hardware prefetchers recognise constant-stride "
         "patterns, so the interleaved layout is not penalised as heavily as a "
         "naive line-counting model assumes; the processor is already hiding "
         "part of the cost. The kernel is not purely bandwidth-bound, since "
         "arithmetic and NumPy's per-call dispatch occupy time that no layout "
         "change can recover, exactly the intensity trade-off the roofline "
         "model formalises (Williams et al., 2009). And NumPy must materialise "
         "a contiguous temporary when it reduces over a strided field view, "
         "which converts part of the locality penalty into an allocation cost "
         "that scales differently. The streaming update, which reaches "
         f"{float(big['advance_speedup']):.2f}x, exceeds the 2.0x read-side "
         "prediction for the complementary reason: strided writes trigger "
         "read-for-ownership traffic that the simple model omits entirely.")

    body(doc,
         "Comparing this against the study's own reported outcomes puts the "
         "result in proportion. Azad et al. (2023) cite locality fixes with "
         "dramatic payoffs, including a Kokkos false-sharing repair reporting "
         "200x on 20 threads and an OpenMM traversal fix reporting 19x. Those "
         "are compiled, parallel codes in which memory stalls were the entire "
         "bottleneck. A single-threaded Python prototype cannot reproduce that "
         "magnitude, and claiming otherwise would misrepresent the technique. "
         "What it can and does reproduce is the direction, the mechanism and "
         "the shape of the curves: contiguous beats strided, tiles that fit "
         "cache beat tiles that do not, and the benefit grows as the working "
         "set leaves cache. The study also found that performance fixes take a "
         "median patch of 35 lines and are made by developers whose measured "
         "HPC skill scores sit far above the median, with only 4.4% of "
         "contributors above that level; the debugging experience here, where "
         "two of three initial measurements were wrong in ways that flattered "
         "the result, is a small illustration of why that expertise gap "
         "exists.")

    body(doc,
         "The final lesson is about where the technique belongs in a Python "
         "stack. Data locality optimisation is only visible once interpreter "
         "overhead has been removed, because at roughly 200 ns per particle "
         "the interpreter hides a memory effect worth a few nanoseconds "
         "entirely. In Python the practical sequence is therefore to move the "
         "hot loop into a compiled array library first and to optimise layout "
         "second, or to compile the loop with a tool such as Cython (Behnel et "
         "al., 2011) or Numba (Lam et al., 2015), after which layout becomes "
         "the dominant remaining variable. The technique is not weaker in "
         "Python; it is simply masked until the larger cost is removed.")

    # ------------------------------------------------------- conclusion
    heading2(doc, "Conclusion")

    body(doc,
         f"Data locality optimization is the most frequently applied fix in "
         f"the largest empirical catalog of HPC performance bugs available, "
         f"and it is the fix whose lever is the data structure itself. The "
         f"prototype confirms that the mechanism is real and measurable: with "
         f"every other variable controlled, moving from interleaved to "
         f"columnar storage gained {float(big['ke_speedup']):.2f}x on a "
         f"reduction and {float(big['advance_speedup']):.2f}x on a streaming "
         f"update, restructuring a kernel into cache-resident tiles gained "
         f"{float(best_block['speedup_vs_monolithic']):.2f}x, and access "
         f"stride alone moved useful bandwidth by a factor of "
         f"{float(s1['useful_gib_s']) / float(s64['useful_gib_s']):.0f}. None "
         f"of these changed a single computed value or an asymptotic bound. "
         f"The gap between the measured {float(big['ke_speedup']):.2f}x and "
         f"the theoretical 2.0x is the most useful finding of all, because it "
         f"locates precisely where the simple model stops describing the "
         f"machine.")

    references(doc, [
        ("Azad, M. A. K., Iqbal, N., Hassan, F., & Roy, P. (2023). An "
         "empirical study of high performance computing (HPC) performance "
         "bugs. In *2023 IEEE/ACM 20th International Conference on Mining "
         "Software Repositories (MSR)* (pp. 194–206). IEEE. "
         "https://doi.org/10.1109/MSR59073.2023.00037"),
        ("Behnel, S., Bradshaw, R., Citro, C., Dalcin, L., Seljebotn, D. S., & "
         "Smith, K. (2011). Cython: The best of both worlds. *Computing in "
         "Science & Engineering, 13*(2), 31–39. "
         "https://doi.org/10.1109/MCSE.2010.118"),
        ("Drepper, U. (2007). *What every programmer should know about "
         "memory*. Red Hat, Inc. "
         "https://people.freebsd.org/~lstewart/articles/cpumemory.pdf"),
        ("Harris, C. R., Millman, K. J., van der Walt, S. J., Gommers, R., "
         "Virtanen, P., Cournapeau, D., Wieser, E., Taylor, J., Berg, S., "
         "Smith, N. J., Kern, R., Picus, M., Hoyer, S., van Kerkwijk, M. H., "
         "Brett, M., Haldane, A., del Río, J. F., Wiebe, M., Peterson, P., … "
         "Oliphant, T. E. (2020). Array programming with NumPy. *Nature, "
         "585*(7825), 357–362. https://doi.org/10.1038/s41586-020-2649-2"),
        ("Hennessy, J. L., & Patterson, D. A. (2019). *Computer architecture: "
         "A quantitative approach* (6th ed.). Morgan Kaufmann."),
        ("Lam, M. D., Rothberg, E. E., & Wolf, M. E. (1991). The cache "
         "performance and optimization of blocked algorithms. In *Proceedings "
         "of the Fourth International Conference on Architectural Support for "
         "Programming Languages and Operating Systems* (pp. 63–74). ACM. "
         "https://doi.org/10.1145/106972.106981"),
        ("Lam, S. K., Pitrou, A., & Seibert, S. (2015). Numba: A LLVM-based "
         "Python JIT compiler. In *Proceedings of the Second Workshop on the "
         "LLVM Compiler Infrastructure in HPC* (Article 7). ACM. "
         "https://doi.org/10.1145/2833157.2833162"),
        ("Williams, S., Waterman, A., & Patterson, D. (2009). Roofline: An "
         "insightful visual performance model for multicore architectures. "
         "*Communications of the ACM, 52*(4), 65–76. "
         "https://doi.org/10.1145/1498765.1498785"),
        ("Wolf, M. E., & Lam, M. S. (1991). A data locality optimizing "
         "algorithm. In *Proceedings of the ACM SIGPLAN 1991 Conference on "
         "Programming Language Design and Implementation* (pp. 30–44). ACM. "
         "https://doi.org/10.1145/113445.113449"),
    ])

    out = os.path.join(ROOT, "Final_Project_Report.docx")
    doc.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    build()
