"""
Finds the questions in any Word questionnaire.

    parse_questionnaire(lines, data_names=None) -> ParseResult

It does NOT assume one fixed layout. Instead:

  1. Question ids: tries every pattern in ID_PATTERNS ("QA1." on its own line, "Q1. How old ...",
     "S2) ...") and, when the data file is known, any line that IS a variable name of the data file.
     The way that finds the most questions wins.
  2. Main language: the colour most plain lines are written in. Lines in other colours
     (translations, notes) are never used as question text or answer options.
  3. For each question it reads, from the lines around the id:
       type tag     [SP] [MP] [NUMBOX ...] [GRID] [DISPLAY] ... (see TYPE_TAGS), or "select all that apply"
       base         SHOW IF / ASK IF / DISPLAY IF ...  -> turned into R by base_to_r()
       options      "RESPONSE OPTIONS:" list, or numbered lines "1. Yes" / "1 Yes" / "1=Yes"
       number range [NUMBOX ACCEPT 0-100, 998], [RANGE 1-10], [0-100]

Anything it cannot read becomes a warning on that question, so a person (or the AI in step 2) can check it.
To support a new layout, add a pattern to ID_PATTERNS or a word to TYPE_TAGS: no other change needed.
"""
from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

from app.services.docx_reader import Line

# ---------------------------------------------------------------- the layout rules (edit these)

# How a question id can be written. (name, regex). Group 1 = id, optional group 2 = question text on the same line.
ID_PATTERNS: list[tuple[str, re.Pattern]] = [
    ("id on its own line, e.g. 'QA1.'", re.compile(r"^([A-Za-z][A-Za-z0-9_]{0,40})[.:]$")),
    ("id then text, e.g. 'Q1. How old are you?'", re.compile(r"^([A-Za-z]{1,8}\d+[A-Za-z0-9_]*)\s*[.):]\s+(\S.{2,})$")),
]

# The id patterns must find at least this many questions, else data-file names are tried.
MIN_QUESTIONS = 5

# Words that end with "." on their own line but are never question ids.
NOT_IDS = {
    "NOTE", "NOTES", "TERMINATE", "TERM", "END", "DISPLAY", "SPACE", "PAGE", "BREAK", "INTRO", "CONTINUE",
    "YES", "NO", "MALE", "FEMALE", "OTHER", "NONE", "OK", "THANKS", "SECTION", "START", "DATE", "INSTRUCTIONS",
}

# Tag word (inside [...]) -> question type. Longest match first is not needed: we test whole words.
TYPE_TAGS: dict[str, str] = {
    "SP": "SR", "SR": "SR", "SINGLE": "SR", "SINGLE PUNCH": "SR", "RADIO": "SR", "DROPDOWN": "SR", "DROP DOWN": "SR",
    "MP": "MR", "MR": "MR", "MULTI": "MR", "MULTIPLE": "MR", "MULTI PUNCH": "MR", "CHECKBOX": "MR", "SELECT ALL": "MR",
    "NUMBOX": "NUM", "NUMERIC": "NUM", "NUMBER": "NUM", "NUM": "NUM",
    "TEXTBOX": "OE", "TEXT BOX": "OE", "OPEN": "OE", "OPEN END": "OE", "OE": "OE", "VERBATIM": "OE",
    "GRID": "GRID", "MATRIX": "GRID", "GRID SP": "GRID", "GRID MP": "GRID_MR", "MP GRID": "GRID_MR",
    "DISPLAY": "DISPLAY", "INFO": "DISPLAY", "TEXT ONLY": "DISPLAY", "SCREEN": "DISPLAY",
}

BASE_RE = re.compile(r"\b(?:SHOW|ASK|DISPLAY|BASE)\s*(?:ONLY\s+)?IF\b\s*:?\s*(.+)", re.IGNORECASE)
OPTIONS_HEADER_RE = re.compile(r"^(RESPONSE OPTIONS|RESPONSES|ANSWER OPTIONS|OPTIONS|CODES)\s*:?$", re.IGNORECASE)
OPTION_RE = re.compile(r"^(-?\d{1,4})\s*[.)=:\-–]?\s+(\S.*)$")
RANGE_RES = [
    re.compile(r"ACCEPT\s+(-?\d+)\s*[-–]\s*(-?\d+)\s*((?:,\s*-?\d+\s*)*)", re.IGNORECASE),
    re.compile(r"RANGE\s*:?\s*(-?\d+)\s*[-–]\s*(-?\d+)\s*((?:,\s*-?\d+\s*)*)", re.IGNORECASE),
    re.compile(r"^\[(-?\d+)\s*[-–]\s*(-?\d+)\]"),
]
MAX_CHOICES_RE = re.compile(r"(?:SELECT|CHOOSE|PICK|MARK)\s+(?:UP\s+TO|AT\s+MOST|MAX(?:IMUM)?)\s+(\d+)", re.IGNORECASE)
SELECT_ALL_RE = re.compile(r"select all that apply|check all that apply|select one or more|mark all", re.IGNORECASE)
BRACKET_RE = re.compile(r"\[([^\[\]]+)\]")


# ---------------------------------------------------------------- results
@dataclass
class ParsedQuestion:
    id: str
    text: str
    type: str | None = None                 # SR / MR / NUM / OE / GRID / GRID_MR / DISPLAY, None = not stated
    type_tag: str = ""                      # the tag as written, e.g. "NUMBOX ACCEPT 0-100, 998"
    base_text: str = ""                     # e.g. "PANEL_TYPE=20-29"
    base_r: str = "ALL"                     # e.g. "PANEL_TYPE %in% 20:29"
    options: list[tuple[int, str]] = field(default_factory=list)
    number_range: tuple[int, int] | None = None
    extra_codes: list[int] = field(default_factory=list)     # e.g. 998 in "ACCEPT 0-100, 998"
    max_choices: int | None = None          # e.g. 3 in "[MP, SELECT UP TO 3]"
    warnings: list[str] = field(default_factory=list)


@dataclass
class ParseResult:
    questions: list[ParsedQuestion]
    layout: str                             # which id pattern was used
    main_colour: str
    warnings: list[str] = field(default_factory=list)


# ---------------------------------------------------------------- base (routing) -> R
_CLAUSE_RE = re.compile(
    r"^\s*([A-Za-z_][A-Za-z0-9_.]*)\s*(==|=|<>|!=|>=|<=|>|<|\bNE\b|\bEQ\b|\bIN\b)\s*\(?\s*([A-Za-z0-9_.,\-–\s]+?)\s*\)?\s*$",
    re.IGNORECASE,
)


def _values_to_r(text: str) -> str | None:
    """ "1" -> 1, "1,2" -> c(1, 2), "20-29" -> 20:29, "1-3, 5" -> c(1:3, 5). None if not numbers."""
    parts = [p.strip() for p in re.split(r",|\bOR\b", text, flags=re.IGNORECASE) if p.strip()]
    out = []
    for part in parts:
        m = re.fullmatch(r"(-?\d+(?:\.\d+)?)\s*[-–]\s*(-?\d+(?:\.\d+)?)", part)
        if m:
            out.append(f"{m.group(1)}:{m.group(2)}")
        elif re.fullmatch(r"-?\d+(?:\.\d+)?", part):
            out.append(part)
        else:
            return None
    if not out:
        return None
    return out[0] if len(out) == 1 else f"c({', '.join(out)})"


def base_to_r(base_text: str) -> str | None:
    """
    Turns a routing condition into R. A note after the condition, e.g. "QAA2=1 (WORKING>1 job)", is dropped:
    first the plain way, and if that fails again with notes that look like logic but also hold words.
    """
    return _base_to_r(base_text, False) or _base_to_r(base_text, True)


def _base_to_r(base_text: str, drop_wordy_logic: bool) -> str | None:
    """
    Turns a routing condition into R, e.g.
        "Q1=1,2"                    -> "Q1 %in% c(1, 2)"
        "PANEL_TYPE=20-29 AND S2<>3" -> "PANEL_TYPE %in% 20:29 & S2 != 3"
    Returns None when it cannot be read (then a person checks it).
    """
    text = base_text.strip().rstrip("]").strip()
    # A bracket with ordinary words and no "VARIABLE=number" inside, e.g. "(Working 1 job)", is a note
    # for people, not logic. Brackets like "(S_RACETH=4 OR HISPAN=2)" are kept.
    def _drop_note(m: re.Match) -> str:
        inside = m.group(1)
        is_logic = re.search(r"\b[A-Z_][A-Z0-9_]*\s*(=|<>|<=|>=|<|>|!=)\s*-?\d", inside)
        wordy = re.search(r"[a-z]{3,}", inside)
        no_test = re.search(r"[A-Za-z]", inside) and not re.search(r"=|<|>", inside)   # "(NOT RETIRED)": words only
        return " " if no_test or (wordy and (not is_logic or drop_wordy_logic)) else m.group(0)
    text = re.sub(r"\(([^()]*)\)", _drop_note, text).strip()
    text = re.sub(r"\bIF\s+", "", text, flags=re.IGNORECASE)
    if not text or text.upper() in ("ALL", "EVERYONE", "ALL RESPONDENTS"):
        return "ALL"
    # Brackets used for grouping become their own pieces; "IN (1,2)" keeps its brackets.
    text = re.sub(r"\b(IN)\s*\(([\d.,\s\-–]+)\)", r"\1 \2", text, flags=re.IGNORECASE)
    text = text.replace("(", " ( ").replace(")", " ) ")
    raw = [p for p in re.split(r"\s*\b(AND|OR)\b\s*|\s*(&&?|\|\|?)\s*|\s*([()])\s*", text, flags=re.IGNORECASE)
           if p and p.strip()]

    # "QA3=4 OR 5": a piece that is only values belongs to the clause before it.
    pieces: list[str] = []
    for piece in raw:
        if pieces and re.fullmatch(r"[\d.,\-–\s]+", piece) and len(pieces) >= 2 and pieces[-1].upper() in ("OR", "|", "||"):
            pieces.pop()
            pieces[-1] = pieces[-1] + "," + piece
        else:
            pieces.append(piece.strip())

    r_parts: list[str] = []
    for piece in pieces:
        word = piece.upper()
        if word in ("AND", "&", "&&"):
            r_parts.append("&")
            continue
        if word in ("OR", "|", "||"):
            r_parts.append("|")
            continue
        if piece in ("(", ")"):
            r_parts.append(piece)
            continue
        missing = re.fullmatch(r"(NOT\s+)?MISSING\s+([A-Za-z_][A-Za-z0-9_.]*)", piece, flags=re.IGNORECASE)
        if missing:
            r_parts.append(f"{'!' if missing.group(1) else ''}is.na({missing.group(2)})")
            continue
        m = _CLAUSE_RE.match(piece)
        if not m:
            return None
        var, op, values = m.group(1), m.group(2).upper(), m.group(3)
        r_values = _values_to_r(values)
        if r_values is None:
            return None
        many = ":" in r_values or r_values.startswith("c(")
        if op in ("=", "==", "EQ", "IN"):
            r_parts.append(f"{var} %in% {r_values}" if many else f"{var} == {r_values}")
        elif op in ("<>", "!=", "NE"):
            r_parts.append(f"!({var} %in% {r_values})" if many else f"{var} != {r_values}")
        else:
            if many:
                return None
            r_parts.append(f"{var} {op} {r_values}")
    if not r_parts or r_parts[0] in ("&", "|") or r_parts[-1] in ("&", "|") or r_parts.count("(") != r_parts.count(")"):
        return None
    return " ".join(r_parts).replace("( ", "(").replace(" )", ")")


# ---------------------------------------------------------------- helpers
def _is_instruction(text: str) -> bool:
    """Programming notes: [ ... ], #[ ... ], or a line written fully in capitals."""
    t = text.strip()
    if t.startswith("[") or t.startswith("#["):
        return True
    letters = [c for c in t if c.isalpha()]
    return len(letters) >= 4 and all(c.isupper() for c in letters)


def _main_colour(lines: list[Line], id_lines: list[int]) -> str:
    """The colour of the main language: the colour of the first plain line after each question id
    (questions start with their text in the main language; translations come after)."""
    votes = []
    for i in id_lines:
        nxt = next((line for line in lines[i + 1:i + 8] if not _is_instruction(line.text)), None)
        if nxt is not None:
            votes.append(nxt.colour)
    if not votes:
        votes = [line.colour for line in lines if not _is_instruction(line.text)]
    return Counter(votes).most_common(1)[0][0] if votes else ""


def _stem(name: str) -> str:
    """The question part of a variable name: QC1C3 -> QC1, Q3_1 -> Q3, RACE_01 -> RACE."""
    m = re.match(r"^([A-Za-z]+\d+[A-Za-z]?)(?:_|C\d|$)", name)
    if m:
        return m.group(1)
    return re.split(r"_\d", name)[0]


def _find_ids(lines: list[Line], data_names: list[str] | None) -> tuple[str, dict[int, tuple[str, str]]]:
    """Index of each question-id line -> (id, text on the same line). Picks the pattern that finds most."""
    best_name, best = "none", {}
    for name, pattern in ID_PATTERNS:
        found: dict[int, tuple[str, str]] = {}
        for i, line in enumerate(lines):
            m = pattern.match(line.text)
            if m and m.group(1).upper() not in NOT_IDS:
                found[i] = (m.group(1), m.group(2) if m.lastindex and m.lastindex >= 2 else "")
        if len(found) > len(best):
            best_name, best = name, found

    if data_names and len(best) < MIN_QUESTIONS:
        # Fallback: any short line that IS a variable name (or a variable's stem) of the data file.
        known = {n.upper() for n in data_names} | {_stem(n).upper() for n in data_names}
        found = {}
        for i, line in enumerate(lines):
            word = line.text.strip().rstrip(".:").strip()
            if 1 <= len(word) <= 40 and " " not in word and word.upper() in known and word.upper() not in NOT_IDS:
                found[i] = (word, "")
        if len(found) > len(best):
            best_name, best = "line equal to a data-file variable name", found
    return best_name, best


def _type_from_tags(tags: list[str]) -> tuple[str | None, str]:
    for tag in tags:
        head = re.split(r"[:\s]+ACCEPT|\s+\d|[,(]", tag.upper())[0].strip()
        words = head.split()
        for size in (2, 1):
            key = " ".join(words[:size])
            if key in TYPE_TAGS:
                return TYPE_TAGS[key], tag
    return None, ""


def _number_range(texts: list[str]) -> tuple[tuple[int, int] | None, list[int]]:
    for text in texts:
        for pattern in RANGE_RES:
            m = pattern.search(text)
            if m:
                extra = [int(x) for x in re.findall(r"-?\d+", m.group(3) or "")] if m.lastindex and m.lastindex >= 3 else []
                return (int(m.group(1)), int(m.group(2))), extra
    return None, []


# ---------------------------------------------------------------- main
def parse_questionnaire(lines: list[Line], data_names: list[str] | None = None) -> ParseResult:
    layout, ids = _find_ids(lines, data_names)
    main = _main_colour(lines, sorted(ids))
    starts = sorted(ids)
    questions: list[ParsedQuestion] = []

    for n, start in enumerate(starts):
        qid, inline_text = ids[start]
        end = starts[n + 1] if n + 1 < len(starts) else len(lines)
        prev_end = starts[n - 1] + 1 if n > 0 else 0

        # Lines just before the id that are instructions (type tag, SHOW IF, ...), up to 8 back.
        before: list[str] = []
        j = start - 1
        while j >= prev_end and len(before) < 8 and _is_instruction(lines[j].text):
            before.insert(0, lines[j].text)
            j -= 1
        block = lines[start + 1:end]
        # Instruction lines at the very end of a block ([SP], SHOW IF ...) belong to the NEXT question.
        while n + 1 < len(starts) and block and _is_instruction(block[-1].text):
            block = block[:-1]

        tags = [t for text in before + [b.text for b in block[:6]] for t in BRACKET_RE.findall(text)]
        tags += [text.lstrip("#").strip("[] ") for text in before if text.lstrip("#").startswith("[")]

        q = ParsedQuestion(id=qid, text=inline_text)

        # Question text: the first plain lines in the main colour.
        if not q.text:
            text_lines = []
            for b in block:
                if b.colour != main or _is_instruction(b.text) or OPTIONS_HEADER_RE.match(b.text) or OPTION_RE.match(b.text):
                    if text_lines:
                        break
                    continue
                text_lines.append(b.text)
                if len(text_lines) == 3:
                    break
            q.text = " ".join(text_lines)

        # Type.
        q.type, q.type_tag = _type_from_tags(tags)
        if q.type is None and SELECT_ALL_RE.search(q.text):
            q.type = "MR"

        # Most answers allowed, e.g. "[MP, SELECT UP TO 3]" or "Select up to 3."
        for text in [q.type_tag, q.text] + before:
            m = MAX_CHOICES_RE.search(text or "")
            if m:
                q.max_choices = int(m.group(1))
                break

        # Base.
        for text in before + [b.text for b in block[:3]]:
            m = BASE_RE.search(text)
            if m:
                q.base_text = m.group(1).split("]")[0].strip()
                r = base_to_r(q.base_text)
                if r is None:
                    q.base_r = "ALL"
                    q.warnings.append(f"Base '{q.base_text}' could not be turned into R. Please check.")
                else:
                    q.base_r = r
                break

        # Number range.
        q.number_range, q.extra_codes = _number_range([q.type_tag] + before + [b.text for b in block[:12]])
        if q.number_range and q.type is None:
            q.type = "NUM"

        # Answer options: after a "RESPONSE OPTIONS" line, else numbered lines; main colour only.
        header = next((k for k, b in enumerate(block) if OPTIONS_HEADER_RE.match(b.text)), None)
        candidates = block[header + 1:] if header is not None else block
        code = 0
        for b in candidates:
            if b.colour != main:
                if q.options:
                    break                       # a translation or a note after the list: list is over
                continue
            if _is_instruction(b.text):
                continue
            m = OPTION_RE.match(b.text)
            if m:
                code = int(m.group(1))
                q.options.append((code, m.group(2).strip()))
            elif header is not None and len(b.text) <= 120:
                code += 1                       # unnumbered list after the header: 1, 2, 3 ...
                q.options.append((code, b.text))
            elif q.options:
                break

        questions.append(q)

    warnings = []
    if not questions:
        warnings.append("No questions found. The layout was not recognised; the AI will try in step 2.")
    return ParseResult(questions=questions, layout=layout, main_colour=main, warnings=warnings)
