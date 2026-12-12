
import pandas as pd
from pathlib import Path
from decimal import Decimal
from pipeline.db_connection import get_connection

ROOT = Path(__file__).resolve().parents[1]

FILE = ROOT / "data" / "processed" / "cleaned_retail_data.csv"
ISSUE_FILE = ROOT / "data" / "processed" / "data_quality_issues.csv"


def money(value):
    if pd.isna(value):
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"))


def to_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def load_data():

    # Read cleaned data and quality issues
    df = pd.read_csv(FILE)
    issues_df = pd.read_csv(ISSUE_FILE)

    df["InvoiceDate"] = pd.to_datetime(df["InvoiceDate"])

    conn = get_connection()
    cursor = conn.cursor()

    try:
        # 1. Load customers
        customers = set(df["Customer ID"].astype(str))
        cursor.executemany(
            "INSERT IGNORE INTO dim_customer (customer_id) VALUES (%s)",
            [(x,) for x in customers]
        )

        # 2. Load products
        products = df[["StockCode", "Description"]].drop_duplicates()
        cursor.executemany(
            """INSERT IGNORE INTO dim_product
            (stock_code, description) VALUES (%s, %s)""",
            [(str(r.StockCode), None if pd.isna(r.Description)
              else str(r.Description)) for r in products.itertuples()]
        )

        # 3. Load countries
        countries = df[["country_name", "region"]].drop_duplicates()
        cursor.executemany(
            """INSERT IGNORE INTO dim_country
            (country_name, region) VALUES (%s, %s)""",
            [(r.country_name, r.region) for r in countries.itertuples()]
        )

        # 4. Load dates
        dates = df["InvoiceDate"].dt.date.unique()
        cursor.executemany(
            """INSERT IGNORE INTO dim_date
            (full_date, year, month, day)
            VALUES (%s, %s, %s, %s)""",
            [(d, d.year, d.month, d.day) for d in dates]
        )

        conn.commit()

        # Get dimension keys
        cursor.execute("SELECT customer_key, customer_id FROM dim_customer")
        customer_map = {v: k for k, v in cursor.fetchall()}

        cursor.execute("SELECT product_key, stock_code FROM dim_product")
        product_map = {v: k for k, v in cursor.fetchall()}

        cursor.execute(
            "SELECT country_key, country_name, region FROM dim_country"
        )
        country_map = {(n, r): k for k, n, r in cursor.fetchall()}

        cursor.execute("SELECT date_key, full_date FROM dim_date")
        date_map = {v: k for k, v in cursor.fetchall()}

        # 5. Reload fact table to avoid duplicates
        cursor.execute("DELETE FROM fact_invoice_lines")

        rows = []

        for r in df.itertuples(index=False):

            invoice_date = pd.Timestamp(r.InvoiceDate).date()
            fx_date = pd.Timestamp(r.fx_rate_date).date()

            rows.append((
                str(r.Invoice),
                customer_map[str(r._6)],
                product_map[str(r.StockCode)],
                country_map[(r.country_name, r.region)],
                date_map[invoice_date],
                int(r.Quantity),
                Decimal(str(r.Price)),
                money(r.gross_gbp),
                money(r.gross_usd),
                Decimal(str(r.fx_rate_used)),
                fx_date,
                to_bool(r.is_cancellation),
                to_bool(r.is_stock_writeoff),
                to_bool(r.is_non_product),
                to_bool(r.is_free_sample)
            ))

        cursor.executemany(
            """INSERT INTO fact_invoice_lines
            (invoice, customer_key, product_key, country_key, date_key,
             quantity, price_gbp, gross_gbp, gross_usd, fx_rate_used,
             fx_rate_date, is_cancellation, is_stock_writeoff,
             is_non_product, is_free_sample)
            VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s,
                    %s, %s, %s, %s, %s)""",
            rows
        )

        # 6. Reload quality issues to avoid duplicates
        cursor.execute("DELETE FROM data_quality_issue")

        issue_rows = [
            (
                str(r.rule_code),
                str(r.row_reference),
                str(r.issue_description),
                str(r.action_taken)
            )
            for r in issues_df.itertuples(index=False)
        ]

        if issue_rows:
            cursor.executemany(
                """INSERT INTO data_quality_issue
                (rule_code, row_reference, issue_description, action_taken)
                VALUES (%s, %s, %s, %s)""",
                issue_rows
            )

        conn.commit()

        print("\nMySQL loading successful!")
        print("Fact rows loaded:", len(rows))
        print("Quality issues loaded:", len(issue_rows))

    except Exception as error:
        conn.rollback()
        print("Loading failed:", error)

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    load_data()
