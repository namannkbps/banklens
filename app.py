"""AXIOM: smarter calls on Indian bank stocks. Run with: streamlit run app.py"""
from pathlib import Path

import streamlit as st

import core
import ui
from web import bot, landing

phone = ui.is_phone()
st.set_page_config(page_title=ui.NAME, page_icon="web/favicon.png", layout="wide",
                   initial_sidebar_state="collapsed")

# To show a logo in the sidebar, save it as assets/logo.png
logo = Path(__file__).parent / "assets" / "logo.png"
if logo.exists():
    st.logo(str(logo), size="large")

# Short step names keep the top bar on one line; pages show the full names
SHORT = {"2 · How they move together": "2 · Move together", "4 · Put your money to work": "4 · Invest"}
sections = {}
for section, path, title, icon, _ in ui.STORY:
    sections.setdefault(SHORT.get(section, section), []).append(st.Page(path, title=title, icon=icon, default=path == ui.STORY[0][1]))
sections[ui.BANKERS[0]] = [st.Page(ui.BANKERS[1], title=ui.BANKERS[2], icon=ui.BANKERS[3])]
sections[""].append(st.Page("views/bank.py", title="Bank profile", icon=":material/search:", visibility="hidden"))
sections[""].append(st.Page("views/methods.py", title="Methods", icon=":material/menu_book:", visibility="hidden"))
sections[""].append(st.Page("views/story.py", title="YES Bank story", icon=":material/auto_stories:", visibility="hidden"))
page = st.navigation(sections, position="top")
ui.look(phone)

# Present mode, for a projector: on from Change setup, or with ?present=1 in the link
if "present" in st.query_params:
    st.session_state["present"] = st.query_params["present"] == "1"

# A branded loading screen while the first prices download (later visits use the cached copy)
splash = st.empty()
if not st.session_state.get("_warm"):
    splash.html(ui.SPLASH)

def use_set(banks):
    st.session_state["banks"] = banks


# Shareable links: the banks a visitor picks ride in the page address (?banks=YESBANK,FEDERALBNK,...),
# so a link sent to someone else opens with the same banks. No sign-up, nothing stored.
TICKER = {b: t.replace(".NS", "") for b, t in core.BANKS.items()}
FROM_TICKER = {t: b for b, t in TICKER.items()}
if "_link_read" not in st.session_state:
    st.session_state["_link_read"] = True
    wanted = [FROM_TICKER.get(t.strip().upper()) for t in st.query_params.get("banks", "").split(",") if t.strip()]
    wanted = list(dict.fromkeys(b for b in wanted if b))[:ui.MOST]
    if len(wanted) >= 2 and not st.session_state.get("banks"):
        st.session_state["banks"] = wanted


# One slim setup line at the top of every page, in place of a sidebar full of settings.
# Everything you can change sits behind "Change setup". (Hidden on the home page, which has its own picker.)
raw, live = ui.market()
names = core.available(raw)
found, rates_live = ui.risk_free_rates()
splash.empty()
st.session_state["_warm"] = True
order = sorted(found["rates"], key=lambda k: (not k.endswith("T-bill"),
                                              int(k.split("-")[0]) if k.endswith("T-bill") else int(k[-4:])))
with st.container(key="setup"):
    summary, change = st.columns([5, 1.1], vertical_alignment="center")
    with change.popover("Setup" if phone else "Change setup", icon=":material/tune:", width="stretch"):
        banks = st.multiselect(
            f"Banks to study ({len(names)} listed banks)", names, key="banks",
            placeholder="Type to search, for example HDFC or SBI",
            max_selections=ui.MOST,
            help=f"Choose 2 to {ui.MOST} banks. Every page uses these. Pages that draw one line per bank show "
                 f"{ui.FOCUS} at a time and let you pick which. Until you choose, the four largest banks are shown as an example.")
        st.caption("Quick picks")
        with st.container(horizontal=True, gap="small"):
            st.button(ui.GROUP_NAME, on_click=use_set, args=([b for b in ui.GROUP if b in names],), type="primary",
                      icon=":material/groups:", help=", ".join(ui.GROUP))
            st.button("Largest 4", on_click=use_set, args=([b for b in core.LARGEST if b in names][:4],))
            for group, members in core.GROUPS.items():
                pick = [b for b in members if b in names][:ui.MOST]
                st.button(group, on_click=use_set, args=(pick,),
                          help=", ".join(pick) + (f" (first {ui.MOST})" if len(members) > ui.MOST else ""))
        if len(banks) < 2:
            st.info("Pick at least 2 banks. Until then, pages show the four largest banks as an example.")
        left, right = st.columns(2)
        left.radio("Period", [1, 3, 5], index=2, format_func=ui.period_name, key="years", horizontal=True)
        source = right.selectbox(
            "Risk-free rate (live from RBI)", order, key="rf_source",
            format_func=lambda k: f"{k} · {found['rates'][k]:.2f}%",
            help="Yields published on the Reserve Bank of India's home page. The 91-day T-bill (Treasury bill) is "
                 "the usual risk-free rate: what the government pays to borrow for 3 months. T-bill yields are from "
                 "the last weekly auction; bond yields are as on " + (found["as_on"] or "the latest day") + ".")
        st.toggle("Present mode (for a projector)", key="present",
                  help="A light theme with larger text, and the arrow keys move to the previous or next page. "
                       "Esc turns it off. Tip: add ?present=1 to the link to open in this mode.")
        offline = st.toggle("Offline mode (use saved data)", key="offline",
                               help="Uses the copy of prices, company figures and rates saved with the app. Handy "
                                    "with no internet, or to keep numbers fixed during a presentation.")
        if st.button("Refresh live data", icon=":material/refresh:", disabled=offline):
            ui.live_market.clear()
            ui.live_fundamentals.clear()
            ui.live_rates.clear()
        if offline:
            st.caption(f"Saved prices up to {raw.index[-1]:%d %B %Y}. Saved RBI rates from {found['fetched']}.")
        else:
            st.caption(f"Live prices up to {raw.index[-1]:%d %B %Y} from [Yahoo Finance]({ui.YAHOO}). "
                       + (f"Rates live from [rbi.org.in]({ui.RBI})." if rates_live
                          else f"RBI site not responding: rates saved on {found['fetched']}."))
            if not live:
                st.warning("Yahoo Finance is not responding, so this is a saved copy of the prices.")
    if st.session_state.get("present"):
        st.query_params["present"] = "1"
    elif st.query_params.get("present") == "1":
        st.query_params["present"] = "0"
    st.session_state["rf"] = round(found["rates"][source], 2)
    ui.assign_colours(ui.chosen())
    # Keep the page address in step with the banks picked, so the link can be shared
    mine = [TICKER[b] for b in st.session_state.get("banks") or [] if b in TICKER]
    if len(mine) >= 2:
        if st.query_params.get("banks") != ",".join(mine):
            st.query_params["banks"] = ",".join(mine)
    elif "banks" in st.query_params:
        del st.query_params["banks"]
    picked = ui.chosen()
    since = core.listed_since(raw)[picked]
    young = since[since > raw.index[0]]
    short = [b[:-5] if b.endswith(" Bank") and len(b) > 9 else b for b in picked]
    shown = ", ".join(short[:4]) + (f" +{len(picked) - 4} more" if len(picked) > 4 else "")
    if not ui.picked_by_visitor():
        shown = '4 largest <span class="m">(example until you pick)</span>'
    state = ("on", "Live") if live and rates_live and not offline else ("off", "Saved copy")
    if phone:
        summary.html(f'<div class="setup"><span class="dot {state[0]}"></span><b>{state[1]}</b><span class="sep"></span>'
                     f'{len(picked) if ui.picked_by_visitor() else "4 largest"} banks<span class="sep"></span>{ui.period_name(st.session_state["years"])}'
                     f'<span class="sep"></span>{st.session_state["rf"]:.2f}% risk-free</div>')
    else:
        summary.html(
        f'<div class="setup"><span class="dot {state[0]}"></span><b>{state[1]}</b>'
        f'<span class="sep"></span><span class="k">Banks</span> {shown}'
        f'<span class="sep"></span><span class="k">Period</span> {ui.period_name(st.session_state["years"])}'
        + (f' from {young.max():%d %b %Y}' if len(young) else "")
        + f'<span class="sep"></span><span class="k">Risk-free</span> {st.session_state["rf"]:.2f}% '
          f'<span class="m">RBI {source.replace("T-bill", "bill")}</span></div>')

# Journey progress: which steps has this visitor opened? (shown as ticks in each page header)
seen = st.session_state.setdefault("seen", set())
seen.add(page.title)

st.session_state["_page"] = page.title
ui.present(st.session_state.get("present"))
if page.title != ui.STORY[0][2]:  # the home page has its own search
    landing.top_search()
bot.show()  # Axi, the helper bot, in the bottom-right corner of every page
# On the lighter pages, get the slow models of the pages ahead ready in the background (the home page does the same)
if page.title in ("Bank Screener", "Compare Banks", "Bank profile") and not st.session_state.get("offline"):
    import slow
    slow.warm(ui.finished(raw), ui.chosen(), st.session_state["years"], ui.index_returns(done=True))
st.session_state.pop("page_colours", None)  # set again by pages that show only a few banks
page.run()
