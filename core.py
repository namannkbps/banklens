"""AXIOM calculations. No website code here, so each part can be checked on its own."""
from pathlib import Path

import numpy as np
import pandas as pd
from scipy.optimize import minimize
from statsmodels.stats.diagnostic import acorr_ljungbox
from statsmodels.tsa.ardl import ARDL, UECM, ardl_select_order
from statsmodels.tsa.stattools import adfuller

# Our group's four banks, picked when the app opens
DEFAULT = {
    "YES Bank": "YESBANK.NS",
    "Federal Bank": "FEDERALBNK.NS",
    "Kotak Mahindra Bank": "KOTAKBANK.NS",
    "IndusInd Bank": "INDUSINDBK.NS",
}
# Every other bank listed on the NSE (tickers on Yahoo Finance), grouped for quick picks
GROUPS = {
    "Big private banks": {
        "HDFC Bank": "HDFCBANK.NS", "ICICI Bank": "ICICIBANK.NS", "Axis Bank": "AXISBANK.NS",
        "Kotak Mahindra Bank": "KOTAKBANK.NS", "IndusInd Bank": "INDUSINDBK.NS", "IDFC First Bank": "IDFCFIRSTB.NS"},
    "Government banks": {
        "State Bank of India": "SBIN.NS", "Bank of Baroda": "BANKBARODA.NS", "Punjab National Bank": "PNB.NS",
        "Canara Bank": "CANBK.NS", "Union Bank of India": "UNIONBANK.NS", "Indian Bank": "INDIANB.NS",
        "Bank of India": "BANKINDIA.NS", "Bank of Maharashtra": "MAHABANK.NS", "Indian Overseas Bank": "IOB.NS",
        "UCO Bank": "UCOBANK.NS", "Central Bank of India": "CENTRALBK.NS", "Punjab & Sind Bank": "PSB.NS",
        "IDBI Bank": "IDBI.NS"},
    "Other private banks": {
        "YES Bank": "YESBANK.NS", "Federal Bank": "FEDERALBNK.NS", "Bandhan Bank": "BANDHANBNK.NS",
        "RBL Bank": "RBLBANK.NS", "City Union Bank": "CUB.NS", "Karur Vysya Bank": "KARURVYSYA.NS",
        "DCB Bank": "DCBBANK.NS", "South Indian Bank": "SOUTHBANK.NS", "Jammu & Kashmir Bank": "J&KBANK.NS",
        "Karnataka Bank": "KTKBANK.NS", "Tamilnad Mercantile Bank": "TMB.NS", "CSB Bank": "CSBBANK.NS",
        "Dhanlaxmi Bank": "DHANBANK.NS"},
    "Small finance and payments banks": {
        "AU Small Finance Bank": "AUBANK.NS", "Equitas Small Finance Bank": "EQUITASBNK.NS",
        "Ujjivan Small Finance Bank": "UJJIVANSFB.NS", "Suryoday Small Finance Bank": "SURYODAY.NS",
        "ESAF Small Finance Bank": "ESAFSFB.NS", "Utkarsh Small Finance Bank": "UTKARSHBNK.NS",
        "Jana Small Finance Bank": "JSFB.NS", "Capital Small Finance Bank": "CAPITALSFB.NS",
        "Fino Payments Bank": "FINOPB.NS"},
}
# Shown as an example until a visitor picks banks: the largest listed banks by market value
LARGEST = ["HDFC Bank", "ICICI Bank", "State Bank of India", "Kotak Mahindra Bank", "Axis Bank", "Bank of Baroda"]
BANKS = DEFAULT | {bank: ticker for group in GROUPS.values() for bank, ticker in group.items()}
INDEX = "Bank Nifty"
INDEX_TICKER = "^NSEBANK"
DAYS = 252  # trading days in a year
SNAPSHOT = Path(__file__).parent / "data" / "prices_snapshot.csv"
FIELDS = ("Open", "High", "Low", "Close", "Volume")


# ---------------------------------------------------------------- prices
def download_prices():
    """Six years of daily prices for every bank, adjusted for splits and dividends, from Yahoo Finance."""
    import yfinance as yf

    raw = yf.download([*BANKS.values(), INDEX_TICKER], period="6y", auto_adjust=True, progress=False)
    names = {ticker: bank for bank, ticker in BANKS.items()} | {INDEX_TICKER: INDEX}
    raw = raw.rename(columns=names, level=1)
    close = raw["Close"].reindex(columns=list(BANKS))
    raw = raw[close[list(DEFAULT)].notna().all(axis=1)]  # trading days
    # Keep banks with at least a year of prices that are nearly complete from their listing day onwards
    close = raw["Close"].reindex(columns=list(BANKS))
    found = [bank for bank in BANKS
             if close[bank].count() >= DAYS and close[bank][close[bank].first_valid_index():].notna().mean() > 0.97]
    if not set(DEFAULT) <= set(found) or len(raw) < 1000:
        raise ValueError("Yahoo Finance returned too little data")
    raw = raw[[*((f, b) for f in FIELDS for b in found), ("Close", INDEX)]]
    if raw[("Close", INDEX)].isna().mean() > 0.01:
        raise ValueError("Yahoo Finance returned too little data")
    raw = add_missing_days(raw)
    # Fill the odd missing day, but never invent prices from before a bank was listed
    out = raw.ffill().fillna({("Close", INDEX): raw[("Close", INDEX)].bfill()})
    out.attrs = raw.attrs
    return out


def last_session(now=None):
    """The last day whose trading is over: today after 3:40 pm IST on a weekday, else the weekday before."""
    from datetime import datetime, timedelta
    from zoneinfo import ZoneInfo

    now = now or datetime.now(ZoneInfo("Asia/Kolkata"))
    day = now.date() if (now.hour, now.minute) >= (15, 40) else now.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def add_missing_days(raw, now=None):
    """Yahoo Finance often publishes a day's daily prices hours after the market shuts, while its
    5-minute prices are already out. Until then, build the missing days from those: first open,
    highest high, lowest low and total volume. The close is the NSE's official closing price
    (an average of the last half hour, the same figure Yahoo's quote page shows), which Yahoo
    already gives with the 5-minute prices; the last trade is used only if that is missing.
    The dates filled are listed in raw.attrs["provisional"]; Yahoo's own daily prices take
    their place at the next refresh."""
    from concurrent.futures import ThreadPoolExecutor

    import yfinance as yf

    raw.attrs["provisional"] = []
    want = last_session(now)
    if raw.index[-1].date() >= want:
        return raw
    try:
        names = {BANKS[b]: b for b in raw["Close"].columns if b in BANKS} | {INDEX_TICKER: INDEX}
        def fetch(ticker):
            try:
                t = yf.Ticker(ticker)
                h = t.history(period="5d", interval="5m", auto_adjust=True)
                meta = t.history_metadata or {}
                return h, meta.get("regularMarketPrice"), meta.get("regularMarketTime")
            except Exception:
                return None, None, None

        with ThreadPoolExecutor(8) as pool:
            got = dict(zip(names.values(), pool.map(fetch, list(names))))
        bars = pd.concat({c: g[0][list(FIELDS)] for c, g in got.items() if g[0] is not None and len(g[0])}, axis=1).swaplevel(axis=1)
        bars = bars.reindex(columns=pd.MultiIndex.from_product([FIELDS, list(names.values())]))  # a bank Yahoo skipped stays blank
        bars.index = bars.index.tz_convert("Asia/Kolkata") if bars.index.tz else bars.index.tz_localize("UTC").tz_convert("Asia/Kolkata")
        official = {}  # the official close, and the day it belongs to
        for c, (_, price, when) in got.items():
            if price and when is not None:
                when = pd.Timestamp(when, unit="s", tz="UTC") if not isinstance(when, pd.Timestamp) else when
                official[c] = (when.tz_convert("Asia/Kolkata").date(), float(price))
        day = bars.index.date
        rows = {}
        for d in sorted(set(day)):
            if not raw.index[-1].date() < d <= want:
                continue
            b = bars[day == d]
            row = {("Open", c): b["Open"][c].dropna().iloc[0] if b["Open"][c].notna().any() else float("nan") for c in names.values()}
            row |= {("High", c): b["High"][c].max() for c in names.values()}
            row |= {("Low", c): b["Low"][c].min() for c in names.values()}
            row |= {("Close", c): official[c][1] if official.get(c, (None,))[0] == d
                    else (b["Close"][c].dropna().iloc[-1] if b["Close"][c].notna().any() else float("nan")) for c in names.values()}
            row |= {("Volume", c): b["Volume"][c].sum() for c in names.values()}
            # a real trading day: our four banks all traded, into the last half hour
            if all(pd.notna(row[("Close", c)]) for c in DEFAULT) and b.index[-1].time() >= pd.Timestamp("15:00").time():
                rows[pd.Timestamp(d)] = row
        if rows:
            extra = pd.DataFrame.from_dict(rows, orient="index").reindex(columns=raw.columns)
            extra.index.name = raw.index.name
            attrs = raw.attrs
            raw = pd.concat([raw, extra])
            raw.attrs = attrs | {"provisional": [d.date() for d in rows]}
    except Exception:  # the 5-minute prices are only a stopgap: without them, show the last full day
        pass
    return raw


def load_snapshot():
    """Saved copy of the same prices, used only when Yahoo Finance is unavailable."""
    return pd.read_csv(SNAPSHOT, header=[0, 1], index_col=0, parse_dates=True)


def save_snapshot(raw):
    raw.round(4).to_csv(SNAPSHOT)


def available(raw):
    """Banks with prices in this data, in the order of the list above."""
    return [bank for bank in BANKS if bank in raw["Close"]]


def split(raw, banks=None):
    """Closing prices and volumes of the chosen banks (our four if none are given).

    Starts on the first day all of them were listed.
    """
    banks = list(banks or DEFAULT)
    close = raw["Close"][banks].dropna()
    return close, raw["Volume"][banks].loc[close.index].fillna(0)


def listed_since(raw):
    """The first day with a price for each bank."""
    return raw["Close"][available(raw)].apply(lambda s: s.first_valid_index())


def last_years(data, years):
    """The last 1 or 5 calendar years of a table."""
    return data[data.index >= data.index[-1] - pd.DateOffset(years=years)]


# ---------------------------------------------------------------- risk and return
def daily_rf(rf):
    """Turn a yearly risk-free rate into a daily one (same formula as the class code)."""
    return (1 + rf) ** (1 / DAYS) - 1


def performance(returns, rf):
    """The four class measures for one series of daily returns."""
    growth = (1 + returns).cumprod()
    # Start from 1 so a fall on the very first day is counted
    peak = growth.cummax().clip(lower=1)
    excess = returns - daily_rf(rf)
    return {
        "Total return": growth.iloc[-1] - 1,
        "Yearly return": growth.iloc[-1] ** (DAYS / len(returns)) - 1,
        "Yearly risk": returns.std() * np.sqrt(DAYS),
        "Sharpe ratio": excess.mean() / returns.std() * np.sqrt(DAYS) if returns.std() > 0 else 0.0,
        "Worst fall": (growth / peak - 1).min(),
    }


# ---------------------------------------------------------------- portfolio
def portfolio_point(weights, returns, rf):
    """Average yearly return, yearly risk and Sharpe ratio for a set of weights."""
    ret = float(returns.mean() @ weights) * DAYS
    risk = float(np.sqrt(weights @ returns.cov().values @ weights * DAYS))
    return ret, risk, (ret - daily_rf(rf) * DAYS) / risk


def _solve(objective, n, extra=(), cap=1.0):
    """Find weights from 0% up to the cap that add to 100% and minimise the objective."""
    rules = [{"type": "eq", "fun": lambda w: w.sum() - 1}, *extra]
    best = None
    # Several starting points, so we don't stop at a poor local answer
    starts = [np.full(n, 1 / n), *(np.full(n, 0.1 / (n - 1)) * (1 - row) + 0.9 * row for row in np.eye(n))]
    if n > 8:  # with many banks, a few random starts are enough and much faster
        starts = [starts[0], *np.random.default_rng(7).dirichlet(np.ones(n), 6)]
    for start in starts:
        start = np.minimum(start, cap)
        res = minimize(objective, start, method="SLSQP", bounds=[(0, cap)] * n, constraints=rules,
                       options={"maxiter": 500, "ftol": 1e-12})
        if res.success and (best is None or res.fun < best.fun):
            best = res
    if best is None:
        raise RuntimeError("No portfolio found")
    weights = np.clip(best.x, 0, cap)
    return weights / weights.sum()


def min_risk_weights(returns, cap=1.0):
    cov = returns.cov().values * DAYS
    return _solve(lambda w: w @ cov @ w, returns.shape[1], cap=cap)


def max_sharpe_weights(returns, rf, cap=1.0):
    return _solve(lambda w: -portfolio_point(w, returns, rf)[2], returns.shape[1], cap=cap)


def max_return_weights(returns, cap=1.0):
    """Fill the bank with the highest past return up to the cap, then the next one."""
    weights, left = np.zeros(returns.shape[1]), 1.0
    for i in np.argsort(-returns.mean().values):
        weights[i] = min(cap, left)
        left -= weights[i]
    return weights


def mean_reversion_weights(prices, window=60):
    """More money to banks trading further below their own 60-day average price."""
    gap = (prices.rolling(window).mean().iloc[-1] - prices.iloc[-1]) / prices.rolling(window).std().iloc[-1]
    cheap = gap.clip(lower=0).values
    if cheap.sum() == 0:  # nothing is below its average
        return np.full(len(cheap), 1 / len(cheap))
    return cheap / cheap.sum()


def all_portfolios(prices_all, years, rf, cap=1.0):
    returns = last_years(prices_all.pct_change().dropna(), years)
    n = returns.shape[1]
    return returns, {
        "Best Sharpe": max_sharpe_weights(returns, rf, cap),
        "Minimum risk": min_risk_weights(returns, cap),
        "Maximum return": max_return_weights(returns, cap),
        "Mean reversion": mean_reversion_weights(prices_all),
        "Equal weight": np.full(n, 1 / n),
    }


def efficient_frontier(returns, cap=1.0, points=40):
    """Lowest possible risk for each level of return."""
    mean, cov = returns.mean().values * DAYS, returns.cov().values * DAYS
    low = float(mean @ min_risk_weights(returns, cap))
    high = float(mean @ max_return_weights(returns, cap))
    rows = []
    for target in np.linspace(low, high, points):
        rule = {"type": "eq", "fun": lambda w, t=target: w @ mean - t}
        try:
            w = _solve(lambda w: w @ cov @ w, len(mean), (rule,), cap)
        except RuntimeError:
            continue
        rows.append((np.sqrt(w @ cov @ w), w @ mean, *w))
    return pd.DataFrame(rows, columns=["risk", "return", *returns.columns])


def random_portfolios(returns, cap=1.0, count=2000):
    """2,000 random mixes, as in the class notebook, that respect the cap."""
    rng = np.random.default_rng(42)
    w = rng.random((200_000, returns.shape[1]))
    w /= w.sum(axis=1, keepdims=True)
    w = w[w.max(axis=1) <= cap][:count]
    ret = w @ returns.mean().values * DAYS
    risk = np.sqrt(np.einsum("ij,jk,ik->i", w, returns.cov().values * DAYS, w))
    return pd.DataFrame({"risk": risk, "return": ret})


def unseen_test(returns, rf, cap=1.0, share=0.7):
    """Choose weights on the first 70% of days, then measure them on the last 30%."""
    cut = int(len(returns) * share)
    past, later = returns.iloc[:cut], returns.iloc[cut:]
    n = returns.shape[1]
    mixes = {"Best Sharpe": max_sharpe_weights(past, rf, cap), "Minimum risk": min_risk_weights(past, cap),
             "Maximum return": max_return_weights(past, cap), "Equal weight": np.full(n, 1 / n)}
    table = {name: performance(later @ w, rf) for name, w in mixes.items()}
    return later.index[0], pd.DataFrame(table).T


# ---------------------------------------------------------------- ARDL
def stationarity(prices):
    """ADF test: ARDL needs each series to be steady in levels or after one difference."""
    rows = {}
    for bank in prices:
        log_price = np.log(prices[bank])
        rows[bank] = {"Price p-value": adfuller(log_price, result_object=False)[1],
                      "Return p-value": adfuller(log_price.diff().dropna(), result_object=False)[1]}
    return pd.DataFrame(rows).T


def pick_ardl(y, x, maxlag=5, ic="aic"):
    """The ARDL model with the lag lengths that give the lowest AIC (or BIC).

    With up to three other banks, every bank gets its own lag length. With more, a full search
    would try tens of thousands of models, so all the other banks share one lag length.
    """
    if x.shape[1] <= 3:
        return ardl_select_order(y, maxlag, x, maxlag, trend="c", ic=ic).model
    fits = {(p, q): ARDL(y, p, x, q, trend="c", hold_back=maxlag).fit()
            for p in range(1, maxlag + 1) for q in range(maxlag + 1)}
    p, q = min(fits, key=lambda k: getattr(fits[k], ic))
    return ARDL(y, p, x, q, trend="c", hold_back=maxlag)


def run_ardl(prices_all, years, target, ic="aic", maxlag=5):
    """Explain one bank's daily return using its own past returns and the other banks' returns."""
    data = last_years(np.log(prices_all).diff().dropna() * 100, years)
    dates = data.index
    data = data.reset_index(drop=True)
    y, x = data[target], data.drop(columns=target)
    model = pick_ardl(y, x, maxlag, ic)
    # HAC errors stay reliable when quiet and stormy periods cluster together
    fit = model.fit(cov_type="HAC", cov_kwds={"maxlags": 5})
    table = pd.DataFrame({"Effect": fit.params, "p-value": fit.pvalues})

    past = [i for i, name in enumerate(table.index) if ".L" in name and not name.endswith(".L0")]
    past_p = None
    if past:
        picks = np.zeros((len(past), len(table)))
        picks[range(len(past)), past] = 1
        past_p = float(fit.wald_test(picks, use_f=False, scalar=True).pvalue)

    resid = fit.resid
    actual = y.loc[resid.index]
    r2 = 1 - (resid ** 2).sum() / ((actual - actual.mean()) ** 2).sum()
    # The same model using only past values, to show how little can be predicted
    lagged = pd.concat({f"{c}{k}": data[c].shift(k) for c in data for k in range(1, maxlag + 1)}, axis=1).dropna()
    a = np.column_stack([np.ones(len(lagged)), lagged])
    b = y.loc[lagged.index]
    err = b - a @ np.linalg.lstsq(a, b, rcond=None)[0]
    n, k = a.shape
    # Adjusted R-squared: corrected for the number of lags used
    past_r2 = 1 - ((err ** 2).sum() / (n - k)) / (((b - b.mean()) ** 2).sum() / (n - 1))
    return {"table": table, "past_p": past_p, "r2": r2, "past_r2": past_r2, "days": len(actual),
            "history": pd.DataFrame({"Actual": actual.values, "Model": (actual - resid).values}, index=dates[resid.index]),
            "leftover_p": float(acorr_ljungbox(resid, lags=[10])["lb_pvalue"].iloc[0]),
            "own_lags": len([i for i in table.index if i.startswith(f"{target}.L")])}


def what_if(table, target, moves, days=6):
    """Expected move in the target bank, day by day, if the other banks move today and then stay still."""
    effect, path = table["Effect"], []
    for day in range(days):
        total = sum(effect.get(f"{bank}.L{day}", 0.0) * move for bank, move in moves.items())
        total += sum(effect.get(f"{target}.L{k}", 0.0) * path[day - k] for k in range(1, day + 1))
        path.append(total)
    return path


def bounds_test(prices_all, years, target, maxlag=5):
    """Pesaran bounds test: do the prices share a long-run relationship?"""
    data = last_years(np.log(prices_all), years).reset_index(drop=True)
    y, x = data[target], data.drop(columns=target)
    picked = pick_ardl(y, x, maxlag)
    order = {c: 1 for c in x}
    for name, lags in (picked.dl_lags or {}).items():
        order[name] = max(1, max(lags))
    own = max(1, max(picked.ar_lags or [1]))
    fit = UECM(y, own, x, order, trend="c").fit()
    test = fit.bounds_test(case=3)
    crit = test.critical_values.loc[95.0]
    # Short run: same-day effect of a 1% move in each bank. Long run: the settled effect once prices
    # are back on their shared path (meaningful only if the test finds a link). Speed: share of a gap
    # from that path closed each day (the error-correction term).
    speed = float(fit.params[f"{target}.L1"])
    runs = pd.DataFrame({"Short run (same day)": [float(fit.params.get(f"D.{c}.L0", np.nan)) for c in x],
                         "Long run": [-float(fit.ci_params[c]) for c in x]}, index=list(x))
    return {"stat": float(test.statistic), "lower": float(crit["lower"]), "upper": float(crit["upper"]),
            "runs": runs, "speed": speed}


# ---------------------------------------------------------------- algo trading
STRATEGIES = ["SMA crossover", "EMA crossover", "MACD", "RSI", "Bollinger Bands", "Momentum"]  # the class six; trading.RULES has all
CLASS_RULE = {"fast": 12, "slow": 26, "low": 30, "high": 70, "width": 2.0, "lookback": 20}  # 12/26 is the class setting


def indicators(close, fast=12, slow=26, width=2.0, lookback=20, **_):
    out = pd.DataFrame({"Price": close})
    out["Fast"], out["Slow"] = close.rolling(fast).mean(), close.rolling(slow).mean()
    # Exponential averages give more weight to recent days, so they react faster than simple ones
    out["FastEMA"] = close.ewm(span=fast, adjust=False, min_periods=fast).mean()
    out["SlowEMA"] = close.ewm(span=slow, adjust=False, min_periods=slow).mean()
    out["Momentum"] = close / close.shift(lookback) - 1
    out["MACD"] = close.ewm(span=12, adjust=False).mean() - close.ewm(span=26, adjust=False).mean()
    out["Signal"] = out["MACD"].ewm(span=9, adjust=False).mean()
    change = close.diff()
    gain = change.clip(lower=0).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    loss = (-change.clip(upper=0)).ewm(alpha=1 / 14, adjust=False, min_periods=14).mean()
    out["RSI"] = 100 - 100 / (1 + gain / loss)
    middle, spread = close.rolling(20).mean(), close.rolling(20).std()
    out["Upper"], out["Lower"] = middle + width * spread, middle - width * spread
    return out


def buy_signal(ind, strategy, low=30, high=70, **_):
    """1 = buy, 0 = sell, for every day."""
    if strategy == "SMA crossover":
        return (ind["Fast"] >= ind["Slow"]).astype(int).where(ind["Slow"].notna())
    if strategy == "EMA crossover":
        return (ind["FastEMA"] >= ind["SlowEMA"]).astype(int).where(ind["SlowEMA"].notna())
    if strategy == "Momentum":  # buy while the price is above its level some days ago
        return (ind["Momentum"] > 0).astype(int).where(ind["Momentum"].notna())
    if strategy == "MACD":
        return (ind["MACD"] >= ind["Signal"]).astype(int)
    # RSI and Bollinger: buy when very low, sell when very high, keep the last signal in between
    if strategy == "RSI":
        buy, sell = ind["RSI"] < low, ind["RSI"] > high
    else:
        buy, sell = ind["Price"] < ind["Lower"], ind["Price"] > ind["Upper"]
    return pd.Series(np.select([buy, sell], [1, 0], np.nan), index=ind.index).ffill()


def backtest(close, volume, years, strategy, rf, short=True, cost=0.001, use_volume=False, highs=None, lows=None, **rule):
    """Follow a trading rule from trading.py; `rule` holds the visitor's own settings for it."""
    import trading

    signal, over, panel, _ = trading.signal(strategy, close, highs, lows, volume, **rule)
    ind = pd.DataFrame({"Price": close, **over, **panel})
    if use_volume:  # change position only on days with above-average volume
        signal = signal.where(volume > volume.rolling(20).mean()).ffill()
    position = signal.map({1: 1, 0: -1 if short else 0}).fillna(0)
    ind["Position"] = position
    ind["Return"] = close.pct_change()
    # Trade the day AFTER the signal, as in class, so the test never uses future prices
    held = position.shift(1).fillna(0)
    ind["Strategy"] = ind["Return"] * held - cost * held.diff().abs().fillna(0)
    ind["Held"] = held
    ind["Change"] = position.diff().fillna(0)
    ind = last_years(ind, years).dropna(subset=["Return"])
    return ind, performance(ind["Strategy"], rf), performance(ind["Return"], rf)


def trade_log(data):
    """One row for each stretch of days with the same position."""
    block = (data["Held"] != data["Held"].shift()).cumsum()
    rows = []
    for _, days in data.groupby(block):
        if days["Held"].iloc[0] != 0:
            rows.append({"Position": "Buy" if days["Held"].iloc[0] > 0 else "Short", "First day": days.index[0],
                         "Last day": days.index[-1], "Days": len(days),
                         "Result": (1 + days["Strategy"]).prod() - 1})
    return pd.DataFrame(rows, columns=["Position", "First day", "Last day", "Days", "Result"])


FAST, SLOW = [5, 8, 12, 15, 20], [26, 35, 50, 75, 100]


def sma_grid(close, volume, years, rf, short, cost, use_volume=False):
    """Total return for 25 pairs of moving averages, plus a fair test of the best pair."""
    grid, early = pd.DataFrame(index=FAST, columns=SLOW, dtype=float), {}
    for f in FAST:
        for w in SLOW:
            data, algo, _ = backtest(close, volume, years, "SMA crossover", rf, short, cost, use_volume, fast=f, slow=w)
            cut = int(len(data) * 0.7)
            grid.loc[f, w] = algo["Total return"]
            early[f, w] = ((1 + data["Strategy"].iloc[:cut]).prod() - 1, (1 + data["Strategy"].iloc[cut:]).prod() - 1,
                           (1 + data["Return"].iloc[cut:]).prod() - 1)
    best = max(early, key=lambda k: early[k][0])
    return grid, {"pair": best, "early": early[best][0], "later": early[best][1], "hold": early[best][2]}


# ---------------------------------------------------------------- final verdict
def verdict(close, volume, rf):
    """One row per bank, with a simple published rule for the label."""
    returns = close.pct_change().dropna()
    rows = {}
    for bank in close:
        one, five = (performance(last_years(returns[bank], y), rf) for y in (1, 5))
        good = int(one["Yearly return"] > rf) + int(five["Yearly return"] > rf)
        rows[bank] = {
            "1-year return": one["Yearly return"], "5-year return": five["Yearly return"],
            "1-year Sharpe": one["Sharpe ratio"], "5-year Sharpe": five["Sharpe ratio"],
            "Yearly risk": five["Yearly risk"], "Worst fall": five["Worst fall"],
            "Signal now": "Buy" if buy_signal(indicators(close[bank]), "SMA crossover").iloc[-1] == 1 else "Sell",
            "Verdict": ["Weak", "Mixed", "Strong"][good],
        }
    return pd.DataFrame(rows).T
