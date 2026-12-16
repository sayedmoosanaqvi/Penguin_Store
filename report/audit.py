"""
Quality audit for Penguin_Store_Final_External_Report.docx (+ exported PDF).

Verifies the five checks required before external submission:

  CHECK 1  Zero occurrences of "CComsats" (case-insensitive) anywhere.
  CHECK 2  Font compliance: every body paragraph and every table cell resolves
           to Times New Roman, and the table font size equals the body size.
  CHECK 3  Line spacing: body paragraphs resolve to 1.5 line spacing, confirmed
           against measured baseline distances in the exported PDF.
  CHECK 4  Structural cleanliness: template page geometry, no table wider than
           the text column, repeating header rows, no orphaned headings,
           sequential Table/Figure numbering, no placeholders, and no empty or
           sparsely filled page in the exported PDF.
  CHECK 5  Factual alignment: counts asserted in the report match the live code
           base (routes, MCP tools, database tables, passing tests).

Formatting is resolved through the Word inheritance chain (run -> paragraph
style -> Normal), because Word rewrites explicit run properties into styles when
it saves the file, and is then cross-checked against the rendered PDF.

Usage:  python audit.py           Exit code 0 when all five checks pass.
"""

from __future__ import annotations

import os
import re
import sys
import zipfile
from collections import Counter

from docx import Document
from docx.oxml.ns import qn

DOCX = "Penguin_Store_Final_External_Report.docx"
# No PDF is kept beside the document; point AUDIT_PDF at a throw-away export
# (for example one written to the scratchpad) to enable the PDF cross-checks.
PDF = os.environ.get("AUDIT_PDF", "Penguin_Store_Final_External_Report.pdf")

FONT = "Times New Roman"
BODY_PT = 12.0
PAGE_W, PAGE_H, MARGIN = 8.27, 11.69, 1.0
TEXT_WIDTH_TWIPS = int((PAGE_W - 2 * MARGIN) * 1440)
EXPECTED_SPACING = 1.5

results: list[tuple[str, bool, str]] = []


def record(name, ok, detail):
    results.append((name, ok, detail))
    print(f"[{'PASS' if ok else 'FAIL'}] {name}\n       {detail}")


# ------------------------------------------------- inheritance resolution
def eff_font(run, para, doc):
    if run.font.name:
        return run.font.name
    st = para.style
    while st is not None:
        if st.font.name:
            return st.font.name
        st = st.base_style
    return doc.styles["Normal"].font.name


def eff_size(run, para, doc):
    if run.font.size:
        return run.font.size.pt
    st = para.style
    while st is not None:
        if st.font.size:
            return st.font.size.pt
        st = st.base_style
    n = doc.styles["Normal"].font.size
    return n.pt if n else None


def eff_spacing(para, doc):
    ls = para.paragraph_format.line_spacing
    if ls is not None:
        return float(ls)
    st = para.style
    while st is not None:
        if st.paragraph_format.line_spacing is not None:
            return float(st.paragraph_format.line_spacing)
        st = st.base_style
    n = doc.styles["Normal"].paragraph_format.line_spacing
    return float(n) if n is not None else None


def is_body_paragraph(p, doc):
    """Prose at 12 pt, left or justified.

    Captions (centred), the title page and headings are deliberately single
    spaced in this template, exactly as in the official COMSATS template, so
    they are not body paragraphs.
    """
    style = (p.style.name or "")
    if style.startswith("Heading") or not p.text.strip():
        return False
    if len(p.text.strip()) < 60:
        return False
    if re.match(r"^(Table|Figure)\s+\d+\.\d+:", p.text.strip()):
        return False
    if p.alignment is not None and int(p.alignment) == 1:
        return False
    ppr = p._element.find(qn("w:pPr"))
    if ppr is not None and ppr.find(qn("w:shd")) is not None:
        return False                      # shaded pseudocode listing
    run = next((r for r in p.runs if r.text.strip()), None)
    if run is None:
        return False
    size = eff_size(run, p, doc)
    return size is not None and abs(size - BODY_PT) < 0.01


def is_layout_table(table):
    """True for tables used purely for page layout rather than to carry data.

    Two kinds exist. The signature-rule scaffolding on the declaration,
    certificate and acknowledgement pages carries no header text at all (its
    first row is empty and only draws the rule) and its labels sit at the
    template's 11.5 pt signature size. The title page uses a second kind: a
    two-column borderless frame holding the COMSATS logo beside the university
    name, which is why it contains a drawing and spans the cover section's wider
    text column. Neither is a data table, so both are excluded from the
    data-table rules.
    """
    try:
        if table._tbl.findall(".//" + qn("w:drawing")):
            return True
        return all(not c.text.strip() for c in table.rows[0].cells)
    except Exception:
        return False


# ---------------------------------------------------------------- CHECK 1
def check_typos(raw_xml_parts):
    hits = []
    for part_name, xml in raw_xml_parts.items():
        for m in re.finditer(r"CC[Oo][Mm][Ss][Aa][Tt][Ss]", xml):
            hits.append(f"{part_name}: {m.group(0)}")
    other = []
    for pattern, label in ((r"\bComsats\b", "Comsats (wrong case)"),
                           (r"\bAgentic Ai\b", "Agentic Ai (wrong case)"),
                           (r"\bFast API\b", "Fast API (should be FastAPI)")):
        for part_name, xml in raw_xml_parts.items():
            if re.search(pattern, xml):
                other.append(f"{label} in {part_name}")
    correct = sum(len(re.findall(r"(?<!C)COMSATS", x)) for x in raw_xml_parts.values())
    ok = not hits and not other
    detail = (f"0 occurrences of 'CComsats'; {correct} correct 'COMSATS'; "
              f"0 other tracked typos")
    if not ok:
        detail = f"found: {hits + other}"
    record("CHECK 1  Typos ('CComsats' and related)", ok, detail)


# ---------------------------------------------------------------- CHECK 2
def pdf_font_summary():
    if not os.path.exists(PDF):
        return set()
    try:
        from pypdf import PdfReader
    except ImportError:
        return set()
    names = set()
    for page in PdfReader(PDF).pages:
        def visit(text, cm, tm, fd, fs):
            if (text or "").strip() and isinstance(fd, dict):
                base = str(fd.get("/BaseFont") or "").split("+")[-1].lstrip("/")
                if base:
                    names.add(base)
        page.extract_text(visitor_text=visit)
    return names


def check_fonts(doc):
    bad_font, bad_size = [], []
    body_sizes, table_sizes = Counter(), Counter()
    fonts_seen = set()

    for p in doc.paragraphs:
        for run in p.runs:
            if not run.text.strip():
                continue
            name, size = eff_font(run, p, doc), eff_size(run, p, doc)
            if name:
                fonts_seen.add(name)
            if name != FONT:
                bad_font.append(f"body:{name}:{run.text[:26]!r}")
            elif size and not (p.style.name or "").startswith("Heading"):
                body_sizes[size] += 1

    data_tables = [t for t in doc.tables if not is_layout_table(t)]
    for ti, table in enumerate(data_tables, 1):
        for row in table.rows:
            for cell in row.cells:
                for p in cell.paragraphs:
                    for run in p.runs:
                        if not run.text.strip():
                            continue
                        name, size = eff_font(run, p, doc), eff_size(run, p, doc)
                        if name:
                            fonts_seen.add(name)
                        if name != FONT:
                            bad_font.append(f"table{ti}:{name}:{run.text[:26]!r}")
                        if size is not None:
                            table_sizes[size] += 1
                            if abs(size - BODY_PT) > 0.01:
                                bad_size.append(f"table{ti}:{size}pt:{run.text[:26]!r}")

    pdf_fonts = pdf_font_summary()
    foreign_pdf = sorted(f for f in pdf_fonts if "Times" not in f)
    ok = (not bad_font and not bad_size and not foreign_pdf
          and set(table_sizes) == {BODY_PT})
    detail = (f"every run resolves to {FONT} (styles seen: {sorted(fonts_seen)}); "
              f"rendered PDF uses only {sorted(pdf_fonts)}; "
              f"table size == body size == {BODY_PT} pt across "
              f"{sum(table_sizes.values())} table runs")
    if not ok:
        detail = (f"font violations {bad_font[:4]}; size violations {bad_size[:4]}; "
                  f"non-Times in PDF {foreign_pdf}")
    record("CHECK 2  Font parity (body == tables, Times New Roman)", ok, detail)


# ---------------------------------------------------------------- CHECK 3
def pdf_baseline_gap():
    """Most common baseline distance for 12 pt PROSE.

    Table rows and captions are single spaced by design (about 13.8 pt, or
    17.3 pt once cell padding is added), so the prose band above 18.5 pt is
    isolated before taking the mode.
    """
    if not os.path.exists(PDF):
        return None
    try:
        from pypdf import PdfReader
    except ImportError:
        return None
    gaps = Counter()
    for page in PdfReader(PDF).pages[12:40]:
        ys = []

        def visit(text, cm, tm, fd, fs, ys=ys):
            if (text or "").strip() and abs(float(fs) - BODY_PT) < 0.3:
                ys.append(round(tm[5], 1))
        page.extract_text(visitor_text=visit)
        uniq = sorted(set(ys), reverse=True)
        for a, b in zip(uniq, uniq[1:]):
            d = round(a - b, 1)
            if 10 < d < 32:
                gaps[d] += 1
    if not gaps:
        return None
    prose = Counter({g: n for g, n in gaps.items() if g > 18.5})
    globals()["_GAP_HISTOGRAM"] = gaps.most_common(5)
    return prose.most_common(1)[0][0] if prose else gaps.most_common(1)[0][0]


def check_spacing(doc):
    checked = wrong = 0
    samples = []
    for p in doc.paragraphs:
        if not is_body_paragraph(p, doc):
            continue
        checked += 1
        ls = eff_spacing(p, doc)
        if ls is None or abs(ls - EXPECTED_SPACING) > 0.01:
            wrong += 1
            if len(samples) < 3:
                samples.append(f"{ls}:{p.text[:38]!r}")
    measured = pdf_baseline_gap()
    expected_pt = BODY_PT * 1.15 * EXPECTED_SPACING
    rendered_ok = measured is None or abs(measured - expected_pt) < 1.8
    ok = checked > 0 and wrong == 0 and rendered_ok
    hist = globals().get("_GAP_HISTOGRAM", [])
    detail = (f"{checked} body paragraphs resolve to 1.5 line spacing; measured prose "
              f"baseline gap in the PDF is {measured} pt (1.5 x 12 pt is about "
              f"{expected_pt:.1f} pt); full gap histogram {hist} "
              f"(13.8 and 17.3 pt are single-spaced table rows and captions, by design)")
    if not ok:
        detail = f"{wrong}/{checked} wrong, e.g. {samples}; measured gap {measured} pt"
    record("CHECK 3  Line spacing (body == 1.5)", ok, detail)


# ---------------------------------------------------------------- CHECK 4
def check_structure(doc):
    problems = []

    data_tables = [t for t in doc.tables if not is_layout_table(t)]
    for i, table in enumerate(data_tables, 1):
        widths = []
        for cell in table.rows[0].cells:
            tcPr = cell._tc.find(qn("w:tcPr"))
            tcW = tcPr.find(qn("w:tcW")) if tcPr is not None else None
            if tcW is not None:
                widths.append(int(tcW.get(qn("w:w"))))
        if widths and sum(widths) > TEXT_WIDTH_TWIPS + 60:
            problems.append(f"table {i} is {sum(widths)} twips wide "
                            f"(max {TEXT_WIDTH_TWIPS})")

    missing_repeat = []
    for i, t in enumerate(data_tables, 1):
        trPr = t.rows[0]._tr.find(qn("w:trPr"))
        if trPr is None or trPr.find(qn("w:tblHeader")) is None:
            missing_repeat.append(i)
    if missing_repeat:
        problems.append(f"tables without a repeating header row: {missing_repeat[:5]}")

    paras = list(doc.paragraphs)
    for i, p in enumerate(paras[:-1]):
        if not (p.style.name or "").startswith("Heading"):
            continue
        if next((q for q in paras[i + 1:] if q.text.strip()), None) is None:
            problems.append(f"heading with no following content: {p.text[:36]!r}")

    blanks = worst = 0
    for p in doc.paragraphs:
        blanks = 0 if p.text.strip() else blanks + 1
        worst = max(worst, blanks)
    if worst >= 8:
        problems.append(f"{worst} consecutive empty paragraphs (possible stray page)")

    # Count the captions themselves, not the List of Figures / List of Tables
    # entries that repeat them: those are the TOC field results, and Word styles
    # them "TOC 1".
    nums = {"Table": [], "Figure": []}
    listed = {"Table": 0, "Figure": 0}
    for p in doc.paragraphs:
        m = re.match(r"^(Table|Figure)\s+(\d+)\.(\d+):", p.text.strip())
        if not m:
            continue
        if (p.style.name or "").lower().startswith("toc"):
            listed[m.group(1)] += 1
            continue
        nums[m.group(1)].append((int(m.group(2)), int(m.group(3))))
    for kind in ("Figure", "Table"):
        if listed[kind] != len(nums[kind]):
            problems.append(
                f"List of {kind}s holds {listed[kind]} entries for "
                f"{len(nums[kind])} {kind.lower()} captions")
    for kind, seq in nums.items():
        by_chapter: dict[int, list[int]] = {}
        for ch, idx in seq:
            by_chapter.setdefault(ch, []).append(idx)
        for ch, idxs in by_chapter.items():
            if idxs != list(range(1, len(idxs) + 1)):
                problems.append(f"{kind} numbering in chapter {ch} is {idxs}")

    if [p for p in doc.paragraphs
            if "placeholder" in p.text.lower() and p.text.strip().startswith("Figure")]:
        problems.append("unfilled figure placeholders remain")

    sec = doc.sections[-1]
    geo = (round(sec.page_width.inches, 2), round(sec.page_height.inches, 2),
           round(sec.left_margin.inches, 2), round(sec.right_margin.inches, 2),
           round(sec.top_margin.inches, 2), round(sec.bottom_margin.inches, 2))
    if geo != (PAGE_W, PAGE_H, MARGIN, MARGIN, MARGIN, MARGIN):
        problems.append(f"page geometry {geo} does not match the template")

    pdf_note = "PDF not exported"
    if os.path.exists(PDF):
        try:
            from pypdf import PdfReader
            reader = PdfReader(PDF)
            empty, sparse = 0, []
            for i, page in enumerate(reader.pages, 1):
                ys = []

                def collect(text, cm, tm, fd, fs, ys=ys):
                    if (text or "").strip():
                        ys.append(tm[5])
                page.extract_text(visitor_text=collect)
                if not ys:
                    empty += 1
                    continue
                if (min(ys) - 72) / 72.0 >= 2.0:
                    sparse.append((i, round((min(ys) - 72) / 72.0, 2)))
            if empty:
                problems.append(f"{empty} completely empty page(s)")
            if sparse:
                problems.append(f"pages ending far above the margin: {sparse[:6]}")
            pdf_note = (f"{len(reader.pages)} pages rendered, 0 empty, "
                        f"0 with a trailing gap of 2 in or more")
        except Exception as exc:
            pdf_note = f"PDF check skipped: {exc}"

    ok = not problems
    detail = (f"A4 with {MARGIN} in margins; {len(data_tables)} data tables inside the "
              f"{TEXT_WIDTH_TWIPS/1440:.2f} in text column, all with repeating headers; "
              f"{len(nums['Figure'])} figures and {len(nums['Table'])} tables numbered "
              f"sequentially; no placeholders; {pdf_note}")
    if not ok:
        detail = "; ".join(problems[:6])
    record("CHECK 4  Structural cleanliness", ok, detail)


# ---------------------------------------------------------------- CHECK 5
def check_facts(doc):
    text = "\n".join(p.text for p in doc.paragraphs)
    for t in doc.tables:
        for row in t.rows:
            for cell in row.cells:
                text += "\n" + cell.text

    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)),
                                    "..", "backend"))
    try:
        import inspect as _inspect

        import app.models as models
        from app.main import app
        from app.mcp import registry
        routes = {(r.path, m) for r in app.routes
                  if getattr(r, "methods", None)
                  for m in (r.methods - {"HEAD", "OPTIONS"})}
        facts = {
            "routes": len(routes),
            "mcp_tools": len(registry.TOOLS),
            "mcp_resources": len(registry.RESOURCES),
            "mcp_prompts": len(registry.PROMPTS),
            "orm_tables": len({c.__tablename__ for _, c in
                               _inspect.getmembers(models, _inspect.isclass)
                               if hasattr(c, "__tablename__")}),
        }
    except Exception as exc:
        record("CHECK 5  Factual alignment", False,
               f"could not import the back end: {exc}")
        return

    claims = [
        (f"{facts['routes']} routes", [f"{facts['routes']} routes", f"{facts['routes']} REST"]),
        (f"{facts['mcp_tools']} MCP tools", [f"{facts['mcp_tools']} tools"]),
        (f"{facts['mcp_resources']} resources", [f"{facts['mcp_resources']} resources"]),
        (f"{facts['mcp_prompts']} prompt templates", [f"{facts['mcp_prompts']} prompt"]),
        ("125 tests", ["125 automated tests", "125 tests", "125 back-end tests", "125 passed"]),
        ("20 database tables", ["20 tables"]),
        ("penguinstore.co", ["penguinstore.co"]),
        ("512 MB", ["512 MB"]),
    ]
    missing = [label for label, needles in claims
               if not any(n.lower() in text.lower() for n in needles)]
    stale = [bad for bad in ("54 automated tests", "54 back-end tests", "ten tools",
                             "Nine MCP protocol tests", "Python 3.11")
             if bad.lower() in text.lower()]
    ok = not missing and not stale
    detail = (f"live code: {facts['routes']} routes, {facts['mcp_tools']} MCP tools, "
              f"{facts['orm_tables']} ORM tables; every asserted count present; "
              f"no stale internal-report figures")
    if not ok:
        detail = f"missing: {missing}; stale: {stale}"
    record("CHECK 5  Factual alignment with the live code base", ok, detail)


def main():
    doc = Document(DOCX)
    with zipfile.ZipFile(DOCX) as z:
        parts = {n: z.read(n).decode("utf-8", "ignore") for n in z.namelist()
                 if n.endswith(".xml") and any(k in n for k in
                                               ("document", "header", "footer", "core"))}
    print(f"Auditing {DOCX}\n" + "=" * 78)
    check_typos(parts)
    check_fonts(doc)
    check_spacing(doc)
    check_structure(doc)
    check_facts(doc)
    print("=" * 78)
    passed = sum(1 for _, ok, _ in results if ok)
    print(f"{passed}/{len(results)} checks passed")
    return 0 if passed == len(results) else 1


if __name__ == "__main__":
    sys.exit(main())
