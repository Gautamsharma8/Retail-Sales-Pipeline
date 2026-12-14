import pandas as pd
from pathlib import Path
from decimal import Decimal

from pipeline.cleaning_rules import (
    remove_exact_duplicates,
    cancellation_flags,
    stock_writeoff_flags,
    normalize_customer_ids,
    non_product_flags,
    price_flags,
    calculate_gross_gbp,
    apply_exchange_rates,
    map_country_regions
)
# Find project folder
ROOT = Path(__file__).resolve().parents[1]

# Raw data folder
RAW = ROOT / "data" / "raw"

# Complete company dataset
FILE = RAW / "online_retail_II.csv"

if not FILE.exists():
    raise FileNotFoundError("Complete dataset not found!")

# Expected column names
columns = [
    "Invoice", "StockCode", "Description",
    "Quantity", "InvoiceDate", "Price",
    "Customer ID", "Country"
]

# Read complete dataset
df = pd.read_csv(
    FILE,
    encoding="utf-8",
    low_memory=False
)

# Verify columns
if list(df.columns) != columns:
    raise ValueError("Dataset columns do not match!")

# Keep expected columns
df = df[columns].copy()

# Create original row reference
df["source_row_id"] = range(1, len(df) + 1)

# Store data quality issues
quality_issues = []

print("Total raw rows:", len(df))



# R1: Remove exact duplicates

before = len(df)

# Use tested cleaning function
df_after_r1, duplicate_mask = remove_exact_duplicates(df)

# Record duplicate rows before removing them
duplicates = df[duplicate_mask]

# Record duplicate rows before removing them
duplicates = df[duplicate_mask]

for row in duplicates.itertuples(index=False):
    quality_issues.append((
        "R1",
        str(row.source_row_id),
        "Exact duplicate row found",
        "Duplicate removed; first occurrence kept"
    ))

# Remove duplicate rows
df = df_after_r1

after = len(df)

print("Rows before removing duplicates:", before)
print("Duplicate rows removed:", before - after)
print("Rows after R1:", after)



# R2: Identify cancellations and stock write-offs

# Use tested functions for R2
df["is_cancellation"] = cancellation_flags(
    df["Invoice"]
)

df["is_stock_writeoff"] = stock_writeoff_flags(
    df["Quantity"],
    df["is_cancellation"]
)

# Record cancellation rows
cancellation_rows = df[df["is_cancellation"]]

for row in cancellation_rows.itertuples(index=False):
    quality_issues.append((
        "R2",
        str(row.source_row_id),
        "Cancellation invoice found",
        "Flagged as cancellation"
    ))

# Record stock write-off rows
writeoff_rows = df[df["is_stock_writeoff"]]

for row in writeoff_rows.itertuples(index=False):
    quality_issues.append((
        "R2",
        str(row.source_row_id),
        "Negative quantity on normal invoice",
        "Flagged as stock write-off"
    ))

cancellations = df["is_cancellation"].sum()
stock_writeoffs = df["is_stock_writeoff"].sum()

print("\nR2 - CANCELLATION CHECK")
print("Cancellation rows:", cancellations)
print("Stock write-off rows:", stock_writeoffs)
print("Rows after R2:", len(df))



# R3: Handle customers without an ID

# Use tested function to normalize customer IDs
df["Customer ID"], df["customer_id_missing"] = (
    normalize_customer_ids(df["Customer ID"])
)

# Record missing customer ID rows
missing_rows = df[df["customer_id_missing"]]

for row in missing_rows.itertuples(index=False):
    quality_issues.append((
        "R3",
        str(row.source_row_id),
        "Missing customer ID",
        "Replaced with UNKNOWN_CUSTOMER"
    ))

# Display results
missing_customers = df["customer_id_missing"].sum()

print("\nR3 - MISSING CUSTOMER CHECK")
print("Missing customer rows:", missing_customers)
print("Rows after R3:", len(df))


# R4: Identify non-product codes

non_products = pd.read_csv(
    ROOT / "data" / "reference" / "non_product_codes.csv"
)

exclude_codes = (
    non_products["stock_code"].astype(str).str.strip().str.upper()
)

# Use tested function for R4
df["is_non_product"] = non_product_flags(
    df["StockCode"],
    exclude_codes
)
# Record non-product rows
non_product_rows = df[df["is_non_product"]]

for row in non_product_rows.itertuples(index=False):
    quality_issues.append((
        "R4",
        str(row.source_row_id),
        "Non-product code found",
        "Flagged and excluded from product revenue"
    ))

non_product_count = df["is_non_product"].sum()

print("\nR4 - NON-PRODUCT CHECK")
print("Non-product rows:", non_product_count)
print("Rows after R4:", len(df))


# R5: Check odd prices

# Use tested function for R5
df["is_free_sample"], negative_price_mask = price_flags(
    df["Price"]
)

# Record free sample rows
free_sample_rows = df[df["is_free_sample"]]

for row in free_sample_rows.itertuples(index=False):
    quality_issues.append((
        "R5",
        str(row.source_row_id),
        "Zero price found - free sample",
        "Kept row; excluded from revenue"
    ))

# Identify negative prices (mistakes)
negative_prices = df[negative_price_mask].copy()

# Record negative price rows
for row in negative_prices.itertuples(index=False):
    quality_issues.append((
        "R5",
        str(row.source_row_id),
        "Negative price found",
        "Rejected row and saved in rejected file"
    ))

# Save rejected rows in a log
REJECTED = ROOT / "data" / "rejected"
REJECTED.mkdir(parents=True, exist_ok=True)

negative_prices.to_csv(
    REJECTED / "negative_price_rows.csv",
    index=False
)

# Remove negative-price rows, but keep zero-price rows
df = df[df["Price"] >= 0].copy()

print("\nR5 - ODD PRICE CHECK")
print("Free sample rows:", df["is_free_sample"].sum())
print("Rejected negative price rows:", len(negative_prices))
print("Rows after R5:", len(df))


# R6: Calculate line total using Decimal

df["gross_gbp"] = calculate_gross_gbp(
    df["Quantity"],
    df["Price"]
)   

print("\nR6 - LINE TOTAL CHECK")
print("Rows with line totals:", len(df))
print("First 5 line totals:")

for amount in df["gross_gbp"].head():
    print(amount)






# R7: Convert GBP to USD using historical exchange rates

# Read exchange rate reference file
fx = pd.read_csv(
    ROOT / "data" / "reference" / "fx_rates_gbp_usd.csv"
)

# Use tested R7 function
df, missing_rate_rows = apply_exchange_rates(df, fx)

# Record missing exchange rate issues
for row in missing_rate_rows.itertuples(index=False):
    quality_issues.append((
        "R7",
        str(row.source_row_id),
        "No earlier or same-day GBP to USD rate found",
        "Flagged; conversion stopped"
    ))

missing_rates = len(missing_rate_rows)

print("\nR7 - CURRENCY CONVERSION CHECK")
print("Rows before currency conversion:", len(df))
print("Rows without exchange rates:", missing_rates)

if missing_rates > 0:
    raise ValueError(
        "Some rows have no available earlier exchange rate."
    )

print("Rows after currency conversion:", len(df))
print("First 5 USD line totals:")
print(df["gross_usd"].head())


# R8: Map country and region

# Read country reference file
countries = pd.read_csv(
    ROOT / "data" / "reference" / "country_region.csv"
)

# Create matching keys
df["_country_key"] = (
    df["Country"].astype("string").str.strip().str.casefold()
)

countries["_country_key"] = (
    countries["country_raw"].astype("string").str.strip().str.casefold()
)

# Check that each country has only one mapping
if countries["_country_key"].duplicated().any():
    raise ValueError("Duplicate country mappings found.")

# Remember the number of rows before mapping
rows_before_r8 = len(df)

# Map country names and regions
df = df.merge(
    countries[["_country_key", "country_name", "region"]],
    on="_country_key",
    how="left",
    indicator=True,
    validate="many_to_one"
)

# Check for countries that were not found
unmatched = df[df["_merge"] == "left_only"]

print("\nR8 - COUNTRY AND REGION CHECK")
print("Rows before mapping:", rows_before_r8)
print("Unmatched country rows:", len(unmatched))

# Record unmatched countries
for row in unmatched.itertuples(index=False):
    quality_issues.append((
        "R8",
        str(row.source_row_id),
        "Country not found in reference file",
        "Mapping stopped; correction required"
    ))

if len(unmatched) > 0:
    print("Unmatched country values:")
    print(unmatched["Country"].drop_duplicates().tolist())
    raise ValueError("Some countries are missing from the reference file.")

# Find countries mapped to Unknown
unknown_rows = df[
    df["country_name"].astype("string").str.casefold().eq("unknown")
]

# Record Unknown country mappings
for row in unknown_rows.itertuples(index=False):
    quality_issues.append((
        "R8",
        str(row.source_row_id),
        "Country mapped to Unknown",
        "Kept as Unknown as specified in reference file"
    ))

unknown_count = len(unknown_rows)

# Remove temporary matching columns
df = df.drop(columns=["_country_key", "_merge"])

print("Rows after mapping:", len(df))
print("Unknown country rows:", unknown_count)
print("Rows retained:", len(df))


# Save cleaned data and quality issues

PROCESSED = ROOT / "data" / "processed"
PROCESSED.mkdir(parents=True, exist_ok=True)

# Save cleaned dataset
df.to_csv(
    PROCESSED / "cleaned_retail_data.csv",
    index=False
)

# Convert quality issues into a DataFrame
issues_df = pd.DataFrame(
    quality_issues,
    columns=[
        "rule_code",
        "row_reference",
        "issue_description",
        "action_taken"
    ]
)

# Save quality issues
issues_df.to_csv(
    PROCESSED / "data_quality_issues.csv",
    index=False
)

print("\nCleaned data saved successfully!")
print("Total cleaned rows:", len(df))

print("\nQUALITY ISSUE SUMMARY")
print("Total quality issues:", len(issues_df))
print(issues_df["rule_code"].value_counts().sort_index())
print("\nQuality issues saved successfully!")
