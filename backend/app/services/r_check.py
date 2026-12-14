"""
Quick checks of R code before it goes into a script (R itself is not needed).

    check_r(code)                 -> list of problems ([] = looks fine)
    unsafe_calls(code)            -> R commands that must never come from the AI
    names_used(code)              -> the variable-like names in a piece of R

This is not a full R parser: it catches the usual mistakes (a bracket or quote not closed,
an unsafe command). The person still reviews and runs the script in their own R.
"""
from __future__ import annotations

import re

PAIRS = {")": "(", "]": "[", "}": "{"}

# Commands an AI-written check must never use: they change files, run programs or load other code.
UNSAFE = [
    "system", "system2", "shell", "unlink", "file.remove", "file.rename", "download.file", "source",
    "setwd", "Sys.setenv", "install.packages", "remove.packages", "q", "quit", "eval", "parse",
    "writeLines", "saveRDS", "write.csv", "sink", "options",
]
_UNSAFE_RE = re.compile(r"(?<![A-Za-z0-9_.])(" + "|".join(re.escape(u) for u in UNSAFE) + r")\s*\(")

R_KEYWORDS = {
    "if", "else", "for", "in", "function", "return", "TRUE", "FALSE", "NA", "NULL", "c", "is.na", "is",
    "na", "nrow", "ncol", "sum", "rowSums", "any", "all", "which", "length", "sapply", "lapply", "trimws",
    "nchar", "as.numeric", "as.character", "with", "is_blank", "add_issue", "asked", "d", "ids", "Inf",
    "rep", "max", "min", "mean", "abs", "round", "paste", "paste0", "grepl", "unique", "duplicated", "apply",
}


def _strip_strings_and_comments(code: str) -> tuple[str, list[str]]:
    """Code with string contents and comments blanked out, plus problems with quotes."""
    out, problems = [], []
    for n, line in enumerate(code.split("\n"), start=1):
        buf, quote = [], ""
        i = 0
        while i < len(line):
            ch = line[i]
            if quote:
                if ch == "\\":
                    i += 2
                    continue
                if ch == quote:
                    quote = ""
                    buf.append(ch)
                else:
                    buf.append(" ")
            elif ch in "\"'":
                quote = ch
                buf.append(ch)
            elif ch == "#":
                break
            else:
                buf.append(ch)
            i += 1
        if quote:
            problems.append(f"line {n}: a quote ({quote}) is not closed")
        out.append("".join(buf))
    return "\n".join(out), problems


def check_r(code: str) -> list[str]:
    """Problems found in `code` ([] = looks fine)."""
    plain, problems = _strip_strings_and_comments(code)
    stack: list[tuple[str, int]] = []
    for n, line in enumerate(plain.split("\n"), start=1):
        for ch in line:
            if ch in "([{":
                stack.append((ch, n))
            elif ch in ")]}":
                if not stack or stack[-1][0] != PAIRS[ch]:
                    problems.append(f"line {n}: '{ch}' has no matching opening bracket")
                    return problems
                stack.pop()
    for ch, n in stack:
        problems.append(f"line {n}: '{ch}' is not closed")
    return problems


def unsafe_calls(code: str) -> list[str]:
    plain, _ = _strip_strings_and_comments(code)
    return sorted(set(_UNSAFE_RE.findall(plain)))


def names_used(code: str) -> set[str]:
    """Names in the code that are not R words, strings or numbers, e.g. variable names."""
    plain, _ = _strip_strings_and_comments(code)
    plain = re.sub(r"\"[^\"]*\"|'[^']*'", " ", plain)
    plain = re.sub(r"\$\s*([A-Za-z_][A-Za-z0-9_.]*)", r" \1 ", plain)          # d$Q1 -> Q1
    words = set(re.findall(r"(?<![A-Za-z0-9_.])[A-Za-z_.][A-Za-z0-9_.]*", plain))
    called = set(re.findall(r"([A-Za-z_.][A-Za-z0-9_.]*)\s*\(", plain))          # functions, not variables
    return {w for w in words - called if w not in R_KEYWORDS and not re.fullmatch(r"\.+", w)}
