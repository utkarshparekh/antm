"""
High-level orchestration entry point.

Running this module will:
1. Bootstrap environment + LLM clients.
2. Ensure DuckDB is ready with views over the Parquet sources.
3. Emit a fresh schema catalog describing the registered views.
"""

from __future__ import annotations

from pathlib import Path

from backend.src.bootstrap import bootstrap
from backend.src.data.duckdb_loader import DuckDBLoader
from utilities.catalog.schema_catalog import SchemaCatalog


def initialize():
    ctx = bootstrap()

    loader = DuckDBLoader(
        ctx=ctx,
        database_path=Path("data/db/retail.duckdb"),
        parquet_root=Path("data/antm/data"),
    )
    loader.register_core_views()

    catalog = SchemaCatalog(loader)
    schema = catalog.build()

    output_dir = Path("data/output/catalog")
    output_dir.mkdir(parents=True, exist_ok=True)
    catalog_path = output_dir / "schema_catalog.json"
    catalog_path.write_text(schema, encoding="utf-8")
    print(f"Wrote schema catalog to {catalog_path}")


if __name__ == "__main__":
    initialize()


