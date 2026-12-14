
import pandas as pd
import gdown
from pathlib import Path

# Project folder
ROOT = Path(__file__).resolve().parents[1]

# Raw data folder
RAW = ROOT / "data" / "raw"
RAW.mkdir(parents=True, exist_ok=True)

# Google Drive file ID
FILE_ID = "1Nef3VQUCZF9rxp6KNiP23_1iClR7sPJ-"

# Dataset location
RAW_FILE = RAW / "online_retail_II.csv"


# STEP 1: Download dataset if it does not exist
def download_dataset():

    if RAW_FILE.exists() and RAW_FILE.stat().st_size > 0:
        print("Dataset already exists.")
        print("Skipping download...")

    else:
        print("\nDownloading dataset from Google Drive...")

        url = f"https://drive.google.com/uc?id={FILE_ID}"

        downloaded_file = gdown.download(
            id=FILE_ID,
            output=str(RAW_FILE),
            quiet=False
        )

        if downloaded_file is None:
            raise RuntimeError(
                "Dataset download failed. "
                "Check Google Drive sharing permissions."
            )

        print("Dataset downloaded successfully!")


# STEP 2: Verify dataset
def main():

    download_dataset()

    print("\nVerifying dataset...")

    columns = [
        "Invoice",
        "StockCode",
        "Description",
        "Quantity",
        "InvoiceDate",
        "Price",
        "Customer ID",
        "Country"
    ]

    actual_columns = list(
        pd.read_csv(RAW_FILE, nrows=0).columns
    )

    if actual_columns != columns:
        raise ValueError(
            f"Unexpected columns: {actual_columns}"
        )

    # Count rows
    total_rows = 0

    for chunk in pd.read_csv(
        RAW_FILE,
        chunksize=200000,
        encoding="utf-8"
    ):
        total_rows += len(chunk)

    print("\nColumns verified successfully!")
    print("Total raw rows:", total_rows)

    # STEP 3: Start cleaning
    print("\nStarting data cleaning...")

    import pipeline.clean

    print("\nRetail Sales Pipeline completed!")


if __name__ == "__main__":
    main()
