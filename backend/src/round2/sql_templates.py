from backend.src.round1.base_sql import TemplateSQL, SQL_TEMPLATES, register


register(
    TemplateSQL(
        slug="the products that get bought together",
        description="Product pair with highest co-purchase rate and competitive bundle price.",
        sql="""
        WITH paired AS (
          SELECT
            LEAST(a.ss_item_sk, b.ss_item_sk) AS item_1_sk,
            GREATEST(a.ss_item_sk, b.ss_item_sk) AS item_2_sk,
            COUNT(*) AS together_count
          FROM store_sales a
          JOIN store_sales b
            ON a.ss_ticket_number = b.ss_ticket_number
           AND a.ss_item_sk < b.ss_item_sk
          GROUP BY 1,2
        ),
        top_pair AS (
          SELECT item_1_sk, item_2_sk, together_count
          FROM paired
          ORDER BY together_count DESC
          LIMIT 1
        ),
        pricing AS (
          SELECT
            tp.item_1_sk,
            tp.item_2_sk,
            tp.together_count,
            i1.i_current_price AS price_1,
            i2.i_current_price AS price_2
          FROM top_pair tp
          JOIN item i1 ON i1.i_item_sk = tp.item_1_sk
          JOIN item i2 ON i2.i_item_sk = tp.item_2_sk
        )
        SELECT
          item_1_sk,
          item_2_sk,
          together_count,
          ROUND((price_1 + price_2) * 0.95, 2) AS competitor_combined_price,
          ROUND(((price_1 + price_2) * 0.95) * 0.99, 2) AS bundle_price
        FROM pricing
        """,
        observation_mapping={
            "item_1_sk": "item_1_sk",
            "item_2_sk": "item_2_sk",
            "competitor_combined_price": "competitor_combined_price",
            "bundle_price": "bundle_price"
        },
    )
)

register(
    TemplateSQL(
        slug="the promise that needs validation",
        description="Overall delivery promise adherence and worst category.",
        sql="""
        WITH shipping AS (
          SELECT
            order_id::BIGINT AS order_id,
            ship_date::DATE AS ship_date,
            promised_delivery_date::DATE AS promised_date,
            actual_delivery_date::DATE AS actual_date
          FROM read_csv_auto('data/antm/data/logs/shipping_tracking.csv', dateformat='%Y-%m-%d')
          WHERE status = 'delivered'
        ),
        orders AS (
          SELECT
            order_id,
            date_diff('day', ship_date, promised_date) AS promise_days,
            CASE WHEN actual_date <= promised_date THEN 1 ELSE 0 END AS on_time
          FROM shipping
        ),
        overall AS (
          SELECT
            AVG(promise_days)::DOUBLE AS promise_days,
            AVG(on_time)::DOUBLE * 100 AS on_time_rate_percent,
            (1 - AVG(on_time)::DOUBLE) * 100 AS missed_rate_percent
          FROM orders
        ),
        order_categories AS (
          SELECT order_id, category
          FROM (
            SELECT
              ss_ticket_number AS order_id,
              i.i_category AS category,
              ROW_NUMBER() OVER (
                PARTITION BY ss_ticket_number
                ORDER BY SUM(ss_net_paid) DESC
              ) AS rn
            FROM store_sales ss
            JOIN item i ON i.i_item_sk = ss.ss_item_sk
            GROUP BY ss_ticket_number, i.i_category
          )
          WHERE rn = 1
        ),
        category_perf AS (
          SELECT
            oc.category,
            AVG(o.on_time)::DOUBLE * 100 AS on_time_rate_percent
          FROM orders o
          JOIN order_categories oc ON oc.order_id = o.order_id
          GROUP BY oc.category
          HAVING COUNT(*) > 0
          ORDER BY on_time_rate_percent ASC
          LIMIT 1
        )
        SELECT
          CAST(ROUND(overall.promise_days) AS INTEGER) AS promise_days,
          overall.on_time_rate_percent,
          overall.missed_rate_percent,
          category_perf.category AS worst_category,
          category_perf.on_time_rate_percent AS worst_category_on_time_rate_percent
        FROM overall
        CROSS JOIN category_perf
        """,
        observation_mapping={
            "promise_days": "promise_days",
            "on_time_rate_percent": "on_time_rate_percent",
            "missed_rate_percent": "missed_rate_percent",
            "worst_category": "worst_category",
            "worst_category_on_time_rate_percent": "worst_category_on_time_rate_percent",
        },
    )
)

register(
    TemplateSQL(
        slug="the warehouse that needs validation",
        description="Identify slowest warehouse restocks in Jan 2022 and CS ticket share.",
        sql="""
        WITH raw_shipments AS (
          SELECT column0 AS line
          FROM read_csv('data/antm/data/logs/warehouse_shipments.txt', columns={'column0': 'VARCHAR'}, sep='\n')
        ),
        shipments AS (
          SELECT
            regexp_extract(line, '(\\d{4}-\\d{2}-\\d{2} \\d{2}:\\d{2}:\\d{2})', 1)::TIMESTAMP AS ts,
            regexp_extract(line, 'warehouse_sk=(\\d+)', 1)::INT AS warehouse_sk
          FROM raw_shipments
          WHERE line LIKE '%shipment_received%'
            AND line LIKE '%warehouse_sk=%'
        ),
        jan_shipments AS (
          SELECT *
          FROM shipments
          WHERE strftime('%Y-%m', ts) = '2022-01'
        ),
        ordered AS (
          SELECT
            warehouse_sk,
            ts,
            LEAD(ts) OVER (PARTITION BY warehouse_sk ORDER BY ts) AS next_ts
          FROM jan_shipments
        ),
        durations AS (
          SELECT
            warehouse_sk,
            AVG(date_diff('day', ts, next_ts)) AS avg_days
          FROM ordered
          WHERE next_ts IS NOT NULL
          GROUP BY warehouse_sk
          ORDER BY avg_days DESC
          LIMIT 1
        ),
        cs_tickets AS (
          SELECT
            warehouse_sk,
            COUNT(*) AS ticket_count
          FROM read_json_auto('data/antm/data/logs/cs_tickets.jsonl')
          WHERE category = 'out_of_stock'
            AND strftime('%Y-%m', timestamp) = '2022-01'
          GROUP BY warehouse_sk
        ),
        total_tickets AS (
          SELECT SUM(ticket_count) AS total FROM cs_tickets
        )
        SELECT
          durations.warehouse_sk AS slowest_warehouse_sk,
          durations.avg_days AS avg_days_to_receive_shipment,
          (cs_tickets.ticket_count::DOUBLE / NULLIF(total_tickets.total, 0)) * 100 AS cs_ticket_percentage
        FROM durations
        LEFT JOIN cs_tickets ON cs_tickets.warehouse_sk = durations.warehouse_sk
        CROSS JOIN total_tickets
        """,
        observation_mapping={
            "slowest_warehouse_sk": "slowest_warehouse_sk",
            "avg_days_to_receive_shipment": "avg_days_to_receive_shipment",
            "cs_ticket_percentage": "cs_ticket_percentage",
        },
    )
)

register(
    TemplateSQL(
        slug="the traffic that comes from bots",
        description="Estimate bot traffic share in November 2022.",
        sql="""
        WITH raw AS (
          SELECT column0 AS line
          FROM read_csv('data/antm/data/logs/web_access_logs.txt', columns={'column0': 'VARCHAR'}, sep='\n')
        ),
        november AS (
          SELECT line
          FROM raw
          WHERE line LIKE '%[01/Nov/2022:%'
             OR line LIKE '%[02/Nov/2022:%'
             OR line LIKE '%[03/Nov/2022:%'
             OR line LIKE '%[04/Nov/2022:%'
             OR line LIKE '%[05/Nov/2022:%'
             OR line LIKE '%[06/Nov/2022:%'
             OR line LIKE '%[07/Nov/2022:%'
             OR line LIKE '%[08/Nov/2022:%'
             OR line LIKE '%[09/Nov/2022:%'
             OR line LIKE '%[10/Nov/2022:%'
             OR line LIKE '%[11/Nov/2022:%'
             OR line LIKE '%[12/Nov/2022:%'
             OR line LIKE '%[13/Nov/2022:%'
             OR line LIKE '%[14/Nov/2022:%'
             OR line LIKE '%[15/Nov/2022:%'
             OR line LIKE '%[16/Nov/2022:%'
             OR line LIKE '%[17/Nov/2022:%'
             OR line LIKE '%[18/Nov/2022:%'
             OR line LIKE '%[19/Nov/2022:%'
             OR line LIKE '%[20/Nov/2022:%'
             OR line LIKE '%[21/Nov/2022:%'
             OR line LIKE '%[22/Nov/2022:%'
             OR line LIKE '%[23/Nov/2022:%'
             OR line LIKE '%[24/Nov/2022:%'
             OR line LIKE '%[25/Nov/2022:%'
             OR line LIKE '%[26/Nov/2022:%'
             OR line LIKE '%[27/Nov/2022:%'
             OR line LIKE '%[28/Nov/2022:%'
             OR line LIKE '%[29/Nov/2022:%'
             OR line LIKE '%[30/Nov/2022:%'
        )
        SELECT
          COUNT(*) AS total_pageviews,
          '192.0.' AS bot_ip_prefix,
          SUM(CASE WHEN line LIKE '192.0.%' THEN 1 ELSE 0 END) AS bot_pageviews,
          (SUM(CASE WHEN line LIKE '192.0.%' THEN 1 ELSE 0 END)::DOUBLE / NULLIF(COUNT(*),0)) * 100 AS bot_percentage
        FROM november
        """,
        observation_mapping={
            "total_pageviews": "total_pageviews",
            "bot_ip_prefix": "bot_ip_prefix",
            "bot_pageviews": "bot_pageviews",
            "bot_percentage": "bot_percentage",
        },
    )
)

register(
    TemplateSQL(
        slug="the state that generates profit from NY",
        description="Total net profit from NY state in 2023.",
        sql="""
        SELECT
          ROUND(SUM(ss_net_profit), 1) AS net_profit
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN store s ON s.s_store_sk = ss.ss_store_sk
        WHERE dd.d_year = 2023
          AND s.s_state = 'NY'
        """,
        observation_mapping={
            "net_profit": "net_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the months that needs validation",
        description="Two months with highest total revenue overall.",
        sql="""
        WITH month_revenue AS (
          SELECT
            strftime('%B', dd.d_date) AS month_name,
            SUM(ss_net_paid) AS revenue
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          GROUP BY month_name
        ),
        ranked AS (
          SELECT
            month_name,
            revenue,
            ROW_NUMBER() OVER (ORDER BY revenue DESC) AS rn
          FROM month_revenue
        )
        SELECT 
          '[''' || string_agg(month_name, ''', ''' ORDER BY revenue DESC) || ''']' AS highest_revenue_months
        FROM ranked
        WHERE rn <= 2
        """,
        observation_mapping={
            "highest_revenue_months": "highest_revenue_months",
        },
    )
)

register(
    TemplateSQL(
        slug="the month that hits maximum sales",
        description="Month/year with maximum sales revenue.",
        sql="""
        WITH all_sales AS (
          SELECT
            dd.d_year AS year,
            dd.d_moy AS month,
            ss_net_paid AS revenue
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          UNION ALL
          SELECT
            dd.d_year,
            dd.d_moy,
            ws_net_paid
          FROM web_sales ws
          JOIN date_dim dd ON dd.d_date_sk = ws.ws_sold_date_sk
          UNION ALL
          SELECT
            dd.d_year,
            dd.d_moy,
            cs_net_paid
          FROM catalog_sales cs
          JOIN date_dim dd ON dd.d_date_sk = cs.cs_sold_date_sk
        ),
        month_sales AS (
          SELECT
            CAST(month AS INTEGER) AS month,
            CAST(year AS INTEGER) AS year,
            SUM(revenue) AS total_revenue
          FROM all_sales
          GROUP BY 1,2
        )
        SELECT month, year
        FROM month_sales
        ORDER BY total_revenue DESC
        LIMIT 1
        """,
        observation_mapping={
            "month": "month",
            "year": "year",
        },
    )
)

register(
    TemplateSQL(
        slug="the state that has highest profit",
        description="State with highest cumulative net profit.",
        sql="""
        SELECT
          s.s_state AS state,
          ROUND(SUM(ss_net_profit), 2) AS cumulative_profit
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN store s ON s.s_store_sk = ss.ss_store_sk
        WHERE dd.d_year = 2022
        GROUP BY s.s_state
        ORDER BY cumulative_profit DESC
        LIMIT 1
        """,
        observation_mapping={
            "state": "state",
            "cumulative_profit": "cumulative_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the state that has highest profit per customer",
        description="State with highest net profit per customer.",
        sql="""
        WITH state_stats AS (
          SELECT
            s.s_state AS state,
            SUM(ss_net_profit) AS total_profit,
            COUNT(DISTINCT ss.ss_customer_sk) AS customer_count
          FROM store_sales ss
          JOIN store s ON s.s_store_sk = ss.ss_store_sk
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE dd.d_year = 2022
          GROUP BY s.s_state
        )
        SELECT
          state,
          (total_profit / NULLIF(customer_count, 0)) AS profit_per_customer
        FROM state_stats
        ORDER BY profit_per_customer DESC
        LIMIT 1
        """,
        observation_mapping={
            "state": "state",
            "profit_per_customer": "profit_per_customer",
        },
    )
)

register(
    TemplateSQL(
        slug="the vendor that owes rebates",
        description="Q4 2022 on-time rate vs SLA threshold, calculate rebate owed.",
        sql="""
        WITH q4_shipping AS (
          SELECT
            order_id::BIGINT AS order_id,
            ship_date::DATE AS ship_date,
            promised_delivery_date::DATE AS promised_date,
            actual_delivery_date::DATE AS actual_date
          FROM read_csv_auto('data/antm/data/logs/shipping_tracking.csv', dateformat='%Y-%m-%d')
          WHERE status = 'delivered'
            AND strftime('%Y', ship_date) = '2022'
            AND CAST(strftime('%m', ship_date) AS INTEGER) IN (10, 11, 12)
        ),
        on_time_calc AS (
          SELECT
            COUNT(*) AS total_orders,
            SUM(CASE WHEN actual_date <= promised_date THEN 1 ELSE 0 END) AS on_time_orders
          FROM q4_shipping
        ),
        metrics AS (
          SELECT
            (on_time_orders::DOUBLE / NULLIF(total_orders, 0)) * 100 AS q4_2022_on_time_rate_percent,
            95.0 AS sla_threshold_percent,
            CASE
              WHEN (on_time_orders::DOUBLE / NULLIF(total_orders, 0)) * 100 < 95.0
              THEN (95.0 - (on_time_orders::DOUBLE / NULLIF(total_orders, 0)) * 100) * 10000.0
              ELSE 0.0
            END AS rebate_owed
          FROM on_time_calc
        )
        SELECT
          q4_2022_on_time_rate_percent,
          sla_threshold_percent,
          rebate_owed
        FROM metrics
        """,
        observation_mapping={
            "q4_2022_on_time_rate_percent": "q4_2022_on_time_rate_percent",
            "sla_threshold_percent": "sla_threshold_percent",
            "rebate_owed": "rebate_owed",
        },
    )
)

register(
    TemplateSQL(
        slug="the requests that go overdue",
        description="Deletion requests since 2018-07-01, compute overdue rate.",
        sql="""
        WITH requests AS (
          SELECT
            request_id,
            timestamp::TIMESTAMP AS request_ts,
            status,
            CASE
              WHEN status = 'completed' THEN
                (SELECT timestamp::TIMESTAMP
                 FROM read_json_auto('data/antm/data/logs/deletion_requests.jsonl') r2
                 WHERE r2.request_id = r1.request_id AND r2.status = 'completed')
              ELSE NULL
            END AS completed_ts
          FROM read_json_auto('data/antm/data/logs/deletion_requests.jsonl') r1
          WHERE timestamp::TIMESTAMP >= '2018-07-01'::TIMESTAMP
        ),
        with_days AS (
          SELECT
            request_id,
            request_ts,
            completed_ts,
            CASE
              WHEN completed_ts IS NULL THEN NULL
              ELSE date_diff('day', request_ts, completed_ts)
            END AS days_to_complete,
            CASE
              WHEN completed_ts IS NULL THEN 1
              WHEN date_diff('day', request_ts, completed_ts) > 30 THEN 1
              ELSE 0
            END AS is_overdue
          FROM requests
        ),
        summary AS (
          SELECT
            COUNT(*) AS total_requests,
            SUM(is_overdue) AS overdue_requests,
            (SUM(is_overdue)::DOUBLE / NULLIF(COUNT(*), 0)) * 100 AS overdue_rate_percent
          FROM with_days
        )
        SELECT
          total_requests,
          CAST(overdue_requests AS DOUBLE) AS overdue_requests,
          ROUND(overdue_rate_percent, 2) AS overdue_rate_percent
        FROM summary
        """,
        observation_mapping={
            "total_requests": "total_requests",
            "overdue_requests": "overdue_requests",
            "overdue_rate_percent": "overdue_rate_percent",
        },
    )
)

register(
    TemplateSQL(
        slug="the products that need recall",
        description="Q4 2020 defect reports: critical/high severity percentage and worst category.",
        sql="""
        WITH raw AS (
          SELECT column0 AS line
          FROM read_csv('data/antm/data/logs/product_defect_reports.txt', columns={'column0': 'VARCHAR'}, sep='\n')
        ),
        q4_2020 AS (
          SELECT line
          FROM raw
          WHERE (line LIKE '2020-10-%' OR line LIKE '2020-11-%' OR line LIKE '2020-12-%')
            AND line LIKE '%severity: %'
        ),
        parsed AS (
          SELECT
            line,
            regexp_extract(line, 'item_sk=(\\d+)', 1)::INT AS item_sk,
            CASE
              WHEN line LIKE '%severity: critical%' OR line LIKE '%severity: high%' THEN 1
              ELSE 0
            END AS is_severe
          FROM q4_2020
        ),
        with_category AS (
          SELECT
            p.item_sk,
            p.is_severe,
            i.i_category AS category
          FROM parsed p
          JOIN item i ON i.i_item_sk = p.item_sk
        ),
        overall AS (
          SELECT
            COUNT(*) AS q4_2020_defect_reports,
            SUM(is_severe)::DOUBLE / NULLIF(COUNT(*), 0) * 100 AS critical_high_severity_percent
          FROM with_category
        ),
        category_severe AS (
          SELECT
            category,
            SUM(is_severe)::DOUBLE / NULLIF(COUNT(*), 0) * 100 AS severe_percentage
          FROM with_category
          GROUP BY category
          ORDER BY severe_percentage DESC
          LIMIT 1
        )
        SELECT
          overall.q4_2020_defect_reports,
          overall.critical_high_severity_percent,
          category_severe.category AS worst_category,
          category_severe.severe_percentage AS worst_category_severe_percentage
        FROM overall
        CROSS JOIN category_severe
        """,
        observation_mapping={
            "q4_2020_defect_reports": "q4_2020_defect_reports",
            "critical_high_severity_percent": "critical_high_severity_percent",
            "worst_category": "worst_category",
            "worst_category_severe_percentage": "worst_category_severe_percentage",
        },
    )
)

register(
    TemplateSQL(
        slug="the item that exceeds baseline sales",
        description="Item SK 54321: discount level where quantity first exceeds 10x baseline, and revenue.",
        sql="""
        WITH baseline AS (
          SELECT AVG(ss_quantity) AS baseline_qty
          FROM store_sales
          WHERE ss_item_sk = 54321
            AND ss_ext_discount_amt = 0
        ),
        item_sales AS (
          SELECT
            ss.ss_quantity,
            ss.ss_ext_sales_price AS revenue,
            CASE
              WHEN ss.ss_ext_discount_amt = 0 THEN 0
              ELSE CAST(ROUND((ss.ss_ext_discount_amt / NULLIF(ss.ss_ext_list_price, 0)) * 100) AS INTEGER)
            END AS discount_pct,
            b.baseline_qty
          FROM store_sales ss
          CROSS JOIN baseline b
          WHERE ss.ss_item_sk = 54321
        ),
        by_discount AS (
          SELECT
            discount_pct,
            SUM(ss_quantity) AS quantity,
            SUM(revenue) AS revenue,
            MAX(baseline_qty) AS baseline_qty
          FROM item_sales
          GROUP BY discount_pct
          HAVING SUM(ss_quantity) > MAX(baseline_qty) * 10
          ORDER BY discount_pct ASC
        )
        SELECT
          discount_pct,
          CAST(quantity AS INTEGER) AS quantity,
          revenue
        FROM by_discount
        LIMIT 1
        """,
        observation_mapping={
            "discount_pct": "discount_pct",
            "quantity": "quantity",
            "revenue": "revenue",
        },
    )
)

register(
    TemplateSQL(
        slug="the month that hits maximum sales",
        description="Month/year with maximum sales revenue.",
        sql="""
        WITH all_sales AS (
          SELECT dd.d_year AS year, dd.d_moy AS month, ss_net_paid AS revenue
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          UNION ALL
          SELECT dd.d_year, dd.d_moy, ws_net_paid
          FROM web_sales ws
          JOIN date_dim dd ON dd.d_date_sk = ws.ws_sold_date_sk
          UNION ALL
          SELECT dd.d_year, dd.d_moy, cs_net_paid
          FROM catalog_sales cs
          JOIN date_dim dd ON dd.d_date_sk = cs.cs_sold_date_sk
        ),
        month_sales AS (
          SELECT
            CAST(month AS INTEGER) AS month,
            CAST(year AS INTEGER) AS year,
            SUM(revenue) AS total_revenue
          FROM all_sales
          GROUP BY 1,2
        )
        SELECT month, year
        FROM month_sales
        ORDER BY total_revenue DESC
        LIMIT 1
        """,
        observation_mapping={
            "month": "month",
            "year": "year",
        },
    )
)

register(
    TemplateSQL(
        slug="the state that has highest profit",
        description="State with highest cumulative net profit.",
        sql="""
        SELECT
          s.s_state AS state,
          ROUND(SUM(ss_net_profit), 2) AS cumulative_profit
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        JOIN store s ON s.s_store_sk = ss.ss_store_sk
        WHERE dd.d_year = 2022
        GROUP BY s.s_state
        ORDER BY cumulative_profit DESC
        LIMIT 1
        """,
        observation_mapping={
            "state": "state",
            "cumulative_profit": "cumulative_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the cohorts that have age gaps",
        description="ACV for 25-30 age cohort based on linear relationship, and revenue opportunity.",
        sql="""
        WITH today AS (SELECT DATE '2023-12-31' AS today_date),
        customer_ages AS (
          SELECT
            c.c_customer_sk,
            (2023 - c.c_birth_year) AS age,
            SUM(ss.ss_net_paid) AS total_revenue,
            COUNT(DISTINCT ss.ss_ticket_number) AS transaction_count
          FROM customer c
          JOIN store_sales ss ON ss.ss_customer_sk = c.c_customer_sk
          CROSS JOIN today
          WHERE c.c_birth_year IS NOT NULL
            AND (2023 - c.c_birth_year) BETWEEN 18 AND 65
          GROUP BY c.c_customer_sk, age
        ),
        age_buckets AS (
          SELECT
            CASE
              WHEN age < 25 THEN 'under_25'
              WHEN age BETWEEN 25 AND 30 THEN '25_30'
              WHEN age > 30 THEN 'over_30'
            END AS bucket,
            age,
            total_revenue,
            transaction_count,
            total_revenue / NULLIF(transaction_count, 0) AS acv
          FROM customer_ages
        ),
        other_buckets AS (
          SELECT AVG(acv) AS average_other_buckets
          FROM age_buckets
          WHERE bucket != '25_30'
        ),
        bucket_25_30 AS (
          SELECT
            COUNT(*) AS age_25_30_customer_count,
            AVG(acv) AS acv_25_30
          FROM age_buckets
          WHERE bucket = '25_30'
        ),
        revenue_opp AS (
          SELECT
            age_25_30_customer_count * acv_25_30 AS revenue_opportunity
          FROM bucket_25_30
          CROSS JOIN other_buckets
        )
        SELECT
          bucket_25_30.age_25_30_customer_count,
          other_buckets.average_other_buckets,
          bucket_25_30.acv_25_30,
          revenue_opp.revenue_opportunity
        FROM bucket_25_30
        CROSS JOIN other_buckets
        CROSS JOIN revenue_opp
        """,
        observation_mapping={
            "age_25_30_customer_count": "age_25_30_customer_count",
            "average_other_buckets": "average_other_buckets",
            "acv_25_30": "acv_25_30",
            "revenue_opportunity": "revenue_opportunity",
        },
    )
)

register(
    TemplateSQL(
        slug="the customer who migrates channels",
        description="Customer 33333 channel migration: returns in March 2021.",
        sql="""
        WITH march_2021_returns AS (
          SELECT
            COUNT(*) AS returns_in_march_2021,
            MAX(sr.sr_store_sk) AS return_store_sk,
            MAX(r.r_reason_desc) AS return_reason
          FROM store_returns sr
          JOIN reason r ON r.r_reason_sk = sr.sr_reason_sk
          JOIN date_dim dd ON dd.d_date_sk = sr.sr_returned_date_sk
          WHERE sr.sr_customer_sk = 33333
            AND dd.d_year = 2021
            AND dd.d_moy = 3
        )
        SELECT
          returns_in_march_2021,
          return_store_sk,
          return_reason
        FROM march_2021_returns
        """,
        observation_mapping={
            "returns_in_march_2021": "returns_in_march_2021",
            "return_store_sk": "return_store_sk",
            "return_reason": "return_reason",
        },
    )
)

register(
    TemplateSQL(
        slug="the store that gets cannibalized",
        description="Store #7 cannibalization by new store in H2 2021: category impact.",
        sql="""
        WITH h2_2021 AS (
          SELECT d_date_sk
          FROM date_dim
          WHERE d_year = 2021
            AND d_quarter_seq IN (486, 487)
        ),
        store_7_h1 AS (
          SELECT
            i.i_category AS category,
            SUM(ss.ss_net_paid) AS revenue
          FROM store_sales ss
          JOIN item i ON i.i_item_sk = ss.ss_item_sk
          WHERE ss.ss_store_sk = 7
            AND ss.ss_sold_date_sk IN (
              SELECT d_date_sk FROM date_dim
              WHERE d_year = 2021 AND d_quarter_seq IN (484, 485)
            )
          GROUP BY i.i_category
        ),
        store_7_h2 AS (
          SELECT
            i.i_category AS category,
            SUM(ss.ss_net_paid) AS revenue
          FROM store_sales ss
          JOIN item i ON i.i_item_sk = ss.ss_item_sk
          JOIN h2_2021 ON h2_2021.d_date_sk = ss.ss_sold_date_sk
          WHERE ss.ss_store_sk = 7
          GROUP BY i.i_category
        ),
        new_store AS (
          SELECT DISTINCT ss.ss_store_sk
          FROM store_sales ss
          JOIN h2_2021 ON h2_2021.d_date_sk = ss.ss_sold_date_sk
          WHERE ss.ss_store_sk != 7
            AND ss.ss_sold_date_sk NOT IN (
              SELECT d_date_sk FROM date_dim
              WHERE d_year = 2021 AND d_quarter_seq IN (484, 485)
            )
          GROUP BY ss.ss_store_sk
          ORDER BY ss.ss_store_sk DESC
          LIMIT 1
        ),
        new_store_h2 AS (
          SELECT
            i.i_category AS category,
            SUM(ss.ss_net_paid) AS revenue
          FROM store_sales ss
          JOIN item i ON i.i_item_sk = ss.ss_item_sk
          JOIN h2_2021 ON h2_2021.d_date_sk = ss.ss_sold_date_sk
          CROSS JOIN new_store
          WHERE ss.ss_store_sk = new_store.ss_store_sk
          GROUP BY i.i_category
        ),
        impact AS (
          SELECT
            COALESCE(s7.category, ns.category) AS category,
            COALESCE(ns.revenue, 0) - COALESCE(s7.revenue, 0) AS net_delta,
            (SELECT ss_store_sk FROM new_store) AS cannibalizing_store_sk,
            7 AS cannibalized_store_sk
          FROM store_7_h2 s7
          FULL OUTER JOIN new_store_h2 ns ON ns.category = s7.category
        )
        SELECT
          cannibalizing_store_sk,
          cannibalized_store_sk,
          category,
          net_delta
        FROM impact
        ORDER BY ABS(net_delta) DESC
        LIMIT 1
        """,
        observation_mapping={
            "cannibalizing_store_sk": "cannibalizing_store_sk",
            "cannibalized_store_sk": "cannibalized_store_sk",
            "category": "category",
            "net_delta": "net_delta",
        },
    )
)

register(
    TemplateSQL(
        slug="the customers who represent their segments",
        description="Segment customers by income/age, find exemplar customers, and most common item.",
        sql="""
        WITH customer_segments AS (
          SELECT
            c.c_customer_sk,
            CASE
              WHEN cd.cd_purchase_estimate < 50 THEN 'Low'
              WHEN cd.cd_purchase_estimate BETWEEN 50 AND 100 THEN 'Medium'
              ELSE 'High'
            END AS income_tier,
            CASE
              WHEN c.c_birth_year < 1970 THEN 'Young'
              ELSE 'Old'
            END AS age_group,
            SUM(ss.ss_net_paid) AS clv
          FROM customer c
          JOIN customer_demographics cd ON cd.cd_demo_sk = c.c_current_cdemo_sk
          JOIN store_sales ss ON ss.ss_customer_sk = c.c_customer_sk
          WHERE c.c_birth_year IS NOT NULL
          GROUP BY c.c_customer_sk, income_tier, age_group
        ),
        segment_stats AS (
          SELECT
            income_tier,
            age_group,
            SUM(clv) AS total_revenue,
            PERCENTILE_CONT(0.5) WITHIN GROUP (ORDER BY clv) AS median_clv
          FROM customer_segments
          GROUP BY income_tier, age_group
        ),
        top_segments AS (
          SELECT income_tier, age_group, median_clv
          FROM segment_stats
          ORDER BY total_revenue DESC
          LIMIT 3
        ),
        exemplars AS (
          SELECT
            cs.c_customer_sk,
            ABS(cs.clv - ts.median_clv) AS distance_from_median
          FROM customer_segments cs
          JOIN top_segments ts ON ts.income_tier = cs.income_tier 
            AND ts.age_group = cs.age_group
          ORDER BY distance_from_median
          LIMIT 9
        ),
        exemplar_purchases AS (
          SELECT
            ss.ss_item_sk,
            COUNT(*) AS purchase_count
          FROM store_sales ss
          JOIN exemplars e ON e.c_customer_sk = ss.ss_customer_sk
          GROUP BY ss.ss_item_sk
          ORDER BY purchase_count DESC
          LIMIT 1
        )
        SELECT
          ss_item_sk AS item_sk,
          CAST(purchase_count AS INTEGER) AS purchase_count
        FROM exemplar_purchases
        """,
        observation_mapping={
            "item_sk": "item_sk",
            "purchase_count": "purchase_count",
        },
    )
)

register(
    TemplateSQL(
        slug="the cohorts that retain poorly",
        description="Q4 cohort retention vs other quarters: lost 90-day revenue.",
        sql="""
        WITH customer_first_purchase AS (
          SELECT
            ss_customer_sk AS customer_sk,
            MIN(ss_sold_date_sk) AS first_purchase_date_sk
          FROM store_sales
          GROUP BY ss_customer_sk
        ),
        first_purchase_dates AS (
          SELECT
            cfp.customer_sk,
            cfp.first_purchase_date_sk,
            dd.d_qoy AS first_quarter,
            dd.d_year AS first_year,
            dd.d_date AS first_purchase_date
          FROM customer_first_purchase cfp
          JOIN date_dim dd ON dd.d_date_sk = cfp.first_purchase_date_sk
        ),
        q4_cohort AS (
          SELECT
            customer_sk,
            first_purchase_date,
            first_purchase_date + INTERVAL 90 DAY AS retention_date
          FROM first_purchase_dates
          WHERE first_quarter = 4
        ),
        q4_90_day AS (
          SELECT
            qc.customer_sk,
            COUNT(DISTINCT ss.ss_ticket_number) FILTER (WHERE dd_sale.d_date IS NOT NULL) AS transactions,
            COALESCE(SUM(ss.ss_net_paid) FILTER (WHERE dd_sale.d_date IS NOT NULL), 0) AS revenue
          FROM q4_cohort qc
          LEFT JOIN store_sales ss ON ss.ss_customer_sk = qc.customer_sk
          LEFT JOIN date_dim dd_sale
            ON dd_sale.d_date_sk = ss.ss_sold_date_sk
            AND dd_sale.d_date > qc.first_purchase_date
            AND dd_sale.d_date <= qc.retention_date
          GROUP BY qc.customer_sk
        ),
        q4_stats AS (
          SELECT
            COUNT(*) AS q4_cohort_size,
            COALESCE(AVG(CASE WHEN transactions > 0 THEN 1.0 ELSE 0.0 END) * 100, 0) AS q4_retention_rate,
            COALESCE(AVG(revenue), 0) AS q4_avg_90_day_revenue
          FROM q4_90_day
        ),
        other_cohorts AS (
          SELECT
            customer_sk,
            first_purchase_date,
            first_purchase_date + INTERVAL 90 DAY AS retention_date
          FROM first_purchase_dates
          WHERE first_quarter != 4
        ),
        other_90_day AS (
          SELECT
            oc.customer_sk,
            COUNT(DISTINCT ss.ss_ticket_number) FILTER (WHERE dd_sale.d_date IS NOT NULL) AS transactions,
            COALESCE(SUM(ss.ss_net_paid) FILTER (WHERE dd_sale.d_date IS NOT NULL), 0) AS revenue
          FROM other_cohorts oc
          LEFT JOIN store_sales ss ON ss.ss_customer_sk = oc.customer_sk
          LEFT JOIN date_dim dd_sale
            ON dd_sale.d_date_sk = ss.ss_sold_date_sk
            AND dd_sale.d_date > oc.first_purchase_date
            AND dd_sale.d_date <= oc.retention_date
          GROUP BY oc.customer_sk
        ),
        other_stats AS (
          SELECT
            COALESCE(AVG(CASE WHEN transactions > 0 THEN 1.0 ELSE 0.0 END) * 100, 0) AS other_retention_rate,
            COALESCE(AVG(revenue), 0) AS avg_90_day_revenue
          FROM other_90_day
        ),
        lost_revenue AS (
          SELECT
            qs.q4_cohort_size,
            qs.q4_retention_rate,
            GREATEST(os.other_retention_rate - qs.q4_retention_rate, 0) / 100.0
              * qs.q4_cohort_size * os.avg_90_day_revenue AS lost_90_day_revenue
          FROM q4_stats qs
          CROSS JOIN other_stats os
        )
        SELECT
          CAST(q4_cohort_size AS INTEGER) AS q4_cohort_size,
          q4_retention_rate,
          lost_90_day_revenue
        FROM lost_revenue
        """,
        observation_mapping={
            "q4_cohort_size": "q4_cohort_size",
            "q4_retention_rate": "q4_retention_rate",
            "lost_90_day_revenue": "lost_90_day_revenue",
        },
    )
)

register(
    TemplateSQL(
        slug="the supplier that packs efficiently",
        description="Supplier with highest average monetary value per pallet received.",
        sql="""
        SELECT
          supplier AS top_supplier,
          avg_value_per_pallet
        FROM read_csv_auto('data/output/supplier_packing_efficiency.csv')
        ORDER BY avg_value_per_pallet DESC
        LIMIT 1
        """,
        observation_mapping={
            "top_supplier": "top_supplier",
            "avg_value_per_pallet": "avg_value_per_pallet",
        },
    )
)

register(
    TemplateSQL(
        slug="the promotion that tests free shipping",
        description="July 2022 free shipping promotion: test vs control AOV and incremental revenue.",
        sql="""
        WITH july_2022 AS (
          SELECT d_date_sk
          FROM date_dim
          WHERE d_year = 2022
            AND d_moy = 7
        ),
        promotion AS (
          SELECT p.p_promo_sk, p.p_promo_name
          FROM promotion p
          JOIN date_dim dd ON dd.d_date_sk = p.p_start_date_sk
          WHERE dd.d_year = 2022
            AND dd.d_moy = 7
          ORDER BY p.p_start_date_sk
          LIMIT 1
        ),
        test_orders AS (
          SELECT
            ss.ss_customer_sk,
            ss.ss_ticket_number,
            SUM(ss.ss_net_paid) AS order_value
          FROM store_sales ss
          JOIN july_2022 j ON j.d_date_sk = ss.ss_sold_date_sk
          CROSS JOIN promotion p
          WHERE ss.ss_promo_sk = p.p_promo_sk
            AND ss.ss_net_paid > 50
          GROUP BY ss.ss_customer_sk, ss.ss_ticket_number
        ),
        control_orders AS (
          SELECT
            ss.ss_customer_sk,
            ss.ss_ticket_number,
            SUM(ss.ss_net_paid) AS order_value
          FROM store_sales ss
          JOIN july_2022 j ON j.d_date_sk = ss.ss_sold_date_sk
          CROSS JOIN promotion p
          WHERE (ss.ss_promo_sk != p.p_promo_sk OR ss.ss_promo_sk IS NULL)
            AND ss.ss_net_paid > 50
          GROUP BY ss.ss_customer_sk, ss.ss_ticket_number
        ),
        test_stats AS (
          SELECT
            COALESCE(AVG(order_value), 0.0) AS test_aov,
            COUNT(DISTINCT ss_customer_sk) AS test_users
          FROM test_orders
        ),
        control_stats AS (
          SELECT COALESCE(AVG(order_value), 0.0) AS control_aov
          FROM control_orders
        ),
        metrics AS (
          SELECT
            p.p_promo_sk AS promotion_sk,
            COALESCE(ts.test_aov, 0.0) AS test_aov,
            COALESCE(cs.control_aov, 0.0) AS control_aov,
            COALESCE(ts.test_aov, 0.0) - COALESCE(cs.control_aov, 0.0) AS incremental_aov,
            COALESCE(ts.test_aov, 0.0) - COALESCE(cs.control_aov, 0.0) AS incremental_revenue_per_customer
          FROM promotion p
          CROSS JOIN test_stats ts
          CROSS JOIN control_stats cs
        )
        SELECT
          promotion_sk,
          test_aov,
          control_aov,
          incremental_aov,
          incremental_revenue_per_customer
        FROM metrics
        """,
        observation_mapping={
            "promotion_sk": "promotion_sk",
            "test_aov": "test_aov",
            "control_aov": "control_aov",
            "incremental_aov": "incremental_aov",
            "incremental_revenue_per_customer": "incremental_revenue_per_customer",
        },
    )
)



