import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

close, _, _ = ui.prices()
years, rf = ui.settings()
banks = list(close)

ui.title("Portfolio")
st.write(f"How to split your money between the {len(banks)} chosen banks, based on the last {ui.period_name(years)}.")
cap = st.slider("Most you would put in one bank", 30, 100, 100, 5, format="%d%%",
                help="100% means no limit. Lower it to force the money to be spread out.") / 100


@st.cache_data(show_spinner="Comparing portfolios...")
def work(close, years, rf, cap):
    returns, mixes = core.all_portfolios(close, years, rf, cap)
    return (returns, mixes, core.efficient_frontier(returns, cap), core.random_portfolios(returns, cap),
            core.unseen_test(returns, rf, cap))


returns, mixes, frontier, cloud, (test_start, test) = work(close, years, rf, cap)
MINE = "Build my own"
ABOUT = {
    "Best Sharpe": "Most return for each unit of risk.",
    "Minimum risk": "The smoothest ride, whatever the return.",
    "Maximum return": "Highest past return, ignoring risk.",
    "Mean reversion": "Buys banks trading below their own 60-day average, hoping they bounce back.",
    "Equal weight": "The same amount in each bank. A simple benchmark.",
    MINE: "Move the sliders and watch your star move on the chart. Can you beat Best Sharpe?",
}
choice = st.segmented_control("Portfolio", list(ABOUT), default="Best Sharpe") or "Best Sharpe"
st.write(ABOUT[choice])

if choice == MINE:
    start = 5 * round(100 / len(banks) / 5)
    parts = [col.slider(bank, 0, 100, start, 5, key=f"mine_{bank}")
             for col, bank in zip(ui.grid(len(banks), min(len(banks), 6), 2), banks)]
    if sum(parts) == 0:
        st.warning("Put something in at least one bank. Showing equal weights for now.")
        parts = [1] * len(banks)
    mixes = {**mixes, MINE: np.array(parts) / sum(parts)}
    if sum(parts) != 100:
        st.caption(f"Your sliders add up to {sum(parts)}, so they are scaled to make 100%.")

points = {name: core.portfolio_point(w, returns, rf) for name, w in mixes.items()}
weights, (ret, risk, sharpe) = mixes[choice], points[choice]
best = points["Best Sharpe"]
compare = choice != "Best Sharpe"
a, b, c = ui.grid(3, 3, 2)
a.metric("Average yearly return", ui.pct(ret), f"{(ret - best[0]) * 100:+.1f} points vs Best Sharpe" if compare else None,
         border=True)
b.metric("Yearly risk", ui.pct(risk), f"{(risk - best[1]) * 100:+.1f} points vs Best Sharpe" if compare else None,
         delta_color="inverse", border=True, help="How much returns swing in a typical year.")
c.metric("Sharpe ratio", f"{sharpe:.2f}", f"{sharpe - best[2]:+.2f} vs Best Sharpe" if compare else None, border=True,
         help="Return above the risk-free rate, per unit of risk.")
if choice == MINE and cap == 1:
    beaten = float((cloud["return"] - core.daily_rf(rf) * core.DAYS).div(cloud["risk"]).lt(sharpe).mean())
    st.write(f"Your mix has a better Sharpe ratio than **{beaten * 100:.0f}%** of 2,000 random mixes.")

left, right = st.columns([2, 3])
with left:
    st.subheader("Where the money goes")
    ui.show(ui.mix(weights, banks, 330, f"<b>{choice}</b>".replace(" ", "<br>", 1)))
    st.caption(" · ".join(f"{bank} {ui.pct(w, 0)}" for w, bank in sorted(zip(weights, banks), reverse=True) if w >= 0.005))
with right:
    st.subheader("Risk against return")
    ui.explain("frontier")
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=cloud["risk"], y=cloud["return"], mode="markers", name="2,000 random mixes",
                             marker=dict(size=4, color="#3a4170"), hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=frontier["risk"], y=frontier["return"], mode="lines", name="Efficient frontier",
                             line=dict(color=ui.INK, width=2), customdata=frontier[banks] * 100,
                             hovertemplate="Risk %{x:.1%}, return %{y:.1%}<br>" + "<br>".join(
                                 f"{bank}: %{{customdata[{i}]:.0f}}%" for i, bank in enumerate(banks)) + "<extra></extra>"))
    risks = np.sqrt(np.diag(returns.cov()) * core.DAYS)
    for i, bank in enumerate(banks):
        r, k, _ = core.portfolio_point(np.eye(len(banks))[i], returns, rf)
        side = "middle left" if k >= risks.max() else "middle right"  # keeps names inside the chart
        named = len(banks) <= ui.FOCUS  # with many banks, names show on hover only
        fig.add_trace(go.Scatter(
            x=[k], y=[r], mode="markers+text" if named else "markers", text=[bank], textposition=side, showlegend=False,
            marker=dict(size=11, color=ui.COLOURS[bank], line=dict(color=ui.SURFACE, width=2)),
            hovertemplate=f"{bank}<br>Risk %{{x:.1%}}, return %{{y:.1%}}<extra></extra>"))
    fig.add_trace(go.Scatter(
        x=[risk], y=[ret], mode="markers", name=choice,
        marker=dict(size=18, symbol="star", color=ui.RED, line=dict(color=ui.SURFACE, width=1.5)),
        hovertemplate=f"{choice}<br>Risk %{{x:.1%}}, return %{{y:.1%}}<extra></extra>"))
    ui.style(fig, 380, x="Yearly risk", y="Average yearly return", x_pct=True, y_pct=True)
    fig.update_layout(hovermode="closest")
    fig.update_xaxes(range=[min(frontier["risk"].min(), risks.min()) - 0.03, risks.max() + 0.04])
    ui.show(fig)

top = int(np.argmax(weights))
if weights[top] > 0.95 and choice != MINE:
    reason = ("it is the only bank below its 60-day average" if choice == "Mean reversion"
              else f"of its past {ui.period_name(years)}")
    st.info(f"This puts nearly everything in **{banks[top]}** because {reason}. "
            "That is risky if the future looks different. " +
            ("" if choice == "Mean reversion" else "Lower the limit above to spread the money."))

mixed, grown, bad, fair = st.tabs(["Compare portfolios", "Growth over time", "Bad days and links", "Test on new data"])

with mixed:
    picked = st.pills("Portfolios to compare", list(mixes), selection_mode="multi",
                      default=[m for m in mixes if m != MINE] + ([MINE] if MINE in mixes else []),
                      key=f"compare_{choice == MINE}") or list(mixes)
    for start in range(0, len(picked), 3):
        for col, name in zip(st.columns(3), picked[start:start + 3]):
            r, k, s = points[name]
            with col.container(border=True):
                st.markdown(f"**{name}**")
                ui.show(ui.mix(mixes[name], banks, 230, f"Sharpe<br><b>{s:.2f}</b>"), key=f"donut_{name}")
                st.caption(f"Return {ui.pct(r)} · Risk {ui.pct(k)}")
    ui.explain("sharpe")
    table = pd.DataFrame({n: mixes[n] for n in picked}, index=banks).T * 100
    table["Return"] = [points[n][0] * 100 for n in picked]
    table["Risk"] = [points[n][1] * 100 for n in picked]
    table["Sharpe"] = [points[n][2] for n in picked]
    st.dataframe(table, width="stretch", column_config={
        **ui.percent_columns([*banks, "Return", "Risk"]), "Sharpe": st.column_config.NumberColumn(format="%.2f")})
    ui.download(table.round(2), "portfolios")

with grown:
    start = st.number_input("Starting amount (₹)", 1000, 10_000_000, 100_000, 5000)
    index = ui.index_returns().reindex(returns.index).fillna(0)
    fig, lines = go.Figure(), {choice: (returns @ weights, ui.RED)}
    if choice != "Equal weight":
        lines["Equal weight"] = (returns @ mixes["Equal weight"], ui.BLUE)
    lines[core.INDEX] = (index, ui.GREY)
    for name, (series, colour) in lines.items():
        ui.line(fig, (1 + series).cumprod() * start, name, colour, fmt=":,.0f")
    ui.show(ui.style(fig, 400, y="Value (₹)"))
    for col, (name, (series, _)) in zip(st.columns(len(lines)), lines.items()):
        col.metric(name, ui.rupees((1 + series).prod() * start), border=True)
    finals = {name: float((1 + series).prod() * start) for name, (series, _) in lines.items()}
    ui.takeaway(f"{ui.rupees(start)} in the {choice} mix became {ui.rupees(finals[choice])}; in Bank Nifty, "
                f"{ui.rupees(finals[core.INDEX])}. " + ("The mix did better." if finals[choice] > finals[core.INDEX] else "Bank Nifty did better."))
    st.caption(f"{choice} weights were chosen using this same period, so this chart flatters them. See Test on new data. "
               "Bank Nifty leaves out dividends." if choice not in ("Equal weight", MINE) else "Bank Nifty leaves out dividends.")

with bad:
    left, right = st.columns([3, 2])
    with left:
        st.markdown("**How bad can a day be?**")
        frame = returns.copy()
        frame[choice] = returns @ weights
        down = extras.downside(frame) * 100
        st.dataframe(down, width="stretch", column_config=ui.percent_columns(down.columns))
        ui.explain("cvar")
    with right:
        st.markdown("**Do the banks move together?**")
        corr = returns.corr()
        ui.show(ui.heat(corr, corr.map("{:.2f}".format).values, ui.SEQUENTIAL, 300, 0, 1))
        ui.explain("correlation")

with fair:
    ui.explain("backtest")
    st.write("The weights above are chosen with hindsight. Here they are chosen on the first 70% of days only, "
             f"then tested on the days from {test_start:%d %B %Y}.")
    shown = test[["Total return", "Yearly risk", "Sharpe ratio", "Worst fall"]].copy()
    shown[["Total return", "Yearly risk", "Worst fall"]] *= 100
    st.dataframe(shown, width="stretch", column_config={
        **ui.percent_columns(["Total return", "Yearly risk", "Worst fall"]),
        "Sharpe ratio": st.column_config.NumberColumn(format="%.2f")})
    winner = test["Sharpe ratio"].idxmax()
    if test["Sharpe ratio"].max() - test.loc["Best Sharpe", "Sharpe ratio"] < 0.1:
        st.write("**Best Sharpe** was the best, or close to the best, for its risk in this test.")
    else:
        st.write(f"**{winner}** did best for its risk in this test, not Best Sharpe. Past winners don't always keep winning.")

with st.expander("How this works"):
    st.markdown("""
- **Return** is the average daily return × 252 trading days. **Risk** is the standard deviation of daily returns × √252.
- **Sharpe ratio** = (return − risk-free rate) ÷ risk.
- Weights can't be negative (no short selling) and always add up to 100%.
- The **efficient frontier** is the lowest risk available for each level of return. Hover over it to see the weights.
  A mix below the line is beaten by one on it.
- **Mean reversion** weights compare today's prices with the 60-day average. If no bank is below its average,
  the money is split equally. This one ignores the limit set above.
- It assumes the portfolio is brought back to these weights every day, with no trading costs.
""")

ui.next_step("views/portfolio.py")
