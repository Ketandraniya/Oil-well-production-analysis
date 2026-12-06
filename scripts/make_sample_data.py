"""
make_sample_data.py - OPTIONAL.

Creates a SYNTHETIC file with exactly the same sheet name and columns as the real
"Volve production data.xlsx", so you can test the whole pipeline before you have
downloaded the real data. The numbers are made up - never use them in your
dashboard or CV. Delete data/raw/SAMPLE_volve_production_data.xlsx afterwards.

Run:  python scripts/make_sample_data.py
"""
import numpy as np
import pandas as pd

from config import RAW_DIR, RAW_SHEET

rng = np.random.default_rng(42)

# well short name, NPD code, type, start, end, peak oil Sm3/day, decline/yr, b
WELLS = [
    ("F-1 C", 7405, "OP", "2014-04-07", "2016-04-01", 900, 0.9, 0.5),
    ("F-11", 7078, "OP", "2013-07-08", "2016-09-17", 2500, 0.7, 0.6),
    ("F-12", 5599, "OP", "2008-02-12", "2016-09-17", 4500, 0.45, 0.7),
    ("F-14", 5351, "OP", "2008-02-12", "2016-09-17", 3500, 0.5, 0.6),
    ("F-15 D", 7289, "OP", "2014-01-12", "2016-09-17", 900, 0.8, 0.4),
    ("F-4", 5693, "WI", "2007-09-01", "2016-09-17", 0, 0, 0),
    ("F-5", 5769, "WI", "2007-09-01", "2016-09-17", 0, 0, 0),
]

rows = []
for name, code, wtype, start, end, qi, d_year, b in WELLS:
    dates = pd.date_range(start, end, freq="D")
    t = np.arange(len(dates)) / 365.0  # years since start
    # random downtime: ~8% of days fully off, some partial days
    hrs = np.full(len(dates), 24.0)
    off = rng.random(len(dates)) < 0.08
    hrs[off] = 0
    partial = (rng.random(len(dates)) < 0.10) & ~off
    hrs[partial] = rng.uniform(4, 23, partial.sum()).round(1)
    frac = hrs / 24

    if wtype == "OP":
        rate = qi / (1 + b * d_year * t) ** (1 / b)          # Arps hyperbolic
        rate *= rng.normal(1, 0.06, len(dates)).clip(0.7, 1.3)
        wc = (1 - np.exp(-t / 2.5)) * 0.95                    # water cut rises
        oil = rate * frac
        water = oil * wc / (1 - wc).clip(0.03)
        gas = oil * rng.normal(150, 8, len(dates))
        wi = np.full(len(dates), np.nan)
        flow = "production"
        dhp = 280 - 40 * (1 - np.exp(-t)) + rng.normal(0, 3, len(dates))
        whp = 60 - 20 * (1 - np.exp(-t)) + rng.normal(0, 2, len(dates))
    else:
        oil = gas = water = np.full(len(dates), np.nan)
        wi = rng.normal(5000, 600, len(dates)).clip(0) * frac
        flow = "injection"
        dhp = np.zeros(len(dates))
        whp = rng.normal(180, 10, len(dates))

    df = pd.DataFrame({
        "DATEPRD": dates,
        "WELL_BORE_CODE": f"NO 15/9-{name}",
        "NPD_WELL_BORE_CODE": code,
        "NPD_WELL_BORE_NAME": f"15/9-{name}",
        "NPD_FIELD_CODE": 3420717,
        "NPD_FIELD_NAME": "VOLVE",
        "NPD_FACILITY_CODE": 369304,
        "NPD_FACILITY_NAME": "MÆRSK INSPIRER",
        "ON_STREAM_HRS": hrs,
        "AVG_DOWNHOLE_PRESSURE": np.where(hrs > 0, dhp, 0),
        "AVG_DOWNHOLE_TEMPERATURE": np.where(hrs > 0, rng.normal(105, 1, len(dates)), 0),
        "AVG_DP_TUBING": rng.normal(200, 10, len(dates)),
        "AVG_ANNULUS_PRESS": rng.normal(20, 3, len(dates)),
        "AVG_CHOKE_SIZE_P": np.where(hrs > 0, rng.uniform(20, 100, len(dates)), 0),
        "AVG_CHOKE_UOM": "%",
        "AVG_WHP_P": np.where(hrs > 0, whp, 0),
        "AVG_WHT_P": np.where(hrs > 0, rng.normal(80, 4, len(dates)), 0),
        "DP_CHOKE_SIZE": rng.normal(15, 3, len(dates)),
        "BORE_OIL_VOL": oil,
        "BORE_GAS_VOL": gas,
        "BORE_WAT_VOL": water,
        "BORE_WI_VOL": wi,
        "FLOW_KIND": flow,
        "WELL_TYPE": wtype,
    })
    rows.append(df)

sample = pd.concat(rows, ignore_index=True)
# add a few dirty records on purpose so the cleaning step has work to do
sample.loc[sample.sample(20, random_state=1).index, "BORE_OIL_VOL"] = -5.0
sample.loc[sample.sample(15, random_state=2).index, "ON_STREAM_HRS"] = 25.0
sample = pd.concat([sample, sample.sample(30, random_state=3)])  # duplicates

out = RAW_DIR / "SAMPLE_volve_production_data.xlsx"
sample.to_excel(out, sheet_name=RAW_SHEET, index=False)
print(f"Synthetic test file written: {out}  ({len(sample):,} rows)")
print("Set RAW_FILE=SAMPLE_volve_production_data.xlsx in .env to test with it.")
