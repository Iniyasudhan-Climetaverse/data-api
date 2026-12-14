"""
Reads any Word questionnaire (.docx) into a simple list of lines, in document order.

Each line knows its text and a few layout facts the parser uses:
    colour     text colour of the line ("" = automatic/black)
    style      Word paragraph style name
    bold       True if all the text is bold
    in_table   True if it comes from a table cell

Tables are read cell by cell (left to right, top to bottom), so questions written
inside tables are not lost.
"""
from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path

from docx import Document
from docx.table import Table
from docx.text.paragraph import Paragraph


@dataclass
class Line:
    text: str
    colour: str = ""
    style: str = ""
    bold: bool = False
    in_table: bool = False


def _colour_of(p: Paragraph) -> str:
    """The colour of the first run that has text and a set colour, else ""."""
    for run in p.runs:
        if run.text.strip():
            font_colour = run.font.color
            if font_colour is not None and font_colour.type is not None and font_colour.rgb is not None:
                return str(font_colour.rgb)
            return ""
    return ""


def _bold(p: Paragraph) -> bool:
    runs = [r for r in p.runs if r.text.strip()]
    return bool(runs) and all(r.bold for r in runs)


def _line(p: Paragraph, in_table: bool, style_names: dict[str, str]) -> Line:
    return Line(
        text=p.text.strip(),
        colour=_colour_of(p),
        style=style_names.get(p._p.style or "", "Normal"),     # fast: p.style looks the style up every time
        bold=_bold(p),
        in_table=in_table,
    )


def read_lines(path: Path) -> list[Line]:
    """All non-empty lines of the document, in order (paragraphs and table cells)."""
    document = Document(str(path))
    style_names = {s.style_id: s.name for s in document.styles}
    lines: list[Line] = []
    for block in document.element.body.iterchildren():
        tag = block.tag.rsplit("}", 1)[-1]
        if tag == "p":
            line = _line(Paragraph(block, document), False, style_names)
            if line.text:
                lines.append(line)
        elif tag == "tbl":
            for row in Table(block, document).rows:
                seen = set()
                for cell in row.cells:
                    if id(cell._tc) in seen:            # merged cells repeat: read once
                        continue
                    seen.add(id(cell._tc))
                    for p in cell.paragraphs:
                        line = _line(p, True, style_names)
                        if line.text:
                            lines.append(line)
    return lines
