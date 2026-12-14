
import pandas as pd
from decimal import Decimal


# R1: Remove exact duplicates
def remove_exact_duplicates(df):
    duplicate_mask = df.drop(
        columns=["source_row_id"]
    ).duplicated(keep="first")

    return df.loc[~duplicate_mask].copy(), duplicate_mask


# R2: Identify cancellations
def cancellation_flags(invoice):
    return invoice.astype("string").str.startswith(
        "C", na=False
    )


# R2: Identify stock write-offs
def stock_writeoff_flags(quantity, cancellations):
    return (quantity < 0) & (~cancellations)


# R3: Handle missing customer IDs
def normalize_customer_ids(customer_ids):
    missing = (
        customer_ids.isna()
        | customer_ids.astype("string").str.strip().eq("")
    )

    normalized = (
        customer_ids.astype("string")
        .str.strip()
        .str.replace(r"\.0$", "", regex=True)
    )

    normalized.loc[missing] = "UNKNOWN_CUSTOMER"

    return normalized, missing


# R4: Identify non-product codes
def non_product_flags(stock_codes, exclude_codes):
    excluded = {
        str(code).strip().upper()
        for code in exclude_codes
    }

    return stock_codes.astype("string").str.strip().str.upper().isin(
        excluded
    )


# R5: Identify free samples and negative prices
def price_flags(prices):
    free_samples = prices == 0
    negative_prices = prices < 0

    return free_samples, negative_prices


# R6: Calculate line totals using Decimal
def calculate_gross_gbp(quantity, price):
    return [
        (Decimal(str(q)) * Decimal(str(p))).quantize(
            Decimal("0.01")
        )
        for q, p in zip(quantity, price)
    ]


# R7: Historical currency conversion
def apply_exchange_rates(df, fx):

    data = df.copy()
    rates = fx.copy()

    # Keep GBP to USD rates
    rates = rates[
        (rates["from_currency"].str.upper() == "GBP") &
        (rates["to_currency"].str.upper() == "USD")
    ].copy()

    data["InvoiceDate"] = pd.to_datetime(
        data["InvoiceDate"], errors="coerce"
    )

    rates["rate_date"] = pd.to_datetime(
        rates["rate_date"], errors="coerce"
    )

    if data["InvoiceDate"].isna().any():
        raise ValueError("Some invoice dates are invalid.")

    if rates["rate_date"].isna().any():
        raise ValueError("Some exchange rate dates are invalid.")

    # Preserve original order
    data["_row_order"] = range(len(data))

    data = data.sort_values("InvoiceDate")
    rates = rates.sort_values("rate_date")

    # Match latest earlier or same-day rate
    data = pd.merge_asof(
        data,
        rates[["rate_date", "rate"]],
        left_on="InvoiceDate",
        right_on="rate_date",
        direction="backward"
    )

    # Identify missing rates
    missing_rows = data[data["rate"].isna()].copy()

    data = data.rename(columns={
        "rate": "fx_rate_used",
        "rate_date": "fx_rate_date"
    })

    # Calculate USD
    data["gross_usd"] = [
        None if pd.isna(rate) else
        (Decimal(str(amount)) * Decimal(str(rate))).quantize(
            Decimal("0.01")
        )
        for amount, rate in zip(
            data["gross_gbp"], data["fx_rate_used"]
        )
    ]

    # Restore original order
    data = (
        data.sort_values("_row_order")
        .drop(columns="_row_order")
        .reset_index(drop=True)
    )

    return data, missing_rows


# R8: Map countries to regions
def map_country_regions(df, countries):

    data = df.copy()
    mappings = countries.copy()

    # Create matching keys
    data["_country_key"] = (
        data["Country"].astype("string")
        .str.strip()
        .str.casefold()
    )

    mappings["_country_key"] = (
        mappings["country_raw"].astype("string")
        .str.strip()
        .str.casefold()
    )

    # Check duplicate country mappings
    if mappings["_country_key"].duplicated().any():
        raise ValueError("Duplicate country mappings found.")

    # Map countries and regions
    mapped = data.merge(
        mappings[["_country_key", "country_name", "region"]],
        on="_country_key",
        how="left",
        indicator=True,
        validate="many_to_one"
    )

    # Identify unmatched countries
    unmatched = mapped[
        mapped["_merge"] == "left_only"
    ].copy()

    # Identify countries mapped to Unknown
    unknown_rows = mapped[
        mapped["country_name"]
        .astype("string")
        .str.casefold()
        .eq("unknown")
    ].copy()

    # Remove temporary columns
    mapped = mapped.drop(
        columns=["_country_key", "_merge"]
    )

    return mapped, unmatched, unknown_rows
