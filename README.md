# Retail Sales Pipeline

## Project Overview

This project builds a Retail Sales Data Engineering Pipeline using Python, MySQL and FastAPI.

The project takes raw retail sales data from an Excel workbook, cleans and transforms it, stores the processed data in a MySQL database, and provides API endpoints to retrieve sales information.

## Technologies Used

- Python
- Pandas
- MySQL
- FastAPI
- Uvicorn

## Project Structure

```text
retail_sales_pipeline/
│
├── data/
│   ├── raw/
│   ├── processed/
│   └── reference/
│
├── pipeline/
│   ├── api.py
│   ├── clean.py
│   ├── db_connection.py
│   ├── load_mysql.py
│   └── run.py
│
├── Retail dataset.xlsx
├── requirements.txt
└── README.md
```

## Installation

1. Install Python and MySQL.
2. Open the project folder in VS Code.
3. Open the terminal.
4. Install the required Python packages:

```bash
python -m pip install -r requirements.txt
```

5. Configure the MySQL connection in `pipeline/db_connection.py` using your local database credentials.

## Running the Pipeline

Run the following command from the project root folder:

```bash
python -m pipeline.run
```

This runs the data pipeline, including raw data loading, cleaning and database loading.

## Starting the FastAPI Service

Run:

```bash
python -m uvicorn pipeline.api:app --reload
```

Open the Swagger documentation in your browser:

http://127.0.0.1:8000/docs

## API Endpoints

| Endpoint | Description |
|---|---|
| GET /health | Checks API and database connection |
| GET /customers/{customer_id}/summary | Returns customer sales summary |
| GET /products/top | Returns top-selling products for a month |
| GET /kpis/monthly | Returns monthly sales KPIs |
| GET /data-quality/summary | Returns data-quality issues grouped by rule |

## Example API Requests

Check database connection:

```bash
curl.exe http://127.0.0.1:8000/health
```

Get customer summary:

```bash
curl.exe http://127.0.0.1:8000/customers/12346/summary
```

Get top products:

```bash
curl.exe "http://127.0.0.1:8000/products/top?month=2010-01&limit=10"
```

Get monthly KPIs:

```bash
curl.exe "http://127.0.0.1:8000/kpis/monthly?start=2009-12&end=2010-01"
```

Get data-quality summary:

```bash
curl.exe http://127.0.0.1:8000/data-quality/summary
```

## Database

The project uses MySQL database `retail_sales` to store cleaned retail sales data using dimension tables, a fact table and a data-quality issue table.

## Conclusion

The project demonstrates an end-to-end retail data engineering workflow, from raw data ingestion and data cleaning to MySQL storage and API development.