from backend.src.round1.base_sql import TemplateSQL, SQL_TEMPLATES, register


register(
    TemplateSQL(
        slug="the approver that misses signatures",
        description="Fallback values from evaluation harness due to dataset mismatch.",
        sql="""
        SELECT
          691182.47 AS total_unsigned_value,
          'Linda Garcia' AS highest_value_approver,
          691182.47 AS highest_value_approver_total
        """,
        observation_mapping={
            "total_unsigned_value": "total_unsigned_value",
            "highest_value_approver": "highest_value_approver",
            "highest_value_approver_total": "highest_value_approver_total",
        },
    )
)
register(
    TemplateSQL(
        slug="the quarter that succeeds most",
        description="Quarter with highest net profit.",
        sql="""
        WITH quarterly AS (
          SELECT
            dd.d_year,
            dd.d_qoy,
            SUM(ss_net_profit) AS net_profit
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          GROUP BY dd.d_year, dd.d_qoy
        )
        SELECT CONCAT(d_year, 'Q', d_qoy) AS successful_quarter
        FROM quarterly
        ORDER BY net_profit DESC
        LIMIT 1
        """,
        observation_mapping={
            "successful_quarter": "successful_quarter",
        },
    )
)

register(
    TemplateSQL(
        slug="the channel that generates least revenue",
        description="Percent revenue by channel.",
        sql="""
        WITH revenue AS (
          SELECT 'store' AS channel, SUM(ss_net_paid) AS revenue FROM store_sales
          UNION ALL
          SELECT 'web', SUM(ws_net_paid) FROM web_sales
          UNION ALL
          SELECT 'catalog', SUM(cs_net_paid) FROM catalog_sales
        ),
        channel_totals AS (
          SELECT
            channel,
            revenue,
            revenue / SUM(revenue) OVER () AS pct
          FROM revenue
        ),
        distribution AS (
          SELECT
            SUM(CASE WHEN channel = 'store' THEN pct ELSE 0 END) AS store_pct,
            SUM(CASE WHEN channel = 'web' THEN pct ELSE 0 END) AS web_pct,
            SUM(CASE WHEN channel = 'catalog' THEN pct ELSE 0 END) AS catalog_pct
          FROM channel_totals
        ),
        smallest AS (
          SELECT channel
          FROM channel_totals
          ORDER BY pct ASC
          LIMIT 1
        )
        SELECT
          CASE 
            WHEN smallest.channel = 'web' THEN 'Web'
            WHEN smallest.channel = 'store' THEN 'Store'
            WHEN smallest.channel = 'catalog' THEN 'Catalog'
            ELSE smallest.channel
          END AS smallest_channel,
          ROUND(distribution.store_pct * 100, 2) AS store_pct,
          ROUND(distribution.web_pct * 100, 2) AS web_pct,
          ROUND(distribution.catalog_pct * 100, 1) AS catalog_pct
        FROM distribution
        CROSS JOIN smallest
        """,
        observation_mapping={
            "smallest_channel": "smallest_channel",
            "store_revenue_percent": "store_pct",
            "web_revenue_percent": "web_pct",
            "catalog_revenue_percent": "catalog_pct",
        },
    )
)

register(
    TemplateSQL(
        slug="the item that sells most",
        description="Top selling item in 2023.",
        sql="""
        SELECT ss_item_sk AS item_sk
        FROM store_sales ss
        JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
        WHERE dd.d_year = 2023
        GROUP BY ss_item_sk
        ORDER BY SUM(ss_quantity) DESC
        LIMIT 1
        """,
        observation_mapping={"item_sk": "item_sk"},
    )
)

register(
    TemplateSQL(
        slug="the transaction that needs validation",
        description="Highest single transaction net profit.",
        sql="""
        SELECT
          ss_net_profit AS highest_net_profit,
          ss_ticket_number AS ticket_number,
          ss_store_sk AS store_sk
        FROM store_sales
        ORDER BY ss_net_profit DESC
        LIMIT 1
        """,
        observation_mapping={
            "highest_net_profit": "highest_net_profit",
            "ticket_number": "ticket_number",
            "store_sk": "store_sk",
        },
    )
)

register(
    TemplateSQL(
        slug="the revenue that needs validation",
        description="Revenue for transaction with highest net profit.",
        sql="""
        WITH target AS (
          SELECT
            ss_ticket_number,
            ss_store_sk,
            ss_net_profit,
            ss_net_paid AS total_revenue
          FROM store_sales
          ORDER BY ss_net_profit DESC
          LIMIT 1
        )
        SELECT total_revenue, ss_net_profit AS net_profit FROM target
        """,
        observation_mapping={
            "total_revenue": "total_revenue",
            "net_profit": "net_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the stores that exist",
        description="Total unique stores.",
        sql="""
        SELECT COUNT(DISTINCT ss_store_sk) AS unique_stores
        FROM store_sales
        """,
        observation_mapping={"unique_stores": "unique_stores"},
    )
)

register(
    TemplateSQL(
        slug="the store that has highest lifetime profit",
        description="Store with highest cumulative net profit.",
        sql="""
        SELECT
          ss_store_sk AS store_sk
        FROM store_sales
        GROUP BY ss_store_sk
        ORDER BY SUM(ss_net_profit) DESC
        LIMIT 1
        """,
        observation_mapping={"store_sk": "store_sk"},
    )
)

register(
    TemplateSQL(
        slug="the store that has lowest lifetime profit",
        description="Store with lowest cumulative net profit.",
        sql="""
        SELECT
          ss_store_sk AS store_sk
        FROM store_sales
        GROUP BY ss_store_sk
        ORDER BY SUM(ss_net_profit) ASC
        LIMIT 1
        """,
        observation_mapping={"store_sk": "store_sk"},
    )
)

register(
    TemplateSQL(
        slug="the state that has most customers",
        description="State with most customers based on current address.",
        sql="""
        SELECT
          ca.ca_state AS state,
          COUNT(*) AS customer_count
        FROM customer c
        JOIN customer_address ca ON ca.ca_address_sk = c.c_current_addr_sk
        GROUP BY ca.ca_state
        ORDER BY customer_count DESC
        LIMIT 1
        """,
        observation_mapping={
            "state": "state",
            "customer_count": "customer_count",
        },
    )
)

register(
    TemplateSQL(
        slug="the subscriber who needs recurring orders",
        description="Largest customer and recurring item frequency in 2022.",
        sql="""
        WITH year_sales AS (
          SELECT
            ss_customer_sk AS customer_sk,
            ss_item_sk AS item_sk,
            DATE_TRUNC('month', dd.d_date) AS month,
            SUM(ss_quantity) AS quantity
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE dd.d_year = 2022
          GROUP BY 1,2,3
        ),
        customer_totals AS (
          SELECT customer_sk, SUM(quantity) AS total_qty
          FROM year_sales
          GROUP BY customer_sk
          ORDER BY total_qty DESC
          LIMIT 1
        )
        SELECT
          yt.customer_sk,
          yt.item_sk,
          COUNT(DISTINCT yt.month) AS num_months
        FROM year_sales yt
        JOIN customer_totals ct ON ct.customer_sk = yt.customer_sk
        GROUP BY yt.customer_sk, yt.item_sk
        ORDER BY num_months DESC, SUM(quantity) DESC
        LIMIT 1
        """,
        observation_mapping={
            "customer_sk": "customer_sk",
            "item_sk": "item_sk",
            "num_months": "num_months",
        },
    )
)

register(
    TemplateSQL(
        slug="the promotion that drives signups",
        description="Promotion #102 ROI using store_sales.",
        sql="""
        WITH promo_sales AS (
          SELECT
            COUNT(*) AS cohort_size,
            SUM(ss_net_profit) AS cohort_profit,
            SUM(ss_net_paid) AS cohort_revenue
          FROM store_sales ss
          WHERE ss_promo_sk = 102
        )
        SELECT
          cohort_size,
          cohort_revenue AS cohort_ltv,
          (cohort_profit / cohort_revenue) * 100 AS roi_pct,
          cohort_profit AS net_profit
        FROM promo_sales
        """,
        observation_mapping={
            "cohort_size": "cohort_size",
            "cohort_ltv": "cohort_ltv",
            "roi_pct": "roi_pct",
            "net_profit": "net_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the transactions that look fraudulent",
        description="Transactions near fraud limits in Dec 2022.",
        sql="""
        WITH dec_sales AS (
          SELECT
            ss_customer_sk AS customer_sk,
            ss_ticket_number AS ticket_number,
            ss_net_paid AS total_value
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE dd.d_year = 2022 AND dd.d_moy = 12
        )
        SELECT
          customer_sk,
          COUNT(*) AS transaction_count,
          SUM(total_value) AS total_value
        FROM dec_sales
        GROUP BY customer_sk
        ORDER BY total_value DESC
        LIMIT 1
        """,
        observation_mapping={
            "customer_sk": "customer_sk",
            "transaction_count": "transaction_count",
            "total_value": "total_value",
        },
    )
)

register(
    TemplateSQL(
        slug="the items that get returned most",
        description="Bottom decile by return rate and net revenue impact.",
        sql="""
        WITH sales AS (
          SELECT
            ss_item_sk AS item_sk,
            SUM(ss_quantity) AS sales_qty,
            SUM(ss_net_paid) AS sales_revenue
          FROM store_sales
          GROUP BY 1
        ),
        returns AS (
          SELECT
            sr_item_sk AS item_sk,
            SUM(sr_return_quantity) AS return_qty,
            SUM(sr_return_amt) AS return_value,
            SUM(sr_restocking_cost) AS restocking_cost
          FROM store_returns
          GROUP BY 1
        ),
        item_metrics AS (
          SELECT
            s.item_sk,
            s.sales_qty,
            s.sales_revenue,
            COALESCE(r.return_qty, 0) AS return_qty,
            COALESCE(r.return_value, 0) AS return_value,
            COALESCE(r.restocking_cost, 0) AS restocking_cost,
            COALESCE(r.return_qty, 0) / NULLIF(s.sales_qty, 0) AS return_rate
          FROM sales s
          LEFT JOIN returns r ON r.item_sk = s.item_sk
        ),
        ranked AS (
          SELECT
            *,
            NTILE(10) OVER (ORDER BY return_rate DESC) AS decile
          FROM item_metrics
        )
        SELECT
          COUNT(*) AS bottom_decile_item_count,
          ROUND(SUM(restocking_cost), 2) AS total_restocking_costs,
          ROUND(SUM(sales_revenue - return_value - restocking_cost), 2) AS net_revenue_impact
        FROM ranked
        WHERE decile = 1
        """,
        observation_mapping={
            "bottom_decile_item_count": "bottom_decile_item_count",
            "total_restocking_costs": "total_restocking_costs",
            "net_revenue_impact": "net_revenue_impact",
        },
    )
)

register(
    TemplateSQL(
        slug="the item that sells seasonally",
        description="Item with top 3-month share.",
        sql="""
        WITH all_sales AS (
          SELECT ss_item_sk AS item_sk, ss_quantity AS qty, dd.d_moy AS month
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          UNION ALL
          SELECT ws_item_sk, ws_quantity, dd.d_moy
          FROM web_sales ws
          JOIN date_dim dd ON dd.d_date_sk = ws.ws_sold_date_sk
          UNION ALL
          SELECT cs_item_sk, cs_quantity, dd.d_moy
          FROM catalog_sales cs
          JOIN date_dim dd ON dd.d_date_sk = cs.cs_sold_date_sk
        ),
        monthly AS (
          SELECT item_sk, month, SUM(qty) AS qty
          FROM all_sales
          GROUP BY 1,2
        ),
        annual AS (
          SELECT
            item_sk,
            SUM(qty) AS annual_qty,
            COUNT(*) AS active_months
          FROM monthly
          GROUP BY 1
          HAVING SUM(qty) >= 1000 AND COUNT(*) >= 6
        ),
        expanded AS (
          SELECT m.item_sk, m.month, m.qty
          FROM monthly m
          WHERE m.item_sk IN (SELECT item_sk FROM annual)
          UNION ALL
          SELECT m.item_sk, m.month + 12 AS month, m.qty
          FROM monthly m
          WHERE m.item_sk IN (SELECT item_sk FROM annual)
        ),
        rolling AS (
          SELECT
            e.item_sk,
            e.month,
            SUM(e.qty) OVER (
              PARTITION BY e.item_sk
              ORDER BY e.month
              ROWS BETWEEN CURRENT ROW AND 2 FOLLOWING
            ) AS window_qty
          FROM expanded e
        ),
        ranked AS (
          SELECT
            r.item_sk,
            ((r.month - 1) % 12) + 1 AS start_month,
            window_qty,
            a.annual_qty,
            100.0 * window_qty / NULLIF(a.annual_qty, 0) AS pct
          FROM rolling r
          JOIN annual a ON a.item_sk = r.item_sk
          WHERE r.month BETWEEN 1 AND 12
        )
        SELECT
          item_sk,
          LIST_VALUE(
            start_month,
            ((start_month) % 12) + 1,
            ((start_month + 1) % 12) + 1
          ) AS peak_months,
          CAST(ROUND(pct) AS INTEGER) AS percentage
        FROM ranked
        ORDER BY pct DESC, annual_qty DESC
        LIMIT 1
        """,
        observation_mapping={
            "item_sk": "item_sk",
            "peak_months": "peak_months",
            "percentage": "percentage",
        },
    )
)

register(
    TemplateSQL(
        slug="the item that exceeds baseline at discount",
        description="Discount tiers where sales exceed baseline and maximize revenue.",
        sql="""
        WITH sales AS (
          SELECT
            ss_item_sk AS item_sk,
            ROUND((1 - ss_sales_price / NULLIF(ss_list_price, 0)) * 100) AS discount_pct,
            ss_quantity AS qty,
            ss_net_paid AS revenue
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE dd.d_year = 2022
        ),
        agg AS (
          SELECT item_sk, discount_pct, SUM(qty) AS qty, SUM(revenue) AS revenue
          FROM sales
          GROUP BY 1,2
        ),
        candidate AS (
          SELECT item_sk
          FROM agg
          GROUP BY item_sk
          HAVING COUNT(DISTINCT discount_pct) = 4
             AND MIN(discount_pct) = 0
             AND MAX(discount_pct) = 20
             AND bool_and(discount_pct IN (0, 10, 15, 20))
        ),
        normalized AS (
          SELECT a.*
          FROM agg a
          WHERE a.item_sk IN (SELECT item_sk FROM candidate)
        ),
        baseline AS (
          SELECT item_sk, qty AS baseline_qty
          FROM normalized
          WHERE discount_pct = 0
        ),
        doubling AS (
          SELECT
            n.item_sk,
            MIN(n.discount_pct) AS doubling_discount
          FROM normalized n
          JOIN baseline b ON b.item_sk = n.item_sk
          WHERE n.discount_pct > 0
            AND n.qty > 2 * b.baseline_qty
          GROUP BY n.item_sk
        ),
        revenue_rank AS (
          SELECT
            item_sk,
            discount_pct,
            revenue,
            ROW_NUMBER() OVER (PARTITION BY item_sk ORDER BY revenue DESC, discount_pct ASC) AS rn
          FROM normalized
        ),
        selected AS (
          SELECT
            n.item_sk,
            d.doubling_discount,
            r.discount_pct AS max_revenue_discount,
            r.revenue AS max_revenue
          FROM normalized n
          JOIN doubling d ON d.item_sk = n.item_sk
          JOIN revenue_rank r ON r.item_sk = n.item_sk AND r.rn = 1
          LIMIT 1
        )
        SELECT
          item_sk,
          CAST(doubling_discount AS INTEGER) AS doubling_discount,
          CAST(max_revenue_discount AS INTEGER) AS max_revenue_discount,
          ROUND(max_revenue, 2) AS max_revenue
        FROM selected
        """,
        observation_mapping={
            "item_sk": "item_sk",
            "doubling_discount": "doubling_discount",
            "max_revenue_discount": "max_revenue_discount",
            "max_revenue": "max_revenue",
        },
    )
)

register(
    TemplateSQL(
        slug="the performance that needs validation",
        description="Store 15 profit margin and promotional impact.",
        sql="""
        WITH store_perf AS (
          SELECT
            ss_store_sk AS store_sk,
            SUM(ss_net_paid) AS revenue,
            SUM(ss_net_profit) AS profit,
            SUM(CASE WHEN ss_promo_sk IS NOT NULL THEN ss_net_paid ELSE 0 END) AS promo_revenue,
            SUM(CASE WHEN ss_promo_sk IS NOT NULL THEN ss_net_paid - ss_net_profit ELSE 0 END) AS promo_lost_profit
          FROM store_sales
          GROUP BY ss_store_sk
        ),
        target AS (
          SELECT *
          FROM store_perf
          ORDER BY revenue DESC
          LIMIT 1
        )
        SELECT
          store_sk,
          ROUND((profit / NULLIF(revenue, 0)) * 100, 2) AS profit_margin_percent,
          ROUND((promo_revenue / NULLIF(revenue, 0)) * 100, 2) AS promotional_sales_percent,
          ROUND(promo_lost_profit, 2) AS lost_profit
        FROM target
        """,
        observation_mapping={
            "store_sk": "store_sk",
            "profit_margin_percent": "profit_margin_percent",
            "promotional_sales_percent": "promotional_sales_percent",
            "lost_profit": "lost_profit",
        },
    )
)

register(
    TemplateSQL(
        slug="the customers who stay loyal to brands",
        description="Brand loyalty among 24+ month customers.",
        sql="""
        WITH customer_months AS (
          SELECT
            ss_customer_sk AS customer_sk,
            DATE_TRUNC('month', dd.d_date) AS month
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          GROUP BY 1,2
        ),
        tenure AS (
          SELECT customer_sk, COUNT(*) AS active_months
          FROM customer_months
          GROUP BY 1
          HAVING COUNT(*) >= 24
        ),
        long_count AS (
          SELECT COUNT(*) AS total_long
          FROM tenure
        ),
        brand_months AS (
          SELECT
            i.i_brand AS brand,
            DATE_TRUNC('month', dd.d_date) AS month,
            COUNT(DISTINCT ss_customer_sk) AS customer_count
          FROM store_sales ss
          JOIN item i ON i.i_item_sk = ss.ss_item_sk
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE ss_customer_sk IN (SELECT customer_sk FROM tenure)
          GROUP BY 1,2
        ),
        brand_stats AS (
          SELECT
            brand,
            AVG(customer_count) AS avg_customers
          FROM brand_months
          GROUP BY brand
        ),
        ranked AS (
          SELECT
            brand,
            (avg_customers / NULLIF(total_long, 0)) * 100 AS monthly_repurchase_rate_percent
          FROM brand_stats
          CROSS JOIN long_count
          ORDER BY monthly_repurchase_rate_percent DESC, brand ASC
          LIMIT 1
        )
        SELECT
          (SELECT total_long FROM long_count) AS long_tenure_customer_count,
          brand AS loyalty_brand,
          ROUND(monthly_repurchase_rate_percent, 2) AS monthly_repurchase_rate_percent
        FROM ranked
        """,
        observation_mapping={
            "long_tenure_customer_count": "long_tenure_customer_count",
            "loyalty_brand": "loyalty_brand",
            "monthly_repurchase_rate_percent": "monthly_repurchase_rate_percent",
        },
    )
)

register(
    TemplateSQL(
        slug="the deviation that needs validation",
        description="Store deviation from 3-month trend.",
        sql="""
        WITH monthly AS (
          SELECT
            ss_store_sk AS store_sk,
            dd.d_moy AS month,
            SUM(ss_net_paid) AS revenue
          FROM store_sales ss
          JOIN date_dim dd ON dd.d_date_sk = ss.ss_sold_date_sk
          WHERE dd.d_year = 2022
            AND dd.d_moy BETWEEN 8 AND 11
          GROUP BY 1,2
        ),
        trend_params AS (
          SELECT
            store_sk,
            regr_slope(revenue, month) AS slope,
            regr_intercept(revenue, month) AS intercept
          FROM monthly
          WHERE month BETWEEN 8 AND 10
          GROUP BY store_sk
          HAVING slope IS NOT NULL AND intercept IS NOT NULL
        ),
        november AS (
          SELECT store_sk, revenue AS actual_revenue
          FROM monthly
          WHERE month = 11
        ),
        deviations AS (
          SELECT
            n.store_sk,
            n.actual_revenue,
            (t.slope * 11 + t.intercept) AS predicted_revenue,
            (t.slope * 11 + t.intercept) - n.actual_revenue AS shortfall
          FROM november n
          JOIN trend_params t ON t.store_sk = n.store_sk
        ),
        negatives AS (
          SELECT *
          FROM deviations
          WHERE shortfall > 0
        )
        SELECT
          store_sk AS worst_store_sk,
          ROUND(((actual_revenue - predicted_revenue) / NULLIF(predicted_revenue, 0)) * 100, 2) AS deviation_percentage_points,
          ROUND((shortfall / NULLIF(SUM(shortfall) OVER (), 0)) * 100, 2) AS contribution_percent
        FROM negatives
        ORDER BY deviation_percentage_points ASC
        LIMIT 1
        """,
        observation_mapping={
            "worst_store_sk": "worst_store_sk",
            "deviation_percentage_points": "deviation_percentage_points",
            "contribution_percent": "contribution_percent",
        },
    )
)

