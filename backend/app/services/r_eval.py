"""
Evaluates a simple R condition on a pandas DataFrame, the way R would.

    evaluate(condition, frame) -> pandas Series of True / False / NA (one per row)

It understands what bases and cleaning conditions use:
    names (variables)   numbers   "text"   TRUE FALSE NA
    ==  !=  <  <=  >  >=   %in%   a:b   c(...)   is.na(x)
    &  &&  |  ||  !   ( )

Missing values follow R: Q1 == 1 is NA when Q1 is missing, but Q1 %in% c(1, 2) is FALSE.
So the Python cleaning and the R script (cleaning.R) treat the same respondents the same way.
Anything else raises REvalError (the caller then skips that rule and says so).
"""
from __future__ import annotations

import re

import pandas as pd


class REvalError(Exception):
    pass


_TOKEN_RE = re.compile(r"""
    \s*(?:
      (?P<num>-?\d+(?:\.\d+)?)
    | (?P<str>"[^"]*"|'[^']*')
    | (?P<op>%in%|==|!=|<=|>=|&&|\|\||[<>!&|(),:])
    | (?P<name>[A-Za-z_.][A-Za-z0-9_.]*)
    )""", re.VERBOSE)


def _tokens(text: str) -> list[tuple[str, str]]:
    out, pos = [], 0
    text = text.strip()
    while pos < len(text):
        m = _TOKEN_RE.match(text, pos)
        if not m or m.end() == pos:
            raise REvalError(f"cannot read '{text[pos:pos + 15]}'")
        kind = m.lastgroup
        out.append((kind, m.group(kind)))
        pos = m.end()
    return out


class _Parser:
    def __init__(self, text: str, frame: pd.DataFrame):
        self.toks = _tokens(text)
        self.i = 0
        self.frame = frame
        self.columns = {c.upper(): c for c in frame.columns}

    # ---- helpers
    def peek(self, value: str | None = None) -> bool:
        if self.i >= len(self.toks):
            return False
        return value is None or self.toks[self.i][1] == value

    def take(self, value: str | None = None) -> tuple[str, str]:
        if self.i >= len(self.toks) or (value is not None and self.toks[self.i][1] != value):
            raise REvalError(f"expected {value or 'more'}")
        tok = self.toks[self.i]
        self.i += 1
        return tok

    def as_series(self, value) -> pd.Series:
        """A constant TRUE/FALSE/NA becomes a column of that value."""
        if isinstance(value, pd.Series):
            return value.astype("boolean")
        if value is None or value is pd.NA:
            return pd.Series(pd.NA, index=self.frame.index, dtype="boolean")
        if isinstance(value, bool):
            return pd.Series(value, index=self.frame.index, dtype="boolean")
        raise REvalError("a condition must be TRUE / FALSE")

    # ---- grammar: or > and > not > comparison > range > atom
    def parse(self) -> pd.Series:
        result = self.or_()
        if self.i != len(self.toks):
            raise REvalError(f"unexpected '{self.toks[self.i][1]}'")
        return self.as_series(result)

    def or_(self):
        left = self.and_()
        while self.peek("|") or self.peek("||"):
            self.take()
            left = self.as_series(left) | self.as_series(self.and_())
        return left

    def and_(self):
        left = self.not_()
        while self.peek("&") or self.peek("&&"):
            self.take()
            left = self.as_series(left) & self.as_series(self.not_())
        return left

    def not_(self):
        if self.peek("!"):
            self.take()
            return ~self.as_series(self.not_())
        return self.comparison()

    def comparison(self):
        left = self.range_()
        for op in ("%in%", "==", "!=", "<=", ">=", "<", ">"):
            if self.peek(op):
                self.take()
                return self.compare(left, op, self.range_())
        return left

    def range_(self):
        left = self.atom()
        if self.peek(":"):
            self.take()
            right = self.atom()
            if not all(isinstance(x, (int, float)) for x in (left, right)):
                raise REvalError("a:b needs two numbers")
            step = 1 if right >= left else -1
            return list(range(int(left), int(right) + step, step))
        return left

    def atom(self):
        kind, value = self.take()
        if value == "(":
            inner = self.or_()
            self.take(")")
            return inner
        if kind == "num":
            return float(value) if "." in value else int(value)
        if kind == "str":
            return value[1:-1]
        if kind == "name":
            if value == "TRUE":
                return True
            if value == "FALSE":
                return False
            if value == "NA":
                return pd.NA
            if self.peek("("):
                return self.call(value)
            column = self.columns.get(value.upper())
            if column is None:
                raise REvalError(f"{value} is not in the data file")
            return self.frame[column]
        raise REvalError(f"unexpected '{value}'")

    def call(self, name: str):
        self.take("(")
        args = []
        while not self.peek(")"):
            args.append(self.or_())
            if self.peek(","):
                self.take(",")
        self.take(")")
        if name == "c":
            flat = []
            for a in args:
                flat.extend(a if isinstance(a, list) else [a])
            return flat
        if name == "is.na" and len(args) == 1 and isinstance(args[0], pd.Series):
            s = args[0]
            text = not pd.api.types.is_numeric_dtype(s)       # pandas 3 "str" or older "object"
            blank = (s.isna() | (s.astype("string").str.strip() == "").fillna(True)) if text else s.isna()
            return blank.astype("boolean")
        raise REvalError(f"function {name}() is not supported")

    def compare(self, left, op: str, right):
        if not isinstance(left, pd.Series):
            raise REvalError("the left side must be a variable")
        if op == "%in%":
            values = right if isinstance(right, list) else [right]
            return left.isin(values).astype("boolean")                # never NA, like R
        if isinstance(right, list):
            raise REvalError(f"{op} needs one value")
        ops = {"==": left.eq, "!=": left.ne, "<": left.lt, "<=": left.le, ">": left.gt, ">=": left.ge}
        result = ops[op](right).astype("boolean")
        result[left.isna()] = pd.NA                                    # missing compared = NA, like R
        return result


def evaluate(condition: str, frame: pd.DataFrame) -> pd.Series:
    """True / False / NA per row. Raises REvalError when the condition cannot be read."""
    if condition.strip().upper() in ("", "ALL"):
        return pd.Series(True, index=frame.index, dtype="boolean")
    return _Parser(condition, frame).parse()
