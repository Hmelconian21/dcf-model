# DCF Model

A two-stage discounted cash flow model that values any ticker from live yfinance data. It estimates its own WACC, tapers growth down to a terminal rate, prints a sensitivity grid of fair values, and can run in reverse to find the growth rate the current price implies.

## Sample output

`python3 dcf.py MSFT --sensitivity`, run on 2026-10-07 (trimmed):

```
Using as base (3-yr average): $70,889,666,667
  FCF growth rate used:     4.0%  (historical CAGR: 4.0%)
  Analyst forward estimate: 31.7%  (cross-check only, not used automatically)  <- differs meaningfully from historical CAGR, worth digging into why
  Discount rate used:       10.0%  (estimated WACC)
  Cost of debt:             7.6%  (from actual interest expense / debt)
  Debt used (net debt/WACC): $40,294,000,000  (long-term + current debt from latest quarter's balance sheet (excludes lease liabilities))

  IMPLIED FAIR VALUE:     $140.87
  CURRENT PRICE:          $528.75
  IMPLIED DOWNSIDE:        -73.4%

SENSITIVITY: IMPLIED FAIR VALUE PER SHARE
  Growth \ Disc       8.0%       9.0%      10.0%      11.0%      12.0%
           0.0%    $174.32    $148.14    $128.99    $114.37    $102.84
           4.0%    $190.84    $161.98    $140.87    $124.76    $112.05
           8.0%    $208.46    $176.74    $153.53    $135.82    $121.86
```

## What it does

- **Base free cash flow:** operating cash flow minus capex, averaged over the last 3 fiscal years to smooth out one-off years. `--use-latest-fcf` uses the most recent year instead, and `--ttm` uses the trailing twelve months: the last 4 quarters of operating cash flow minus capex. With `--ttm` the model lists the quarters it summed and the latest quarter-end date. It warns when that quarter ended more than 4 months ago, since yfinance can lag a company's latest report, and it falls back to the annual base if a quarter is missing.
- **Tapered growth:** starts at the company's historical FCF growth rate (CAGR), or 8% when there isn't enough history, and steps down linearly to a 2.5% terminal rate over 5 years. Wall Street's forward estimate is printed as a cross-check and flagged when it differs by more than 10 points.
- **Estimated WACC:** cost of equity is a 4.5% risk-free rate plus beta × a 5% equity risk premium. Cost of debt is interest expense ÷ debt from the same fiscal year, with an assumed 21% tax rate. Debt excludes lease liabilities. `--beta` overrides the reported beta, and `--blume` uses the Blume adjustment (0.67 × raw beta + 0.33), which pulls extreme betas toward the market's 1.0.
- **Sensitivity grid:** a 5×5 table of fair value per share, varying growth by ±2 and ±4 points and the discount rate by ±1 and ±2 points. The model also warns when base FCF is under 1.5% of market cap or negative, where DCF output is unreliable.
- **Reverse DCF:** `--solve-growth` finds the starting growth rate at which fair value equals the current price, holding every other input fixed. It shows the answer at the estimated WACC and at 10% and 12%, with the year-5 FCF that growth implies.

## Example: what growth does NVDA's price imply?

`python3 dcf.py NVDA --use-latest-fcf --solve-growth`, run on 2026-12-08 (trimmed):

```
  Discount rate used:       15.9%  (estimated WACC)
  Beta, raw:                2.32  (reported)
  Estimated WACC:           15.9%  (cost of equity 16.1% at beta 2.32)

REVERSE DCF: STARTING GROWTH RATE IMPLIED BY THE CURRENT PRICE
(solves for the growth that makes fair value = $129.96; tapered to terminal by year 5)
  Discount rate               Implied growth        Year-5 FCF  vs. base
  15.9% (estimated WACC)               83.8%  $523,677,672,733      5.4x
  10.0%                                44.5%  $267,910,670,826      2.8x
  12.0%                                59.2%  $348,983,648,579      3.6x
```

NVDA's reported beta of 2.32 gives a 15.9% WACC, and at that rate the price needs FCF to grow 84% in year 1 and reach 5.4× today's $96.7B by year 5. At 10% the same price needs 44.5%. The answer depends more on the discount rate than on the growth view, so it's worth checking whether a beta that high fits a $3 trillion company. With `--blume`, beta falls to 1.88, the WACC to 13.8%, and the implied growth to 70.9%.

With `--ttm` the base rises to $127.0B, the four quarters to July 31, 2026, and the implied growth falls to 65.7% at the 15.9% WACC and 29.9% at 10%. The run also warned that July 31 was 130 days earlier: NVDA had since reported its October quarter, which yfinance didn't have yet.

## How to run it

Requires Python 3.10+.

```bash
git clone https://github.com/Hmelconian21/dcf-model.git
cd dcf-model
pip install -r requirements.txt

python3 dcf.py MSFT                       # base case
python3 dcf.py MSFT --sensitivity         # add the growth × discount-rate grid
python3 dcf.py MSFT --growth 0.10 --discount-rate 0.09 --terminal-growth 0.03
python3 dcf.py NVDA --use-latest-fcf --solve-growth   # growth the current price implies
python3 dcf.py NVDA --ttm --solve-growth  # same, from trailing-twelve-month FCF
python3 dcf.py NVDA --blume               # WACC from Blume-adjusted beta; --beta 1.6 to override
python3 dcf.py --help                     # all options, incl. --years, --flat-growth
python3 cf-industries/cf_normalized_dcf.py   # CF case study (see cf-industries/README.md)
```

## Case study: CF Industries

[`cf-industries/`](cf-industries/) applies the model to a business where a plain DCF breaks: a nitrogen-fertilizer producer at a cyclical peak. It values CF on normalized operating margins, builds the cash flow that actually reaches shareholders, and runs a reverse DCF to find the margin the share price implies. A companion tracker follows the gas spread, urea and corn prices behind that margin. [Read the case study →](cf-industries/README.md)

*Educational tool, not investment advice.*

Part of a set of Python finance tools — see [Stock Research System](https://github.com/Hmelconian21/Stock-Research-System) and the [live risk dashboard](https://henry-risk-dashboard.streamlit.app).
