"""The Invest Planner: which banks, how much in each, how many shares to buy, and what could happen next."""
import numpy as np
import pandas as pd

import core

Z95 = 1.645  # 1 year in 20 is worse than this many standard deviations below the average

PICKS = {
    "My chosen banks": "The banks you picked in the sidebar.",
    "Best Sharpe ratio": "Most return for each unit of risk over the period.",
    "Strongest businesses": "Highest ROE plus NIM: banks that earn well on their money and their loans.",
    "Value with quality": "Lowest price-to-book among banks with ROE of at least 12%.",
    "Biggest banks": "Largest by market value.",
    "Calmest shares": "Lowest yearly risk.",
}
SPLITS = {
    "Equal": "The same amount in each bank.",
    "By size": "Bigger banks get more, like an index fund.",
    "Calmer gets more": "Each bank gets more the less its price swings (inverse risk).",
    "Best Sharpe": "The mix with the most return per unit of risk in the past.",
    "Minimum risk": "The mix with the smallest swings in the past.",
}


def bank_stats(close, years, rf, index):
    """Return, risk, Sharpe and beta for every bank over the period, using each bank's own history."""
    rows = {}
    market = index.pct_change().dropna()
    for bank in close:
        daily = core.last_years(close[bank].dropna().pct_change().dropna(), years)
        if len(daily) < core.DAYS * min(years, 1) * 0.9:  # too young for this period
            continue
        perf = core.performance(daily, rf)
        both = pd.concat([daily, market], axis=1, join="inner").dropna()
        rows[bank] = {"Yearly return": perf["Yearly return"], "Yearly risk": perf["Yearly risk"],
                      "Sharpe": perf["Sharpe ratio"], "Worst fall": perf["Worst fall"],
                      "Beta": both.cov().iloc[0, 1] / both.iloc[:, 1].var() if len(both) > 20 else np.nan}
    return pd.DataFrame(rows).T


def choose(how, count, stats, figures, mine):
    """The banks to invest in, best first."""
    if how == "My chosen banks":
        return [b for b in mine if b in stats.index][:count]
    table = stats.join(figures, how="left")
    if how == "Best Sharpe ratio":
        order = table["Sharpe"].sort_values(ascending=False)
    elif how == "Strongest businesses":
        order = (table["ROE"].rank(pct=True) + table["NIM"].rank(pct=True)).sort_values(ascending=False)
    elif how == "Value with quality":
        order = table.loc[table["ROE"] >= 0.12, "P/B"].sort_values()
    elif how == "Biggest banks":
        order = table["Market cap (₹ cr)"].sort_values(ascending=False)
    else:
        order = table["Yearly risk"].sort_values()
    return list(order.dropna().index[:count])


def capped(weights, cap):
    """Scale weights to 100%, then move anything above the cap to the others in proportion."""
    w = np.asarray(weights, float).clip(0)
    w = w / w.sum()
    cap = max(cap, 1 / len(w))
    for _ in range(100):
        over = w > cap + 1e-12
        if not over.any():
            break
        spare = (w[over] - cap).sum()
        w[over] = cap
        room = ~over & (w < cap)
        w[room] += spare * w[room] / w[room].sum() if w[room].sum() > 0 else spare / room.sum()
    return w


def weights(split, returns, sizes, rf, cap):
    n = returns.shape[1]
    if split == "By size":
        raw = sizes.reindex(returns.columns).fillna(sizes.median()).values
    elif split == "Calmer gets more":
        raw = 1 / returns.std().values
    elif split == "Best Sharpe":
        return core.max_sharpe_weights(returns, rf, max(cap, 1 / n))
    elif split == "Minimum risk":
        return core.min_risk_weights(returns, max(cap, 1 / n))
    else:
        raw = np.ones(n)
    return capped(raw, cap)


def buy_list(capital, w, prices):
    """Whole shares for each bank. Spare cash then buys one share at a time of whichever bank is furthest below
    (or least above) its target, until not even the cheapest share fits."""
    target = capital * np.asarray(w)
    shares = np.floor(target / prices.values).astype(int)
    left = capital - shares @ prices.values
    while True:
        gap = target - shares * prices.values
        gap[prices.values > left] = -np.inf
        i = int(np.argmax(gap))
        if not np.isfinite(gap[i]):  # not even the cheapest share fits
            break
        shares[i] += 1
        left -= prices.values[i]
    cost = shares * prices.values
    table = pd.DataFrame({"Price": prices.values, "Target %": np.asarray(w) * 100, "Shares": shares,
                          "Cost": cost, "Actual %": cost / capital * 100}, index=prices.index)
    return table, float(left)


def risk_share(w, returns):
    """How much of the portfolio's swings comes from each bank (adds up to 100%)."""
    cov = returns.cov().values
    part = np.asarray(w) * (cov @ w)
    return pd.Series(part / part.sum(), index=returns.columns)


def projection(capital, monthly, ret, risk, years):
    """Middle, good (1 in 20) and bad (1 in 20) paths, assuming the past average and swings carry on.

    Log-returns are treated as normal: each month adds `monthly`, and the spread widens with √time.
    """
    months = np.arange(0, int(years * 12) + 1)
    mu, sigma = np.log1p(ret) / 12, risk / np.sqrt(12)
    rows = []
    for z in (0, Z95, -Z95):
        growth = np.exp(mu * months + z * sigma * np.sqrt(months))
        # each monthly top-up grows from the month it is added
        value = capital * growth + monthly * np.array(
            [sum(np.exp(mu * (m - k) + z * sigma * np.sqrt(m - k)) for k in range(1, m + 1)) for m in months])
        rows.append(value)
    paid = capital + monthly * months
    return pd.DataFrame({"Middle": rows[0], "Good case (1 in 20)": rows[1], "Bad case (1 in 20)": rows[2],
                         "Money put in": paid}, index=months / 12)
