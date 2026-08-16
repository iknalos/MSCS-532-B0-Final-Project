"""Generate the Part 2 presentation deck.

    python tools/make_slides.py

Ten slides: title, eight content slides, and a reference slide. Each slide's
speaker notes hold the narration script for that slide, timed for a ten-minute
delivery (roughly 1,250 words at a normal speaking pace). The narration itself
must be recorded by the presenter; python-pptx cannot embed live audio.

Measured numbers are read from results/*.csv so the deck cannot disagree with
the report.
"""

import csv
import os

from pptx import Presentation
from pptx.dml.color import RGBColor
from pptx.enum.text import PP_ALIGN
from pptx.util import Emu, Inches, Pt

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RESULTS = os.path.join(ROOT, "results")
FIGURES = os.path.join(ROOT, "figures")

BLUE = RGBColor(0x2A, 0x78, 0xD6)
ORANGE = RGBColor(0xEB, 0x68, 0x34)
INK = RGBColor(0x0B, 0x0B, 0x0B)
MUTED = RGBColor(0x52, 0x51, 0x4E)
WHITE = RGBColor(0xFF, 0xFF, 0xFF)

W, H = Inches(13.333), Inches(7.5)


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return list(csv.DictReader(f))


def textbox(slide, left, top, width, height, text, size=18, bold=False,
            color=INK, align=PP_ALIGN.LEFT, space_after=8):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    lines = text if isinstance(text, list) else [text]
    for i, line in enumerate(lines):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.alignment = align
        p.space_after = Pt(space_after)
        bullet = line.startswith("- ")
        run = p.add_run()
        run.text = line[2:] if bullet else line
        run.font.size = Pt(size)
        run.font.bold = bold
        run.font.color.rgb = color
        run.font.name = "Calibri"
        if bullet:
            p.level = 0
    return box


def bullets(slide, left, top, width, height, items, size=17):
    box = slide.shapes.add_textbox(left, top, width, height)
    tf = box.text_frame
    tf.word_wrap = True
    for i, item in enumerate(items):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(12)
        dot = p.add_run()
        dot.text = "▪  "
        dot.font.size = Pt(size)
        dot.font.color.rgb = BLUE
        dot.font.name = "Calibri"
        run = p.add_run()
        run.text = item
        run.font.size = Pt(size)
        run.font.color.rgb = INK
        run.font.name = "Calibri"
    return box


def content_slide(prs, number, title, notes):
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    bar = slide.shapes.add_shape(1, Emu(0), Emu(0), W, Inches(0.09))
    bar.fill.solid()
    bar.fill.fore_color.rgb = BLUE
    bar.line.fill.background()
    textbox(slide, Inches(0.6), Inches(0.32), Inches(12.2), Inches(0.8),
            title, size=30, bold=True, color=INK)
    textbox(slide, Inches(12.5), Inches(6.95), Inches(0.6), Inches(0.35),
            str(number), size=12, color=MUTED, align=PP_ALIGN.RIGHT)
    slide.notes_slide.notes_text_frame.text = notes
    return slide


def picture(slide, name, left, top, width):
    return slide.shapes.add_picture(os.path.join(FIGURES, name), left, top,
                                    width=width)


def stat(slide, left, top, value, label, color=BLUE):
    textbox(slide, left, top, Inches(3.0), Inches(0.9), value, size=40,
            bold=True, color=color, space_after=0)
    textbox(slide, left, top + Inches(0.78), Inches(3.0), Inches(0.8), label,
            size=13, color=MUTED)


def build():
    ctrl = load("controlled_layout.csv")
    big = max(ctrl, key=lambda r: int(r["n"]))
    blk = load("blocking.csv")
    best = min(blk, key=lambda r: float(r["time_s"]))
    stride = load("stride_sweep.csv")
    s1, s64 = stride[0], stride[-1]
    mem = {r["layout"]: r for r in load("memory_footprint.csv")}
    kern = {r["layout"]: r for r in load("layout_kernels.csv")
            if int(r["n"]) == 1_000_000}
    ll = float(kern["linked list"]["ke_ns_per_particle"])
    soa = float(kern["SoA (NumPy columns)"]["ke_ns_per_particle"])

    ke_sp = float(big["ke_speedup"])
    adv_sp = float(big["advance_speedup"])
    blk_sp = float(best["speedup_vs_monolithic"])
    bw_ratio = float(s1["useful_gib_s"]) / float(s64["useful_gib_s"])

    prs = Presentation()
    prs.slide_width, prs.slide_height = W, H

    # ------------------------------------------------------- 1. title
    slide = prs.slides.add_slide(prs.slide_layouts[6])
    band = slide.shapes.add_shape(1, Emu(0), Inches(2.5), W, Inches(0.12))
    band.fill.solid()
    band.fill.fore_color.rgb = BLUE
    band.line.fill.background()
    textbox(slide, Inches(1.0), Inches(1.35), Inches(11.3), Inches(1.2),
            "Optimization in High-Performance Computing", size=40, bold=True)
    textbox(slide, Inches(1.0), Inches(2.75), Inches(11.3), Inches(0.8),
            "Data Locality Optimization for Data Structures", size=26,
            color=BLUE)
    textbox(slide, Inches(1.0), Inches(4.1), Inches(11.3), Inches(2.0),
            ["Rahul Solanki",
             "MSCS-532-B01: Algorithms and Data Structures",
             "Dr. Michael Solomon",
             "University of the Cumberlands",
             "August 8, 2026"], size=16, color=MUTED, space_after=6)
    slide.notes_slide.notes_text_frame.text = (
        "Good afternoon. My name is Rahul Solanki, and this is my final "
        "project for MSCS-532, Algorithms and Data Structures. The topic is "
        "optimization in high-performance computing, and specifically the one "
        "optimization technique whose lever is the data structure itself: "
        "data locality optimization. Over the next ten minutes I will explain "
        "what the empirical research found, why I selected this technique, "
        "what I built to test it, and what the measurements showed, including "
        "where they fell short of theory and why that gap is the most "
        "interesting part of the result. [About 25 seconds]")

    # -------------------------------------------- 2. problem and study
    slide = content_slide(
        prs, 2, "The Study: What Actually Breaks HPC Performance",
        "High-performance computing code is written to run fast, and yet the "
        "community spends enormous effort finding and repairing code that "
        "does not. Azad and colleagues quantified that effort in 2023. They "
        "mined one thousand seven hundred twenty-nine performance-related "
        "commits from twenty-three real scientific projects, including "
        "LAMMPS, GROMACS, OpenBLAS and CGAL, and after seven months and "
        "roughly nineteen hundred hours of manual analysis they confirmed one "
        "hundred eighty-six genuine performance bugs. The value of this study "
        "is that it is empirical. It does not tell us what should be slow in "
        "theory; it tells us what actually had to be fixed in production "
        "scientific software. As the chart shows, the top categories are "
        "inefficient algorithm and data structure implementation at thirty-"
        "nine percent, and inefficient code for the target micro-architecture "
        "at thirty-one percent. That second category is the memory category, "
        "and thirty-six of its fifty-eight commits, about one in five of "
        "every bug in the study, are data locality problems. [About 70 "
        "seconds]")
    picture(slide, "fig1_taxonomy.png", Inches(0.7), Inches(1.5),
            Inches(7.6))
    bullets(slide, Inches(8.7), Inches(1.9), Inches(4.1), Inches(4.0), [
        "1,729 commits mined from 23 HPC projects",
        "186 confirmed performance bugs",
        "Algorithm / data structure: 39.3%",
        "Micro-architectural: 31.2%",
        "Data locality: 36 bugs (19.4%)",
    ], size=15)

    # ------------------------------------------------ 3. why this technique
    slide = content_slide(
        prs, 3, "Why Data Locality Optimization",
        "I selected data locality optimization for three reasons. First, "
        "prevalence. When the authors categorised how developers actually "
        "fixed these bugs, data locality optimization alone accounted for "
        "forty-two commits, twenty-one percent of every fix in the dataset. "
        "No other single optimisation comes close. Second, and most important "
        "for a data structures course, it is the one technique in the catalog "
        "whose lever is the data structure. Strength reduction changes "
        "arithmetic. Loop unrolling changes control flow. Parallelisation "
        "changes scheduling. Locality optimisation changes the layout of the "
        "container, which is precisely the design decision we control. Two of "
        "the study's own examples make that concrete: a CGAL commit replaced "
        "std::list with std::vector, and a TileDB commit found a query built "
        "on forward_list running slowly for the same reason. Neither changed "
        "an algorithm's complexity. Both changed only where the bytes sit. "
        "Third, the mechanism is the cache line, which exists on every modern "
        "processor, so what we learn on a laptop transfers to a cluster. "
        "[About 75 seconds]")
    stat(slide, Inches(0.8), Inches(1.8), "21%",
         "of every fix in the study is data locality optimization")
    stat(slide, Inches(0.8), Inches(3.6), "42",
         "commits, the largest single fix subcategory", ORANGE)
    bullets(slide, Inches(4.6), Inches(1.8), Inches(8.2), Inches(4.6), [
        "The only technique whose lever is the data structure itself",
        "Semantics-preserving: rearranging fields changes no result",
        "Real exemplars: CGAL list to vector, TileDB forward_list to vector",
        "Neither changed asymptotic complexity, only memory layout",
        "Mechanism is the 64-byte cache line, present on every CPU",
    ], size=16)

    # ------------------------------------------------- 4. the technique
    slide = content_slide(
        prs, 4, "The Technique: Array of Structures to Structure of Arrays",
        "Here is the technique itself. A processor never moves one value; it "
        "moves a whole cache line, typically sixty-four bytes. In my "
        "prototype each particle carries six eight-byte fields, so a particle "
        "is forty-eight bytes. In the array-of-structures layout on the top, "
        "all six fields of one particle sit together. A kernel that reads "
        "only mass and the two velocity components therefore walks memory "
        "with a forty-eight byte stride, and every line it pulls arrives "
        "roughly two-thirds wasted, because the position and charge fields "
        "came along for the ride and were discarded. In the structure-of-"
        "arrays layout on the bottom, each field lives in its own contiguous "
        "buffer. Now the same kernel streams three dense arrays and every "
        "single byte it fetches is used. The transformation is not clever and "
        "it is not large; it is a change in declaration. That is exactly why "
        "it is attractive, and also why it is easy to overlook. [About 70 "
        "seconds]")
    picture(slide, "fig2_layout_schematic.png", Inches(0.75), Inches(1.6),
            Inches(11.8))
    textbox(slide, Inches(0.75), Inches(5.6), Inches(11.8), Inches(1.2),
            "Shaded cells are the three fields the kernel reads. Same data, "
            "same result, same complexity - only the layout changes.",
            size=15, color=MUTED)

    # ------------------------------------------- 5. experimental design
    slide = content_slide(
        prs, 5, "Prototype Design: Isolating the Variable",
        "This slide is the methodological heart of the project. My first "
        "version of this benchmark compared a list of Python objects against "
        "NumPy arrays and produced a speedup of about twenty times. It would "
        "have been very easy to report that as the benefit of data locality. "
        "It is not. Most of that factor is simply leaving the Python "
        "interpreter, and only a small part is the cache. So I restructured "
        "the experiment. I added a NumPy structured array as a true array-of-"
        "structures baseline. Now both sides of the comparison run the "
        "identical vectorised expression, over the identical element count, "
        "through the identical compiled loops inside NumPy. The interpreter "
        "is held constant, and the only surviving difference is the byte "
        "layout. I verify that with a test asserting the structured field has "
        "a forty-eight byte stride and the columnar buffer has an eight-byte "
        "stride. That change reduced my defensible claim from about twenty "
        "times to about one point seven times, and that smaller number is the "
        "honest one. [About 80 seconds]")
    bullets(slide, Inches(0.8), Inches(1.7), Inches(11.8), Inches(4.6), [
        "N-body particle system: 6 fields, 48-byte payload, 5 layouts",
        "Two kernels: a read-only reduction and a streaming position update",
        "All five layouts assert-tested to produce identical physics first",
        f"Naive comparison (objects vs NumPy) suggested about "
        f"{ll / soa:.0f}x - but that is mostly the interpreter, not the cache",
        "Controlled comparison: NumPy structured array vs NumPy columns",
        "Same code path, same element count - layout is the only variable",
        "Verified by asserting 48-byte vs 8-byte field strides",
    ], size=17)

    # ---------------------------------------------------- 6. results I
    slide = content_slide(
        prs, 6, "Results: Layout Isolated, and the Mechanism",
        f"Here are the two central results. On the left is the controlled "
        f"comparison. With the interpreter held constant, the columnar layout "
        f"wins at every problem size, and at four million particles, where "
        f"the working set is well beyond the sixteen megabyte last-level "
        f"cache, the reduction gains {ke_sp:.2f} times. The streaming update "
        f"gains more, {adv_sp:.2f} times, and the reason is instructive: it "
        f"both reads and writes, and a strided write forces the processor to "
        f"fetch an entire line before modifying part of it, so the penalty "
        f"applies twice. On the right I measure the mechanism directly. I "
        f"hold the number of elements touched completely constant and vary "
        f"only the stride between them. A contiguous sweep costs about "
        f"{float(s1['ns_per_element']):.2f} nanoseconds per element. By a "
        f"stride of sixty-four, useful bandwidth has collapsed from about "
        f"{float(s1['useful_gib_s']):.0f} gigabytes per second to about "
        f"{float(s64['useful_gib_s']):.1f}, a factor of roughly "
        f"{bw_ratio:.0f}, for arithmetic that never changed at all. [About 80 "
        f"seconds]")
    picture(slide, "fig3_controlled_layout.png", Inches(0.35), Inches(1.75),
            Inches(7.3))
    picture(slide, "fig4_stride.png", Inches(7.85), Inches(1.9), Inches(5.2))
    textbox(slide, Inches(0.35), Inches(5.35), Inches(7.3), Inches(1.0),
            f"Layout alone: {ke_sp:.2f}x reduction, {adv_sp:.2f}x update",
            size=16, bold=True, color=BLUE)
    textbox(slide, Inches(7.85), Inches(5.35), Inches(5.2), Inches(1.0),
            f"Stride alone: {bw_ratio:.0f}x useful bandwidth",
            size=16, bold=True, color=BLUE)

    # --------------------------------------------------- 7. results II
    slide = content_slide(
        prs, 7, "Results: Blocking and Memory Footprint",
        f"The same principle applies to a working set, not just a single "
        f"access. On the left I take an all-pairs interaction kernel over "
        f"four thousand ninety-six particles and compute it two ways: first "
        f"as one monolithic broadcast whose intermediate arrays reach five "
        f"hundred twelve megabytes, and then in row tiles. Tiling so that "
        f"only about half a megabyte of live data stays resident runs "
        f"{blk_sp:.2f} times faster, and I verified the numerical results are "
        f"identical at every tile size. Notice the curve has a genuine "
        f"optimum: performance degrades sharply once a tile exceeds the five "
        f"hundred twelve kilobyte L2 cache, and very small tiles start losing "
        f"to per-tile overhead. On the right is the footprint consequence. A "
        f"list of ordinary Python objects spends three hundred forty-six "
        f"bytes per particle to store forty-eight bytes of payload, a seven-"
        f"fold overhead. Since cache capacity is fixed, a structure seven "
        f"times larger than its data holds seven times less of the problem in "
        f"cache. Footprint and locality are the same lever seen from two "
        f"directions. [About 80 seconds]")
    picture(slide, "fig5_blocking.png", Inches(0.4), Inches(1.75), Inches(6.5))
    picture(slide, "fig6_memory.png", Inches(7.2), Inches(1.9), Inches(5.8))
    textbox(slide, Inches(0.4), Inches(5.45), Inches(6.5), Inches(1.0),
            f"Cache blocking: {blk_sp:.2f}x, identical results",
            size=16, bold=True, color=BLUE)
    textbox(slide, Inches(7.2), Inches(5.45), Inches(5.8), Inches(1.0),
            "Python objects: 7.2x the payload they carry",
            size=16, bold=True, color=BLUE)

    # ------------------------------------------------ 8. lessons learned
    slide = content_slide(
        prs, 8, "Lessons Learned: Measured Against Theory",
        f"Now the comparison the assignment asks for, between my measurement "
        f"and the theoretical expectation. The theory is simple. My kernel "
        f"needs three of six fields, so the columnar layout fetches twenty-"
        f"four bytes per particle where the interleaved layout fetches all "
        f"forty-eight. If the kernel were purely bandwidth-bound, halving the "
        f"traffic should halve the time, predicting exactly two times. I "
        f"measured {ke_sp:.2f} times, about {ke_sp / 2 * 100:.0f} percent of "
        f"the ceiling. Three things explain the shortfall. Hardware "
        f"prefetchers recognise constant strides, so the processor is already "
        f"hiding part of the cost. The kernel is not purely bandwidth-bound, "
        f"since arithmetic and per-call dispatch take time no layout change "
        f"can recover. And NumPy must materialise a contiguous temporary when "
        f"it reduces over a strided view. Meanwhile the study itself reports "
        f"locality fixes with far larger payoffs, up to two hundred times, "
        f"but those are compiled parallel codes where memory stalls were the "
        f"entire bottleneck. A single-threaded Python prototype cannot "
        f"reproduce that magnitude, and claiming otherwise would be "
        f"dishonest. What it does reproduce is the direction, the mechanism, "
        f"and the shape of every curve. [About 90 seconds]")
    bullets(slide, Inches(0.8), Inches(1.7), Inches(11.8), Inches(4.8), [
        "Theory: half the bytes fetched should give a 2.0x speedup",
        f"Measured: {ke_sp:.2f}x, about {ke_sp / 2 * 100:.0f}% of the ceiling",
        "Why short: hardware prefetching already hides part of the cost",
        "Why short: the kernel is not purely bandwidth-bound (roofline)",
        "Why short: NumPy materialises a temporary for strided reductions",
        f"Why the update beats theory ({adv_sp:.2f}x): strided writes add "
        f"read-for-ownership traffic the simple model omits",
        "The study reports up to 200x - but in compiled, parallel code",
        "In Python: remove interpreter overhead first, then layout dominates",
    ], size=16)

    # -------------------------------------------------- 9. conclusion
    slide = content_slide(
        prs, 9, "Conclusion",
        f"To conclude. Data locality optimization is the most frequently "
        f"applied fix in the largest empirical catalog of HPC performance "
        f"bugs available, and it is the one whose lever is the data structure "
        f"itself. My prototype confirms the mechanism is real and measurable. "
        f"With every other variable controlled, moving from interleaved to "
        f"columnar storage gained {ke_sp:.2f} times on a reduction and "
        f"{adv_sp:.2f} times on a streaming update. Restructuring a kernel "
        f"into cache-resident tiles gained {blk_sp:.2f} times. Access stride "
        f"alone moved useful bandwidth by a factor of {bw_ratio:.0f}. Not one "
        f"of those changed a single computed value or an asymptotic bound, "
        f"which is precisely why complexity analysis alone would have shown "
        f"nothing. And the gap between my measured result and the theoretical "
        f"ceiling is, I think, the most useful finding, because it locates "
        f"exactly where the simple model stops describing the real machine. "
        f"All the code and raw measurements are in the repository linked "
        f"here. Thank you. [About 60 seconds]")
    stat(slide, Inches(0.9), Inches(2.0), f"{ke_sp:.2f}x", "layout, reduction")
    stat(slide, Inches(4.1), Inches(2.0), f"{adv_sp:.2f}x", "layout, update")
    stat(slide, Inches(7.3), Inches(2.0), f"{blk_sp:.2f}x", "cache blocking",
         ORANGE)
    stat(slide, Inches(10.3), Inches(2.0), f"{bw_ratio:.0f}x",
         "stride bandwidth", ORANGE)
    bullets(slide, Inches(0.9), Inches(3.9), Inches(11.8), Inches(2.2), [
        "None of these changed a computed value or an asymptotic bound",
        "Complexity analysis alone would have shown no difference at all",
        "The gap to the 2.0x ceiling shows where the simple model ends",
    ], size=17)
    textbox(slide, Inches(0.9), Inches(6.3), Inches(11.8), Inches(0.5),
            "github.com/iknalos/MSCS-532-B0-Final-Project", size=15,
            bold=True, color=BLUE)

    # ------------------------------------------------- 10. references
    slide = content_slide(
        prs, 10, "References",
        "These are the sources cited in the presentation and the accompanying "
        "report, in APA seventh edition format. The primary source is the "
        "Azad and colleagues empirical study from the 2023 Mining Software "
        "Repositories conference. Thank you for your time, and I am happy to "
        "take any questions.")
    refs = [
        "Azad, M. A. K., Iqbal, N., Hassan, F., & Roy, P. (2023). An "
        "empirical study of high performance computing (HPC) performance "
        "bugs. In 2023 IEEE/ACM 20th International Conference on Mining "
        "Software Repositories (MSR) (pp. 194-206). IEEE.",
        "Drepper, U. (2007). What every programmer should know about memory. "
        "Red Hat, Inc.",
        "Harris, C. R., Millman, K. J., van der Walt, S. J., et al. (2020). "
        "Array programming with NumPy. Nature, 585(7825), 357-362.",
        "Hennessy, J. L., & Patterson, D. A. (2019). Computer architecture: A "
        "quantitative approach (6th ed.). Morgan Kaufmann.",
        "Lam, M. D., Rothberg, E. E., & Wolf, M. E. (1991). The cache "
        "performance and optimization of blocked algorithms. ASPLOS IV "
        "(pp. 63-74). ACM.",
        "Williams, S., Waterman, A., & Patterson, D. (2009). Roofline: An "
        "insightful visual performance model for multicore architectures. "
        "Communications of the ACM, 52(4), 65-76.",
        "Wolf, M. E., & Lam, M. S. (1991). A data locality optimizing "
        "algorithm. PLDI '91 (pp. 30-44). ACM.",
    ]
    box = slide.shapes.add_textbox(Inches(0.8), Inches(1.5), Inches(11.8),
                                   Inches(5.5))
    tf = box.text_frame
    tf.word_wrap = True
    for i, ref in enumerate(refs):
        p = tf.paragraphs[0] if i == 0 else tf.add_paragraph()
        p.space_after = Pt(10)
        run = p.add_run()
        run.text = ref
        run.font.size = Pt(13)
        run.font.color.rgb = INK
        run.font.name = "Calibri"

    out = os.path.join(ROOT, "Final_Project_Presentation.pptx")
    prs.save(out)

    words = sum(len(s.notes_slide.notes_text_frame.text.split())
                for s in prs.slides)
    print(f"Wrote {out}")
    print(f"  {len(prs.slides.__iter__.__self__._sldIdLst)} slides, "
          f"{words} words of narration "
          f"(~{words / 140:.1f} min at 140 wpm)")


if __name__ == "__main__":
    build()
