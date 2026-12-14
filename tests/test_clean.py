
import pandas as pd
import pytest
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


# Test R1: Duplicate removal
def test_remove_duplicates():
    df = pd.DataFrame({
        "Invoice": ["100", "100", "101"],
        "StockCode": ["A", "A", "B"],
        "source_row_id": [1, 2, 3]
    })

    result, duplicates = remove_exact_duplicates(df)

    assert len(result) == 2
    assert duplicates.sum() == 1


# Test R2: Cancellation identification
def test_cancellation_flags():
    invoices = pd.Series(["C100", "100", None])

    result = cancellation_flags(invoices)

    assert result.tolist() == [True, False, False]


# Test R2: Stock write-offs
def test_stock_writeoff_flags():
    quantity = pd.Series([-2, -3, 5])
    cancellations = pd.Series([False, True, False])

    result = stock_writeoff_flags(
        quantity, cancellations
    )

    assert result.tolist() == [True, False, False]


# Test R3: Missing customer IDs
def test_normalize_customer_ids():
    customers = pd.Series(["12345.0", None, " "])

    result, missing = normalize_customer_ids(customers)

    assert result.tolist() == [
        "12345", "UNKNOWN_CUSTOMER", "UNKNOWN_CUSTOMER"
    ]

    assert missing.tolist() == [False, True, True]


# Test R4: Non-product identification
def test_non_product_flags():
    codes = pd.Series(["POST", "ABC", "post"])

    result = non_product_flags(
        codes, ["POST"]
    )

    assert result.tolist() == [True, False, True]


# Test R5: Price checks
def test_price_flags():
    prices = pd.Series([0, -5, 10])

    free, negative = price_flags(prices)

    assert free.tolist() == [True, False, False]
    assert negative.tolist() == [False, True, False]


# Test R6: GBP calculation
def test_calculate_gross_gbp():
    result = calculate_gross_gbp(
        [2, 3],
        [10.50, 5.00]
    )

    assert result == [
        Decimal("21.00"),
        Decimal("15.00")
    ]

# Test R7: Historical currency conversion
def test_exchange_rate_conversion():

    df = pd.DataFrame({
        "InvoiceDate": ["2020-01-02", "2020-01-03"],
        "gross_gbp": [10.00, 20.00]
    })

    fx = pd.DataFrame({
        "from_currency": ["GBP", "GBP"],
        "to_currency": ["USD", "USD"],
        "rate_date": ["2020-01-01", "2020-01-03"],
        "rate": [1.30, 1.40]
    })

    result, missing = apply_exchange_rates(df, fx)

    assert len(missing) == 0

    assert result["gross_usd"].tolist() == [
        Decimal("13.00"),
        Decimal("28.00")
    ]

# Test R7: Missing exchange rate
def test_missing_exchange_rate():

    df = pd.DataFrame({
        "InvoiceDate": ["2019-12-30"],
        "gross_gbp": [10.00]
    })

    fx = pd.DataFrame({
        "from_currency": ["GBP"],
        "to_currency": ["USD"],
        "rate_date": ["2020-01-01"],
        "rate": [1.30]
    })

    result, missing = apply_exchange_rates(df, fx)

    assert len(missing) == 1
    assert pd.isna(result.loc[0, "fx_rate_used"])



# R8: Successful country mapping
def test_country_region_mapping():

    df = pd.DataFrame({
        "Country": ["United Kingdom", "France"],
        "source_row_id": [1, 2]
    })

    countries = pd.DataFrame({
        "country_raw": ["United Kingdom", "France"],
        "country_name": ["United Kingdom", "France"],
        "region": ["Europe", "Europe"]
    })

    result, unmatched, unknown = map_country_regions(
        df, countries
    )

    assert len(result) == 2
    assert len(unmatched) == 0
    assert len(unknown) == 0
    assert result["region"].tolist() == ["Europe", "Europe"]


# R8: Unmatched country
def test_unmatched_country():

    df = pd.DataFrame({
        "Country": ["Narnia"],
        "source_row_id": [1]
    })

    countries = pd.DataFrame({
        "country_raw": ["France"],
        "country_name": ["France"],
        "region": ["Europe"]
    })

    result, unmatched, unknown = map_country_regions(
        df, countries
    )

    assert len(unmatched) == 1
    assert unmatched["Country"].tolist() == ["Narnia"]


# R8: Duplicate country mappings
def test_duplicate_country_mapping():

    df = pd.DataFrame({
        "Country": ["France"],
        "source_row_id": [1]
    })

    countries = pd.DataFrame({
        "country_raw": ["France", "France"],
        "country_name": ["France", "France"],
        "region": ["Europe", "Asia"]
    })

    with pytest.raises(ValueError):
        map_country_regions(df, countries)


# R8: Unknown country mapping
def test_unknown_country_mapping():

    df = pd.DataFrame({
        "Country": ["Mystery Land"],
        "source_row_id": [1]
    })

    countries = pd.DataFrame({
        "country_raw": ["Mystery Land"],
        "country_name": ["Unknown"],
        "region": ["Unknown"]
    })

    result, unmatched, unknown = map_country_regions(
        df, countries
    )

    assert len(unmatched) == 0
    assert len(unknown) == 1
