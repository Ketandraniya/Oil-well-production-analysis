"""
STEP 3 - Exploratory analysis: production per well, downtime and water cut.

Reads  : well_daily, well_monthly (PostgreSQL)
Writes : well_summary (PostgreSQL + CSV) and 6 charts in outputs/charts/
Prints : key findings you can use in your README / interview

Run:  python scripts/03_analysis.py
"""
import matplotlib
matplotlib.use("Agg")  # save charts to files without opening windows
import matplotlib.pyplot as plt
import pandas as pd

from config import CHART_DIR, PROCESSED_DIR, get_engine, write_table

plt.rcParams.update({"figure.dpi": 110, "axes.grid": True, "grid.alpha": 0.3,
                     "axes.spines.top": False, "axes.spines.right": False})


def well_summary(daily: pd.DataFrame) -> pd.DataFrame:
    prod = daily[daily["well_type"] == "OP"]
    # main role of each well over its life (F-5 is mainly an injector)
    role = daily.groupby("well")["well_type"].agg(lambda x: x.value_counts().idxmax())
    g = daily.groupby("well").agg(
        first_date=("prod_date", "min"),
        last_date=("prod_date", "max"),
        days_in_data=("prod_date", "count"),
        days_online=("is_online", "sum"),
        total_on_stream_hrs=("on_stream_hrs", "sum"),
        total_downtime_hrs=("downtime_hrs", "sum"),
        cum_oil_sm3=("oil_sm3", "sum"),
        cum_gas_sm3=("gas_sm3", "sum"),
        cum_water_sm3=("water_sm3", "sum"),
        cum_water_inj_sm3=("water_inj_sm3", "sum"),
        peak_oil_rate_sm3_day=("oil_rate_sm3_per_day", "max"),
    ).reset_index()
    g.insert(1, "well_type", g["well"].map(role))
    g["uptime_pct"] = g["total_on_stream_hrs"] / (g["days_in_data"] * 24) * 100
    total_oil = g["cum_oil_sm3"].sum()
    g["share_of_field_oil_pct"] = g["cum_oil_sm3"] / total_oil * 100 if total_oil else 0
    liquid = g["cum_oil_sm3"] + g["cum_water_sm3"]
    g["lifetime_water_cut_pct"] = (g["cum_water_sm3"] / liquid * 100).where(liquid > 0)

    # water cut in the last 90 producing days of each producer
    last = (prod[prod["liquid_sm3"] > 0].sort_values("prod_date")
            .groupby("well").tail(90).groupby("well")[["water_sm3", "liquid_sm3"]].sum())
    last_wc = (last["water_sm3"] / last["liquid_sm3"] * 100).rename("final_water_cut_pct")
    g = g.merge(last_wc, on="well", how="left")
    num = g.select_dtypes("number").columns
    g[num] = g[num].round(2)
    return g.sort_values("cum_oil_sm3", ascending=False)


def charts(daily, mon, summ):
    producers = summ.loc[summ["well_type"] == "OP", "well"].tolist()
    field = mon.groupby("month_start")[["oil_sm3", "gas_sm3", "water_sm3",
                                        "water_inj_sm3"]].sum()

    # 1. field production over time
    fig, ax = plt.subplots(figsize=(11, 4.5))
    ax.plot(field.index, field["oil_sm3"] / 1000, label="Oil", color="#2b6cb0")
    ax.plot(field.index, field["water_sm3"] / 1000, label="Water produced", color="#c05621")
    ax.plot(field.index, field["water_inj_sm3"] / 1000, label="Water injected",
            color="#718096", linestyle="--")
    ax.set(title="Volve field - monthly volumes", ylabel="Thousand Sm³ per month")
    ax.legend()
    fig.tight_layout(); fig.savefig(CHART_DIR / "01_field_production.png"); plt.close(fig)

    # 2. oil per well
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for w in producers:
        s = mon[mon["well"] == w].set_index("month_start")["oil_sm3"]
        ax.plot(s.index, s / 1000, label=w)
    ax.set(title="Monthly oil production by well", ylabel="Thousand Sm³ per month")
    ax.legend(ncol=5)
    fig.tight_layout(); fig.savefig(CHART_DIR / "02_oil_by_well.png"); plt.close(fig)

    # 3. water cut trend
    fig, ax = plt.subplots(figsize=(11, 4.5))
    for w in producers:
        s = mon[(mon["well"] == w)].set_index("month_start")["water_cut_pct"].dropna()
        ax.plot(s.index, s, label=w)
    ax.set(title="Water cut trend by well (volume-weighted monthly)",
           ylabel="Water cut %", ylim=(0, 100))
    ax.legend(ncol=5)
    fig.tight_layout(); fig.savefig(CHART_DIR / "03_water_cut_trend.png"); plt.close(fig)

    # 4. uptime per well
    fig, ax = plt.subplots(figsize=(8, 4))
    s = summ.set_index("well")["uptime_pct"].sort_values()
    ax.barh(s.index, s, color="#2b6cb0")
    for i, v in enumerate(s):
        ax.text(v + 1, i, f"{v:.0f}%", va="center")
    ax.set(title="Uptime per well over its life", xlabel="% of hours on stream", xlim=(0, 110))
    fig.tight_layout(); fig.savefig(CHART_DIR / "04_uptime_by_well.png"); plt.close(fig)

    # 5. downtime per year (producers)
    d = daily[daily["well_type"] == "OP"].copy()
    d["year"] = d["prod_date"].dt.year
    yearly = d.groupby("year").agg(down=("downtime_hrs", "sum"), days=("prod_date", "count"))
    yearly["downtime_pct"] = yearly["down"] / (yearly["days"] * 24) * 100
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.bar(yearly.index.astype(str), yearly["downtime_pct"], color="#c05621")
    ax.set(title="Producer downtime by year", ylabel="% of available hours lost")
    fig.tight_layout(); fig.savefig(CHART_DIR / "05_downtime_by_year.png"); plt.close(fig)

    # 6. share of cumulative oil
    p = summ[summ["well_type"] == "OP"].set_index("well")["cum_oil_sm3"].sort_values()
    fig, ax = plt.subplots(figsize=(8, 4))
    ax.barh(p.index, p / 1e6, color="#2b6cb0")
    ax.set(title="Cumulative oil by well", xlabel="Million Sm³")
    fig.tight_layout(); fig.savefig(CHART_DIR / "06_cumulative_oil.png"); plt.close(fig)
    return field, yearly


def main():
    engine = get_engine()
    daily = pd.read_sql("SELECT * FROM well_daily", engine, parse_dates=["prod_date"])
    mon = pd.read_sql("SELECT * FROM well_monthly", engine, parse_dates=["month_start"])

    summ = well_summary(daily)
    write_table(summ.assign(first_date=summ["first_date"].dt.date,
                            last_date=summ["last_date"].dt.date), "well_summary", engine)
    summ.to_csv(PROCESSED_DIR / "well_summary.csv", index=False)

    field, yearly = charts(daily, mon, summ)
    print(f"  -> 6 charts saved in {CHART_DIR}")

    # ---- key findings
    op = summ[summ["well_type"] == "OP"]
    top = op.iloc[0]
    peak_month = field["oil_sm3"].idxmax()
    print("\n=== KEY FINDINGS ===")
    print(f"Total field oil   : {field['oil_sm3'].sum() / 1e6:,.2f} million Sm³ "
          f"({field['oil_sm3'].sum() * 6.2898 / 1e6:,.1f} million bbl)")
    print(f"Peak oil month    : {peak_month:%b %Y} "
          f"({field.loc[peak_month, 'oil_sm3'] / 1000:,.0f} thousand Sm³)")
    print(f"Top well          : {top['well']} with {top['share_of_field_oil_pct']:.1f}% of field oil")
    top2 = op.head(2)["share_of_field_oil_pct"].sum()
    print(f"Top 2 wells share : {top2:.1f}% of all oil")
    print(f"Worst-uptime well : {op.sort_values('uptime_pct').iloc[0]['well']} "
          f"({op['uptime_pct'].min():.1f}% uptime)")
    print(f"Water cut at end  : " + ", ".join(
        f"{r.well} {r.final_water_cut_pct:.0f}%" for r in op.itertuples()))
    print("\nWell summary:")
    print(op[["well", "cum_oil_sm3", "share_of_field_oil_pct", "uptime_pct",
              "peak_oil_rate_sm3_day", "final_water_cut_pct"]].to_string(index=False))
    print("Step 3 done.")


if __name__ == "__main__":
    main()
