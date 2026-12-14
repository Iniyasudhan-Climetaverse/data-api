"""
STEP 2 - CHECK QUESTIONS (MAPPING)

Links every question of the questionnaire to its data-file variables and fills in what the
validation script needs: type, base (who is asked), valid answers, special codes, number range.
Works for any questionnaire and data file: nothing here is written for one study.

How (most certain first):
  1. Questionnaire  services/questionnaire_parser.py finds ids, text, type tags, routing, options.
  2. Data file      variable families: exact name (Q1), multi-choice / grid (Q3_1, QC1C1, QA7_S1),
                    helper variables (_ORDC, _RAN, _PR, _SKIP ...) left out. Value labels give the
                    valid codes and the don't know / refused codes, and turn words in routing
                    ("HISPANIC=YES", "SHOW IF CAWI") into codes.
  3. The AI (OpenAI), only for what is still open: questions without variables, routing that could
     not be read, or a questionnaire whose layout was not recognised. It gets question text,
     variable names and labels only - never answers. What it suggests is marked "Check".

    Input : job (JobContext) - uses questionnaire_path and data_path
    Output: MappingResult
"""
from __future__ import annotations

import re
from pathlib import Path

from app.models.enums import QuestionType
from app.models.job import JobContext
from app.models.question import AnswerOption, Question
from app.models.results import MappingResult
from app.services import llm
from app.services.docx_reader import read_lines
from app.services.questionnaire_parser import ParsedQuestion, base_to_r, parse_questionnaire
from app.services.sav_reader import SavMeta, SavVariable, read_metadata

# Variable-name endings of helper variables (randomisation order, preload, timers ...): never answers.
HELPER_RE = re.compile(
    r"(_ORD[A-Z]*\d*|_RAN[DO]*\d*|_PR|_SKIP\d*|_DUM\d*|_TIMER?\d*|_FLAG\d*|_ORDER\d*|_ROT\d*|_SHOWN?\d*|_DISP\d*)$",
    re.IGNORECASE,
)
# Value labels that mean "no real answer": these codes are special codes, not answer options.
SPECIAL_LABEL_RE = re.compile(
    r"don.?t know|\bdk\b|refus|skipped|not asked|no answer|prefer not|implicit|web skip|\bn/?a\b|not applicable",
    re.IGNORECASE,
)
# Names in a condition that are not variables.
R_WORDS = {"c", "is", "na", "is.na", "in", "TRUE", "FALSE", "NA", "ALL"}
MAX_AI_CANDIDATES = 800


def _clean_text(text: str) -> str:
    """Drops HTML tags like <i><u> that questionnaires use for emphasis."""
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "", text)).strip()


def _code(value) -> float | str:
    """1.0 -> 1 (looks nicer), text codes stay text."""
    if isinstance(value, float) and value.is_integer():
        return int(value)
    return value


# ======== PASTE REAL CLASS BELOW THIS LINE ========
class QuestionMapper:
    """Builds the list of questions, each linked to its data variables."""

    def __init__(self, meta: SavMeta):
        self.meta = meta
        self.vars = meta.by_name()
        self.upper = {name.upper(): name for name in self.vars}
        self.notes: list[str] = []            # file-level notes for MappingResult.warnings

    # ---------------------------------------------------------------- variables of one question
    def family(self, qid: str, other_ids: set[str]) -> list[str]:
        """
        The data variables of question `qid`:
          exact name         QA1
          numbered family    Q3_1, Q3_2 / QC1C1, QC1C2 / QA7_S1 / QB8_1C1 (not QA10 for QA1)
          stem family        RACE_1 -> RACE_01, RACE_02 (when nothing else matched)
        Helper variables and variables that belong to another question id are left out.
        """
        exact = self.upper.get(qid.upper())
        if exact:
            return [exact]

        def members(stem: str, must_have_underscore: bool) -> list[str]:
            found = []
            for name in self.vars:
                up = name.upper()
                if not up.startswith(stem.upper()) or up == stem.upper():
                    continue
                rest = up[len(stem):]
                if stem[-1].isdigit() and rest[0].isdigit():
                    continue                                  # QA1 must not take QA10
                if must_have_underscore and not rest.startswith("_"):
                    continue
                if not re.search(r"\d", rest):
                    continue                                  # QB30A is its own question, not a member
                if HELPER_RE.search(up) or up in other_ids:
                    continue
                found.append(name)
            return found

        found = members(qid, must_have_underscore=False)
        if not found and re.search(r"_\d+$", qid):
            found = members(re.sub(r"_\d+$", "", qid), must_have_underscore=True)
        if not found:
            return []

        # Several shapes (e.g. QC1_1C1... and QC1C1...): keep the first set, note the other.
        shapes: dict[str, list[str]] = {}
        for name in found:
            shapes.setdefault(re.sub(r"\d+", "#", name.upper()[len(qid):]), []).append(name)
        groups = [g for g in shapes.values() if len(g) > 1] or list(shapes.values())
        if len(groups) > 1:
            kept, others = groups[0], [g[0] for g in groups[1:]]
            self.notes.append(f"{qid}: {len(groups)} sets of variables found; used {kept[0]}..., also in the data: {', '.join(others)}.")
            # Other-specify text variables (e.g. QC1_13_OPEN) are kept with the main set.
            texts = [n for g in groups[1:] for n in g if self.vars[n].type == "string"]
            return kept + texts
        return groups[0]

    # ---------------------------------------------------------------- type
    def _is_binary(self, v: SavVariable) -> bool:
        codes = {float(k) for k in v.value_labels if isinstance(k, (int, float))}
        return bool(codes) and codes <= {0.0, 1.0}

    def type_of(self, tag: str | None, names: list[str]) -> QuestionType:
        if tag == "DISPLAY":
            return QuestionType.DISPLAY
        variables = [self.vars[n] for n in names]
        answers = [v for v in variables if v.type != "string"] or variables
        if not variables:
            return QuestionType(tag) if tag else QuestionType.UNKNOWN
        many = len(answers) > 1
        binary = all(self._is_binary(v) for v in answers)
        if tag:
            if tag == "SR" and many:
                return QuestionType.GRID_MR if binary else QuestionType.GRID
            if tag == "GRID" and binary:
                return QuestionType.GRID_MR
            return QuestionType(tag)
        if not many:
            v = answers[0]
            if v.type == "string":
                return QuestionType.OE
            return QuestionType.SR if v.value_labels else QuestionType.NUM
        if all(v.type == "string" for v in answers):
            return QuestionType.OE
        return QuestionType.MR if binary else QuestionType.GRID

    # ---------------------------------------------------------------- codes
    def options_and_special(self, p: ParsedQuestion, names: list[str], qtype: QuestionType):
        special: set = set(p.extra_codes)
        options: list[AnswerOption] = []
        source = next((self.vars[n] for n in names if self.vars[n].type != "string" and self.vars[n].value_labels), None)
        if source is not None:
            special.update(source.missing_values)
            for code, label in source.value_labels.items():
                if SPECIAL_LABEL_RE.search(str(label)) or code in source.missing_values:
                    special.add(code)
                elif qtype not in (QuestionType.MR, QuestionType.GRID_MR):
                    options.append(AnswerOption(code=_code(code), label=str(label)))
        if not options:
            options = [AnswerOption(code=c, label=_clean_text(lab)) for c, lab in p.options]
        return options, sorted({_code(c) for c in special if isinstance(c, (int, float))})

    # ---------------------------------------------------------------- base
    def resolve_words(self, base_text: str) -> str:
        """'HISPANIC=YES' -> 'HISPANIC=1' and a bare 'CAWI' -> 'MODE_START=2', using the value labels."""
        def by_label(var: SavVariable, word: str):
            hits = [k for k, lab in var.value_labels.items() if str(lab).strip().lower() == word.strip().lower()]
            if not hits:
                hits = [k for k, lab in var.value_labels.items() if str(lab).strip().lower().startswith(word.strip().lower())]
            return _code(hits[0]) if len(hits) == 1 else None

        def swap(m: re.Match) -> str:
            var = self.vars.get(self.upper.get(m.group(1).upper(), ""))
            code = by_label(var, m.group(3)) if var else None
            return f"{m.group(1)}{m.group(2)}{code}" if code is not None else m.group(0)

        text = re.sub(r"\b([A-Za-z_]\w*)\s*(=|<>)\s*([A-Za-z][A-Za-z' ]*?)(?=\s+(?:AND|OR)\b|\)|$)", swap, base_text)
        word = text.strip()
        if re.fullmatch(r"[A-Za-z][A-Za-z ]*", word):           # just a word, e.g. "CAWI"
            hits = [(v.name, by_label(v, word)) for v in self.meta.variables if v.value_labels and by_label(v, word) is not None]
            if len(hits) == 1:
                return f"{hits[0][0]}={hits[0][1]}"
        return text

    def base_of(self, p: ParsedQuestion) -> tuple[str, list[str]]:
        """The base in R and its warnings."""
        if not p.base_text:
            return "ALL", []
        r = p.base_r if not p.warnings else base_to_r(self.resolve_words(p.base_text))
        if r is None:
            return "ALL", [f"Routing '{p.base_text}' could not be turned into R. Please write the base."]
        missing = [name for name in re.findall(r"\b[A-Za-z_][A-Za-z0-9_.]*\b", r)
                   if name not in R_WORDS and not re.fullmatch(r"\d+", name) and name.upper() not in self.upper]
        if missing:
            return r, [f"The base uses {', '.join(sorted(set(missing)))}, which is not in the data file."]
        return r, []

    # ---------------------------------------------------------------- all questions
    def build(self, parsed: list[ParsedQuestion]) -> list[Question]:
        ids = {p.id.upper() for p in parsed}
        questions: list[Question] = []
        for order, p in enumerate(parsed, start=1):
            names = [] if p.type == "DISPLAY" else self.family(p.id, ids - {p.id.upper()})
            qtype = self.type_of(p.type, names)
            options, special = self.options_and_special(p, names, qtype)
            base, warnings = self.base_of(p)
            if qtype != QuestionType.DISPLAY and not names:
                warnings.append("No data variable found for this question.")
            if qtype == QuestionType.UNKNOWN:
                warnings.append("No question type tag found, and the data file does not show the type.")
            questions.append(Question(
                id=p.id,
                order=order,
                text=_clean_text(p.text),
                type=qtype,
                variables=names,
                base=base,
                options=options,
                special_codes=special,
                valid_range=list(p.number_range) if p.number_range and qtype == QuestionType.NUM else None,
                max_choices=p.max_choices,
                warnings=warnings,
            ))
        return questions

    def unused_variables(self, questions: list[Question]) -> list[str]:
        used = {n for q in questions for n in q.variables}
        return [n for n in self.vars if n not in used and not HELPER_RE.search(n)]


class AiHelper:
    """Asks OpenAI about what the rules could not decide. Gets text, names and labels - never answers."""

    def __init__(self, meta: SavMeta):
        self.meta = meta
        self.vars = meta.by_name()

    def _variables_payload(self, names: list[str], words: str) -> list[dict]:
        """Candidate variables (name + label), the ones sharing most words with the questions first."""
        wanted = set(re.findall(r"[a-z]{4,}", words.lower()))
        def score(n: str) -> int:
            return len(wanted & set(re.findall(r"[a-z]{4,}", self.vars[n].label.lower())))
        ranked = sorted(names, key=score, reverse=True)[:MAX_AI_CANDIDATES]
        return [{"name": n, "label": self.vars[n].label[:120]} for n in ranked]

    def fill_gaps(self, questions: list[Question], unused: list[str]) -> list[str]:
        """Suggests variables for questions without any, and R for unread routing. Returns notes."""
        open_vars = [q for q in questions if q.type != QuestionType.DISPLAY and not q.variables]
        open_bases = [q for q in questions if any(w.startswith("Routing") for w in q.warnings)]
        if not open_vars and not open_bases:
            return []
        payload = {
            "questions_without_variables": [{"id": q.id, "text": q.text[:300], "type": q.type.value} for q in open_vars],
            "routing_to_translate": [{"id": q.id, "routing": next(w for w in q.warnings if w.startswith("Routing"))} for q in open_bases],
            "unused_variables": self._variables_payload(unused, " ".join(q.text for q in open_vars)),
        }
        task = (
            "1. For each question in questions_without_variables, pick the variables from unused_variables that hold "
            "its answers (by name and label). 2. For each item in routing_to_translate, write the routing as an R "
            "condition on data variables (use ==, %in%, &, |, is.na). Reply as JSON: "
            '{"variables": [{"id": "...", "variables": ["..."]}], "bases": [{"id": "...", "r": "..."}]}'
        )
        answer = llm.ask_json(task, payload)
        by_id = {q.id: q for q in questions}
        known = set(self.vars)
        done = 0
        for item in answer.get("variables", []) or []:
            q = by_id.get(str(item.get("id")))
            names = [n for n in item.get("variables", []) or [] if n in known]
            if q is not None and names and not q.variables:
                q.variables = names
                q.warnings = [w for w in q.warnings if not w.startswith("No data variable")]
                q.warnings.append(f"Variables suggested by the AI ({', '.join(names[:6])}). Please check.")
                done += 1
        for item in answer.get("bases", []) or []:
            q = by_id.get(str(item.get("id")))
            r = str(item.get("r") or "").strip()
            if q is not None and r:
                q.base = r
                q.warnings = [w for w in q.warnings if not w.startswith("Routing")]
                q.warnings.append(f"Base written by the AI: {r}. Please check.")
                done += 1
        return [f"The AI ({llm.model_name()}) filled in {done} open item(s). They are marked “Check”."] if done else []

    def find_questions(self, lines_text: list[str]) -> list[ParsedQuestion]:
        """When the layout was not recognised at all: the AI lists the questions from the questionnaire text."""
        text = "\n".join(lines_text)[:120_000]
        answer = llm.ask_json(
            "List every question of this questionnaire in order. Reply as JSON: "
            '{"questions": [{"id": "...", "text": "...", "type": "SR|MR|NUM|OE|GRID|DISPLAY", "routing": "..."}]}',
            {"questionnaire_text": text},
        )
        found = []
        for item in answer.get("questions", []) or []:
            qid = str(item.get("id") or "").strip()
            if not qid:
                continue
            qtype = str(item.get("type") or "").upper()
            routing = str(item.get("routing") or "").strip()
            p = ParsedQuestion(id=qid, text=str(item.get("text") or ""),
                               type=qtype if qtype in QuestionType.__members__ else None, base_text=routing)
            r = base_to_r(routing) if routing else "ALL"
            if r is None:
                p.warnings.append("unread")
            else:
                p.base_r = r
            found.append(p)
        return found
# ======== PASTE REAL CLASS ABOVE THIS LINE ========


def run(job: JobContext) -> MappingResult:
    """The ONLY function the routes call for step 2. Keep its name, inputs and output."""
    meta = read_metadata(job.data_path)                 # metadata only: no answers
    lines = read_lines(job.questionnaire_path)
    parsed = parse_questionnaire(lines, meta.names())

    notes: list[str] = []
    ai = AiHelper(meta)
    if not parsed.questions:
        if llm.llm_available():
            try:
                parsed.questions = ai.find_questions([line.text for line in lines if line.colour == parsed.main_colour])
                notes.append(f"The questionnaire layout was not recognised; the AI listed {len(parsed.questions)} questions.")
            except llm.LlmError as e:
                notes.append(str(e))
        else:
            notes.append("No questions found in the questionnaire and no AI key is set (OPENAI_API_KEY).")

    mapper = QuestionMapper(meta)
    questions = mapper.build(parsed.questions)
    unused = mapper.unused_variables(questions)

    open_items = any(w.startswith(("No data variable", "Routing")) for q in questions for w in q.warnings)
    if open_items:
        if llm.llm_available():
            try:
                notes += ai.fill_gaps(questions, unused)
                unused = mapper.unused_variables(questions)
            except llm.LlmError as e:
                notes.append(str(e))
        else:
            notes.append("Some questions are still open. Set OPENAI_API_KEY in backend/.env to let the AI suggest them.")

    if unused:
        notes.append(
            f"{len(unused)} data variable(s) are not linked to any question (system, derived or helper variables): "
            f"{', '.join(unused[:12])}{' ...' if len(unused) > 12 else ''}."
        )

    return MappingResult(
        job_id=job.job_id,
        questions=questions,
        warnings=mapper.notes + notes,
        placeholder=False,
    )
