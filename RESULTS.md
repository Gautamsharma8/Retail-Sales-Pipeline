# Retail Sales Pipeline – Results

## 1. Raw Data Ingestion

- Total raw rows read: 402
- Rows from Sheet 1: 200
- Rows from Sheet 2: 202
- Both sheets were successfully combined.

## 2. Data Cleaning Results

| Rule | Cleaning operation | Result |
|---|---|---:|
| R1 | Exact duplicates removed | 4 |
| R2 | Cancellation rows identified | 13 |
| R2 | Stock write-offs identified | 0 |
| R3 | Missing customer IDs identified | 103 |
| R4 | Non-product rows identified | 5 |
| R5 | Free samples identified | 0 |
| R5 | Negative-price rows rejected | 0 |
| R6 | Line totals calculated | 398 |
| R7 | Missing exchange rates | 0 |
| R8 | Unmatched or unknown countries | 0 |

- Rows after R1: 398
- Rows after R2: 398
- Rows after R3: 398
- Rows after R4: 398
- Rows after R5: 398
- Final cleaned rows after R8: 398

## 3. Data Quality Results

Total quality issues logged: 125

| Rule | Number of issues |
|---|---:|
| R1 | 4 |
| R2 | 13 |
| R3 | 103 |
| R4 | 5 |
| **Total** | **125** |

## 4. Database Loading

- Database: `retail_sales`
- Database tables created: 6
- Cleaned records loaded: 398

## 5. FastAPI Results

The following API endpoints were implemented and tested:

| Endpoint | Result |
|---|---|
| GET /health | Successful |
| GET /customers/{customer_id}/summary | Successful |
| GET /products/top | Successful |
| GET /kpis/monthly | Successful |
| GET /data-quality/summary | Successful |

Additional validation checks:

- Nonexistent customer ID returned HTTP 404.
- Monthly KPI endpoint returned HTTP 200.
- Top products endpoint returned HTTP 200.
- Data-quality summary returned HTTP 200.
- Invalid month format and excessive limit were checked using Swagger validation.

## 6. Conclusion

The Retail Sales Pipeline successfully processes raw retail sales data, applies data-cleaning rules, stores cleaned records in MySQL, and provides sales information through FastAPI endpoints.