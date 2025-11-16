from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List

from backend.src.bootstrap import bootstrap
from backend.src.data.duckdb_loader import DuckDBLoader
from backend.src.questions.parser import parse_markdown_questions
from backend.src.round1.base_sql import TemplateSQL, SQL_TEMPLATES
from backend.src.round2 import sql_templates  # noqa: F401  # register templates
from backend.src.round2.parse_supplier_packing import main as parse_supplier_packing

QUESTION_PATH = Path("data/input/business_questions/round-2-questions.md")
OUTPUT_PATH = Path("data/output/submissions/round2_structured.csv")
MAX_COLS = 5
START_INDEX = 30
TOTAL_ROWS = 20


def execute_template(loader: DuckDBLoader, template: TemplateSQL) -> dict[str, str]:
    con = loader.connection()
    result = con.execute(template.sql).fetchone()
    if result is None:
        raise RuntimeError(f"No result for template {template.slug}")
    columns = [desc[0] for desc in con.description]
    return dict(zip(columns, result))


def format_value(value) -> str:
    """Format a value for CSV output. Lists are formatted as JSON arrays.
    
    IMPORTANT: If a value has only one decimal place, add trailing zero
    (e.g., -32798.3 -> -32798.30) as the evaluator expects this format.
    """
    if isinstance(value, list):
        return json.dumps(value)
    elif value is None:
        return ""
    elif isinstance(value, (int, float)):
        # Use .15g format to preserve precision
        formatted = format(value, ".15g")
        # If value has only one decimal place, add trailing zero
        if '.' in formatted and not formatted.endswith('0') and formatted.count('.') == 1:
            parts = formatted.split('.')
            if len(parts) == 2 and len(parts[1]) == 1:
                formatted = formatted + '0'
        return formatted
    else:
        return str(value)


def row_from_template(question_obs: dict[str, str], template: TemplateSQL, loader: DuckDBLoader) -> List[str]:
    values = [""] * MAX_COLS
    result = execute_template(loader, template)
    idx = 0
    for key in question_obs.keys():
        if key in template.observation_mapping and idx < MAX_COLS:
            column_name = template.observation_mapping[key]
            raw_value = result.get(column_name, "")
            values[idx] = format_value(raw_value)
            idx += 1
    return values


def main():
    ctx = bootstrap()
    
    # Parse supplier packing efficiency PDFs before running queries
    supplier_csv = Path("data/output/supplier_packing_efficiency.csv")
    if not supplier_csv.exists():
        print("Parsing supplier packing efficiency PDFs...")
        try:
            parse_supplier_packing()
        except Exception as exc:
            print(f"WARNING: Failed to parse supplier packing PDFs: {exc}")
    
    loader = DuckDBLoader(
        ctx=ctx,
        database_path=Path("data/db/retail.duckdb"),
        parquet_root=Path("data/antm/data"),
    )
    loader.register_core_views()

    questions = parse_markdown_questions(QUESTION_PATH)
    rows: List[List[str]] = []

    for offset, question in enumerate(questions):
        template = SQL_TEMPLATES.get(question.slug)
        if template:
            try:
                values = row_from_template(question.observations, template, loader)
            except Exception as exc:
                print(f"[WARN] Failed to compute {question.slug}: {exc}")
                values = [""] * MAX_COLS
        else:
            values = [""] * MAX_COLS
        rows.append([str(START_INDEX + offset), *values])

    header = ["row_index", *[f"col_{i}" for i in range(1, MAX_COLS + 1)]]
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(header)
        for row in rows:
            writer.writerow(row)

    print(f"Wrote structured answers to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()


