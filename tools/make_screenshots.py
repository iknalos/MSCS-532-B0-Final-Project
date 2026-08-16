"""Render source-code screenshots (editor style) for the documentation doc.

    python tools/make_screenshots.py

Two rules this script follows:
  1. The code shown is read directly from the real source files by line range,
     never retyped, so an image can never drift from the repository.
  2. The output panels are the real captured stdout in screenshots/*.txt,
     produced by actually running the commands. Nothing is invented.
"""

import os

from PIL import Image, ImageDraw, ImageFont
from pygments import lex
from pygments.lexers import PythonLexer
from pygments.token import Token

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.join(ROOT, "src")
SHOTS = os.path.join(ROOT, "screenshots")

# Editor chrome (dark theme)
TITLEBAR = (60, 60, 60)
TABBAR = (37, 37, 38)
TAB_ACTIVE = (30, 30, 30)
EDITOR_BG = (30, 30, 30)
PANEL_BG = (24, 24, 24)
GUTTER_FG = (133, 133, 133)
PANEL_HEADER = (204, 204, 204)
ACCENT = (0, 122, 204)

# Syntax colors
C_DEFAULT = (212, 212, 212)
C_KEYWORD = (86, 156, 214)
C_STRING = (206, 145, 120)
C_COMMENT = (106, 153, 85)
C_NUMBER = (181, 206, 168)
C_FUNC = (220, 220, 170)
C_CLASS = (78, 201, 176)
C_BUILTIN = (78, 201, 176)

FONT_SIZE = 14
LINE_H = 20
PAD = 14
TITLE_H = 30
TAB_H = 32
GUTTER_W = 58


def font(size=FONT_SIZE):
    for p in (r"C:\Windows\Fonts\consola.ttf", r"C:\Windows\Fonts\cour.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def ui_font(size=13):
    for p in (r"C:\Windows\Fonts\segoeui.ttf", r"C:\Windows\Fonts\arial.ttf"):
        if os.path.exists(p):
            return ImageFont.truetype(p, size)
    return ImageFont.load_default()


def color_for(tok):
    if tok in Token.Comment:
        return C_COMMENT
    if tok in Token.String:
        return C_STRING
    if tok in Token.Number:
        return C_NUMBER
    if tok in Token.Keyword:
        return C_KEYWORD
    if tok in Token.Name.Function:
        return C_FUNC
    if tok in Token.Name.Class:
        return C_CLASS
    if tok in Token.Name.Builtin or tok in Token.Name.Decorator:
        return C_BUILTIN
    if tok in Token.Operator.Word:
        return C_KEYWORD
    return C_DEFAULT


def read_lines(path, start, end):
    """1-indexed inclusive line range, straight from the file on disk."""
    with open(path, encoding="utf-8") as f:
        lines = f.read().split("\n")
    return lines[start - 1:end], start


def tokenize_line(line):
    """Return [(text, color)] for one source line."""
    out = []
    for tok, text in lex(line, PythonLexer()):
        text = text.rstrip("\n")
        if text:
            out.append((text, color_for(tok)))
    return out


def render(out_name, filename, path, start, end, output_text=None,
           output_title="OUTPUT", max_output_lines=None):
    code_lines, first_no = read_lines(path, start, end)
    code_lines = [l.rstrip() for l in code_lines]

    out_lines = []
    if output_text:
        out_lines = output_text.rstrip("\n").split("\n")
        if max_output_lines:
            out_lines = out_lines[:max_output_lines]

    f_code = font()
    f_ui = ui_font()
    char_w = f_code.getlength("M")

    widest = max([len(l) for l in code_lines] +
                 [len(l) for l in out_lines] + [40])
    width = int(GUTTER_W + char_w * widest + 2 * PAD)
    width = max(width, 780)

    header_h = TITLE_H + TAB_H
    code_h = LINE_H * len(code_lines) + 2 * PAD
    panel_h = 0
    if out_lines:
        panel_h = 30 + LINE_H * len(out_lines) + PAD
    height = header_h + code_h + panel_h

    img = Image.new("RGB", (width, height), EDITOR_BG)
    d = ImageDraw.Draw(img)

    # title bar
    d.rectangle([0, 0, width, TITLE_H], fill=TITLEBAR)
    d.text((PAD, 7), f"{filename} - MSCS532_FinalProject", font=f_ui,
           fill=(204, 204, 204))

    # tab bar with one active tab
    d.rectangle([0, TITLE_H, width, TITLE_H + TAB_H], fill=TABBAR)
    tab_w = int(f_ui.getlength(filename)) + 34
    d.rectangle([0, TITLE_H, tab_w, TITLE_H + TAB_H], fill=TAB_ACTIVE)
    d.rectangle([0, TITLE_H, tab_w, TITLE_H + 2], fill=ACCENT)
    d.text((16, TITLE_H + 8), filename, font=f_ui, fill=(255, 255, 255))

    # code area
    y = header_h + PAD
    for i, line in enumerate(code_lines):
        no = str(first_no + i)
        d.text((GUTTER_W - 12 - f_code.getlength(no), y), no, font=f_code,
               fill=GUTTER_FG)
        x = GUTTER_W
        for text, colour in tokenize_line(line):
            d.text((x, y), text, font=f_code, fill=colour)
            x += char_w * len(text)
        y += LINE_H

    # output panel
    if out_lines:
        top = header_h + code_h
        d.rectangle([0, top, width, height], fill=PANEL_BG)
        d.line([0, top, width, top], fill=(60, 60, 60), width=1)
        d.text((PAD, top + 8), output_title, font=f_ui, fill=PANEL_HEADER)
        d.line([PAD, top + 27, PAD + f_ui.getlength(output_title), top + 27],
               fill=ACCENT, width=2)
        yy = top + 34
        for line in out_lines:
            colour = (204, 204, 204)
            if "OK" in line or "passed" in line or "wrote" in line:
                colour = (106, 190, 106)
            elif line.strip().startswith(("Experiment", "Correctness",
                                          "Layout ", "Building")):
                colour = (78, 201, 176)
            d.text((PAD, yy), line, font=f_code, fill=colour)
            yy += LINE_H

    path_out = os.path.join(SHOTS, out_name)
    img.save(path_out)
    print(f"  wrote {os.path.relpath(path_out, ROOT)}  ({width}x{height})")


def section(text, start_marker, end_marker=None, max_lines=None):
    """Slice a captured transcript between markers."""
    lines = text.split("\n")
    i = next(k for k, l in enumerate(lines) if start_marker in l)
    j = len(lines)
    if end_marker:
        for k in range(i + 1, len(lines)):
            if end_marker in lines[k]:
                j = k
                break
    out = lines[i:j]
    if max_lines:
        out = out[:max_lines]
    return "\n".join(out).rstrip()


def transcript(name):
    with open(os.path.join(SHOTS, name), encoding="utf-8") as f:
        return f.read()


def main():
    print("Rendering source-code screenshots")

    t1 = transcript("out1.txt")
    t2 = transcript("out2.txt")
    t3 = transcript("out3.txt")

    render("shot1_layouts.png", "particle_layouts.py",
           os.path.join(SRC, "particle_layouts.py"), 169, 226,
           output_text=t1, output_title="TEST OUTPUT")

    render("shot2_controlled.png", "bench_layout.py",
           os.path.join(SRC, "bench_layout.py"), 111, 149,
           output_text=section(t2, "Experiment 2", "Experiment 3"),
           output_title="BENCHMARK OUTPUT - EXPERIMENT 2 (LAYOUT ISOLATED)")

    render("shot3_blocking.png", "bench_blocking.py",
           os.path.join(SRC, "bench_blocking.py"), 82, 99,
           output_text=section(t3, "Experiment 5"),
           output_title="BENCHMARK OUTPUT - EXPERIMENT 5 (CACHE BLOCKING)")

    render("shot4_memory.png", "bench_layout.py",
           os.path.join(SRC, "bench_layout.py"), 151, 186,
           output_text=section(t2, "Experiment 3", "Wrote CSVs"),
           output_title="BENCHMARK OUTPUT - EXPERIMENT 3 (MEMORY FOOTPRINT)")

    print("Done.")


if __name__ == "__main__":
    main()
