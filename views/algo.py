import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import trading
import ui

raw, _ = ui.market()
close, volume = core.split(raw, ui.chosen())
years, rf = ui.settings()

ui.title("Algo Trading")
st.write("Pick a trading rule and see whether it would have beaten simply holding the share.")

a, b = st.columns([2, 5])
bank = a.selectbox("Bank", list(close))
family = b.segmented_control("Kind of rule", trading.FAMILIES, default="Trend", key="algo_family",
                             help="Trend rules ride moves that have started. Overbought / oversold rules bet that "
                                  "extreme moves reverse. Breakout rules jump in when the price escapes its range. "
                                  "Volume rules check whether real money backs the move.") or "Trend"
choices = [r for r, (f, _) in trading.RULES.items() if f == family]
c, m = st.columns([2, 5])
strategy = c.selectbox(f"Trading rule ({len(choices)} of {len(trading.RULES)})", choices, key=f"algo_rule_{family}")
mode = m.radio("On a sell signal", ["Short the share (class method)", "Stay in cash"], horizontal=True)
short = mode.startswith("Short")
st.caption(f"**{strategy}:** {ui.RULES[strategy]}")
ui.explain("algo")

rule = trading.settings(strategy)
d, e, f = st.columns([3, 2, 2])
with d:
    if strategy in ("SMA crossover", "EMA crossover"):
        x, y = st.columns(2)
        rule["fast"] = x.slider("Short average (days)", 3, 25, 12, help="The class uses 12.")
        rule["slow"] = y.slider("Long average (days)", 26, 200, 26, help="The class uses 26.")
    elif strategy == "Momentum":
        rule["lookback"] = st.slider("Compare with the price this many days ago", 5, 120, 20, 5)
    elif strategy == "RSI":
        rule["low"], rule["high"] = st.slider("Buy below / sell above", 10, 90, (30, 70), 5)
    elif strategy == "Bollinger Bands":
        rule["width"] = st.slider("Band width", 1.0, 3.0, 2.0, 0.25, help="Wider bands give fewer signals.")
    elif "period" in rule:
        x, y = st.columns(2) if len(rule) > 1 else (st.container(), None)
        rule["period"] = x.slider("Look-back (days)", 5, 60, rule["period"], key=f"period_{strategy}",
                                  help=f"The standard setting is {trading.RULES[strategy][1]['period']} days.")
        if strategy in ("Stochastic", "Money Flow Index"):
            rule["low"], rule["high"] = y.slider("Buy below / sell above", 5, 95, (rule["low"], rule["high"]), 5,
                                                 key=f"levels_{strategy}")
        elif strategy == "Williams %R":
            rule["low"], rule["high"] = y.slider("Buy below / sell above", -95, -5, (rule["low"], rule["high"]), 5,
                                                 key="levels_williams")
        elif strategy == "CCI":
            rule["level"] = y.slider("Signal level (±)", 50, 250, rule["level"], 25, key="level_cci")
        elif strategy == "ADX":
            rule["level"] = y.slider("Strong trend above", 10, 40, rule["level"], 5, key="level_adx")
        elif strategy == "Supertrend":
            rule["mult"] = y.slider("Distance (× average swing)", 1.0, 5.0, rule["mult"], 0.5, key="mult_st")
    else:
        st.caption({"MACD": "MACD uses its standard settings: 12, 26 and 9 days.",
                    "Golden cross": "Golden cross always uses the 50-day and 200-day averages.",
                    "Parabolic SAR": "Parabolic SAR uses its standard settings: steps of 0.02, up to 0.2.",
                    "Ichimoku": "Ichimoku uses its standard 9-day and 26-day lines."}[strategy])
cost = e.slider("Cost per trade", 0.0, 0.5, 0.1, 0.05, format="%.2f%%",
                help="Brokerage, taxes and price gaps. The class code uses 0%.") / 100
use_volume = f.checkbox("Trade only on high-volume days", help="Act only when volume is above its 20-day average.")


def bars_of(name):
    return raw["High"][name].reindex(close.index), raw["Low"][name].reindex(close.index)


high, low = bars_of(bank)
data, algo, hold = core.backtest(close[bank], volume[bank], years, strategy, rf, short, cost, use_volume,
                                 high, low, **rule)
_, over, panel, levels = trading.signal(strategy, close[bank].iloc[-300:], high.iloc[-300:], low.iloc[-300:],
                                        volume[bank].iloc[-300:], **rule)
log = core.trade_log(data)

better = algo["Total return"] > hold["Total return"]
text = (f"Over {ui.period_name(years)}, ₹100 became **₹{100 * (1 + algo['Total return']):,.0f}** with this rule and "
        f"**₹{100 * (1 + hold['Total return']):,.0f}** by simply holding {bank}.")
(st.success if better else st.warning)(text + (" The rule did better." if better else " Holding did better."))

last = int(data["Position"].iloc[-1])
for col, (label, value) in zip(ui.grid(4, 4, 2), [
        ("Signal now", "Buy" if last == 1 else "Sell"),
        ("Sharpe ratio", f"{algo['Sharpe ratio']:.2f}"),
        ("Worst fall", ui.pct(algo["Worst fall"], 0)),
        ("Winning trades", f"{(log['Result'] > 0).sum()} of {len(log)}" if len(log) else "No trades")]):
    col.metric(label, value, border=True)

signals, growth, trades, tune, every = st.tabs(
    ["Buy and sell signals", "Strategy vs buy and hold", "Trade log", "Find the best settings", "Every rule on every bank"])

with signals:
    candles = st.toggle("Show candles")
    fig = go.Figure()
    if candles:
        bars = core.last_years(raw, years)
        fig.add_trace(go.Candlestick(
            x=bars.index, open=bars["Open"][bank], high=bars["High"][bank], low=bars["Low"][bank], close=bars["Close"][bank],
            name="Price", increasing_line_color=ui.BLUE, decreasing_line_color="#9aa1ab"))
    else:
        ui.line(fig, data["Price"], "Price", ui.COLOURS[bank], fmt=":,.2f")
    for name, colour in zip(over, [ui.INK, "#9aa1ab"]):
        if strategy == "Parabolic SAR":
            fig.add_trace(go.Scatter(x=data.index, y=data[name], mode="markers", name=name,
                                     marker=dict(size=3, color=ui.INK), hovertemplate="SAR %{y:,.2f}<extra></extra>"))
        else:
            ui.line(fig, data[name], name, colour, 1.3, ":,.2f")
    for name, rows, symbol, colour in [("Buy", data[data["Change"] > 0], "triangle-up", ui.GREEN),
                                       ("Sell", data[data["Change"] < 0], "triangle-down", ui.RED)]:
        fig.add_trace(go.Scatter(x=rows.index, y=rows["Price"], mode="markers", name=name,
                                 marker=dict(symbol=symbol, size=12, color=colour, line=dict(color=ui.SURFACE, width=1)),
                                 hovertemplate=f"{name} signal<extra></extra>"))
    ui.style(fig, 480, y="Price (₹)")
    fig.update_xaxes(rangeslider=dict(visible=True, thickness=0.07))
    if years > 1:  # start on the latest year, so the signals are easy to see
        fig.update_xaxes(range=[data.index[-1] - pd.DateOffset(years=1), data.index[-1]])
    ui.show(fig)
    st.caption("Drag the handles under the chart to see other dates.")
    if panel:
        fig = go.Figure()
        for name, colour in zip(panel, [ui.BLUE, "#f47230", ui.LIME]):
            ui.line(fig, data[name], name, colour, fmt=":,.2f")
        for level in levels:
            fig.add_hline(y=level, line_color="#9aa1ab", line_width=1, line_dash="dot")
        ui.style(fig, 260, y=strategy)
        if years > 1:
            fig.update_xaxes(range=[data.index[-1] - pd.DateOffset(years=1), data.index[-1]])
        ui.show(fig)

with growth:
    left, right = st.columns([3, 2])
    with left:
        st.markdown(f"**Growth of an initial ₹100 investment in {bank}: following the rule, or simply holding**")
        fig = go.Figure()
        ui.line(fig, (1 + data["Strategy"]).cumprod() * 100, strategy, ui.RED, fmt=":,.0f")
        ui.line(fig, (1 + data["Return"]).cumprod() * 100, "Buy and hold", ui.GREY, fmt=":,.0f")
        ui.show(ui.style(fig, 340, y="Value (₹)"))
        st.markdown("**How far each one fell from its highest point**")
        fig = go.Figure()
        ui.line(fig, extras.drawdown(data["Strategy"]), strategy, ui.RED, 1.6, ":.1%")
        ui.line(fig, extras.drawdown(data["Return"]), "Buy and hold", ui.GREY, 1.6, ":.1%")
        ui.show(ui.style(fig, 260, y="Fall from peak", y_pct=True))
        ui.explain("drawdown")
    with right:
        rows = {k: [f"{v[k]:.2f}" if k == "Sharpe ratio" else ui.pct(v[k]) for v in (algo, hold)] for k in algo}
        st.table(pd.DataFrame(rows, index=[strategy, "Buy and hold"]).T)

with trades:
    if log.empty:
        st.write("This rule made no trades in this period.")
    else:
        shown = log.iloc[::-1].copy()
        shown["Result"] *= 100
        wins, losses = log.loc[log["Result"] > 0, "Result"], log.loc[log["Result"] <= 0, "Result"]
        st.write(f"**{len(log)} trades**, lasting {log['Days'].mean():.0f} trading days on average. " +
                 (f"Average win: **{ui.pct(wins.mean())}**. " if len(wins) else "") +
                 (f"Average loss: **{ui.pct(losses.mean())}**." if len(losses) else ""))
        st.dataframe(shown, width="stretch", hide_index=True, column_config={
            "First day": st.column_config.DateColumn(format="D MMM YYYY"),
            "Last day": st.column_config.DateColumn(format="D MMM YYYY"),
            **ui.percent_columns(["Result"])})
        ui.download(shown.round({c: 2 for c in shown.select_dtypes("number")}), "trades", "Download the trades")
        still_open = "The newest trade is still open. " if log["Last day"].iloc[-1] == data.index[-1] else ""
        st.caption(f"{still_open}Results include the trading cost.")

with tune:
    st.write(f"Total return for {bank} with 25 different pairs of moving averages. Is there a magic setting?")
    grid, best = core.sma_grid(close[bank], volume[bank], years, rf, short, cost, use_volume)
    named = grid.copy()
    named.index, named.columns = [f"{i} days" for i in grid.index], [f"{i} days" for i in grid.columns]
    size = float(grid.abs().max().max())
    fig = ui.heat(named, (grid * 100).map("{:.0f}%".format).values, ui.DIVERGING, 330, -size, size,
                  hover="Short average %{y}, long average %{x}<br>Total return %{text}<extra></extra>")
    fig.update_xaxes(title="Long average")
    fig.update_yaxes(title="Short average")
    ui.show(fig)
    f_, s_ = best["pair"]
    st.info(f"**A fair test.** On the first 70% of days, the best pair was **{f_} and {s_} days** "
            f"({ui.pct(best['early'], 0)}). On the remaining days, the same pair made **{ui.pct(best['later'], 0)}**, against "
            f"**{ui.pct(best['hold'], 0)}** for simply holding.")
    st.caption("The best square on this map was found by looking back. Picking it and expecting the same again is called overfitting.")

with every:
    st.write(f"**Total return over {ui.period_name(years)}.** Each row is a bank and each column is a trading rule with its standard "
             "settings. Compare any column with **Buy and hold**, the first one. Your trading cost and sell-signal choices apply.")

    @st.cache_data(show_spinner="Testing every rule on every bank...", max_entries=8)
    def every_rule(banks, years, rf, short, cost, use_volume, _close, _volume, _raw, stamp):
        table = {}
        for name in banks:
            h, l = _raw["High"][name].reindex(_close.index), _raw["Low"][name].reindex(_close.index)
            row = {}
            for s in trading.RULES:
                run = core.backtest(_close[name], _volume[name], years, s, rf, short, cost, use_volume, h, l)
                row[s] = run[1]["Total return"] * 100
            row["Buy and hold"] = run[2]["Total return"] * 100
            table[name] = row
        return pd.DataFrame(table).T

    grid = every_rule(tuple(close), years, rf, short, cost, use_volume, close, volume, raw, str(close.index[-1]))
    names = list(trading.RULES)
    best_rule = grid[names].idxmax(axis=1)
    table = grid[["Buy and hold", *names]].copy()
    table.insert(0, "Best rule", best_rule)
    table.index.name = "Bank"
    st.dataframe(table, width="stretch", column_config={
        **ui.percent_columns(grid.columns), "Best rule": st.column_config.TextColumn(help="The rule with the highest total return for this bank.")})
    wins = int(grid[names].gt(grid["Buy and hold"], axis=0).sum().sum())
    best = grid[names].gt(grid["Buy and hold"], axis=0).sum().sort_values(ascending=False)
    st.write(f"The rules beat buy and hold in **{wins} of {len(grid) * len(names)}** cases. "
             f"Best record: **{best.index[0]}**, ahead of holding for {best.iloc[0]} of {len(grid)} banks.")
    ui.download(grid.round(2), "all_rules")

with st.expander("How this works"):
    st.markdown("""
- The position changes **one day after** the signal, so the test never uses a price it couldn't have known.
- **Short the share** means earning when the price falls, as in the class code. In India, ordinary investors can't
  short shares overnight in the cash market, so **Stay in cash** is closer to what they could do. Cash earns nothing here.
- **Trend** rules (SMA, EMA, Golden cross, MACD, TRIX, ADX, Parabolic SAR, Supertrend, Ichimoku, Aroon, Momentum)
  ride moves that have started. **Overbought / oversold** rules (RSI, Stochastic, Williams %R, Bollinger Bands) bet
  that extreme moves reverse. **Breakout** rules (Donchian, CCI) jump in when the price escapes its range. **Volume**
  rules (On-Balance Volume, Money Flow Index, Chaikin Money Flow, VWAP) check whether real money backs the move.
- Rules that use the day's high and low (ADX, SAR, Supertrend, Stochastic and others) use Yahoo Finance's daily bars.
- **EMA** (exponential moving average) gives recent days more weight than older ones, so it turns sooner than the SMA.
- **Bollinger Bands** sit above and below the 20-day average price. They widen when the share is jumpy.
- Each change of position pays the trading cost. Going straight from buy to short counts as two trades.
- **Worst fall** is the biggest drop from a peak. **Sharpe ratio** is return above the risk-free rate, per unit of risk.
""")

ui.next_step("views/algo.py")
