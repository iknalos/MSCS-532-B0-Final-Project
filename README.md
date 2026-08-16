# Optimization in High-Performance Computing: Data Locality Optimization

Final project for MSCS-532 (Algorithms and Data Structures). It examines the
empirical HPC performance-bug study of Azad et al. (2023), selects **data
locality optimization** as the technique to pursue, and tests it with a
measured prototype.

Data locality optimization is the study's single largest fix category: 42 of
its 186 confirmed bugs (21%) were repaired this way, and it is the one
technique in the catalog whose lever is the data structure itself. Two of the
study's own exemplars are plain container substitutions, CGAL-8855eb5
(`std::list` to `std::vector`) and TileDB-d51b082 (`std::forward_list` to a
contiguous container).

## Headline results

All measured on an AMD Ryzen 9 5900HS (32 KB L1d/core, 512 KB L2/core, 16 MB
L3), Python 3.9.7, NumPy 2.0.2. Minimum of seven samples after warm-up.

| Measurement | Result | What it isolates |
|---|---|---|
| AoS to SoA, read-only reduction (4M particles) | **1.69x** | layout only |
| AoS to SoA, streaming update (4M particles) | **3.21x** | layout only |
| Cache blocking, all-pairs kernel (N = 4,096) | **2.96x** | working-set size only |
| Useful bandwidth, stride 1 vs stride 64 | **10x** | cache-line granularity |
| Memory footprint, Python objects vs NumPy | **7.2x** | 346 B vs 48 B per particle |

None of these change a computed value or an asymptotic bound.

## The point of the experimental design

Comparing a list of Python objects against NumPy measures **two** things at
once: better locality *and* the removal of interpreter overhead. That naive
comparison suggests ~20x, and reporting it as the benefit of data locality
would be wrong.

So the central experiment compares a **NumPy structured array** (true
array-of-structures, 48-byte field stride) against **NumPy columnar arrays**
(structure-of-arrays, 8-byte stride). Both run the identical vectorised
expression over the identical element count through the identical compiled
loops. The interpreter is held constant, so the remaining difference is
layout. That drops the defensible claim from ~20x to 1.69x, and a test asserts
the two strides to prove the setup is what it claims.

The theoretical ceiling is 2.0x (the kernel needs 3 of 6 fields, so SoA fetches
half the bytes). Measuring 1.69x, about 84% of it, is the most informative
result in the project: it locates where the simple model stops describing the
machine.

## Layout

```
src/particle_layouts.py    five layouts + two kernels + equivalence tests
src/bench_layout.py        experiments 1-3 (layouts, controlled, memory)
src/bench_blocking.py      experiments 4-5 (stride sweep, cache blocking)
src/run_all.py             runs everything, regenerates every CSV
tools/make_figures.py      figures 1-6 from the CSVs
tools/make_report.py       the APA 7 project report
tools/make_code_doc.py     source-code documentation with screenshots
tools/make_slides.py       the presentation deck + narration notes
tools/make_screenshots.py  renders code/output screenshots
tools/apa.py               APA 7 helpers for python-docx
results/*.csv              raw measurements
figures/*.png              generated figures
```

## Running it

Only NumPy is needed for the prototype. Matplotlib, python-docx, python-pptx
and Pygments are needed only to regenerate the documents.

```bash
python src/particle_layouts.py   # correctness + layout-property tests
python src/bench_layout.py       # experiments 1-3
python src/bench_blocking.py     # experiments 4-5
python src/run_all.py            # all of the above
python tools/make_figures.py     # rebuild figures from results/*.csv
```

Every number quoted in the report, the documentation and the slides is read
from `results/*.csv` at build time, so re-running the benchmarks propagates
everywhere and the documents cannot drift from the measurements.

## Deliverables

**Part 1 — report and implementation**

- `Final_Project_Report.docx` — APA 7, 13 pages of content, 9 references
- `Source_Code_Documentation.docx` — annotated source with screenshots
- `src/` and `results/` — the prototype and its raw measurements

**Part 2 — presentation**

- `Final_Project_Presentation.pptx` — 10 slides, narration script in the notes
- `Final_Project_Presentation_Narrated.mp4` — the recorded oral presentation
  (11:58, H.264/AAC)

## Reference

Azad, M. A. K., Iqbal, N., Hassan, F., & Roy, P. (2023). An empirical study of
high performance computing (HPC) performance bugs. In *2023 IEEE/ACM 20th
International Conference on Mining Software Repositories (MSR)* (pp. 194–206).
IEEE. https://doi.org/10.1109/MSR59073.2023.00037
