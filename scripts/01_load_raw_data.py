"""
STEP 1 - Load the raw Volve Excel sheet into PostgreSQL (table: raw_daily_production).

What it does
  1. Opens data/raw/Volve production data.xlsx, sheet "Daily Production Data"
  2. Prints a quick profile (rows, wells, date range, missing values)
  3. Writes every row, unchanged, to PostgreSQL (column names in lower case)

Run:  python scripts/01_load_raw_data.py
"""
import sys

import pandas as pd

from config import RAW_FILE, RAW_SHEET, get_engine, write_table

EXPECTED_COLUMNS = [
    "DATEPRD", "WELL_BORE_CODE", "NPD_WELL_BORE_CODE", "NPD_WELL_BORE_NAME",
    "NPD_FIELD_CODE", "NPD_FIELD_NAME", "NPD_FACILITY_CODE", "NPD_FACILITY_NAME",
    "ON_STREAM_HRS", "AVG_DOWNHOLE_PRESSURE", "AVG_DOWNHOLE_TEMPERATURE",
    "AVG_DP_TUBING", "AVG_ANNULUS_PRESS", "AVG_CHOKE_SIZE_P", "AVG_CHOKE_UOM",
    "AVG_WHP_P", "AVG_WHT_P", "DP_CHOKE_SIZE", "BORE_OIL_VOL", "BORE_GAS_VOL",
    "BORE_WAT_VOL", "BORE_WI_VOL", "FLOW_KIND", "WELL_TYPE",
]


def main():
    if not RAW_FILE.exists():
        sys.exit(f"File not found: {RAW_FILE}\n"
                 "Download the Volve production data and put it in data/raw/ "
                 "(see README step 4), or run make_sample_data.py to test.")

    print(f"Reading {RAW_FILE.name} ... (the real file takes ~20 seconds)")
    df = pd.read_excel(RAW_FILE, sheet_name=RAW_SHEET)
    df.columns = [c.strip().upper() for c in df.columns]

    missing = [c for c in EXPECTED_COLUMNS if c not in df.columns]
    if missing:
        sys.exit(f"These expected columns are missing: {missing}")
    df = df[EXPECTED_COLUMNS]
    df["DATEPRD"] = pd.to_datetime(df["DATEPRD"])

    # ---- quick data profile (good to paste into your project notes)
    print("\n=== RAW DATA PROFILE ===")
    print(f"Rows       : {len(df):,}")
    print(f"Date range : {df['DATEPRD'].min():%Y-%m-%d} -> {df['DATEPRD'].max():%Y-%m-%d}")
    print(f"Wells      : {sorted(df['NPD_WELL_BORE_NAME'].unique())}")
    print(f"Duplicate (date, well) rows: "
          f"{df.duplicated(['DATEPRD', 'NPD_WELL_BORE_NAME']).sum()}")
    print("\nMissing values per column (%):")
    print((df.isna().mean() * 100).round(1).to_string())

    engine = get_engine()
    print("\nWriting to PostgreSQL ...")
    write_table(df, "raw_daily_production", engine)
    print("Step 1 done.")


if __name__ == "__main__":
    main()
