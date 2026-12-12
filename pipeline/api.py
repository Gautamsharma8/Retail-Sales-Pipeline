
from fastapi import FastAPI, HTTPException, Query
from pipeline.db_connection import get_connection

app = FastAPI(title="Retail Sales API")


# 1. HEALTH CHECK
@app.get("/health")
def health():

    try:
        conn = get_connection()
        conn.close()

        return {
            "status": "OK",
            "database": "Connected"
        }

    except Exception:
        return {
            "status": "Error",
            "database": "Disconnected"
        }


# 2. CUSTOMER SUMMARY
@app.get("/customers/{customer_id}/summary")
def customer_summary(customer_id: str):

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT
                c.customer_id,
                co.country_name,
                co.region,
                MIN(d.full_date) AS first_order_date,
                MAX(d.full_date) AS last_order_date,
                COUNT(DISTINCT f.invoice) AS total_invoices,
                SUM(f.gross_gbp) AS total_spend_gbp,
                SUM(f.gross_usd) AS total_spend_usd

            FROM dim_customer c

            JOIN fact_invoice_lines f
                ON c.customer_key = f.customer_key

            JOIN dim_country co
                ON f.country_key = co.country_key

            JOIN dim_date d
                ON f.date_key = d.date_key

            WHERE c.customer_id = %s

            GROUP BY
                c.customer_id,
                co.country_name,
                co.region
        """

        cursor.execute(query, (customer_id,))
        result = cursor.fetchone()

        if result is None:
            raise HTTPException(
                status_code=404,
                detail="Customer not found"
            )

        return result

    finally:
        cursor.close()
        conn.close()



# 3. TOP SELLING PRODUCTS
@app.get("/products/top")
def top_products(
    month: str = Query(
        ...,
        pattern=r"^\d{4}-(0[1-9]|1[0-2])$"
    ),
    limit: int = Query(10, ge=1, le=100)
):

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT
                p.stock_code,
                p.description,
                SUM(f.quantity) AS total_units_sold,
                ROUND(SUM(f.gross_usd), 2) AS revenue_usd

            FROM fact_invoice_lines f

            JOIN dim_product p
                ON f.product_key = p.product_key

            JOIN dim_date d
                ON f.date_key = d.date_key

            WHERE DATE_FORMAT(d.full_date, '%Y-%m') = %s
              AND f.is_cancellation = FALSE
              AND f.is_stock_writeoff = FALSE
              AND f.is_non_product = FALSE

            GROUP BY
                p.stock_code,
                p.description

            ORDER BY revenue_usd DESC

            LIMIT %s
        """

        cursor.execute(query, (month, limit))
        return cursor.fetchall()

    finally:
        cursor.close()
        conn.close()



# 4. MONTHLY KPIs
@app.get("/kpis/monthly")
def monthly_kpis(
    start: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    end: str = Query(..., pattern=r"^\d{4}-(0[1-9]|1[0-2])$"),
    region: str = None
):

    if start > end:
        raise HTTPException(
            status_code=422,
            detail="Start month cannot be after end month"
        )

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT
                DATE_FORMAT(d.full_date, '%Y-%m') AS month,
                COUNT(DISTINCT f.invoice) AS invoice_count,
                SUM(f.quantity) AS units_sold,
                ROUND(SUM(f.gross_gbp), 2) AS revenue_gbp,
                ROUND(SUM(f.gross_usd), 2) AS revenue_usd

            FROM fact_invoice_lines f

            JOIN dim_date d
                ON f.date_key = d.date_key

            JOIN dim_country co
                ON f.country_key = co.country_key

            WHERE d.full_date >= STR_TO_DATE(
                CONCAT(%s, '-01'), '%Y-%m-%d'
            )
            AND d.full_date < DATE_ADD(
                STR_TO_DATE(CONCAT(%s, '-01'), '%Y-%m-%d'),
                INTERVAL 1 MONTH
            )
            AND (
                %s IS NULL OR co.region = %s
            )
            AND f.is_cancellation = FALSE
            AND f.is_stock_writeoff = FALSE
            AND f.is_non_product = FALSE

            GROUP BY DATE_FORMAT(d.full_date, '%Y-%m')

            ORDER BY month
        """

        cursor.execute(
            query,
            (start, end, region, region)
        )

        return cursor.fetchall()

    finally:
        cursor.close()
        conn.close()


# 5. DATA QUALITY SUMMARY
@app.get("/data-quality/summary")
def data_quality_summary():

    conn = get_connection()
    cursor = conn.cursor(dictionary=True)

    try:
        query = """
            SELECT
                rule_code,
                COUNT(*) AS issue_count
            FROM data_quality_issue
            GROUP BY rule_code
            ORDER BY rule_code
        """

        cursor.execute(query)
        results = cursor.fetchall()

        total_query = """
            SELECT COUNT(*) AS total_issues
            FROM data_quality_issue
        """

        cursor.execute(total_query)
        total = cursor.fetchone()

        return {
            "total_issues": total["total_issues"],
            "issues_by_rule": results
        }

    finally:
        cursor.close()
        conn.close()