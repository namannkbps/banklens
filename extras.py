"""Calculations for the extra tools: downside risk, comparisons, GARCH, simulation and the calculator."""
import numpy as np
import pandas as pd
from scipy.optimize import brentq

from core import DAYS, daily_rf


# ---------------------------------------------------------------- risk and comparison
def downside(returns):
    """The downside table from the class notebook: how bad is a bad day?"""
    cut = returns.quantile(0.05)
    return pd.DataFrame({
        "Bad day (VaR 95%)": cut,
        "Average of the worst 5% of days (CVaR)": returns[returns <= cut].mean(),
        "Worst single day": returns.min(),
        "Days with a gain": (returns > 0).mean(),
    })


def drawdown(returns):
    growth = (1 + returns).cumprod()
    return growth / growth.cummax().clip(lower=1) - 1


def beta(returns, market):
    """Average move of a share when the index moves 1%."""
    return returns.cov(market) / market.var()


def calendar_returns(close):
    """Return in each calendar year. The first year is dropped because it is incomplete."""
    year_end = close.groupby(close.index.year).last()
    return year_end.pct_change().dropna()


def monthly_returns(close):
    month_end = close.groupby([close.index.year, close.index.month]).last()
    table = month_end.pct_change().dropna().unstack()
    return table.reindex(columns=range(1, 13))


# ---------------------------------------------------------------- GARCH
def garch(returns, horizon=20, kind="GARCH"):
    """GARCH(1,1), or ARCH(1): estimates today's risk, and how it is likely to change over the next days.

    ARCH uses only yesterday's shock. GARCH also remembers yesterday's risk.
    """
    from arch import arch_model

    scaled = returns * 100
    extra = {"q": 1} if kind == "GARCH" else {"q": 0}
    fit = arch_model(scaled, mean="Constant", vol="GARCH", p=1, dist="t", **extra).fit(disp="off")
    a, b = fit.params["alpha[1]"], fit.params.get("beta[1]", 0.0)
    daily = fit.conditional_volatility
    ahead = np.sqrt(fit.forecast(horizon=horizon, reindex=False).variance.values[-1])
    cut = fit.model.distribution.ppf(0.05, fit.params[["nu"]])  # 5% worst case for this bank's fat tails
    limit = fit.params["mu"] + cut * daily  # each day's "bad day" level
    return {
        "history": daily / 100 * np.sqrt(DAYS), "forecast": ahead / 100 * np.sqrt(DAYS),
        "alpha": float(a), "beta": float(b), "persistence": float(a + b),
        "bad_day": float(fit.params["mu"] + cut * ahead[0]) / 100,
        "breaches": float((scaled < limit).mean()), "converged": fit.convergence_flag == 0,
        "aic": float(fit.aic), "bic": float(fit.bic),
    }


# ---------------------------------------------------------------- simulation
def simulate(returns, years, amount, yearly_return=None, paths=2000, seed=42):
    """Possible futures, made by drawing past days at random. Returns value at each step for every path.

    If yearly_return is given, the past ups and downs are kept but their average is moved to that level.
    """
    days = returns.to_numpy()
    if yearly_return is not None:
        days = days - days.mean() + daily_rf(yearly_return)
    rng = np.random.default_rng(seed)
    draws = rng.choice(days, size=(paths, int(years * DAYS)))
    growth = np.cumprod(1 + draws, axis=1)
    return amount * np.column_stack([np.ones(paths), growth])


# ---------------------------------------------------------------- calculator
def yearly_rate(flows):
    """XIRR: the yearly rate that makes all payments and the final value balance."""
    start = flows[0][0]
    value = lambda rate: sum(cash / (1 + rate) ** ((date - start).days / 365) for date, cash in flows)
    try:
        return brentq(value, -0.99, 10)
    except ValueError:
        return np.nan


def invest(growth, amount, monthly):
    """Value over time of one payment, or the same payment on the first trading day of each month.

    growth is an index of the investment's value that starts at any level.
    """
    if monthly:
        first_days = growth.groupby([growth.index.year, growth.index.month]).head(1).index
        # The final day is for valuing, not for paying in
        first_days = first_days[first_days < growth.index[-1]]
    else:
        first_days = growth.index[:1]
    paid = pd.Series(0.0, index=growth.index)
    paid[first_days] = amount
    value = (paid / growth).cumsum() * growth
    flows = [(d, -amount) for d in first_days] + [(growth.index[-1], float(value.iloc[-1]))]
    return pd.DataFrame({"Value": value, "Paid in": paid.cumsum()}), yearly_rate(flows)


# ---------------------------------------------------------------- VAR and VECM
def var_model(returns):
    """All the banks explained together by each other's past. Number of lags chosen by AIC."""
    from statsmodels.tsa.api import VAR

    data = (returns * 100).reset_index(drop=True)
    lags = max(1, VAR(data).select_order(5).aic)
    return VAR(data).fit(lags), lags


def shock(returns, source, size, days=10, cumulative=True):
    """Move in every bank after one bank moves by `size` percent: in total so far, or on each day.

    The source bank is put first, so a same-day move in the others counts as a reaction to it.
    """
    from statsmodels.tsa.api import VAR

    order = [source, *[b for b in returns if b != source]]
    data = (returns[order] * 100).reset_index(drop=True)
    _, lags = var_model(returns)
    effects = VAR(data).fit(lags).irf(days).orth_irfs[:, :, 0]
    path = effects / effects[0, 0] * size
    if cumulative:  # cumulative impulse response: the total move so far
        path = np.cumsum(path, axis=0)
    return pd.DataFrame(path, columns=order)[list(returns)]


def surprises(returns, days=10):
    """Variance decomposition: what share of each bank's surprises, 10 days ahead, comes from each bank?

    Banks are ordered as given, so the first bank's same-day news counts as its own.
    """
    fit, _ = var_model(returns)
    share = fit.fevd(days).decomp[:, -1, :]  # rows: bank explained, columns: source of the shock
    return pd.DataFrame(share, index=returns.columns, columns=returns.columns)


def leads(returns):
    """Granger test p-values: does the row bank's past help predict the column bank?"""
    fit, _ = var_model(returns)
    table = pd.DataFrame(np.nan, index=returns.columns, columns=returns.columns)
    for cause in returns:
        for effect in returns:
            if cause != effect:
                table.loc[cause, effect] = fit.test_causality(effect, [cause], kind="f").pvalue
    return table


def long_run(close):
    """Johansen test: how many long-run links tie the prices together?"""
    from statsmodels.tsa.vector_ar.vecm import VECM, coint_johansen

    data = np.log(close).reset_index(drop=True)
    _, lags = var_model(close.pct_change().dropna())
    test = coint_johansen(data, 0, lags)
    table = pd.DataFrame({"Trace statistic": test.lr1, "5% limit": test.cvt[:, 1]},
                         index=["No link", *(f"At most {i}" for i in range(1, data.shape[1]))])
    links = 0
    for stat, limit in zip(test.lr1, test.cvt[:, 1]):
        # Published limits exist for at most 12 series; with no limit the test cannot say, so stop counting
        if not np.isfinite(limit) or stat <= limit:
            break
        links += 1
    speed = None
    if 0 < links < data.shape[1]:
        fit = VECM(data, k_ar_diff=lags, coint_rank=links, deterministic="co").fit()
        speed = pd.DataFrame({"Daily pull back": fit.alpha[:, 0], "p-value": fit.pvalues_alpha[:, 0]}, index=close.columns)
    return links, table, speed
