# 12-Month Time-Series Momentum Backtest on SPY

A Python backtest of a simple rules-based trend-following strategy on the SPDR S&P 500 ETF (SPY), 2000–2026. It tests whether time-series momentum (Moskowitz, Ooi and Pedersen, 2012) improves risk-adjusted returns compared with buy-and-hold, after transaction costs and with an out-of-sample test.

## Strategy

- **Signal:** at the last trading day of each month, compute SPY's trailing 12-month return.
- **Rule:** if the return is positive, hold SPY for the next month (long); otherwise hold cash (flat).
- **Execution:** the position starts at the **next trading day's open**, so the signal never uses information that was not available at the time (no look-ahead bias).
- **Costs:** 0.1% slippage per trade, a deliberately conservative assumption.
- **Validation:** in-sample 2000–2017, out-of-sample from January 2018. The only parameter is the fixed 12-month lookback, so nothing is fitted or optimised.

## Results (net of costs)

| Portfolio | CAGR | Ann. vol | Sharpe | Sortino | Max drawdown | Monthly win rate |
|---|---|---|---|---|---|---|
| Strategy, in-sample (2000–2017) | 7.01% | 12.08% | 0.62 | 0.68 | −18.74% | 67.7% |
| Strategy, out-of-sample (2018–) | 10.84% | 17.29% | 0.68 | 0.74 | −33.72% | 66.3% |
| Strategy, full sample | 8.18% | 13.90% | 0.64 | 0.68 | −33.72% | 67.2% |
| Buy and hold, full sample | 8.70% | 19.26% | 0.53 | 0.68 | −55.19% | 63.3% |

The strategy was in the market 75.0% of the time and made 8 round trips over the full sample.

**Main findings**
- Risk-adjusted performance improved: Sharpe 0.64 vs 0.53, and the maximum drawdown fell from −55.2% to −33.7%.
- The cost was about 0.5% a year in return (8.18% vs 8.70% CAGR).
- The strategy avoided most of the 2000–2002 and 2008 bear markets.
- The out-of-sample Sharpe (0.68) was similar to in-sample (0.62), which suggests the result is not just overfitting.

*These figures come from the run documented in my MSc coursework report. Yahoo Finance data is revised over time, so a fresh run will give slightly different numbers.*

## Limitations

- **Single asset:** only SPY was tested, so the result may not generalise to other markets.
- **Slow signal:** a monthly 12-month signal reacts slowly to fast crashes, as in March 2020.
- **Sharpe below 1.0:** a Sharpe of 0.64 is an improvement on buy-and-hold but not a high absolute figure.
- **Backtest risk:** backtested Sharpe ratios tend to be overstated (Harvey and Liu, 2015). Not optimising parameters reduces this risk but does not remove it.
- **Education only:** this is not investment advice.

## How to run

```bash
git clone https://github.com/<your-username>/spy-momentum-backtest.git
cd spy-momentum-backtest
python -m venv .venv
source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
python momentum_backtest.py
```

The script downloads data from Yahoo Finance through `yfinance`, prints a look-ahead audit and the performance tables, and saves:

- `metrics_summary.csv`: performance table
- `risk_metrics.csv`: monthly historical VaR and CVaR (95% and 99%)
- `equity_curve.png`: strategy vs buy-and-hold growth of $1, with a drawdown panel

## Files

| File | Purpose |
|---|---|
| `momentum_backtest.py` | Full backtest: data, signal, look-ahead audit, engine, metrics, VaR/CVaR, chart |
| `requirements.txt` | Python dependencies |

## Reference

Moskowitz, T.J., Ooi, Y.H. and Pedersen, L.H. (2012) "Time series momentum", *Journal of Financial Economics*, 104(2), pp. 228–250.

## Author

Emtiaz Emon, MSc Fintech and Trading (Merit), University of Sunderland in London. [LinkedIn URL]
