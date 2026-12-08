# Case study: CF Industries (CF) through the fertilizer cycle

CF Industries ranked #2 out of the S&P 500 in my [Stock Research System](https://github.com/Hmelconian21/Stock-Research-System) screener on October 7, 2026, and the same run flagged a gross-margin jump in its SEC filings. A cheap-looking cyclical with a sudden margin spike is exactly where a standard DCF misleads, so this folder values CF on *normalized* margins instead.

## Why the generic model doesn't work here

`dcf.py` projects free cash flow from its recent average and its historical growth rate. For a nitrogen producer, both depend on where the cycle is. CF's margins swing with natural-gas costs and global nitrogen prices. Its realized ammonia price went from $271/ton in 2020 to $677/ton in Q2 2026, so recent FCF is a peak-cycle number and its growth rate is meaningless.

## What `cf_normalized_dcf.py` does

- **Normalizes margins.** It values CF under three operating-margin scenarios: trailing twelve months excluding one-off gains, the 2016–2025 average, and the 2019–2025 average. All historical figures come straight from CF's 10-K filings via SEC EDGAR.
- **Builds the cash flow that reaches shareholders,** not just operating cash flow minus capex: after-tax operating profit plus D&A, minus existing-plant capex, minus CF's net share of the Blue Point ammonia joint venture's capex (after partner contributions), minus distributions to noncontrolling interests (mostly CHS's stake in CF Nitrogen), scaled with margins.
- **Runs a reverse DCF.** It solves for the operating margin the current share price implies, then compares that with history. That answers a better question than "what's it worth?": *what does the market already assume?*
- **Tests sensitivity** across discount rates and two capex levels (trailing actual and CF's 2026 guidance), reusing `run_dcf()` from `dcf.py`.

**Finding (December 2026):** at a 9% discount rate, CF's $116.81 share price implies roughly 13–15% operating margins: 12.7% with CF's $550M capex guidance and 15.1% at trailing capex. That's at or below 2020's 15.1%, CF's weakest year since 2017, when realized ammonia averaged $271/ton. Realized ammonia was $568, $677 and $532/ton in the first three quarters of 2026, so the price isn't assuming peak conditions will last. It's closer to assuming a trough.

## What `nitrogen_tracker.py` does

It turns the thesis into indicators to watch:

- **Gas spread:** European (Dutch TTF) minus US (Henry Hub) natural gas. European producers set the global nitrogen price, so the spread is CF's cost advantage, shown in dollars per ton of ammonia.
- **Urea futures** (US Gulf) and **corn**, plus how many bushels of corn it takes to buy a ton of urea. High readings mean farmers start cutting back.
- **CF's realized selling prices** each quarter, from `cf_realized_prices.csv`.
- **A thesis check:** realized ammonia against the ~$300/ton level the share price implies.

Each run appends a row to `nitrogen_tracker_log.csv` to track the trend between quarters.

## Run it

```bash
python3 cf-industries/cf_normalized_dcf.py
python3 cf-industries/cf_normalized_dcf.py --wacc 0.09 --wacc 0.10
python3 cf-industries/nitrogen_tracker.py --history
```

`cf_normalized_dcf.py` reuses the SEC EDGAR helpers from the Stock Research System repo. Clone it next to this one, or set `STOCK_RESEARCH_SYSTEM_DIR` to where it lives, and set `SEC_USER_AGENT_EMAIL` (the SEC requires a contact email on API requests):

```bash
git clone https://github.com/Hmelconian21/Stock-Research-System.git
export SEC_USER_AGENT_EMAIL=you@example.com
```

## Sample output

Run on December 8, 2026, trimmed to recent years and the 9% discount rate:

```
CF — HISTORICAL MARGINS (SEC 10-K)
Year             Revenue   Gross   Oper.     FCF
2018               4.43B   20.7%   17.3%   24.3%
2019               4.59B   25.6%   21.9%   24.0%
2020               4.12B   19.4%   15.1%   22.4%
...
2025               7.08B   38.5%   32.5%   25.4%
TTM 2026-09-30     7.94B   42.5%   41.6%   26.2%

Inputs: TTM revenue $7.94B, tax 18.2%, D&A $904M, one-offs removed $282M
        Blue Point capex $326M - partner contributions $391M = CF net $-65M
        NCI distributions $447M at TTM margin; price $116.81, 146.3M shares, net debt $0.40B

=== WACC 9.0% | existing-plant capex $676M ===
  1. TTM, ex one-offs    op margin 38.0%  NCI dist $ 409M  FCF $ 2.35B  fair value $  250.98 (+115%)
  2a. 2016-2025 avg      op margin 23.4%  NCI dist $ 251M  FCF $ 1.56B  fair value $  165.44 (+42%)
  2b. 2019-2025 avg      op margin 29.6%  NCI dist $ 318M  FCF $ 1.90B  fair value $  201.69 (+73%)
  Operating margin implied by $116.81: 15.1%

=== WACC 9.0% | existing-plant capex $550M ===
  1. TTM, ex one-offs    op margin 38.0%  NCI dist $ 409M  FCF $ 2.48B  fair value $  264.56 (+126%)
  2a. 2016-2025 avg      op margin 23.4%  NCI dist $ 251M  FCF $ 1.69B  fair value $  179.02 (+53%)
  2b. 2019-2025 avg      op margin 29.6%  NCI dist $ 318M  FCF $ 2.02B  fair value $  215.27 (+84%)
  Operating margin implied by $116.81: 12.7%
```

## Limitations

- **Revenue is held at trailing-twelve-month levels,** which reflect cycle-high nitrogen prices. Applying average margins to peak revenue still overstates normalized cash flow, so the scenario fair values lean high. Normalizing revenue (volume × mid-cycle price) would be the next refinement.
- **Blue Point's earnings aren't modeled.** Its construction capex is subtracted, but the plant's cash flows after it starts up (planned for 2029) aren't added, which biases the value low.
- **The tracker's gas-cost advantage** uses a rule of thumb of ~33 MMBtu per ton of ammonia, not CF's disclosed usage.

## Keeping it current

Two inputs aren't tagged in CF's XBRL data and are updated by hand from each earnings release. The scripts warn when they go stale.

- `BLUE_POINT_CAPEX_TTM` in `cf_normalized_dcf.py`: Blue Point joint-venture capex over the last twelve months.
- A new row in `cf_realized_prices.csv`: average selling price per ton by product, and natural-gas cost per MMBtu.

Current inputs run through Q3 2026 (reported November 4, 2026).

*Educational tool, not investment advice.*
