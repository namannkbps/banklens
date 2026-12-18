"""The slow models, in one place, so they can be started early.

Risk Forecast, Shocks, ARDL, Forecasting and Machine Learning each fit models that take several seconds the first time.
While a visitor reads the home page, `warm` runs them in the background for the banks and period they have chosen,
with each page's default settings. When the visitor opens one of those pages, its result is already in the cache.
"""
import threading

import streamlit as st

import core
import extras
import predict

FOCUS = 6  # pages that draw one line per bank show the first six (ui.FOCUS)


@st.cache_data(show_spinner="Measuring today's risk...")
def risk_now(returns, kind):
    return {bank: extras.garch(returns[bank], kind=kind) for bank in returns}


@st.cache_data(show_spinner="Modelling the banks together...")
def shocks_work(close, years):
    returns = core.last_years(close.pct_change().dropna(), years)
    fit, lags = extras.var_model(returns)
    return returns, lags, bool(fit.is_stable()), extras.leads(returns), extras.long_run(core.last_years(close, years))


@st.cache_data(show_spinner="Testing different lags...")
def ardl_work(close, years, target, ic, maxlag):
    return (core.run_ardl(close, years, target, ic, maxlag), core.bounds_test(close, years, target, maxlag),
            core.stationarity(core.last_years(close, years)))


@st.cache_data(show_spinner="Racing the models...")
def race(prices, horizon, window):
    return (*predict.forecast_race(prices, horizon, window), predict.randomness(prices))


@st.cache_data(show_spinner="Training the models...")
def train(close, volume, bank, market, depth, trees):
    data = predict.features(close, volume, bank, market)
    out = predict.train_models(data, depth, trees)
    out.pop("models")
    return data, out


# ---------------------------------------------------------------- starting them early
_started, _lock = set(), threading.Lock()


def warm(raw, banks, years, market):
    """Start the slow models for these banks in the background, once per set of banks, period and price day."""
    key = (tuple(banks), years, str(raw.index[-1]))
    with _lock:
        if key in _started:
            return
        _started.add(key)
    threading.Thread(target=_run, args=(raw, list(banks), years, market), daemon=True, name="banklens-warm").start()


def _run(raw, banks, years, market):
    """Each page's default view, in the order a visitor meets them. A failure only means that page computes as usual."""
    few = banks[:FOCUS] if len(banks) > FOCUS else banks
    close_few, _ = core.split(raw, few)
    close_all, volume_all = core.split(raw, banks)
    first = list(close_all)[0]
    jobs = [
        lambda: risk_now(core.last_years(close_few.pct_change().dropna(), years), "GARCH"),
        lambda: shocks_work(close_few, years),
        lambda: ardl_work(close_few[[list(close_few)[0], *list(close_few)[1:]]], years, list(close_few)[0], "aic", 5),
        lambda: race(core.last_years(close_all[first], years), 20, 20),
        lambda: train(core.last_years(close_all, years), core.last_years(volume_all, years), first, market, 4, 300),
    ]
    for job in jobs:
        try:
            job()
        except Exception:  # the page will compute it itself, and show any problem there
            pass
