"""
Out-of-sample backtest for the stat-arb engine.

engine.py estimates the hedge ratio and runs the cointegration test on the
same data it generates signals on, so its signals contain look-ahead bias.
This script removes that bias with a formation / trading split:

  1. Formation window: pick pairs and estimate beta/alpha using ONLY this data.
  2. Trading window:   trade those pairs with the frozen beta/alpha on data
                       the selection never saw.

It reports the same metrics for the formation window too, so you can see how
much of the in-sample performance survives out of sample.

Usage:
    python backtest.py                       # uses prices.csv
    python backtest.py --split 2023-01-01 --cost-bps 5
"""

import argparse

import numpy as np
import pandas as pd

from engine import find_correlated_pairs, analyze_pairs

TRADING_DAYS = 252


def pair_returns(prices, stock_a, stock_b, beta, alpha, window=30,
                 entry_z=2.0, exit_z=0.5, cost_bps=5.0):
    """Daily net returns of one pair, trading the spread Y - (beta*X + alpha).

    Position is decided at the close of day t and earns the return of day t+1,
    so there is no same-bar look-ahead. Returns are per unit of gross capital
    (long leg + short leg).
    """
    y, x = prices[stock_a], prices[stock_b]
    spread = y - (beta * x + alpha)
    z = (spread - spread.rolling(window).mean()) / spread.rolling(window).std()

    pos = np.zeros(len(z))
    state = 0
    for i, zi in enumerate(z.values):
        if np.isnan(zi):
            pos[i] = state
            continue
        if state == 0:
            if zi > entry_z:
                state = -1      # short the spread: sell Y, buy X
            elif zi < -entry_z:
                state = 1       # long the spread: buy Y, sell X
        elif abs(zi) < exit_z:
            state = 0
        pos[i] = state
    pos = pd.Series(pos, index=z.index)

    # Dollar hedge: for 1 dollar of Y we hold beta*X/Y dollars of X
    hedge = (beta * x / y).shift(1)
    ry, rx = y.pct_change(), x.pct_change()
    held = pos.shift(1).fillna(0)
    gross = (1 + hedge.abs())
    gross_ret = held * (ry - hedge * rx) / gross

    # Each unit change in position trades both legs; since returns are per unit
    # of gross capital, that costs cost_bps of gross capital.
    trades = pos.diff().abs().fillna(pos.abs())
    cost = trades * cost_bps / 1e4
    net = (gross_ret - cost).fillna(0)
    n_trades = int((pos.diff().fillna(0) != 0).sum())
    return net, n_trades


def metrics(returns, n_trades):
    returns = returns.dropna()
    equity = (1 + returns).cumprod()
    years = len(returns) / TRADING_DAYS
    total = equity.iloc[-1] - 1 if len(equity) else 0.0
    ann_ret = (1 + total) ** (1 / years) - 1 if years > 0 else 0.0
    vol = returns.std() * np.sqrt(TRADING_DAYS)
    sharpe = returns.mean() / returns.std() * np.sqrt(TRADING_DAYS) if returns.std() > 0 else 0.0
    max_dd = (equity / equity.cummax() - 1).min() if len(equity) else 0.0
    active = returns[returns != 0]
    hit = (active > 0).mean() if len(active) else float("nan")
    return {
        "Total return": f"{total:.1%}",
        "Annual return": f"{ann_ret:.1%}",
        "Annual vol": f"{vol:.1%}",
        "Sharpe": f"{sharpe:.2f}",
        "Max drawdown": f"{max_dd:.1%}",
        "Trades": n_trades,
        "Hit rate (active days)": f"{hit:.0%}",
    }


def run_window(prices, leaderboard, **kw):
    """Equal-weight portfolio of all selected pairs over the given prices."""
    rets, trades = [], 0
    for _, row in leaderboard.iterrows():
        r, n = pair_returns(prices, row["Stock_A"], row["Stock_B"],
                            row["Beta"], row["Alpha"], **kw)
        rets.append(r.rename(row["Pair"]))
        trades += n
    if not rets:
        return None, None, 0
    per_pair = pd.concat(rets, axis=1)
    return per_pair.mean(axis=1), per_pair, trades


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--prices", default="prices.csv")
    ap.add_argument("--split", default="2023-01-01",
                    help="first date of the out-of-sample trading window")
    ap.add_argument("--cost-bps", type=float, default=5.0,
                    help="cost per leg per trade, in basis points")
    ap.add_argument("--corr", type=float, default=0.80)
    args = ap.parse_args()

    prices = pd.read_csv(args.prices, index_col=0, parse_dates=True)
    formation = prices[prices.index < args.split]
    trading = prices[prices.index >= args.split]
    print(f"Formation: {formation.index[0].date()} to {formation.index[-1].date()} ({len(formation)} days)")
    print(f"Trading:   {trading.index[0].date()} to {trading.index[-1].date()} ({len(trading)} days)")

    pairs = find_correlated_pairs(formation, threshold=args.corr)
    if not pairs:
        print("No correlated pairs in the formation window.")
        return
    lb = analyze_pairs(formation, pairs)
    if lb.empty:
        print("No cointegrated pairs in the formation window.")
        return
    print("\nPairs selected on formation data only:")
    print(lb[["Pair", "Beta", "ADF_p_value", "Half_Life"]].to_string(index=False))

    # Include the last 30 formation days so the rolling z-score is warm on day 1
    warm = prices[prices.index >= formation.index[-30]]

    ins, _, ins_trades = run_window(formation, lb, cost_bps=args.cost_bps)
    oos, per_pair, oos_trades = run_window(warm, lb, cost_bps=args.cost_bps)
    oos = oos[oos.index >= args.split]
    per_pair = per_pair[per_pair.index >= args.split]

    table = pd.DataFrame({
        "In-sample (formation)": metrics(ins, ins_trades),
        "Out-of-sample (trading)": metrics(oos, oos_trades),
    })
    print(f"\nEqual-weight portfolio, {args.cost_bps:g} bps per leg per trade:")
    print(table.to_string())

    print("\nOut-of-sample by pair:")
    for pair in per_pair.columns:
        r = per_pair[pair]
        s = r.mean() / r.std() * np.sqrt(TRADING_DAYS) if r.std() > 0 else 0.0
        print(f"  {pair:12s} total {((1 + r).prod() - 1):7.1%}   Sharpe {s:5.2f}")

    oos.to_frame("oos_return").to_csv("backtest_oos_returns.csv")
    print("\nSaved daily out-of-sample returns to backtest_oos_returns.csv")


if __name__ == "__main__":
    main()
