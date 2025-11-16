from __future__ import annotations

import json
import os
from pathlib import Path
from typing import Iterable, List

import lancedb
from tqdm import tqdm

try:
    from openai import OpenAI
except ImportError:
    OpenAI = None

try:
    from PyPDF2 import PdfReader, errors as pdf_errors
except ImportError:
    PdfReader = None
    pdf_errors = None

from backend.src.core.settings import load_settings
from utilities.document_manifest import build_manifest

LANCE_DB_PATH = Path("data/db/indexes/lancedb")
TABLE_NAME = "targeted_documents"
CHUNK_SIZE = 800
CHUNK_OVERLAP = 100


def read_pdf(path: Path) -> str:
    if PdfReader is None:
        raise RuntimeError("PyPDF2 is required to chunk PDFs.")

    reader = PdfReader(str(path))
    text_parts = []
    for page in reader.pages:
        text_parts.append(page.extract_text() or "")
    return "\n".join(text_parts)


def chunk_text(text: str, chunk_size: int, overlap: int) -> Iterable[str]:
    start = 0
    length = len(text)
    if length == 0:
        return
    while start < length:
        end = min(start + chunk_size, length)
        chunk = text[start:end]
        if chunk.strip():
            yield chunk
        if end == length:
            break
        start = max(end - overlap, start + 1)


def embed_chunks(chunks: List[str]) -> List[List[float]]:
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
        input=chunks,
    )
    return [datum.embedding for datum in response.data]


def upsert_documents():
    load_settings()
    manifest = build_manifest()
    db = lancedb.connect(str(LANCE_DB_PATH))
    if TABLE_NAME in db.table_names():
        table = db.open_table(TABLE_NAME)
    else:
        table = db.create_table(
            TABLE_NAME,
            data=[
                {
                    "category": "init",
                    "source": "init",
                    "chunk": "",
                    "vector": [0.0] * 1536,
                }
            ],
        )
        table.delete("category = 'init'")

    for category, payload in manifest.items():
        pdf_sources = payload.get("pdf_samples", {})
        for folder, samples in pdf_sources.items():
            for pdf_path in samples:
                path = Path(pdf_path)
                if not path.exists():
                    continue
                if path.name.startswith("._"):
                    continue
                try:
                    text = read_pdf(path)
                except pdf_errors.PdfReadError as exc:
                    print(f"Skipping {path}: {exc}")
                    continue
                chunks = list(chunk_text(text, CHUNK_SIZE, CHUNK_OVERLAP))
                if not chunks:
                    continue
                vectors = embed_chunks(chunks)
                rows = [
                    {
                        "category": category,
                        "source": str(path),
                        "chunk": chunk,
                        "vector": vector,
                    }
                    for chunk, vector in zip(chunks, vectors)
                ]
                table.add(rows)
                print(f"Embedded {len(rows)} chunks from {path}")


def main():
    upsert_documents()


if __name__ == "__main__":
    main()


