# Assumptions and Data Cleaning Decisions

This document explains the decisions made while applying the eight data-cleaning rules to the retail sales dataset.

## R1 – Remove Exact Duplicates

- Exact duplicates are identified using all original columns, excluding the temporary `source_row_id`.
- The first occurrence of each duplicate group is retained.
- Remaining duplicate occurrences are removed.
- Every removed duplicate is recorded in the data-quality log.

## R2 – Cancellations and Stock Write-offs

- Invoice numbers beginning with `C` are identified as cancellations.
- Rows with negative quantities and normal invoice numbers are identified as stock write-offs.
- Cancellations and stock write-offs are flagged separately.
- Both types of rows are retained in the cleaned dataset and recorded in the data-quality log.

## R3 – Customers Without an ID

- Blank and missing customer IDs are treated as missing values.
- All missing customer IDs are replaced with `UNKNOWN_CUSTOMER`.
- Customer IDs are stored as text to avoid unwanted decimal formatting.
- Rows without customer IDs are retained because they represent genuine cash sales.
- These rows are grouped under one placeholder customer.

## R4 – Non-product Codes

- The `non_product_codes.csv` reference file is used to identify non-product transactions.
- Stock codes are matched after removing surrounding spaces and converting them to uppercase.
- Non-product rows are retained and flagged.
- These rows are excluded from product revenue calculations.

## R5 – Odd Prices

- Rows with a price of zero are treated as free samples.
- Free-sample rows are retained but flagged and excluded from revenue.
- Rows with negative prices are treated as invalid.
- Negative-price rows are recorded in the data-quality log and saved separately in `data/rejected/negative_price_rows.csv`.
- Negative-price rows are removed from the cleaned dataset.

## R6 – Calculate Line Total

- Gross revenue in GBP is calculated using:

  `gross_gbp = Quantity × Price`

- Python's `Decimal` is used instead of floating-point arithmetic to improve monetary precision.
- Line totals are rounded to two decimal places.

## R7 – Convert GBP to USD

- Historical exchange rates are read from `fx_rates_gbp_usd.csv`.
- Only GBP-to-USD exchange rates are used.
- Each invoice is matched with the most recent exchange rate on or before its invoice date.
- The backward matching method ensures that a later exchange rate is never used.
- Both the exchange rate used and its date are saved.
- USD line revenue is calculated using `Decimal` and rounded to two decimal places.
- If an invoice has no available earlier or same-day exchange rate, the pipeline records the issue and stops rather than silently dropping the row.

## R8 – Country and Region Mapping

- Country information is mapped using `country_region.csv`.
- Country names are matched after trimming spaces and ignoring uppercase/lowercase differences.
- The mapping is checked to ensure that each reference country has only one mapping.
- Countries mapped to `Unknown` in the reference file are retained as `Unknown`.
- Unmatched countries are recorded as data-quality issues and cause the pipeline to stop for correction.
- No country or region is guessed or silently removed.