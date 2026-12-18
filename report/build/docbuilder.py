"""Helpers that reproduce the NHCE mini project report layout with python-docx.

Layout taken from the department's sample report: US Letter, Calibri 12 body text at 1.5 line
spacing, justified with a first-line indent; a running header with the project name over a dark red
rule; a footer with "Department of CSE, NHCE" and the page number over the same rule; front matter
numbered I, II, III and chapters numbered 1, 2, 3.
"""

from __future__ import annotations

import re
from pathlib import Path

from docx import Document
from docx.enum.section import WD_SECTION
from docx.enum.table import WD_TABLE_ALIGNMENT
from docx.enum.text import WD_ALIGN_PARAGRAPH, WD_BREAK, WD_COLOR_INDEX, WD_TAB_ALIGNMENT
from docx.oxml import OxmlElement
from docx.oxml.ns import qn
from docx.shared import Inches, Pt, RGBColor

RULE_COLOUR = "8B1A1A"
BLACK = RGBColor(0, 0, 0)
NAVY = RGBColor(0x1F, 0x2A, 0x44)
HEADER_TEXT = "FORMVISION AI"


def _set_font(style_or_run_font, name: str, size: float | None = None, bold: bool | None = None, italic: bool | None = None, colour: RGBColor | None = BLACK):
    f = style_or_run_font
    f.name = name
    if size is not None:
        f.size = Pt(size)
    if bold is not None:
        f.bold = bold
    if italic is not None:
        f.italic = italic
    if colour is not None:
        f.color.rgb = colour


def _force_fonts(element, name: str):
    """Set every script slot and drop theme font and colour links, which otherwise win over our values."""
    rpr = element.get_or_add_rPr()
    fonts = rpr.find(qn("w:rFonts"))
    if fonts is None:
        fonts = OxmlElement("w:rFonts")
        rpr.insert(0, fonts)
    for attr in ("w:asciiTheme", "w:hAnsiTheme", "w:eastAsiaTheme", "w:cstheme"):
        fonts.attrib.pop(qn(attr), None)
    for attr in ("w:ascii", "w:hAnsi", "w:eastAsia", "w:cs"):
        fonts.set(qn(attr), name)
    colour = rpr.find(qn("w:color"))
    if colour is not None:
        for attr in ("w:themeColor", "w:themeShade", "w:themeTint"):
            colour.attrib.pop(qn(attr), None)


def _border(paragraph, side: str, size: int = 18, colour: str = RULE_COLOUR, space: int = 1):
    ppr = paragraph._p.get_or_add_pPr()
    borders = ppr.find(qn("w:pBdr"))
    if borders is None:
        borders = OxmlElement("w:pBdr")
        ppr.append(borders)
    edge = OxmlElement(f"w:{side}")
    edge.set(qn("w:val"), "single")
    edge.set(qn("w:sz"), str(size))
    edge.set(qn("w:space"), str(space))
    edge.set(qn("w:color"), colour)
    borders.append(edge)


def _shade(element_pr, fill: str):
    shd = OxmlElement("w:shd")
    shd.set(qn("w:val"), "clear")
    shd.set(qn("w:color"), "auto")
    shd.set(qn("w:fill"), fill)
    element_pr.append(shd)


def _field(paragraph, instruction: str, placeholder: str = "1", font: str | None = None, size: float | None = None):
    def run_with(child):
        run = paragraph.add_run()
        if font:
            _set_font(run.font, font, size)
        run._r.append(child)
        return run

    begin = OxmlElement("w:fldChar")
    begin.set(qn("w:fldCharType"), "begin")
    run_with(begin)
    instr = OxmlElement("w:instrText")
    instr.set(qn("xml:space"), "preserve")
    instr.text = instruction
    run_with(instr)
    sep = OxmlElement("w:fldChar")
    sep.set(qn("w:fldCharType"), "separate")
    run_with(sep)
    shown = paragraph.add_run(placeholder)
    if font:
        _set_font(shown.font, font, size)
    end = OxmlElement("w:fldChar")
    end.set(qn("w:fldCharType"), "end")
    run_with(end)


def _page_numbering(section, fmt: str, start: int = 1):
    sectpr = section._sectPr
    pg = sectpr.find(qn("w:pgNumType"))
    if pg is None:
        pg = OxmlElement("w:pgNumType")
        sectpr.append(pg)
    pg.set(qn("w:fmt"), fmt)
    pg.set(qn("w:start"), str(start))


class Report:
    def __init__(self, assets: Path):
        self.assets = assets
        self.doc = Document()
        self._figures: list[str] = []
        self._setup_page(self.doc.sections[0])
        self._setup_styles()
        self._header_footer(self.doc.sections[0])
        _page_numbering(self.doc.sections[0], "upperRoman")

    # ------------------------------------------------------------ setup

    def _setup_page(self, section):
        section.page_width, section.page_height = Inches(8.5), Inches(11)
        section.left_margin = section.right_margin = Inches(1)
        section.top_margin = section.bottom_margin = Inches(1)
        section.header_distance = section.footer_distance = Inches(0.5)

    def _setup_styles(self):
        styles = self.doc.styles
        normal = styles["Normal"]
        _set_font(normal.font, "Calibri", 12)
        _force_fonts(normal.element, "Calibri")
        normal.paragraph_format.line_spacing = 1.5
        normal.paragraph_format.space_after = Pt(6)

        for name, size, align, before, after in (("Heading 1", 16, WD_ALIGN_PARAGRAPH.CENTER, 0, 18), ("Heading 2", 14, WD_ALIGN_PARAGRAPH.LEFT, 14, 6), ("Heading 3", 12, WD_ALIGN_PARAGRAPH.LEFT, 10, 4)):
            style = styles[name]
            _set_font(style.font, "Calibri", size, bold=True, italic=False)
            _force_fonts(style.element, "Calibri")
            pf = style.paragraph_format
            pf.alignment = align
            pf.space_before, pf.space_after = Pt(before), Pt(after)
            pf.keep_with_next = True
            pf.line_spacing = 1.15

        bullet = styles["List Bullet"]
        _set_font(bullet.font, "Calibri", 12)
        _force_fonts(bullet.element, "Calibri")
        bullet.paragraph_format.line_spacing = 1.3
        bullet.paragraph_format.space_after = Pt(3)

        code = styles.add_style("Code Block", 1)
        code.base_style = normal
        _set_font(code.font, "Consolas", 9)
        _force_fonts(code.element, "Consolas")
        code.paragraph_format.line_spacing = 1.0
        code.paragraph_format.space_before = Pt(4)
        code.paragraph_format.space_after = Pt(8)
        code.paragraph_format.left_indent = Inches(0.15)
        _shade(code.element.get_or_add_pPr(), "F2F2F2")

        for toc_level in (1, 2):
            try:
                toc = styles[f"TOC {toc_level}"]
            except KeyError:
                toc = styles.add_style(f"TOC {toc_level}", 1)
            toc.base_style = normal
            toc.paragraph_format.line_spacing = 1.15
            toc.paragraph_format.space_after = Pt(2)
            toc.paragraph_format.left_indent = Inches(0 if toc_level == 1 else 0.4)
            _set_font(toc.font, "Calibri", 12, bold=toc_level == 1)

    def _header_footer(self, section):
        header = section.header.paragraphs[0]
        header.text = ""
        run = header.add_run(HEADER_TEXT)
        _set_font(run.font, "Calibri", 11, colour=BLACK)
        header.paragraph_format.space_after = Pt(0)
        header.paragraph_format.line_spacing = 1.0
        _border(header, "bottom")

        footer = section.footer.paragraphs[0]
        footer.text = ""
        footer.paragraph_format.line_spacing = 1.0
        _border(footer, "top", space=4)
        footer.paragraph_format.tab_stops.add_tab_stop(Inches(3.25), WD_TAB_ALIGNMENT.CENTER)
        label = footer.add_run("Department of CSE, NHCE\t")
        _set_font(label.font, "Times New Roman", 12)
        _field(footer, "PAGE", "1", font="Times New Roman", size=12)

    # ------------------------------------------------------------ text

    def _runs(self, paragraph, text: str, size: float | None = None, font: str = "Calibri"):
        """**bold**, `code` and [[placeholder]] markup; placeholders are highlighted for the student to fill."""
        for part in re.split(r"(\*\*[^*]+\*\*|`[^`]+`|\[\[[^\]]+\]\])", text):
            if not part:
                continue
            if part.startswith("**"):
                run = paragraph.add_run(part[2:-2])
                run.bold = True
            elif part.startswith("`"):
                run = paragraph.add_run(part[1:-1])
                _set_font(run.font, "Consolas", (size or 12) - 1.5)
                continue
            elif part.startswith("[["):
                run = paragraph.add_run(part[2:-2])
                run.font.highlight_color = WD_COLOR_INDEX.YELLOW
            else:
                run = paragraph.add_run(part)
            if size:
                run.font.size = Pt(size)
            if font != "Calibri":
                run.font.name = font

    def p(self, text: str, indent: bool = True, align=WD_ALIGN_PARAGRAPH.JUSTIFY):
        para = self.doc.add_paragraph()
        para.alignment = align
        if indent:
            para.paragraph_format.first_line_indent = Inches(0.5)
        self._runs(para, text)
        return para

    def bullets(self, items: list[str], keep_together: bool = False):
        for i, item in enumerate(items):
            para = self.doc.add_paragraph(style="List Bullet")
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            if keep_together and i < len(items) - 1:
                para.paragraph_format.keep_with_next = True
            self._runs(para, item)

    def steps(self, items: list[str]):
        """A numbered list written out, so numbering never runs on from an earlier list."""
        for n, item in enumerate(items, 1):
            para = self.doc.add_paragraph()
            para.alignment = WD_ALIGN_PARAGRAPH.JUSTIFY
            pf = para.paragraph_format
            pf.left_indent, pf.first_line_indent = Inches(0.5), Inches(-0.3)
            pf.line_spacing, pf.space_after = 1.3, Pt(3)
            self._runs(para, f"{n}.  {item}")

    def code(self, text: str):
        para = self.doc.add_paragraph(style="Code Block")
        para.add_run(text.strip("\n"))

    def table(self, header: list[str], rows: list[list[str]], widths: list[float], size: float = 10.5, centre_columns: tuple[int, ...] = ()):
        table = self.doc.add_table(rows=1, cols=len(header))
        table.style = "Table Grid"
        table.alignment = WD_TABLE_ALIGNMENT.CENTER
        for i, text in enumerate(header):
            cell = table.rows[0].cells[i]
            cell.width = Inches(widths[i])
            para = cell.paragraphs[0]
            para.paragraph_format.line_spacing, para.paragraph_format.space_after = 1.0, Pt(2)
            if i in centre_columns:
                para.alignment = WD_ALIGN_PARAGRAPH.CENTER
            self._runs(para, f"**{text}**", size=size)
            _shade(cell._tc.get_or_add_tcPr(), "D9D9D9")
        for row in rows:
            cells = table.add_row().cells
            for i, text in enumerate(row):
                cells[i].width = Inches(widths[i])
                para = cells[i].paragraphs[0]
                para.paragraph_format.line_spacing, para.paragraph_format.space_after = 1.0, Pt(2)
                if i in centre_columns:
                    para.alignment = WD_ALIGN_PARAGRAPH.CENTER
                self._runs(para, text, size=size)
        if len(rows) <= 8 or len(rows) <= 16 and size > 11:  # A short table stays on one page instead of leaving a row behind
            for row in table.rows[:-1]:
                for cell in row.cells:
                    for para in cell.paragraphs:
                        para.paragraph_format.keep_with_next = True
        tr_pr = table.rows[0]._tr.get_or_add_trPr()
        header_flag = OxmlElement("w:tblHeader")
        tr_pr.append(header_flag)
        self.doc.add_paragraph().paragraph_format.space_after = Pt(0)

    def h2(self, text: str):
        self.doc.add_paragraph(text, style="Heading 2")

    def h3(self, text: str):
        self.doc.add_paragraph(text, style="Heading 3")

    def chapter(self, number: int, title: str, first: bool = False):
        if first:
            section = self.doc.add_section(WD_SECTION.NEW_PAGE)
            _page_numbering(section, "decimal", 1)
        para = self.doc.add_paragraph(style="Heading 1")
        # The break belongs to the heading, so a full page before it never leaves a blank page.
        para.paragraph_format.page_break_before = not first
        para.add_run(f"CHAPTER {number}").add_break(WD_BREAK.LINE)
        para.add_run(title.upper())

    def front_heading(self, title: str, new_page: bool = False):
        """A front-matter title that also appears in the table of contents."""
        para = self.doc.add_paragraph(title, style="Heading 1")
        para.paragraph_format.page_break_before = new_page

    def page_break(self):
        self.doc.add_paragraph().add_run().add_break(WD_BREAK.PAGE)

    def figure(self, filename: str, caption: str, width: float = 6.0, new_page: bool = False):
        para = self.doc.add_paragraph()
        para.alignment = WD_ALIGN_PARAGRAPH.CENTER
        para.paragraph_format.keep_with_next = True
        para.paragraph_format.page_break_before = new_page
        para.paragraph_format.space_before = Pt(6)
        para.add_run().add_picture(str(self.assets / filename), width=Inches(width))
        cap = self.doc.add_paragraph()
        cap.alignment = WD_ALIGN_PARAGRAPH.CENTER
        cap.paragraph_format.space_after = Pt(12)
        run = cap.add_run(caption.upper())
        run.bold = True
        run.font.size = Pt(11)
        self._figures.append(caption.upper())

    def toc(self):
        para = self.doc.add_paragraph()
        _field(para, 'TOC \\o "1-2" \\h \\z \\u', "Right-click and choose Update Field to refresh this table.")

    @property
    def figures(self) -> list[str]:
        return list(self._figures)

    def save(self, path: Path):
        self.doc.save(str(path))
