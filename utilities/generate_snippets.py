from __future__ import annotations

import json
from pathlib import Path

from backend.src.questions.parser import parse_markdown_questions
from backend.src.retrieval.planner import build_retrieval_plan
from backend.src.retrieval.search import QuestionAwareSearcher

QUESTION_PATH = Path("data/input/business_questions/round-1-questions.md")
OUTPUT_PATH = Path("data/output/routing/round1_snippets.json")


def main():
    questions = parse_markdown_questions(QUESTION_PATH)
    searcher = QuestionAwareSearcher()
    snippets = []

    for question in questions:
        plan = build_retrieval_plan(question)
        if plan.category == "structured_only":
            continue
        query = question.question
        results = searcher.search(question.slug, query, top_k=3)
        snippets.append(
            {
                "slug": question.slug,
                "category": plan.category,
                "results": [
                    {
                        "source": res.source,
                        "score": res.score,
                        "chunk": res.chunk,
                    }
                    for res in results
                ],
            }
        )

    OUTPUT_PATH.parent.mkdir(parents=True, exist_ok=True)
    OUTPUT_PATH.write_text(json.dumps(snippets, indent=2), encoding="utf-8")
    print(f"Wrote {len(snippets)} snippet bundles to {OUTPUT_PATH}")


if __name__ == "__main__":
    main()


