"""
Builds the two OPTIONAL fictional sample files for step 1:

    sample_data/DEMO_Rules.xlsx   validation rules (one row per rule)
    sample_data/DEMO_Other.csv    another source file (fictional region / panel info per CaseId)

DEMO_Questionnaire.docx and DEMO_Data.sav are already in sample_data/ (fictional demo study).

Run (from the norc-dvc-project folder):   python tools/make_sample_inputs.py
"""
from __future__ import annotations

import csv
import random
from pathlib import Path

from openpyxl import Workbook

OUT = Path(__file__).resolve().parent.parent / "sample_data"

RULES = [
    ("AGE", "Range", "AGE must be between 18 and 99 (998 = refused)"),
    ("Q2", "Base", "Ask only if Q1 = 1 or 2"),
    ("Q3", "Multi response", "At least 1 and at most 3 options selected"),
    ("Q4", "Base", "Ask only if AGE is 40-99"),
    ("Q10", "Base", "Ask only CAWI respondents"),
    ("ALL", "Data quality", "Flag speeders: Duration under 1/3 of the median"),
]


def make_rules() -> Path:
    wb = Workbook()
    ws = wb.active
    ws.title = "Rules"
    ws.append(["Question", "Rule type", "Rule"])
    for row in RULES:
        ws.append(list(row))
    path = OUT / "DEMO_Rules.xlsx"
    wb.save(path)
    return path


def make_other() -> Path:
    random.seed(7)
    path = OUT / "DEMO_Other.csv"
    with open(path, "w", newline="", encoding="utf-8") as fh:
        writer = csv.writer(fh)
        writer.writerow(["CaseId", "Region", "Panel_Source"])
        for case_id in range(10001, 10301):
            writer.writerow([case_id, random.choice(["North", "South", "East", "West"]),
                             random.choice(["PanelA", "PanelB"])])
    return path


if __name__ == "__main__":
    OUT.mkdir(exist_ok=True)
    print("written:", make_rules())
    print("written:", make_other())
