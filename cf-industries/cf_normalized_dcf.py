#!/usr/bin/env python3
"""
cf_normalized_dcf.py

CF Industries valuation through the fertilizer cycle: runs dcf.py's
run_dcf() on free cash flow rebuilt from three operating-margin scenarios
(trailing twelve months ex one-offs, 10-year average, 7-year average),
across discount rates and two levels of existing-plant capex, and solves
for the operating margin the current price implies.

Free cash flow here is what reaches CF shareholders, not OCF - capex:

    revenue x operating margin x (1 - tax)
    + D&A
    - existing-plant capex
    - CF's 40% share of Blue Point joint-venture capex (JERA and Mitsui
      fund the other 60% by ownership; their contributions can run ahead of
      spending in a given year, so capex x ownership is used, not capex -
      contributions)
    - distributions to noncontrolling interests (mostly CHS's stake in
      CF Nitrogen), scaled with operating margin

Historical figures come from SEC EDGAR companyfacts (via
statement_analyzer.py's helpers, from the Stock Research System repo); price, shares, net debt and the default
discount rate come from dcf.py's compute_dcf().

UPDATE EACH QUARTER: BLUE_POINT_CAPEX_TTM isn't tagged in XBRL. Take it from
CF's earnings releases ("...of which $X million was attributable to the
Blue Point One joint venture"): last full year - prior-year YTD + current YTD.

USAGE
-----
    python3 cf-industries/cf_normalized_dcf.py
    python3 cf-industries/cf_normalized_dcf.py --wacc 0.09 --wacc 0.10
    python3 cf-industries/cf_normalized_dcf.py --existing-capex 550e6   # CF's 2026 guidance

Needs the Stock Research System repo for its SEC EDGAR helpers. Clone it
next to this repo (or set STOCK_RESEARCH_SYSTEM_DIR to where it lives), and
set SEC_USER_AGENT_EMAIL (SEC requires a contact email on API requests):

    git clone https://github.com/Hmelconian21/Stock-Research-System.git

Educational tool, not investment advice.
"""

import argparse
import os
import statistics
import sys

HERE = os.path.dirname(os.path.realpath(__file__))
sys.path.insert(0, os.path.join(HERE, ".."))  # dcf.py lives one folder up
import dcf  # noqa: E402


def _find_stock_research_system():
    """Folder of the Stock Research System repo, whose statement_analyzer.py
    supplies the SEC EDGAR helpers used here."""
    candidates = [os.environ.get("STOCK_RESEARCH_SYSTEM_DIR"),
                  os.path.join(HERE, "..", "..", "Stock-Research-System"),
                  os.path.join(HERE, "..", "..", "stock-research-system"),
                  os.path.expanduser("~/stock-research-system")]
    for c in candidates:
        if c and os.path.exists(os.path.join(c, "statement_analyzer", "statement_analyzer.py")):
            return c
    sys.exit("Couldn't find the Stock Research System repo, which supplies the SEC EDGAR helpers.\n"
             "Clone it next to this repo:  git clone https://github.com/Hmelconian21/Stock-Research-System.git\n"
             "or set STOCK_RESEARCH_SYSTEM_DIR to its folder.")


sys.path.insert(0, os.path.join(_find_stock_research_system(), "statement_analyzer"))
import statement_analyzer as sa  # noqa: E402

TICKER = "CF"

# --- inputs not available as XBRL facts; refresh from CF's earnings releases ---
BLUE_POINT_CAPEX_TTM = 326e6       # 12 months to 2026-09-30: FY25 $307M - 9M'25 $213M + 9M'26 $232M
BLUE_POINT_AS_OF = "2026-09-30"    # warns if SEC data is newer than this
EXISTING_CAPEX_GUIDANCE = 550e6    # CF's 2026 guidance for its existing network
BLUE_POINT_CF_SHARE = 0.40         # CF 40%, JERA 35%, Mitsui 25%; each funds capex by ownership (10-Q)

TERMINAL_GROWTH = 0.025
START_GROWTH = 0.025               # flat: margin normalization replaces the cyclical FCF CAGR
YEARS = 5
TAX_YEARS = range(2019, 2026)      # median effective tax rate over these fiscal years
LONG_AVG_YEARS = range(2016, 2026)
SHORT_AVG_YEARS = range(2019, 2026)

TAGS = {
    "rev": ["Revenues", "SalesRevenueNet"],
    "gp": ["GrossProfit"],
    "op": ["OperatingIncomeLoss"],
    "ocf": ["NetCashProvidedByUsedInOperatingActivities"],
    "capex": ["PaymentsToAcquirePropertyPlantAndEquipment"],
    "da": ["DepreciationDepletionAndAmortization"],
    "tax": ["IncomeTaxExpenseBenefit"],
    "pl": ["ProfitLoss"],
    "nci_dist": ["PaymentsOfDividendsMinorityInterest",
                 "MinorityInterestDecreaseFromDistributionsToNoncontrollingInterestHolders"],
    "partner_contrib": ["ProceedsFromMinorityShareholders"],
    "litigation_gain": ["GainLossRelatedToLitigationSettlement"],
    "insurance_gain": ["GainOnBusinessInterruptionInsuranceRecovery"],
}
ONE_OFF_KEYS = ("litigation_gain", "insurance_gain")


# --------------------------------------------------------------------------
# SEC data
# --------------------------------------------------------------------------

def merged_periods(facts, tags):
    """Like sa.get_periods(), but fills older years from fallback tags (CF
    moved from SalesRevenueNet to Revenues in 2018)."""
    merged = {}
    for tag in reversed(tags):
        merged.update(sa.get_periods(facts, [tag]))
    return merged


def load_history(facts):
    periods = {k: merged_periods(facts, tags) for k, tags in TAGS.items()}
    ttm_end = max(e for _, e in periods["ocf"])

    years = {}
    for y in LONG_AVG_YEARS:
        row = {}
        for k, p in periods.items():
            match = sa._find_period(p, f"{y}-12-31", sa.YEAR_DAYS)
            row[k] = match[2] if match else None
        years[y] = row

    ttm = {}
    for k, p in periods.items():
        t = sa.ttm(p, ttm_end)
        if t:
            ttm[k] = t[0]
        elif k in ONE_OFF_KEYS:
            # one-off gains are only tagged in the year they happen, so there's no
            # prior-year match for sa.ttm(); this year's year-to-date is the TTM amount
            ytd = [v for (s, e), v in p.items() if e == ttm_end]
            ttm[k] = max(ytd, default=0.0)
        else:
            ttm[k] = 0.0
    return years, ttm, ttm_end


# --------------------------------------------------------------------------
# Model
# --------------------------------------------------------------------------

def shareholder_fcf(opm, inp, existing_capex):
    nci = inp["nci_dist"] * opm / inp["ttm_opm"]  # CHS's share of CF Nitrogen earnings moves with margins
    fcf = (inp["rev"] * opm * (1 - inp["tax_rate"]) + inp["da"]
           - existing_capex - inp["blue_point_net"] - nci)
    return fcf, nci


def fair_value(fcf, wacc, inp):
    ev = dcf.run_dcf(fcf, START_GROWTH, YEARS, wacc, TERMINAL_GROWTH)["enterprise_value"]
    return (ev - inp["net_debt"]) / inp["shares"]


def implied_margin(wacc, inp, existing_capex):
    lo, hi = -0.2, 0.9
    for _ in range(60):
        mid = (lo + hi) / 2
        if fair_value(shareholder_fcf(mid, inp, existing_capex)[0], wacc, inp) < inp["spot"]:
            lo = mid
        else:
            hi = mid
    return lo


# --------------------------------------------------------------------------
# Main
# --------------------------------------------------------------------------

def main():
    parser = argparse.ArgumentParser(description="CF Industries normalized-margin DCF scenarios.")
    parser.add_argument("--wacc", type=float, action="append",
                        help="Discount rate(s) to test, e.g. --wacc 0.09 --wacc 0.10. "
                             "Default: dcf.py's estimated WACC and 9%%.")
    parser.add_argument("--existing-capex", type=float, action="append",
                        help="Existing-plant capex level(s). Default: TTM actual and CF's 2026 guidance.")
    args = parser.parse_args()

    facts = sa.fetch_company_facts(sa.get_cik(TICKER))
    years, ttm, ttm_end = load_history(facts)
    if ttm_end > BLUE_POINT_AS_OF:
        print(f"⚠ SEC data runs to {ttm_end} but BLUE_POINT_CAPEX_TTM is as of {BLUE_POINT_AS_OF} "
              f"-- update it from CF's latest earnings release.\n")

    base = dcf.compute_dcf(TICKER)
    one_offs = ttm["litigation_gain"] + ttm["insurance_gain"]
    tax_rate = statistics.median(years[y]["tax"] / (years[y]["pl"] + years[y]["tax"]) for y in TAX_YEARS)
    inp = {
        "rev": ttm["rev"], "da": ttm["da"], "tax_rate": tax_rate,
        "nci_dist": ttm["nci_dist"], "ttm_opm": ttm["op"] / ttm["rev"],
        "blue_point_net": BLUE_POINT_CAPEX_TTM * BLUE_POINT_CF_SHARE,
        "spot": base["spot"], "shares": base["shares"], "net_debt": base["net_debt"],
    }
    existing_ttm = ttm["capex"] - BLUE_POINT_CAPEX_TTM
    waccs = args.wacc or [base["used_discount"], 0.09]
    capex_levels = args.existing_capex or [existing_ttm, EXISTING_CAPEX_GUIDANCE]

    opm = {y: r["op"] / r["rev"] for y, r in years.items()}
    print(f"{TICKER} — HISTORICAL MARGINS (SEC 10-K)")
    print(f"{'Year':<14}{'Revenue':>10}{'Gross':>8}{'Oper.':>8}{'FCF':>8}")
    for y, r in years.items():
        fcf_m = (r["ocf"] - r["capex"]) / r["rev"]
        print(f"{y:<14}{r['rev'] / 1e9:>9.2f}B{r['gp'] / r['rev']:>8.1%}{opm[y]:>8.1%}{fcf_m:>8.1%}")
    print(f"{'TTM ' + ttm_end:<14}{ttm['rev'] / 1e9:>9.2f}B{ttm['gp'] / ttm['rev']:>8.1%}"
          f"{inp['ttm_opm']:>8.1%}{(ttm['ocf'] - ttm['capex']) / ttm['rev']:>8.1%}")

    scenarios = {
        "1. TTM, ex one-offs": (ttm["op"] - one_offs) / ttm["rev"],
        f"2a. {LONG_AVG_YEARS[0]}-{LONG_AVG_YEARS[-1]} avg": statistics.mean(opm[y] for y in LONG_AVG_YEARS),
        f"2b. {SHORT_AVG_YEARS[0]}-{SHORT_AVG_YEARS[-1]} avg": statistics.mean(opm[y] for y in SHORT_AVG_YEARS),
    }

    print(f"\nInputs: TTM revenue ${inp['rev'] / 1e9:.2f}B, tax {tax_rate:.1%}, D&A ${inp['da'] / 1e6:,.0f}M, "
          f"one-offs removed ${one_offs / 1e6:,.0f}M")
    print(f"        Blue Point capex ${BLUE_POINT_CAPEX_TTM / 1e6:,.0f}M x CF's {BLUE_POINT_CF_SHARE:.0%} share "
          f"= CF net ${inp['blue_point_net'] / 1e6:,.0f}M")
    print(f"        NCI distributions ${inp['nci_dist'] / 1e6:,.0f}M at TTM margin; "
          f"price ${inp['spot']:.2f}, {inp['shares'] / 1e6:,.1f}M shares, net debt ${inp['net_debt'] / 1e9:.2f}B")
    print(f"        growth {START_GROWTH:.1%} tapering to terminal {TERMINAL_GROWTH:.1%} over {YEARS} years")

    for wacc in waccs:
        for capex in capex_levels:
            print(f"\n=== WACC {wacc:.1%} | existing-plant capex ${capex / 1e6:,.0f}M ===")
            for name, m in scenarios.items():
                fcf, nci = shareholder_fcf(m, inp, capex)
                fv = fair_value(fcf, wacc, inp)
                print(f"  {name:<22} op margin {m:5.1%}  NCI dist ${nci / 1e6:4,.0f}M  "
                      f"FCF ${fcf / 1e9:5.2f}B  fair value ${fv:8.2f} ({fv / inp['spot'] - 1:+.0%})")
            print(f"  Operating margin implied by ${inp['spot']:.2f}: {implied_margin(wacc, inp, capex):.1%}")

    print("\nRevenue is held at TTM (cycle-elevated prices); Blue Point's post-2029 earnings aren't modeled.")
    print("Educational tool, not investment advice.")


if __name__ == "__main__":
    main()
