# 📊 Market Neutral Statistical Arbitrage Engine

🔗 Live Interactive Dashboard: https://market-neutral-statistical-arbitrage.streamlit.app/

A market-neutral statistical arbitrage research engine built in Python. It scans 50 large-cap US stocks (1,225 possible pairs), identifies cointegrated pairs using the Engle-Granger two-step method, and generates mean-reversion trading signals based on rolling Z-scores.

The interactive dashboard is built with Streamlit and Plotly, providing a dark-mode UI to visualize normalized prices, stationary spreads, and exact execution points.

## 🚀 Features

- Vectorized Screener: Uses fast correlation matrix filtering to reduce 1,225 possible pairs to highly correlated assets in milliseconds.
- Cointegration Testing: Implements the Engle-Granger two-step method (OLS regression + Augmented Dickey-Fuller test) to find stationary spreads.
- Ornstein-Uhlenbeck Half-Life: Calculates the half-life of mean reversion to filter out pairs that tie up capital for too long (only keeps 1-30 days).
- Dynamic Z-Score Signals: Generates Long/Short spread signals when the Z-score crosses +2 or -2, and exits when |Z| falls below 0.5.
- Interactive Dashboard: A 3-panel Plotly chart inside a Streamlit app that visualizes:
  1. Normalized Prices (Asset A vs Asset B)
  2. The Stationary Spread (with rolling mean)
  3. The Z-Score Action Chart (with exact entry/exit markers)

## 📂 Project Structure

statarb-engine/
├── engine.py             # Main backend logic (data fetch, screening, analytics)
├── app.py                # Streamlit interactive dashboard
├── backtest.py           # Out-of-sample backtest (formation / trading split)
├── prices.csv            # Generated dataset of aligned asset prices
├── leaderboard.csv       # Generated list of top cointegrated pairs
├── requirements.txt      # Python dependencies
└── README.md             # Project documentation

## 🛠️ Installation & Usage

1. Clone the repository:
   git clone https://github.com/riteshthakur15102006-art/statarb-engine.git
   cd statarb-engine

2. Install dependencies:
   pip install -r requirements.txt

3. Run the Engine (Generates Data):
   python engine.py
   (This will download data for 2022-2023, run the cointegration tests, and save prices.csv and leaderboard.csv.)

4. Launch the Dashboard:
   streamlit run app.py

## 📈 How the Strategy Works (Market Neutral)

The core philosophy is Market Neutrality. We do not care if the S&P 500 goes up or down. We only care that the mathematical spread between two assets reverts to its historical mean.

The Spread:
We find the hedge ratio (Beta) using OLS regression:
Spread = Price(Y) - [Beta * Price(X) + Alpha]

The Signals:
We calculate a rolling Z-score of the spread over a 30-day window:
- Z-Score > +2.0: Short the Spread (Short Asset Y, Long Asset X)
- Z-Score < -2.0: Long the Spread (Long Asset Y, Short Asset X)
- |Z-Score| < 0.5: Exit both positions.

## 📊 Out-of-Sample Results

`engine.py` fits the hedge ratio and runs the cointegration test on the same data it then plots signals on, so those signals contain look-ahead bias. `backtest.py` fixes this with a formation / trading split: pairs are chosen and beta is estimated on **2022 only**, then traded with that frozen beta on **2023**, which the selection never saw. Positions are taken at the close and earn the next day's return; costs are 5 bps per leg per trade.

```bash
python backtest.py --split 2023-01-01 --cost-bps 5
```

Pairs selected on 2022 data: ACN-MSFT, GOOGL-MSFT, MA-V (equal-weight portfolio).

| Metric | In-sample (2022) | Out-of-sample (2023) |
| --- | --- | --- |
| Total return | 3.4% | 3.7% |
| Sharpe | 1.24 | 0.87 |
| Annual vol | 2.7% | 4.3% |
| Max drawdown | -2.4% | -3.3% |
| Trades | 35 | 44 |

Out of sample by pair: GOOGL-MSFT +11.6% (Sharpe 1.33), MA-V +1.3% (0.44), ACN-MSFT -1.8% (-0.19).

**How to read this honestly**

- Sharpe falls from 1.24 to 0.87 out of sample, which is the expected decay once look-ahead is removed.
- Almost all of the 2023 profit comes from one pair (GOOGL-MSFT). With 3 pairs and 44 trades, the result is not statistically significant.
- Returns are low because capital sits idle when no pair is in a trade; the volatility is low for the same reason.
- 15 correlated pairs were tested at p < 0.05, so some selections may be false positives (multiple testing).
- Not modelled: short borrow fees, slippage beyond the flat cost, and survivorship bias in a ticker list chosen in hindsight.

## 🔭 Next Steps

- Kalman-filter hedge ratio instead of a static OLS beta.
- Rolling re-selection of pairs (e.g. re-form every 6 months) over a longer history.
- Validate with purged cross-validation, as in my [CPCV project](https://github.com/riteshthakur15102006-art/Combinatorial-Purge-Cross-Validation---Backtest).

## 📚 Research Papers Behind the Code

This project is deeply rooted in academic research:
1. Engle, R. F., & Granger, C. W. J. (1987). Co-integration and error correction: Representation, estimation, and testing. Econometrica.
2. Gatev, E., Goetzmann, W. N., & Rouwenhorst, K. G. (2006). Pairs trading: Performance of a relative-value arbitrage rule. The Review of Financial Studies.
3. Avellaneda, M., & Lee, J.-H. (2010). Statistical arbitrage in the US equities market. Quantitative Finance.

## ⚠️ Disclaimer

This project is for educational purposes only. It is not financial advice. Past performance does not guarantee future results. Always do your own research before deploying any capital.
