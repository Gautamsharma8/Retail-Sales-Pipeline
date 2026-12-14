
import zipfile
from pathlib import Path

import pandas as pd
import gdown


# PROJECT PATHS
ROOT = Path(__file__).resolve().parents[1]

RAW = ROOT / "data" / "raw"
DOWNLOADS = ROOT / "data" / "downloads"

OUTPUT_FILE = RAW / "online_retail_II.csv"
SOURCE_FILE = DOWNLOADS / "online_retail_II_download"

# GOOGLE DRIVE LINK
DRIVE_URL = (
    "https://drive.google.com/file/d/"
    "1Nef3VQUCZF9rxp6KNiP23_1iClR7sPJ-/view?usp=drive_link"
)

# Expected columns
EXPECTED_COLUMNS = [
    "Invoice",
    "StockCode",
    "Description",
    "Quantity",
    "InvoiceDate",
    "Price",
    "Customer ID",
    "Country"
]


def normalize_columns(df):

    aliases = {
        "invoice": "Invoice",
        "invoiceno": "Invoice",
        "stockcode": "StockCode",
        "description": "Description",
        "quantity": "Quantity",
        "invoicedate": "InvoiceDate",
        "price": "Price",
        "unitprice": "Price",
        "customerid": "Customer ID",
        "country": "Country"
    }

    rename = {}

    for column in df.columns:
        key = "".join(
            char.lower()
            for char in str(column).strip()
            if char.isalnum()
        )

        if key in aliases:
            rename[column] = aliases[key]

    df = df.rename(columns=rename)

    missing = [
        col for col in EXPECTED_COLUMNS
        if col not in df.columns
    ]

    if missing:
        raise ValueError(
            f"Missing dataset columns: {missing}"
        )

    return df[EXPECTED_COLUMNS].copy()


def dataset_exists():

    if not OUTPUT_FILE.exists():
        return False

    try:
        columns = list(
            pd.read_csv(OUTPUT_FILE, nrows=0).columns
        )

        return columns == EXPECTED_COLUMNS

    except Exception:
        return False


def save_csv_chunks(source):

    total_rows = 0

    temp_file = RAW / "online_retail_II_temp.csv"

    try:

        # CASE 1: Excel workbook
        if zipfile.is_zipfile(source):

            print("Excel workbook detected.")

            workbook = pd.ExcelFile(
                source,
                engine="openpyxl"
            )

            try:
                for sheet in workbook.sheet_names:

                    print("Reading sheet:", sheet)

                    df = pd.read_excel(
                        workbook,
                        sheet_name=sheet
                    )

                    if df.empty:
                        continue

                    df = normalize_columns(df)

                    df.to_csv(
                        temp_file,
                        mode="w" if total_rows == 0 else "a",
                        header=(total_rows == 0),
                        index=False
                    )

                    total_rows += len(df)

            finally:
                workbook.close()

        # CASE 2: CSV file
        else:

            print("CSV dataset detected.")

            for chunk in pd.read_csv(
                source,
                chunksize=100000,
                low_memory=False
            ):

                chunk = normalize_columns(chunk)

                chunk.to_csv(
                    temp_file,
                    mode="w" if total_rows == 0 else "a",
                    header=(total_rows == 0),
                    index=False
                )

                total_rows += len(chunk)

        if total_rows < 1_000_000:
            raise ValueError(
                f"Only {total_rows} records found. "
                "Expected the complete Online Retail II dataset."
            )

        temp_file.replace(OUTPUT_FILE)

        print("\nDataset conversion successful!")
        print("Total records:", total_rows)
        print("Saved at:", OUTPUT_FILE)

    except Exception:

        if temp_file.exists():
            temp_file.unlink()

        raise


def ensure_dataset():

    RAW.mkdir(parents=True, exist_ok=True)
    DOWNLOADS.mkdir(parents=True, exist_ok=True)

    # Check whether dataset already exists
    if dataset_exists():

        print("Dataset already exists.")
        print("Skipping download.")

        return OUTPUT_FILE

    print("\nDataset not found.")
    print("Downloading dataset from Google Drive...")

    # Remove an incomplete previous download
    if SOURCE_FILE.exists():
        SOURCE_FILE.unlink()

    downloaded = gdown.download(
        url=DRIVE_URL,
        output=str(SOURCE_FILE),
        quiet=False,
        fuzzy=True
    )

    if not downloaded or not SOURCE_FILE.exists():
        raise RuntimeError(
            "Google Drive download failed. "
            "Check the sharing permissions."
        )

    if SOURCE_FILE.stat().st_size == 0:
        raise RuntimeError("Downloaded dataset is empty.")

    print("\nDownload completed!")

    # Convert downloaded file to the expected CSV
    save_csv_chunks(SOURCE_FILE)

    return OUTPUT_FILE


if __name__ == "__main__":
    ensure_dataset()
