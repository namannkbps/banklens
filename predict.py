"""Looking ahead: time-series forecasts and machine learning. No website code here."""
import warnings

import numpy as np
import pandas as pd

from core import indicators

# ---------------------------------------------------------------- time-series forecasts
NAIVE = "Last price (benchmark)"


def _arma_path(prices, h, order):
    """Fit AR, MA or ARMA to daily log returns, then turn the forecast returns back into prices."""
    from statsmodels.tsa.arima.model import ARIMA

    returns = np.log(prices).diff().dropna().to_numpy() * 100
    best = None
    for p, q in order:
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ARIMA(returns, order=(p, 0, q), trend="c").fit()
        if best is None or fit.aic < best.aic:
            best = fit
    steps = best.forecast(h) / 100
    return float(prices.iloc[-1]) * np.exp(np.cumsum(steps)), best.model_orders


def _arima_path(prices, h):
    """ARIMA on the log price itself: the "I" (integrated) step differences the price once, so the model
    works on daily changes and adds them back up. A drift term lets the price keep its average trend.
    The best of three small orders is chosen by AIC."""
    from statsmodels.tsa.arima.model import ARIMA

    logs = np.log(prices).to_numpy()
    best = None
    for order in ((1, 1, 0), (0, 1, 1), (1, 1, 1)):
        with warnings.catch_warnings():
            warnings.simplefilter("ignore")
            fit = ARIMA(logs, order=order, trend="t").fit()
        if best is None or fit.aic < best.aic:
            best = fit
    return np.exp(best.forecast(h))


def _ets(prices, h, trend=None, seasonal=None):
    from statsmodels.tsa.holtwinters import ExponentialSmoothing

    with warnings.catch_warnings():
        warnings.simplefilter("ignore")
        fit = ExponentialSmoothing(prices.to_numpy(), trend=trend, seasonal=seasonal,
                                   seasonal_periods=5 if seasonal else None, initialization_method="estimated").fit()
    return fit.forecast(h)


def models(window=20):
    """Each model takes past prices and a number of days, and returns its forecast for those days."""
    weights = np.arange(1, window + 1)
    return {
        NAIVE: lambda y, h: np.repeat(y.iloc[-1], h),
        f"Moving average ({window} days)": lambda y, h: np.repeat(y.iloc[-window:].mean(), h),
        f"Weighted moving average ({window} days)":
            lambda y, h: np.repeat(np.dot(y.iloc[-window:], weights) / weights.sum(), h),
        "Single exponential smoothing": lambda y, h: _ets(y, h),
        "Double exponential (Holt)": lambda y, h: _ets(y, h, trend="add"),
        "Triple exponential (Holt-Winters)": lambda y, h: _ets(y, h, trend="add", seasonal="add"),
        "AR": lambda y, h: _arma_path(y, h, [(p, 0) for p in (1, 2, 3)])[0],
        "MA": lambda y, h: _arma_path(y, h, [(0, q) for q in (1, 2, 3)])[0],
        "ARMA": lambda y, h: _arma_path(y, h, [(p, q) for p in (1, 2) for q in (1, 2)])[0],
        "ARIMA": lambda y, h: _arima_path(y, h),
    }


def forecast_race(prices, horizon, window=20):
    """Hide the last `horizon` days, let every model forecast them, and score each one.

    Then refit every model on all the days and forecast the next `horizon` days.
    """
    train, test = prices.iloc[:-horizon], prices.iloc[-horizon:]
    future_days = pd.bdate_range(prices.index[-1] + pd.Timedelta(days=1), periods=horizon)
    backtest, future, rows = {}, {}, {}
    for name, model in models(window).items():
        guess = np.asarray(model(train, horizon), dtype=float)
        ahead = np.asarray(model(prices, horizon), dtype=float)
        backtest[name] = pd.Series(guess, index=test.index)
        future[name] = pd.Series(ahead, index=future_days)
        error = guess - test.to_numpy()
        rows[name] = {"Typical error (₹)": float(np.sqrt(np.mean(error ** 2))),
                      "Average error (%)": float(np.mean(np.abs(error) / test.to_numpy())),
                      "Forecast (₹)": float(ahead[-1]),
                      "Change from today": float(ahead[-1] / prices.iloc[-1] - 1)}
    table = pd.DataFrame(rows).T.sort_values("Average error (%)")
    return table, pd.DataFrame(backtest), pd.DataFrame(future)


def randomness(prices):
    """Is the price a random walk? ADF on prices and on returns, and Ljung-Box on returns."""
    from statsmodels.stats.diagnostic import acorr_ljungbox
    from statsmodels.tsa.stattools import adfuller

    returns = np.log(prices).diff().dropna()
    return {"price_p": float(adfuller(prices, autolag="AIC", result_object=False)[1]),
            "returns_p": float(adfuller(returns, autolag="AIC", result_object=False)[1]),
            "pattern_p": float(acorr_ljungbox(returns, lags=[10])["lb_pvalue"].iloc[0])}


# ---------------------------------------------------------------- machine learning
def features(close, volume, bank, market, latest=False):
    """What we know at the end of each day, and whether the share rose the next day.
    `latest` gives only the newest day, whose next day hasn't happened yet."""
    price, returns = close[bank], close.pct_change()
    ind = indicators(price)
    others = returns.drop(columns=bank).mean(axis=1) if close.shape[1] > 1 else returns[bank] * 0
    x = pd.DataFrame({
        "Return today": returns[bank],
        "Return yesterday": returns[bank].shift(1),
        "Return over 5 days": price / price.shift(5) - 1,
        "Return over 20 days": price / price.shift(20) - 1,
        "RSI": ind["RSI"],
        "MACD gap": (ind["MACD"] - ind["Signal"]) / price,
        "Gap from 20-day average": price / price.rolling(20).mean() - 1,
        "Risk over 20 days": returns[bank].rolling(20).std(),
        "Volume vs usual": volume[bank] / volume[bank].rolling(20).mean(),
        "Bank Nifty today": market.reindex(price.index),
        "Other banks today": others,
    })
    if latest:
        return x.replace([np.inf, -np.inf], np.nan).ffill().iloc[[-1]]
    rise = (returns[bank].shift(-1) > 0).astype(int)
    tomorrow = returns[bank].shift(-1)
    data = pd.concat([x, rise.rename("Rise"), tomorrow.rename("Tomorrow")], axis=1).replace([np.inf, -np.inf], np.nan)
    return data.dropna()


MODELS = ["Logistic regression", "Decision tree", "Random forest"]


def train_models(data, depth=4, trees=300, share=0.7):
    """Train on the first 70% of days and test on the rest, so the test is always on later, unseen days."""
    from sklearn.ensemble import RandomForestClassifier
    from sklearn.inspection import permutation_importance
    from sklearn.linear_model import LogisticRegression
    from sklearn.metrics import roc_auc_score
    from sklearn.pipeline import make_pipeline
    from sklearn.preprocessing import StandardScaler
    from sklearn.tree import DecisionTreeClassifier, export_text

    x, y = data.drop(columns=["Rise", "Tomorrow"]), data["Rise"]
    cut = int(len(data) * share)
    x_train, x_test, y_train, y_test = x.iloc[:cut], x.iloc[cut:], y.iloc[:cut], y.iloc[cut:]
    built = {
        "Logistic regression": make_pipeline(StandardScaler(), LogisticRegression(max_iter=2000)),
        "Decision tree": DecisionTreeClassifier(max_depth=depth, min_samples_leaf=20, random_state=0),
        "Random forest": RandomForestClassifier(n_estimators=trees, max_depth=depth, min_samples_leaf=20,
                                                random_state=0, n_jobs=-1),
    }
    results, importance = {}, {}
    for name, model in built.items():
        model.fit(x_train, y_train)
        guess = model.predict(x_test)
        chance = model.predict_proba(x_test)[:, 1]
        held = pd.Series(guess, index=x_test.index)
        results[name] = {
            "Accuracy": float((guess == y_test).mean()),
            "Up calls right": float(y_test[guess == 1].mean()) if guess.sum() else np.nan,
            "AUC": float(roc_auc_score(y_test, chance)) if y_test.nunique() > 1 else np.nan,
            "Days called up": float(guess.mean()),
            "calls": held, "chance": pd.Series(chance, index=x_test.index),
        }
        shuffled = permutation_importance(model, x_test, y_test, n_repeats=10, random_state=0, scoring="accuracy")
        importance[name] = pd.Series(shuffled.importances_mean, index=x.columns)
    forest = built["Random forest"]
    logistic = built["Logistic regression"][-1]
    return {
        "results": results, "shuffle": pd.DataFrame(importance),
        "forest": pd.Series(forest.feature_importances_, index=x.columns).sort_values(),
        "tree": pd.Series(built["Decision tree"].feature_importances_, index=x.columns),
        "logistic": pd.Series(logistic.coef_[0], index=x.columns),
        "rules": export_text(built["Decision tree"], feature_names=list(x.columns), max_depth=3, decimals=3),
        "baseline": float(max(y_test.mean(), 1 - y_test.mean())), "up_share": float(y_test.mean()),
        "test_start": x_test.index[0], "train_days": cut, "test_days": len(x_test),
        "tomorrow": data["Tomorrow"].iloc[cut:], "latest": x.iloc[[-1]], "models": built,
    }
