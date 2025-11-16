from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict

from backend.src.data.duckdb_loader import DuckDBLoader


@dataclass
class SchemaCatalog:
    loader: DuckDBLoader

    def build(self) -> str:
        """
        Produce a JSON string describing the registered views.
        """
        views = self.loader.describe_views()
        payload: Dict[str, Any] = {
            "environment": self.loader.ctx.settings.environment,
            "views": views,
        }
        return json.dumps(payload, indent=2)


