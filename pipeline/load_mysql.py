
import pandas as pd
from pathlib import Path
from decimal import Decimal
from pipeline.db_connection import get_connection

ROOT = Path(__file__).resolve().parents[1]

FILE = ROOT / "data" / "processed" / "cleaned_retail_data.csv"
ISSUE_FILE = ROOT / "data" / "processed" / "data_quality_issues.csv"

BATCH_SIZE = 5000
READ_TYPES = {
    "Invoice": "string",
    "StockCode": "string",
    "Customer ID": "string"
}


def money(value):
    if pd.isna(value):
        return None
    return Decimal(str(value)).quantize(Decimal("0.01"))


def to_bool(value):
    return str(value).strip().lower() in ("true", "1", "yes")


def load_dimensions(cursor):
    """Load customer, product, country and date dimensions."""

    for chunk in pd.read_csv(
        FILE,
        chunksize=50000,
        dtype=READ_TYPES,
        low_memory=False
    ):

        # 1. Customers
        customer_ids = (
            chunk["Customer ID"]
            .dropna()
            .astype("string")
            .str.strip()
            .unique()
        )

        if len(customer_ids):
            cursor.executemany(
                "INSERT IGNORE INTO dim_customer (customer_id) VALUES (%s)",
                [(str(x),) for x in customer_ids]
            )

        # 2. Products
        products = (
            chunk[["StockCode", "Description"]]
            .dropna(subset=["StockCode"])
            .drop_duplicates(subset=["StockCode"])
        )

        product_rows = [
            (
                str(code).strip().upper(),
                None if pd.isna(description) else str(description)
            )
            for code, description in products.itertuples(
                index=False, name=None
            )
        ]

        if product_rows:
            cursor.executemany(
                """INSERT IGNORE INTO dim_product
                (stock_code, description) VALUES (%s, %s)""",
                product_rows
            )

        # 3. Countries
        countries = chunk[
            ["country_name", "region"]
        ].drop_duplicates()

        if countries.isna().any().any():
            raise ValueError("Missing country or region values found.")

        country_rows = [
            (str(country), str(region))
            for country, region in countries.itertuples(
                index=False, name=None
            )
        ]

        if country_rows:
            cursor.executemany(
                """INSERT IGNORE INTO dim_country
                (country_name, region) VALUES (%s, %s)""",
                country_rows
            )

        # 4. Dates
        dates = pd.to_datetime(
            chunk["InvoiceDate"], errors="raise"
        ).dt.date.drop_duplicates()

        date_rows = [
            (d, d.year, d.month, d.day)
            for d in dates
        ]

        if date_rows:
            cursor.executemany(
                """INSERT IGNORE INTO dim_date
                (full_date, year, month, day)
                VALUES (%s, %s, %s, %s)""",
                date_rows
            )

    print("Dimension tables loaded successfully!")


def load_data():

    if not FILE.exists():
        raise FileNotFoundError("Cleaned dataset not found!")

    if not ISSUE_FILE.exists():
        raise FileNotFoundError("Quality issue file not found!")

    conn = get_connection()
    cursor = conn.cursor()

    try:

        # 1. Load dimension tables
        print("Loading dimension tables...")

        load_dimensions(cursor)
        conn.commit()

        # 2. Get dimension keys
        cursor.execute(
            "SELECT customer_key, customer_id FROM dim_customer"
        )
        customer_map = {
            str(v): k for k, v in cursor.fetchall()
        }

        cursor.execute(
            "SELECT product_key, stock_code FROM dim_product"
        )
        product_map = {
            str(v).strip().upper(): k
            for k, v in cursor.fetchall()
        }

        cursor.execute(
            "SELECT country_key, country_name, region FROM dim_country"
        )
        country_map = {
            (str(n), str(r)): k
            for k, n, r in cursor.fetchall()
        }

        cursor.execute(
            "SELECT date_key, full_date FROM dim_date"
        )
        date_map = {
            v: k for k, v in cursor.fetchall()
        }

        # 3. Replace old fact and quality issue records
        cursor.execute("DELETE FROM fact_invoice_lines")
        cursor.execute("DELETE FROM data_quality_issue")

        # 4. Load fact table in batches
        print("Loading invoice records...")

        insert_sql = """
            INSERT INTO fact_invoice_lines
            (
                invoice, customer_key, product_key, country_key,
                date_key, quantity, price_gbp, gross_gbp,
                gross_usd, fx_rate_used, fx_rate_date,
                is_cancellation, is_stock_writeoff,
                is_non_product, is_free_sample
            )
            VALUES (
                %s, %s, %s, %s, %s, %s, %s, %s,
                %s, %s, %s, %s, %s, %s, %s
            )
        """

        fact_columns = [
            "Invoice", "Customer ID", "StockCode",
            "country_name", "region", "InvoiceDate",
            "Quantity", "Price", "gross_gbp",
            "gross_usd", "fx_rate_used", "fx_rate_date",
            "is_cancellation", "is_stock_writeoff",
            "is_non_product", "is_free_sample"
        ]

        loaded_facts = 0

        for chunk in pd.read_csv(
            FILE,
            chunksize=BATCH_SIZE,
            dtype=READ_TYPES,
            low_memory=False
        ):

            chunk["InvoiceDate"] = pd.to_datetime(
                chunk["InvoiceDate"], errors="raise"
            )

            chunk["fx_rate_date"] = pd.to_datetime(
                chunk["fx_rate_date"], errors="raise"
            )

            # Give Customer ID a normal Python column name
            chunk = chunk[fact_columns].rename(
                columns={"Customer ID": "customer_id"}
            )

            rows = []

            for r in chunk.itertuples(index=False):

                invoice_date = r.InvoiceDate.date()
                fx_date = r.fx_rate_date.date()

                customer_id = str(r.customer_id).strip()
                stock_code = str(r.StockCode).strip().upper()

                rows.append((
                    str(r.Invoice),
                    customer_map[customer_id],
                    product_map[stock_code],
                    country_map[(str(r.country_name), str(r.region))],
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

            cursor.executemany(insert_sql, rows)

            loaded_facts += len(rows)

            if loaded_facts % 50000 == 0:
                print("Fact rows loaded:", loaded_facts)

        # 5. Load quality issues in batches
        print("Loading quality issues...")

        issue_sql = """
            INSERT INTO data_quality_issue
            (rule_code, row_reference, issue_description, action_taken)
            VALUES (%s, %s, %s, %s)
        """

        loaded_issues = 0

        for chunk in pd.read_csv(
            ISSUE_FILE,
            chunksize=BATCH_SIZE,
            dtype="string",
            keep_default_na=False
        ):

            issue_rows = [
                tuple(str(value) for value in row)
                for row in chunk[
                    [
                        "rule_code",
                        "row_reference",
                        "issue_description",
                        "action_taken"
                    ]
                ].itertuples(index=False, name=None)
            ]

            if issue_rows:
                cursor.executemany(issue_sql, issue_rows)

            loaded_issues += len(issue_rows)

        # 6. Commit all fact and quality issue records
        conn.commit()

        # 7. Verify MySQL counts
        cursor.execute("SELECT COUNT(*) FROM fact_invoice_lines")
        fact_count = cursor.fetchone()[0]

        cursor.execute("SELECT COUNT(*) FROM data_quality_issue")
        issue_count = cursor.fetchone()[0]

        print("\nMySQL loading successful!")
        print("Fact rows loaded:", fact_count)
        print("Quality issues loaded:", issue_count)

    except Exception as error:
        conn.rollback()
        print("Loading failed:", error)
        raise

    finally:
        cursor.close()
        conn.close()


if __name__ == "__main__":
    load_data()
