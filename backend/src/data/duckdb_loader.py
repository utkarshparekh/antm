from __future__ import annotations

from dataclasses import dataclass
from pathlib import Path
from typing import Dict, List

import duckdb

from ..bootstrap import BootstrapContext


@dataclass
class DuckDBLoader:
    ctx: BootstrapContext
    database_path: Path
    parquet_root: Path

    CORE_TABLE_MAP = {
        "store_sales": "store_sales.parquet",
        "store_returns": "store_returns.parquet",
        "catalog_sales": "catalog_sales.parquet",
        "web_sales": "web_sales.parquet",
        "item": "item.parquet",
        "store": "store.parquet",
        "warehouse": "warehouse.parquet",
        "customer": "customer.parquet",
        "customer_address": "customer_address.parquet",
        "date_dim": "date_dim.parquet",
        "inventory": "inventory.parquet",
        "promotion": "promotion.parquet",
        "reason": "reason.parquet",
        "household_demographics": "household_demographics.parquet",
        "customer_demographics": "customer_demographics.parquet",
    }

    def __post_init__(self) -> None:
        self.database_path.parent.mkdir(parents=True, exist_ok=True)
        self._connection: duckdb.DuckDBPyConnection | None = None

    def connection(self) -> duckdb.DuckDBPyConnection:
        if self._connection is None:
            self._connection = duckdb.connect(str(self.database_path))
        return self._connection

    def register_core_views(self) -> None:
        con = self.connection()
        for view_name, relative_path in self.CORE_TABLE_MAP.items():
            full_path = self.parquet_root / relative_path
            if not full_path.exists():
                raise FileNotFoundError(
                    f"Missing Parquet file for view '{view_name}': {full_path}"
                )
            # Remove existing objects so we can always rely on view definitions.
            con.execute(f"DROP VIEW IF EXISTS {view_name}")
            con.execute(f"DROP TABLE IF EXISTS {view_name}")
            sql = (
                f"CREATE OR REPLACE VIEW {view_name} AS "
                f"SELECT * FROM read_parquet('{full_path.as_posix()}')"
            )
            con.execute(sql)

    def describe_views(self) -> Dict[str, List[Dict[str, str]]]:
        """
        Returns DuckDB DESCRIBE output for every registered view.
        """
        con = self.connection()
        description: Dict[str, List[Dict[str, str]]] = {}
        for view_name in self.CORE_TABLE_MAP:
            rows = con.execute(f"DESCRIBE {view_name}").fetchall()
            description[view_name] = [
                {
                    "column_name": row[0],
                    "column_type": row[1],
                    "null": row[2],
                }
                for row in rows
            ]
        return description


