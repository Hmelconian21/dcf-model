#!/usr/bin/env python3
"""
nitrogen_tracker.py

Tracks the market drivers behind CF Industries' margins in one table, and
checks them against the levels the current share price implies (see
cf_normalized_dcf.py):

  - US vs. European natural gas (Henry Hub vs. Dutch TTF) and the spread
    between them -- European producers set the global nitrogen price, so the
    spread is CF's cost advantage
  - Urea futures (US Gulf), the most liquid nitrogen price
  - Corn, and how many bushels it takes to buy a ton of urea (farmer
    affordability -- high ratios mean demand pushback)
  - CF's own realized selling prices, from cf_realized_prices.csv

Market data is from yfinance; each run appends a row to
nitrogen_tracker_log.csv so you can see the trend between quarters.

UPDATE EACH QUARTER: add a row to cf_realized_prices.csv from CF's earnings
release ("average selling price per product ton" by segment, and "cost of
natural gas used for production in cost of sales" per MMBtu).

USAGE
-----
    python3 cf-industries/nitrogen_tracker.py
    python3 cf-industries/nitrogen_tracker.py --history     # adds 12 monthly closes per series
    python3 cf-industries/nitrogen_tracker.py --no-log      # don't append to the log

Educational tool, not investment advice.
"""

import argparse
import csv
import logging
import os
from datetime import date

import yfinance as yf

logging.getLogger("yfinance").setLevel(logging.CRITICAL)

HERE = os.path.dirname(os.path.realpath(__file__))
REALIZED_FILE = os.path.join(HERE, "cf_realized_prices.csv")
LOG_FILE = os.path.join(HERE, "nitrogen_tracker_log.csv")

MMBTU_PER_MWH = 3.412
MMBTU_PER_TON_AMMONIA = 33      # rule of thumb for gas feedstock + fuel per metric ton of ammonia

# Thesis check: set from cf_normalized_dcf.py's implied operating margin at a
# 9% discount rate, matched to the year CF last earned that margin and the
# realized ammonia price it got that year. Refresh after each quarterly rerun.
AMMONIA_THESIS_FLOOR = 328      # 2018 realized ammonia; implied margin 16.3-18.6% (Dec 2026) is closest to 2018's 17.3%

SERIES = {
    # key: (yfinance ticker, label, unit)
    "hh": ("NG=F", "Henry Hub gas (US)", "$/MMBtu"),
    "ttf": ("TTF=F", "TTF gas (Europe)", "$/MMBtu"),
    "urea": ("UFV=F", "Urea, US Gulf futures*", "$/short ton"),
    "corn": ("ZC=F", "Corn futures", "$/bushel"),
    "cf": ("CF", "CF Industries stock", "$/share"),
}
LOOKBACKS = {"1M": 21, "3M": 63, "1Y": 252}  # trading days


# --------------------------------------------------------------------------
# Data
# --------------------------------------------------------------------------

def daily_closes(ticker, period="5y"):
    hist = yf.Ticker(ticker).history(period=period)
    closes = hist["Close"].dropna()
    closes.index = closes.index.tz_localize(None).normalize()
    return closes


def load_series():
    """Daily closes per series, in the units shown in SERIES."""
    raw = {k: daily_closes(t) for k, (t, _, _) in SERIES.items()}
    eurusd = daily_closes("EURUSD=X")
    # TTF trades in EUR/MWh -> $/MMBtu at each day's exchange rate
    raw["ttf"] = (raw["ttf"] * eurusd.reindex(raw["ttf"].index, method="ffill") / MMBTU_PER_MWH).dropna()
    raw["corn"] = raw["corn"] / 100  # quoted in cents per bushel
    aligned = raw["ttf"].index.intersection(raw["hh"].index)
    raw["spread"] = (raw["ttf"].loc[aligned] - raw["hh"].loc[aligned])
    aligned = raw["urea"].index.intersection(raw["corn"].index)
    raw["bu_per_ton"] = raw["urea"].loc[aligned] / raw["corn"].loc[aligned]
    return raw


def load_realized():
    try:
        with open(REALIZED_FILE, newline="") as f:
            rows = list(csv.DictReader(f))
    except FileNotFoundError:
        return []
    for r in rows:
        for k in ("ammonia", "urea", "uan", "gas_cost_mmbtu"):
            r[k] = float(r[k]) if r.get(k) else None
    return sorted(rows, key=lambda r: r["end_date"])


# --------------------------------------------------------------------------
# Display
# --------------------------------------------------------------------------

LABELS = {**{k: (label, unit) for k, (_, label, unit) in SERIES.items()},
          "spread": ("TTF minus Henry Hub", "$/MMBtu"),
          "bu_per_ton": ("Corn bushels per ton urea", "bu")}
ORDER = ["hh", "ttf", "spread", "urea", "corn", "bu_per_ton", "cf"]
SHORT = {"hh": "HenryHub", "ttf": "TTF", "spread": "Spread", "urea": "Urea", "corn": "Corn",
         "bu_per_ton": "Bu/ton", "cf": "CF"}


def change(series, days):
    if len(series) <= days:
        return None
    then = series.iloc[-1 - days]
    return (series.iloc[-1] - then) / abs(then) if then else None


def fmt_pct(x):
    return "n/a" if x is None else f"{x * 100:+.0f}%"


def print_market(data):
    print(f"{'MARKET DRIVERS':<28}{'Latest':>10}{'1M':>7}{'3M':>7}{'1Y':>7}{'5Y low':>9}{'5Y high':>9}  Unit")
    print("-" * 92)
    for key in ORDER:
        s = data[key]
        label, unit = LABELS[key]
        row = f"{label:<28}{s.iloc[-1]:>10,.2f}"
        row += "".join(f"{fmt_pct(change(s, d)):>7}" for d in LOOKBACKS.values())
        row += f"{s.min():>9,.2f}{s.max():>9,.2f}  {unit}"
        print(row)
    print(f"  (as of {max(data[k].index[-1] for k in ORDER).date()})")

    advantage = data["spread"].iloc[-1] * MMBTU_PER_TON_AMMONIA
    print(f"\n  CF's gas cost advantage vs. a European producer: ~${advantage:,.0f} per ton of ammonia")
    print(f"  (spread x ~{MMBTU_PER_TON_AMMONIA} MMBtu of gas per ton -- a rule of thumb, not CF's disclosed usage)")


def print_realized(realized):
    if not realized:
        print(f"\nNo realized prices found -- add rows to {os.path.basename(REALIZED_FILE)}.")
        return
    print(f"\nCF REALIZED SELLING PRICES ($ per product ton, from {os.path.basename(REALIZED_FILE)})")
    print("-" * 92)
    print(f"{'Period':<10}{'Ammonia':>9}{'Urea':>7}{'UAN':>7}{'Gas $/MMBtu':>13}  Source")
    f = lambda x, w, d=0: f"{x:>{w},.{d}f}" if x is not None else f"{'—':>{w}}"
    for r in realized:
        print(f"{r['period']:<10}{f(r['ammonia'], 9)}{f(r['urea'], 7)}{f(r['uan'], 7)}"
              f"{f(r['gas_cost_mmbtu'], 13, 2)}  {r['source']}")

    stale_days = (date.today() - date.fromisoformat(realized[-1]["end_date"])).days
    if stale_days > 135:
        print(f"\n  ⚠ Latest row ends {realized[-1]['end_date']} ({stale_days} days ago) -- "
              f"a newer quarter has likely been reported.")


def print_thesis(data, realized):
    print("\nTHESIS CHECK")
    print("-" * 92)
    latest = next((r for r in reversed(realized) if r["ammonia"]), None)
    if latest:
        cushion = latest["ammonia"] / AMMONIA_THESIS_FLOOR - 1
        status = "above" if cushion >= 0 else "BELOW"
        print(f"  CF realized ammonia ({latest['period']}): ${latest['ammonia']:,.0f}/ton -- {cushion:+.0%}, "
              f"{status} the ~${AMMONIA_THESIS_FLOOR} level the share price implies")
    print(f"  Gas spread: ${data['spread'].iloc[-1]:.2f}/MMBtu "
          f"(5-yr range ${data['spread'].min():.2f} to ${data['spread'].max():.2f}). "
          f"A narrowing spread squeezes CF's margin even if nitrogen prices hold.")
    bu = data["bu_per_ton"]
    pctile = (bu < bu.iloc[-1]).mean()
    print(f"  Affordability: {bu.iloc[-1]:.0f} bushels of corn per ton of urea, higher than "
          f"{pctile:.0%} of the last 5 years -- high readings tend to cut application rates.")


def print_history(data):
    print("\nMONTHLY CLOSES (last 12 months)")
    print("-" * 92)
    monthly = {k: data[k].resample("ME").last().iloc[-12:] for k in ORDER}
    months = monthly["hh"].index
    print(f"{'Month':<10}" + "".join(f"{SHORT[k]:>12}" for k in ORDER))
    for m in months:
        print(f"{m.strftime('%Y-%m'):<10}" + "".join(
            f"{monthly[k].get(m, float('nan')):>12,.2f}" for k in ORDER))


def append_log(data):
    is_new = not os.path.exists(LOG_FILE)
    with open(LOG_FILE, "a", newline="") as f:
        w = csv.writer(f)
        if is_new:
            w.writerow(["date"] + ORDER)
        w.writerow([date.today().isoformat()] + [round(float(data[k].iloc[-1]), 4) for k in ORDER])


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="Track nitrogen-market drivers for CF Industries.")
    parser.add_argument("--history", action="store_true", help="Also print 12 monthly closes per series.")
    parser.add_argument("--no-log", action="store_true", help=f"Don't append to {os.path.basename(LOG_FILE)}.")
    args = parser.parse_args()

    data = load_series()
    realized = load_realized()

    print("=" * 92)
    print("CF INDUSTRIES — NITROGEN MARKET TRACKER".center(92))
    print("=" * 92)
    print_market(data)
    print_realized(realized)
    print_thesis(data, realized)
    if args.history:
        print_history(data)

    if not args.no_log:
        append_log(data)
        print(f"\nAppended today's readings to {os.path.basename(LOG_FILE)}.")
    print("\n* UFV=F has no metadata in yfinance; its history matches CME's urea (granular) FOB US Gulf contract.")
    print("Educational tool, not investment advice.")


if __name__ == "__main__":
    main()
