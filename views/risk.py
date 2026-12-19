import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

close, _, _ = ui.prices(limit=ui.FOCUS)
years, rf = ui.settings()
returns = core.last_years(close.pct_change().dropna(), years)

ui.title("Risk Forecast")
now, future = st.tabs(["Risk today (GARCH)", "Possible futures (simulation)"])


from slow import risk_now  # shared, so the home page can start it early


with now:
    kind = st.segmented_control("Risk model", ["GARCH", "ARCH"], default="GARCH",
                                help="ARCH(1) uses only yesterday's shock. GARCH(1,1) also remembers yesterday's risk.") or "GARCH"
    models = risk_now(returns, kind)
    if kind == "GARCH":
        ui.explain("garch")
    else:
        ui.explain("arch")
    cols = ui.grid(returns.shape[1], 4 if returns.shape[1] <= 4 else 3, 2)
    for col, bank in zip(cols, returns):
        m = models[bank]
        today, usual = m["forecast"][0], returns[bank].std() * np.sqrt(core.DAYS)
        state = "calmer than usual" if today < usual * 0.9 else "riskier than usual" if today > usual * 1.1 else "about normal"
        col.metric(bank, ui.pct(today, 0), state, delta_color="off", delta_arrow="off", border=True,
                   help=f"Estimated yearly risk for the next trading day. The average for this period is {ui.pct(usual, 0)}.")
    today_risk = {b: float(models[b]["forecast"][0]) for b in returns}
    wild, calm = max(today_risk, key=today_risk.get), min(today_risk, key=today_risk.get)
    if wild != calm:
        ui.takeaway(f"Right now {wild} is the riskiest of these banks (about {ui.pct(today_risk[wild], 0)} a year) and "
                    f"{calm} the calmest ({ui.pct(today_risk[calm], 0)}).")
    shown = st.pills("Show", list(returns), selection_mode="multi", default=list(returns), key="risk_banks") or list(returns)
    fig = go.Figure()
    for bank in shown:
        ui.line(fig, models[bank]["history"], bank, ui.COLOURS[bank], 1.6, ":.0%")
    risk_flags = ui.flag_events(fig, shown, returns.index[0], returns.index[-1])
    ui.show(ui.style(fig, 400, y="Estimated yearly risk", y_pct=True))
    ui.events_note(risk_flags)
    fade = {bank: models[bank]["persistence"] for bank in returns}
    st.write(f"Each spike is a shock. After one, risk settles fastest in **{min(fade, key=fade.get)}** and slowest in "
             f"**{max(fade, key=fade.get)}**.")

    st.subheader("How much could you lose tomorrow?")
    a, b = st.columns(2)
    bank = a.selectbox("Bank", list(returns), key="risk_bank")
    amount = b.number_input("Amount you hold (₹)", 1000, 10_000_000, 100_000, 5000)
    m = models[bank]
    loss = ui.rupees(-m["bad_day"] * amount)
    with st.container(border=True, key="varcard"):
        st.html(f'<p class="lead">Based on the model, there is an estimated 5% chance that your {ui.rupees(amount)} '
                f'investment in {bank} could lose more than <b>{loss}</b> over the next trading day.</p>')
        v1, v2, v3, v4 = ui.grid(4, 4, 2)
        v1.metric("Amount invested", ui.rupees(amount))
        v2.metric("Estimated loss on a bad day", loss, f"a fall of {ui.pct(-m['bad_day'])}", delta_color="off", delta_arrow="off")
        v3.metric("Confidence level", "95%", "19 days in 20 should be better", delta_color="off", delta_arrow="off")
        v4.metric("Time horizon", "1 day", "the next trading day", delta_color="off", delta_arrow="off")
        st.caption("This is an estimate, not the most you could lose. On rare days the loss can be larger. "
                   f"**How well has it worked?** The limit should be crossed on about 5% of days. It was crossed on {ui.pct(m['breaches'])}.")
    ui.explain("var_loss")
    with st.expander("Model details"):
        details = pd.DataFrame({x: {
            "Reaction to new shocks (alpha)": f"{v['alpha']:.2f}", "Memory of past risk (beta)": f"{v['beta']:.2f}",
            "Persistence (alpha + beta)": f"{v['persistence']:.2f}",
            "Forecast risk, next day": ui.pct(v["forecast"][0]),
            "Forecast risk, 20 days ahead": ui.pct(v["forecast"][-1])} for x, v in models.items()})
        st.table(details)
        both = {k: risk_now(returns, k) for k in ("ARCH", "GARCH")}
        fits = pd.DataFrame({k: {b: v[b]["aic"] for b in returns} for k, v in both.items()})
        winners = (fits["GARCH"] < fits["ARCH"]).sum()
        st.markdown(f"**ARCH or GARCH?** Judged by AIC (lower is better), GARCH fits better for **{winners} of "
                    f"{len(fits)}** banks. That means yesterday's risk still matters today.")
        st.dataframe(fits.rename(columns=lambda k: f"{k} AIC"), width="stretch",
                     column_config={c: st.column_config.NumberColumn(format="%.1f") for c in ("ARCH AIC", "GARCH AIC")})
        if any(v["persistence"] > 0.98 for v in models.values()):
            st.caption("Persistence close to 1 means shocks fade very slowly, so the 20-day forecast for that bank is unreliable.")
        if not all(v["converged"] for v in models.values()):
            st.warning("The model did not settle for at least one bank, so read its numbers with care.")

with future:
    ui.explain("simulation")
    a, b, c = st.columns(3)
    options = [*returns, f"Equal weight in {ui.group_name(list(returns))}"]
    what = a.selectbox("Invest in", options, index=len(options) - 1)
    amount = b.number_input("Amount (₹)", 1000, 10_000_000, 100_000, 5000, key="sim_amount")
    horizon = c.slider("Years ahead", 1, 10, 3)
    outlook = st.radio("How good will the future be?", ["Cautious", "Like the past"], horizontal=True,
                       help="Cautious keeps the past ups and downs, but sets the average growth to the risk-free rate.")
    series = returns.mean(axis=1) if what == options[-1] else returns[what]

    @st.cache_data(show_spinner="Simulating...")
    def futures(series, horizon, amount, level):
        return extras.simulate(series, horizon, amount, level)

    paths = futures(series, horizon, amount, rf if outlook == "Cautious" else None)
    ends = paths[:, -1]
    low, mid, high = np.percentile(ends, [5, 50, 95])
    x = np.linspace(0, horizon, paths.shape[1])
    keep = np.unique(np.linspace(0, len(x) - 1, 120).astype(int))
    bands = np.percentile(paths[:, keep], [5, 25, 50, 75, 95], axis=0)
    fig = go.Figure()
    for lower, upper, shade, label in [(0, 4, "rgba(42,120,214,0.14)", "90% of futures"), (1, 3, "rgba(42,120,214,0.28)", "Half of futures")]:
        fig.add_trace(go.Scatter(x=x[keep], y=bands[upper], mode="lines", line_width=0, showlegend=False, hoverinfo="skip"))
        fig.add_trace(go.Scatter(x=x[keep], y=bands[lower], mode="lines", line_width=0, fill="tonexty", fillcolor=shade,
                                 name=label, hoverinfo="skip"))
    fig.add_trace(go.Scatter(x=x[keep], y=bands[2], mode="lines", name="Median result", line=dict(color=ui.BLUE, width=2.5),
                             customdata=np.stack([bands[0], bands[4]], axis=1),
                             hovertemplate="Median: ₹%{y:,.0f}<br>90% between ₹%{customdata[0]:,.0f} and ₹%{customdata[1]:,.0f}"))
    fig.add_hline(y=amount, line_color="#9aa1ab", line_width=1, annotation_text="Amount invested", annotation_position="bottom right")
    ui.show(ui.style(fig, 420, x="Years from now", y="Value (₹)"))
    safe = amount * (1 + rf) ** horizon
    for col, (label, value) in zip(ui.grid(4, 4, 2), [
            ("Poor result (1 in 20)", ui.rupees(low)), ("Median result", ui.rupees(mid)),
            ("Chance of losing money", ui.pct((ends < amount).mean(), 0)),
            (f"Chance of beating {rf * 100:g}% a year", ui.pct((ends > safe).mean(), 0))]):
        col.metric(label, value, border=True)
    if outlook == "Like the past":
        st.warning("This assumes the next few years will be as good, on average, as the period you chose. That is often too hopeful.")

with st.expander("How this works"):
    st.markdown("""
- **GARCH(1,1)** estimates risk for each day from two things: yesterday's shock (alpha) and yesterday's risk (beta).
  It captures how calm and stormy periods cluster together.
- **ARCH(1)** is the older, simpler model: only yesterday's shock. GARCH adds memory, so risk fades gradually.
- The **bad day** figure is Value at Risk at 95%. It allows for extreme moves being more common than in a normal bell curve.
- The **simulation** draws past days in random order. It keeps how large the moves were, but not the clustering, so long calm
  or stormy spells are missed.
- Equal weight assumes the money is spread equally again every day, with no costs.
""")

ui.next_step("views/risk.py")
