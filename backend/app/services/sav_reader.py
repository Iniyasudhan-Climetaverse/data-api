"""
Reads SPSS data files (.sav).

    read_metadata(path) -> SavMeta     names, labels, value labels, missing codes, types, number of cases.
                                       Reads NO answers: safe for big files and for the LLM rule
                                       (the LLM may only ever see question text, variable names and labels).
    read_data(path)     -> (DataFrame, SavMeta)   the answers. Only data cleaning (step 6) calls this.

Uses pyreadstat. Value labels keys are numbers or text, exactly as stored in the file.
"""
from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path

import pyreadstat


@dataclass
class SavVariable:
    name: str
    label: str = ""
    type: str = "numeric"                       # "numeric" or "string"
    value_labels: dict = field(default_factory=dict)
    missing_values: list = field(default_factory=list)   # user-missing codes, e.g. [77, 98, 99]
    measure: str = ""                           # nominal / ordinal / scale / unknown
    format: str = ""                            # SPSS format, e.g. F8.2 or A60


@dataclass
class SavMeta:
    file_name: str
    cases: int
    variables: list[SavVariable]
    file_label: str = ""

    def names(self) -> list[str]:
        return [v.name for v in self.variables]

    def by_name(self) -> dict[str, SavVariable]:
        return {v.name: v for v in self.variables}


def _missing_of(meta, name: str) -> list:
    """User-missing codes of one variable: single values and ranges (small ranges are expanded)."""
    codes: list = []
    for item in meta.missing_ranges.get(name, []) or []:
        lo, hi = item.get("lo"), item.get("hi")
        if lo == hi:
            codes.append(lo)
        elif isinstance(lo, (int, float)) and isinstance(hi, (int, float)) and hi - lo <= 100:
            codes.extend(range(int(lo), int(hi) + 1))
    for value in (getattr(meta, "missing_user_values", {}) or {}).get(name, []) or []:
        if value not in codes:
            codes.append(value)
    return codes


def _to_meta(meta, path: Path) -> SavMeta:
    variables = []
    for name in meta.column_names:
        spss_type = meta.readstat_variable_types.get(name, "double")
        variables.append(SavVariable(
            name=name,
            label=meta.column_names_to_labels.get(name) or "",
            type="string" if spss_type == "string" else "numeric",
            value_labels=dict(meta.variable_value_labels.get(name, {}) or {}),
            missing_values=_missing_of(meta, name),
            measure=meta.variable_measure.get(name, "") or "",
            format=meta.original_variable_types.get(name, "") or "",
        ))
    return SavMeta(
        file_name=path.name,
        cases=int(meta.number_rows or 0),
        variables=variables,
        file_label=meta.file_label or "",
    )


def read_metadata(path: Path) -> SavMeta:
    """Variable names, labels, value labels, missing codes and the number of cases. No answers."""
    _, meta = pyreadstat.read_sav(str(path), metadataonly=True, user_missing=True)
    return _to_meta(meta, path)


def read_data(path: Path):
    """
    The answers (a pandas DataFrame) plus pyreadstat's own metadata (needed to write the file back).
    ONLY for data cleaning (step 6), never for the LLM. User-missing codes (77, 98, 99 ...) stay as codes.
    """
    return pyreadstat.read_sav(str(path), user_missing=True)


def write_data(frame, meta, path: Path) -> None:
    """Writes `frame` as a .sav file with the same labels, value labels, missing codes and formats as `meta`."""
    keep = list(frame.columns)
    options = dict(
        file_label=meta.file_label or "",
        column_labels={n: meta.column_names_to_labels.get(n) or "" for n in keep},
        variable_value_labels={n: v for n, v in meta.variable_value_labels.items() if n in keep},
        missing_ranges={n: v for n, v in (meta.missing_ranges or {}).items() if n in keep},
        variable_measure={n: v for n, v in meta.variable_measure.items() if n in keep and v in ("nominal", "ordinal", "scale")},
    )
    try:
        pyreadstat.write_sav(frame, str(path), variable_format={n: f for n, f in meta.original_variable_types.items() if n in keep},
                             **options)
    except Exception:
        # An unusual SPSS format pyreadstat cannot write back: keep everything else, let it choose the formats.
        pyreadstat.write_sav(frame, str(path), **options)
