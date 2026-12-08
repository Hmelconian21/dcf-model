# Case study: CF Industries (CF) through the fertilizer cycle

CF Industries ranked #2 out of the S&P 500 in my [Stock Research System](https://github.com/Hmelconian21/Stock-Research-System) screener on October 7, 2026, and the same run flagged a gross-margin jump in its SEC filings. A cheap-looking cyclical with a sudden margin spike is exactly where a standard DCF misleads, so this folder values CF on *normalized* margins instead.

## Why the generic model doesn't work here

`dcf.py` projects free cash flow from its recent average and its historical growth rate. For a nitrogen producer, both depend on where the cycle is. CF's margins swing with natural-gas costs and global nitrogen prices. Its realized ammonia price went from $271/ton in 2020 to $677/ton in Q2 2026, so recent FCF is a peak-cycle number and its growth rate is meaningless.

## What `cf_normalized_dcf.py` does

- **Normalizes margins.** It values CF under three operating-margin scenarios: trailing twelve months excluding one-off gains, the 2016–2025 average, and the 2019–2025 average. All historical figures come straight from CF's 10-K filings via SEC EDGAR.
- **Builds the cash flow that reaches shareholders,** not just operating cash flow minus capex: after-tax operating profit plus D&A, minus existing-plant capex, minus CF's net share of the Blue Point ammonia joint venture's capex (after partner contributions), minus distributions to noncontrolling interests (mostly CHS's stake in CF Nitrogen), scaled with margins.
- **Runs a reverse DCF.** It solves for the operating margin the current share price implies, then compares that with history. That answers a better question than "what's it worth?": *what does the market already assume?*
- **Tests sensitivity** across discount rates and two capex levels (trailing actual and CF's 2026 guidance), reusing `run_dcf()` from `dcf.py`.

**Finding (October 2026):** at a 9% discount rate, CF's price implied roughly 16–19% operating margins, a level last seen in 2018–2020, when CF's realized ammonia averaged about $305/ton. Realized prices since then have run well above that, so the price wasn't assuming peak conditions would last.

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
