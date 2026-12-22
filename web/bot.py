"""Axi, the helper bot in the bottom-right corner of every page.

Python gathers the figures and explanations the app already uses; web/bot_brain.js works out the answers in the
visitor's own browser (so a slow model page never holds up a reply), and web/bot.js and bot.css draw the bot and its
chat window. Questions it cannot answer that way go to an AI (web/ai.py) when the app has a key for one, and otherwise
are looked up on Wikipedia by the browser."""
import re
from pathlib import Path

import pandas as pd
import streamlit as st

import core
import fundamentals
import plan
import ui
from web import ai, landing

HERE = Path(__file__).parent
FILES = ("bot.css", "bot_brain.js", "bot.js")
FIGURES = {"pe": "P/E", "pb": "P/B", "roe": "ROE", "roa": "ROA", "nim": "NIM", "ci": "Cost to income", "lg": "Loan growth",
           "pg": "Profit growth", "dy": "Dividend yield", "cap": "Market cap (₹ cr)", "tp": "Analyst target", "an": "Analysts"}
SHARE = {"ret": "Yearly return", "risk": "Yearly risk", "sharpe": "Sharpe", "fall": "Worst fall", "beta": "Beta"}


@st.cache_resource(show_spinner=False)
def _component(stamp):
    css, brain, js = ((HERE / f).read_text(encoding="utf-8") for f in FILES)
    return st.components.v2.component("axiom_bot", css=css, js=brain + js, isolate_styles=False)


def _number(value, digits=4):
    return None if value is None or pd.isna(value) else round(float(value), digits)


@st.cache_data(ttl=3600, show_spinner=False)
def _banks(last_day, years, rf, figures):
    """Every bank's price, share measures (same period and method as the Screener) and company figures."""
    raw = ui.market()[0]
    stats = plan.bank_stats(raw["Close"][core.available(raw)], years, rf, raw["Close"][core.INDEX])
    out = []
    for b in landing.market_summary(last_day, rf)["banks"]:
        name = b["n"]
        row = {k: b[k] for k in ("n", "t", "g", "p", "c", "c5", "hi", "lo", "y")}
        row |= {"r1": _number(b["r1"]), "r5": _number(b["r5"]), "c": _number(b["c"], 5), "c5": _number(b["c5"])}
        row |= {k: _number(stats[col].get(name)) for k, col in SHARE.items()}
        if name in figures.index:
            row |= {k: _number(figures.at[name, col]) for k, col in FIGURES.items() if col in figures}
        if row.get("tp"):
            row["up"] = _number(row["tp"] / row["p"] - 1)
        out.append(row)
    return out


@st.cache_data(show_spinner=False)
def _words():
    """Explanations: the app's terms, measures and trading rules. They change only with the code."""
    plain = lambda s: re.sub(r"<[^>]+>", "", s)
    read = {plain(text): plain(how) for _, text, how in ui.TERMS.values()}
    find = landing.search_index()
    terms = [{**{k: plain(t[k]) for k in ("t", "x", "p")}, "r": read.get(plain(t["x"]), "")} for t in find["terms"]]
    health = ui.health()
    return {
        "terms": terms, "pages": find["pages"], "rules": [{"t": k, "x": v} for k, v in ui.RULES.items()],
        "means": {k: fundamentals.MEANINGS.get(k, v) for k, v in fundamentals.COLUMNS.items()},
        "formulas": fundamentals.COLUMNS,
        "health": {"as_of": health["as_of"], "measures": {k: {"means": v["means"]} for k, v in health["measures"].items()},
                   "banks": {b: {m: v.get(m) for m in health["measures"]} for b, v in health["banks"].items()}},
    }


def payload():
    raw = ui.market()[0]
    years, rf = ui.settings()
    index = raw["Close"][core.INDEX].dropna()
    team = landing._team()
    names = core.available(raw)
    return {
        **_words(), "banks": _banks(raw.index[-1], years, rf, ui.company_figures()[0]), "years": years, "rf": rf, "most": ui.MOST,
        "trading": raw.index[-1].date() > core.last_session(),  # the last price is from a day still going on
        "asof": f"{raw.index[-1]:%d %B %Y}", "day": f"{raw.index[-1]:%A, %d %B}",
        "index": {"p": round(float(index.iloc[-1]), 2), "c": round(float(index.iloc[-1] / index.iloc[-2] - 1), 5)},
        "picks": [b for b in st.session_state.get("banks") or [] if b in names],
        "here": st.session_state.get("profile_pick") if st.session_state.get("_page") == "Bank profile" else None,
        "team": [m["name"] for m in team.get("members", [])], "mentor": team.get("mentor", {}).get("name", ""),
    }


def show():
    """Put the bot on the page. If anything goes wrong here, the page itself still opens."""
    try:
        data = payload()
    except Exception:
        return
    with st.container(key="axbot"):
        _chat(data)


@st.fragment  # a question to the AI reruns only this part, never the page
def _chat(data):
    asked = st.session_state.pop("_ax_question", None)
    if asked:
        past = [(m.get("role"), m.get("text")) for m in asked.get("past") or [] if isinstance(m, dict)]
        st.session_state["_ax_reply"] = {"id": asked.get("id"), **ai.ask(asked.get("q"), past, asked.get("facts"), asked.get("wiki"))}
    stamp = tuple((HERE / f).stat().st_mtime for f in FILES)
    _component(stamp)(key="axbot_box", data={**data, "ai": ai.ready(), "reply": st.session_state.get("_ax_reply")},
                      on_go_change=_go, on_question_change=_question)
    go = st.session_state.pop("_bot_go", None)
    if go:
        st.switch_page(go)


def _question():
    """A question for the AI. It is answered in _chat, straight after this."""
    asked = (st.session_state.get("axbot_box") or {}).get("question")
    if isinstance(asked, dict):
        st.session_state["_ax_question"] = dict(asked)


def _go():
    """A button in the chat: open a page, with the banks it was about."""
    pick = (st.session_state.get("axbot_box") or {}).get("go") or {}
    banks = [b for b in pick.get("banks") or [] if b in core.BANKS][:ui.MOST]
    if len(banks) >= 2:
        st.session_state["banks"] = banks
    if pick.get("bank") in core.BANKS:
        st.session_state["profile_pick"] = pick["bank"]
    if pick.get("page") in landing.PAGE_PATHS:
        st.session_state["_bot_go"] = pick["page"]
