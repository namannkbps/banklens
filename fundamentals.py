"""Company figures for every listed bank, from Yahoo Finance: size, valuation, profitability and bank margins.

Yahoo gives the yearly income statement and balance sheet, so the bank ratios below are worked out from them:
    Net interest margin (NIM)  = net interest income / average total assets
    Cost to income             = operating expenses / (net interest income + other income)
    Loan growth                = change in net loans over the last year
Yahoo does not publish bad loans (NPA), CASA or capital adequacy, so those are not shown.
"""
import json
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np
import pandas as pd
import yfinance as yf

import core

SNAPSHOT = Path(__file__).parent / "data" / "fundamentals_snapshot.json"
CRORE = 1e7

# What each column means, shown as help in the screener.
COLUMNS = {
    "Market cap (₹ cr)": "Share price × number of shares, in crore rupees.",
    "P/E": "Price ÷ last year's earnings per share. Lower can mean cheaper.",
    "P/B": "Price ÷ book value per share. The usual way to value a bank.",
    "ROE": "Yearly profit ÷ shareholders' money.",
    "ROA": "Yearly profit ÷ everything the bank owns. Above 1% is strong for a bank.",
    "NIM": "Net interest income ÷ average total assets (Yahoo's yearly figures).",
    "Cost to income": "Running costs ÷ income. Lower is more efficient.",
    "Loan growth": "Growth in loans over the last reported year.",
    "Profit growth": "Growth in yearly profit over the last reported year.",
    "Dividend yield": "Yearly dividend ÷ share price.",
    "52-week high": "Highest price in the last year.",
    "52-week low": "Lowest price in the last year.",
    "Analyst target": "Average price target of the analysts Yahoo tracks. Their view, not ours.",
    "Analysts": "How many analysts Yahoo tracks for the bank.",
}

# What each measure means in plain words, shown under its formula. Measures that explain themselves have none.
MEANINGS = {
    "Market cap (₹ cr)": "What the stock market says the whole bank is worth today. Bigger usually means a larger, "
                         "more established bank.",
    "P/E": "How many rupees investors pay for every ₹1 the bank earns in a year. A P/E of 15 means ₹15 for each ₹1 of "
           "yearly profit. Earnings per share is the year's profit divided by the number of shares.",
    "P/B": "Book value is what would be left for shareholders if the bank sold everything it owns and paid back all "
           "it owes. A P/B of 2 means the share costs twice that. Below 1, the market values the bank at less than "
           "its own books, often a sign of worry about bad loans.",
    "ROE": "Profit made on each ₹100 of the owners' own money (not the depositors'). An ROE of 15% means ₹15 of profit "
           "a year on every ₹100 the shareholders have in the bank. Higher is better.",
    "ROA": "Profit made on each ₹100 of loans, investments and everything else the bank holds. Banks run mostly on "
           "depositors' money, so this number is small: ₹1 a year on every ₹100 is good.",
    "NIM": "Net interest income is the interest a bank earns on its loans and investments minus the interest it pays "
           "to its depositors and lenders: the bank's main source of earnings. NIM shows that gap for every ₹100 the "
           "bank holds: a NIM of 3.5% means it keeps ₹3.50 a year. Higher means the bank lends more profitably.",
    "Cost to income": "Out of every ₹100 the bank earns (its interest margin plus fees), how much goes on salaries, "
                      "branches, technology and other running costs. 45% means ₹45 of every ₹100.",
    "Loan growth": "How fast the bank is lending more. Steady growth means it is winning customers; very fast growth "
                   "can mean riskier lending.",
    "Profit growth": "How much more (or less) the bank earned than the year before.",
    "Dividend yield": "The cash the bank pays its shareholders each year. A 2% yield means ₹2 a year for every ₹100 of "
                      "shares you hold.",
    "Analyst target": "Analysts at brokerages study the bank and say what they expect the share price to be, usually a "
                      "year from now.",
    "Analysts": "The more analysts, the more an average target can be trusted. One analyst's target is only one opinion.",
}


def _row(frame, names):
    """First matching row of a Yahoo statement, oldest year first."""
    for name in names:
        if frame is not None and name in frame.index:
            return frame.loc[name].dropna().sort_index().astype(float)
    return pd.Series(dtype=float)


def _growth(series):
    """Last year's growth. Left empty when either year is a loss, where a percentage means nothing."""
    ok = len(series) >= 2 and series.iloc[-2] > 0 and series.iloc[-1] > 0
    return float(series.iloc[-1] / series.iloc[-2] - 1) if ok else np.nan


def one_bank(name):
    """Figures for one bank. Missing figures stay empty rather than guessed."""
    ticker = yf.Ticker(core.BANKS[name])
    info = ticker.info or {}
    income, balance = ticker.income_stmt, ticker.balance_sheet
    nii = _row(income, ["Net Interest Income"])
    profit = _row(income, ["Net Income Common Stockholders", "Net Income"])
    costs = _row(income, ["Operating Expense", "Selling General And Administration"])
    revenue = _row(income, ["Operating Revenue", "Total Revenue"])
    assets = _row(balance, ["Total Assets"])
    loans = _row(balance, ["Net Loan", "Gross Loan"])
    nim = np.nan
    if len(nii) and len(assets):
        average = assets.rolling(2).mean().dropna()
        base = average.iloc[-1] if len(average) else assets.iloc[-1]
        nim = float(nii.iloc[-1] / base)
    income_total = (nii.iloc[-1] + revenue.iloc[-1]) if len(nii) and len(revenue) else np.nan
    dividend = info.get("dividendYield")
    return {
        "Bank": name,
        "Market cap (₹ cr)": (info.get("marketCap") or np.nan) / CRORE,
        "P/E": info.get("trailingPE", np.nan),
        "P/B": info.get("priceToBook", np.nan),
        "ROE": info.get("returnOnEquity", np.nan),
        "ROA": info.get("returnOnAssets", np.nan),
        "NIM": nim,
        "Cost to income": float(costs.iloc[-1] / income_total) if len(costs) and income_total > 0 else np.nan,
        "Loan growth": _growth(loans),
        "Profit growth": _growth(profit),
        # Yahoo now gives the dividend yield in percent (0.35 means 0.35%)
        "Dividend yield": dividend / 100 if dividend is not None else np.nan,
        "52-week high": info.get("fiftyTwoWeekHigh", np.nan),
        "52-week low": info.get("fiftyTwoWeekLow", np.nan),
        "Analyst target": info.get("targetMeanPrice", np.nan),
        "Analysts": info.get("numberOfAnalystOpinions", np.nan),
        "history": {
            "Net interest income": {f"{d:%Y}": v / CRORE for d, v in nii.items()},
            "Profit": {f"{d:%Y}": v / CRORE for d, v in profit.items()},
            "Loans": {f"{d:%Y}": v / CRORE for d, v in loans.items()},
        },
    }


def _safe(name):
    try:
        return one_bank(name)
    except Exception:  # one bank failing must not stop the others
        return None


def _blank(row):
    """Yahoo sometimes answers without the valuation figures, or without the accounts. Every bank has all of these."""
    return row is None or row.get("ROE") is None or row.get("P/B") is None or row.get("NIM") is None


def _fill(rows, banks):
    """Fill banks Yahoo sent blank from the saved copy. When most are blank, refuse the lot, so the app uses the saved
    copy and tries again soon."""
    rows = {r["Bank"]: r for r in rows}
    blank = [b for b in banks if _blank(rows.get(b))]
    if len(blank) > len(banks) / 2:
        raise RuntimeError("Yahoo Finance sent blank company figures")
    saved = {r["Bank"]: r for r in load_snapshot()} if blank else {}
    for bank in blank:
        if bank not in saved:
            continue
        new, old = rows.get(bank, {}), saved[bank]
        rows[bank] = {k: v if new.get(k) is None else new[k] for k, v in old.items() if k != "history"}
        rows[bank]["history"] = {k: new.get("history", {}).get(k) or v for k, v in old["history"].items()}
        rows[bank]["saved"] = True
    return [rows[b] for b in banks if b in rows]


def download(banks=None):
    """Figures for all banks at once (in parallel, about 10 seconds). Saves a copy for offline use."""
    banks = list(banks or core.BANKS)
    with ThreadPoolExecutor(max_workers=8) as pool:
        rows = [r for r in pool.map(_safe, banks) if r]
    rows = _fill(_clean(rows), banks)
    try:
        SNAPSHOT.write_text(json.dumps(rows), encoding="utf-8")
    except OSError:  # a read-only server still gets the live figures
        pass
    return rows


def _clean(value):
    """Plain numbers, with None for anything missing, so the copy is valid JSON."""
    if isinstance(value, dict):
        return {k: _clean(v) for k, v in value.items()}
    if isinstance(value, list):
        return [_clean(v) for v in value]
    if isinstance(value, (int, float, np.number)) and not isinstance(value, bool):
        return None if not np.isfinite(value) else float(value)
    return value


def load_snapshot():
    return json.loads(SNAPSHOT.read_text(encoding="utf-8"))


def table(rows):
    """One row per bank with the screener columns, and the yearly history kept apart."""
    frame = pd.DataFrame([{k: v for k, v in r.items() if k not in ("history", "saved")} for r in rows]).set_index("Bank")
    frame = frame.apply(pd.to_numeric, errors="coerce")
    frame.attrs["saved"] = [r["Bank"] for r in rows if r.get("saved")]  # banks filled from the saved copy
    history = {r["Bank"]: r["history"] for r in rows}
    return frame, history
