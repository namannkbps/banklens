"""The landing page: a custom website (HTML, CSS and JavaScript in this folder) fed with live numbers from Python."""
import base64
import json
import re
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
        js=(HERE / "share.js").read_text(encoding="utf-8") + (HERE / "landing.js").read_text(encoding="utf-8"),
        isolate_styles=False,
    )


def component(**kwargs):
    stamp = tuple((HERE / f).stat().st_mtime for f in ("landing.css", "landing.js", "share.js"))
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
    for section, path, title, _, text in [*ui.STORY[1:], ui.BANKERS]:
        name = SHORT.get(section, section)
        if not groups or groups[-1]["s"] != name:
            groups.append({"s": name, "pages": []})
        groups[-1]["pages"].append({"t": title, "p": path, "x": text, "m": PLAIN.get(title, "")})
    return groups


# One plain line for each page that uses a technical method, shown under its link on the website
PLAIN = {
    "Risk Forecast": "How much a share may swing, and what a bad day could cost you.",
    "Shocks (VAR)": "See how a fall in one bank spreads to the others.",
    "ARDL": "What explains a bank's move today: its own past, or the other banks.",
    "Forecasting": "Nine models estimate the next few days from past prices.",
    "Machine Learning": "Three models estimate whether the share will rise or fall.",
    "Credit Risk": "The lender's side: score a borrower and see what a bad loan costs.",
    "Portfolio": "Find the mix with the best return for its risk.",
    "Algo Trading": "Test a buy-and-sell rule on past prices.",
}


def show():
    raw, live = ui.market()
    _, rf = ui.settings()
    data = market_summary(raw.index[-1], rf)
    names = [b["n"] for b in data["banks"]]
    quick, largest, caps = {ui.GROUP_NAME: [b for b in ui.GROUP if b in names]}, [b for b in core.LARGEST if b in names], {}
    try:
        sizes = ui.company_figures()[0]["Market cap (₹ cr)"].reindex(names).dropna().sort_values(ascending=False)
        if len(sizes) >= 2:  # keep the fixed list if the market-cap lookup came back empty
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
        "1 · Meet the banks": ("How good is this bank?", "Check its health, its share price and its risks, and see how it compares with the others."),
        "2 · How they move together": ("Which banks move together?", "When one bank falls, see which others react, and by how much."),
        "3 · Look ahead": ("What could happen next?", "Models estimate where prices may go. Each one shows how often it was right before."),
        "4 · Put your money to work": ("How can I allocate my money?", "Enter an amount and get a buy list. Then compare mixes, trading rules and monthly investing."),
        "5 · Decide": ("What is my decision?", "Answer three questions. Get your own mix and a report to download."),
    }
    story = [{"n": f"0{i + 1}", "k": f"Step {i + 1}", "t": blurbs[s][0], "d": blurbs[s][1], "pages": steps[s]}
             for i, s in enumerate(order)]
    payload = {
        **data, "picks": [b for b in st.session_state.get("banks") or [] if b in names], "largest": largest,
        "profile": "views/bank.py", "quick": quick, "groups": ["Private", "Government", "Small finance"],
        "story": story, "planner": "views/planner.py", "pages": [{"t": t, "p": p} for _, p, t, _, _ in ui.STORY], "menu": _menu(), "rf": rf, "most": ui.MOST,
        "view": ui.detected_view(), "phone_width": ui.PHONE_WIDTH, "live": live, "caps": caps, "fresh": ui.freshness(raw.index[-1]), "group": ui.GROUP_NAME,
        "methods": "views/methods.py", "yes_story": "views/story.py", "team": _team(),
        "find": search_index(), "steps_total": len(ui.STORY) - 1,
    }
    component(key="landing", data=payload, on_action_change=_act)
    # While the visitor reads this page, fit the slow models for their banks in the background
    if not st.session_state.get("offline"):
        import slow
        slow.warm(ui.finished(raw), ui.chosen(), st.session_state.get("years", 5), ui.index_returns(done=True))
    go = st.session_state.pop("_go", None)
    if go:
        st.switch_page(go)


@st.cache_resource(show_spinner=False)
def _search_component(stamp):
    return st.components.v2.component(
        "banklens_search",
        css=(HERE / "search.css").read_text(encoding="utf-8"),
        js=(HERE / "share.js").read_text(encoding="utf-8") + (HERE / "search.js").read_text(encoding="utf-8"),
        isolate_styles=False,
    )


def _team():
    """Who made the app, from data/team.json (edit that file to change names or contact links)."""
    path = pathlib.Path(__file__).resolve().parent.parent / "data" / "team.json"
    try:
        team = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {"members": []}
    try:
        logo = (path.parent.parent / "web" / "nmims.png").read_bytes()
        team["logo"] = "data:image/png;base64," + base64.b64encode(logo).decode()
    except OSError:
        pass
    return team


# Other words people may type for each page (the search also reads each page's title and description)
KEYWORDS = {
    "views/screener.py": "screen filter sort value pe p/e pb p/b roe dividend cheap list",
    "views/compare.py": "returns growth side by side chart beta correlation drawdown",
    "views/risk.py": "garch arch volatility var value at risk monte carlo simulation",
    "views/shocks.py": "var vector autoregression impulse response granger contagion vecm cointegration johansen",
    "views/ardl.py": "lag lags autoregressive distributed bounds test explain",
    "views/forecast.py": "arima predict price forecast moving average models",
    "views/ml.py": "machine learning ai random forest predict up down",
    "views/credit.py": "loan default borrower credit score lending german",
    "views/planner.py": "invest buy list money shares plan",
    "views/portfolio.py": "markowitz sharpe frontier mix weights optimise optimize diversify",
    "views/algo.py": "trading rule backtest strategy signals",
    "views/calculator.py": "sip lump sum monthly compound one time investment",
    "views/verdict.py": "decide report pdf recommendation mix final",
    "views/story.py": "yes bank history crisis rana kapoor moratorium at-1 bonds rescue",
    "views/methods.py": "methods sources formulas data how calculated",
}


def search_index():
    """Pages and terms the search boxes can find. A term opens the first step page that explains it."""
    global _INDEX
    if _INDEX:
        return _INDEX
    root = pathlib.Path(__file__).resolve().parent.parent
    pages, where = [], {}
    for section, path, title, _, text in [*ui.STORY[1:], ui.BANKERS]:
        tag = section if section == ui.BANKERS[0] else f"Step {section[0]}"
        pages.append({"t": title, "p": path, "x": text, "s": tag, "k": KEYWORDS.get(path, "")})
        try:
            source = (root / path).read_text(encoding="utf-8")
        except OSError:
            continue
        for key in re.findall(r'explain\("([a-z_]+)"', source):
            where.setdefault(key, (path, title))
    pages += [
        {"t": "YES Bank's story", "p": "views/story.py", "x": "Our group's bank from 2005 to today, in ten moments.",
         "s": "Story", "k": KEYWORDS["views/story.py"]},
        {"t": "All methods", "p": "views/methods.py", "x": "Every model and data source in one table.",
         "s": "Reference", "k": KEYWORDS["views/methods.py"]},
    ]
    where.setdefault("beta", ("views/compare.py", "Compare Banks"))
    terms = []
    for key, (title, text, *_) in ui.TERMS.items():
        path, page = where.get(key, ("views/methods.py", "All methods"))
        title = re.sub(r"^(an?|the|in the) ", "", title)
        title = title[0].upper() + title[1:]
        terms.append({"t": title, "x": text, "p": path, "w": page})
    _INDEX = {"pages": pages, "terms": terms}
    return _INDEX


_INDEX = None
PAGE_PATHS = {path for _, path, *_ in ui.STORY} | {"views/story.py", "views/methods.py", "views/bank.py", ui.BANKERS[1]}


def share_text(banks):
    """The line that goes with a shared link, naming the banks in it."""
    short = [b for b in banks][:3]
    if not short:
        return "Indian bank shares, compared on AXIOM"
    more = f" and {len(banks) - 3} more" if len(banks) > 3 else ""
    return ", ".join(short) + more + " on AXIOM"


def top_search():
    """The search box in the top bar of every analysis page. Picking a bank opens its profile."""
    raw = ui.market()[0]
    _, rf = ui.settings()
    data = market_summary(raw.index[-1], rf)
    banks = [{k: b[k] for k in ("n", "t", "g", "p", "c")} for b in data["banks"]]
    largest = [b for b in core.LARGEST if b in {x["n"] for x in banks}]
    stamp = tuple((HERE / f).stat().st_mtime for f in ("search.css", "search.js", "share.js"))
    here = next(({"p": p, "t": t, "s": f"Step {s[0]}"} for s, p, t, _, _ in ui.STORY[1:]
                 if t == st.session_state.get("_page")), None)
    with st.container(key="topsearch"):
        _search_component(stamp)(key="topsearch_box", data={
            "banks": banks, "largest": largest, "view": ui.detected_view(), "phone_width": ui.PHONE_WIDTH,
            "find": search_index(), "here": here, "seen": sorted(st.session_state.get("seen", set())),
            "share": share_text(ui.chosen() if ui.picked_by_visitor() else [])},
            on_pick_change=_picked, on_screen_change=_screen, on_seen_change=_seen)
    if st.session_state.pop("_go_bank", False):
        st.switch_page("views/bank.py")
    go = st.session_state.pop("_go_page", None)
    if go:
        st.switch_page(go)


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
    elif pick.get("page") in PAGE_PATHS:
        st.session_state["_go_page"] = pick["page"]


def _seen():
    """Pages this visitor opened on earlier visits (kept in their browser), so the step ticks survive a refresh."""
    titles = ((st.session_state.get("topsearch_box") or {}).get("seen") or {}).get("titles") or []
    valid = {title for _, _, title, _, _ in ui.STORY}
    st.session_state.setdefault("seen", set()).update(t for t in titles if t in valid)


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
    if action.get("go") in PAGE_PATHS:
        st.session_state["_go"] = action["go"]
