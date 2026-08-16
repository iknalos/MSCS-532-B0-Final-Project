"""Generate the source-code documentation Word document.

    python tools/make_code_doc.py

Contains the GitHub link, the run instructions, the environment, annotated
screenshots of the implementation, and the complete source of every module in
src/, read from disk so the listing always matches the repository.
"""

import csv
import os
import sys

from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_LINE_SPACING
from docx.shared import Inches, Pt

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import apa
from apa import body, heading1, heading2, new_document, table, title_page

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
SHOTS = os.path.join(ROOT, "screenshots")
RESULTS = os.path.join(ROOT, "results")

TITLE = ("Source Code Documentation: Data Locality Optimization Prototype")
AUTHOR = "Rahul Solanki"
AFFILIATION = ("School of Computer and Information Sciences, University of "
               "the Cumberlands")
COURSE = "MSCS-532-B01: Algorithms and Data Structures"
INSTRUCTOR = "Dr. Michael Solomon"
DATE = "August 8, 2026"
REPO = "https://github.com/iknalos/MSCS-532-B0-Final-Project"

MODULES = [
    ("src/particle_layouts.py",
     "Defines the five memory layouts and the two kernels that walk them. "
     "Every layout stores identical data and every kernel returns an "
     "identical result, which the built-in tests assert before any timing is "
     "taken. The two NumPy layouts are the important pair: the structured "
     "array is a genuine array-of-structures with a 48-byte field stride, and "
     "the columnar class is a structure-of-arrays with contiguous 8-byte "
     "strides, so comparing them isolates memory layout from interpreter "
     "overhead."),
    ("src/bench_layout.py",
     "Experiments 1 to 3. Experiment 1 times all five layouts end to end. "
     "Experiment 2 is the controlled comparison that holds the interpreter "
     "constant. Experiment 3 measures memory footprint, using NumPy buffer "
     "sizes for the array layouts and traced peak allocation for the "
     "object layouts, because no single tool measures both correctly."),
    ("src/bench_blocking.py",
     "Experiments 4 and 5. Experiment 4 sweeps the access stride with the "
     "element count held constant, exposing the 64-byte cache line directly. "
     "Experiment 5 restructures an all-pairs kernel into row tiles and sweeps "
     "the tile size, implementing the blocking and kernel-size tuning "
     "optimisations from the study."),
    ("src/run_all.py",
     "Convenience runner that executes the tests and all five experiments in "
     "order and regenerates every CSV in results/."),
]

SCREENSHOTS = [
    ("shot1_layouts.png",
     "The two NumPy layouts, with the equivalence and layout-property tests "
     "confirming that all five structures compute the same physics and that "
     "the strides are what the experiment assumes (48 bytes interleaved "
     "versus 8 bytes contiguous)."),
    ("shot2_controlled.png",
     "The controlled experiment and its output. Both branches run the same "
     "NumPy expression over the same element count, so the speedup column is "
     "attributable to memory layout alone."),
    ("shot3_blocking.png",
     "The tiled all-pairs kernel and the tile-size sweep. Runtime falls by "
     "roughly three times when the tile's live intermediates are small enough "
     "to stay cache-resident, with identical numerical results at every tile "
     "size."),
    ("shot4_memory.png",
     "The memory-footprint experiment and its output, showing the seven-fold "
     "overhead of a Python object per particle against the exact 48-byte "
     "payload of the NumPy layouts."),
]


def code_listing(doc, path, numbered=True):
    """Insert a file verbatim in a small monospace font with line numbers."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().rstrip("\n").split("\n")
    width = len(str(len(lines)))
    for i, line in enumerate(lines, 1):
        p = doc.add_paragraph()
        pf = p.paragraph_format
        pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
        pf.space_after = Pt(0)
        pf.space_before = Pt(0)
        pf.left_indent = Inches(0.25)
        text = f"{str(i).rjust(width)}  {line}" if numbered else line
        apa._set_font(p.add_run(text if text.strip() else " "),
                      size=7.5, name=apa.CODE_FONT)
    doc.add_paragraph()


def picture(doc, name, caption, number, width=6.1):
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf.space_after = Pt(6)
    p.add_run().add_picture(os.path.join(SHOTS, name), width=Inches(width))

    p = doc.add_paragraph()
    pf = p.paragraph_format
    pf.line_spacing_rule = WD_LINE_SPACING.SINGLE
    pf.space_after = Pt(12)
    apa._set_font(p.add_run(f"Screenshot {number}. "), size=10, bold=True)
    apa._set_font(p.add_run(caption), size=10, italic=True)


def load(name):
    with open(os.path.join(RESULTS, name)) as f:
        return list(csv.DictReader(f))


def build():
    doc = new_document()
    title_page(doc, TITLE, AUTHOR, AFFILIATION, COURSE, INSTRUCTOR, DATE)
    heading1(doc, TITLE)

    heading2(doc, "Repository")
    body(doc,
         "The complete implementation, the raw measurement CSVs, the figure "
         "and report generators, and this document's screenshots are all "
         "available at:")
    p = doc.add_paragraph()
    p.alignment = WD_ALIGN_PARAGRAPH.CENTER
    apa._set_font(p.add_run(REPO), size=12, bold=True)
    doc.add_paragraph()

    heading2(doc, "Environment and How to Run")
    body(doc,
         "All measurements in the project report were produced on an AMD "
         "Ryzen 9 5900HS (8 cores, 32 KB L1 data cache per core, 512 KB L2 "
         "per core, 16 MB shared L3) with 23.4 GB of RAM, running Python "
         "3.9.7 and NumPy 2.0.2 on Windows 11. NumPy is the only runtime "
         "dependency of the prototype; Matplotlib, python-docx, python-pptx "
         "and Pygments are needed only to regenerate the figures and "
         "documents.")

    rows = [
        ["python src/particle_layouts.py",
         "Correctness and layout-property tests"],
        ["python src/bench_layout.py",
         "Experiments 1-3 (layouts, controlled comparison, memory)"],
        ["python src/bench_blocking.py",
         "Experiments 4-5 (cache line stride, blocking)"],
        ["python src/run_all.py", "Everything above, in order"],
        ["python tools/make_figures.py", "Rebuild report figures from CSVs"],
    ]
    table(doc, 1, "Commands", ["Command", "What it does"], rows,
          widths=[2.9, 3.3])

    heading2(doc, "Implementation Screenshots")
    body(doc,
         "The code in each screenshot is reproduced verbatim from the files "
         "listed later in this document, and each output panel is the "
         "unedited standard output of the command that produced it.")
    for i, (name, caption) in enumerate(SCREENSHOTS, 1):
        picture(doc, name, caption, i)

    heading2(doc, "Summary of Measured Results")
    ctrl = load("controlled_layout.csv")
    big = max(ctrl, key=lambda r: int(r["n"]))
    blk = load("blocking.csv")
    best = min(blk, key=lambda r: float(r["time_s"]))
    mono = max(blk, key=lambda r: int(r["block"]))
    stride = load("stride_sweep.csv")
    s1 = stride[0]
    s64 = stride[-1]
    mem = {r["layout"]: r for r in load("memory_footprint.csv")}

    rows = [
        ["Layout, read-only reduction (4M particles)",
         f"{float(big['ke_speedup']):.2f}x",
         "AoS to SoA, interpreter held constant"],
        ["Layout, streaming update (4M particles)",
         f"{float(big['advance_speedup']):.2f}x",
         "Strided writes cost more than strided reads"],
        ["Cache blocking (all-pairs, N = 4,096)",
         f"{float(best['speedup_vs_monolithic']):.2f}x",
         f"Tile of {best['block']} rows vs. monolithic"],
        ["Useful bandwidth, stride 1 vs. 64",
         f"{float(s1['useful_gib_s']) / float(s64['useful_gib_s']):.0f}x",
         f"{float(s1['useful_gib_s']):.1f} down to "
         f"{float(s64['useful_gib_s']):.2f} GiB/s"],
        ["Memory footprint, objects vs. NumPy",
         f"{float(mem['AoS (objects)']['overhead_factor']):.1f}x",
         "346 bytes vs. 48 bytes per particle"],
    ]
    table(doc, 2, "Headline Measurements",
          ["Measurement", "Result", "Note"], rows,
          widths=[2.5, 0.9, 2.7])

    body(doc,
         f"The end-to-end comparison against a pointer-chased linked list is "
         f"far larger, roughly twentyfold, but most of that factor is the "
         f"removal of Python interpreter overhead rather than improved "
         f"locality. The controlled figures above are the defensible measure "
         f"of the optimisation itself, and the project report analyses the "
         f"difference between them and the theoretical 2.0x ceiling.")

    heading2(doc, "Complete Source Code")
    for rel, description in MODULES:
        p = doc.add_paragraph()
        apa._double_space(p)
        apa._set_font(p.add_run(rel), bold=True, name=apa.CODE_FONT, size=11)
        body(doc, description)
        code_listing(doc, os.path.join(ROOT, rel.replace("/", os.sep)))

    body(doc,
         "The repository additionally contains tools/make_figures.py, "
         "tools/make_report.py, tools/make_code_doc.py, "
         "tools/make_screenshots.py, tools/make_slides.py and tools/apa.py, "
         "which regenerate the figures and documents from the measured CSVs. "
         "They are omitted here because they are reporting utilities rather "
         "than part of the optimisation prototype.")

    out = os.path.join(ROOT, "Source_Code_Documentation.docx")
    doc.save(out)
    print(f"Wrote {out}")


if __name__ == "__main__":
    build()
