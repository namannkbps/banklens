"""Compare Banks: any 2 to 20 banks side by side. Starts with the banks you picked or ticked in the Screener."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

everything = ui.all_prices()
chosen = ui.chosen()
years, rf = ui.settings()
names = list(everything)

ui.title("Compare Banks")

# Start from your banks (ticked in the Screener or picked in the setup). Coming from a bank's profile puts that bank first.
first = st.session_state.pop("compare_first", None)
start = ([first] if first in names else []) + [b for b in chosen if b != first]
if first or st.session_state.get("_compare_sig") != tuple(chosen) or "compare_list" not in st.session_state:
    st.session_state["_compare_sig"] = tuple(chosen)
    st.session_state["compare_list"] = start[:ui.MOST]


def _set(picked):
    """Banks picked here become the visitor's banks on every later page (Next, Risk Forecast and so on)."""
    st.session_state["compare_list"] = list(picked)[:ui.MOST]
    if len(picked) >= 2:
        st.session_state["banks"] = st.session_state["compare_list"]
        st.session_state["_compare_sig"] = tuple(st.session_state["compare_list"])


def _add():
    bank = st.session_state.get("compare_find")
    st.session_state["compare_find"] = None  # empty the search bar, ready for the next name
    if bank and bank not in st.session_state["compare_list"]:
        _set([*st.session_state["compare_list"], bank])


NICK = {"State Bank of India": "SBI", "Bank of Baroda": "BoB", "Punjab National Bank": "PNB", "Bank of India": "BoI",
        "Union Bank of India": "UBI", "Jammu & Kashmir Bank": "J&K", "IDFC First Bank": "IDFC"}
label = {b: " · ".join(dict.fromkeys([b, *([NICK[b]] if b in NICK else []), core.BANKS[b].replace(".NS", "")])) for b in names}

with st.container(key="findbank"):
    mine = st.session_state["compare_list"]
    full = len(mine) >= ui.MOST
    st.selectbox("Search and add banks to compare", [b for b in names if b not in mine], index=None, key="compare_find",
                 format_func=label.get, on_change=_add, icon=":material/search:", disabled=full, filter_mode="contains",
                 placeholder=f"You have {ui.MOST} banks, the most allowed. Remove one to add another." if full
                 else "Type a bank's name, like HDFC, SBI or Axis, then press Enter")
    st.caption(f"**Comparing {len(mine)}** of {ui.MOST} at most. Tap a bank to remove it. These banks carry over to every page."
               if mine else "Nothing picked yet. Search above, or start with a quick pick.")
    with st.container(horizontal=True, gap="small", key="picked"):
        for b in mine:
            st.button(b, icon=":material/close:", icon_position="right", key=f"drop_{b}", help=f"Remove {b}",
                      on_click=_set, args=([x for x in mine if x != b],))
    with st.container(horizontal=True, gap="small", key="quickpicks", vertical_alignment="center"):
        for text, group in {ui.GROUP_NAME: ui.GROUP, "Largest 4": core.LARGEST[:4],
                            **{g: members for g, members in core.GROUPS.items() if g != "Other private banks"}}.items():
            group = [b for b in group if b in names][:ui.MOST]
            st.button(text.replace(" and payments", ""), type="tertiary", icon=":material/bolt:", key=f"quick_{text}",
                      on_click=_set, args=(group,), help="Compare " + ", ".join(group))

banks = list(mine)
if len(banks) < 2:
    banks = (banks + [b for b in [*chosen, *names] if b not in banks])[:2]
    st.info(f"Add at least 2 banks to compare. Until then, this shows {banks[0]} and {banks[1]}.")

# ---------------------------------------------------------------- scoreboard
market = ui.index_returns()


def measures(bank):
    daily = core.last_years(everything[bank].dropna().pct_change().dropna(), years)
    perf = core.performance(daily, rf)
    both = pd.concat([daily, market], axis=1, join="inner").dropna()
    return {"Yearly return": perf["Yearly return"], "Sharpe ratio": perf["Sharpe ratio"],
            "Yearly risk": perf["Yearly risk"], "Worst fall": perf["Worst fall"],
            "Days with a gain": (daily > 0).mean(),
            "Beta": extras.beta(both.iloc[:, 0], both.iloc[:, 1]) if len(both) > 20 else np.nan,
            "Since": daily.index[0]}


board = pd.DataFrame({b: measures(b) for b in banks}).T
HIGHER = {"Yearly return": True, "Sharpe ratio": True, "Yearly risk": False, "Worst fall": True, "Days with a gain": True}
best = {m: (board[m].astype(float).idxmax() if up else board[m].astype(float).idxmin()) for m, up in HIGHER.items()}
board["Wins"] = [sum(best[m] == b for m in HIGHER) for b in board.index]
# Rank: most wins first; ties go to the better average rank across the five measures
average = pd.concat([board[m].astype(float).rank(ascending=not up) for m, up in HIGHER.items()], axis=1).mean(axis=1)
board = board.assign(_avg=average).sort_values(["Wins", "_avg"], ascending=[False, True]).drop(columns="_avg")
board.insert(0, "Rank", range(1, len(board) + 1))
# The benchmark: did each bank beat the banking sector as a whole?
sector = core.performance(core.last_years(market, years), rf)
index_return = sector["Yearly return"]
board["Beat Bank Nifty by"] = board["Yearly return"].astype(float) - index_return
leader = board.index[0]
if len(banks) == 2:
    st.info(f"**{leader}** wins {board['Wins'].iloc[0]} of {len(HIGHER)} measures against "
            f"**{board.index[1]}** over {ui.period_name(years)}.")
else:
    st.info(f"Of these {len(banks)} banks, **{leader}** leads, best on {board['Wins'].iloc[0]} of {len(HIGHER)} "
            f"measures over {ui.period_name(years)}.")
ahead = int((board["Beat Bank Nifty by"] > 0).sum())
st.subheader("Scoreboard")
young = board[board["Since"] > everything.index[-1] - pd.DateOffset(years=years) + pd.Timedelta(days=10)]
show = board.drop(columns="Since").copy()
for m in ("Yearly return", "Yearly risk", "Worst fall", "Days with a gain", "Beat Bank Nifty by"):
    show[m] = show[m].astype(float) * 100
for m in ("Sharpe ratio", "Beta"):
    show[m] = show[m].astype(float)


# The sector itself, as the last row, so every bank can be read against it
NIFTY = f"{core.INDEX} (benchmark)"
level = ui.market()[0]["Close"][core.INDEX].dropna()
sector_days = core.last_years(market, years)
show["Rank"] = show["Rank"].astype(float)
show["Wins"] = show["Wins"].astype(float)
show.loc[NIFTY] = {"Yearly return": index_return * 100, "Sharpe ratio": sector["Sharpe ratio"],
                   "Yearly risk": sector["Yearly risk"] * 100, "Worst fall": sector["Worst fall"] * 100,
                   "Days with a gain": float((sector_days > 0).mean()) * 100, "Beta": 1.0, "Wins": np.nan,
                   "Rank": np.nan, "Beat Bank Nifty by": np.nan}


def highlight(column):
    if column.name not in best:
        return [""] * len(column)
    return ["background-color: rgba(215,255,63,.16); font-weight: 600" if b == best[column.name] else ""
            for b in column.index]


def benchmark_row(row):
    return ["background-color: rgba(139,147,255,.14)" if row.name == NIFTY else ""] * len(row)


st.dataframe(show.style.apply(highlight).apply(benchmark_row, axis=1), width="stretch", height=min(36 * len(show) + 40, 600), placeholder="–", column_config={
    "Rank": st.column_config.NumberColumn(format="%d", width="small"),
    "Wins": st.column_config.ProgressColumn(f"Wins (of {len(HIGHER)})", min_value=0, max_value=len(HIGHER), format="%d"),
    "Sharpe ratio": st.column_config.NumberColumn(format="%.2f"), "Beta": st.column_config.NumberColumn(format="%.2f"),
    **ui.percent_columns(["Yearly return", "Yearly risk", "Worst fall", "Days with a gain"]),
    "Beat Bank Nifty by": st.column_config.NumberColumn(
        format="%+.1f%%", help=f"Yearly return minus {core.INDEX}'s yearly return over the same period. Above 0 beat it.")})
st.caption("The best bank on each measure is highlighted. Rank: most wins first, then the better all-round placing." +
           (f" {', '.join(young.index)} listed recently, so measured over a shorter time." if len(young) else ""))
ui.explain("score")

st.markdown(f"**{core.INDEX} now, the benchmark for these banks**")
day = level.iloc[-1] / level.iloc[-2] - 1
for col, (name, value, note, tone) in zip(ui.grid(4, 4, 2), [
        ("Index value", f"{level.iloc[-1]:,.0f}", f"{day * 100:+.2f}% on {level.index[-1]:%d %b}", "normal"),
        ("Yearly return", ui.pct(index_return), f"over {ui.period_name(years)}", "off"),
        ("Yearly risk", ui.pct(sector["Yearly risk"]), f"Sharpe ratio {sector['Sharpe ratio']:.2f}", "off"),
        ("Banks that beat it", f"{ahead} of {len(board)}", "by yearly return", "off")]):
    col.metric(name, value, note, delta_color=tone, delta_arrow="auto" if tone == "normal" else "off", border=True)
st.caption(f"{core.INDEX} tracks India's largest listed banks, so it shows how the sector did as a whole. Price index: dividends are not included.")
ui.health_table(list(board.index))

# ---------------------------------------------------------------- charts: up to six banks, each in its own colour
drawn = ui.focus(list(board.index), ui.FOCUS) if len(banks) > ui.FOCUS else list(board.index)
colours = {}
for b in drawn:
    c = ui.COLOURS.get(b)
    colours[b] = c if c in ui.PALETTE and c not in colours.values() else next(
        x for x in ui.PALETTE if x not in colours.values())

joint = everything[drawn].dropna()  # from the day all of them were listed
returns = core.last_years(joint.pct_change().dropna(), years)
st.subheader("Growth of an initial ₹100 investment")
fig = go.Figure()
for b in drawn:
    ui.line(fig, (1 + returns[b]).cumprod() * 100, b, colours[b], fmt=":,.0f")
benchmark = market.reindex(returns.index).fillna(0)
ui.line(fig, (1 + benchmark).cumprod() * 100, f"{core.INDEX} (benchmark)", ui.GREY, 1.8, ":,.0f")
flags = ui.flag_events(fig, drawn, returns.index[0], returns.index[-1])
ui.show(ui.style(fig, 380, y="Value (₹)"))
ends = {b: float((1 + returns[b]).prod() * 100) for b in drawn}
top, bottom = max(ends, key=ends.get), min(ends, key=ends.get)
sector_end = float((1 + benchmark).prod() * 100)
ui.takeaway(f"₹100 in {top} grew to ₹{ends[top]:,.0f}, the most" + (f"; in {bottom}, it became ₹{ends[bottom]:,.0f}" if bottom != top else "")
            + f". The same ₹100 in Bank Nifty became ₹{sector_end:,.0f}.")
st.caption(f"The dotted line is {core.INDEX}, the banking sector as a whole. A bank above it did better than the sector.")
ui.events_note(flags)
if returns.index[0] > everything.index[-1] - pd.DateOffset(years=years) + pd.Timedelta(days=10):
    st.caption(f"Starts on {returns.index[0]:%d %B %Y}, when all of these banks had been listed.")

together, by_year, by_month, big = st.tabs(["Correlation", "Annual performance", "Monthly performance", "Biggest days"])

with together:
    ui.explain("correlation")
    all_returns = core.last_years(everything[list(board.index)].pct_change(), years)
    corr = all_returns.corr(min_periods=60)
    if len(board) == 2:
        a, b = board.index
        window = st.select_slider("Days in each reading", [20, 40, 60, 120], 60)
        rolling = all_returns[a].rolling(window).corr(all_returns[b]).dropna()
        fig = go.Figure()
        ui.line(fig, rolling, "Correlation", ui.PALETTE[0], fmt=":.2f")
        ui.style(fig, 340, y="Correlation", legend=False)
        fig.update_yaxes(range=[min(-0.1, rolling.min() - 0.05), 1])
        ui.show(fig)
        st.write(f"Average over the whole period: **{corr.loc[a, b]:.2f}**. The closer to 1, the less you gain by "
                 "holding both.")
    else:
        text = corr.map(lambda v: "" if pd.isna(v) else f"{v:.2f}").values
        ui.show(ui.heat(corr, text, ui.SEQUENTIAL, 120 + 34 * len(corr), 0, 1))
        pairs = corr.where(np.triu(np.ones(corr.shape, dtype=bool), 1)).stack()
        if len(pairs):
            lo, hi = pairs.idxmin(), pairs.idxmax()
            st.write(f"Most alike: **{hi[0]}** and **{hi[1]}** ({pairs[hi]:.2f}). Least alike: **{lo[0]}** and "
                     f"**{lo[1]}** ({pairs[lo]:.2f}). Pairs that move less together spread your risk better.")

with by_year:
    table = extras.calendar_returns(everything[list(board.index)]).T
    table = table.loc[:, table.notna().any()]
    text = (table * 100).map(lambda v: "" if pd.isna(v) else f"{v:+.0f}%").values
    ui.show(ui.heat(table, text, ui.DIVERGING, 120 + 34 * len(table), -0.5, 0.5, 0))
    st.caption(f"Return in each calendar year. Blue rose, red fell. {table.columns[-1]} runs only up to "
               f"{everything.index[-1]:%d %B}. Uses all the data, whatever period you choose.")

with by_month:
    which = st.selectbox("Bank", list(board.index), key="compare_month_bank")
    table = extras.monthly_returns(everything[which].dropna())
    table.columns = ["Jan", "Feb", "Mar", "Apr", "May", "Jun", "Jul", "Aug", "Sep", "Oct", "Nov", "Dec"]
    text = (table * 100).map(lambda v: "" if pd.isna(v) else f"{v:+.0f}%").values
    ui.show(ui.heat(table, text, ui.DIVERGING, 110 + 42 * len(table), -0.25, 0.25))
    st.caption("Blue months rose and red months fell. Colours reach full strength at 25%.")

with big:
    which = st.selectbox("Bank", list(board.index), key="compare_days_bank")
    order = core.last_years(everything[which].dropna().pct_change().dropna(), years).sort_values()
    left, right = st.columns(2)
    for col, part, label in ((left, order.head(5), "Five worst days"), (right, order.tail(5)[::-1], "Five best days")):
        frame = (part * 100).rename("Move").to_frame()
        frame.index = [f"{d:%d %b %Y}" for d in frame.index]
        col.markdown(f"**{label}**")
        col.dataframe(frame, width="stretch", column_config=ui.percent_columns(["Move"]))

ui.download(show.round(4), "compare")
with st.expander("How this works"):
    st.markdown(f"""
- Each bank is measured over the last {ui.period_name(years)} of its own prices, so a recently listed bank is not cut short.
- **Wins** count the measures on which a bank is the best of those compared. All five count equally.
- **Correlation** runs from -1 (opposite) to 1 (together), from daily returns.
- Charts show up to {ui.FOCUS} banks at once so each keeps a clear colour; the scoreboard shows all of them.
""")

ui.next_step("views/compare.py")
