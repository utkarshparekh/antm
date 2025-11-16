from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any, Dict, List


SECTION_PATTERN = re.compile(
    r"##\s+(?P<slug>[^\n]+)\n+"
    r"\*\*Question:\*\*\s*(?P<question>.+?)\n+"
    r"\*\*Observations:\*\*\n+```json\n(?P<obs>(?:(?!\n```).)+?)\n```(?=\s*(?:\n---|\n##|$))",
    re.DOTALL,
)


@dataclass
class QuestionBlock:
    slug: str
    question: str
    observations: Dict[str, Any]


def parse_markdown_questions(path: Path | str) -> List[QuestionBlock]:
    """
    Extract question blocks (slug, prompt, JSON observations) from a markdown file.
    Works for both training questions (with known answers) and round question files
    (with schema/type placeholders).
    """
    text = Path(path).read_text(encoding="utf-8")
    questions: List[QuestionBlock] = []
    
    # Split by --- separators first to avoid regex matching across question boundaries
    sections = re.split(r'\n---\n+', text)
    
    for section in sections:
        for match in SECTION_PATTERN.finditer(section):
            slug = match.group("slug").strip()
            question = match.group("question").strip()
            obs_json = match.group("obs").strip()
            try:
                observations = json.loads(obs_json)
            except json.JSONDecodeError:
                observations = {}
            questions.append(
                QuestionBlock(
                    slug=slug,
                    question=question,
                    observations=observations,
                )
            )
    return questions


