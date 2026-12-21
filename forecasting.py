"""Fremont Bridge: cleaning, insights, 7-day forecast, report and Excel dashboard.
Install: pip install pandas numpy matplotlib scikit-learn statsmodels openpyxl
"""
import warnings
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd
from openpyxl import Workbook
from openpyxl.chart import BarChart, LineChart, Reference
from openpyxl.styles import Font, PatternFill
from openpyxl.worksheet.datavalidation import DataValidation
from pandas.tseries.holiday import USFederalHolidayCalendar
from sklearn.ensemble import HistGradientBoostingRegressor
from sklearn.linear_model import Ridge
from statsmodels.tsa.statespace.sarimax import SARIMAX

warnings.filterwarnings("ignore")
INPUT, START, END = "Fremont_Bridge.csv", "2023-01-01", "2026-12-01"
H = 7
OUT = Path("outputs"); CH = OUT / "charts"
CH.mkdir(parents=True, exist_ok=True)

# ---------- Data ----------
raw = pd.read_csv(INPUT)
def find(word):
    hits = [c for c in raw.columns if word in c.lower()]
    assert len(hits) == 1, f"Cannot identify '{word}' column: {hits}"
    return hits[0]
d, w, e = find("date"), find("west"), find("east")
(t,) = [c for c in raw.columns if c not in (d, w, e)]
df = raw.rename(columns={d: "Date", t: "Total", w: "West", e: "East"})
df["Date"] = pd.to_datetime(df["Date"], format="%m/%d/%Y %I:%M:%S %p",
                            errors="coerce")
assert df["Date"].isna().mean() < 0.01, "Check the date format"
cols = ["Total", "West", "East"]
for c in cols:
    df[c] = pd.to_numeric(df[c].astype(str).str.replace(",", ""), errors="coerce")
df = df.dropna(subset=["Date"]).drop_duplicates()
df = df[(df.Date >= START) & (df.Date < END)]
df = df.groupby("Date")[cols].sum(min_count=1)
df = df.reindex(pd.date_range(START, pd.Timestamp(END) - pd.Timedelta("1h"),
                              freq="h")).rename_axis("Date")
missing = int(df.Total.isna().sum())
valid = df.Total.resample("D").count()
daily = df.Total.resample("D").sum(min_count=1)
daily[valid < 23] = np.nan
holidays = USFederalHolidayCalendar().holidays(START, "2027-12-31")

# ---------- Insights (every number is computed from your data) ----------
def chart(data, title, name, kind="line"):
    data.plot(kind=kind, figsize=(10, 4.5), title=title, grid=True)
    plt.ylabel("Crossings"); plt.tight_layout()
    plt.savefig(CH / name, dpi=150); plt.close()

weekend = np.where(df.index.dayofweek >= 5, "Weekend", "Weekday")
prof = df.groupby([df.index.hour, weekend]).Total.mean().unstack()
chart(prof, "Commute vs leisure: average by hour", "1_commute.png")
am, pm = prof.Weekday.loc[5:11].idxmax(), prof.Weekday.loc[14:20].idxmax()
we = prof.Weekend.idxmax()

side = df[df.index.dayofweek < 5].groupby(lambda x: x.hour)[["West", "East"]].mean()
chart(side, "Weekday average by sidewalk", "2_sidewalk.png")
share = 100 * side.West / side.sum(axis=1)

month = daily.groupby(daily.index.month).mean()
chart(month, "Average daily crossings by month", "3_season.png", "bar")
summer = daily[daily.index.month.isin([6, 7, 8])].mean()
winter = daily[daily.index.month.isin([12, 1, 2])].mean()

jan_nov = daily[daily.index.month <= 11]
yearly = jan_nov.groupby(jan_nov.index.year).mean()
chart(yearly, "Average daily crossings, Jan-Nov of each year", "4_years.png", "bar")
change = 100 * (yearly.iloc[-1] / yearly.iloc[0] - 1)

# Expected = median of the same weekday over the surrounding 9 weeks
expected = daily.groupby(daily.index.dayofweek).transform(
    lambda s: s.rolling(9, center=True, min_periods=5).median())
ratio = (daily / expected).dropna()
hol = ratio[ratio.index.isin(holidays) & (ratio.index.dayofweek < 5)]
odd = pd.DataFrame({"Actual": daily, "Expected": expected.round(),
                    "Ratio": ratio.round(2)}).loc[
    (ratio - 1).abs().sort_values(ascending=False).head(10).index]
chart(pd.DataFrame({"Actual": daily, "Expected": expected}),
      "Actual vs typical day", "5_anomalies.png")

gaps = df.index[df.Total.isna()]
per_day = pd.Series(1, index=gaps).groupby(gaps.date).sum()
dst = [x for x in gaps if x.month == 3 and 8 <= x.day <= 14
       and x.dayofweek == 6 and x.hour == 2]
other = per_day[~per_day.index.isin([x.date() for x in dst])]
dropped = daily[daily.isna()].index
missing_text = f"""## Missing values: treatment and reason
There are {missing} missing hours in Total.
- {len(dst)} are the 2:00 hour on spring daylight-saving Sundays. That clock hour does not exist, so nothing was filled.
- Other gaps: {", ".join(f"{k:%d %b %Y} ({v} h)" for k, v in other.items()) or "none"}. The data does not show the cause.

Missing hours were left blank, not set to zero or interpolated: zero would claim nobody crossed, and filled values would be invented.
Days with fewer than 23 valid hours are excluded from daily totals ({", ".join(f"{x:%d %b %Y}" for x in dropped) or "none"}), because a partial sum looks falsely low. Hourly averages use the hours that exist.
"""

insights = f"""# Task 1: Fremont Bridge data insights ({START} to 2026-11-30)

{missing_text}

## 1. Commuting and leisure look different
Weekdays peak at {am}:00 ({prof.Weekday[am]:.0f} per hour) and {pm}:00 ({prof.Weekday[pm]:.0f}).
Weekends peak at {we}:00 ({prof.Weekend[we]:.0f}).
![](charts/1_commute.png)

## 2. The busier sidewalk depends on the time of day
On weekdays the West sidewalk carries {share[am]:.0f}% of crossings at {am}:00 and {share[pm]:.0f}% at {pm}:00.
This is consistent with a direction-of-travel effect, though the data does not record direction.
![](charts/2_sidewalk.png)

## 3. Season matters
June-August averages {summer:.0f} crossings a day and December-February {winter:.0f} ({summer / winter:.1f} times).
![](charts/3_season.png)

## 4. Year-over-year change
Comparing January-November only, the daily average changed {change:+.1f}% from {yearly.index[0]} to {yearly.index[-1]}.
![](charts/4_years.png)

## 5. Holidays and anomalies
Weekday US federal holidays run at a median {100 * hol.median():.0f}% of a typical same weekday.
The most unusual day was {odd.index[0]:%d %b %Y}: {odd.Actual.iloc[0]:.0f} against {odd.Expected.iloc[0]:.0f} expected. The cause is not identified by this data.
![](charts/5_anomalies.png)

_Method note: "expected" uses weeks before and after each day. It describes anomalies only and is not used by any forecasting model._
"""
(OUT / "task1_report.md").write_text(insights, encoding="utf-8")

# ---------- Models (each sees only data before the 7 days) ----------
def seasonal_naive(train, idx):
    last = train.ffill().iloc[-7:]
    return last.to_numpy()

def four_week(train, idx):
    r = train.iloc[-28:]
    m = r.groupby(r.index.dayofweek).mean().reindex(range(7)).fillna(train.mean())
    return m.reindex(idx.dayofweek).to_numpy()

def sarima(train, idx):
    fit = SARIMAX(np.log1p(train), order=(1, 0, 1),
                  seasonal_order=(0, 1, 1, 7)).fit(disp=False)
    return np.expm1(fit.forecast(len(idx))).to_numpy()

def features(series, idx):
    full = series.reindex(series.index.union(idx))
    X = pd.DataFrame(index=full.index)
    for lag in (7, 14, 21, 28):   # all at least 7 days old, so no leakage
        X[f"lag{lag}"] = np.log1p(full.shift(lag))
    X["mean4w"] = np.log1p(full.shift(7).rolling(28, min_periods=14).mean())
    for k in range(7):
        X[f"dow{k}"] = (X.index.dayofweek == k).astype(int)
    a = 2 * np.pi * X.index.dayofyear / 365.25
    X["sin"], X["cos"], X["month"] = np.sin(a), np.cos(a), X.index.month
    X["holiday"] = X.index.isin(holidays).astype(int)
    X["yearend"] = ((X.index.month == 12) & (X.index.day >= 24)).astype(int)
    return X

def ml(model, train, idx, fill):
    X, y = features(train, idx), np.log1p(train.dropna())
    A = X.loc[y.index]
    if fill:                       # Ridge cannot take missing values
        med = A.median(); A, X = A.fillna(med), X.fillna(med)
    model.fit(A, y)
    return np.expm1(model.predict(X.loc[idx]))

models = {
    "Seasonal naive": seasonal_naive,
    "4-week weekday average": four_week,
    "SARIMA": sarima,
    "Ridge + lags": lambda s, i: ml(Ridge(alpha=3.0), s, i, True),
    "Gradient boosting + lags": lambda s, i: ml(HistGradientBoostingRegressor(
        learning_rate=0.03, max_iter=300, max_leaf_nodes=15,
        random_state=42), s, i, False),
}

# ---------- Rolling-origin backtest with 7-day windows ----------
print("Backtesting, this can take a few minutes...")
rows = []
for start in pd.date_range("2023-10-31", daily.index[-1] - pd.Timedelta(days=6), freq="7D"):
    idx = pd.date_range(start, periods=H)
    train = daily[:start - pd.Timedelta(days=1)]
    for name, f in models.items():
        rows.append(pd.DataFrame({"model": name, "window": start, "date": idx,
                                  "actual": daily[idx].to_numpy(),
                                  "pred": np.clip(f(train, idx), 0, None)}))
bt = pd.concat(rows).dropna()
bt["abs_err"] = (bt.actual - bt.pred).abs()
nd = bt[bt.date.dt.month.isin([11, 12])]
win = lambda x: x.groupby(["model", "window"]).abs_err.mean().groupby("model").mean()
scores = pd.DataFrame({
    "MAE Nov-Dec": win(nd),
    "MAE all windows": win(bt),
    "WAPE Nov-Dec %": 100 * nd.groupby("model").abs_err.sum()
                      / nd.groupby("model").actual.sum()})
scores["vs baseline %"] = 100 * (scores["MAE Nov-Dec"]
                          / scores.loc["Seasonal naive", "MAE Nov-Dec"] - 1)
scores = scores.sort_values("MAE Nov-Dec").round(1)
print(scores)

best = scores.index[0]
future = pd.date_range(END, periods=H)
pred = np.clip(models[best](daily, future), 0, None)
b = nd[nd.model == best]
lo, hi = ((b.actual + 1) / (b.pred + 1)).quantile([0.1, 0.9])
fc = pd.DataFrame({"Forecast": pred, "Lower_80": pred * lo,
                   "Upper_80": pred * hi}, index=future).round()
print(f"\nSelected: {best}\n{fc}")
fc.to_csv(OUT / "forecast_7_days.csv", index_label="Date")

plt.figure(figsize=(10, 4.5))
plt.plot(daily.iloc[-60:], label="Actual")
plt.plot(fc.Forecast, marker="o", label="Forecast")
plt.fill_between(fc.index, fc.Lower_80, fc.Upper_80, alpha=0.25, label="Approx. 80%")
plt.title(f"7-day forecast ({best})"); plt.legend(); plt.xticks(rotation=30)
plt.tight_layout(); plt.savefig(CH / "6_forecast.png", dpi=150); plt.close()

def table(x):
    head = "| " + " | ".join([x.index.name or ""] + list(x.columns)) + " |"
    body = ["| " + " | ".join([str(i)] + [f"{v:g}" for v in r]) + " |"
            for i, r in zip(x.index, x.to_numpy())]
    return "\n".join([head, "|---" * (len(x.columns) + 1) + "|"] + body)

gain = -scores["vs baseline %"].iloc[0]
verdict = (f"{best} has {gain:.1f}% lower Nov-Dec MAE than seasonal naive."
           if gain > 0 else "No model beat seasonal naive on Nov-Dec windows.")
fc_md = fc.set_axis(fc.index.strftime("%a %d %b")).rename_axis("Day")
report = f"""# Forecast report

## Data and treatment
Hourly counts, {START} to 2026-11-30, with {missing} missing hours.

- **No imputation of counts:** a missing hour is not zero traffic, and filled values would be invented actuals.
- **Days under 23 valid hours are dropped as daily totals:** partial sums look falsely low, while 23 keeps the spring clock-change day.

## Choices
- **Metric:** MAE is in crossings per day, so it is easy to read; WAPE adds a relative view. It is averaged over windows.
- **Windows:** 7 days matches the forecast length. They do not overlap and move forward in time, with refitting each time.
- **Selection:** lowest MAE on November and December dates, the season closest to the forecast.

## Leakage controls
- Each model is fitted only on data before its test window; there is no random split.
- Lags are at least 7 days old. Ridge's fill values for missing lags come from training rows only.
- Seasonal naive carries forward training values only. No scaler is used.
- Calendar features, including holidays, are known in advance.

## Baseline comparison
Baseline is seasonal naive (the same weekday one week earlier). Negative "vs baseline" means lower error.
Nov-Dec windows scored: {nd.window.nunique()}; all windows: {bt.window.nunique()}.

{table(scores.rename_axis("Model"))}

{verdict}

## 7-day forecast
{table(fc_md)}

![](charts/6_forecast.png)

## Limitations
- No weather inputs, so storms cannot be anticipated.
- The same windows select the model and report its error, so that error may be optimistic.
- Early windows have less than one year of training data.
- The 80% range is approximate: it comes from past Nov-Dec errors and its coverage was not tested separately.
"""
# report content is covered by task2_report.md

# ---------- Excel dashboard ----------
wb = Workbook(); dash = wb.active; dash.title = "Dashboard"
data = wb.create_sheet("Data")
data.append(["Year", "DayType", "Hour", "West", "East", "Hours"])
ok = df.dropna()
g = ok.groupby([ok.index.year, np.where(ok.index.dayofweek >= 5, "Weekend", "Weekday"),
                ok.index.hour]).agg(West=("West", "sum"), East=("East", "sum"),
                                    n=("Total", "size"))
for (y, typ, hr), r in g.iterrows():
    data.append([str(y), typ, int(hr), float(r.West), float(r.East), int(r.n)])
n = data.max_row
days = wb.create_sheet("Daily")
days.append(["Year", "Month", "Date", "Total"])
for date, v in daily.dropna().items():
    days.append([str(date.year), date.month, date.date(), float(v)])
    days.cell(days.max_row, 3).number_format = "yyyy-mm-dd"
m = days.max_row

bold = Font(name="Arial", bold=True)
dash["A1"] = "Fremont Bridge Dashboard"; dash["A1"].font = Font(name="Arial", size=18, bold=True)
years = ["All"] + [str(y) for y in sorted(df.index.year.unique())]
for cell, label, opts, ref in [("B3", "Year", years, "A3"),
                               ("B4", "Day type", ["All", "Weekday", "Weekend"], "A4")]:
    dash[ref] = label; dash[cell] = "All"
    dash[cell].fill = PatternFill("solid", fgColor="FFFF00")
    dv = DataValidation(type="list", formula1=f'"{",".join(opts)}"')
    dash.add_data_validation(dv); dv.add(cell)
dash["C3"] = "Pick from the yellow cells. Day type applies to the hourly chart and total."

yr = 'IF($B$3="All","*",$B$3)'; ty = 'IF($B$4="All","*",$B$4)'
crit = f"Data!$A$2:$A${n},{yr},Data!$B$2:$B${n},{ty}"
dash["A6"] = "Crossings (valid hours)"
dash["B6"] = f"=SUMIFS(Data!$D$2:$D${n},{crit})+SUMIFS(Data!$E$2:$E${n},{crit})"
dash["B6"].number_format = "#,##0"
dash["A8"], dash["B8"], dash["C8"] = "Hour", "West", "East"
for hr in range(24):
    r = 9 + hr; dash.cell(r, 1, hr)
    hc = f"{crit},Data!$C$2:$C${n},$A{r}"
    for col, src in ((2, "D"), (3, "E")):
        dash.cell(r, col, f"=IFERROR(SUMIFS(Data!${src}$2:${src}${n},{hc})/"
                          f"SUMIFS(Data!$F$2:$F${n},{hc}),0)").number_format = "0"
dash["A34"], dash["B34"] = "Month", "Avg per day"
for mo in range(1, 13):
    r = 34 + mo; dash.cell(r, 1, mo)
    dash.cell(r, 2, f"=IFERROR(AVERAGEIFS(Daily!$D$2:$D${m},Daily!$A$2:$A${m},{yr},"
                    f"Daily!$B$2:$B${m},$A{r}),0)").number_format = "#,##0"
dash["A49"], dash["B49"], dash["C49"], dash["D49"] = "Forecast date", "Forecast", "Lower 80", "Upper 80"
for i, (date, row) in enumerate(fc.iterrows()):
    vals = [date.strftime("%d %b"), *map(float, row)]
    for c, v in enumerate(vals, 1):
        dash.cell(50 + i, c, v)
for r in (3, 4, 6, 8, 34, 49):
    for c in dash[r][:4]:
        c.font = bold

def add(chart_obj, title, first, last, c1, c2, anchor):
    chart_obj.title, chart_obj.width, chart_obj.height = title, 20, 8
    chart_obj.add_data(Reference(dash, min_col=c1, max_col=c2, min_row=first,
                                 max_row=last), titles_from_data=True)
    chart_obj.set_categories(Reference(dash, min_col=1, min_row=first + 1, max_row=last))
    chart_obj.roundedCorners = False
    chart_obj.title.overlay = False; chart_obj.legend.overlay = False
    chart_obj.x_axis.delete = False; chart_obj.y_axis.delete = False
    for s in chart_obj.series:
        s.smooth = False
    dash.add_chart(chart_obj, anchor)

add(LineChart(), "Average crossings by hour and sidewalk", 8, 32, 2, 3, "F6")
add(BarChart(), "Average daily crossings by month", 34, 46, 2, 2, "F23")
add(LineChart(), "7-day forecast with 80% range", 49, 56, 2, 4, "F40")
dash.column_dimensions["A"].width = 24
for c in "BCD":
    dash.column_dimensions[c].width = 13

sheet = wb.create_sheet("Model_Scores"); sheet.append(["Model", *scores.columns])
for name, r in scores.iterrows():
    sheet.append([name, *map(float, r)])
sheet.column_dimensions["A"].width = 30
for c in "BCDE":
    sheet.column_dimensions[c].width = 18
path = OUT / "Fremont_Dashboard.xlsx"
try:
    wb.save(path)
except PermissionError:
    path = OUT / f"Fremont_Dashboard_{pd.Timestamp.now():%H%M%S}.xlsx"
    wb.save(path)
print("\nSaved dashboard and task1_report.md in", OUT)

# ---------- Task 2 report ----------
def md(header, rows):
    lines = ["| " + " | ".join(header) + " |", "|---" * len(header) + "|"]
    return "\n".join(lines + ["| " + " | ".join(map(str, r)) + " |" for r in rows])

# Actuals for the forecast week: read only now, after all modelling, for display
when = pd.to_datetime(raw[d], format="%m/%d/%Y %I:%M:%S %p", errors="coerce")
val = pd.to_numeric(raw[t].astype(str).str.replace(",", ""), errors="coerce")
later = pd.Series(val.to_numpy(), index=when)[when.notna().to_numpy()]
later = later[~later.index.duplicated()].reindex(
    pd.date_range(END, periods=H * 24, freq="h"))
actual = later.resample("D").sum(min_count=1)
actual[later.resample("D").count() < 23] = np.nan

naive = pd.Series(seasonal_naive(daily, future), index=future)
fc_rows = [[f"{x.day} {x:%b}", f"{x:%a}", f"{fc.Forecast[x]:,.0f}", f"{naive[x]:,.0f}",
            f"{fc.Lower_80[x]:,.0f}-{fc.Upper_80[x]:,.0f}",
            "n/a" if pd.isna(actual[x]) else f"{actual[x]:,.0f}"] for x in future]

plt.figure(figsize=(10, 4))
plt.plot(daily.iloc[-56:], label="Actual (last 8 weeks)")
plt.plot(fc.Forecast, marker="o", label=best)
plt.plot(naive, ls="--", label="Seasonal naive")
plt.fill_between(future, fc.Lower_80, fc.Upper_80, alpha=0.25, label="Approx. 80% interval")
if actual.notna().any():
    plt.plot(actual, "ko", label="Later actuals")
plt.ylabel("Bikes per day"); plt.legend(fontsize=8); plt.xticks(rotation=30)
plt.tight_layout(); plt.savefig(CH / "t2_forecast.png", dpi=150); plt.close()

# Errors on every backtest window: chosen model against baseline
pick = list(dict.fromkeys([best, "Seasonal naive"]))
sub = bt[bt.model.isin(pick)]
fig, ax = plt.subplots(1, 2, figsize=(10, 3.5))
for a, key, title in [(ax[0], sub.date.dt.dayofweek, "MAE by weekday (0 = Mon)"),
                      (ax[1], sub.date.dt.month, "MAE by month")]:
    sub.groupby([key, "model"]).abs_err.mean().unstack().plot(kind="bar", ax=a, title=title)
    a.set_xlabel(""); a.legend(fontsize=7)
plt.tight_layout(); plt.savefig(CH / "t2_errors.png", dpi=150); plt.close()

def gain_on(mask):
    m = bt[mask].groupby("model").abs_err.mean()
    return 100 * (1 - m[best] / m["Seasonal naive"])
is_we = bt.date.dt.dayofweek >= 5

mine = bt[bt.model == best].reset_index(drop=True)
by_month = 100 * mine.groupby(mine.date.dt.month).abs_err.sum() / mine.groupby(
    mine.date.dt.month).actual.sum()
worst = mine.loc[mine.abs_err.nlargest(3).index]
worst_rows = [[f"{r.date:%d %b %Y}", f"{r.actual:,.0f}", f"{r.pred:,.0f}",
               "yes" if r.date in holidays else "no"] for r in worst.itertuples()]

# Is there an odd day in the last week, which lag-based forecasts copy forward?
prior = daily.iloc[-35:-7]
typical = prior.groupby(prior.index.dayofweek).median()
last = daily.iloc[-7:].dropna()
dev = last / typical.reindex(last.index.dayofweek).to_numpy() - 1
odd_day = dev.abs().idxmax()
odd_note = (f"In the last week of training data, {odd_day:%a %d %b} was {dev[odd_day]:+.0%} "
            f"against its recent weekday median"
            + (" (a US federal holiday)" if odd_day in holidays else "")
            + ". Seasonal naive copies that day straight into the forecast; "
              "models using lags can be affected too.")

nov = daily["2026-11-01":"2026-11-30"]
def split(s, weekend_days):
    return s[(s.index.dayofweek >= 5) == weekend_days].mean()
implies = []
for label, flag in [("Weekdays", False), ("Weekends", True)]:
    f_avg, n_avg = split(fc.Forecast, flag), split(nov, flag)
    past = [split(daily[f"{y}-12-01":f"{y}-12-07"], flag)
            / split(daily[f"{y}-11-01":f"{y}-11-30"], flag) - 1 for y in (2023, 2024, 2025)]
    implies.append([label, f"{f_avg:,.0f}", f"{n_avg:,.0f}", f"{f_avg / n_avg - 1:+.0%}",
                    ", ".join(f"{p:+.0%}" for p in past)])

naive_mae = scores.loc["Seasonal naive", "MAE Nov-Dec"]
score_rows = [[m, f"{r['MAE Nov-Dec']:,.0f}", f"{r['MAE Nov-Dec'] / naive_mae:.2f}"]
              for m, r in scores.iterrows()]
cut = scores.loc[best, "vs baseline %"]
core = (f"{best} cut average error by {-cut:.0f}% against seasonal naive on Nov-Dec windows. "
        f"Across all windows, error reduction against the baseline was {gain_on(~is_we):.0f}% on weekdays "
        f"and {gain_on(is_we):.0f}% on weekends (negative means higher error)."
        if cut < 0 else
        "No model beat seasonal naive on Nov-Dec windows, so last week is the best guide found here.")

task2 = f"""# Task 2: 7-day forecast, 1-7 December 2026

## Method
Only the Total column (with its timestamps) is used, summed to daily crossings. Days with fewer than 23 valid hours are left out.
Models: seasonal naive (same weekday last week), 4-week weekday average, SARIMA (1,0,1)(0,1,1,7) on log counts, and Ridge and gradient boosting with 7 to 28 day lags and calendar features.
Validation: non-overlapping 7-day rolling-origin windows, refitted each time on earlier data only, with no random split. The model with the lowest Nov-Dec MAE is selected.

## 1. Forecast
{md(["Date", "Weekday", best, "Seasonal naive", "80% interval", "Actual"], fc_rows)}

![](charts/t2_forecast.png)

## 2. Model versus baseline
{md(["Model", "MAE (bikes/day)", "Relative MAE"], score_rows)}

{core}
Relative MAE is each model's MAE divided by seasonal naive's on the same {nd.window.nunique()} windows
(a MASE-style score, not the textbook in-sample MASE).

## 3. Where it can't be trusted
![](charts/t2_errors.png)

Relative error (WAPE) is highest in month {by_month.idxmax()} at {by_month.max():.0f}%;
December is {by_month.get(12, np.nan):.0f}%. The three largest misses:

{md(["Date", "Actual", "Forecast", "Holiday"], worst_rows)}

Weather is not in the data, so it cannot be confirmed or ruled out as a cause.
{odd_note}

## 4. What the forecast implies
{md(["Days", "Forecast avg", "Nov 2026 avg", "Difference", "Early Dec vs Nov, 2023/24/25"], implies)}

## 5. Choices and limitations
- **Metric:** MAE, because it reads directly in bikes per day.
- **Training window:** everything from January 2023, to include as many yearly cycles as possible. Shorter windows were not tested.
- **Missing hours:** {missing} left unfilled; days under 23 valid hours are excluded from daily totals, so models learn from slightly fewer days.
- **Limits:** the model was selected on the windows that report its error, and interval coverage was not tested separately.
- **Next steps:** weather data (outside this brief), richer holiday flags, or an hourly model.
"""
(OUT / "task2_report.md").write_text(task2, encoding="utf-8")
print("Saved outputs/task2_report.md")