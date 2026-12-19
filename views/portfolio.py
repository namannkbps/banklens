import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

close, _, _ = ui.prices()
years, rf = ui.settings()

ui.title("Portfolio")
st.write(f"Choose a mix on the left. The charts update at once, using the last {ui.period_name(years)}.")
MINE = "Build my own"
ABOUT = {
    "Best Sharpe": "Most return for each unit of risk.",
    "Minimum risk": "The smoothest ride, whatever the return.",
    "Maximum return": "Highest past return, ignoring risk.",
    "Mean reversion": "Buys banks below their own 60-day average.",
    "Equal weight": "The same amount in each bank.",
    MINE: "Set each bank's share yourself.",
}
SHADE = {"Best Sharpe": ui.LIME, "Minimum risk": ui.PALETTE[2], "Maximum return": ui.PALETTE[1],
         "Mean reversion": ui.PALETTE[3], "Equal weight": ui.PALETTE[0], MINE: ui.PALETTE[4]}


@st.cache_data(show_spinner="Comparing portfolios...")
def work(close, years, rf, cap):
    returns, mixes = core.all_portfolios(close, years, rf, cap)
    return (returns, mixes, core.efficient_frontier(returns, cap), core.random_portfolios(returns, cap),
            core.unseen_test(returns, rf, cap))


if ui.is_phone():
    side = main = st.container()
else:
    side, main = st.columns([1, 2.7], gap="medium")
with side.container(key="filters"):
    st.html('<div class="fh">Your portfolio</div>')
    choice = st.radio("How to split the money", list(ABOUT), captions=list(ABOUT.values()), key="pf_choice")
    everyone = list(close)
    use = st.multiselect("Banks in the mix", everyone, default=everyone, key="pf_banks_" + "-".join(everyone)[:80],
                         help="Starts with your chosen banks. Remove one to see the mix without it.")
    if len(use) < 2:
        st.warning("Keep at least 2 banks. Showing all of them for now.")
        use = everyone
    close = close[[b for b in everyone if b in use]]
    banks = list(close)
    if choice == MINE:
        st.markdown("**Share of each bank**")
        start = 5 * round(100 / len(banks) / 5)
        parts = [st.slider(bank, 0, 100, start, 5, key=f"mine_{bank}", format="%d%%") for bank in banks]
    start_money = st.number_input("Amount invested (₹)", 1000, 10_000_000, 100_000, 5000, key="pf_amount")
    with st.expander("Advanced", icon=":material/tune:"):
        cap = st.slider("Most you would put in one bank", 30, 100, 100, 5, format="%d%%",
                        help="100% means no limit. Lower it to force the money to be spread out.") / 100
        against = st.multiselect("Compare growth with", [m for m in ABOUT if m not in (choice, MINE)], max_selections=3,
                                 default=["Equal weight"] if choice != "Equal weight" else ["Best Sharpe"], key=f"pf_against_{choice}")
        st.caption("Change the period or the risk-free rate under Change setup, at the top of the page.")

cap = max(cap, 1 / len(banks))
returns, mixes, frontier, cloud, (test_start, test) = work(close, years, rf, cap)
if choice == MINE:
    if sum(parts) == 0:
        main.warning("Put something in at least one bank. Showing equal weights for now.")
        parts = [1] * len(banks)
    mixes = {**mixes, MINE: np.array(parts) / sum(parts)}
    if sum(parts) not in (1, 100, len(banks)):
        side.caption(f"Your shares add up to {sum(parts)}%, so they are scaled to make 100%.")

points = {name: core.portfolio_point(w, returns, rf) for name, w in mixes.items()}
weights, (ret, risk, sharpe) = mixes[choice], points[choice]
best = points["Best Sharpe"]
compare = choice != "Best Sharpe"
with main:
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

    left, right = st.columns([1, 1.25])
    with left:
        st.markdown("**Asset allocation**")
        ui.show(ui.mix(weights, banks, 330, f"<b>{choice}</b>".replace(" ", "<br>", 1)))
        st.caption(" · ".join(f"{bank} {ui.pct(w, 0)}" for w, bank in sorted(zip(weights, banks), reverse=True) if w >= 0.005))
    with right:
        st.markdown("**Risk against return**")
        fig = go.Figure()
        fig.add_trace(go.Scatter(x=cloud["risk"], y=cloud["return"], mode="markers", name="2,000 random mixes",
                                 marker=dict(size=4, color="#3a4170"), hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=frontier["risk"], y=frontier["return"], mode="lines", name="Efficient frontier",
                                 line=dict(color=ui.INK, width=2), customdata=frontier[banks] * 100,
                                 hovertemplate="Risk %{x:.1%}, return %{y:.1%}<br>" + "<br>".join(
                                     f"{bank}: %{{customdata[{i}]:.0f}}%" for i, bank in enumerate(banks)) + "<extra></extra>"))
        risks = np.sqrt(np.diag(returns.cov()) * core.DAYS)
        each = [core.portfolio_point(row, returns, rf)[0] for row in np.eye(len(banks))]
        for i, bank in enumerate(banks):
            r, k, _ = core.portfolio_point(np.eye(len(banks))[i], returns, rf)
            side = "left" if k > (risks.min() + risks.max()) / 2 else "right"  # keeps names inside the chart
            # a name moves below its dot when another bank sits just above it, and above when one sits just below
            gaps = [other - r for j, other in enumerate(each) if j != i and abs(other - r) < 0.03]
            side = ("middle " if not gaps else "bottom " if min(gaps, key=abs) >= 0 else "top ") + side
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
    ui.explain("frontier")

    top = int(np.argmax(weights))
    if weights[top] > 0.95 and choice != MINE:
        reason = ("it is the only bank below its 60-day average" if choice == "Mean reversion"
                  else f"of its past {ui.period_name(years)}")
        st.info(f"This puts nearly everything in **{banks[top]}** because {reason}. "
                "That is risky if the future looks different. " +
                ("" if choice == "Mean reversion" else "Lower the limit under Advanced to spread the money."))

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
    start = start_money
    index = ui.index_returns().reindex(returns.index).fillna(0)
    st.markdown(f"**Growth of an initial {ui.rupees(start)} investment**")
    lines = {choice: (returns @ weights, SHADE[choice], 3), **{m: (returns @ mixes[m], SHADE[m], 1.8) for m in against},
             core.INDEX: (index, ui.GREY, 1.8)}
    fig, finals = go.Figure(), {}
    for name, (series, colour, width) in lines.items():
        value = (1 + series).cumprod() * start
        finals[name] = float(value.iloc[-1])
        ui.line(fig, value, name, colour, width, ":,.0f")
    fig.add_hline(y=start, line_color="#9aa1ab", line_width=1, line_dash="dot", annotation_text="Amount invested",
                  annotation_position="bottom left", annotation_font_color=ui.MUTED)
    ui.show(ui.style(fig, 420, x="Date", y="Value of the investment (₹)"))
    for col, (name, value) in zip(ui.grid(len(finals), 4, 2), finals.items()):
        col.metric(name, ui.rupees(value), ui.pct(value / start - 1), border=True)
    ui.takeaway(f"{ui.rupees(start)} in the {choice} mix became {ui.rupees(finals[choice])}; in Bank Nifty, "
                f"{ui.rupees(finals[core.INDEX])}. " + ("The mix did better." if finals[choice] > finals[core.INDEX] else "Bank Nifty did better."))
    # Each day's gain belongs to the banks that made it; added up over the period, they make the whole gain
    before = ((1 + returns @ weights).cumprod() * start).shift(1).fillna(start)
    added = (returns * weights).mul(before, axis=0).sum()
    added = added[np.asarray(weights) >= 0.005].sort_values(ascending=False)
    st.markdown(f"**How much each bank contributed to the {choice} result**")
    ui.show(ui.bars(list(added.values), list(added.index), [ui.COLOURS.get(b) or ui.GREY if len(banks) <= ui.FOCUS else ui.ACCENT for b in added.index],
                    [("+" if v >= 0 else "") + ui.rupees(v) for v in added], max(180, 34 * len(added) + 70),
                    x="Gain or loss (₹)", hover="%{y}: ₹%{x:,.0f}<extra></extra>"))
    st.caption(f"Together they add up to {ui.rupees(added.sum())}. "
               + (f"{choice} weights were chosen using this same period, so this chart flatters them. See Test on new data. "
                  if choice not in ("Equal weight", MINE) else "") + "Bank Nifty leaves out dividends.")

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
        st.markdown("**Correlation between the banks**")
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
  the money is split equally. This one ignores the limit for one bank.
- It assumes the portfolio is brought back to these weights every day, with no trading costs.
""")

ui.next_step("views/portfolio.py")
