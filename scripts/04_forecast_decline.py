"""
STEP 4 - Forecast production decline with Arps decline-curve analysis (DCA).

The Arps hyperbolic equation is the industry-standard "simple model" for oil decline:

        q(t) = qi / (1 + b * Di * t) ** (1 / b)

  q(t) = oil rate at time t (months after decline starts)
  qi   = rate when decline starts
  Di   = initial decline rate (fraction per month)
  b    = curvature. b -> 0 is exponential decline, b = 1 is harmonic.

Method for each producing well (and for the whole field):
  1. Monthly rate = oil in the month / days the well was online
     (so shut-in days do not look like decline)
  2. Decline starts at the peak of the 3-month rolling rate. If the well was
     restarted later (workover), the latest decline segment is used. For the field:
     the peak after the last new producer came online (new wells reset decline).
     Fitting is done in log space so late low rates are weighted fairly.
  3. VALIDATE: fit on the first 80% of decline months, predict the last 20%,
     measure error (MAPE). This tells you how much to trust the model.
  4. FORECAST: refit on all months and project 24 months ahead
  5. EUR (estimated ultimate recovery) = produced so far + future volume until
     rate drops below an economic limit

Reads  : well_monthly (PostgreSQL)
Writes : decline_forecast, decline_parameters (PostgreSQL + CSV), charts

Run:  python scripts/04_forecast_decline.py
"""
import matplotlib
matplotlib.use("Agg")
import matplotlib.dates as mdates
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from scipy.optimize import curve_fit

from config import CHART_DIR, PROCESSED_DIR, get_engine, write_table

FORECAST_MONTHS = 24
TEST_SHARE = 0.20
MIN_DAYS_ONLINE = 5          # ignore months with almost no production
MIN_DECLINE_MONTHS = 8       # need at least this many points to fit
RESTART_JUMP = 1.8           # rate 80% above recent low = well restarted
ECONOMIC_LIMIT = 10.0        # Sm3/day - stop EUR calculation below this
DAYS_PER_MONTH = 30.4


def arps(t, qi, di, b):
    return qi / np.power(1.0 + b * di * t, 1.0 / b)


def log_arps(t, qi, di, b):
    return np.log(arps(t, qi, di, b))


def fit_arps(t, q):
    """Fit in log space, so the small late-life rates count as much as the big early
    ones (a plain fit is dominated by the early high rates)."""
    p0 = [q[:3].mean(), 0.05, 0.5]
    bounds = ([q.min() * 0.5, 1e-4, 1e-3], [q.max() * 3, 1.0, 1.0])
    params, _ = curve_fit(log_arps, t, np.log(q), p0=p0, bounds=bounds, maxfev=20000)
    return params


def decline_start(g, search_from=None):
    """Index of the month where the decline we model starts.

    1. Start at the peak of the 3-month rolling rate.
    2. If the well was RESTARTED later (rolling rate jumps more than RESTART_JUMP
       above its recent low, e.g. after a workover), start again at the peak of that
       new segment - but only if the new segment is long enough to fit.
    """
    roll = g["rate"].rolling(3, center=True, min_periods=1).mean()
    if search_from is not None:
        roll = roll[g["month_start"] >= search_from]
    start = int(roll.idxmax())
    while True:
        after = roll.loc[start:]
        running_low = after.cummin()
        jumps = after[(after > running_low * RESTART_JUMP) & (after.index > start)]
        if jumps.empty:
            return start
        seg = roll.loc[jumps.index[0]:]
        new_start = int(seg.idxmax())
        if len(g) - new_start < MIN_DECLINE_MONTHS + 4:
            return start
        start = new_start


def mape(actual, pred):
    actual, pred = np.asarray(actual), np.asarray(pred)
    mask = actual > 0
    return float(np.mean(np.abs((actual[mask] - pred[mask]) / actual[mask])) * 100)


def monthly_rates(mon):
    """Return {name: DataFrame(month_start, rate, oil_sm3, uptime)} for producers + field."""
    out = {}
    prod = mon[mon["well_type"] == "OP"]
    for well, g in prod.groupby("well"):
        g = g[g["days_online"] >= MIN_DAYS_ONLINE].copy()
        g["rate"] = g["oil_sm3"] / g["days_online"]
        g["uptime"] = g["days_online"] / g["days_in_data"]
        out[well] = g[["month_start", "rate", "oil_sm3", "uptime"]].reset_index(drop=True)
    f = prod.groupby("month_start").agg(oil_sm3=("oil_sm3", "sum"),
                                        days=("days_in_data", "max")).reset_index()
    f["rate"] = f["oil_sm3"] / f["days"]   # field rate per calendar day (handles part months)
    f["uptime"] = 1.0
    out["FIELD"] = f[f["oil_sm3"] > 0].reset_index(drop=True)
    return out


def analyse(name, g, search_from=None):
    start = decline_start(g, search_from)
    dec = g.iloc[start:].reset_index(drop=True)
    if len(dec) < MIN_DECLINE_MONTHS:
        print(f"  {name:<8} skipped - only {len(dec)} months after peak")
        return None, None

    # months since decline start, using real calendar gaps
    t = ((dec["month_start"].dt.year - dec["month_start"][0].year) * 12
         + dec["month_start"].dt.month - dec["month_start"][0].month).to_numpy(float)
    q = dec["rate"].clip(lower=1.0).to_numpy()   # log fit needs rates > 0

    # ---- validation
    n_test = max(3, int(round(len(dec) * TEST_SHARE)))
    n_train = len(dec) - n_test
    p_val = fit_arps(t[:n_train], q[:n_train])
    test_error = mape(q[n_train:], arps(t[n_train:], *p_val))

    # ---- final model on all data
    qi, di, b = fit_arps(t, q)
    model = "exponential" if b < 0.05 else "hyperbolic"

    last_month = dec["month_start"].iloc[-1]
    future_months = pd.date_range(last_month + pd.offsets.MonthBegin(1),
                                  periods=FORECAST_MONTHS, freq="MS")
    t_future = t[-1] + np.arange(1, FORECAST_MONTHS + 1)

    # EUR: produced + future volume (at recent uptime) until economic limit, max 30 yrs
    uptime = g["uptime"].tail(12).mean()
    t_long = t[-1] + np.arange(1, 361)
    q_long = arps(t_long, qi, di, b)
    q_long = q_long[q_long >= ECONOMIC_LIMIT]
    eur = g["oil_sm3"].sum() + (q_long * DAYS_PER_MONTH * uptime).sum()

    hist = pd.DataFrame({
        "well": name, "month_start": g["month_start"],
        "actual_oil_rate": g["rate"], "fitted_oil_rate": np.nan, "period": "pre_peak"})
    hist.loc[start:, "fitted_oil_rate"] = arps(t, qi, di, b)
    hist.loc[start:, "period"] = ["train"] * n_train + ["test"] * n_test
    fut = pd.DataFrame({"well": name, "month_start": future_months,
                        "actual_oil_rate": np.nan,
                        "fitted_oil_rate": arps(t_future, qi, di, b),
                        "period": "forecast"})
    params = {"well": name, "model": model, "qi": qi, "di_per_month": di,
              "b_factor": b, "decline_start": dec["month_start"][0].date(),
              "test_mape_pct": test_error, "eur_oil_sm3": eur}
    print(f"  {name:<8} {model:<12} qi={qi:8.1f}  Di={di:.4f}/month  b={b:.2f}  "
          f"test MAPE={test_error:5.1f}%  EUR={eur / 1e6:6.2f} MSm³")
    return pd.concat([hist, fut], ignore_index=True), params


def plot(fc, params):
    names = list(params["well"])
    cols = 3
    rows = int(np.ceil(len(names) / cols))
    fig, axes = plt.subplots(rows, cols, figsize=(15, 3.6 * rows), squeeze=False)
    for ax, name in zip(axes.flat, names):
        d = fc[fc["well"] == name]
        ax.scatter(d["month_start"], d["actual_oil_rate"], s=8, color="#a0aec0", label="Actual")
        h = d[d["period"].isin(["train", "test"])]
        ax.plot(h["month_start"], h["fitted_oil_rate"], color="#2b6cb0", label="Arps fit")
        f = d[d["period"] == "forecast"]
        ax.plot(f["month_start"], f["fitted_oil_rate"], color="#c05621",
                linestyle="--", label="Forecast")
        test_start = d.loc[d["period"] == "test", "month_start"].min()
        ax.axvline(test_start, color="#718096", linewidth=0.8, linestyle=":")
        p = params.set_index("well").loc[name]
        ax.set_title(f"{name}  (b={p.b_factor:.2f}, test MAPE {p.test_mape_pct:.0f}%)")
        ax.set_ylabel("Sm³ / day")
        loc = mdates.AutoDateLocator(minticks=3, maxticks=7)
        ax.xaxis.set_major_locator(loc)
        ax.xaxis.set_major_formatter(mdates.ConciseDateFormatter(loc))
    for ax in axes.flat[len(names):]:
        ax.axis("off")
    axes.flat[0].legend()
    fig.suptitle("Arps decline-curve fit and 24-month forecast "
                 "(dotted line = start of test period)", y=1.0)
    fig.tight_layout()
    fig.savefig(CHART_DIR / "07_decline_forecast.png", bbox_inches="tight")
    plt.close(fig)


def main():
    engine = get_engine()
    mon = pd.read_sql("SELECT * FROM well_monthly", engine, parse_dates=["month_start"])
    print("Fitting Arps decline curves:")
    results, params = [], []
    # field: new wells restart the decline, so look for the field peak only after the
    # last real producer came online (F-5's short 2016 producer spell is ignored)
    op = mon[mon["well_type"] == "OP"]
    main_producers = op.groupby("well")["month_start"].count()
    main_producers = main_producers[main_producers >= 12].index
    last_new_well = op[op["well"].isin(main_producers)].groupby("well")["month_start"].min().max()
    for name, g in monthly_rates(mon).items():
        fc, p = analyse(name, g, last_new_well if name == "FIELD" else None)
        if fc is not None:
            results.append(fc)
            params.append(p)
    fc = pd.concat(results, ignore_index=True)
    par = pd.DataFrame(params).round(4)

    write_table(fc.assign(month_start=fc["month_start"].dt.date).round(3),
                "decline_forecast", engine)
    write_table(par, "decline_parameters", engine)
    fc.to_csv(PROCESSED_DIR / "decline_forecast.csv", index=False)
    par.to_csv(PROCESSED_DIR / "decline_parameters.csv", index=False)
    plot(fc, par)
    print(f"  -> chart saved: {CHART_DIR / '07_decline_forecast.png'}")
    print("Step 4 done.")


if __name__ == "__main__":
    main()
