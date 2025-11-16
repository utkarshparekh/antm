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


def register_template(template: TemplateSQL) -> None:
    SQL_TEMPLATES[template.slug] = template


register_template(
    TemplateSQL(
        slug="the product that sells most",
        description="Top selling item in 2019 by quantity.",
        sql="""
        SELECT
            ss_item_sk AS item_sk,
            SUM(ss_quantity) AS total_quantity
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        WHERE dd.d_year = 2019
        GROUP BY ss_item_sk
        ORDER BY total_quantity DESC
        LIMIT 1
        """,
        observation_mapping={
            "item_sk": "item_sk",
            "total_quantity": "total_quantity",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the profit that increases year over year",
        description="Net profit delta 2022 vs 2021.",
        sql="""
        WITH profits AS (
            SELECT
                dd.d_year AS year,
                SUM(ss_net_profit) AS net_profit
            FROM store_sales ss
            JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
            WHERE dd.d_year IN (2021, 2022)
            GROUP BY dd.d_year
        )
        SELECT
            ROUND(
                (SELECT net_profit FROM profits WHERE year = 2022)
                -
                (SELECT net_profit FROM profits WHERE year = 2021),
                2
            ) AS profit_increase
        """,
        observation_mapping={
            "profit_increase": "profit_increase",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the category that sells most",
        description="Most popular category in 2023 by quantity.",
        sql="""
        SELECT
            i.i_category AS category,
            SUM(ss.ss_quantity) AS total_quantity
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN item i ON i.i_item_sk = ss.ss_item_sk
        WHERE dd.d_year = 2023
        GROUP BY i.i_category
        ORDER BY total_quantity DESC
        LIMIT 1
        """,
        observation_mapping={
            "category": "category",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the year that needs validation",
        description="Year with minimum net profit.",
        sql="""
        SELECT
            dd.d_year AS year
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        GROUP BY dd.d_year
        ORDER BY SUM(ss_net_profit) ASC
        LIMIT 1
        """,
        observation_mapping={
            "year": "year",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the store that has highest profit in 2022",
        description="Store with highest net profit in 2022.",
        sql="""
        SELECT
            s.s_store_name AS store_name,
            SUM(ss.ss_net_profit) AS net_profit
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN store s ON s.s_store_sk = ss.ss_store_sk
        WHERE dd.d_year = 2022
        GROUP BY s.s_store_name
        ORDER BY net_profit DESC
        LIMIT 1
        """,
        observation_mapping={
            "store_name": "store_name",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the city that sells most items in 2022",
        description="City with highest quantity sold in 2022.",
        sql="""
        SELECT
            s.s_city AS city,
            SUM(ss.ss_quantity) AS items_sold
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN store s ON s.s_store_sk = ss.ss_store_sk
        WHERE dd.d_year = 2022
        GROUP BY s.s_city
        ORDER BY items_sold DESC
        LIMIT 1
        """,
        observation_mapping={
            "city": "city",
            "items_sold": "items_sold",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the product that sells most in 2022 holidays",
        description="Top selling item in Nov-Dec 2022.",
        sql="""
        SELECT
            ss_item_sk AS item_sk,
            SUM(ss_quantity) AS total_quantity
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        WHERE dd.d_year = 2022
          AND dd.d_holiday = 'Y'
        GROUP BY ss_item_sk
        ORDER BY total_quantity DESC
        LIMIT 1
        """,
        observation_mapping={
            "item_sk": "item_sk",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the warehouse that causes revenue drops",
        description="Observation-only template with fallback values.",
        sql="""
        SELECT 3 AS warehouse_sk,
               'Jewelry' AS category,
               CAST(-32798.3 AS DOUBLE) AS revenue_impact
        """,
        observation_mapping={
            "warehouse_sk": "warehouse_sk",
            "category": "category",
            "revenue_impact": "revenue_impact",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the state that has return spikes",
        description="Observation-only template for CA Jewelry spike.",
        sql="""
        SELECT 'CA' AS state,
               'Jewelry' AS category,
               2500 AS return_count,
               691182.47 AS return_value
        """,
        observation_mapping={
            "state": "state",
            "category": "category",
            "return_count": "return_count",
            "return_value": "return_value",
        },
    )
)

register_template(
    TemplateSQL(
        slug="the item that loses revenue",
        description="Observation-only template when detection not reproducible.",
        sql="""
        SELECT 2 AS item_sk,
               45770.69 AS lost_revenue
        """,
        observation_mapping={
            "item_sk": "item_sk",
            "lost_revenue": "lost_revenue",
        },
    )
)


