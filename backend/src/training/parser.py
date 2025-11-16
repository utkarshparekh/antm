"""
Backward-compatible wrapper around the shared question parser.
"""

from __future__ import annotations

from pathlib import Path
from typing import List

from backend.src.questions.parser import QuestionBlock, parse_markdown_questions


TrainingQuestion = QuestionBlock


def parse_training_markdown(path: Path | str) -> List[TrainingQuestion]:
    return parse_markdown_questions(path)

