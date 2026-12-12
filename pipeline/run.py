import pandas as pd
import shutil
from pathlib import Path

# Get project folder location
ROOT = Path(__file__).resolve().parents[1]

# Create raw data folder
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# Excel file location
FILE = ROOT / "Retail dataset.xlsx"

# Save original Excel file
shutil.copy2(FILE, RAW / "source_workbook.xlsx")

# Read Excel workbook
excel = pd.ExcelFile(FILE)

print("Sheets found:", excel.sheet_names)

# Column names for Sheet2
columns = [
    "Invoice", "StockCode", "Description",
    "Quantity", "InvoiceDate", "Price",
    "Customer ID", "Country"
]

# Remove old CSV files to prevent duplicate loading
for old_file in RAW.glob("sheet*_raw.csv"):
    old_file.unlink()

# Read Sheet1 (already has headings)
df1 = pd.read_excel(excel, sheet_name="Sheet1")

# Save Sheet1
df1.to_csv(RAW / "sheet1_raw.csv", index=False)

# Read Sheet2 (does not have headings)
df2 = pd.read_excel(
    excel,
    sheet_name="Sheet2",
    header=None,
)

# Save Sheet2
df2.to_csv(
    RAW / "sheet2_raw.csv",
    index=False,
    header=False
)

# Count total rows
total_rows = len(df1) + len(df2)

print("Sheet1 rows:", len(df1))
print("Sheet2 rows:", len(df2))
print("Total raw rows:", total_rows)
print("Raw data loaded successfully!")
from pipeline.clean import *
