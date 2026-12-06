# Oil Well Production Analysis and Forecasting – Equinor Volve Field

**Python · PostgreSQL · Power BI · Decline Curve Analysis**

End-to-end analysis of daily production data from the Volve oil field in the
Norwegian North Sea (2008–2016), released as open data by Equinor.

- Loads ~15,600 daily well records into **PostgreSQL**
- Cleans the data with **Python (pandas)** – duplicates, negative volumes, bad
  on-stream hours, missing sensor readings
- Analyses oil, gas and water per well, **downtime** and **water-cut** trends
- **Power BI** dashboard (5 pages) on a star-schema model
- Forecasts production decline with the **Arps decline-curve model**, validated
  on held-out months (MAPE) and used to estimate EUR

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
├── powerbi/POWERBI_GUIDE.md ← step-by-step dashboard build + DAX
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
20 DAX measures and the layout of all 5 pages.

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
- Decline starts at the peak of the 3-month rolling rate. For the whole field,
  the search starts after the last new well came online (new wells reset decline).
- Fit with `scipy.optimize.curve_fit` with physical bounds (b between 0 and 1)
- **Validation:** fit on the first 80 % of decline months, predict the last 20 %,
  report **MAPE**. Then refit on all months and forecast 24 months ahead.
- **EUR** = oil produced + future oil until the rate falls below 10 Sm³/day

Why Arps and not machine learning? It's the industry standard, has only 3
parameters that engineers can interpret, and works with little data. Limits:
it assumes constant operating conditions, so choke changes, workovers or new
wells break the trend – you will see this in the real Volve data. Mention it in
interviews; a next step could be a multivariate ML model using pressure and choke.

---

## Results
_Fill in after running on the real data:_
- Total oil produced: ___ million Sm³ (___ million bbl), peak month ___
- Top well ___ produced ___ % of field oil
- Water cut reached ___ % in ___ by the end of field life
- Forecast test MAPE: ___ % (field), EUR ___

![Field production](outputs/charts/01_field_production.png)
![Decline forecast](outputs/charts/07_decline_forecast.png)

## Data licence
Volve data © Equinor and the Volve licence partners, released under the Equinor
Open Data Licence. Used here for education only.
