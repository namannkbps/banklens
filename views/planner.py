"""Invest Planner: your money, how many banks, which ones and how to split. Out comes a buy list."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import plan
import ui

raw, live = ui.market()
years, rf = ui.settings()
everything = ui.all_prices()
figures, _, figures_live = ui.company_figures()
groups = ui.group_of()

ui.title("Invest Planner", source="Company figures from [Yahoo Finance](https://finance.yahoo.com/)")
st.write("Tell us how much you want to invest and in how many banks. We pick the banks, split the money and "
         "work out how many shares to buy, using live prices.")


@st.cache_data(show_spinner="Scoring every bank...")
def scores(everything, years, rf, index):
    return plan.bank_stats(everything, years, rf, index)


stats = scores(everything, years, rf, raw["Close"][core.INDEX])

with st.container(border=True, key="plan-inputs"):
    a, b = st.columns(2)
    capital = a.number_input("Money to invest (₹)", 1000, 100_000_000, 100_000, 5000,
                             help="The amount you have today.")
    how = b.selectbox("Which banks?", list(plan.PICKS), index=2, help="How we choose the banks.")
    b.caption(plan.PICKS[how])
    mine = ui.chosen()
    c, d = st.columns(2)
    if how == "My chosen banks":
        count = len(mine)
        c.markdown(f"**Number of banks:** {count} (from your setup)")
    else:
        count = c.slider("How many banks?", 2, ui.MOST, 10, help=f"From 2 to {ui.MOST} banks.")
    kinds = d.pills("Kinds of bank", ["Private", "Government", "Small finance"], selection_mode="multi",
                    default=["Private", "Government", "Small finance"], key="plan-kinds")
    e, f = st.columns(2)
    split = e.selectbox("How to split the money", list(plan.SPLITS), help="How much goes into each bank.")
    e.caption(plan.SPLITS[split])
    cap = f.slider("Most in any one bank", 5, 100, max(25, int(np.ceil(100 / max(count, 2) / 5) * 5)), 5,
                   format="%d%%", help="Keeps the money spread out. It can't be below 100% ÷ number of banks.") / 100
    g, h = st.columns(2)
    monthly = g.number_input("Add every month (₹, optional)", 0, 10_000_000, 0, 500,
                             help="A monthly top-up (SIP), used for the projection only.")
    horizon = h.slider("Plan for how many years?", 1, 30, 10)

pool = stats[stats.index.map(lambda b: groups.get(b) in (kinds or ["Private", "Government", "Small finance"]))]
banks = plan.choose(how, count, pool if how != "My chosen banks" else stats, figures, mine)
if len(banks) < 2:
    st.warning("Fewer than 2 banks match. Add more kinds of bank or change how banks are chosen.")
    st.stop()
if len(banks) < count:
    st.caption(f"Only {len(banks)} banks match these choices, so the plan uses {len(banks)}.")

close = everything[banks].dropna()
returns = core.last_years(close.pct_change().dropna(), years)
sizes = figures["Market cap (₹ cr)"] if "Market cap (₹ cr)" in figures else pd.Series(dtype=float)
cap = max(cap, 1 / len(banks))


@st.cache_data(show_spinner="Working out the split...")
def split_money(split, returns, sizes, rf, cap):
    return plan.weights(split, returns, sizes, rf, cap)


w = split_money(split, returns, sizes, rf, cap)
prices = everything[banks].ffill().iloc[-1]
orders, left = plan.buy_list(capital, w, prices)
orders.index.name = "Bank"
invested = capital - left
ret, risk, sharpe = core.portfolio_point(w, returns, rf)
bad_year = capital * (np.exp(np.log1p(ret) - plan.Z95 * risk) - 1)
yields = figures["Dividend yield"].reindex(banks).fillna(0) if "Dividend yield" in figures else pd.Series(0, banks)
dividends = float(orders["Cost"] @ yields)

tiles = ui.grid(6, 3, 2)
tiles[0].metric("Invested", ui.rupees(invested), border=True, help="Cost of the whole shares in the buy list.")
tiles[1].metric("Cash left over", ui.rupees(left), border=True, help="Too little to buy one more share of any bank.")
tiles[2].metric("Average yearly return", ui.pct(ret), border=True, help=f"Past {ui.period_name(years)}, not a promise.")
tiles[3].metric("Yearly risk", ui.pct(risk), border=True, help="How much a year's return typically swings.")
tiles[4].metric("A bad year (1 in 20)", ui.rupees(bad_year), border=True,
                help="If the past average and swings carry on, 1 year in 20 is worse than this.")
tiles[5].metric("Dividends a year", ui.rupees(dividends), border=True, help="Using each bank's latest dividend yield.")

st.subheader("Your buy list")
table = orders.copy()
table.insert(0, "Kind", [groups.get(b, "") for b in banks])
for col, name in (("P/B", "P/B"), ("ROE", "ROE")):
    if name in figures:
        table[col] = figures[name].reindex(banks).values * (100 if col == "ROE" else 1)
st.dataframe(table, width="stretch", height=min(38 * len(table) + 40, 560), column_config={
    "Price": st.column_config.NumberColumn("Price (₹)", format="%.2f"),
    "Target %": st.column_config.NumberColumn(format="%.1f%%"),
    "Shares": st.column_config.NumberColumn("Shares to buy", format="%d"),
    "Cost": st.column_config.NumberColumn("Cost (₹)", format="%.0f"),
    "Actual %": st.column_config.ProgressColumn("Share of money", format="%.1f%%", min_value=0,
                                                max_value=float(max(table["Actual %"].max(), 1))),
    "P/B": st.column_config.NumberColumn(format="%.2f"), "ROE": st.column_config.NumberColumn(format="%.1f%%")})
st.caption(f"Prices of {raw.index[-1]:%d %B %Y}. Brokerage and taxes are not included.")
x, y = st.columns(2)
with x:
    ui.download(table.round(2), "buy_list", "Download the buy list")
y.button("Study these banks in every page", icon=":material/travel_explore:", width="stretch",
         on_click=lambda: st.session_state.update(banks=list(banks)),
         help="Makes these the banks in your setup.")

money, grow, future, where, why = st.tabs(["Where the money goes", "If you had bought before", "What could happen next",
                                           "Where the risk comes from", "Why these banks"])

with money:
    ui.show(ui.mix(orders["Cost"].values / invested if invested else w, banks, 340, f"<b>{len(banks)}</b><br>banks"))

with grow:
    held = core.last_years(close, years)
    value = (held / held.iloc[0]) @ (capital * w)  # bought once, then left alone
    index = raw["Close"][core.INDEX].reindex(held.index).ffill()
    days = (held.index - held.index[0]).days
    fig = go.Figure()
    ui.line(fig, value, "Your plan", ui.LIME, 2.6, ":,.0f")
    ui.line(fig, capital * index / index.iloc[0], core.INDEX, ui.BLUE, 1.8, ":,.0f")
    ui.line(fig, pd.Series(capital * (1 + rf) ** (days / 365), held.index), f"Fixed deposit at {rf * 100:g}%",
            ui.GREY, 1.8, ":,.0f")
    ui.show(ui.style(fig, 380, y="Value (₹)"))
    m1, m2, m3 = st.columns(3)
    m1.metric("Your plan today", ui.rupees(value.iloc[-1]), ui.pct(value.iloc[-1] / capital - 1), border=True)
    m2.metric(core.INDEX, ui.rupees(capital * index.iloc[-1] / index.iloc[0]),
              ui.pct(index.iloc[-1] / index.iloc[0] - 1), border=True)
    m3.metric("Fixed deposit", ui.rupees(capital * (1 + rf) ** (days[-1] / 365)), border=True)
    note = " The banks were chosen using this same period, so this flatters the plan." if how not in (
        "My chosen banks", "Biggest banks") or split in ("Best Sharpe", "Minimum risk") else ""
    st.caption(f"Bought on {held.index[0]:%d %B %Y} and held, with no rebalancing.{note} Bank Nifty leaves out dividends.")

with future:
    ui.explain("projection")
    path = plan.projection(capital, monthly, ret, risk, horizon)
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=path.index, y=path["Good case (1 in 20)"], line=dict(width=0), showlegend=False,
                             hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=path.index, y=path["Bad case (1 in 20)"], fill="tonexty", line=dict(width=0),
                             fillcolor="rgba(139,147,255,0.18)", name="9 in 10 outcomes", hoverinfo="skip"))
    ui.line(fig, path["Middle"], "Middle", ui.LIME, 2.6, ":,.0f")
    ui.line(fig, path["Money put in"], "Money put in", ui.GREY, 1.6, ":,.0f")
    for name in ("Good case (1 in 20)", "Bad case (1 in 20)"):
        fig.add_trace(go.Scatter(x=path.index, y=path[name], name=name, mode="lines", showlegend=False,
                                 line=dict(width=0), hovertemplate="%{y:,.0f}"))
    ui.style(fig, 380, x="Years from now", y="Value (₹)")
    ui.show(fig)
    end = path.iloc[-1]
    n1, n2, n3 = st.columns(3)
    n1.metric(f"Middle after {horizon} years", ui.rupees(end["Middle"]), border=True)
    n2.metric("Good case (1 in 20)", ui.rupees(end["Good case (1 in 20)"]), border=True)
    n3.metric("Bad case (1 in 20)", ui.rupees(end["Bad case (1 in 20)"]), border=True)
    st.caption(f"Money put in: {ui.rupees(end['Money put in'])}. This assumes the past {ui.period_name(years)}'s "
               "average and swings carry on, which they rarely do exactly. It is a guide, not a forecast.")

with where:
    share = plan.risk_share(w, returns).sort_values(ascending=False)
    st.markdown("**Share of the swings from each bank**")
    ui.explain("risk_share")
    ui.show(ui.bars(share.values, list(share.index), ui.ACCENT, [f"{v:.0%}" for v in share],
                    max(260, 26 * len(share) + 60), hover="%{y}: %{x:.1%}<extra></extra>"))
    alone = float(returns.std().values @ w * np.sqrt(core.DAYS))
    st.write(f"Held on their own, these banks would swing **{ui.pct(alone)}** a year on average (weighted). "
             f"Together they swing **{ui.pct(risk)}**, because they don't all move at once. "
             f"That **{ui.pct(alone - risk)}** is what spreading your money buys you.")

with why:
    shown = stats.reindex(banks).join(figures, how="left")
    cols = [c for c in ["Yearly return", "Yearly risk", "Sharpe", "Beta", "P/B", "ROE", "NIM", "Market cap (₹ cr)"]
            if c in shown]
    shown = shown[cols].copy()
    for c in ("Yearly return", "Yearly risk", "ROE", "NIM"):
        if c in shown:
            shown[c] *= 100
    st.dataframe(shown, width="stretch", column_config={
        **ui.percent_columns(["Yearly return", "Yearly risk", "ROE", "NIM"]),
        "Sharpe": st.column_config.NumberColumn(format="%.2f"), "Beta": st.column_config.NumberColumn(format="%.2f"),
        "P/B": st.column_config.NumberColumn(format="%.2f"),
        "Market cap (₹ cr)": st.column_config.NumberColumn(format="%.0f")})
    st.caption(f"{how}: {plan.PICKS[how]} Measured over the last {ui.period_name(years)}. "
               "Company figures from Yahoo Finance" + ("." if figures_live else " (saved copy, Yahoo is not responding)."))

with st.expander("How this works"):
    st.markdown(f"""
- **Choosing banks.** Banks are ranked by the rule you pick, and the top ones are used. Banks listed for less than
  the chosen period are left out of the rankings.
- **Splitting.** *Best Sharpe* and *Minimum risk* use the same optimiser as the Portfolio page. *By size* uses market value.
  *Calmer gets more* gives each bank 1 ÷ its daily risk. Every split respects the limit for one bank.
- **Buy list.** Each bank gets its share of the money, rounded down to whole shares. Spare cash then buys one more share
  of whichever bank is furthest below its target, until not even the cheapest share fits.
- **A bad year** is the return 1.645 standard deviations below the average, so 1 year in 20 should be worse.
- **What could happen next** assumes yearly returns are log-normal with the past average and risk, each monthly top-up
  growing from the month it is added. The band is approximate.
- **Where the risk comes from** splits the portfolio's variance by bank: weight × (covariance with the portfolio).
- Past returns don't promise future returns. This is for learning, not investment advice.
""")

ui.next_step("views/planner.py")
