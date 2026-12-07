# Oil Well Production Analysis and Forecasting – Equinor Volve Field

**Python · PostgreSQL · Power BI · Decline Curve Analysis**

End-to-end analysis of daily production data from the Volve oil field in the
Norwegian North Sea (2008–2016), released as open data by Equinor.

- Loads ~15,600 daily well records into **PostgreSQL**
- Cleans the data with **Python (pandas)** – duplicates, negative volumes, bad
  on-stream hours, missing sensor readings
- Analyses oil, gas and water per well, **downtime** and **water-cut** trends
- **Power BI** dashboard (4 pages) on a star-schema model
- Forecasts production decline with the **Arps decline-curve model**, validated
  on held-out months (MAPE) and used to estimate EUR

---

## Dashboard

Interactive Power BI report (`powerbi/Volve_Production_Dashboard.pbix`), 4 pages linked by a page navigator.

### 1. Field Overview
KPIs (total oil, producing wells, water cut, uptime), monthly oil / water / injection volumes, oil by year and cumulative oil.

![Field Overview](docs/images/01_field_overview.png)

### 2. Well Performance
Oil production per well over time, each well's share of field oil, and a summary table (cumulative oil, peak rate, final water cut, uptime).

![Well Performance](docs/images/02_well_performance.png)

### 3. Water & Downtime
Water-cut trend per well, an uptime heatmap by well and year, and downtime hours by year.

![Water & Downtime](docs/images/03_water_downtime.png)

### 4. Decline Forecast
Arps decline model vs actual oil rate with a 24-month forecast, model parameters per well (b-factor, test MAPE) and estimated ultimate recovery (EUR).

![Decline Forecast](docs/images/04_decline_forecast.png)

---

## Project structure

```
volve-production-analysis/
├── data/
│   ├── raw/                 ← put "Volve production data.xlsx" here
│   └── processed/           ← clean CSVs written by the scripts
├── sql/
│   ├── 00_create_database.sql ← creates the "volve" database (run once)
│   ├── 01_create_schema.sql   ← creates the 6 tables (run once)
│   └── 02_analysis_queries.sql ← 9 SQL analysis queries
├── scripts/
│   ├── config.py            ← paths + database connection (reads .env)
│   ├── 01_load_raw_data.py  ← Excel → PostgreSQL raw table
│   ├── 02_clean_data.py     ← cleaning + daily & monthly tables
│   ├── 03_analysis.py       ← well summary, KPIs, 6 charts
│   ├── 04_forecast_decline.py ← Arps decline forecast
│   └── make_sample_data.py  ← optional fake data for testing
├── powerbi/                ← dashboard (.pbix), theme, build guide + DAX
├── docs/images/            ← dashboard screenshots
├── outputs/charts/          ← PNG charts
├── run_all.py               ← runs scripts 01 → 04
├── requirements.txt
└── .env.example             ← copy to .env and add your PostgreSQL password
```

---

# LOCAL SETUP – STEP BY STEP (Windows)

Total time: about 1–1.5 hours the first time.

## Step 1 – Install the software

| Software | Where | Notes |
|---|---|---|
| **Python 3.11 or 3.12** | python.org → Downloads | ✅ Tick **"Add python.exe to PATH"** on the first screen |
| **PostgreSQL 16 or 17 (includes pgAdmin 4)** | postgresql.org → Download → Windows → "Download the installer" (EDB) | Keep all components ticked (Server, **pgAdmin 4**, Command Line Tools; Stack Builder is optional – skip it at the end). Set a password for the **postgres** user and write it down. Keep port **5432** and the default locale. |
| **VS Code** | code.visualstudio.com | Install the **Python** extension inside VS Code |
| **Power BI Desktop** | Microsoft Store | Free |

Check Python: open **Command Prompt** and type:
```
python --version
```
You should see `Python 3.11.x` or `3.12.x`.

## Step 2 – Put the project on your computer

1. Unzip `volve-production-analysis.zip` to e.g. `D:\Projects\volve-production-analysis`
2. Open VS Code → **File → Open Folder** → select that folder
3. Open the terminal in VS Code: **Terminal → New Terminal**
   (all commands below are typed there; the prompt should end in `volve-production-analysis>`)

## Step 3 – Create a virtual environment and install libraries

A virtual environment keeps this project's libraries separate from other projects.

```
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

After `activate` you will see `(venv)` at the start of the line.
**Every time you reopen VS Code, run `venv\Scripts\activate` again.**

> PowerShell error "running scripts is disabled"? Run once:
> `Set-ExecutionPolicy -Scope CurrentUser RemoteSigned` then try again.
> Or switch the terminal to Command Prompt (the ⌄ next to + in the terminal panel).

## Step 4 – Download the Volve production data

1. Equinor publishes the full Volve dataset through its **Volve data sharing** page
   (search "Equinor Volve data sharing"). You must accept the licence (free, CC BY-type).
   The production data is the file **`Volve production data.xlsx`**.
2. Easier route: search Kaggle for **"Volve production data"** – several users have
   uploaded the same Excel file. Download it (free Kaggle account needed).
3. Copy the file into `data/raw/`. The name must be exactly
   `Volve production data.xlsx` (or change `RAW_FILE` in `.env`).
4. Open it once in Excel: you should see a sheet **"Daily Production Data"** with
   about 15,600 rows and columns like `DATEPRD`, `NPD_WELL_BORE_NAME`, `BORE_OIL_VOL`.

## Step 5 – Create the database and tables in PostgreSQL (pgAdmin 4)

1. Open **pgAdmin 4** (Start menu). It opens in a browser-like window.
   The first time it asks for a *master password* – this protects pgAdmin itself;
   choose anything and remember it.
2. Left panel: expand **Servers → PostgreSQL 16** → enter your **postgres** password
   (tick "Save password").
3. **Create the database:** expand **Databases**, right-click **postgres** →
   **Query Tool**. Click the folder icon 📂 (Open File) → choose
   `sql/00_create_database.sql` → press **F5** (Execute).
   You should see `CREATE DATABASE`. Right-click **Databases → Refresh** – **volve** appears.
4. **Create the tables:** right-click **volve** → **Query Tool** (important: the
   Query Tool must be opened on *volve*, not *postgres* – the title bar shows
   `volve/postgres@PostgreSQL 16`). Open `sql/01_create_schema.sql` → **F5**.
   The NOTICE messages "table does not exist, skipping" are normal the first time.
5. Check: **volve → Schemas → public → Tables** → refresh → 6 tables.

## Step 6 – Tell Python your PostgreSQL password

1. In VS Code, right-click `.env.example` → Copy → Paste → rename the copy to **`.env`**
2. Open `.env` and replace `your_postgres_password_here` with your **postgres** password. Save.

`.env` is listed in `.gitignore`, so your password will never go to GitHub.

## Step 7 – Run the pipeline

Run each step separately the first time so you understand the output:

```
python scripts/01_load_raw_data.py
python scripts/02_clean_data.py
python scripts/03_analysis.py
python scripts/04_forecast_decline.py
```

or all at once:
```
python run_all.py
```

What each step prints:
- **Step 1** – a data profile: rows, date range, wells, duplicates, % missing per column
- **Step 2** – every cleaning rule with how many rows it changed
- **Step 3** – key findings (total oil, peak month, top well, uptime, final water cut)
- **Step 4** – Arps parameters per well, test MAPE and EUR

Charts appear in `outputs/charts/`. Open them and check they make sense.

> **Testing without the real file:** `python scripts/make_sample_data.py`, then set
> `RAW_FILE=SAMPLE_volve_production_data.xlsx` in `.env` and run the steps.
> The sample numbers are fake – switch back to the real file afterwards.

## Step 8 – Check the data in PostgreSQL

In pgAdmin, open the Query Tool on **volve** and run:
```sql
SELECT COUNT(*) FROM well_daily;
SELECT * FROM well_summary;
```
Then open `sql/02_analysis_queries.sql` and run the 9 analysis queries one by one:
select the text of one query with the mouse and press **F5** (only the selected
text runs). Quick look at any table: right-click it → **View/Edit Data → First 100 Rows**.

**Common errors**
| Error | Fix |
|---|---|
| `password authentication failed for user "postgres"` | Wrong password in `.env` |
| `database "volve" does not exist` | Step 5.3 was not run |
| `relation "well_daily" does not exist` | Tables were created in the *postgres* database by mistake – redo Step 5.4 with the Query Tool opened on **volve** |
| `connection refused` / port 5432 | PostgreSQL service is stopped: Windows **Services** → `postgresql-x64-16` → Start |

## Step 9 – Build the Power BI dashboard

Follow **`powerbi/POWERBI_GUIDE.md`** – connection, Date table, relationships,
20 DAX measures and the layout of the dashboard pages.

## Step 10 – Put it on GitHub

```
git init
git add .
git commit -m "Volve production analysis: PostgreSQL + Python + Power BI + Arps forecast"
```
Create an empty repo on github.com, then follow the two `git remote` / `git push`
lines GitHub shows you. Add dashboard screenshots to an `images/` folder and show
them in this README. (The raw Excel file is not uploaded – `.gitignore` excludes it.)

---

# HOW IT WORKS – EXPLAINED

## 1. Data
One row = one well on one day. Important columns:

| Column | Meaning |
|---|---|
| `DATEPRD` | production date |
| `NPD_WELL_BORE_NAME` | well, e.g. `15/9-F-12` |
| `ON_STREAM_HRS` | hours the well flowed that day (0–24) |
| `BORE_OIL_VOL`, `BORE_GAS_VOL`, `BORE_WAT_VOL` | produced oil, gas, water in Sm³ |
| `BORE_WI_VOL` | water injected (injector wells) |
| `WELL_TYPE` | `OP` = oil producer, `WI` = water injector |
| `AVG_DOWNHOLE_PRESSURE`, `AVG_WHP_P` | bottom-hole and wellhead pressure |

Producers: F-1 C, F-11, F-12, F-14, F-15 D. Injectors: F-4, F-5 (they push water
into the reservoir to keep pressure up).

## 2. Why PostgreSQL, and why load the raw data first, unchanged?
PostgreSQL is a free, open-source database used widely in industry. A few things
behave differently from MySQL, and they are good to know for interviews:
- unquoted names are folded to lower case, so all table and column names in this
  project are lower case (Python lower-cases column names before writing)
- `ROUND(value, 2)` needs a `numeric` value, hence the `::numeric` casts
- dates: `EXTRACT(YEAR FROM prod_date)`, and `date - date` gives days
- extras used in the queries: `FILTER (WHERE …)` on aggregates and `DISTINCT ON`


`raw_daily_production` is an exact copy of the Excel file. If you find a mistake in
cleaning, you fix the Python and re-run step 2 – no need to reload Excel. This
**raw → clean** layering is how real data pipelines are built.

## 3. Cleaning decisions (be ready to explain each)
| Problem | Fix | Why |
|---|---|---|
| Duplicate date+well rows | keep first | one well can only have one reading per day |
| Negative volumes | set to 0 | physically impossible – entry error |
| On-stream hours > 24 | clip to 24 | a day has 24 hours |
| Hours missing but oil flowing | assume 24 | volume proves the well was on |
| Pressure/temperature = 0 | NULL | 0 bar downhole is impossible – means "no gauge reading"; keeping 0 would ruin averages |
| Missing volumes | 0 | no production reported |
| `WELL_TYPE` contradicts `FLOW_KIND` (18 rows) | use `FLOW_KIND` | F-5 was converted from injector to producer in 2016; 2 F-1 C rows mislabelled |

## 4. Engineered features
- **Downtime hrs** = 24 – on-stream hours
- **Water cut %** = water / (oil + water). Rises as the reservoir waters out.
- **GOR** = gas / oil
- **Oil rate per 24 h** = oil × 24 / on-stream hours – the rate the well can actually
  deliver, without the effect of shut-ins
- Monthly water cut is **volume-weighted** (sum of water / sum of liquid), not the
  average of daily %, because a day with 10 Sm³ should not count as much as a day
  with 3,000 Sm³.

## 5. Forecast model – Arps decline curve

`q(t) = qi / (1 + b·Di·t)^(1/b)`

- `qi` initial rate, `Di` initial decline rate per month, `b` curve shape
  (0 = exponential, 0–1 = hyperbolic, 1 = harmonic)
- Monthly rate = oil ÷ days online, so shut-in months don't look like decline
- Decline starts at the peak of the 3-month rolling rate. If a well was restarted
  later (rate jumps 80 % above its recent low, e.g. after a workover), the latest
  decline segment is used. For the whole field, the search starts after the last
  new producer came online (new wells reset decline).
- Fit with `scipy.optimize.curve_fit` in **log space** (so the small late-life rates
  count as much as the big early ones), with physical bounds (b between 0 and 1)
- **Validation:** fit on the first 80 % of decline months, predict the last 20 %,
  report **MAPE**. Then refit on all months and forecast 24 months ahead.
- **EUR** = oil produced + future oil until the rate falls below 10 Sm³/day

Why Arps and not machine learning? It's the industry standard, has only 3
parameters that engineers can interpret, and works with little data. Limits:
it assumes constant operating conditions, so choke changes, workovers or new
wells break the trend – you will see this in the real Volve data. Mention it in
interviews; a next step could be a multivariate ML model using pressure and choke.

---

## Results (real Volve data)

### Field overview
- **15,634** daily records, 7 wells (5 oil producers, 2 water injectors), first oil
  **12 Feb 2008**, last oil **17 Sep 2016**
- **10.04 million Sm³ of oil (63.1 million bbl)**, 1,475 million Sm³ of gas and
  15.3 million Sm³ of water produced; 30.3 million Sm³ of water injected
- Peak month **Dec 2008** (277 thousand Sm³). Best year 2009 (2.68 million Sm³),
  falling to 0.56 million Sm³ by 2013

| Year | Oil (thousand Sm³) | Water cut | Water injected (thousand Sm³) |
|---|---:|---:|---:|
| 2008 | 1,764 | 1.3 % | 2,418 |
| 2009 | 2,684 | 8.0 % | 4,392 |
| 2010 | 1,690 | 52.8 % | 4,569 |
| 2011 | 848 | 72.1 % | 3,442 |
| 2012 | 574 | 78.6 % | 2,975 |
| 2013 | 558 | 82.2 % | 3,454 |
| 2014 | 743 | 78.5 % | 3,825 |
| 2015 | 862 | 70.0 % | 3,202 |
| 2016 | 313 | 83.4 % | 2,052 |

### Wells
| Well | Cumulative oil (Sm³) | Share of field | Uptime | Peak rate (Sm³/day) | Final water cut |
|---|---:|---:|---:|---:|---:|
| F-12 | 4,579,610 | 45.6 % | 88.9 % | 7,190 | 86.8 % |
| F-14 | 3,942,233 | 39.3 % | 85.6 % | 5,644 | 96.6 % |
| F-11 | 1,147,849 | 11.4 % | 93.0 % | 2,065 | 84.7 % |
| F-1 C | 177,709 | 1.8 % | 55.8 % | 1,550 | 77.2 % |
| F-15 D | 148,519 | 1.5 % | 75.9 % | 674 | 57.5 % |

### Key findings
1. **Two wells carried the field.** F-12 and F-14 produced **84.9 %** of all oil.
   The three wells drilled in 2013–2014 (F-11, F-1 C, F-15 D) added 14.7 %.
2. **Water breakthrough came fast.** Water cut in F-12 and F-14 passed 50 % in
   June 2010, about two years after start-up. F-12 passed 80 % in Oct 2011, F-14
   in Jun 2013. Field water cut went from 8 % (2009) to 53 % (2010).
3. **Infill drilling and a workover reversed the decline.** Field oil rose from
   558 thousand Sm³ (2013) to 862 thousand Sm³ (2015) as F-11, F-1 C and F-15 D came
   online. In early 2015, F-12's water cut dropped from ~97 % to ~30 % while its oil
   rate jumped. That pattern matches a successful water shut-off workover.
4. **Downtime grew with field age.** Producers lost **16 %** of available hours
   overall, rising from 6 % in 2010 to 24 % in 2016. F-1 C had the worst uptime
   (55.8 %).
5. **Well F-5 changed role.** It injected water from 2007 and was converted to an
   oil producer in April 2016. The cleaning step detects this from `FLOW_KIND`.

### Decline forecast (Arps)
| Well | Model | b | Test MAPE | EUR (million Sm³) |
|---|---|---:|---:|---:|
| F-15 D | hyperbolic | 1.00 | 9.0 % | 0.58 |
| F-11 | exponential | 0.00 | 10.5 % | 1.28 |
| F-12 | exponential (post-2015 workover segment) | 0.00 | 18.0 % | 4.62 |
| F-1 C | hyperbolic | 1.00 | 21.5 % | 0.43 |
| F-14 | exponential | 0.00 | 67.6 % | 4.04 |
| Field | exponential | 0.00 | 42.4 % | 10.30 |

- Three wells are forecast within ~10–20 % error on held-out months.
- **F-12** first scored 65 % error, because a single curve fitted from 2009 can't
  predict the 2015 restart. Fitting only the latest decline segment (restart
  detection) brought it down to 18 %.
- **F-14 and the field** decline faster than any Arps curve in 2016, because the
  field was being wound down (shutdown Sept 2016). Arps assumes steady operating
  conditions, so it can't anticipate a planned shutdown. A next step would be a
  model that uses operating variables (choke, pressure, uptime).

![Field production](outputs/charts/01_field_production.png)
![Oil by well](outputs/charts/02_oil_by_well.png)
![Water cut trend](outputs/charts/03_water_cut_trend.png)
![Decline forecast](outputs/charts/07_decline_forecast.png)

## Data licence
Volve data © Equinor and the Volve licence partners, released under the Equinor
Open Data Licence. Used here for education only.
