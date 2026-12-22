"""Shared pieces for the pages: data loading, colours, chart style and the page order."""
import json
import threading
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo

import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import fundamentals
import rates

NAME = "AXIOM"
TAGLINE = "Smarter calls on Indian bank stocks"

# One colour per chosen bank, kept while it stays chosen. Checked for colour-blind readers.
# Dark-mode steps of the reference palette, checked on the navy background.
PALETTE = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"]
INK, MUTED, GRID, GREY = "#e9ebff", "#9ea3c8", "rgba(255,255,255,0.07)", "#7d83a8"
BLUE, RED, GREEN, PALE, ACCENT = "#338ced", "#ff6b6b", "#53c556", "#3a4170", "#8b93ff"
SURFACE, LIME = "#070a1f", "#d7ff3f"
FONT = "DM Sans, Segoe UI, sans-serif"
MOST = 20  # most banks to study at once
# Our group's four banks (YES Bank was assigned to us; the other three are its peers in the project)
GROUP = ["YES Bank", "Federal Bank", "Kotak Mahindra Bank", "IndusInd Bank"]
GROUP_NAME = "Our group's banks"
FOCUS = 6  # most banks on a page that draws one coloured line per bank (the palette has six safe colours)


class _Colours(dict):
    """COLOURS[bank] gives the colour the bank got when it was chosen."""

    @staticmethod
    def _all():
        return {**st.session_state.get("colour_of", {}), **st.session_state.get("page_colours", {})}

    def __missing__(self, bank):
        return self._all().get(bank, GREY)

    def get(self, bank, default=None):
        return self._all().get(bank, default)


COLOURS = _Colours()


def assign_colours(banks):
    """Give each newly chosen bank the first free colour. Banks already chosen keep theirs.

    Only six colours are safe for colour-blind readers, so banks after the sixth are grey;
    pages that draw a line per bank let the visitor choose which six to show.
    """
    old = st.session_state.get("colour_of", {})
    taken = {}
    for bank in banks:
        if old.get(bank) in PALETTE and old[bank] not in taken.values():
            taken[bank] = old[bank]
    for bank in banks:
        if bank not in taken:
            taken[bank] = next((c for c in PALETTE if c not in taken.values()), GREY)
    st.session_state["colour_of"] = {b: taken[b] for b in banks}


def free_colour(exclude=()):
    used = set(st.session_state.get("colour_of", {}).values()) | set(exclude)
    return next((c for c in PALETTE if c not in used), GREY)


# ---------------------------------------------------------------- data
class Shelf:
    """One stored copy of a download, shared by every visitor, so nobody waits for a website that isn't ours.

    Pages are served the stored copy at once. When it is older than `every` seconds, a background thread fetches a new
    one while visitors keep using the old one. Only the first visitor after a restart waits, or someone arriving after
    `stale` seconds with no visitors at all."""

    def __init__(self, fetch, every, note="", stale=3 * 3600):
        self.fetch, self.every, self.note, self.stale = fetch, every, note, stale
        self.value, self.at, self.failed = None, 0.0, 0.0
        self.first, self.busy = threading.Lock(), threading.Lock()

    def __call__(self):
        age = time.time() - self.at
        if self.value is None or age > max(self.stale, self.every * 2):
            with self.first:  # visitors arriving together share one download
                if self.value is None or time.time() - self.at > max(self.stale, self.every * 2):
                    self._wait()
        elif age > self.every and self.busy.acquire(blocking=False):
            threading.Thread(target=self._renew, daemon=True, name="banklens-refresh").start()
        return self.value

    def _wait(self):
        if self.failed:  # it failed before: try again in the background, so no click has to wait for it
            if time.time() - self.failed > 60 and self.busy.acquire(blocking=False):
                threading.Thread(target=self._renew, daemon=True, name="banklens-refresh").start()
            if self.value is None:
                raise RuntimeError("The data source is not responding")
            return
        try:
            with st.spinner(self.note or "Getting the latest data..."):
                self.value, self.at = self.fetch(), time.time()
        except Exception:
            self.failed = time.time()
            if self.value is None:
                raise

    def _renew(self):
        try:
            self.value, self.at, self.failed = self.fetch(), time.time(), 0.0
        except Exception:
            self.failed = time.time()
            if self.value is not None:
                self.at = time.time() - self.every + 120  # keep the old copy and try again in two minutes
        finally:
            self.busy.release()

    def clear(self):
        self.value, self.at, self.failed = None, 0.0, 0.0


live_market = Shelf(lambda: core.download_prices(), 600, "Getting the latest share prices...")


@st.cache_data
def saved_market():
    return core.load_snapshot()


def market():
    """All daily data. Live if possible, otherwise the saved copy so the app still works.
    The setup's offline switch forces the saved copy, for a class with no internet."""
    if st.session_state.get("offline"):
        return saved_market(), False
    try:
        return live_market(), True
    except Exception:
        return saved_market(), False


live_rates = Shelf(lambda: rates.download(), 3 * 3600, "Getting the RBI's latest rates...", 12 * 3600)


def finished(raw):
    """Finished trading days only. The models use these, so a half-done day can't change their answers every few
    minutes, and a model already run today is ready at once for the next visitor."""
    now = datetime.now(ZoneInfo("Asia/Kolkata"))
    return raw.iloc[:-1] if raw.index[-1].date() == now.date() and (now.hour, now.minute) < (15, 45) else raw


def risk_free_rates():
    """(rates, live?) from the RBI home page: T-bill cut-off yields and government bond yields, in % a year."""
    if st.session_state.get("offline"):
        return rates.load_saved(), False
    try:
        return live_rates(), True
    except Exception:
        return rates.load_saved(), False


def chosen():
    """The banks the visitor picked. Until they pick 2 or more, the four largest banks stand in as an example."""
    names = core.available(market()[0])
    banks = [b for b in st.session_state.get("banks") or [] if b in names]
    return banks if len(banks) >= 2 else [b for b in core.LARGEST if b in names][:4]


def picked_by_visitor():
    """True once the visitor has chosen at least 2 banks themselves."""
    return len(st.session_state.get("banks") or []) >= 2


def prices(banks=None, limit=None):
    """Closing prices and volumes of the chosen banks. With `limit`, the visitor picks which ones this page shows."""
    raw, live = market()
    banks = banks or chosen()
    if limit and len(banks) > limit:
        banks = focus(banks, limit)
    return *core.split(finished(raw), banks), live


def focus(banks, limit):
    """A picker for pages that can show only a few banks at once, each in its own colour."""
    key = f"focus-{st.session_state.get('_page', 'page')}"
    kept = [b for b in st.session_state.get(key, []) if b in banks][:limit]
    st.session_state[key] = kept if len(kept) >= 2 else banks[:limit]
    picked = st.multiselect(
        f"Banks on this page ({limit} at most, from your {len(banks)})", banks, key=key, max_selections=limit,
        help="This page draws one colour per bank, and six is the most that stay easy to tell apart.")
    if len(picked) < 2:
        st.warning("Pick at least 2 banks for this page. Until then it shows your first ones.")
        picked = banks[:limit]
    used, mine = set(), {}
    for bank in picked:
        colour = COLOURS.get(bank)
        if colour in PALETTE and colour not in used:
            mine[bank] = colour
            used.add(colour)
    for bank in picked:
        if bank not in mine:
            mine[bank] = next(c for c in PALETTE if c not in used)
            used.add(mine[bank])
    st.session_state["page_colours"] = mine
    return picked


KINDS = {"Big private banks": "Private", "Other private banks": "Private", "Government banks": "Government",
         "Small finance and payments banks": "Small finance"}


def group_of():
    """Private, Government or Small finance, for every bank."""
    return {bank: KINDS[g] for g, members in core.GROUPS.items() for bank in members}


# ---------------------------------------------------------------- company figures
live_fundamentals = Shelf(lambda: fundamentals.download(), 6 * 3600, "Getting company figures from Yahoo Finance...", 24 * 3600)


def company_figures():
    """(table, yearly history, live?) for every bank. Falls back to the saved copy when Yahoo is down."""
    if st.session_state.get("offline"):
        return (*fundamentals.table(fundamentals.load_snapshot()), False)
    try:
        rows, live = live_fundamentals(), True
    except Exception:
        rows, live = fundamentals.load_snapshot(), False
    return (*fundamentals.table(rows), live)


def all_prices():
    """Closing prices of every bank we have, chosen or not."""
    raw = market()[0]
    return raw["Close"][core.available(raw)]


def index_returns(done=False):
    """Bank Nifty's daily moves. `done` leaves out a trading day that is still going on, as the models do."""
    raw = market()[0]
    return (finished(raw) if done else raw)["Close"][core.INDEX].pct_change().dropna()


def settings():
    return st.session_state["years"], st.session_state["rf"] / 100


def period_name(years):
    return "1 year" if years == 1 else f"{years} years"


def group_name(banks):
    return f"all {len(banks)}" if len(banks) > 2 else "both"


# ---------------------------------------------------------------- phone and desktop views
PHONE_WIDTH = 760  # screens narrower than this get the phone layout


def detected_view():
    """Phone or Desktop, decided automatically. The page measures the screen width and reports it back
    (see web/search.js); until it has, the browser's own description of the device decides."""
    width = st.session_state.get("screen_w")
    if width:
        return "Phone" if width < PHONE_WIDTH else "Desktop"
    agent = st.context.headers.get("User-Agent", "") or ""
    return "Phone" if any(word in agent for word in ("Mobi", "Android", "iPhone")) else "Desktop"


def is_phone():
    return detected_view() == "Phone"


_rows = iter(range(10 ** 9))


def grid(count, desktop=4, phone=2):
    """Columns for a set of cards: up to `desktop` a row on a computer, `phone` a row in the phone view."""
    per = phone if is_phone() else min(count, desktop)
    cols = []
    for start in range(0, count, per):
        with st.container(key=f"cards-{next(_rows)}"):
            cols += st.columns(per)
    return cols[:count]


def chart_height(desktop):
    """Shorter charts in the phone view."""
    return int(desktop * 0.78) if is_phone() else desktop


def look(phone):
    """Shared styling: gentle motion, cards that lift on hover, and the phone layout."""
    css = """
@import url('https://fonts.googleapis.com/css2?family=Instrument+Serif:ital@0;1&display=swap');
@keyframes rise {from {opacity:0; transform:translateY(14px)} to {opacity:1; transform:none}}
@keyframes pop {0% {opacity:0; transform:scale(.6)} 70% {transform:scale(1.08)} 100% {opacity:1; transform:none}}
.pop {display:inline-block; animation:pop .7s cubic-bezier(.2,.9,.3,1.3) .2s both}
[data-testid="stMain"] {background:radial-gradient(90% 60% at 80% -10%, #141b52 0%, #070a1f 55%)}
[data-testid="stHeader"] {background:rgba(7,10,31,.72); backdrop-filter:blur(14px); -webkit-backdrop-filter:blur(14px);
  border-bottom:1px solid rgba(255,255,255,.06)}
h1, h2, h3 {letter-spacing:-.035em}
[data-testid="stMetric"] {background:linear-gradient(180deg,rgba(255,255,255,.04),rgba(255,255,255,.015));
  transition:transform .25s cubic-bezier(.16,1,.3,1), box-shadow .25s, border-color .25s}
[data-testid="stMetric"]:hover {transform:translateY(-3px); box-shadow:0 18px 40px rgba(0,0,0,.35);
  border-color:rgba(139,147,255,.45) !important}
[data-testid="stMetricValue"] {letter-spacing:-.03em}
[data-testid="stMetric"] {container-type:inline-size}
@container (max-width:175px) {[data-testid="stMetric"] > div {padding-left:0; padding-right:0}
  [data-testid="stMetricValue"] {font-size:clamp(1.05rem, 21.5cqw, 2.25rem)}}
@media (max-width:1180px) {.st-key-setup [data-testid="stPopover"] button {padding-left:8px; padding-right:8px}
  .st-key-setup [data-testid="stPopover"] button p {font-size:.8rem}}
[data-testid="stMetricLabel"] div, [data-testid="stMetricLabel"] p, [data-testid="stMetricDelta"] div,
  [data-testid="stMetricDelta"] p {white-space:normal !important; overflow:visible !important; text-overflow:clip !important}
[data-testid="stMetricDelta"] {max-width:100%; height:auto !important}
[class*="st-key-tile"] {border:1px solid rgba(255,255,255,.08); border-radius:20px; padding:18px 18px 14px;
  background:linear-gradient(160deg,rgba(255,255,255,.05) 0%,rgba(255,255,255,.015) 100%);
  transition:transform .25s ease, box-shadow .25s ease, border-color .25s; min-height:172px}
[class*="st-key-tile"]:hover {transform:translateY(-4px); box-shadow:0 18px 40px rgba(0,0,0,.35); border-color:rgba(139,147,255,.4)}
[data-testid="stPageLink-NavLink"] {transition:transform .2s ease, background .2s}
[data-testid="stPageLink-NavLink"]:hover {transform:translateX(3px)}
[data-testid="stBaseButton-secondary"]:hover {border-color:#8b93ff; color:#fff}
.plain {display:flex; gap:12px; align-items:flex-start; border:1px solid rgba(215,255,63,.2); border-radius:14px;
  background:rgba(215,255,63,.04); padding:10px 14px; margin:2px 0 6px; font-size:.92rem; line-height:1.5; color:#dfe2ff}
.plain .q {flex:none; width:22px; height:22px; border-radius:50%; display:grid; place-items:center; margin-top:1px;
  background:rgba(215,255,63,.14); color:#d7ff3f; font-weight:700; font-size:.78rem}
.plain b {color:#fff; font-weight:600}
.plain .read {display:block; color:#9ea3c8; font-size:.86rem; margin-top:2px}
.plain .read::before {content:"How to interpret this: "; color:#d7ff3f; font-weight:500}

/* ---- the website's look, carried into every analysis page ---- */
[data-testid="stMain"] {background:radial-gradient(70% 45% at 85% -8%, #1b2266 0%, rgba(11,16,51,.6) 40%, #070a1f 70%) fixed, #070a1f;
  scroll-behavior:smooth}
[data-testid="stMain"]::after {content:""; position:fixed; inset:0; pointer-events:none; z-index:999; opacity:.04;
  background-image:url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' width='160' height='160'%3E%3Cfilter id='n'%3E%3CfeTurbulence type='fractalNoise' baseFrequency='.9' numOctaves='3' stitchTiles='stitch'/%3E%3C/filter%3E%3Crect width='100%25' height='100%25' filter='url(%23n)'/%3E%3C/svg%3E")}
[data-testid="stMainBlockContainer"] {max-width:1180px; padding-top:4.2rem; padding-bottom:6rem; counter-reset:sec}
[data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] {gap:1.25rem}
body:has(.ft) .st-key-setup {display:none}
[data-testid="stHeader"] {background:rgba(7,10,31,.62)}
[data-testid="stTopNav"] a, [data-testid="stTopNavSection"] {border-radius:10px; transition:background .2s, color .2s}
[data-testid="stTopNav"] a:hover, [data-testid="stTopNavSection"]:hover {background:rgba(255,255,255,.06)}

/* reading width and calm text */
[data-testid="stMarkdownContainer"] p, [data-testid="stMarkdownContainer"] li {color:#c9cdf0; line-height:1.65}
[data-testid="stMarkdownContainer"] strong {color:#fff; font-weight:600}
[data-testid="stCaptionContainer"] {color:#8186b0 !important}
[data-testid="stWidgetLabel"] p {font-size:.82rem !important; color:#9ea3c8 !important; letter-spacing:.01em}

/* sections: a numbered kicker and room above, as on the website */
[data-testid="stMainBlockContainer"] h3 {font-size:1.75rem !important; letter-spacing:-.035em; color:#fff;
  margin-top:2.6rem !important; padding-top:1.6rem !important; border-top:1px solid rgba(255,255,255,.07)}
[data-testid="stMainBlockContainer"] h3::before {counter-increment:sec; content:"0" counter(sec); display:block;
  font-size:.7rem; letter-spacing:.28em; color:#d7ff3f; font-weight:600; margin-bottom:.55rem}
[data-testid="stTabs"] h3, [data-testid="stExpander"] h3, [data-testid="stPopoverBody"] h3, .st-key-pagefoot h3 {
  border-top:0; margin-top:.6rem !important; padding-top:0 !important; font-size:1.3rem !important}
[data-testid="stTabs"] h3::before, [data-testid="stExpander"] h3::before, [data-testid="stPopoverBody"] h3::before,
  .st-key-pagefoot h3::before {display:none}

/* cards: charts, metrics, tables, expanders, alerts */
[data-testid="stPlotlyChart"] {background:linear-gradient(180deg, rgba(255,255,255,.035), rgba(255,255,255,.012));
  border:1px solid rgba(255,255,255,.07); border-radius:22px; padding:14px 14px 6px}
[data-testid="stMetric"] {border-radius:20px !important; border-color:rgba(255,255,255,.07) !important; padding:18px 20px !important}
[data-testid="stMetricLabel"] p {color:#9ea3c8 !important; font-size:.82rem !important}
[data-testid="stExpander"] details {border-radius:18px; background:rgba(255,255,255,.02); border-color:rgba(255,255,255,.07)}
[data-testid="stDataFrame"], [data-testid="stTable"] {border-radius:18px; overflow:hidden; border:1px solid rgba(255,255,255,.07)}
[data-testid="stAlertContainer"] {border-radius:16px; background:rgba(255,255,255,.035) !important;
  border:1px solid rgba(255,255,255,.07); border-left:3px solid #8b93ff}
[data-testid="stAlertContentSuccess"], [data-testid="stAlertContentSuccess"] p {color:#dfe2ff}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentSuccess"]) {border-left-color:#53c556}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentWarning"]) {border-left-color:#d28e05}
[data-testid="stAlertContainer"]:has([data-testid="stAlertContentError"]) {border-left-color:#ff6b6b}
[data-testid="stAlertContainer"] p {color:#dfe2ff !important}
.plain {display:block !important; border:0 !important; border-radius:14px !important; background:transparent !important;
  padding:0 !important; margin:0 0 4px !important; font-size:.9rem !important; color:#c9cdf0 !important}
.plain summary {display:inline-flex; align-items:center; gap:9px; cursor:pointer; list-style:none; padding:6px 14px 6px 7px;
  border-radius:999px; border:1px solid rgba(255,255,255,.1); background:rgba(255,255,255,.03); color:#c9cdf0;
  font-size:.86rem; transition:background .2s, border-color .2s}
.plain summary::-webkit-details-marker {display:none}
.plain summary:hover, .plain[open] summary {border-color:rgba(215,255,63,.4); background:rgba(215,255,63,.06)}
.plain summary:focus-visible {outline:2px solid #d7ff3f; outline-offset:2px}
.plain[open] summary .q {background:#d7ff3f; color:#070a1f}
.plain .say {margin:10px 0 4px 4px; padding:2px 0 2px 14px; border-left:2px solid rgba(215,255,63,.55); max-width:760px}
/* a filter panel on the left that stays in view while the results scroll */
[data-testid="stColumn"]:has(.st-key-filters) {position:sticky; top:4.4rem; align-self:flex-start; max-height:calc(100vh - 5.4rem);
  overflow-y:auto; scrollbar-width:none; border-radius:20px}
.st-key-filters {border:1px solid rgba(255,255,255,.09); border-radius:20px; padding:18px 18px 20px !important;
  background:linear-gradient(180deg, rgba(139,147,255,.08), rgba(255,255,255,.015))}
.st-key-filters .fh {display:flex; justify-content:space-between; align-items:baseline; color:#fff; font-weight:600; font-size:1.02rem}
.st-key-filters .fh span {font-weight:400; font-size:.78rem; color:#9ea3c8}
/* the search bar on Compare */
.st-key-findbank {border:1px solid rgba(215,255,63,.38); border-radius:20px; padding:16px 18px 18px !important;
  background:rgba(215,255,63,.035)}
.st-key-findbank [data-testid="stSelectbox"] [data-baseweb="select"] input {font-size:1.05rem}
.st-key-findbank [data-testid="stSelectbox"] [data-testid="stWidgetLabel"] p {font-size:1rem !important; color:#fff !important; font-weight:600}
.st-key-picked button {min-height:34px !important; padding:3px 12px !important}
.lead {font-size:1.5rem; line-height:1.4; color:#fff; letter-spacing:-.02em; margin:0}
.lead b {color:#d7ff3f; font-weight:600}

/* buttons */
[data-testid="stBaseButton-primary"] {background:#fff !important; color:#070a1f !important; border:0 !important; font-weight:600;
  transition:box-shadow .25s, transform .25s}
[data-testid="stBaseButton-primary"]:hover {box-shadow:0 10px 40px rgba(139,147,255,.35); transform:translateY(-1px)}
[data-testid="stBaseButton-primary"] p {color:#070a1f !important}
[data-testid="stBaseButton-secondary"] {background:rgba(255,255,255,.05); border-color:rgba(255,255,255,.1)}
.stTabs [data-baseweb="tab-list"] {background:rgba(255,255,255,.03); border:1px solid rgba(255,255,255,.07);
  border-radius:16px; padding:5px; width:fit-content; max-width:100%}
.stTabs [data-baseweb="tab-highlight"], .stTabs [data-baseweb="tab-border"] {display:none}
.stTabs [data-baseweb="tab"] {border-radius:12px !important; padding:7px 16px !important}
.stTabs [aria-selected="true"] {background:rgba(255,255,255,.1) !important}
.stTabs [aria-selected="true"] p {color:#fff !important; font-weight:600}

/* sections fade in as you scroll to them, like the website (browsers without scroll timelines show them at once) */
@keyframes reveal {from {opacity:0; transform:translateY(28px)} to {opacity:1; transform:none}}
@supports (animation-timeline: view()) {
  [data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > [data-testid="stElementContainer"],
  [data-testid="stMainBlockContainer"] > div > [data-testid="stVerticalBlock"] > [data-testid="stLayoutWrapper"] {
    animation:reveal linear both !important; animation-timeline:view(); animation-range:entry 0% entry 28%}
}

/* the setup line */
.st-key-setup {padding:10px 12px 10px 18px !important; border-radius:16px; border:1px solid rgba(255,255,255,.07);
  background:rgba(13,17,48,.55); backdrop-filter:blur(12px)}
.setup {font-size:.86rem; color:#dfe2ff; display:flex; flex-wrap:wrap; align-items:center; gap:6px 8px; line-height:1.5}
.setup .k {color:#8186b0; font-size:.7rem; letter-spacing:.18em; text-transform:uppercase; font-weight:600}
.setup .m {color:#8186b0}
.setup .sep {width:1px; height:14px; background:rgba(255,255,255,.12); margin:0 6px}
.setup .dot {width:7px; height:7px; border-radius:50%; background:#d28e05}
.setup .dot.on {background:#d7ff3f; box-shadow:0 0 0 0 rgba(215,255,63,.7); animation:ping 1.8s infinite}
@keyframes ping {70% {box-shadow:0 0 0 8px rgba(215,255,63,0)} 100% {box-shadow:0 0 0 0 rgba(215,255,63,0)}}
.st-key-setup [data-testid="stPopover"] button {border-radius:12px}
[data-testid="stPopoverBody"] {min-width:min(560px, 92vw)}

/* page header: a dark card with a glowing planet */
.st-key-pagehead {position:relative; overflow:hidden; border-radius:28px; padding:34px 36px 20px !important;
  border:1px solid rgba(255,255,255,.08); gap:22px !important; animation:rise .7s cubic-bezier(.16,1,.3,1) both;
  background:radial-gradient(120% 130% at 88% 0%, #1d2570 0%, #0d1236 46%, #080b22 100%)}
.st-key-pagehead::before {content:""; position:absolute; width:440px; height:440px; right:-130px; top:-250px; border-radius:50%;
  background:radial-gradient(circle at 38% 62%, #1a2160 0%, #0a0e2c 60%);
  box-shadow:inset 14px -18px 50px rgba(120,140,255,.4), 0 0 90px rgba(80,100,255,.18); animation:float 9s ease-in-out infinite}
@keyframes float {50% {transform:translate(-14px, 10px)}}
.st-key-pagehead > div {position:relative; z-index:1}
.ph-row {display:flex; align-items:center; gap:14px; flex-wrap:wrap}
.ph-kick {font-size:.72rem; letter-spacing:.28em; text-transform:uppercase; color:#d7ff3f; font-weight:600}
.ph-prog {display:flex; gap:4px}
.ph-prog i {width:22px; height:3px; border-radius:3px; background:rgba(255,255,255,.14)}
.ph-prog i.done {background:rgba(215,255,63,.45)}
.ph-prog i.on {background:#d7ff3f}
.ph-title {color:#fff; font-size:clamp(2.4rem, 4.8vw, 3.9rem) !important; line-height:1.02; font-weight:500 !important;
  letter-spacing:-.045em; margin:14px 0 10px !important; padding:0 !important; border:0 !important}
.ph-title::before {display:none !important}
.ph-title em {font-family:'Instrument Serif', Georgia, serif; font-style:italic; font-weight:400; letter-spacing:-.01em}
.ph-tag {display:inline-block; vertical-align:middle; margin-left:14px; font-size:.82rem; letter-spacing:0; font-weight:500;
  font-family:'DM Sans', sans-serif; font-style:normal;
  padding:5px 12px; border-radius:999px; border:1px solid rgba(215,255,63,.4); color:#d7ff3f; background:rgba(215,255,63,.06)}
.ph-q {color:#b9bde3 !important; font-size:1.1rem; max-width:680px; margin:0 !important}
[data-testid="stButtonGroup"] > div {flex-wrap:wrap !important; row-gap:6px}
/* bank profile */
.st-key-profilesearch {background:rgba(10,13,38,.7); border:1px solid rgba(255,255,255,.14); border-radius:16px; padding:10px 14px 4px}
.st-key-profilesearch:focus-within {border-color:rgba(215,255,63,.5)}
.pf-price {display:flex; align-items:baseline; gap:14px; flex-wrap:wrap; margin:4px 0 14px}
.pf-price b {font-size:2.3rem; font-weight:600; color:#fff; font-variant-numeric:tabular-nums}
.pf-price .up {color:#53c556; font-weight:600} .pf-price .down {color:#ff7b7b; font-weight:600}
.pf-price .m {color:#8186b0; font-size:.88rem}
.pf-range {display:flex; align-items:center; gap:12px; font-size:.8rem; color:#8186b0; max-width:560px}
.pf-range .bar {position:relative; flex:1; height:4px; border-radius:4px; background:linear-gradient(90deg,#ff7b7b55,#8b93ff55,#53c55655)}
.pf-range .bar i {position:absolute; top:50%; width:12px; height:12px; margin:-6px 0 0 -6px; border-radius:50%;
  background:#d7ff3f; box-shadow:0 0 0 4px rgba(215,255,63,.18)}
.pf-facts {display:flex; gap:26px; flex-wrap:wrap; margin-top:16px; font-size:.86rem; color:#8186b0}
.pf-facts b {color:#eef0ff; font-weight:600; margin-right:4px}
.st-key-fnext2 a {background:#fff; border:1px solid #fff; border-radius:999px; padding:6px 16px !important}
.st-key-fnext2 p, .st-key-fnext2 span {color:#070a1f !important; font-weight:600}
.st-key-pagehead [data-testid="stHorizontalBlock"] {padding-top:14px; border-top:1px solid rgba(255,255,255,.07)}

/* page links: quiet text tabs for this step's pages, a white button for Next */
[class*="st-key-sib"] a, .st-key-back a, [class*="st-key-f"] a {border-radius:999px; padding:6px 14px !important;
  transition:background .2s, color .2s}
[class*="st-key-sib"] a:hover, .st-key-back a:hover, [class*="st-key-f"] a:hover {background:rgba(255,255,255,.07)}
[class*="st-key-sib"] p {color:#9ea3c8 !important}
[class*="st-key-sib"][class*="-on"] a {background:rgba(255,255,255,.08); opacity:1}
[class*="st-key-sib"][class*="-on"] p {color:#fff !important; font-weight:600}
.st-key-back a, .st-key-fback a, .st-key-fhome a {border:1px solid rgba(255,255,255,.12)}
.st-key-next a, .st-key-fnext a {background:#fff; border:1px solid #fff; border-radius:999px; padding:6px 16px !important;
  transition:box-shadow .25s, transform .25s}
.st-key-next a:hover, .st-key-fnext a:hover {box-shadow:0 10px 40px rgba(139,147,255,.35); transform:translateY(-1px)}
.st-key-next p, .st-key-next span, .st-key-fnext p, .st-key-fnext span {color:#070a1f !important; font-weight:600}
.st-key-pagefoot {margin-top:3rem; border-radius:24px; padding:28px 32px !important; border:1px solid rgba(255,255,255,.08);
  background:linear-gradient(160deg, rgba(139,147,255,.1), rgba(255,255,255,.015))}
.pf .ph-kick {color:#8186b0; font-size:.72rem; letter-spacing:.2em}
.pf h3 {font-size:1.7rem; margin:8px 0 4px; padding:0; color:#fff; letter-spacing:-.035em}
.pf p {color:#b9bde3; margin:0}
@keyframes spin {to {transform:rotate(360deg)}}
a[data-testid="stTopNavLink"]:has([label="AXIOM"]) [data-testid="stIconMaterial"], a[data-testid="stSidebarNavLink"]:has([label="AXIOM"]) [data-testid="stIconMaterial"] {font-size:0 !important; width:28px; min-width:28px; flex-shrink:0;
  height:28px; background:url("data:image/svg+xml;utf8,%3Csvg xmlns='http://www.w3.org/2000/svg' viewBox='0 0 120 120' fill='none'%3E%3Cstyle%3E.axr-a,.axr-b%7Bstroke-dasharray:100 200%7D.axr-a%7Banimation:axr-a 6s infinite cubic-bezier(.6,0,.2,1)%7D.axr-b%7Banimation:axr-b 6s infinite cubic-bezier(.5,0,.2,1)%7D.axr-c%7Btransform-origin:101px 42px;animation:axr-c 6s infinite%7D%40keyframes axr-a%7B0%25%7Bstroke-dashoffset:100;opacity:0%7D2%25%7Bopacity:1%7D20%25,95%25%7Bstroke-dashoffset:0;opacity:1%7D100%25%7Bstroke-dashoffset:0;opacity:0%7D%7D%40keyframes axr-b%7B0%25,18%25%7Bstroke-dashoffset:100;opacity:0%7D20%25%7Bopacity:1%7D38%25,95%25%7Bstroke-dashoffset:0;opacity:1%7D100%25%7Bstroke-dashoffset:0;opacity:0%7D%7D%40keyframes axr-c%7B0%25,36%25%7Btransform:scale(0)%7D42%25%7Btransform:scale(1.45)%7D47%25,95%25%7Btransform:scale(1)%7D100%25%7Btransform:scale(0)%7D%7D%40media (prefers-reduced-motion:reduce)%7B.axr-a,.axr-b,.axr-c%7Banimation:none%7D%7D%3C/style%3E%3Cmask id='axr-m'%3E%3Crect width='120' height='120' fill='%23fff'/%3E%3Cpath d='M48 84 59 72 69 79 101 42' fill='none' stroke='%23000' stroke-width='19' stroke-linejoin='round' stroke-linecap='round'/%3E%3C/mask%3E%3Cg mask='url(%23axr-m)'%3E%3Cpath class='axr-a' pathLength='100' d='M20 102 58 20 96 102' fill='none' stroke='%23f1f2ff' stroke-width='12' stroke-linejoin='round' stroke-linecap='round'/%3E%3C/g%3E%3Cpath class='axr-b' pathLength='100' d='M48 84 59 72 69 79 101 42' fill='none' stroke='%23d7ff3f' stroke-width='8' stroke-linejoin='round' stroke-linecap='round'/%3E%3Ccircle class='axr-c' cx='101' cy='42' r='8.5' fill='%23d7ff3f'/%3E%3C/svg%3E") center/contain no-repeat}
a[data-testid="stTopNavLink"]:has([label="AXIOM"]) p, a[data-testid="stSidebarNavLink"]:has([label="AXIOM"]) p {font-size:1.15rem; font-weight:600; color:#fff; letter-spacing:-.02em}
a[data-testid="stTopNavLink"]:has([label="AXIOM"]) {margin-right:10px}
a[data-testid="stTopNavLink"]:has([label="AXIOM"]) span:has(> [data-testid="stIconMaterial"]), a[data-testid="stSidebarNavLink"]:has([label="AXIOM"]) span:has(> [data-testid="stIconMaterial"]) {width:28px !important; min-width:28px; height:28px; flex-shrink:0}
"""
    if phone:
        css += """
[data-testid="stMainBlockContainer"] {max-width:460px; padding:3.8rem .9rem 5.5rem}
[data-testid="stHorizontalBlock"] {flex-wrap:wrap; gap:.6rem}
[data-testid="stColumn"] {min-width:100% !important; flex:1 1 100% !important}
[class*="st-key-cards"] [data-testid="stColumn"] {min-width:calc(50% - .4rem) !important;
  flex:1 1 calc(50% - .4rem) !important}
[class*="st-key-cards"] [data-testid="stMetricValue"] {font-size:1.45rem}
h1 {font-size:2rem !important}
button, [data-testid="stPageLink-NavLink"] {min-height:44px}
[class*="st-key-appbar"] {position:sticky; bottom:.6rem; z-index:50; background:rgba(13,17,48,.9);
  border:1px solid rgba(255,255,255,.14); border-radius:24px; padding:.35rem .5rem;
  box-shadow:0 18px 50px rgba(0,0,0,.5); backdrop-filter:blur(18px)}
[class*="st-key-appbar"] [data-testid="stColumn"] {min-width:0 !important; flex:1 1 0 !important}
[class*="st-key-appbar"] a, [class*="st-key-appbar"] p, [class*="st-key-appbar"] span {color:#fff !important}
.st-key-pagehead {padding:24px 20px 18px !important; border-radius:22px}
.st-key-pagehead::before {width:260px; height:260px; right:-90px; top:-150px}
.ph-title {font-size:2.2rem !important}
.ph-q {font-size:1rem}
.st-key-moves {justify-content:space-between !important}
.st-key-setup {padding:8px 8px 8px 14px !important}
.st-key-setup [data-testid="stHorizontalBlock"] {flex-wrap:nowrap !important}
.st-key-setup [data-testid="stColumn"] {min-width:0 !important; flex:1 1 auto !important}
.st-key-setup [data-testid="stColumn"]:last-child {flex:0 0 auto !important}
.setup {font-size:.8rem}
[data-testid="stButtonGroup"] > div {flex-wrap:wrap !important}
.st-key-journey, .st-key-siblings {flex-wrap:nowrap !important; overflow-x:auto; scrollbar-width:none; gap:6px !important}
.st-key-journey > div, .st-key-siblings > div {flex:none !important}
[class*="st-key-jstep"] a, [class*="st-key-sib"] a {padding:5px 12px !important}
"""
    # Never put "<" in this CSS: the HTML cleaner drops the whole style block if it does.
    # A marker element keeps the styles on the page (style-only HTML is dropped on page changes);
    # the marker's own slot is hidden so it takes no space.
    css += '[data-testid="stElementContainer"]:has(.look) {display:none}'
    css += '[data-testid="stElementContainer"]:has(.ftcur) {display:none}'
    css += '[data-testid="stElementContainer"]:has(.present-tip) {height:0; margin:0}'
    css += ('.takeaway {display:flex; gap:12px; align-items:baseline; margin:4px 0 14px; padding:10px 14px; border-radius:12px; '
            'background:rgba(215,255,63,.06); border-left:3px solid #d7ff3f}'
            '.takeaway span {flex:none; font-size:.68rem; letter-spacing:.14em; text-transform:uppercase; color:#d7ff3f}'
            '.takeaway p {margin:0; font-size:.95rem; color:#e9ebff}')
    css += '.st-key-topsearch, .st-key-axbot {position:absolute !important; width:0 !important; height:0; overflow:hidden; margin:0 !important}'
    st.html(f"<style>{css}</style><span class='look'></span>")
    st.html(f"<span class='ftcur'></span><style>{CURSOR_CSS}</style><script>{CURSOR_JS}{REMEMBER_JS}</script>",
            unsafe_allow_javascript=True)


# The website's cursor (a lime dot with a ring that trails it and grows over anything clickable), on every page.
# It lives on the page itself, outside Streamlit's own elements, so it carries on smoothly from page to page.
CURSOR_CSS = """
#ftc-dot, #ftc-ring {position:fixed; left:0; top:0; pointer-events:none; z-index:2147483647; border-radius:50%;
  transform:translate(-100px,-100px); opacity:0; transition:opacity .2s}
#ftc-dot {width:6px; height:6px; margin:-3px 0 0 -3px; background:#d7ff3f}
#ftc-ring {width:38px; height:38px; margin:-19px 0 0 -19px; border:1px solid rgba(215,255,63,.55);
  transition:width .25s, height .25s, margin .25s, background .25s, border-color .25s, opacity .2s}
#ftc-ring.big {width:74px; height:74px; margin:-37px 0 0 -37px; background:rgba(215,255,63,.08); border-color:rgba(215,255,63,.9)}
html.ftc-on #ftc-dot, html.ftc-on #ftc-ring {opacity:1}
html.ftc-on, html.ftc-on * {cursor:none !important}
.ft .cur, .ft .cur-ring {display:none !important}
"""
CURSOR_JS = """
(() => {
  if (window.__ftCursor || !matchMedia("(pointer: fine)").matches) return;
  window.__ftCursor = true;
  // The app's own page. On streamlit.app the app sits in a frame, so never draw in the page around it.
  let doc = document;
  if (!doc.querySelector("[data-testid=stApp]")) { try { if (window.parent.document.querySelector("[data-testid=stApp]")) doc = window.parent.document; } catch (e) { /* other site */ } }
  if (doc.getElementById("ftc-dot")) return;
  const dot = doc.createElement("div"), ring = doc.createElement("div");
  dot.id = "ftc-dot"; ring.id = "ftc-ring"; doc.body.append(dot, ring);
  const pos = {x: -100, y: -100, rx: -100, ry: -100};
  const clickable = "a, button, input, textarea, select, label, summary, [role=button], [role=tab], [role=option], " +
    "[role=slider], [role=checkbox], [role=radio], [role=switch], [data-baseweb=select], [data-pick], .js-plotly-plot";
  doc.addEventListener("pointermove", (e) => {
    if (e.pointerType !== "mouse") return;
    doc.documentElement.classList.add("ftc-on");
    pos.x = e.clientX; pos.y = e.clientY;
    dot.style.transform = "translate(" + pos.x + "px," + pos.y + "px)";
    ring.classList.toggle("big", !!(e.target.closest && e.target.closest(clickable)));
  }, {passive: true});
  doc.addEventListener("pointerdown", (e) => { if (e.pointerType !== "mouse") doc.documentElement.classList.remove("ftc-on"); });
  doc.documentElement.addEventListener("mouseleave", () => doc.documentElement.classList.remove("ftc-on"));
  const loop = () => {
    pos.rx += (pos.x - pos.rx) * 0.16; pos.ry += (pos.y - pos.ry) * 0.16;
    ring.style.transform = "translate(" + pos.rx + "px," + pos.ry + "px)";
    requestAnimationFrame(loop);
  };
  requestAnimationFrame(loop);
})();
"""


# ---------------------------------------------------------------- plain words, shown where each method is used
# Each entry: (name, what it is in one sentence, how to read it). Kept short on purpose.
TERMS = {
    "garch": ("GARCH", "GARCH estimates how much a bank's share price may swing, based on its recent ups and downs. It "
              "shows whether the share is becoming more or less unpredictable.",
              "A higher line means a bumpier ride. Each spike is a shock: see how fast it fades."),
    "arch": ("ARCH", "ARCH estimates how much a share may swing using only its latest moves. It helps spot periods when "
             "prices may become harder to predict. GARCH builds on it by also remembering past risk.",
             "A higher line means a bumpier ride. ARCH calms down faster than GARCH after a shock."),
    "var_loss": ("Value at Risk (VaR)", "An estimate of how much you could lose on a bad day. At 95% confidence, losses "
                 "should be bigger than this on about 1 trading day in 20.",
                 "It is an estimate, not the most you can lose. On the worst days the loss can be larger."),
    "simulation": ("Monte Carlo simulation", "Replays real past days in a random order, 2,000 times, to see many "
                   "possible futures.", "A wide band means an uncertain future. The middle line is not a promise."),
    "var_model": ("a VAR model (Vector Autoregression)", "Models all your banks together, so you can see how one bank's move "
                  "spreads to the others. Not the same as VaR (Value at Risk).",
                  "Pick a bank, make it fall, and see who else falls and by how much."),
    "granger": ("the Granger test", "Checks if one bank's yesterday helps guess another bank's today.",
                "A tick (✓) means the bank on the left leads. It shows timing, not cause."),
    "fevd": ("variance decomposition", "Splits each bank's surprise moves by where the news came from.",
             "Read across a row. A big number on the diagonal means the bank mostly moves on its own news."),
    "vecm": ("a long-term relationship (VECM)", "Some prices wander but stay tied, like two dogs on one leash. The "
             "Johansen test looks for the leash. VECM measures how hard it pulls a bank back.",
             "No link found means each bank can drift its own way. A bank with a big pull and a small p-value is the "
             "one that does the adjusting."),
    "ardl": ("ARDL (Autoregressive Distributed Lag)", "Explains one bank's daily move using its own past days (the "
             "<b>AR</b> part) and the other banks' moves today and on past days (the <b>distributed lag</b> part).",
             "Blue bars are real effects. Grey bars could be chance."),
    "runs": ("short run and long run", "Short run is the same-day reaction to a 1% move. Long run is where prices "
             "settle once they are back on their shared path.",
             "Trust the long run only if the test above finds a link. Speed tells you how long a gap lasts."),
    "forecast": ("time-series forecasting", "Each model turns past prices into a guess for the next days. Moving "
                 "averages and smoothing follow the recent level. AR, MA, ARMA and ARIMA look for patterns in "
                 "daily changes.", "The lowest error wins. If 'Last price' wins, nothing beats 'tomorrow = today'."),
    "random": ("a random walk (ADF test)", "If price changes are random, past prices cannot predict the next one.",
               "This is normal for shares. It is a warning not to trust any forecast too much."),
    "ml": ("machine learning", "The computer studies 11 factors, such as recent returns and volume, to learn when a "
           "share rose the next day. A random forest is hundreds of small yes/no trees that vote.",
           "Accuracy near the 'guessing' line means no real edge. Long bars are the factors that mattered."),
    "algo": ("algo trading", "A fixed rule buys and sells for you, with no emotion. Backtesting tries the rule on past "
             "prices.", "If the rule does not beat 'Buy and hold', simply holding was better."),
    "sharpe": ("the Sharpe ratio", "Shows how much return a bank has generated relative to the risk taken. A higher "
               "ratio generally indicates better risk-adjusted performance.",
               "Above 1 is strong for a share. Below 0 means a safe deposit did better."),
    "score": ("What do these measures mean?", "<b>Yearly return</b>: how fast your money grew each year. <b>Sharpe ratio</b>: return "
              "relative to the risk taken; higher is generally better. <b>Yearly risk</b>: how much the price swings in a "
              "normal year; lower is calmer. <b>Worst fall</b>: the biggest drop from a high point. <b>Days with a "
              "gain</b>: share of days it closed higher. <b>Beta</b>: how much it moves when Bank Nifty moves 1%. "
              "All of them come from daily closing prices on Yahoo Finance.",
              "No single number decides it. A good bank usually pairs a high Sharpe ratio with a fall you could live with."),
    "frontier": ("the efficient frontier", "Each dot is a different way to split your money. The upper edge holds the "
                 "best mixes: the most return for their risk.",
                 "Pick a point on the edge that matches how much swing you can live with."),
    "correlation": ("correlation", "How closely two shares move together, from −1 to +1.",
                    "Near +1, they rise and fall together, so holding both spreads your risk less."),
    "drawdown": ("drawdown", "The fall from a high point to the lowest point after it.",
                 "The worst drawdown is the biggest drop you would have had to sit through."),
    "backtest": ("an out-of-sample test", "Mixes are built on older years, then tried on later years they never saw.",
                 "A mix that only shines on its own data was luck, not skill."),
    "pb_roe": ("P/B and ROE", "P/B is the price paid for each ₹1 of the bank's net worth. ROE is the profit made on "
               "each ₹100 of it.", "Banks above the line look pricey for their profit. Banks below look cheap."),
    "projection": ("the good and bad case", "A range built from each bank's past return and risk. 1 future in 20 ends "
                   "above the good case and 1 in 20 below the bad case.", "Plan around the bad case."),
    "beta": ("beta", "How much a bank's share moves when Bank Nifty moves 1%.",
             "Above 1 swings more than the market, below 1 swings less."),
    "cvar": ("VaR and CVaR", "VaR is the loss crossed on only 1 day in 20. CVaR is the average loss on those worst days.",
             "Smaller numbers are safer. CVaR shows how deep the bad days really go."),
    "credit": ("credit scoring", "How a bank guesses, from a loan application, how likely the borrower is to default. "
               "Here three models learn it from 1,000 past German borrowers, 300 of whom defaulted.",
               "This is the decision behind every bad loan (NPA) at banks like YES Bank and IndusInd."),
    "auc": ("AUC", "<b>Accuracy</b> is the share of cases the model judged right. <b>AUC</b> shows how well it tells the two "
            "outcomes apart: pick one case of each at random, and how often does it rank them the right way round?",
            "AUC 0.5 is a coin toss and 1 is perfect. Around 0.8 is good for credit data."),
    "cutoff": ("the cost of a mistake", "Approving a borrower who defaults costs the bank 5 times more than turning away one "
               "who would repay. So the cut-off should be low: about a 1 in 6 chance of default.",
               "Move the slider and watch the total cost. The lowest point is the cheapest rule."),
    "importance": ("feature importance", "Shuffle one fact at random and see how much worse the model gets. "
                   "The bigger the drop, the more it relies on that fact.",
                   "Long bars matter. Bars near zero could be dropped without loss."),
    "tree": ("a decision tree", "A set of yes/no questions asked one after another, ending in a verdict.",
             "Follow a path from the top. Each end shows how many of those borrowers defaulted."),
    "fairness": ("the fairness check", "Sex and foreign-worker status are left out of the model, because lending on them is "
                 "discrimination. Other facts, such as age or job, can still stand in for them.",
                 "Compare the approval rates across groups. A big gap needs a good reason."),
    "risk_share": ("risk share", "How much of the portfolio's ups and downs come from each bank.",
                   "A bank with a bigger risk share than money share is the one that rocks the boat."),
}

RULES = {  # one line per trading rule, shown under the rule you pick
    "SMA crossover": "Buy when the short-term average price rises above the long-term average (an uptrend starts). "
                     "Sell when it drops below.",
    "EMA crossover": "Like SMA, but recent days count more, so it reacts faster and also gives more false alarms.",
    "Golden cross": "The famous one: buy when the 50-day average climbs above the 200-day average (a golden cross), "
                    "sell when it falls below (a death cross). Slow, so it trades rarely.",
    "MACD": "Tracks the gap between a fast and a slow average. Buy when the gap starts to widen upwards.",
    "TRIX": "A triple-smoothed average that ignores small wiggles. Buy when it turns up through its signal line.",
    "ADX": "Measures how strong a trend is. Buy when buyers lead (+DI above −DI) in a strong trend, sell when sellers lead.",
    "Parabolic SAR": "A stop level that trails the price and speeds up as the trend runs. Buy while the price is above "
                     "it, sell once the price breaks below.",
    "Supertrend": "A line set a few days' average swing (ATR) below or above the price. Buy while the price stays "
                  "above it, sell when it closes below.",
    "Ichimoku": "From Japan. Buy when the 9-day midpoint of highs and lows is above the 26-day midpoint, sell when below.",
    "Aroon": "Counts days since the last high and the last low. Buy when new highs are more recent than new lows.",
    "Momentum": "Buy if the share is up over the last few weeks and sell if it is down: what rises tends to keep rising.",
    "RSI": "Scores recent gains against losses from 0 to 100. Buy below 30 (oversold), sell above 70 (overbought).",
    "Stochastic": "Where today's close sits in the recent high-low range, 0 to 100. Buy near the bottom (below 20), "
                  "sell near the top (above 80).",
    "Williams %R": "The same idea as Stochastic on a 0 to −100 scale. Buy below −80, sell above −20.",
    "Bollinger Bands": "Draws a band around the average price. Buy when the price falls below it, sell when it "
                       "rises above it.",
    "Donchian breakout": "The turtle traders' rule. Buy when the price beats its highest high of recent weeks, sell "
                         "when it breaks its lowest low.",
    "CCI": "How far the price has moved from its average, in usual-size steps. Buy above +100 (a strong push up), "
           "sell below −100.",
    "On-Balance Volume": "Adds volume on up days and takes it away on down days. Buy while this running total is above "
                         "its average: buyers are in charge.",
    "Money Flow Index": "RSI with volume added. Buy below 20 (money has rushed out), sell above 80.",
    "Chaikin Money Flow": "Do shares close near the day's high on heavy volume? Buy while the flow is positive.",
    "VWAP": "The average price paid, weighted by volume. Buy while the price is above it, sell when below.",
}


def explain(key, what=None, read=None):
    """A '?' next to a result: closed until the visitor opens it, so the page stays short for those who know the term."""
    name, text, how = TERMS.get(key, (key, "", ""))
    text, how = what or text, read if read is not None else how
    ask = name if name.endswith("?") else f'What {"are" if " and " in name else "is"} <b>{name}</b>?'
    st.html(f'<details class="plain"><summary><span class="q">?</span><span>{ask}</span></summary>'
            f'<div class="say">{text}' + (f'<span class="read">{how}</span>' if how else "") + "</div></details>")


# ---------------------------------------------------------------- the story, in order
STORY = [
    ("", "views/home.py", NAME, ":material/asterisk:", "Meet the banks and see how they have done."),
    ("1 · Meet the banks", "views/screener.py", "Bank Screener", ":material/filter_list:",
     "Which banks match what you are looking for?"),
    ("1 · Meet the banks", "views/compare.py", "Compare Banks", ":material/compare_arrows:",
     "How does one bank stack up against another?"),
    ("1 · Meet the banks", "views/risk.py", "Risk Forecast", ":material/speed:",
     "How risky is each bank now, and what could happen next?"),
    ("2 · How they move together", "views/shocks.py", "Shocks (VAR)", ":material/bolt:",
     "If one bank falls, which others react?"),
    ("2 · How they move together", "views/ardl.py", "ARDL", ":material/timeline:",
     "Do past moves and other banks explain today's move?"),
    ("3 · Look ahead", "views/forecast.py", "Forecasting", ":material/query_stats:",
     "Where could the share price go in the next few weeks?"),
    ("3 · Look ahead", "views/ml.py", "Machine Learning", ":material/psychology:",
     "Can we predict tomorrow's stock movement?"),
    ("4 · Put your money to work", "views/planner.py", "Invest Planner", ":material/savings:",
     "How can I allocate my money?"),
    ("4 · Put your money to work", "views/portfolio.py", "Portfolio", ":material/donut_small:",
     "Which mix gives the best return for its risk?"),
    ("4 · Put your money to work", "views/algo.py", "Algo Trading", ":material/candlestick_chart:",
     "Does a trading rule beat simply holding?"),
    ("4 · Put your money to work", "views/calculator.py", "Calculator", ":material/calculate:",
     "Monthly investing or all at once?"),
    ("5 · Decide", "views/verdict.py", "Final Verdict", ":material/gavel:",
     "Answer three questions and get your mix."),
]
# Not part of the investor's journey: how a bank judges its borrowers. It has its own place in the menus.
BANKERS = ("For bankers", "views/credit.py", "Credit Risk", ":material/credit_score:",
           "How does a bank decide whom to lend to?")


def _here():
    """Position in STORY of the page now showing."""
    shown = st.session_state.get("_page")
    return next((k for k, row in enumerate(STORY) if row[2] == shown), 0)


def steps():
    """The five steps, in order, each with its pages: [(number, name, [(path, title, icon), ...])]."""
    out = {}
    for section, path, title, icon, _ in STORY[1:]:
        out.setdefault(section, []).append((path, title, icon))
    return [(sec.split(" · ")[0], sec.split(" · ")[1], pages) for sec, pages in out.items()]


def _link(container, path, label, key, icon=None, right=False, disabled=False):
    with container.container(key=key, width="content"):
        st.page_link(path, label=label, icon=icon, icon_position="right" if right else "left", disabled=disabled)


YAHOO = "https://finance.yahoo.com/quote/%5ENSEBANK/"
RBI = "https://www.rbi.org.in/"


def expected_day(now=None):
    """The last day the NSE should have closing prices for: today after 4 pm on a weekday, else the weekday before.
    Market holidays are not known here, so on a holiday this is one day too late (the note below says so)."""
    now = now or datetime.now(ZoneInfo("Asia/Kolkata"))
    day = now.date() if now.hour >= 16 else now.date() - timedelta(days=1)
    while day.weekday() >= 5:
        day -= timedelta(days=1)
    return day


def freshness(last):
    """A plain note when the newest closing prices are not out yet, or '' when the prices are up to date."""
    if st.session_state.get("offline"):
        return ""
    want, last = expected_day(), pd.Timestamp(last).date()
    if last >= want:
        return ""
    return (f"{want:%A %d %B}'s closing prices are not out on Yahoo Finance yet (or the market was shut that day), "
            f"so the latest prices shown are from {last:%A %d %B}.")


def sources(extra=""):
    """One line naming where this page's numbers come from, each with a link, and whether they are live."""
    raw, live = market()
    found, rates_live = risk_free_rates()
    pick = st.session_state.get("rf_source", rates.DEFAULT)
    state = ":green[● Live]" if live and rates_live else ":orange[● Saved copy]"
    late = freshness(raw.index[-1])
    if raw.index[-1].date() in raw.attrs.get("provisional", []):
        late = ((late + " · ") if late else "") + (f"{raw.index[-1]:%d %b} is built from Yahoo Finance's 5-minute prices and official closing prices, "
                                                   "until its daily prices for that day are out")
    return (f"{state} · Prices to {raw.index[-1]:%d %b %Y} from [Yahoo Finance]({YAHOO}) · Risk-free rate "
            f"{found['rates'].get(pick, 0):.2f}% ({pick}) from [RBI]({RBI})" + (f" · {extra}" if extra else "")
            + (f" · {late}" if late else ""))


# ---------------------------------------------------------------- banking health, from the banks' own results
@st.cache_data
def health():
    """NPA, CASA, NIM, ROA and capital adequacy for our group's banks, collected by hand from their results."""
    return json.loads((Path(__file__).parent / "data" / "bank_health.json").read_text(encoding="utf-8"))


def health_table(banks, title="Banking health, from the banks' own results"):
    """The figures banks are judged on, for whichever of `banks` we have them for. Shows nothing for the rest."""
    data = health()
    have = [b for b in banks if b in data["banks"]]
    if not have:
        return False
    st.subheader(title)
    rows = {}
    for b in have:
        rows[b] = {m: data["banks"][b].get(m) for m in data["measures"]}
    table = pd.DataFrame(rows).T
    best = {m: (table[m].idxmin() if info["better"] == "lower" else table[m].idxmax())
            for m, info in data["measures"].items() if table[m].notna().any()}

    def mark(column):
        if len(have) < 2 or column.name not in best:
            return [""] * len(column)
        return ["background-color: rgba(215,255,63,.16); font-weight: 600" if b == best[column.name] else ""
                for b in column.index]

    st.dataframe(table.style.apply(mark), width="stretch", column_config={
        m: st.column_config.NumberColumn(f"{m} ({'lower' if info['better'] == 'lower' else 'higher'} is better)",
                                         format="%.2f%%", help=info["means"])
        for m, info in data["measures"].items()})
    st.caption(f"For the quarter to {data['as_of']} ({data['quarter']}). "
               + ("The best bank on each measure is highlighted. " if len(have) > 1 else "")
               + "Yahoo Finance does not carry these, so they were collected by hand from each bank's results.")
    with st.expander("What these mean, and where they come from"):
        st.markdown("\n".join(f"- **{m}:** {info['means']}" for m, info in data["measures"].items()))
        for b in have:
            entry = data["banks"][b]
            links = " · ".join(f"[{name}]({url})" for name, url in entry["sources"])
            st.markdown(f"**{b}:** {links}" + (f"\n\n> {entry['note']}" if entry.get("note") else ""))
    for b in have:
        note = data["banks"][b].get("note", "")
        if b == "YES Bank" and note:
            st.warning(f"**{b}:** {note}", icon=":material/gavel:")
    return True


# ---------------------------------------------------------------- dates coming up
@st.cache_data(ttl=12 * 3600, show_spinner=False)
def coming_up(ticker):
    """Next results date and ex-dividend date from Yahoo Finance's calendar, as text. Empty if Yahoo has none."""
    import yfinance as yf
    try:
        cal = yf.Ticker(ticker).calendar or {}
    except Exception:
        return {}
    out, today = {}, datetime.now(ZoneInfo("Asia/Kolkata")).date()
    earnings = cal.get("Earnings Date") or []
    earnings = [d for d in (earnings if isinstance(earnings, list) else [earnings]) if hasattr(d, "year")]
    future = [d for d in earnings if d >= today]
    if future:
        out["Next results"] = f"{min(future):%d %b %Y}"
    ex = cal.get("Ex-Dividend Date")
    if hasattr(ex, "year"):
        out["Last ex-dividend date" if ex < today else "Next ex-dividend date"] = f"{ex:%d %b %Y}"
    pay = cal.get("Dividend Date")
    if hasattr(pay, "year") and pay >= today:
        out["Dividend paid on"] = f"{pay:%d %b %Y}"
    return out


def title(text, tag="", source=""):
    """The header of every analysis page, in the website's style: which step you are on, the question this page
    answers, the pages in this step, and Back / Next. `source` names extra data sources for the footer."""
    st.session_state["_source"] = source
    if st.session_state.get("_page") == BANKERS[2]:
        *head, last = text.split()
        with st.container(key="pagehead"):
            st.html(f'<div class="ph"><div class="ph-row"><span class="ph-kick">{BANKERS[0]} · the lender\'s side</span></div>'
                    f'<h1 class="ph-title">{" ".join(head)} <em>{last}</em>'
                    + (f'<span class="ph-tag">{tag}</span>' if tag else "") + f'</h1><p class="ph-q">{BANKERS[4]}</p></div>')
            move = st.container(horizontal=True, key="moves", gap="small")
            _link(move, STORY[0][1], "Home", "back", ":material/home:")
            _link(move, STORY[1][1], "Investor pages", "next", ":material/arrow_forward:", right=True)
        return
    i = _here()
    section, path, name, icon, question = STORY[i]
    all_steps = steps()
    number, step_name = section.split(" · ")
    seen = st.session_state.get("seen", set())
    *head, last = text.split()
    chip = f'<span class="ph-tag">{tag}</span>' if tag else ""
    phone = is_phone()
    bars = "".join(
        f'<i class="{"on" if n == number else "done" if all(t in seen for _, t, _ in pages) else ""}"></i>'
        for n, _, pages in all_steps)
    with st.container(key="pagehead"):
        st.html(f'<div class="ph"><div class="ph-row"><span class="ph-kick">Step {number} of {len(all_steps)} · '
                f'{step_name}</span><span class="ph-prog">{bars}</span></div>'
                f'<h1 class="ph-title">{" ".join(head)} <em>{last}</em>{chip}</h1><p class="ph-q">{question}</p></div>')
        pages = next(p for n, _, p in all_steps if n == number)
        left, right = st.columns([3, 2], vertical_alignment="center")
        row = left.container(horizontal=True, key="siblings", gap="small")
        if len(pages) > 1:
            for k, (p, t, ic) in enumerate(pages):
                _link(row, p, t, f"sib-{k}-{'on' if p == path else 'off'}", disabled=p == path)
        move = right.container(horizontal=True, key="moves", gap="small", horizontal_alignment="right")
        _link(move, STORY[i - 1][1], "Back", "back", ":material/arrow_back:")
        if i + 1 < len(STORY):
            _link(move, STORY[i + 1][1], "Next" if phone else f"Next: {STORY[i + 1][2]}", "next",
                  ":material/arrow_forward:", right=True)


def next_step(path):
    """The card at the bottom of each page: where you are, and the way back or on.

    In the phone view it becomes an app-style bar that stays at the bottom of the screen.
    """
    if path == BANKERS[1]:
        with st.container(key="pagefoot"):
            st.html('<div class="pf"><span class="ph-kick">For bankers</span><h3>Back to investing</h3>'
                    '<p>This page shows the lender\'s side. The five steps are for investors.</p></div>')
            st.caption("Sources: " + sources(st.session_state.get("_source", "")))
            move = st.container(horizontal=True, key="footmoves", gap="small")
            _link(move, STORY[1][1], f"Go to {STORY[1][2]}", "fnext", ":material/arrow_forward:", right=True)
            _link(move, STORY[0][1], "Home", "fhome", ":material/home:")
            _link(move, "views/methods.py", "All methods", "fmethods", ":material/menu_book:")
        return
    paths = [p for _, p, *_ in STORY]
    i = paths.index(path)
    if is_phone():
        nxt = f" Next up: **{STORY[i + 1][2]}**, {STORY[i + 1][4][0].lower()}{STORY[i + 1][4][1:]}" if i + 1 < len(STORY) else ""
        st.caption(nxt.strip() or "The end of the journey. Go back to the home page to try other banks.")
        st.caption("Sources: " + sources(st.session_state.get("_source", "")))
        st.page_link("views/methods.py", label="All methods and formulas", icon=":material/menu_book:")
        with st.container(key="appbar"):
            back, where, forward = st.columns([1, 1.2, 1], vertical_alignment="center")
            if i > 0:
                back.page_link(STORY[i - 1][1], label="Back", icon=":material/arrow_back:")
            where.markdown(f"<p style='text-align:center;margin:0;font-size:.85rem'>{i} of {len(STORY) - 1}</p>",
                           unsafe_allow_html=True)
            if i + 1 < len(STORY):
                forward.page_link(STORY[i + 1][1], label="Next", icon=":material/arrow_forward:")
        return
    with st.container(key="pagefoot"):
        if i + 1 < len(STORY):
            section, page, title_, icon, text = STORY[i + 1]
            same = section == STORY[i][0]
            st.html(f'<div class="pf"><span class="ph-kick">Page {i} of {len(STORY) - 1} · next up'
                    f'{"" if same else " · starts step " + section}</span>'
                    f'<h3>{title_}</h3><p>{text}</p></div>')
        else:
            st.html('<div class="pf"><span class="ph-kick">The end of the journey</span><h3>You made it.</h3>'
                    '<p>Go back to the home page to try other banks, or change your picks under Change setup.</p></div>')
        st.caption("Sources: " + sources(st.session_state.get("_source", "")))
        move = st.container(horizontal=True, key="footmoves", gap="small")
        _link(move, STORY[i - 1][1], f"Back: {'Home' if i == 1 else STORY[i - 1][2]}", "fback", ":material/arrow_back:")
        if i + 1 < len(STORY):
            _link(move, STORY[i + 1][1], f"Go to {STORY[i + 1][2]}", "fnext", ":material/arrow_forward:", right=True)
        _link(move, STORY[0][1], "Home", "fhome", ":material/home:")
        _link(move, "views/methods.py", "All methods", "fmethods", ":material/menu_book:")


# ---------------------------------------------------------------- text
def pct(x, digits=1):
    return f"{x * 100:.{digits}f}%"


def rupees(x):
    """Indian style: 12,34,567."""
    sign, digits = "-" if round(x) < 0 else "", str(abs(round(x)))
    head, tail = digits[:-3], digits[-3:]
    groups = []
    while head:
        groups.insert(0, head[-2:])
        head = head[:-2]
    return f"{sign}₹{','.join([*groups, tail])}"


def percent_columns(names, digits=1):
    return {n: st.column_config.NumberColumn(format=f"%.{digits}f%%") for n in names}


def download(table, name, label="Download this table"):
    st.download_button(label, table.to_csv().encode("utf-8-sig"), f"axiom_{name}.csv", "text/csv",
                       icon=":material/download:", key=f"download_{name}")


def banner(title, text, tags=(), kicker=""):
    """The header at the top of a page: a dark card with a glowing planet, in the website's style."""
    chips = "".join(f'<span class="chip">{t}</span>' for t in tags)
    st.html(f"""
<style>
.hero {{position:relative;overflow:hidden;border-radius:26px;padding:44px 44px 36px;color:#fff;margin-bottom:6px;
  border:1px solid rgba(255,255,255,.08);
  background:radial-gradient(120% 120% at 85% 0%,#1d2570 0%,#0d1236 48%,#070a1f 100%)}}
.hero::before {{content:"";position:absolute;width:420px;height:420px;right:-120px;top:-210px;border-radius:50%;
  background:radial-gradient(circle at 38% 62%,#1a2160 0%,#0a0e2c 60%);
  box-shadow:inset 14px -18px 50px rgba(120,140,255,.4),0 0 90px rgba(80,100,255,.18)}}
.hero > * {{position:relative}}
.hero .kicker {{font-size:.72rem;letter-spacing:.28em;text-transform:uppercase;color:#d7ff3f;font-weight:600}}
.hero h1 {{color:#fff;font-family:{FONT};font-size:3.2rem;line-height:1.02;margin:12px 0 12px;padding:0;
  font-weight:500;letter-spacing:-.045em}}
.hero p {{color:#b9bde3;font-size:1.08rem;margin:0;max-width:720px;line-height:1.55}}
.chip {{display:inline-block;background:rgba(255,255,255,.06);border:1px solid rgba(255,255,255,.14);
  border-radius:999px;padding:5px 13px;margin:18px 8px 0 0;font-size:.82rem;color:#eef0ff}}
@media (max-width:640px) {{.hero {{padding:28px 22px}} .hero h1 {{font-size:2.2rem}}}}
</style>
<div class="hero"><div class="kicker">{kicker}</div><h1>{title}</h1><p>{text}</p>{chips}</div>""")


# ---------------------------------------------------------------- charts
def style(fig, height=400, x=None, y=None, x_pct=False, y_pct=False, legend=True):
    fig.update_layout(
        height=chart_height(height), template="plotly_dark", hovermode="x unified", showlegend=legend,
        margin=dict(l=10, r=10, t=36, b=10), font=dict(color=INK, size=13, family=FONT),
        hoverlabel=dict(font_family=FONT, bgcolor="#111639", bordercolor="#2b3366", font_color=INK), legend=dict(orientation="h", y=1.02, yanchor="bottom", x=0),
        paper_bgcolor="rgba(0,0,0,0)", plot_bgcolor="rgba(0,0,0,0)",
    )
    fig.update_xaxes(title=x, gridcolor=GRID, showgrid=False, linecolor="#2b3263", tickfont_color=MUTED,
                     tickformat=".0%" if x_pct else None, automargin=True)
    fig.update_yaxes(title=y, gridcolor=GRID, zeroline=False, tickfont_color=MUTED,
                     tickformat=".0%" if y_pct else None, automargin=True)
    return fig


def line(fig, series, name, colour, width=2, fmt=":.1f", dash=None, **kw):
    """One line on a chart. The Bank Nifty benchmark is always dotted, so it never looks like a bank."""
    if dash is None and str(name).startswith(core.INDEX):
        dash = "dot"
    fig.add_trace(go.Scatter(x=series.index, y=series, name=name, mode="lines",
                             line=dict(color=colour, width=width, dash=dash), hovertemplate=f"%{{y{fmt}}}", **kw))


def bars(values, names, colours, text, height, x=None, hover="%{y}: %{x:.2f}<extra></extra>"):
    """Horizontal bars with room for the labels."""
    fig = go.Figure(go.Bar(x=values, y=names, orientation="h", width=0.55, marker_color=colours, text=text,
                           textposition="outside", cliponaxis=False, hovertemplate=hover,
                           marker_cornerradius=4))
    style(fig, height, x=x, legend=False)
    low, high = min(min(values), 0), max(max(values), 0)
    room = max((high - low) * 0.3, 0.001)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(zeroline=True, zerolinecolor="#3a4170", range=[low - (room if low < 0 else 0), high + room])
    fig.update_yaxes(autorange="reversed")
    return fig


def donut(weights, names, height=300, middle="", colours=None):
    """Each bank's share of the money, out of 100%. Tiny shares are left out."""
    keep = [(w, n) for w, n in zip(weights, names) if w >= 0.005]
    fig = go.Figure(go.Pie(
        values=[w for w, _ in keep], labels=[n for _, n in keep], hole=0.62, sort=False, direction="clockwise",
        marker=dict(colors=[(colours or COLOURS)[n] for _, n in keep], line=dict(color=SURFACE, width=2)),
        texttemplate="%{percent:.0%}", textposition="outside", textfont_size=13,
        hovertemplate="%{label}: %{percent:.1%}<extra></extra>"))
    style(fig, height, legend=False)
    fig.update_layout(margin=dict(l=30, r=30, t=30, b=30), hovermode="closest",
                      annotations=[dict(text=middle, showarrow=False, font=dict(size=15, color=INK, family=FONT))])
    return fig


def mix(weights, names, height=300, middle=""):
    """How the money is split: a donut for up to six banks, sorted bars when there are more."""
    if len(names) <= FOCUS:
        return donut(weights, names, height, middle)
    keep = sorted(((w, n) for w, n in zip(weights, names) if w >= 0.005), reverse=True)
    fig = bars([w for w, _ in keep], [n for _, n in keep], ACCENT, [f"{w:.0%}" for w, _ in keep],
               max(height, 26 * len(keep) + 60), hover="%{y}: %{x:.1%}<extra></extra>")
    fig.update_xaxes(tickformat=".0%")
    return fig


def heat(table, text, scale, height, low=None, high=None, middle=None, hover="%{y}, %{x}: %{text}<extra></extra>"):
    text = [[str(t).replace("-", "−") for t in row] for row in text]  # a wider, clearer minus sign
    fig = go.Figure(go.Heatmap(z=table.values, x=[str(c) for c in table.columns], y=[str(i) for i in table.index],
                               text=text, texttemplate="%{text}", colorscale=scale, zmin=low, zmax=high, zmid=middle,
                               showscale=False, xgap=2, ygap=2, hovertemplate=hover, hoverongaps=False))
    style(fig, height, legend=False)
    # Column names sit on top, so leave room above them for the chart's toolbar
    fig.update_layout(hovermode="closest", margin=dict(l=10, r=10, t=60, b=10))
    fig.update_xaxes(type="category", side="top")
    fig.update_yaxes(type="category", autorange="reversed", showgrid=False)
    return fig


DIVERGING = [[0, "#dc3c3d"], [0.5, "#2a2f52"], [1, "#338ced"]]
SEQUENTIAL = [[0, "#141a45"], [1, "#519ced"]]


def show(fig, key=None):
    st.plotly_chart(fig, width="stretch", key=key,
                    config={"displaylogo": False, "displayModeBar": "hover",  # out of the way of the legend until it is needed
                            "modeBarButtonsToRemove": ["lasso2d", "select2d", "autoScale2d"] + (
                                ["zoom2d", "pan2d", "zoomIn2d", "zoomOut2d"] if is_phone() else [])})


# ---------------------------------------------------------------- events on the charts
@st.cache_data
def events():
    """Dated events (rate moves, rulings, shocks), each with a source: data/events.json."""
    return json.loads((Path(__file__).parent / "data" / "events.json").read_text(encoding="utf-8"))["events"]


def flag_events(fig, banks, start, end):
    """Small numbered flags along the bottom of a chart at the events that touch these banks. Hover a flag to read it.
    Returns the events shown, for the note under the chart."""
    banks, shown = set(banks), []
    for e in events():
        day = pd.Timestamp(e["date"])
        if not (pd.Timestamp(start) <= day <= pd.Timestamp(end)):
            continue
        if e["banks"] != "all" and not banks & set(e["banks"]):
            continue
        shown.append(e)
        fig.add_shape(type="line", x0=day, x1=day, y0=0, y1=1, yref="paper", layer="below",
                      line=dict(color="rgba(215,255,63,.35)", width=1, dash="dot"))
        who = "All banks" if e["banks"] == "all" else ", ".join(e["banks"])
        fig.add_annotation(x=day, y=0, yref="paper", yanchor="bottom", yshift=4, text=str(len(shown)), showarrow=False,
                           font=dict(size=10, color=SURFACE), bgcolor=LIME, borderpad=3,
                           hovertext=f"<b>{e['title']}</b> · {day:%d %b %Y}<br>{who}<br>{e['text']}",
                           hoverlabel=dict(bgcolor="#141a3a", font=dict(color=INK, size=12)))
    return shown


def events_note(shown):
    """The flags' key, with sources, under a chart."""
    if shown:
        st.caption("Flags: " + " · ".join(f"**{k}** [{e['title']}]({e['source']}) ({pd.Timestamp(e['date']):%b %Y})"
                                         for k, e in enumerate(shown, 1)) + ". Hover a flag for more.")


def takeaway(text):
    """One plain sentence under a chart, written from the numbers, saying what it shows."""
    st.html(f'<div class="takeaway"><span>In short</span><p>{text}</p></div>')


# ---------------------------------------------------------------- YES Bank's whole history
@st.cache_data(ttl=12 * 3600, show_spinner="Fetching YES Bank's prices since 2005...")
def yes_history():
    """Weekly closing prices of YES Bank since it listed in 2005 (Yahoo Finance), or the saved copy."""
    saved = pd.read_csv(Path(__file__).parent / "data" / "yesbank_history.csv", index_col=0, parse_dates=True).iloc[:, 0]
    if st.session_state.get("offline"):
        return saved, False
    try:
        import yfinance as yf
        close = yf.download("YESBANK.NS", period="max", auto_adjust=True, progress=False)["Close"].squeeze().dropna()
        weekly = close.resample("W-FRI").last().dropna()
        if len(weekly) > 500:
            return weekly.rename("YES Bank"), True
    except Exception:
        pass
    return saved, False


# ---------------------------------------------------------------- present mode
# For a projector: a light theme (the dark one washes out), everything a little larger, and the arrow keys move
# to the previous or next page. Turn on under Change setup, or open any link with ?present=1. Esc turns it off.
PRESENT_CSS = """
html {background:#fff}
[data-testid="stApp"] {filter:invert(1) hue-rotate(180deg)}
[data-testid="stApp"] img, [data-testid="stApp"] video, [data-testid="stApp"] picture {filter:invert(1) hue-rotate(180deg)}
[data-testid="stMainBlockContainer"] {zoom:1.12}
#ftc-dot, #ftc-ring {display:none !important}
html.ftc-on, html.ftc-on * {cursor:auto !important}
.present-tip {position:fixed; left:14px; bottom:14px; z-index:99; padding:6px 12px; border-radius:99px; font:500 12px DM Sans, sans-serif;
  background:rgba(7,10,31,.85); color:#e9ebff; border:1px solid rgba(255,255,255,.15)}
"""
PRESENT_JS = """
(() => {
  let win = window;
  try { if (!document.querySelector("[data-testid=stApp]") && window.parent.document.querySelector("[data-testid=stApp]")) win = window.parent; } catch (e) {}
  if (win.__blPresent) return;
  win.__blPresent = true;
  win.document.addEventListener("keydown", (e) => {
    const t = e.target, tag = (t && t.tagName) || "";
    if (/INPUT|TEXTAREA|SELECT/.test(tag) || (t && t.isContentEditable) || e.altKey || e.ctrlKey || e.metaKey) return;
    const doc = win.document;
    if (!doc.querySelector(".present-tip")) return;
    const go = (key) => { const a = doc.querySelector(`.st-key-${key} a`); if (a) { e.preventDefault(); a.click(); } };
    if (e.key === "ArrowRight") go("next");
    else if (e.key === "ArrowLeft") go("back");
    else if (e.key === "Escape") {
      const top = win.top || win; const u = new URL(top.location.href); u.searchParams.set("present", "0"); top.location.href = u.toString();
    }
  });
})();
"""


def present(on):
    """Turns present mode's look and keys on for this page."""
    if on:
        st.html(f"<style>{PRESENT_CSS}</style><span class='present-tip'>Present mode · ← → change page · Esc to exit</span>"
                f"<script>{PRESENT_JS}</script>", unsafe_allow_javascript=True)


# ---------------------------------------------------------------- remembered picks
# The banks a visitor picks are kept in their own browser (localStorage), never on a server. On a fresh visit with
# no banks in the link, the app opens with the banks they had last time.
REMEMBER_JS = """
(() => {
  let win = window;
  try { if (!document.querySelector("[data-testid=stApp]") && window.parent.document.querySelector("[data-testid=stApp]")) win = window.parent; } catch (e) {}
  if (win.__blRemember) return;
  win.__blRemember = true;
  const KEY = "banklens_banks", DONE = "banklens_restored";
  let store, session;
  try { store = win.localStorage; session = win.sessionStorage; } catch (e) { return; }
  const banksIn = (loc) => new URL(loc.href).searchParams.get("banks");
  let top = win;
  try { if (win.top && win.top.location.href) top = win.top; } catch (e) {}
  const first = !session.getItem(DONE);
  session.setItem(DONE, "1");
  const now = banksIn(win.location) || banksIn(top.location);
  if (first && !now) {
    const saved = store.getItem(KEY);
    if (saved) { const u = new URL(top.location.href); u.searchParams.set("banks", saved); top.location.replace(u.toString()); return; }
  }
  let last = null;
  const sync = () => {
    const b = banksIn(win.location) || banksIn(top.location) || "";
    if (b === last) return;
    last = b;
    if (b) store.setItem(KEY, b); else store.removeItem(KEY);
  };
  sync();
  setInterval(sync, 1500);
})();
"""

# ---------------------------------------------------------------- the first load
SPLASH = """
<div class="bl-splash"><div class="bl-in">
<svg viewBox="0 0 48 48" width="64" height="64" aria-hidden="true"><circle cx="21" cy="21" r="13" fill="none" stroke="#d7ff3f" stroke-width="3"/>
<path d="M31 31 L41 41" stroke="#d7ff3f" stroke-width="4" stroke-linecap="round"/>
<path class="bl-line" d="M13 25 L18 19 L22 23 L29 15" fill="none" stroke="#8b93ff" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>
<b>AXIOM</b><span>Fetching today's prices for 41 banks from Yahoo Finance and the RBI's rates...</span><i></i></div></div>
<style>
.bl-splash {position:fixed; inset:0; z-index:999990; display:grid; place-items:center; background:radial-gradient(circle at 50% 40%, #1a2050, #070a1f 70%)}
.bl-in {display:flex; flex-direction:column; align-items:center; gap:10px; font-family:DM Sans, sans-serif; text-align:center; padding:0 24px}
.bl-in svg {animation:bl-bob 1.6s ease-in-out infinite}
.bl-line {stroke-dasharray:30; stroke-dashoffset:30; animation:bl-draw 1.6s ease-in-out infinite}
.bl-in b {font-size:28px; color:#e9ebff; letter-spacing:-.02em}
.bl-in span {font-size:14px; color:#9ea3c8; max-width:340px}
.bl-in i {display:block; width:180px; height:3px; border-radius:3px; margin-top:8px; background:linear-gradient(90deg, transparent, #d7ff3f, transparent);
  background-size:200% 100%; animation:bl-run 1.2s linear infinite}
@keyframes bl-draw {50% {stroke-dashoffset:0} 100% {stroke-dashoffset:-30}}
@keyframes bl-bob {50% {transform:translateY(-4px)}}
@keyframes bl-run {from {background-position:200% 0} to {background-position:-200% 0}}
</style>"""
