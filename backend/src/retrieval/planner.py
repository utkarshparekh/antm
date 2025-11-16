from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from backend.src.questions.parser import QuestionBlock


DATA_ROOT = Path("data/antm")
LOG_ROOT = Path("data/antm/data/logs")


@dataclass
class RetrievalRule:
    category: str
    keywords: List[str]
    pdf_sources: List[Path] = field(default_factory=list)
    log_sources: List[Path] = field(default_factory=list)
    hints: List[str] = field(default_factory=list)
    notes: str = ""


@dataclass
class RetrievalPlan:
    slug: str
    question: str
    category: str
    pdf_sources: List[str]
    log_sources: List[str]
    hints: List[str]
    notes: str


def _pdf(path: str) -> Path:
    return DATA_ROOT / path


def _log(filename: str) -> Path:
    return LOG_ROOT / filename


RULES: List[RetrievalRule] = [
    RetrievalRule(
        category="purchase_order_signatures",
        keywords=["purchase order", "approver", "signature"],
        pdf_sources=[_pdf("purchase_orders/pdf")],
        log_sources=[_log("operations.log")],
        hints=[
            "Filter purchase order PDFs with total > $10K.",
            "Extract buyer/approver signature fields per doc.",
        ],
        notes="Use PDF parser to pull signature sections; cross-check totals.",
    ),
    RetrievalRule(
        category="warehouse_dock_damage",
        keywords=["door dock", "warehouse 2", "damaged inventory"],
        pdf_sources=[
            _pdf("warehouse_picking_slips/pdf"),
            _pdf("shipping_manifests/pdf"),
        ],
        log_sources=[
            _log("product_defect_reports.txt"),
            _log("warehouse_shipments.txt"),
            _log("warehouse_shipments_scenario26.txt"),
            _log("warehouse_shipments_scenario36.txt"),
        ],
        hints=[
            "Narrow picking slips to Warehouse 2 and 2020 timeframe.",
            "Compute damage rates per dock vs facility average.",
        ],
        notes="Combine PDF counts with log evidence for dock names.",
    ),
    RetrievalRule(
        category="store_15_promo_context",
        keywords=["store #15", "promotion strategy"],
        pdf_sources=[_pdf("store_reports/pdf")],
        log_sources=[_log("promo_code_usage.jsonl")],
        hints=[
            "Use store report narrative to justify margin issues.",
            "Quantify promotional sales % from structured data.",
        ],
    ),
    RetrievalRule(
        category="bot_traffic_analysis",
        keywords=["bot", "pageviews"],
        log_sources=[
            _log("web_access_logs.txt"),
            _log("page_performance.jsonl"),
            _log("web_sessions.csv"),
        ],
        hints=[
            "Identify suspicious IP prefixes and aggregate pageviews.",
            "Compare November 2022 traffic to normal baselines.",
        ],
    ),
    RetrievalRule(
        category="warehouse_restocks_delay",
        keywords=["out-of-stock", "restock"],
        pdf_sources=[_pdf("warehouse_picking_slips/pdf")],
        log_sources=[
            _log("cs_tickets.jsonl"),
            _log("inventory_warnings.txt"),
        ],
        hints=[
            "Join CS tickets with shipment receipts to compute lag.",
            "Focus on January 2022 incidents.",
        ],
    ),
    RetrievalRule(
        category="delivery_promise_performance",
        keywords=["delivery time-frame", "promise"],
        pdf_sources=[_pdf("shipping_manifests/pdf")],
        log_sources=[_log("shipping_tracking.csv")],
        hints=[
            "Calculate on-time vs missed delivery rates.",
            "Break down by product category for worst performer.",
        ],
    ),
    RetrievalRule(
        category="vendor_rebate_compliance",
        keywords=["supplier", "rebate"],
        pdf_sources=[_pdf("shipping_manifests/pdf")],
        log_sources=[_log("shipping_tracking.csv")],
        hints=[
            "Measure Q4 2022 on-time rate vs SLA threshold.",
            "Derive rebate owed from shortfall percentage.",
        ],
    ),
    RetrievalRule(
        category="deletion_request_compliance",
        keywords=["deletion requests", "legal requirement"],
        log_sources=[_log("deletion_requests.jsonl")],
        hints=[
            "Filter requests since 2018-07-01 and compute completion times.",
            "Flag overdue cases exceeding 30 days.",
        ],
    ),
    RetrievalRule(
        category="defect_report_analysis",
        keywords=["defect reports", "recall"],
        log_sources=[_log("product_defect_reports.txt")],
        hints=[
            "Slice Q4 2020 reports by severity.",
            "Group by product category to find worst offender.",
        ],
    ),
    RetrievalRule(
        category="age_gap_projection",
        keywords=["age range", "acv"],
        hints=[
            "Use customer + demographics tables to model ACV vs age.",
            "Project 25-30 bucket value via linear fit.",
        ],
    ),
    RetrievalRule(
        category="channel_migration_investigation",
        keywords=["channel migration"],
        log_sources=[
            _log("store_return_processing_logs.txt"),
            _log("transaction_logs.txt"),
        ],
        hints=[
            "Trace customer 33,333 transactions and returns.",
            "Identify notable events preceding migration.",
        ],
    ),
]


def build_retrieval_plan(question: QuestionBlock) -> RetrievalPlan:
    text = question.question.lower()
    matched_rule = None
    for rule in RULES:
        if all(keyword in text for keyword in rule.keywords):
            matched_rule = rule
            break

    if matched_rule is None:
        matched_rule = RetrievalRule(
            category="structured_only",
            keywords=[],
            pdf_sources=[],
            log_sources=[],
            hints=["Use DuckDB views; no targeted documents required."],
            notes="Default path for metric-first questions.",
        )

    return RetrievalPlan(
        slug=question.slug,
        question=question.question,
        category=matched_rule.category,
        pdf_sources=[str(path) for path in matched_rule.pdf_sources],
        log_sources=[str(path) for path in matched_rule.log_sources],
        hints=matched_rule.hints,
        notes=matched_rule.notes,
    )


