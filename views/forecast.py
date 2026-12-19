import numpy as np
import plotly.graph_objects as go
import streamlit as st

import core
import predict
import ui

close, _, _ = ui.prices()
years, rf = ui.settings()

ui.title("Forecasting")
st.write("Nine models estimate where the share price could go. Each one is first tested on recent days it never saw, so you "
         "can see how far to trust it.")

a, b, c = st.columns(3)
bank = a.selectbox("Bank", list(close))
horizon = b.select_slider("Days to forecast", [5, 10, 20, 40, 60], 20, help="Trading days. 20 days is about a month.")
window = c.slider("Days in the moving averages", 5, 60, 20, 5)
ui.explain("forecast")


from slow import race  # shared, so the home page can start it early


prices = core.last_years(close[bank], years)
table, past, future, random = race(prices, horizon, window)
winner = table.index[0]
naive_error = table.loc[predict.NAIVE, "Average error (%)"]
beat = [m for m in table.index if m != predict.NAIVE and table.loc[m, "Average error (%)"] < naive_error]

# Direction: on each hidden test day, did the model say up or down from where the test began, and was it right?
start = prices[prices.index < past.index[0]].iloc[-1]
actual = np.sign(prices.reindex(past.index) - start)
right = {m: float((np.sign(past[m] - start) == actual).mean()) for m in table.index if m != predict.NAIVE}
table["Direction right"] = [right.get(m, np.nan) for m in table.index]

st.info(f"Over the last {horizon} trading days, **{winner}** came closest, missing by **"
        f"{ui.pct(table.loc[winner, 'Average error (%)'])}** a day on average. "
        + (f"Only **{len(beat)} of {len(table) - 1}** models beat simply assuming the price stays where it is."
           if len(beat) < len(table) - 1 else "Every model beat simply assuming the price stays where it is."))

with st.container(border=True, key="honest"):
    st.markdown("**How accurate are these forecasts?** Scored only on the "
                f"{horizon} days hidden from the models")
    sharp = max(right, key=right.get) if right else None
    k1, k2, k3 = st.columns(3)
    k1.metric("Closest model is off by", ui.pct(table.loc[winner, "Average error (%)"]), f"{winner}: average miss", delta_color="off")
    if sharp:
        k2.metric("Best at direction", ui.pct(right[sharp], 0), f"{sharp}: up or down called right", delta_color="off")
    k3.metric("A coin flip", "50%", "what pure guessing gets", delta_color="off")
    st.caption("A model only helps if it beats both the coin flip and 'tomorrow = today'. Over a few weeks, most don't: "
               "share prices move mostly on news no model can see.")

default = [winner] + ([predict.NAIVE] if winner != predict.NAIVE else [table.index[1]])
picked = st.pills("Models on the chart", list(table.index), selection_mode="multi", default=default,
                  key=f"models_{bank}_{horizon}_{window}") or default
# A fixed colour per model: one for each of the ten, never cycled
SHADES = [ui.GREY, *ui.PALETTE, ui.ACCENT, ui.RED, ui.LIME]
colours = {name: SHADES[i % len(SHADES)] for i, name in enumerate(predict.models(window))}
recent = prices.iloc[-max(4 * horizon, 120):]
fig = go.Figure()
ui.line(fig, recent, "Actual price", ui.INK, 2, ":,.2f")
for name in picked:
    ui.line(fig, past[name], f"{name}", colours[name], 2.2, ":,.2f", legendgroup=name)
    ui.line(fig, future[name], f"{name}, next {horizon} days", colours[name], 2.2, ":,.2f", legendgroup=name,
            showlegend=False)
    fig.data[-1].line.dash = "dot"
fig.add_vrect(x0=past.index[0], x1=past.index[-1], fillcolor=ui.ACCENT, opacity=0.06, line_width=0,
              annotation_text="Test: hidden from the models", annotation_position="top left")
fig.add_vline(x=prices.index[-1], line_color="#9aa1ab", line_width=1)
ui.show(ui.style(fig, 450, y="Price (₹)"))
st.caption("Solid lines in the shaded area are forecasts of days the model never saw. Dotted lines are the forecasts "
           "for the days ahead.")

with st.expander("What does each model do?", icon=":material/help:"):
    st.markdown(f"""
| Model | In simple words | Good for |
|---|---|---|
| **Last price** | Tomorrow will be the same as today | The benchmark every model has to beat |
| **Moving average, weighted moving average** | The average of the last {window} prices. The weighted one counts recent days more | Smoothing out daily noise |
| **Exponential smoothing** (single, double, triple) | An average that slowly forgets old prices. Double adds a trend, triple adds a weekly pattern | Prices with a steady direction |
| **AR and MA** | Use recent daily returns (AR) or recent forecast mistakes (MA) | Short-lived patterns |
| **ARMA** | Uses both of these together | Estimating the next few daily returns |
| **ARIMA** | Works on the price itself, by first looking at how much it changes each day | Prices that drift up or down over time |

**How to interpret this:** look at the average error first. If a model can't beat "Last price", its forecast adds little.
""")

st.subheader("Which model was most accurate?")
shown = table.copy()
shown["Average error (%)"] *= 100
shown["Change from today"] *= 100
shown["Direction right"] *= 100
st.dataframe(shown, width="stretch", column_config={
    "Typical error (₹)": st.column_config.NumberColumn(format="₹%.2f", help="Root mean squared error"),
    "Forecast (₹)": st.column_config.NumberColumn(format="₹%.2f", help=f"Price expected in {horizon} trading days"),
    **ui.percent_columns(["Average error (%)", "Change from today"], 2),
    "Direction right": st.column_config.NumberColumn(
        format="%.0f%%", help="Share of hidden test days where the model got the direction from the test's first day right. A coin flip gets about 50%.")})
ui.download(shown.round(3), "forecasts")
st.subheader("Can past prices predict this share?")
ui.explain("random")
with st.container(border=True):
    walk = random["price_p"] > 0.05
    st.markdown(
        f"- **Price:** ADF p-value {random['price_p']:.2f}. "
        + ("It wanders like a random walk, so its future level is hard to predict." if walk
           else "It tends to return to a level.")
        + f"\n- **Daily returns:** ADF p-value {random['returns_p']:.2f}. "
        + ("They are stationary, which is what AR, MA and ARMA need." if random["returns_p"] < 0.05
           else "They are not stationary.")
        + f"\n- **Patterns in returns:** Ljung-Box p-value {random['pattern_p']:.2f}. "
        + ("No clear pattern, so returns look close to random." if random["pattern_p"] > 0.05
           else "There is some pattern for AR, MA and ARMA to use."))
    st.caption("This is why the simple benchmark is hard to beat: if prices follow a random walk, today's price is "
               "already the best guess for tomorrow.")

with st.expander("How this works"):
    st.markdown(f"""
- **Last price** is the benchmark: it assumes nothing changes.
- **Moving average** forecasts the average of the last {window} prices. **Weighted moving average** gives recent days
  more weight (the newest day counts {window} times as much as the oldest).
- **Single exponential smoothing** is a weighted average where weights fade smoothly. **Double (Holt)** adds a trend.
  **Triple (Holt-Winters)** also adds a pattern that repeats every 5 trading days (one week).
- **AR** (autoregressive) uses past returns, **MA** (moving average model) uses past forecast errors, and **ARMA** uses
  both. They are fitted to daily returns, which are stationary, and the best order is chosen by AIC.
- **ARIMA** works on the price itself. The "I" (integrated) step takes the daily change first, because prices wander
  while changes don't, fits an ARMA to the changes and adds them back up. It uses log prices with a drift, and picks
  ARIMA(1,1,0), (0,1,1) or (1,1,1) by AIC.
- **Average error** is the mean absolute percentage error (MAPE). **Typical error** is the root mean squared error (RMSE).
- Prices are adjusted for dividends and splits. Forecasts are not advice: no model here knows about news.
""")

ui.next_step("views/forecast.py")
