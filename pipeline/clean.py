import pandas as pd
from pathlib import Path
from decimal import Decimal

# Find project folders
ROOT = Path(__file__).resolve().parents[1]
RAW = ROOT / "data" / "raw"

df1 = pd.read_csv(RAW / "sheet1_raw.csv")
df2 = pd.read_csv(RAW / "sheet2_raw.csv", header=None)

columns = [
    "Invoice", "StockCode", "Description",
    "Quantity", "InvoiceDate", "Price",
    "Customer ID", "Country"
]
df2.columns = columns

df = pd.concat([df1, df2], ignore_index=True)

# Create a reference for each original row
df["source_row_id"] = df.index + 1

# Store data quality issues
quality_issues = []


# R1: Remove exact duplicates

before = len(df)

# Find duplicates without considering source_row_id
duplicate_mask = df.drop(columns=["source_row_id"]).duplicated(
    keep="first"
)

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
df = df[~duplicate_mask].copy()

after = len(df)

print("Rows before removing duplicates:", before)
print("Duplicate rows removed:", before - after)
print("Rows after R1:", after)



# R2: Identify cancellations and stock write-offs

df["is_cancellation"] = (
    df["Invoice"].astype("string").str.startswith("C", na=False)
)

df["is_stock_writeoff"] = (
    (df["Quantity"] < 0) & (~df["is_cancellation"])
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

# Identify missing customer IDs
df["customer_id_missing"] = (
    df["Customer ID"].isna() |
    df["Customer ID"].astype("string").str.strip().eq("")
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

# Convert customer IDs to text
df["Customer ID"] = (
    df["Customer ID"].astype("string").str.strip()
    .str.replace(r"\.0$", "", regex=True)
)

# Give missing customers one common placeholder
df.loc[df["customer_id_missing"], "Customer ID"] = "UNKNOWN_CUSTOMER"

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

df["is_non_product"] = (
    df["StockCode"].astype(str).str.strip().str.upper().isin(exclude_codes)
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

# Identify free samples (zero price)
df["is_free_sample"] = df["Price"] == 0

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
negative_prices = df[df["Price"] < 0].copy()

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

df["gross_gbp"] = [
    (Decimal(str(qty)) * Decimal(str(price))).quantize(
        Decimal("0.01")
    )
    for qty, price in zip(df["Quantity"], df["Price"])
]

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

# Keep only GBP to USD rates
fx = fx[
    (fx["from_currency"].str.upper() == "GBP") &
    (fx["to_currency"].str.upper() == "USD")
].copy()

# Convert dates into datetime format
df["InvoiceDate"] = pd.to_datetime(
    df["InvoiceDate"], errors="coerce"
)

fx["rate_date"] = pd.to_datetime(
    fx["rate_date"], errors="coerce"
)

# Check for invalid dates
if df["InvoiceDate"].isna().any():
    raise ValueError("Some invoice dates are invalid.")

if fx["rate_date"].isna().any():
    raise ValueError("Some exchange rate dates are invalid.")

# Keep original row order
df["_row_order"] = range(len(df))

# Sort both datasets by date
df = df.sort_values("InvoiceDate")
fx = fx.sort_values("rate_date")

# Match each invoice with the latest earlier or same-day rate
df = pd.merge_asof(
    df,
    fx[["rate_date", "rate"]],
    left_on="InvoiceDate",
    right_on="rate_date",
    direction="backward"
)

# Check whether any exchange rate is missing
missing_rate_rows = df[df["rate"].isna()]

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

# Save the exchange rate and its date
df = df.rename(columns={
    "rate": "fx_rate_used",
    "rate_date": "fx_rate_date"
})

# Calculate USD using Decimal and round to 2 decimals
df["gross_usd"] = [
    (Decimal(str(amount)) * Decimal(str(rate))).quantize(
        Decimal("0.01")
    )
    for amount, rate in zip(
        df["gross_gbp"], df["fx_rate_used"]
    )
]

# Restore original row order
df = df.sort_values("_row_order").drop(columns="_row_order")
df = df.reset_index(drop=True)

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
