# Power BI Dashboard – Build Guide

Build the dashboard **after** `python run_all.py` has finished, so PostgreSQL has data.
Save the file as `powerbi/Volve_Production_Dashboard.pbix`.

---

## Step 1 – Connect Power BI to PostgreSQL

1. Open **Power BI Desktop** → **Home → Get data → More… → Database → PostgreSQL database → Connect**.
2. Server: `localhost:5432` Database: `volve`
   Data Connectivity mode: **Import** → **OK**.
3. Choose **Database** on the left of the login box, user `postgres` and your PostgreSQL password → **Connect**.
   If asked about encryption, click **OK** to connect without it (fine on your own computer).
4. In the Navigator tick these 5 tables and click **Load**:
   - `public.well_daily`
   - `public.well_monthly`
   - `public.well_summary`
   - `public.decline_forecast`
   - `public.decline_parameters`

> Recent Power BI Desktop versions include the PostgreSQL driver (Npgsql), so no
> extra install is normally needed. If you see an error about a missing provider,
> update Power BI Desktop from the Microsoft Store and try again.
>
> **Plan B:** Get data → Text/CSV and load the CSV files from `data/processed/`
> instead. Everything else in this guide stays the same.

Rename the tables in the Fields pane (double-click) to drop the `public.` prefix: `well_daily`, `well_monthly`, etc.

---

## Step 2 – Check data types (Transform data)

Click **Home → Transform data**. For each table make sure:
- `prod_date` / `month_start` / `first_date` / `last_date` = **Date** (not Date/Time)
- volume, hours, % columns = **Decimal number**
- `is_online` = **Whole number**

Click **Close & Apply**.

---

## Step 3 – Create the Date table and Wells table

**Modeling → New table**, paste:

```DAX
Date =
ADDCOLUMNS (
    CALENDAR ( DATE ( 2007, 9, 1 ), DATE ( 2018, 12, 31 ) ),
    "Year", YEAR ( [Date] ),
    "Month No", MONTH ( [Date] ),
    "Month", FORMAT ( [Date], "MMM" ),
    "Year-Month", FORMAT ( [Date], "YYYY-MM" ),
    "Quarter", "Q" & QUARTER ( [Date] )
)
```

Select the new table → **Table tools → Mark as date table** → pick `Date`.
Select the `Month` column → **Sort by column → Month No**.

**Modeling → New table** again:

```DAX
Wells =
DISTINCT (
    UNION (
        SELECTCOLUMNS ( well_summary, "well", well_summary[well], "well_type", well_summary[well_type] ),
        ROW ( "well", "FIELD", "well_type", "FIELD" )
    )
)
```

(`FIELD` is the whole-field forecast row in `decline_forecast`.)

---

## Step 4 – Relationships (Model view, the 3rd icon on the left)

Drag a column onto another to join them. All are **many-to-one (*:1), single direction**:

| From (many side)              | To (one side)   |
|-------------------------------|-----------------|
| `well_daily[prod_date]`       | `Date[Date]`    |
| `well_monthly[month_start]`   | `Date[Date]`    |
| `decline_forecast[month_start]` | `Date[Date]`  |
| `well_daily[well]`            | `Wells[well]`   |
| `well_monthly[well]`          | `Wells[well]`   |
| `well_summary[well]`          | `Wells[well]` (1:1 is fine) |
| `decline_forecast[well]`      | `Wells[well]`   |
| `decline_parameters[well]`    | `Wells[well]`   |

Always use `Date` and `Wells` columns in slicers and chart axes, never the fact-table columns. This is a **star schema** – say that in interviews.

---

## Step 5 – DAX measures

Create a table to hold measures: **Home → Enter data** → name it `_Measures` → Load.
Then select `_Measures` and use **New measure** for each one below.

```DAX
Total Oil Sm3 = SUM ( well_daily[oil_sm3] )

Total Oil MMbbl = DIVIDE ( [Total Oil Sm3] * 6.2898, 1000000 )

Total Gas Sm3 = SUM ( well_daily[gas_sm3] )

Total Water Sm3 = SUM ( well_daily[water_sm3] )

Water Injected Sm3 = SUM ( well_daily[water_inj_sm3] )

Water Cut % =
DIVIDE ( [Total Water Sm3], [Total Oil Sm3] + [Total Water Sm3] )

GOR Sm3/Sm3 = DIVIDE ( [Total Gas Sm3], [Total Oil Sm3] )

Uptime % =
DIVIDE ( SUM ( well_daily[on_stream_hrs] ), COUNTROWS ( well_daily ) * 24 )

Downtime Hrs = SUM ( well_daily[downtime_hrs] )

Producing Wells =
CALCULATE (
    DISTINCTCOUNT ( well_daily[well] ),
    well_daily[is_online] = 1,
    well_daily[well_type] = "OP"
)

Avg Daily Oil Sm3 =
AVERAGEX ( VALUES ( 'Date'[Date] ), [Total Oil Sm3] )

Cumulative Oil Sm3 =
CALCULATE (
    [Total Oil Sm3],
    FILTER ( ALL ( 'Date' ), 'Date'[Date] <= MAX ( 'Date'[Date] ) )
)

Oil YoY % =
VAR PrevYear = CALCULATE ( [Total Oil Sm3], SAMEPERIODLASTYEAR ( 'Date'[Date] ) )
RETURN DIVIDE ( [Total Oil Sm3] - PrevYear, PrevYear )

Share of Field Oil % =
DIVIDE ( [Total Oil Sm3], CALCULATE ( [Total Oil Sm3], ALL ( Wells ) ) )

Voidage Ratio =
DIVIDE ( [Water Injected Sm3], [Total Oil Sm3] + [Total Water Sm3] )

-- forecast page
Actual Oil Rate = AVERAGE ( decline_forecast[actual_oil_rate] )

Model Oil Rate =
CALCULATE ( AVERAGE ( decline_forecast[fitted_oil_rate] ),
            decline_forecast[period] IN { "train", "test" } )

Forecast Oil Rate =
CALCULATE ( AVERAGE ( decline_forecast[fitted_oil_rate] ),
            decline_forecast[period] = "forecast" )

Test MAPE % = DIVIDE ( AVERAGE ( decline_parameters[test_mape_pct] ), 100 )

EUR MMbbl = DIVIDE ( SUM ( decline_parameters[eur_oil_sm3] ) * 6.2898, 1000000 )
```

Format: select each `%` measure → **Measure tools → Format → Percentage**, 1 decimal.
Volume measures → **Whole number** with thousands separator.

---

## Step 6 – Build the report pages

Use one theme for all pages (**View → Themes**, e.g. "Executive"). Put the same
slicers on each page: `Date[Year]` (between) and `Wells[well]` (dropdown).
Tip: **View → Sync slicers** to keep them in step across pages.

### Page 1 – Field Overview
| Visual | Fields |
|---|---|
| 4 × **Card** | `Total Oil MMbbl`, `Total Gas Sm3`, `Water Cut %`, `Uptime %` |
| **Line chart** | X: `Date[Date]` (use Year-Month hierarchy), Y: `Total Oil Sm3`, `Total Water Sm3`, `Water Injected Sm3` |
| **Line chart** | X: `Date[Date]`, Y: `Cumulative Oil Sm3` |
| **Clustered column** | X: `Date[Year]`, Y: `Total Oil Sm3`; tooltip: `Oil YoY %` |

### Page 2 – Well Performance
| Visual | Fields |
|---|---|
| **Line chart** | X: `Date[Date]`, Y: `Total Oil Sm3`, Legend: `Wells[well]` |
| **Bar chart** | Y: `Wells[well]`, X: `Share of Field Oil %` (sort descending) |
| **Table** | `well_summary`: well, first_date, last_date, cum_oil_sm3, peak_oil_rate_sm3_day, uptime_pct, final_water_cut_pct |
| **Scatter chart** | X: `Uptime %`, Y: `Total Oil Sm3`, Values/Legend: `Wells[well]` |

### Page 3 – Downtime
| Visual | Fields |
|---|---|
| **Card** | `Downtime Hrs`, `Uptime %` |
| **Bar chart** | Y: `Wells[well]`, X: `Uptime %` |
| **Matrix (heatmap)** | Rows: `Wells[well]`, Columns: `Date[Year]`, Values: `Uptime %` → Format → Cell elements → Background colour ON (red low, green high) |
| **Column chart** | X: `Date[Year-Month]`, Y: `Producing Wells` |

### Page 4 – Water Cut & Reservoir
| Visual | Fields |
|---|---|
| **Line chart** | X: `Date[Date]`, Y: `Water Cut %`, Legend: `Wells[well]`; add a **constant line** at 0.8 (80%) in Analytics pane |
| **Line chart** | X: `Date[Date]`, Y: `GOR Sm3/Sm3` |
| **Line + column** | X: `Date[Year]`, Columns: `Water Injected Sm3`, Line: `Voidage Ratio` |
| Filter on page | `Wells[well_type]` = OP for the water-cut chart |

### Page 5 – Decline Forecast
| Visual | Fields |
|---|---|
| **Line chart** | X: `Date[Date]`, Y: `Actual Oil Rate`, `Model Oil Rate`, `Forecast Oil Rate`. Format Actual as markers only (Lines → stroke 0, Markers ON), Forecast as dashed |
| **Table** | `decline_parameters`: well, model, qi, di_per_month, b_factor, test_mape_pct, eur_oil_sm3 |
| **Card** | `EUR MMbbl`, `Test MAPE %` |
| **Slicer** | `Wells[well]` single-select (default `FIELD`) |
| **Text box** | "Arps decline curve. Model trained on first 80% of decline months, tested on last 20%." |

---

## Step 7 – Finishing touches (makes it look professional)
- Page titles in text boxes, same font and position on every page.
- **Insert → Buttons → Navigator → Page navigator** on top of each page.
- Turn off visual borders/backgrounds you don't need; align with **Format → Align**.
- Add a small text: "Source: Equinor Volve open dataset (2008–2016)".
- **File → Export → Export to PDF** and take screenshots for GitHub/LinkedIn.
- To refresh after re-running the Python scripts: **Home → Refresh**.
