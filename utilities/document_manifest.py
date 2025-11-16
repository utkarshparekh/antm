from __future__ import annotations

import json
from pathlib import Path
from typing import Dict, List

from backend.src.retrieval.planner import RULES

OUTPUT_PATH = Path("data/output/routing/document_manifest.json")


def _sample_files(root: Path, limit: int = 10) -> List[str]:
    if not root.exists():
        return []
    samples: List[str] = []
    for path in sorted(root.rglob("*.pdf")):
        if path.name.startswith("._"):
            continue
        samples.append(str(path))
        if len(samples) >= limit:
            break
    return samples


def build_manifest() -> Dict[str, Dict[str, List[str]]]:
    manifest: Dict[str, Dict[str, List[str]]] = {}
    for rule in RULES:
        pdf_entries = {}
        for src in rule.pdf_sources:
            path = Path(src)
            pdf_entries[str(path)] = _sample_files(path)

        log_entries = {}
        for src in rule.log_sources:
            path = Path(src)
            log_entries[str(path)] = [str(path)] if path.exists() else []

        manifest[rule.category] = {
            "pdf_samples": pdf_entries,
            "log_sources": log_entries,
            "hints": rule.hints,
            "notes": rule.notes,
        }
    return manifest


def main():
    manifest = build_manifest()
    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Wrote document manifest to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()


