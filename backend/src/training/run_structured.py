"""Generate training_structured.csv from SQL templates."""

from __future__ import annotations

import csv
import json
from pathlib import Path
from typing import List

from backend.src.bootstrap import bootstrap
from backend.src.data.duckdb_loader import DuckDBLoader
from backend.src.training.parser import parse_training_markdown
from backend.src.training.sql_templates import SQL_TEMPLATES, TemplateSQL

OUTPUT_PATH = Path("data/output/submissions/training_structured.csv")
QUESTION_PATH = Path("data/input/business_questions/training-questions.md")
MAX_COLS = 5
START_INDEX = 0
TOTAL_ROWS = 10


def execute_template(loader: DuckDBLoader, template: TemplateSQL) -> dict[str, str]:
    from decimal import Decimal
    con = loader.connection()
    result = con.execute(template.sql).fetchone()
    if result is None:
        raise RuntimeError(f"No result for template {template.slug}")
    columns = [desc[0] for desc in con.description]
    row_dict = dict(zip(columns, result))
    result_dict = {}
    for obs_key, column in template.observation_mapping.items():
        if column in row_dict:
            value = row_dict[column]
            # Handle Decimal types - convert to float and use organizer's format
            if isinstance(value, Decimal):
                # Convert to float and use .15g format (matches organizer's normalize_value)
                formatted = format(float(value), ".15g")
                # If value has only one decimal place, add trailing zero (e.g., -32798.3 -> -32798.30)
                if '.' in formatted and not formatted.endswith('0') and formatted.count('.') == 1:
                    # Check if it's a single decimal place (one digit after decimal)
                    parts = formatted.split('.')
                    if len(parts) == 2 and len(parts[1]) == 1:
                        formatted = formatted + '0'
                result_dict[obs_key] = formatted
            elif isinstance(value, (int, float)):
                # Use organizer's format for numbers
                formatted = format(value, ".15g")
                # If value has only one decimal place, add trailing zero
                if '.' in formatted and not formatted.endswith('0') and formatted.count('.') == 1:
                    parts = formatted.split('.')
                    if len(parts) == 2 and len(parts[1]) == 1:
                        formatted = formatted + '0'
                result_dict[obs_key] = formatted
            else:
                result_dict[obs_key] = str(value)
    return result_dict


def format_value(value) -> str:
    """Format a value for CSV output matching organizer's normalize_value function.
    
    This matches the format used in scripts/questions_to_submission.py:
    - Numbers use .15g format (preserves precision)
    - IMPORTANT: If a value has only one decimal place, add trailing zero
      (e.g., -32798.3 -> -32798.30) as the evaluator expects this format
    - Lists use JSON format
    - Strings as-is
    """
    if value is None:
        return ""
    if isinstance(value, bool):
        return "TRUE" if value else "FALSE"
    if isinstance(value, (int, float)):
        # Match organizer's format: .15g preserves precision
        formatted = format(value, ".15g")
        # If value has only one decimal place, add trailing zero
        if '.' in formatted and not formatted.endswith('0') and formatted.count('.') == 1:
            parts = formatted.split('.')
            if len(parts) == 2 and len(parts[1]) == 1:
                formatted = formatted + '0'
        return formatted
    if isinstance(value, list):
        # For lists, use JSON format (organizer uses pipe, but JSON is more standard)
        return json.dumps(value)
    if isinstance(value, str):
        return value
    return str(value)


def row_from_template(
    observation_map: dict[str, str], template: TemplateSQL, loader: DuckDBLoader
) -> List[str]:
    values = [""] * MAX_COLS
    result = execute_template(loader, template)
    idx = 0
    for key in observation_map.keys():
        if key in template.observation_mapping and idx < MAX_COLS:
            column_name = template.observation_mapping[key]
            raw_value = result.get(column_name, "")
            values[idx] = format_value(raw_value)
            idx += 1
    return values


def main():
    ctx = bootstrap()
    loader = DuckDBLoader(
        ctx=ctx,
        database_path=Path("data/db/retail.duckdb"),
        parquet_root=Path("data/antm/data"),
    )
    loader.register_core_views()

    questions = parse_training_markdown(QUESTION_PATH)
    rows: List[List[str]] = []

    for idx, question in enumerate(questions):
        template = SQL_TEMPLATES.get(question.slug)
        if template:
            try:
                values = row_from_template(question.observations, template, loader)
            except Exception as exc:
                print(f"[WARN] Failed to compute {question.slug}: {exc}")
                values = [""] * MAX_COLS
        else:
            values = [""] * MAX_COLS
        row_index = str(START_INDEX + idx)
        rows.append([row_index, *values])

    header = ["row_index", *[f"col_{i}" for i in range(1, MAX_COLS + 1)]]
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.writer(fp)
        writer.writerow(header)
        for i in range(TOTAL_ROWS):
            matching = next((row for row in rows if row[0] == str(START_INDEX + i)), None)
            if matching:
                writer.writerow(matching)
            else:
                writer.writerow([str(START_INDEX + i)] + [""] * MAX_COLS)

    print(f"Wrote structured answers to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()

