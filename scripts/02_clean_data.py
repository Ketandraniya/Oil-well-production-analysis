"""
STEP 2 - Clean the raw data with Python and build analysis-ready tables.

Reads  : raw_daily_production (PostgreSQL)
Writes : well_daily, well_monthly (PostgreSQL) + CSV copies in data/processed/

Cleaning rules (each one is printed with a count so you can explain it):
  1. Short well names        "15/9-F-12"  ->  "F-12"
  2. Remove duplicate (date, well) rows
  3. Negative volumes are impossible  -> set to 0
  4. ON_STREAM_HRS outside 0-24       -> clipped to 0-24
     missing hours but oil flowing    -> assumed 24
  5. Sensor readings of exactly 0 when the well is flowing mean "no reading"
     (pressure / temperature)         -> set to NULL
  6. Missing volumes                  -> 0 (no production recorded)
  7. WELL_TYPE that contradicts FLOW_KIND -> taken from FLOW_KIND
     (well F-5 was converted from injector to producer in 2016)
New columns: downtime_hrs, is_online, liquid, water cut %, GOR, oil rate per 24 h,
oil in barrels.

Run:  python scripts/02_clean_data.py
"""
import numpy as np
import pandas as pd

from config import PROCESSED_DIR, SM3_TO_BBL, get_engine, write_table


def log(msg, n):
    print(f"  {msg:<55} {n:>7,}")


def clean(raw: pd.DataFrame) -> pd.DataFrame:
    df = raw.copy()
    print("Cleaning steps:")
    log("rows in raw table", len(df))

    # 1. readable well names and tidy column names
    df["well"] = df["NPD_WELL_BORE_NAME"].str.replace("15/9-", "", regex=False).str.strip()
    df["prod_date"] = pd.to_datetime(df["DATEPRD"]).dt.normalize()

    # 2. duplicates
    before = len(df)
    df = df.drop_duplicates(subset=["prod_date", "well"], keep="first")
    log("duplicate (date, well) rows removed", before - len(df))

    vol_cols = {"BORE_OIL_VOL": "oil_sm3", "BORE_GAS_VOL": "gas_sm3",
                "BORE_WAT_VOL": "water_sm3", "BORE_WI_VOL": "water_inj_sm3"}
    df = df.rename(columns=vol_cols)

    # 3. negative volumes
    for c in vol_cols.values():
        neg = (df[c] < 0).sum()
        if neg:
            log(f"negative values in {c} set to 0", neg)
        df.loc[df[c] < 0, c] = 0

    # 4. on-stream hours
    hrs = df["ON_STREAM_HRS"]
    log("ON_STREAM_HRS above 24 clipped", (hrs > 24).sum())
    log("ON_STREAM_HRS below 0 clipped", (hrs < 0).sum())
    flowing = df[["oil_sm3", "water_inj_sm3"]].fillna(0).sum(axis=1) > 0
    fill_24 = hrs.isna() & flowing
    log("missing ON_STREAM_HRS filled with 24 (well flowing)", fill_24.sum())
    hrs = hrs.where(~fill_24, 24).fillna(0).clip(0, 24)
    df["on_stream_hrs"] = hrs

    # 5. zero sensor readings -> NULL
    sensors = {"AVG_DOWNHOLE_PRESSURE": "downhole_pressure",
               "AVG_DOWNHOLE_TEMPERATURE": "downhole_temperature",
               "AVG_WHP_P": "wellhead_pressure",
               "AVG_WHT_P": "wellhead_temperature",
               "AVG_CHOKE_SIZE_P": "choke_size_pct"}
    df = df.rename(columns=sensors)
    for c in ["downhole_pressure", "downhole_temperature",
              "wellhead_pressure", "wellhead_temperature"]:
        zeros = (df[c] == 0).sum()
        log(f"zero {c} readings set to NULL", zeros)
        df.loc[df[c] <= 0, c] = np.nan

    # 6. missing volumes -> 0
    for c in vol_cols.values():
        df[c] = df[c].fillna(0)

    # ---- derived columns
    # 7. WELL_TYPE must agree with FLOW_KIND. In Volve, F-5 was converted from
    #    water injector to oil producer in 2016, and a few F-1 C rows are mislabelled.
    #    FLOW_KIND (production / injection) is the reliable daily flag.
    flow_type = df["FLOW_KIND"].str.lower().map({"production": "OP", "injection": "WI"})
    df["well_type"] = flow_type.fillna(df["WELL_TYPE"])
    log("WELL_TYPE corrected to match FLOW_KIND", (df["well_type"] != df["WELL_TYPE"]).sum())
    df["downtime_hrs"] = 24 - df["on_stream_hrs"]
    df["is_online"] = (df["on_stream_hrs"] > 0).astype(int)
    df["liquid_sm3"] = df["oil_sm3"] + df["water_sm3"]
    df["water_cut_pct"] = np.where(df["liquid_sm3"] > 0,
                                   df["water_sm3"] / df["liquid_sm3"] * 100, np.nan)
    df["gor_sm3_sm3"] = np.where(df["oil_sm3"] > 0,
                                 df["gas_sm3"] / df["oil_sm3"], np.nan)
    # oil rate if the well had flowed the full 24 hours (removes downtime effect)
    df["oil_rate_sm3_per_day"] = np.where(df["on_stream_hrs"] >= 1,
                                          df["oil_sm3"] * 24 / df["on_stream_hrs"], np.nan)
    df["oil_bbl"] = df["oil_sm3"] * SM3_TO_BBL

    cols = ["prod_date", "well", "well_type", "on_stream_hrs", "downtime_hrs",
            "is_online", "oil_sm3", "gas_sm3", "water_sm3", "water_inj_sm3",
            "oil_bbl", "liquid_sm3", "water_cut_pct", "gor_sm3_sm3",
            "oil_rate_sm3_per_day", "downhole_pressure", "downhole_temperature",
            "wellhead_pressure", "wellhead_temperature", "choke_size_pct"]
    df = df[cols].sort_values(["well", "prod_date"]).reset_index(drop=True)
    log("rows in clean table", len(df))
    return df


def monthly(daily: pd.DataFrame) -> pd.DataFrame:
    d = daily.copy()
    d["month_start"] = d["prod_date"].dt.to_period("M").dt.to_timestamp()
    # a well can change role (F-5 in 2016): a month counts as "OP" if the well
    # had any production day in it
    d["is_prod_day"] = (d["well_type"] == "OP").astype(int)
    g = d.groupby(["month_start", "well"], as_index=False).agg(
        prod_days=("is_prod_day", "sum"),
        days_in_data=("prod_date", "count"),
        days_online=("is_online", "sum"),
        on_stream_hrs=("on_stream_hrs", "sum"),
        downtime_hrs=("downtime_hrs", "sum"),
        oil_sm3=("oil_sm3", "sum"),
        gas_sm3=("gas_sm3", "sum"),
        water_sm3=("water_sm3", "sum"),
        water_inj_sm3=("water_inj_sm3", "sum"),
    )
    g["well_type"] = np.where(g["prod_days"] > 0, "OP", "WI")
    g["uptime_pct"] = g["on_stream_hrs"] / (g["days_in_data"] * 24) * 100
    liquid = g["oil_sm3"] + g["water_sm3"]
    # volume-weighted water cut (not an average of daily %)
    g["water_cut_pct"] = np.where(liquid > 0, g["water_sm3"] / liquid * 100, np.nan)
    g["gor_sm3_sm3"] = np.where(g["oil_sm3"] > 0, g["gas_sm3"] / g["oil_sm3"], np.nan)
    return g[["month_start", "well", "well_type", "days_in_data", "days_online",
              "on_stream_hrs", "downtime_hrs", "uptime_pct", "oil_sm3", "gas_sm3",
              "water_sm3", "water_inj_sm3", "water_cut_pct", "gor_sm3_sm3"]]


def main():
    engine = get_engine()
    raw = pd.read_sql("SELECT * FROM raw_daily_production", engine)
    raw.columns = raw.columns.str.upper()   # back to the original Volve names
    daily = clean(raw)
    mon = monthly(daily)

    print("\nWriting clean tables ...")
    write_table(daily.assign(prod_date=daily["prod_date"].dt.date), "well_daily", engine)
    write_table(mon.assign(month_start=mon["month_start"].dt.date), "well_monthly", engine)

    daily.to_csv(PROCESSED_DIR / "well_daily.csv", index=False)
    mon.to_csv(PROCESSED_DIR / "well_monthly.csv", index=False)
    print(f"  -> CSV copies saved in {PROCESSED_DIR}")
    print("Step 2 done.")


if __name__ == "__main__":
    main()
