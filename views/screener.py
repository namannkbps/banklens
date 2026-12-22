"""Bank Screener: every listed bank in one table, with company figures and share-price measures."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import fundamentals
import plan
import ui

raw, live = ui.market()
years, rf = ui.settings()
everything = ui.all_prices()
figures, history, figures_live = ui.company_figures()
groups = ui.group_of()
mine = ui.chosen()

ui.title("Bank Screener", source="Company figures from [Yahoo Finance](https://finance.yahoo.com/)")
st.write(f"All {everything.shape[1]} listed banks in one table" + (", starting with the banks you picked" if ui.picked_by_visitor() else "")
         + ". Set the filters, then tick the banks you like to compare them.")


@st.cache_data(show_spinner="Measuring every bank...")
def build(everything, figures, years, rf, index):
    stats = plan.bank_stats(everything, years, rf, index)
    table = figures.join(stats, how="left")
    last = everything.ffill().iloc[-1]
    table.insert(0, "Price", last)
    table.insert(0, "Kind", [groups.get(b, "") for b in table.index])
    span = table["52-week high"] - table["52-week low"]
    table["Where in 52-week range"] = ((last - table["52-week low"]) / span).clip(0, 1)
    table["Analyst upside"] = table["Analyst target"] / last - 1
    weekly = everything.iloc[-260:].resample("W-FRI").last()
    table["Last year"] = [weekly[b].dropna().round(2).tolist() for b in table.index]
    return table


table = build(everything, figures, years, rf, raw["Close"][core.INDEX])

# ---------------------------------------------------------------- screens
PCT = ["ROE", "ROA", "NIM", "Cost to income", "Loan growth", "Profit growth", "Dividend yield", "Yearly return",
       "Yearly risk", "Worst fall", "Analyst upside", "Where in 52-week range"]
LOWER_IS_BETTER = {"P/E", "P/B", "Cost to income", "Yearly risk", "Beta", "Where in 52-week range"}
CAP = "Market cap (₹ cr)"


def S(theme, about, test, *order):
    """A quick screen: which banks pass, and how to rank them (one measure, or several weighed equally)."""
    return {"theme": theme, "about": about, "test": test, "order": order}


SCREENS = {
    # Value: what you pay
    "Cheap and profitable": S("Value", "P/B under 1.5 and ROE of 14% or more. Ranked: cheapest and most profitable first.",
                              lambda t: (t["P/B"] < 1.5) & (t["ROE"] >= 0.14), ("P/B", True), ("ROE", False)),
    "Below book value": S("Value", "Priced under the bank's net worth per share (P/B under 1). Cheapest first.",
                          lambda t: t["P/B"] < 1, ("P/B", True)),
    "Low P/E": S("Value", "Priced at 10 times last year's profit or less. Lowest first.",
                 lambda t: (t["P/E"] > 0) & (t["P/E"] <= 10), ("P/E", True)),
    "Dividend and value": S("Value", "Dividend yield of 1.5% or more and P/B under 1.2. Highest yield and cheapest first.",
                            lambda t: (t["Dividend yield"] >= 0.015) & (t["P/B"] < 1.2), ("Dividend yield", False), ("P/B", True)),
    # Quality: how well it earns
    "Highest ROE": S("Quality", "Return on equity of 15% or more. Highest first.", lambda t: t["ROE"] >= 0.15, ("ROE", False)),
    "Highest ROA": S("Quality", "Return on assets of 1.2% or more. Highest first.", lambda t: t["ROA"] >= 0.012, ("ROA", False)),
    "Strong margins": S("Quality", "Net interest margin of 3.5% or more. Strongest first.", lambda t: t["NIM"] >= 0.035, ("NIM", False)),
    "Efficient banks": S("Quality", "Running costs 30% of income or less (on Yahoo's figures the median bank is "
                                    "about 33%). Leanest first.",
                         lambda t: t["Cost to income"] <= 0.30, ("Cost to income", True)),
    "Quality at a fair price": S("Quality", "ROE 14%+, ROA 1%+ and P/B under 2.5. Most profitable and cheapest first.",
                                 lambda t: (t["ROE"] >= 0.14) & (t["ROA"] >= 0.01) & (t["P/B"] < 2.5), ("ROE", False), ("P/B", True)),
    # Growth
    "Fast growing loans": S("Growth", "Loans grew 18% or more in the last reported year. Fastest first.",
                            lambda t: t["Loan growth"] >= 0.18, ("Loan growth", False)),
    "Profit growth stars": S("Growth", "Profit grew 20% or more in the last reported year. Fastest first.",
                             lambda t: t["Profit growth"] >= 0.20, ("Profit growth", False)),
    "Growth at a fair price": S("Growth", "Loans grew 15%+ and P/B is 2 or less. Fastest and cheapest first.",
                                lambda t: (t["Loan growth"] >= 0.15) & (t["P/B"] <= 2), ("Loan growth", False), ("P/B", True)),
    # Income
    "Dividend payers": S("Income", "Dividend yield of 1.5% or more. Highest first.",
                         lambda t: t["Dividend yield"] >= 0.015, ("Dividend yield", False)),
    "High dividend": S("Income", "Dividend yield of 3% or more. Highest first.",
                       lambda t: t["Dividend yield"] >= 0.03, ("Dividend yield", False)),
    # Safety: how the share behaves
    "Calm shares": S("Safety", f"Yearly risk of 25% or less over the last {ui.period_name(years)}. Calmest first.",
                     lambda t: t["Yearly risk"] <= 0.25, ("Yearly risk", True)),
    "Low beta": S("Safety", "Moves less than Bank Nifty (beta 0.8 or less). Lowest first.",
                  lambda t: t["Beta"] <= 0.8, ("Beta", True)),
    "Held up in falls": S("Safety", "Worst fall no deeper than 30% over the period. Smallest fall first.",
                          lambda t: t["Worst fall"] >= -0.30, ("Worst fall", False)),
    "Best risk-adjusted": S("Safety", "Sharpe ratio of 0.8 or more: good return for the risk. Highest first.",
                            lambda t: t["Sharpe"] >= 0.8, ("Sharpe", False)),
    # Momentum: what the price is doing
    "Top performers": S("Momentum", f"Yearly return of 20% or more over the last {ui.period_name(years)}. Highest first.",
                        lambda t: t["Yearly return"] >= 0.20, ("Yearly return", False)),
    "Near a 52-week high": S("Momentum", "In the top 15% of its range over the last year. Closest to the high first.",
                             lambda t: t["Where in 52-week range"] >= 0.85, ("Where in 52-week range", False)),
    "Near a 52-week low": S("Momentum", "In the bottom quarter of its range over the last year. Closest to the low first.",
                            lambda t: t["Where in 52-week range"] <= 0.25, ("Where in 52-week range", True)),
    "Analyst favourites": S("Momentum", "Analysts tracked by Yahoo expect 15%+ upside, with 5 or more analysts. Most upside first.",
                            lambda t: (t["Analyst upside"] >= 0.15) & (t["Analysts"] >= 5), ("Analyst upside", False)),
    "Turnaround watch": S("Momentum", "Profit grew 25%+ but the share sits in the lower half of its range. Ranked on both.",
                          lambda t: (t["Profit growth"] >= 0.25) & (t["Where in 52-week range"] <= 0.5),
                          ("Profit growth", False), ("Where in 52-week range", True)),
    # Size
    "Largest banks": S("Size", "Market value of ₹1 lakh crore or more. Biggest first.", lambda t: t[CAP] >= 100000, (CAP, False)),
    "Mid-size banks": S("Size", "Market value between ₹20,000 crore and ₹1 lakh crore. Biggest first.",
                        lambda t: (t[CAP] >= 20000) & (t[CAP] < 100000), (CAP, False)),
    "Small banks": S("Size", "Market value under ₹20,000 crore. Biggest first.", lambda t: t[CAP] < 20000, (CAP, False)),
}
THEMES = list(dict.fromkeys(v["theme"] for v in SCREENS.values()))


def rank(frame, order):
    """Best first. With several measures, each counts equally: the average of the bank's places on them."""
    if len(order) == 1:
        col, up = order[0]
        return frame[col].rank(ascending=up, method="min")
    places = pd.concat([frame[col].rank(ascending=up, pct=True) for col, up in order], axis=1)
    return places.mean(axis=1).rank(method="min")


KINDS = ["Private", "Government", "Small finance"]
SIZES = {"Any size": (0, np.inf), "Large: ₹1 lakh crore or more": (100000, np.inf),
         "Mid-size: ₹20,000 crore to ₹1 lakh crore": (20000, 100000), "Small: under ₹20,000 crore": (0, 20000)}
# The basic filters: (label, measure, at most?, choices, help). "Any" switches a filter off.
BASIC = [
    ("P/E, at most", "P/E", True, [30, 20, 15, 12, 10, 8], "Price ÷ yearly profit per share. Lower can mean cheaper."),
    ("P/B, at most", "P/B", True, [3, 2, 1.5, 1.2, 1, 0.8], "Price ÷ the bank's net worth per share. Lower can mean cheaper."),
    ("Profitability: ROE, at least", "ROE", False, [5, 8, 10, 12, 14, 16], "Yearly profit on each ₹100 of shareholders' money."),
    ("Growth: loans (YoY), at least", "Loan growth", False, [5, 10, 15, 20, 25], "How much the bank's loans grew over the last year."),
    ("Financial health: ROA, at least", "ROA", False, [0.5, 0.8, 1, 1.2, 1.5],
     "Yearly profit on each ₹100 the bank owns or has lent. Above 1% is healthy for a bank."),
]


def unit(col, v):
    return v if v == "Any" else f"{v:g}%" if col in PCT else f"{v:g}×"


def reset():
    """Every filter back to 'show everything'. Values are set, not deleted, so the controls on screen follow."""
    st.session_state.update({"flt_names": [], "flt_kinds": KINDS, "flt_size": "Any size", "flt_theme": None,
                             "screen_mode": "Ready-made", **{f"flt_{row[1]}": "Any" for row in BASIC}})
    for theme in (None, *THEMES):
        st.session_state[f"flt_preset_{theme}"] = None
    st.session_state.pop("own_rules", None)


def panel_head(box, on):
    note = f"{on} in use" if on else "none in use"
    box.html(f'<div class="fh">Filters<span>{note}</span></div>')


# The banks the visitor picked come first: the bank-name filter starts with them, and "All banks" is one tap away.
yours = [b for b in (st.session_state.get("banks") or []) if b in table.index] if ui.picked_by_visitor() else []
if st.session_state.get("_flt_src") != tuple(yours):  # newly picked banks: start with them
    st.session_state["_flt_src"] = tuple(yours)
    st.session_state["flt_names"] = list(yours)
elif "flt_names" not in st.session_state:  # back on this page: as the visitor left it
    st.session_state["flt_names"] = [b for b in st.session_state.get("_flt_keep", yours) if b in table.index]
ALL_LABEL, YOURS_LABEL = f"All {len(table)} banks", f"Your {len(yours)} banks"


def scope_changed():
    v = st.session_state.get("flt_scope")
    if v == ALL_LABEL:
        st.session_state["flt_names"] = []
    elif v == YOURS_LABEL:
        st.session_state["flt_names"] = list(yours)


cur = st.session_state.get("flt_names") or []
st.session_state["flt_scope"] = ALL_LABEL if not cur else YOURS_LABEL if yours and set(cur) == set(yours) else None

phone = ui.is_phone()
if phone:
    side = main = st.container()
else:
    side, main = st.columns([1, 2.7], gap="medium")
with side.container(key="filters"):
    head = st.empty()
    basics = st.expander("Show the basic filters") if phone else st.container()
    with basics:
        if yours:
            st.pills("Banks to show", [YOURS_LABEL, ALL_LABEL], key="flt_scope", on_change=scope_changed,
                     help="Your banks are the ones you picked. Add more in the box below, or show every listed bank.")
        wanted = st.multiselect("Bank name", list(table.index), key="flt_names", placeholder="All banks",
                                filter_mode="contains", help="Type a name to add a bank. Leave it empty to see all banks.")
        st.session_state["_flt_keep"] = list(wanted)
        kinds = st.pills("Kind of bank", KINDS, selection_mode="multi", default=KINDS, key="flt_kinds") or KINDS
        size_pick = st.selectbox("Market value", list(SIZES), key="flt_size")
        limits = []
        for text, col, most, choices, help_ in BASIC:
            v = st.select_slider(text, ["Any", *choices], key=f"flt_{col}", help=help_,
                                 format_func=lambda v, col=col: str(unit(col, v)))
            if v != "Any":
                limits.append((col, most, v))
    low_cap, high_cap = SIZES[size_pick]
    keep = table["Kind"].isin(kinds)
    if wanted:
        keep &= table.index.isin(wanted)
    if size_pick != "Any size":
        keep &= (table[CAP] >= low_cap) & (table[CAP] < high_cap)
    for col, most, v in limits:
        limit = v / 100 if col in PCT else v
        keep &= ((table[col] > 0) & (table[col] <= limit)) if most else (table[col] >= limit)
    pool = table[keep.fillna(False).astype(bool)]

    with st.expander("Advanced filters", icon=":material/tune:"):
        mode = st.segmented_control("How to screen", ["Ready-made", "Build your own"], default="Ready-made",
                                    key="screen_mode") or "Ready-made"
        if mode == "Ready-made":
            counts = {name: int(spec["test"](pool).fillna(False).sum()) for name, spec in SCREENS.items()}
            theme = st.pills("Theme", THEMES, key="flt_theme", help="Leave this empty to see every screen.")
            offered = [n for n, v in SCREENS.items() if theme in (None, v["theme"])]
            preset = st.selectbox(f"Screen ({len(offered)} to choose from)", offered, index=None, key=f"flt_preset_{theme}",
                                  placeholder="Choose a screen", filter_mode="contains",
                                  format_func=lambda n: f"{n} ({counts[n]})",
                                  help="Includes risk-adjusted, turnaround and other specialised screens. The number is how many banks pass.")
            if preset:
                spec = SCREENS[preset]
                passes, order, about = spec["test"](pool).fillna(False), spec["order"], spec["about"]
            else:
                passes, order, about = pool.index == pool.index, ((CAP, False),), "Biggest bank first."
            title_of_screen = preset or ("Banks that match" if len(pool) < len(table) else "All banks")
        else:
            # Build your own: any number of conditions, like a screening website
            MEASURES = [CAP, "Price", "P/E", "P/B", "ROE", "ROA", "NIM", "Cost to income", "Loan growth", "Profit growth",
                        "Dividend yield", "Yearly return", "Yearly risk", "Sharpe", "Worst fall", "Beta",
                        "Where in 52-week range", "Analyst upside", "Analysts"]
            MEASURES = [m for m in MEASURES if m in table]
            if "own_rules" not in st.session_state:
                st.session_state["own_rules"] = [{"id": 0, "m": "ROE"}, {"id": 1, "m": "P/B"}]
                st.session_state["own_next"] = 2

            def add_rule():
                st.session_state["own_rules"].append({"id": st.session_state["own_next"], "m": "NIM"})
                st.session_state["own_next"] += 1

            def drop_rule(rid):
                st.session_state["own_rules"] = [r for r in st.session_state["own_rules"] if r["id"] != rid]

            st.caption("Add conditions; a bank must pass all of them. Values in % where the measure is a percentage.")
            passes, rules = pool.index == pool.index, []
            for rule in st.session_state["own_rules"]:
                rid = rule["id"]
                a = st.container()
                b, c, d = st.columns([2, 2, 0.9], vertical_alignment="bottom")
                m = a.selectbox("Measure", MEASURES, index=MEASURES.index(rule["m"]) if rule["m"] in MEASURES else 0,
                                key=f"own_m_{rid}", label_visibility="collapsed")
                rule["m"] = m
                low = m in LOWER_IS_BETTER
                op = b.selectbox("Is", ["at most", "at least"] if low else ["at least", "at most"], key=f"own_op_{rid}_{m}",
                                 label_visibility="collapsed")
                scale = 100 if m in PCT else 1
                typical = float(pool[m].median() * scale) if pool[m].notna().any() else 0.0
                value = c.number_input("Value", value=round(typical, 1 if scale == 100 else 2), key=f"own_v_{rid}_{m}", label_visibility="collapsed",
                                       format="%.2f", help=f"Median now: {typical:,.2f}{'%' if scale == 100 else ''}")
                d.button("", icon=":material/close:", key=f"own_x_{rid}", on_click=drop_rule, args=(rid,),
                         help="Remove this condition")
                test = pool[m] * scale >= value if op == "at least" else pool[m] * scale <= value
                passes = passes & test.fillna(False)
                rules.append((m, op, value, scale))
            e = f = g = st.container()
            e.button("Add a condition", icon=":material/add:", on_click=add_rule, disabled=len(st.session_state["own_rules"]) >= 8)
            sort_options = ["All conditions together"] + MEASURES
            sort_by = f.selectbox("Rank by", sort_options, key="own_sort")
            if sort_by == "All conditions together" and rules:
                order = tuple((m, op == "at most") for m, op, _, _ in rules)
            else:
                col = rules[0][0] if sort_by == "All conditions together" else sort_by
                order = ((col, col in LOWER_IS_BETTER),)
            g.metric("Banks that pass", int(np.asarray(passes).sum()))
            about = "Your screen: " + (" and ".join(
                f"{m} {op} {v:,.2f}{'%' if sc == 100 else ''}" for m, op, v, sc in rules) or "no conditions yet") + "."
            title_of_screen = "Your screen"

    used = len(limits) + bool(wanted) + (size_pick != "Any size") + (len(kinds) < len(KINDS)) + (
        bool(preset) if mode == "Ready-made" else len(rules))
    panel_head(head, used)
    st.button("Clear all filters", icon=":material/filter_alt_off:", on_click=reset, disabled=not used, width="stretch")

shown = pool[np.asarray(passes)].copy()
shown["Rank"] = rank(shown, order)
shown = shown.sort_values(["Rank", CAP], ascending=[True, False])
focus_cols = list(dict.fromkeys(col for col, _ in order))
if shown.empty:
    main.warning("No bank matches all of these filters. Loosen one, or clear them all.")
    ui.next_step("views/screener.py")
    st.stop()

with main:
    tiles = ui.grid(4, 4, 2)
    tiles[0].metric("Banks shown", len(shown), help=f"Out of {len(table)} listed banks.", border=True)
    tiles[1].metric("Median P/B", f"{shown['P/B'].median():.2f}×" if shown["P/B"].notna().any() else "–", border=True, help="Half the banks shown are above, half below.")
    tiles[2].metric("Median ROE", ui.pct(shown["ROE"].median()) if shown["ROE"].notna().any() else "–", border=True)
    tiles[3].metric("Median NIM", ui.pct(shown["NIM"].median(), 2) if shown["NIM"].notna().any() else "–", border=True)

    # ---------------------------------------------------------------- the table
    st.subheader(f"{title_of_screen} ({len(shown)})")
    st.caption(about + " Ranked by " + " and ".join(f"{c} ({'lowest' if up else 'highest'} first)" for c, up in order) +
               ". Tap a column's name to sort by it. Tick rows to compare those banks.")
    COLS = ["Rank", "Kind", "Price", *focus_cols, "Last year", "Where in 52-week range", CAP, "P/E", "P/B", "ROE", "ROA",
            "NIM", "Cost to income", "Loan growth", "Profit growth", "Dividend yield", "Yearly return", "Yearly risk",
            "Sharpe", "Worst fall", "Beta", "Analyst upside", "Analysts"]
    COLS = list(dict.fromkeys(COLS))
    view = shown[[c for c in COLS if c in shown]].copy()
    for c in PCT:
        view[c] = view[c] * 100
    YOY = {"Loan growth": "Loan growth (YoY)", "Profit growth": "Profit growth (YoY)"}
    table_key = "screen-table-" + str(abs(hash(tuple(view.index))) % 10 ** 8)  # a new list starts with no ticks
    st.session_state["_screen_rows"] = list(view.index)


    def ticked():
        """Ticked banks become the visitor's banks straight away, so the next pages use them."""
        rows = st.session_state.get(table_key, {}).get("selection", {}).get("rows", [])
        names = [st.session_state["_screen_rows"][i] for i in rows if i < len(st.session_state["_screen_rows"])]
        if len(names) >= 2:
            st.session_state["banks"] = names[:ui.MOST]
            st.session_state["_flt_src"] = tuple(b for b in names[:ui.MOST])  # ticking must not narrow the table


    picked = st.dataframe(
        view, width="stretch", height=min(36 * len(view) + 40, 640), on_select=ticked, selection_mode="multi-row",
        key=table_key, column_config={
            "Rank": st.column_config.NumberColumn("#", format="%d", width="small", help="Place on this screen, best first."),
            "Price": st.column_config.NumberColumn("Price (₹)", format="%.2f", help="Latest closing price."),
            "Last year": st.column_config.LineChartColumn("Last year", help="Weekly closing prices over the last year."),
            "Where in 52-week range": st.column_config.ProgressColumn(
                "52-week range", min_value=0, max_value=100, format="%.0f%%",
                help="0% is the year's low, 100% the year's high."),
            CAP: st.column_config.NumberColumn(format="%.0f"),
            "P/E": st.column_config.NumberColumn(format="%.1f"), "P/B": st.column_config.NumberColumn(format="%.2f"),
            "Sharpe": st.column_config.NumberColumn(format="%.2f"), "Beta": st.column_config.NumberColumn(format="%.2f"),
            "Analysts": st.column_config.NumberColumn(format="%d"),
            **{c: st.column_config.NumberColumn(YOY.get(c, c), format="%.2f%%" if c in ("ROA", "NIM", "Dividend yield") else "%.1f%%",
                                                help=" ".join(filter(None, (fundamentals.COLUMNS.get(c), fundamentals.MEANINGS.get(c)))) or None)
               for c in PCT if c != "Where in 52-week range"}})
    rows = picked.selection.rows if picked and picked.selection else []
    chosen_rows = [view.index[i] for i in rows if i < len(view)][:ui.MOST]
    x, y = st.columns([2.2, 1], vertical_alignment="center")
    if len(chosen_rows) >= 2:
        def study(names=tuple(chosen_rows)):
            st.session_state["banks"] = list(names)
            st.session_state["_flt_src"] = tuple(names)
            st.session_state["_to_compare"] = True

        x.button(f"Compare these {len(chosen_rows)} banks", type="primary", icon=":material/compare_arrows:", on_click=study)
        if st.session_state.pop("_to_compare", False):
            st.switch_page("views/compare.py")
        x.caption("They are now your banks: " + ", ".join(chosen_rows[:6]) + (f" and {len(chosen_rows) - 6} more" if len(chosen_rows) > 6 else "") + ".")
    else:
        x.caption(":material/info: Tick at least 2 banks in the table to study them together"
                  + (" (1 ticked so far)." if len(chosen_rows) == 1 else "."))
    with y:
        ui.download(view.drop(columns=["Last year"]).round(3), "screener", "Download")

    # ---------------------------------------------------------------- value map
    st.subheader("Price against profitability")
    st.write("Banks **below** the dashed line look cheap for the profit they make. Banks above it look expensive.")
    ui.explain("pb_roe")
    KIND_COLOUR = {"Private": ui.PALETTE[0], "Government": ui.PALETTE[1], "Small finance": ui.PALETTE[2]}
    fit = shown.dropna(subset=["ROE", "P/B"])
    fit = fit[fit["ROE"] > 0]
    fig = go.Figure()
    if len(fit) >= 4:
        slope, intercept = np.polyfit(fit["ROE"], fit["P/B"], 1)
        xs = np.linspace(fit["ROE"].min(), fit["ROE"].max(), 20)
        fig.add_trace(go.Scatter(x=xs, y=slope * xs + intercept, mode="lines", name="Typical P/B for the ROE",
                                 line=dict(color=ui.MUTED, dash="dash", width=1.5), hoverinfo="skip"))
    size = np.sqrt(shown["Market cap (₹ cr)"].fillna(1000))
    for kind, colour in KIND_COLOUR.items():
        part = shown[shown["Kind"] == kind]
        if part.empty:
            continue
        fig.add_trace(go.Scatter(
            x=part["ROE"], y=part["P/B"], mode="markers+text", name=kind,
            text=[b if b in mine else "" for b in part.index], textposition="top center",
            marker=dict(size=8 + 34 * size[part.index] / size.max(), color=colour, opacity=0.85,
                        line=dict(color=[ui.LIME if b in mine else ui.SURFACE for b in part.index],
                                  width=[3 if b in mine else 1.5 for b in part.index])),
            customdata=np.stack([part.index, part["Market cap (₹ cr)"].fillna(0), part["NIM"].fillna(0) * 100], axis=1),
            hovertemplate="<b>%{customdata[0]}</b><br>ROE %{x:.1%} · P/B %{y:.2f}<br>NIM %{customdata[2]:.2f}%"
                          "<br>Market cap ₹%{customdata[1]:,.0f} cr<extra></extra>"))
    ui.style(fig, 460, x="Return on equity (ROE)", y="Price to book (P/B)", x_pct=True)
    fig.update_layout(hovermode="closest")
    ui.show(fig)
    st.caption("Bubble size is market value. Your chosen banks have a lime ring and a name.")

# ---------------------------------------------------------------- rankings and history
rank, years_tab = st.tabs(["Rank by one measure", "Annual accounts"])
with rank:
    measure = st.selectbox("Measure", [c for c in COLS if c not in ("Rank", "Kind", "Last year", "Price")],
                           index=[c for c in COLS if c not in ("Rank", "Kind", "Last year", "Price")].index("ROE"))
    order = view[measure].dropna().sort_values(ascending=measure in LOWER_IS_BETTER)
    fmt = (lambda v: f"{v:.1f}%") if measure in PCT else (lambda v: f"{v:,.2f}")
    if order.empty:
        st.info(f"Yahoo Finance has no {measure} figure for the banks shown. Choose another measure, or show more banks.")
    else:
        ui.show(ui.bars(order.values, list(order.index), [KIND_COLOUR.get(groups.get(b), ui.GREY) for b in order.index],
                        [fmt(v) for v in order], max(300, 24 * len(order) + 60)))
        st.caption("Best first. Colours show the kind of bank: blue private, orange government, green small finance.")
with years_tab:
    who = st.multiselect("Banks", list(table.index), default=[b for b in mine if b in history][:ui.FOCUS],
                         max_selections=ui.FOCUS, key="screen-history")
    item = st.segmented_control("Show", ["Net interest income", "Profit", "Loans"], default="Net interest income",
                                key="screen-item") or "Net interest income"
    fig = go.Figure()
    for i, bank in enumerate(who):
        series = pd.Series(history.get(bank, {}).get(item, {}), dtype=float)
        if len(series):
            fig.add_trace(go.Bar(x=series.index, y=series.values, name=bank, marker_color=ui.PALETTE[i],
                                 marker_cornerradius=4, hovertemplate=f"{bank}: ₹%{{y:,.0f}} cr<extra></extra>"))
    ui.style(fig, 360, y=f"{item} (₹ crore)")
    fig.update_layout(barmode="group", bargap=0.25, bargroupgap=0.08)
    ui.show(fig)
    st.caption("Yearly figures from the company accounts on Yahoo Finance (usually the last four years).")

with st.expander("What the measures mean"):
    st.markdown("\n".join(f"- **{k}**: {v}" + (f"  \n  :gray[*In plain words:* {fundamentals.MEANINGS[k]}]" if k in fundamentals.MEANINGS else "")
                          for k, v in fundamentals.COLUMNS.items()) + f"""
- **Yearly return, risk, Sharpe, worst fall, beta**: from daily prices over the last {ui.period_name(years)}.
  Beta: how much the bank moves when Bank Nifty moves 1%.  
  :gray[*In plain words:* **return** is how much the share price grew in an average year. **Risk** is how much the
  price swings in a year: higher means a bumpier ride. **Sharpe** is the return earned above a safe government bill
  for each unit of risk: higher is better, above 1 is good. **Worst fall** is the biggest drop from a high to a later
  low. A **beta** of 1.2 means the bank tends to move 1.2% when Bank Nifty moves 1%.]
- Yahoo Finance does not publish **bad loans (NPA)**, **CASA** or **capital adequacy (CAR)**. Find those in each bank's
  results or on the RBI website.  
  :gray[*In plain words:* **NPA** are loans the borrower has stopped repaying for over 90 days. **CASA** is the share
  of deposits kept in current and savings accounts, the cheapest money a bank can get. **CAR** is the bank's own
  capital compared with its risky loans: its cushion against losses, which the RBI requires to be at least 11.5%
  (9% plus a 2.5% buffer).]
- Company figures: {"live from Yahoo Finance" if figures_live else "a saved copy, because Yahoo Finance is not responding"}{
    " (a saved copy for " + ", ".join(figures.attrs["saved"]) + ", which Yahoo sent blank)" if figures_live and figures.attrs.get("saved") else ""}.
""")

ui.next_step("views/screener.py")
