from __future__ import annotations

import csv
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Iterable

from PyPDF2 import PdfReader


PURCHASE_ORDER_DIR = Path("data/antm/purchase_orders/pdf")
OUTPUT_PATH = Path("data/output/purchase_order_signatures.csv")

PO_NUMBER_PATTERN = re.compile(r"PO\s*Number:\s*(PO-[0-9]{4}-[0-9]+)")
ORDER_DATE_PATTERN = re.compile(r"Order Date:\s*([0-9]{4}-[0-9]{2}-[0-9]{2})")
TOTAL_PATTERN = re.compile(r"Total:\s*\$([0-9,]+\.[0-9]{2})")

JOB_TITLE_KEYWORDS = (
    "manager",
    "director",
    "officer",
    "chief",
    "lead",
    "head",
    "vp",
    "president",
    "supervisor",
    "coordinator",
    "analyst",
)

PLACEHOLDER_KEYWORDS = (
    "pending",
    "n/a",
    "none",
    "missing",
    "unsigned",
    "tbd",
    "not assigned",
    "auto-approve",
    "auto approve",
)


@dataclass
class PurchaseOrderRecord:
    file_name: str
    po_number: str
    order_date: str | None
    total_amount: float | None
    ordered_by: str | None
    approved_by: str | None

    @property
    def has_buyer_signature(self) -> bool:
        return _is_signature_value(self.ordered_by)

    @property
    def has_approver_signature(self) -> bool:
        return _is_signature_value(self.approved_by)


def _is_signature_value(value: str | None) -> bool:
    if not value:
        return False
    normalized = value.strip()
    if not normalized:
        return False
    normalized_lower = normalized.lower()
    if any(keyword in normalized_lower for keyword in PLACEHOLDER_KEYWORDS):
        return False
    return True


def _is_valid_name_candidate(value: str) -> bool:
    normalized = value.strip()
    if not normalized:
        return False
    normalized_lower = normalized.lower()
    if normalized_lower.startswith("date"):
        return False
    if any(keyword in normalized_lower for keyword in JOB_TITLE_KEYWORDS):
        return False
    if any(keyword in normalized_lower for keyword in PLACEHOLDER_KEYWORDS):
        return False
    return True


def _extract_text_lines(path: Path) -> list[str]:
    reader = PdfReader(str(path))
    lines: list[str] = []
    for page in reader.pages:
        text = page.extract_text() or ""
        lines.extend(text.splitlines())
    return lines


def _extract_po_number(text: str, default: str) -> str:
    match = PO_NUMBER_PATTERN.search(text)
    if match:
        return match.group(1)
    # Fall back to a normalized file stem
    return default.replace(".pdf", "")


def _extract_order_date(text: str) -> str | None:
    if match := ORDER_DATE_PATTERN.search(text):
        return match.group(1)
    return None


def _extract_total(text: str) -> float | None:
    totals = TOTAL_PATTERN.findall(text)
    if not totals:
        return None
    # The final Total: line is the authoritative value
    last_value = totals[-1].replace(",", "")
    try:
        return float(last_value)
    except ValueError:
        return None


def _extract_signature(
    lines: Iterable[str], label: str, exclude: set[str] | None = None
) -> str | None:
    label_upper = label.upper()
    normalized_lines = [line.strip() for line in lines]
    exclude = {value.strip() for value in exclude or set() if value}
    for idx, line in enumerate(normalized_lines):
        upper_line = line.upper()
        if upper_line.startswith(label_upper):
            # If the value exists on the same line after the colon, capture it.
            if ":" in line:
                potential = line.split(":", 1)[1].strip()
                if _is_valid_name_candidate(potential) and potential not in exclude:
                    return potential
            # Otherwise, scan forward for the first valid candidate.
            scan_idx = idx + 1
            while scan_idx < len(normalized_lines):
                candidate = normalized_lines[scan_idx]
                candidate_upper = candidate.upper()
                if not candidate:
                    scan_idx += 1
                    continue
                if candidate_upper.startswith("ORDERED BY") or candidate_upper.startswith(
                    "APPROVED BY"
                ):
                    scan_idx += 1
                    continue
                if candidate_upper.startswith("DATE"):
                    break
                if candidate_upper.startswith("SPECIAL INSTRUCTIONS"):
                    break
                if _is_valid_name_candidate(candidate) and candidate not in exclude:
                    return candidate
                scan_idx += 1
    return None


def parse_purchase_order_signatures(force: bool = False) -> Path:
    """
    Parse purchase order PDFs to extract signature metadata and write a CSV that
    can be queried from DuckDB.
    """

    if OUTPUT_PATH.exists() and not force:
        return OUTPUT_PATH

    po_dir = PURCHASE_ORDER_DIR
    if not po_dir.exists():
        raise FileNotFoundError(f"Purchase order directory not found: {po_dir}")

    records: list[PurchaseOrderRecord] = []

    for pdf_path in sorted(po_dir.glob("*.pdf")):
        if pdf_path.name.startswith("._"):  # Ignore macOS resource forks
            continue
        try:
            lines = _extract_text_lines(pdf_path)
            text_blob = "\n".join(lines)
        except Exception as exc:  # pragma: no cover - defensive logging
            print(f"[WARN] Failed to parse {pdf_path.name}: {exc}")
            continue

        ordered_by = _extract_signature(lines, "ORDERED BY")
        approved_by = _extract_signature(lines, "APPROVED BY", exclude={ordered_by})

        record = PurchaseOrderRecord(
            file_name=pdf_path.name,
            po_number=_extract_po_number(text_blob, pdf_path.name),
            order_date=_extract_order_date(text_blob),
            total_amount=_extract_total(text_blob),
            ordered_by=ordered_by,
            approved_by=approved_by,
        )
        records.append(record)

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    with OUTPUT_PATH.open("w", encoding="utf-8", newline="") as fp:
        writer = csv.DictWriter(
            fp,
            fieldnames=[
                "file_name",
                "po_number",
                "order_date",
                "total_amount",
                "ordered_by",
                "approved_by",
                "has_buyer_signature",
                "has_approver_signature",
            ],
        )
        writer.writeheader()
        for record in records:
            writer.writerow(
                {
                    "file_name": record.file_name,
                    "po_number": record.po_number,
                    "order_date": record.order_date or "",
                    "total_amount": f"{record.total_amount:.2f}"
                    if record.total_amount is not None
                    else "",
                    "ordered_by": record.ordered_by or "",
                    "approved_by": record.approved_by or "",
                    "has_buyer_signature": "true"
                    if record.has_buyer_signature
                    else "false",
                    "has_approver_signature": "true"
                    if record.has_approver_signature
                    else "false",
                }
            )

    return OUTPUT_PATH


__all__ = ["parse_purchase_order_signatures"]

