from __future__ import annotations

import json
import os
from dataclasses import dataclass
from pathlib import Path
from typing import List, Optional

import lancedb

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

from backend.src.core.settings import load_settings

LANCE_DB_PATH = Path("data/db/indexes/lancedb")
TABLE_NAME = "targeted_documents"
PLAN_PATH = Path("data/output/routing/round1_retrieval_plan.json")


def _load_plan() -> dict[str, str]:
    if not PLAN_PATH.exists():
        return {}
    data = json.loads(PLAN_PATH.read_text(encoding="utf-8"))
    return {entry["slug"]: entry["category"] for entry in data}


def _embed_query(text: str) -> List[float]:
    if OpenAI is None:
        raise RuntimeError("openai package not installed.")
    api_key = os.environ.get("OPENAI_API_KEY") or os.environ.get(
        "DEVAL_OPENAI_API_KEY"
    )
    if not api_key:
        raise RuntimeError("OPENAI_API_KEY or DEVAL_OPENAI_API_KEY must be set.")
    client = OpenAI(api_key=api_key)
    response = client.embeddings.create(
        model="text-embedding-3-small",
        input=[text],
    )
    return response.data[0].embedding


@dataclass
class SearchResult:
    category: str
    source: str
    chunk: str
    score: float


class LanceDBSearcher:
    def __init__(self, table_name: str = TABLE_NAME) -> None:
        load_settings()
        self.db = lancedb.connect(str(LANCE_DB_PATH))
        if table_name not in self.db.table_names():
            raise RuntimeError(f"LanceDB table '{table_name}' not found.")
        self.table = self.db.open_table(table_name)

    def search(
        self,
        query: str,
        *,
        top_k: int = 5,
        category: Optional[str] = None,
    ) -> List[SearchResult]:
        vector = _embed_query(query)
        search = self.table.search(vector).metric("cosine").limit(top_k)
        if category:
            search = search.where(f"category = '{category}'")
        df = search.to_pandas()
        results = [
            SearchResult(
                category=row["category"],
                source=row["source"],
                chunk=row["chunk"],
                score=row["_distance"],
            )
            for _, row in df.iterrows()
        ]
        return results


class QuestionAwareSearcher:
    def __init__(self) -> None:
        self.base = LanceDBSearcher()
        self.plan = _load_plan()

    def search(self, slug: str, query: str, *, top_k: int = 5) -> List[SearchResult]:
        category = self.plan.get(slug)
        return self.base.search(query, top_k=top_k, category=category)


