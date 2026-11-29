"""
12-month time-series momentum (TSMOM) backtest on SPY.

Rule: at each month-end, hold SPY for the next month if its trailing 12-month
return is positive; otherwise hold cash. Positions are filled at the next
trading day's open, with a 0.1% cost per trade, and results are split into
in-sample (before 2018) and out-of-sample (2018 onwards).

Outputs: metrics_summary.csv, risk_metrics.csv, equity_curve.png
"""

# %% 1 - Configuration
import numpy as np
import pandas as pd
import matplotlib.pyplot as plt
import yfinance as yf

TICKER = "SPY"
START = "1999-01-01"        # extra year so the first 12m signal is valid
LOOKBACK_M = 12             # momentum lookback in months
SLIPPAGE = 0.0010           # 0.1% per trade
COMMISSION = 0.0000         # per-trade % - effectively zero for US ETFs
TC = SLIPPAGE + COMMISSION
OOS_START = "2018-01-01"    # out-of-sample split
ANN = 252                   # daily data -> annualisation factor
print(f"Config OK - cost per trade: {TC:.2%}")

# %% 2 - Data: daily adjusted OPEN and CLOSE (open needed for realistic fills)
raw = yf.download(TICKER, start=START, auto_adjust=True, progress=False)
if raw.empty:
    raise SystemExit("Download failed - Yahoo rate limit. Wait 1 min, re-run.")
if isinstance(raw.columns, pd.MultiIndex):
    raw.columns = raw.columns.get_level_values(0)
px = raw[["Open", "Close"]].copy()
px.columns = ["open", "close"]
o, c = px["open"], px["close"]
print(f"{len(px)} trading days: {px.index[0].date()} -> {px.index[-1].date()}")

# %% 3 - Signal (point-in-time): 12m return at each month's LAST TRADING DAY
# We take the actual final trading date of every month, so every signal
# date genuinely exists in the daily index (no weekend/holiday mismatch).
last_td = c.index.to_series().groupby(c.index.to_period("M")).max()
m_close = c.loc[last_td.values]                       # month-end closes, real dates
mom_m = m_close / m_close.shift(LOOKBACK_M) - 1       # 12-month total return
signal_m = (mom_m > 0)[mom_m.notna()]                 # True = long, False = cash

# Map month-end signal to a DAILY position effective from the NEXT trading
# day (i.e. we trade at the open of the first day after the signal date).
pos = (signal_m.astype(float)
       .reindex(c.index)      # signal dates are real trading days -> exact match
       .ffill()               # hold the position through the following month
       .shift(1)              # effective from the NEXT trading day
       .fillna(0.0))
print(f"Signals computed for {signal_m.notna().sum()} month-ends "
      f"({int(signal_m.sum())} long, {int((~signal_m).sum())} cash)")

# %% 4 - Look-ahead audit: signal uses data up to the signal date only
sample = signal_m.index[-5:-2]                        # three recent complete months
audit_rows = []
for d in sample:
    i = c.index.get_loc(d)                            # d is a real trading day
    nxt = c.index[i + 1] if i + 1 < len(c.index) else pd.NaT
    audit_rows.append({
        "signal_date (last trading day)": d.date(),
        "12m_return_signal": round(float(mom_m.loc[d]), 4),
        "position": "LONG" if signal_m.loc[d] else "CASH",
        "effective_from (next open)": nxt.date() if nxt is not pd.NaT else "n/a",
    })
audit = pd.DataFrame(audit_rows)
print("LOOK-AHEAD AUDIT - signal uses data up to signal_date only;")
print("the position (filled at the OPEN) applies from the NEXT trading day:\n")
print(audit.to_string(index=False))

# %% 5 - Backtest engine with next-open fills
# Day d return decomposition:
#   overnight (prev close -> today's open): earned by YESTERDAY'S position
#   intraday  (open -> close)             : earned by TODAY'S position
co = o / c.shift(1) - 1                               # overnight return
oc = c / o - 1                                        # intraday return
old, new = pos.shift(1).fillna(0), pos
gross = (1 + old * co) * (1 + new * oc) - 1
turnover = pos.diff().abs().fillna(0)
net = (gross - TC * turnover).dropna()
bench = c.pct_change().reindex(net.index)             # buy & hold benchmark
print(f"Backtest days: {len(net)} | Round-trip trades: {int(turnover.sum() / 2)}")


# %% 6 - Performance metrics
def monthly(r):
    try:
        return (1 + r).resample("ME").prod() - 1
    except ValueError:                                # older pandas
        return (1 + r).resample("M").prod() - 1


def perf(r, label):
    r = r.dropna()
    n = len(r)
    eq = (1 + r).cumprod()
    cagr = eq.iloc[-1] ** (ANN / n) - 1
    vol = r.std() * np.sqrt(ANN)
    shrp = r.mean() / r.std() * np.sqrt(ANN) if r.std() > 0 else np.nan
    dwn = r[r < 0].std() * np.sqrt(ANN)
    sort = (r.mean() * ANN) / dwn if dwn > 0 else np.nan
    mdd = (eq / eq.cummax() - 1).min()
    rm = monthly(r)
    rm = rm[rm != 0]                                  # exclude fully-in-cash months
    win = (rm > 0).mean()
    return pd.Series({"CAGR (net)": cagr, "Ann. Vol": vol, "Sharpe": shrp,
                      "Sortino": sort, "Max Drawdown": mdd,
                      "Win Rate (monthly)": win, "Obs (days)": n}, name=label)


is_m = net.index < pd.Timestamp(OOS_START)
oos_m = net.index >= pd.Timestamp(OOS_START)
results = pd.concat([perf(net[is_m], "Strategy IS (2000-2017)"),
                     perf(net[oos_m], "Strategy OOS (2018-)"),
                     perf(net, "Strategy Full"),
                     perf(bench, "Buy & Hold Full")], axis=1).T
print("\n===== PERFORMANCE SUMMARY (net of costs) =====")
print(results.round(4).to_string())
print(f"\nTime in market: {pos.reindex(net.index).mean():.1%}")
results.round(6).to_csv("metrics_summary.csv")

# %% 7 - VaR / CVaR on monthly returns
net_m, bench_m = monthly(net), monthly(bench)


def var_cvar(r, lvl):
    q = r.quantile(1 - lvl)
    return -q, -r[r <= q].mean()


rows = []
for name, s in [("Strategy", net_m), ("Buy & Hold", bench_m)]:
    for lvl in (0.95, 0.99):
        v, cv = var_cvar(s.dropna(), lvl)
        rows.append({"Portfolio": name, "Level": f"{lvl:.0%}",
                     "Monthly VaR": round(v, 4), "Monthly CVaR": round(cv, 4)})
risk = pd.DataFrame(rows)
print("\n===== HISTORICAL VaR / CVaR (monthly) =====")
print(risk.to_string(index=False))
risk.to_csv("risk_metrics.csv", index=False)

# %% 8 - Equity curve + drawdown subplot
eq_s, eq_b = (1 + net).cumprod(), (1 + bench.fillna(0)).cumprod()
dd_s = eq_s / eq_s.cummax() - 1
fig, (ax1, ax2) = plt.subplots(2, 1, figsize=(11, 7), sharex=True,
                               gridspec_kw={"height_ratios": [3, 1]})
ax1.plot(eq_s, label="TSMOM (net, next-open fills)", lw=1.6)
ax1.plot(eq_b, label="Buy & hold SPY", lw=1.2, alpha=0.8)
ax1.axvline(pd.Timestamp(OOS_START), color="grey", ls="--", lw=1)
ax1.set_yscale("log")
ax1.set_ylabel("Growth of $1 (log)")
ax1.set_title("12-month time-series momentum on SPY: net of costs, next-open fills")
ax1.legend()
ax2.fill_between(dd_s.index, dd_s, 0, color="firebrick", alpha=0.5)
ax2.set_ylabel("Drawdown")
ax2.set_xlabel("Date")
plt.tight_layout()
plt.savefig("equity_curve.png", dpi=150)
plt.show()
print("Saved: equity_curve.png, metrics_summary.csv, risk_metrics.csv")
