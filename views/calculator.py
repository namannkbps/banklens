import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

close, _, _ = ui.prices(limit=ui.FOCUS)
years, rf = ui.settings()
MIX = f"Equal weight in {ui.group_name(list(close))}"

ui.title("Investment Calculator")
st.write("What would your money be worth today? Try one payment, or a fixed amount every month (a SIP).")
ui.explain("sip")

a, b, c = st.columns(3)
monthly = a.segmented_control("How you invest", ["Monthly", "All at once"], default="Monthly") != "All at once"
amount = b.number_input("Amount each month (₹)" if monthly else "Amount (₹)", 100, 10_000_000,
                        5000 if monthly else 100_000, 500, key=f"amount_{monthly}")
first, last = close.index[0].date(), close.index[-1].date()
start = c.date_input("Start date", core.last_years(close, years).index[0].date(), min_value=first,
                     max_value=(close.index[-1] - pd.DateOffset(months=2)).date(), format="DD/MM/YYYY", key=f"start_{years}")

prices = close[close.index >= pd.Timestamp(start)]
growth = prices / prices.iloc[0]
growth[MIX] = (1 + prices.pct_change().fillna(0).mean(axis=1)).cumprod()
days = (growth.index - growth.index[0]).days
safe_name = f"Safe deposit at {rf * 100:g}%"
growth[safe_name] = (1 + rf) ** (days / 365)

results = {name: extras.invest(growth[name], amount, monthly) for name in growth}
paid = results[MIX][0]["Paid in"].iloc[-1]
final = pd.Series({name: r[0]["Value"].iloc[-1] for name, r in results.items()}).sort_values(ascending=False)
best = final.index[0]
st.info(f"You would have paid in **{ui.rupees(paid)}** since {prices.index[0]:%d %B %Y}. The best choice was **{best}**, worth "
        f"**{ui.rupees(final.iloc[0])}**. The worst was **{final.index[-1]}**, worth **{ui.rupees(final.iloc[-1])}**.")

colours = {**{b: ui.COLOURS[b] for b in close}, MIX: ui.RED, safe_name: ui.GREY}
shown = st.pills("Show", list(growth), selection_mode="multi", default=list(growth), key=f"calc_{rf}") or list(growth)
left, right = st.columns(2)
with left:
    st.subheader("Value over time")
    fig = go.Figure()
    for name in shown:
        ui.line(fig, results[name][0]["Value"], name, colours[name], fmt=":,.0f")
    ui.line(fig, results[MIX][0]["Paid in"], "Paid in", "#c2c2c2", 1.5, ":,.0f")
    ui.show(ui.style(fig, 430, y="Value (₹)"))
with right:
    st.subheader("Value today")
    ui.show(ui.bars(final.values, list(final.index), [colours[n] for n in final.index], [ui.rupees(v) for v in final], 440,
                    hover="%{y}: ₹%{x:,.0f}<extra></extra>"))

table = pd.DataFrame({
    "Paid in (₹)": paid, "Worth now (₹)": final.round(0), "Gain (₹)": (final - paid).round(0),
    "Yearly return": [results[n][1] * 100 for n in final.index]}, index=final.index)
st.dataframe(table, width="stretch", column_config={
    **{k: st.column_config.NumberColumn(format="localized") for k in ["Paid in (₹)", "Worth now (₹)", "Gain (₹)"]},
    **ui.percent_columns(["Yearly return"])})
ui.download(table.round(2), "calculator")

losers = [n for n in close if final[n] < final[safe_name]]
if losers:
    st.write(f"**{', '.join(losers)}** did worse than a safe deposit over this period, despite the extra risk.")

with st.expander("How this works"):
    st.markdown("""
- Monthly payments go in on the **first trading day of each month**. The first payment is on your start date.
- **Yearly return** is the XIRR, which allows for each payment being invested for a different length of time.
- Dividends are treated as reinvested. Taxes and brokerage are left out, and fractions of a share are allowed.
- The safe deposit uses the risk-free rate in your setup (top of the page).
""")

ui.next_step("views/calculator.py")
