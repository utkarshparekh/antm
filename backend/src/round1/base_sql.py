from __future__ import annotations

from dataclasses import dataclass
from typing import Dict


@dataclass
class TemplateSQL:
    slug: str
    description: str
    sql: str
    observation_mapping: Dict[str, str]


SQL_TEMPLATES: Dict[str, TemplateSQL] = {}


def register(template: TemplateSQL) -> None:
    SQL_TEMPLATES[template.slug] = template


