"""The landing page: a custom website (HTML, CSS and JavaScript in this folder) fed with live numbers from Python."""
import json
import pathlib
from pathlib import Path

import numpy as np
import pandas as pd
import streamlit as st

import core
import ui

HERE = Path(__file__).parent


@st.cache_resource(show_spinner=False)
def _component(stamp):
    """Registered once, and again only when landing.css or landing.js change.

    The JavaScript runs in the page itself (not in a frame), so it can use WebGL and follow the page's scroll.
    """
    return st.components.v2.component(
        "banklens_landing",
        css=(HERE / "landing.css").read_text(encoding="utf-8"),
        js=(HERE / "landing.js").read_text(encoding="utf-8"),
        isolate_styles=False,
    )


def component(**kwargs):
    stamp = tuple((HERE / f).stat().st_mtime for f in ("landing.css", "landing.js"))
    return _component(stamp)(**kwargs)


def _round(values, digits=2):
    return [None if pd.isna(v) else round(float(v), digits) for v in values]


@st.cache_data(ttl=3600, show_spinner=False)
def market_summary(last_day, rf):
    """Live figures for every listed bank. `last_day` makes the cache refresh when new prices arrive."""
    raw = ui.market()[0]
    close = raw["Close"]
    names = core.available(raw)
    group_of = ui.group_of()
    banks = []
    for bank in names:
        price = close[bank].dropna()
        daily = price.pct_change().dropna()
        year = price.tail(252)
        vol = raw["Volume"][bank].reindex(price.index).fillna(0) if "Volume" in raw else None
        one, five = (core.performance(core.last_years(daily, y), rf) for y in (1, 5))
        good = int(one["Yearly return"] > rf) + int(five["Yearly return"] > rf)
        banks.append({
            "n": bank, "t": core.BANKS[bank].replace(".NS", ""), "g": group_of.get(bank, "Private"), "p": round(float(price.iloc[-1]), 2),
            "c": float(price.iloc[-1] / price.iloc[-2] - 1), "s": _round(price.tail(60)),
            "r1": float(one["Yearly return"]), "r5": float(five["Yearly return"]),
            "v1": float(one["Yearly risk"]), "v5": float(five["Yearly risk"]), "f5": float(five["Worst fall"]),
            "rt": ["Weak", "Mixed", "Strong"][good],
            # The last trading day: traded value (₹ crore), the last 5 days, and where it sits in its 52-week range
            "tv": round(float(price.iloc[-1] * vol.iloc[-1]) / 1e7, 1) if vol is not None else None,
            "c5": float(price.iloc[-1] / price.iloc[-6] - 1) if len(price) > 5 else None,
            "hi": round(float(year.max()), 2), "lo": round(float(year.min()), 2),
            "y": round((price.index[-1] - max(price.index[0], price.index[-1] - pd.DateOffset(years=5))).days / 365.25, 1),
        })
    closes = close[names]
    weekly = core.last_years(closes, 5).resample("W-FRI").last()
    weekly = weekly[weekly.index <= closes.index[-1]]
    if weekly.index[-1] != closes.index[-1]:
        weekly.loc[closes.index[-1]] = closes.iloc[-1]
    daily = core.last_years(closes, 1)
    pack = lambda table: {"d": [f"{d:%d %b %Y}" for d in table.index], "p": {b: _round(table[b]) for b in names}}
    wk = pack(weekly)
    wk["i"] = _round(close[core.INDEX].ffill().reindex(weekly.index, method="ffill"))  # Bank Nifty, for the race
    return {"banks": banks, "wk": wk, "dy": pack(daily), "asof": f"{closes.index[-1]:%d %B %Y}",
            "day": f"{closes.index[-1]:%A, %d %B %Y}", "prev": f"{closes.index[-2]:%A, %d %B}"}


# The left-hand menu: the same five steps and pages as the app's own menu
SHORT = {"2 · How they move together": "2 · Move together", "4 · Put your money to work": "4 · Invest"}


def _menu():
    groups = []
    for section, path, title, _, text in ui.STORY[1:]:
        name = SHORT.get(section, section)
        if not groups or groups[-1]["s"] != name:
            groups.append({"s": name, "pages": []})
        groups[-1]["pages"].append({"t": title, "p": path, "x": text, "m": PLAIN.get(title, "")})
    return groups


# One plain line for each page that uses a technical method, shown under its link on the website
PLAIN = {
    "Risk Forecast": "GARCH = how jumpy a share is today. VaR = a loss so big it should happen on only 1 day in 20.",
    "Shocks (VAR)": "VAR = all your banks modelled together. VECM = the pull that keeps tied prices together.",
    "ARDL": "Today's move explained by the bank's own past days and the other banks, short run and long run.",
    "Forecasting": "ARIMA and other models look for patterns in past prices to guess the next few days.",
    "Machine Learning": "A random forest: hundreds of small yes/no trees vote on tomorrow's direction.",
    "Credit Risk": "Credit scoring on the German Credit data: the chance a borrower defaults, and what a bad loan costs.",
    "Portfolio": "Sharpe ratio = return for each unit of risk. The frontier holds the best mixes.",
    "Algo Trading": "A fixed rule buys and sells for you. Backtesting tries it on past prices.",
}


def show():
    raw, live = ui.market()
    _, rf = ui.settings()
    data = market_summary(raw.index[-1], rf)
    names = [b["n"] for b in data["banks"]]
    quick, largest, caps = {ui.GROUP_NAME: [b for b in ui.GROUP if b in names]}, [b for b in core.LARGEST if b in names], {}
    try:
        sizes = ui.company_figures()[0]["Market cap (₹ cr)"].reindex(names).dropna().sort_values(ascending=False)
        largest = list(sizes.index[:6])
        quick["Largest 10"] = list(sizes.index[:10])
        caps = {b: round(float(v)) for b, v in sizes.items()}
    except Exception:  # the page still works without company figures
        pass
    label = {"Big private banks": "Big private", "Other private banks": "Other private",
             "Government banks": "Government", "Small finance and payments banks": "Small finance"}
    for g, members in core.GROUPS.items():
        quick[label[g]] = [b for b in members if b in names][:ui.MOST]
    steps, order = {}, []
    for section, path, title, _, text in ui.STORY[1:]:
        if section not in steps:
            order.append(section)
            steps[section] = []
        steps[section].append({"t": title, "p": path, "x": text, "m": PLAIN.get(title, "")})
    blurbs = {
        "1 · Meet the banks": ("Meet the banks.", "Screen every listed bank with 26 ready screens or your own, compare any of them side by side, "
                               "then see how risky each one is today."),
        "2 · How they move together": ("See how they move together.", "When one bank falls, who else gets hit? Shock maps, lead-and-lag tests and long-run links."),
        "3 · Look ahead": ("Look ahead.", "Nine time-series models and three machine-learning models try to call what comes next, tested on days they never saw. Then score a borrower's credit risk."),
        "4 · Put your money to work": ("Put your money to work.", "Enter your money and how many banks, from 2 to 20, "
                                       "and get a buy list. Then build portfolios, test trading rules and plan a SIP."),
        "5 · Decide": ("Make the call.", "Three questions turn everything into your own mix and a report to download."),
    }
    story = [{"n": f"0{i + 1}", "k": f"Step {i + 1}", "t": blurbs[s][0], "d": blurbs[s][1], "pages": steps[s]}
             for i, s in enumerate(order)]
    payload = {
        **data, "picks": [b for b in st.session_state.get("banks") or [] if b in names], "largest": largest,
        "profile": "views/bank.py", "quick": quick, "groups": ["Private", "Government", "Small finance"],
        "story": story, "planner": "views/planner.py", "pages": [{"t": t, "p": p} for _, p, t, _, _ in ui.STORY], "menu": _menu(), "rf": rf, "most": ui.MOST,
        "view": ui.detected_view(), "phone_width": ui.PHONE_WIDTH, "live": live, "caps": caps, "fresh": ui.freshness(raw.index[-1]), "group": ui.GROUP_NAME,
        "methods": "views/methods.py", "yes_story": "views/story.py", "team": _team(),
    }
    component(key="landing", data=payload, on_action_change=_act)
    go = st.session_state.pop("_go", None)
    if go:
        st.switch_page(go)


@st.cache_resource(show_spinner=False)
def _search_component(stamp):
    return st.components.v2.component(
        "banklens_search",
        css=(HERE / "search.css").read_text(encoding="utf-8"),
        js=(HERE / "search.js").read_text(encoding="utf-8"),
        isolate_styles=False,
    )


def _team():
    """Who made the app, from data/team.json (edit that file to change names or contact links)."""
    path = pathlib.Path(__file__).resolve().parent.parent / "data" / "team.json"
    try:
        return json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"members": []}


def top_search():
    """The search box in the top bar of every analysis page. Picking a bank opens its profile."""
    raw = ui.market()[0]
    _, rf = ui.settings()
    data = market_summary(raw.index[-1], rf)
    banks = [{k: b[k] for k in ("n", "t", "g", "p", "c")} for b in data["banks"]]
    largest = [b for b in core.LARGEST if b in {x["n"] for x in banks}]
    stamp = tuple((HERE / f).stat().st_mtime for f in ("search.css", "search.js"))
    with st.container(key="topsearch"):
        _search_component(stamp)(key="topsearch_box", data={"banks": banks, "largest": largest,
                                                             "view": ui.detected_view(), "phone_width": ui.PHONE_WIDTH},
                                 on_pick_change=_picked, on_screen_change=_screen)
    if st.session_state.pop("_go_bank", False):
        st.switch_page("views/bank.py")


def _screen():
    """The page measured the screen: remember its width, so the layout fits it (phone or desktop)."""
    width = ((st.session_state.get("topsearch_box") or {}).get("screen") or {}).get("w")
    if width:
        st.session_state["screen_w"] = int(width)


def _picked():
    pick = (st.session_state.get("topsearch_box") or {}).get("pick") or {}
    if pick.get("bank") in core.BANKS:
        st.session_state["profile_pick"] = pick["bank"]
        st.session_state["_go_bank"] = True


def _act():
    """Runs before the page reruns: apply the visitor's banks and layout, and remember where to go."""
    action = (st.session_state.get("landing") or {}).get("action") or {}
    banks = [b for b in action.get("banks") or [] if b in core.BANKS]
    if len(banks) <= ui.MOST:
        st.session_state["banks"] = banks
    if action.get("bank") in core.BANKS:
        st.session_state["profile_pick"] = action["bank"]
    if action.get("w"):
        st.session_state["screen_w"] = int(action["w"])
    if action.get("go"):
        st.session_state["_go"] = action["go"]
