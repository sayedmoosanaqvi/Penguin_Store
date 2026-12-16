"""
Penguin Store - Final / External Evaluation Report builder.

Generates `Penguin_Store_Final_External_Report.docx` from the content modules,
reproducing the formatting of the OFFICIAL COMSATS template
(`Downloads/Project Report Template.docx` / `.pdf`), which was measured directly
rather than assumed.

Measured template rules reproduced here
---------------------------------------
  Page              A4 (8.27 x 11.69 in)
  Margins           1.0" on all four sides, footer 0.5"
  Body              Times New Roman 12 pt, 1.5 line spacing, justified
  Chapter heading   Times New Roman 18 pt bold        (template Heading 3)
  Section  x.y      Times New Roman 14 pt bold        (template Heading 4)
  Subsection x.y.z  Times New Roman 12 pt bold        (template Heading 5)
  Caption           Times New Roman 12 pt bold, centred
  Tables            Times New Roman 12 pt  <- same size as body text
  Front-matter head Times New Roman 29 pt bold (small caps on DECLARATION /
                    CERTIFICATE OF APPROVAL, as the template renders them)
  Signature block   label only at 11.5 pt bold, no rule or dashes
  Title page        18 pt university / logo / 22 pt title / 14 pt "A project
                    presented to" / 15 pt institution / 14 pt fulfilment lines /
                    18 pt bold-italic degree / 14 pt "By" / 14 pt students
  Page numbers      centred in the footer; Roman for front matter, Arabic for
                    the main matter

Defects corrected relative to the accepted internal report
----------------------------------------------------------
  * Table fonts were 9.5 / 10 / 10.5 pt against a 12 pt body. Every table cell
    and header is now Times New Roman at exactly the body size.
  * "CCOMSATS" on the cover page is corrected to "COMSATS" by a global pass.
  * Every run in the document is Times New Roman; no monospace face remains.

Usage:  python build.py
"""

from __future__ import annotations

import os
import re
import sys

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.style import WD_STYLE_TYPE
from docx.enum.text import WD_ALIGN_PARAGRAPH
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

HERE = os.path.dirname(os.path.abspath(__file__))
ASSETS = os.path.join(HERE, "assets")
OUTPUT = os.path.join(HERE, "Penguin_Store_Final_External_Report.docx")

# --------------------------------------------------------------------------
# Template constants (measured from Project Report Template.pdf)
# --------------------------------------------------------------------------
FONT = "Times New Roman"

BODY_PT = 12.0
TABLE_PT = BODY_PT          # font parity with body text
CODE_PT = BODY_PT           # listings are Times New Roman too
H1_PT = 18.0                # chapter
H2_PT = 14.0                # x.y
H3_PT = 12.0                # x.y.z
H4_PT = 12.0
CAPTION_PT = 12.0           # template captions are 12 pt bold
FRONT_TITLE_PT = 29.0       # Executive Summary, Acknowledgement, Abbreviations, TOC
FRONT_TITLE_CAPS_PT = 36.0  # Declaration / Certificate of Approval (small caps)
FOOTER_PT = 11.0
SIG_PT = 11.5

LINE_SPACING = 1.5
TABLE_LINE_SPACING = 1.0

MARGIN = 1.0                # all four sides, per the template
FOOTER_DIST = 0.5
PAGE_W, PAGE_H = 8.27, 11.69
TEXT_WIDTH_IN = PAGE_W - 2 * MARGIN      # 6.27"

# Figures are capped so that a figure plus its caption plus surrounding prose
# still fits on one page; this is what prevents half-empty pages.
MAX_FIG_W = 5.9
MAX_FIG_H = 3.45

GREY = RGBColor(0x40, 0x40, 0x40)
HDR_FILL = "D9E2F3"
CODE_FILL = "F2F2F2"

# --------------------------------------------------------------------------
# Global proofreading pass applied to every string entering the document
# --------------------------------------------------------------------------
TYPO_FIXES: list[tuple[str, str]] = [
    (r"\bCC[Oo][Mm][Ss][Aa][Tt][Ss]\b", "COMSATS"),
    (r"\bComsats\b", "COMSATS"),
    (r"\bcomsats\b", "COMSATS"),
    (r"\bAgentic Ai\b", "Agentic AI"),
    (r"\bAi Systems\b", "AI Systems"),
    (r"\bFast API\b", "FastAPI"),
    (r"\s+,", ","),
    (r"\s+\.", "."),
    (r"[ \t]{2,}", " "),
]


def clean(text: str) -> str:
    if not isinstance(text, str):
        return text
    s = text.replace("’", "'").replace("‘", "'")
    s = s.replace("“", '"').replace("”", '"').replace("�", "'")
    for pat, rep in TYPO_FIXES:
        s = re.sub(pat, rep, s)
    return s.strip()


# --------------------------------------------------------------------------
# OOXML helpers
# --------------------------------------------------------------------------
def set_run(run, *, size=BODY_PT, bold=False, italic=False, color=None,
            small_caps=False):
    """Force Times New Roman and an explicit size at the run level."""
    run.font.name = FONT
    run.font.size = Pt(size)
    run.font.bold = bold
    run.font.italic = italic
    if color is not None:
        run.font.color.rgb = color
    rpr = run._element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(attr), FONT)
    for tag, val in (("w:sz", str(int(size * 2))), ("w:szCs", str(int(size * 2)))):
        el = rpr.find(qn(tag))
        if el is None:
            el = OxmlElement(tag)
            rpr.append(el)
        el.set(qn("w:val"), val)
    if small_caps:
        sc = OxmlElement("w:smallCaps")
        rpr.append(sc)
    return run


def set_para_format(p, *, spacing=LINE_SPACING, before=0, after=6, align=None,
                    keep_next=False):
    pf = p.paragraph_format
    pf.line_spacing = spacing
    pf.space_before = Pt(before)
    pf.space_after = Pt(after)
    if align is not None:
        p.alignment = align
    if keep_next:
        p._element.get_or_add_pPr().append(OxmlElement("w:keepNext"))
    return p


def shade(element, fill):
    sh = OxmlElement("w:shd")
    sh.set(qn("w:val"), "clear")
    sh.set(qn("w:color"), "auto")
    sh.set(qn("w:fill"), fill)
    element.append(sh)


def field(paragraph, instr, placeholder="1"):
    r1 = paragraph.add_run()
    fc = OxmlElement("w:fldChar")
    fc.set(qn("w:fldCharType"), "begin")
    r1._element.append(fc)
    r2 = paragraph.add_run()
    it = OxmlElement("w:instrText")
    it.set(qn("xml:space"), "preserve")
    it.text = instr
    r2._element.append(it)
    r3 = paragraph.add_run()
    fc2 = OxmlElement("w:fldChar")
    fc2.set(qn("w:fldCharType"), "separate")
    r3._element.append(fc2)
    r4 = paragraph.add_run(placeholder)
    r5 = paragraph.add_run()
    fc3 = OxmlElement("w:fldChar")
    fc3.set(qn("w:fldCharType"), "end")
    r5._element.append(fc3)
    return [r1, r2, r3, r4, r5]


def page_number_format(section, fmt, start=1):
    sect_pr = section._sectPr
    for old in sect_pr.findall(qn("w:pgNumType")):
        sect_pr.remove(old)
    pg = OxmlElement("w:pgNumType")
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))
    sect_pr.append(pg)


def build_footer(section, roman=False):
    section.footer.is_linked_to_previous = False
    for p in list(section.footer.paragraphs)[1:]:
        p._element.getparent().remove(p._element)
    p = section.footer.paragraphs[0]
    p.text = ""
    set_para_format(p, spacing=1.0, after=0, align=WD_ALIGN_PARAGRAPH.CENTER)
    for r in field(p, " PAGE ", "i" if roman else "1"):
        set_run(r, size=FOOTER_PT)


def configure_cover_section(section):
    """Title page margins, measured from the official template (section 1)."""
    section.page_width = Inches(PAGE_W)
    section.page_height = Inches(PAGE_H)
    section.top_margin = Inches(0.90)
    section.bottom_margin = Inches(0.25)
    section.left_margin = Inches(0.60)
    section.right_margin = Inches(0.50)
    section.footer_distance = Inches(FOOTER_DIST)
    section.header_distance = Inches(0.5)


def configure_section(section):
    section.page_width = Inches(PAGE_W)
    section.page_height = Inches(PAGE_H)
    section.top_margin = Inches(MARGIN)
    section.bottom_margin = Inches(MARGIN)
    section.left_margin = Inches(MARGIN)
    section.right_margin = Inches(MARGIN)
    section.footer_distance = Inches(FOOTER_DIST)
    section.header_distance = Inches(0.5)


def configure_styles(doc):
    normal = doc.styles["Normal"]
    normal.font.name = FONT
    normal.font.size = Pt(BODY_PT)
    rpr = normal.element.get_or_add_rPr()
    rf = rpr.find(qn("w:rFonts"))
    if rf is None:
        rf = OxmlElement("w:rFonts")
        rpr.insert(0, rf)
    for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
        rf.set(qn(attr), FONT)
    normal.paragraph_format.line_spacing = LINE_SPACING
    normal.paragraph_format.space_after = Pt(6)

    for name, size in (("Heading 1", H1_PT), ("Heading 2", H2_PT),
                       ("Heading 3", H3_PT), ("Heading 4", H4_PT)):
        st = doc.styles[name]
        st.font.name = FONT
        st.font.size = Pt(size)
        st.font.bold = True
        st.font.color.rgb = RGBColor(0, 0, 0)
        srpr = st.element.get_or_add_rPr()
        srf = srpr.find(qn("w:rFonts"))
        if srf is None:
            srf = OxmlElement("w:rFonts")
            srpr.insert(0, srf)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            srf.set(qn(attr), FONT)
        st.paragraph_format.line_spacing = LINE_SPACING
        st.paragraph_format.space_before = Pt(10)
        st.paragraph_format.space_after = Pt(4)
        st.paragraph_format.keep_with_next = True


# --------------------------------------------------------------------------
# Block renderers
# --------------------------------------------------------------------------
def parse_emphasis(text):
    for part in re.split(r"(\*\*[^*]+\*\*)", text):
        if not part:
            continue
        if part.startswith("**") and part.endswith("**"):
            yield part[2:-2], True
        else:
            yield part, False


def add_body(doc, text, *, align=WD_ALIGN_PARAGRAPH.JUSTIFY, italic=False,
             size=BODY_PT, after=6, spacing=LINE_SPACING):
    p = doc.add_paragraph()
    set_para_format(p, spacing=spacing, after=after, align=align)
    for seg, is_bold in parse_emphasis(clean(text)):
        set_run(p.add_run(seg), size=size, bold=is_bold, italic=italic)
    return p


def add_heading(doc, text, level):
    p = doc.add_heading(level=level)
    size = {1: H1_PT, 2: H2_PT, 3: H3_PT, 4: H4_PT}[level]
    set_para_format(p, spacing=LINE_SPACING, before=10, after=4,
                    align=WD_ALIGN_PARAGRAPH.LEFT, keep_next=True)
    set_run(p.add_run(clean(text)), size=size, bold=True)
    return p


FIGURE_CAPTION_STYLE = "Figure Caption"
TABLE_CAPTION_STYLE = "Table Caption"


def ensure_caption_styles(doc):
    """Two paragraph styles that exist only so Word can collect the captions.

    List of Figures and List of Tables are built with the TOC \\t switch, which
    gathers paragraphs by style name. One style per kind is what keeps the two
    lists separate; both are formatted identically to the template's captions,
    and every caption run still carries the same direct formatting, so the
    styles change nothing about how the document looks.
    """
    for name in (FIGURE_CAPTION_STYLE, TABLE_CAPTION_STYLE):
        try:
            style = doc.styles[name]
        except KeyError:
            style = doc.styles.add_style(name, WD_STYLE_TYPE.PARAGRAPH)
        style.base_style = doc.styles["Normal"]
        style.next_paragraph_style = doc.styles["Normal"]
        style.quick_style = False
        style.hidden = False
        style.font.name = FONT
        style.font.size = Pt(CAPTION_PT)
        style.font.bold = True
        rpr = style.element.get_or_add_rPr()
        rf = rpr.find(qn("w:rFonts"))
        if rf is None:
            rf = OxmlElement("w:rFonts")
            rpr.append(rf)
        for attr in ("w:ascii", "w:hAnsi", "w:cs", "w:eastAsia"):
            rf.set(qn(attr), FONT)
        fmt = style.paragraph_format
        fmt.alignment = WD_ALIGN_PARAGRAPH.CENTER
        fmt.line_spacing = 1.0
        fmt.space_before = Pt(3)
        fmt.space_after = Pt(8)


def add_caption(doc, text):
    """A caption paragraph, styled so the two lists can find it.

    The numbers themselves are written out in the content modules, because the
    prose cross-references them ("as Table 6.13 shows") and those references
    must stay stable. That rules out the usual TOC \\c switch, which collects
    only paragraphs holding a SEQ field of the matching identifier, so a
    plain-text caption yields "No table of figures entries found."

    Collecting by style instead keeps our numbering untouched: a figure caption
    gets the "Figure Caption" style and a table caption the "Table Caption"
    style, and the two lists each gather one of them.
    """
    label = clean(text).split(None, 1)[0].rstrip(":").strip() if text else ""
    p = doc.add_paragraph()
    if label == "Figure":
        p.style = doc.styles[FIGURE_CAPTION_STYLE]
    elif label == "Table":
        p.style = doc.styles[TABLE_CAPTION_STYLE]
    set_para_format(p, spacing=1.0, before=3, after=8,
                    align=WD_ALIGN_PARAGRAPH.CENTER)
    set_run(p.add_run(clean(text)), size=CAPTION_PT, bold=True)
    return p


def add_bullets(doc, items, numbered=False):
    """Manual markers so that every glyph is Times New Roman.

    Word's built-in List Bullet style draws its bullet from the Symbol font,
    which would break the "Times New Roman everywhere" requirement.
    """
    for index, item in enumerate(items, 1):
        p = doc.add_paragraph()
        set_para_format(p, spacing=LINE_SPACING, after=2,
                        align=WD_ALIGN_PARAGRAPH.JUSTIFY)
        p.paragraph_format.left_indent = Inches(0.55)
        p.paragraph_format.first_line_indent = Inches(-0.25)
        marker = f"{index}." if numbered else "\u2022"
        set_run(p.add_run(f"{marker}\t"), size=BODY_PT)
        for seg, is_bold in parse_emphasis(clean(item)):
            set_run(p.add_run(seg), size=BODY_PT, bold=is_bold)


def add_code(doc, text):
    """Listings are Times New Roman too; leading spaces preserve the indent."""
    for line in clean(text).split("\n"):
        p = doc.add_paragraph()
        set_para_format(p, spacing=1.0, before=0, after=0,
                        align=WD_ALIGN_PARAGRAPH.LEFT)
        shade(p._element.get_or_add_pPr(), CODE_FILL)
        run = p.add_run(line.replace(" ", " ") if line.strip() else " ")
        set_run(run, size=CODE_PT)


def add_figure(doc, filename, caption):
    path = os.path.join(ASSETS, filename)
    if not os.path.exists(path):
        raise FileNotFoundError(f"missing figure asset: {filename}")
    from PIL import Image
    with Image.open(path) as im:
        w_px, h_px = im.size
    ratio = h_px / w_px if w_px else 1.0
    w = MAX_FIG_W
    if w * ratio > MAX_FIG_H:
        w = MAX_FIG_H / ratio
    p = doc.add_paragraph()
    # No keepNext here: letting the figure flow is what removes the half-empty
    # pages the evaluator saw.
    set_para_format(p, align=WD_ALIGN_PARAGRAPH.CENTER, spacing=1.0,
                    before=4, after=1)
    p.add_run().add_picture(path, width=Inches(round(w, 2)))
    add_caption(doc, caption)


def add_table(doc, caption, headers, rows, widths=None):
    if caption:
        add_caption(doc, caption)

    table = doc.add_table(rows=1, cols=len(headers))
    table.style = "Table Grid"
    table.alignment = WD_TABLE_ALIGNMENT.CENTER
    table.autofit = False

    tblPr = table._tbl.tblPr
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tblPr.append(layout)
    tblW = OxmlElement("w:tblW")
    tblW.set(qn("w:w"), str(int(TEXT_WIDTH_IN * 1440)))
    tblW.set(qn("w:type"), "dxa")
    tblPr.append(tblW)
    margins = OxmlElement("w:tblCellMar")
    for side, val in (("top", 30), ("bottom", 30), ("left", 80), ("right", 80)):
        el = OxmlElement(f"w:{side}")
        el.set(qn("w:w"), str(val))
        el.set(qn("w:type"), "dxa")
        margins.append(el)
    tblPr.append(margins)

    if widths is None:
        widths = [TEXT_WIDTH_IN / len(headers)] * len(headers)
    total = sum(widths)
    widths = [w / total * TEXT_WIDTH_IN for w in widths]

    def fill_row(cells, values, bold=False, fill=None):
        for cell, value, width in zip(cells, values, widths):
            cell.width = Inches(round(width, 3))
            tcPr = cell._tc.get_or_add_tcPr()
            tcW = tcPr.find(qn("w:tcW"))
            if tcW is None:
                tcW = OxmlElement("w:tcW")
                tcPr.append(tcW)
            tcW.set(qn("w:w"), str(int(width * 1440)))
            tcW.set(qn("w:type"), "dxa")
            if fill:
                shade(tcPr, fill)
            cell.text = ""
            para = cell.paragraphs[0]
            set_para_format(para, spacing=TABLE_LINE_SPACING, before=0, after=0,
                            align=WD_ALIGN_PARAGRAPH.LEFT)
            for seg, seg_bold in parse_emphasis(clean(str(value))):
                set_run(para.add_run(seg), size=TABLE_PT, bold=bold or seg_bold)

    fill_row(table.rows[0].cells, headers, bold=True, fill=HDR_FILL)
    trPr = table.rows[0]._tr.get_or_add_trPr()
    rep = OxmlElement("w:tblHeader")          # repeat header across pages
    rep.set(qn("w:val"), "true")
    trPr.append(rep)
    # Rows are allowed to split, so a long table never jumps to a new page and
    # leaves the previous one half empty.

    for row_values in rows:
        fill_row(table.add_row().cells, row_values)

    tail = doc.add_paragraph()
    set_para_format(tail, spacing=1.0, before=0, after=0)
    set_run(tail.add_run(""), size=6)
    return table


def render_blocks(doc, blocks):
    for block in blocks:
        kind = block[0]
        if kind in ("h2", "h3", "h4"):
            add_heading(doc, block[1], {"h2": 2, "h3": 3, "h4": 4}[kind])
        elif kind == "p":
            add_body(doc, block[1])
        elif kind == "quote":
            add_body(doc, block[1], italic=True, align=WD_ALIGN_PARAGRAPH.LEFT)
        elif kind == "bullets":
            add_bullets(doc, block[1])
        elif kind == "numbers":
            add_bullets(doc, block[1], numbered=True)
        elif kind == "table":
            _, caption, headers, rows = block[:4]
            add_table(doc, caption, headers, rows,
                      block[4] if len(block) > 4 else None)
        elif kind == "figure":
            add_figure(doc, block[1], block[2])
        elif kind == "caption":
            add_caption(doc, block[1])
        elif kind == "code":
            add_code(doc, block[1])
        elif kind == "pagebreak":
            doc.add_page_break()
        else:
            raise ValueError(f"unknown block type: {kind!r}")


# --------------------------------------------------------------------------
# Front matter
# --------------------------------------------------------------------------
def build_cover(doc, meta):
    """Reproduce the official template title page exactly.

    Measured from Project Report Template.pdf: the logo sits on the LEFT at
    x = 0.66 in, 1.24 x 1.31 in, with the university name beside it on the same
    line at x = 2.01 in; everything below that is centred.
    """
    COVER_W = PAGE_W - 0.60 - 0.50        # usable width on the title page

    # --- logo left, university name beside it -------------------------------
    tbl = doc.add_table(rows=1, cols=2)
    tbl.autofit = False
    layout = OxmlElement("w:tblLayout")
    layout.set(qn("w:type"), "fixed")
    tbl._tbl.tblPr.append(layout)
    # Indent the table so the logo lands on the template's x = 0.66 in.
    # (w:tblPr children are schema-ordered: w:tblInd precedes w:tblLayout.)
    tbl_ind = OxmlElement("w:tblInd")
    tbl_ind.set(qn("w:w"), "86")
    tbl_ind.set(qn("w:type"), "dxa")
    layout.addprevious(tbl_ind)
    widths = [1.35, COVER_W - 1.35]        # logo column, then the name
    for col_index, cell in enumerate(tbl.rows[0].cells):
        cell.width = Inches(widths[col_index])
        tcPr = cell._tc.get_or_add_tcPr()
        tcW = OxmlElement("w:tcW")
        tcW.set(qn("w:w"), str(int(widths[col_index] * 1440)))
        tcW.set(qn("w:type"), "dxa")
        tcPr.append(tcW)
        borders = OxmlElement("w:tcBorders")
        for side in ("top", "left", "right", "bottom"):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:val"), "nil")
            borders.append(el)
        tcPr.append(borders)
        tcMar = OxmlElement("w:tcMar")
        for side in ("left", "right"):
            el = OxmlElement(f"w:{side}")
            el.set(qn("w:w"), "0")
            el.set(qn("w:type"), "dxa")
            tcMar.append(el)
        tcPr.append(tcMar)
        valign = OxmlElement("w:vAlign")
        valign.set(qn("w:val"), "center")
        tcPr.append(valign)
        cell.text = ""
        para = cell.paragraphs[0]
        set_para_format(para, spacing=1.0, before=0, after=0,
                        align=WD_ALIGN_PARAGRAPH.LEFT)
        if col_index == 0:
            logo = os.path.join(ASSETS, "comsats_logo.jpg")
            if os.path.exists(logo):
                para.add_run().add_picture(logo, width=Inches(1.24),
                                           height=Inches(1.31))
        else:
            set_run(para.add_run(clean(meta["university"])), size=18, bold=True)

    # --- everything below is centred, on the template's baselines -----------
    # Baseline of the first paragraph after the logo row, measured from the
    # rendered PDF (logo top 0.90 in + 1.31 in tall, plus the row's padding).
    cursor = 2.15
    LINE_FACTOR = 1.17

    def place(target_in, text, size, *, bold=True, italic=False):
        nonlocal cursor
        height = size * LINE_FACTOR / 72.0
        before = max(0.0, target_in - cursor - height)
        p = doc.add_paragraph()
        set_para_format(p, spacing=1.0, before=round(before * 72, 1), after=0,
                        align=WD_ALIGN_PARAGRAPH.CENTER)
        set_run(p.add_run(clean(text)), size=size, bold=bold, italic=italic)
        cursor += before + height
        return p

    place(3.07, meta["title_line1"], 22)
    place(3.43, meta["title_line2"], 22)
    place(4.51, "A project presented to", 14)
    place(4.87, meta["university"], 15)
    place(5.76, "In partial fulfillment", 14)
    place(6.10, "of the requirement for the degree of", 14)
    place(7.31, meta["degree"], 18, italic=True)
    place(7.97, "By", 14)
    place(8.98, f"{meta['students'][0]['name']}\t\t{meta['students'][0]['reg']}", 14)
    place(9.31, f"{meta['students'][1]['name']}\t\t{meta['students'][1]['reg']}", 14)
    doc.add_page_break()


def _rule(paragraph, width_in):
    """Draw a solid bottom border on a tab stop, giving a signature rule.

    The official template draws these as vector lines (1.5 in wide and paired on
    the declaration page, 2.07 in wide and centred on the certificate page);
    they carry no text, which is why they are invisible to a text extractor.
    """
    ppr = paragraph._element.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")          # 1 pt
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "000000")
    borders.append(bottom)
    ppr.append(borders)
    paragraph.paragraph_format.left_indent = Inches(0)
    paragraph.paragraph_format.right_indent = Inches(
        max(0, TEXT_WIDTH_IN - width_in))
    return paragraph


def build_signature_block(doc, labels, paired=False):
    """Signature rules with the label underneath, as the template lays them out.

    paired=True renders two rules side by side (the declaration page); otherwise
    each signatory gets a centred 2.07 in rule with the label below it.
    """
    if paired and len(labels) == 2:
        # Two 1.5 in rules, one at each margin, exactly as the template draws
        # them on the declaration page (x = 1.00-2.50 in and 5.42-6.91 in).
        gap = doc.add_paragraph()
        set_para_format(gap, spacing=1.0, before=54, after=0)
        set_run(gap.add_run(""), size=BODY_PT)

        RULE_W = 1.5
        widths = [RULE_W, TEXT_WIDTH_IN - 2 * RULE_W, RULE_W]
        tbl = doc.add_table(rows=2, cols=3)
        tbl.autofit = False
        layout = OxmlElement("w:tblLayout")
        layout.set(qn("w:type"), "fixed")
        tbl._tbl.tblPr.append(layout)
        for row_index, row in enumerate(tbl.rows):
            for col_index, cell in enumerate(row.cells):
                width = widths[col_index]
                cell.width = Inches(width)
                tcPr = cell._tc.get_or_add_tcPr()
                tcW = OxmlElement("w:tcW")
                tcW.set(qn("w:w"), str(int(width * 1440)))
                tcW.set(qn("w:type"), "dxa")
                tcPr.append(tcW)
                borders = OxmlElement("w:tcBorders")
                for side in ("top", "left", "right", "bottom"):
                    el = OxmlElement(f"w:{side}")
                    visible = (row_index == 0 and side == "bottom"
                               and col_index in (0, 2))
                    el.set(qn("w:val"), "single" if visible else "nil")
                    if visible:
                        el.set(qn("w:sz"), "8")
                        el.set(qn("w:color"), "000000")
                    borders.append(el)
                tcPr.append(borders)
                cell.text = ""
                para = cell.paragraphs[0]
                set_para_format(para, spacing=1.0, before=0, after=0,
                                align=WD_ALIGN_PARAGRAPH.CENTER)
                label = ""
                if row_index == 1 and col_index in (0, 2):
                    label = clean(labels[0 if col_index == 0 else 1])
                set_run(para.add_run(label), size=SIG_PT, bold=bool(label))
        return

    for label in labels:
        rule = doc.add_paragraph()
        set_para_format(rule, spacing=1.0, before=54, after=0,
                        align=WD_ALIGN_PARAGRAPH.CENTER)
        set_run(rule.add_run("\u00a0" * 46), size=SIG_PT)
        _rule_centred(rule, 2.07)
        for i, part in enumerate(clean(label).split("\n")):
            p = doc.add_paragraph()
            set_para_format(p, spacing=1.0, before=2 if i == 0 else 0, after=0,
                            align=WD_ALIGN_PARAGRAPH.CENTER)
            set_run(p.add_run(part), size=SIG_PT, bold=True)


def _rule_centred(paragraph, width_in):
    """Centred signature rule of the given width."""
    ppr = paragraph._element.get_or_add_pPr()
    borders = OxmlElement("w:pBdr")
    bottom = OxmlElement("w:bottom")
    bottom.set(qn("w:val"), "single")
    bottom.set(qn("w:sz"), "8")
    bottom.set(qn("w:space"), "1")
    bottom.set(qn("w:color"), "000000")
    borders.append(bottom)
    ppr.append(borders)
    side = max(0.0, (TEXT_WIDTH_IN - width_in) / 2.0)
    paragraph.paragraph_format.left_indent = Inches(side)
    paragraph.paragraph_format.right_indent = Inches(side)
    return paragraph


def build_front_section(doc, doc_title, body_blocks, signatures=None,
                        small_caps=False, paired_signatures=False):
    p = doc.add_paragraph()
    set_para_format(p, spacing=1.0, before=0, after=16,
                    align=WD_ALIGN_PARAGRAPH.CENTER, keep_next=True)
    set_run(p.add_run(clean(doc_title)),
            size=FRONT_TITLE_CAPS_PT if small_caps else FRONT_TITLE_PT,
            bold=True, small_caps=small_caps)
    render_blocks(doc, body_blocks)
    if signatures:
        build_signature_block(doc, signatures, paired=paired_signatures)
    doc.add_page_break()


def build_field_list(doc, title, instr):
    p = doc.add_paragraph()
    set_para_format(p, spacing=1.0, after=16, align=WD_ALIGN_PARAGRAPH.CENTER,
                    keep_next=True)
    set_run(p.add_run(title), size=FRONT_TITLE_PT, bold=True)
    p2 = doc.add_paragraph()
    set_para_format(p2, spacing=LINE_SPACING, after=6)
    for r in field(p2, instr,
                   "Select all (Ctrl+A) and press F9 to build this list."):
        set_run(r, size=BODY_PT)
    doc.add_page_break()


# --------------------------------------------------------------------------
def main():
    sys.path.insert(0, HERE)
    import content_front as cf
    import content_ch1_4 as c14
    import content_ch5_8 as c58

    doc = Document()
    configure_styles(doc)
    ensure_caption_styles(doc)
    configure_cover_section(doc.sections[0])

    build_cover(doc, cf.META)

    s2 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(s2)
    page_number_format(s2, "lowerRoman", 1)
    build_footer(s2, roman=True)

    build_front_section(doc, "Declaration", cf.DECLARATION,
                        cf.DECLARATION_SIGS, small_caps=True,
                        paired_signatures=True)
    build_front_section(doc, "Certificate of Approval", cf.CERTIFICATE,
                        cf.CERTIFICATE_SIGS, small_caps=True)
    build_front_section(doc, "Executive Summary", cf.EXECUTIVE_SUMMARY)
    build_front_section(doc, "Acknowledgement", cf.ACKNOWLEDGEMENT, cf.ACK_SIGS,
                        paired_signatures=True)
    build_front_section(doc, "Abbreviations", cf.ABBREVIATIONS)
    build_field_list(doc, "Table of Contents", ' TOC \\o "1-3" \\h \\z \\u ')
    build_field_list(doc, "List of Figures",
                     f' TOC \\h \\z \\t "{FIGURE_CAPTION_STYLE},1" ')
    build_field_list(doc, "List of Tables",
                     f' TOC \\h \\z \\t "{TABLE_CAPTION_STYLE},1" ')

    s3 = doc.add_section(WD_SECTION.NEW_PAGE)
    configure_section(s3)
    page_number_format(s3, "decimal", 1)
    build_footer(s3, roman=False)

    chapters = c14.CHAPTERS + c58.CHAPTERS
    for index, chapter in enumerate(chapters):
        if index:
            doc.add_page_break()
        add_heading(doc, f"{chapter['num']} {chapter['title']}", 1)
        render_blocks(doc, chapter["blocks"])

    core = doc.core_properties
    core.title = f"{cf.META['title_line1']} {cf.META['title_line2']}"
    core.author = "; ".join(s["name"] for s in cf.META["students"])
    core.subject = "Final Year Project - Final / External Evaluation Report"
    core.keywords = "Penguin Store, FYP, MCP, AI e-commerce, COMSATS"

    doc.save(OUTPUT)

    figures = sum(1 for ch in chapters for b in ch["blocks"] if b[0] == "figure")
    print(f"Built {OUTPUT}")
    print(f"  page        : A4, {MARGIN}\" margins, text column {TEXT_WIDTH_IN:.2f}\"")
    print(f"  chapters    : {len(chapters)}   tables: {len(doc.tables)}   figures: {figures}")
    print(f"  headings    : chapter {H1_PT} / section {H2_PT} / subsection {H3_PT} pt bold")
    print(f"  font parity : {FONT} body {BODY_PT}pt == tables {TABLE_PT}pt == listings {CODE_PT}pt")


if __name__ == "__main__":
    main()
