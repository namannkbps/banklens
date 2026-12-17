import plotly.graph_objects as go
import streamlit as st

import core
import extras
import ui

close, _, _ = ui.prices(limit=ui.FOCUS)
years, rf = ui.settings()

ui.title("Shocks", tag="VAR model")
st.write("If one bank's share price suddenly drops, who else gets hit? This page models all the chosen banks together.")
ui.explain("var_model")


@st.cache_data(show_spinner="Modelling the banks together...")
def work(close, years):
    returns = core.last_years(close.pct_change().dropna(), years)
    fit, lags = extras.var_model(returns)
    return returns, lags, bool(fit.is_stable()), extras.leads(returns), extras.long_run(core.last_years(close, years))


returns, lags, stable, leads, (links, johansen, speed) = work(close, years)


@st.cache_data(show_spinner=False)
def surprises(returns):
    return extras.surprises(returns)

a, b = st.columns(2)
source = a.selectbox("Which bank moves first?", list(close), index=close.shape[1] - 1)
size = b.slider("How much does it move? (%)", -20.0, 20.0, -5.0, 0.5)


@st.cache_data
def spread(returns, source, size, cumulative=True):
    return extras.shock(returns, source, size, cumulative=cumulative)


path = spread(returns, source, size if size else 0.001)
others = [x for x in close if x != source]
final = path.iloc[-1]
hit = final[others].abs().idxmax()
if size:
    st.info(f"If **{source}** {'falls' if size < 0 else 'rises'} {abs(size):g}%, the model expects **{hit}** to react most: "
            f"**{path[hit].iloc[0]:+.1f}%** the same day and **{final[hit]:+.1f}%** in total after 10 days.")
else:
    st.info("Move the slider to create a shock.")

left, right = st.columns([2, 3])
with left:
    st.subheader("Total effect after 10 days")
    ui.show(ui.bars(final.values, list(close), [ui.COLOURS[x] for x in close], [f"{v:+.1f}%" for v in final], 340,
                    hover="%{y}: %{x:+.2f}%<extra></extra>"))
with right:
    st.subheader("How it spreads")
    total = st.segmented_control("Show", ["Total so far", "Each day"], default="Total so far",
                                 label_visibility="collapsed") != "Each day"
    lines = path if total else spread(returns, source, size if size else 0.001, False)
    fig = go.Figure()
    for bank in close:
        ui.line(fig, lines[bank], bank, ui.COLOURS[bank], 2.5, ":+.2f")
    ui.style(fig, 300, x="Trading days after the shock", y="Total move (%)" if total else "Move on that day (%)")
    fig.update_yaxes(zeroline=True, zerolinecolor="#c2c2c2")
    ui.show(fig)
if size:
    after = float((path[others].iloc[-1] - path[others].iloc[0]).abs().max())
    st.write("Nearly all of the reaction comes **on the same day**. After that, the lines are almost flat, so the news is "
             "already in the price." if after < abs(size) * 0.1 else
             "Part of the reaction comes **after the first day**, though effects this size can be noise.")

who, drivers, long_run = st.tabs(["Who leads whom?", "What drives the surprises?", "Long-run links (VECM)"])
with who:
    ui.explain("granger")
    text = leads.map(lambda v: "" if v != v else f"{v:.2f}" + (" ✓" if v < 0.05 else "")).values
    ui.show(ui.heat(leads, text, [[0, "#519ced"], [0.05, "#24508c"], [0.051, "#1a1f45"], [1, "#1a1f45"]], 300, 0, 1,
                    hover="%{y} leading %{x}<br>p-value %{text}<extra></extra>"))
    found = [(i, j) for i in leads.index for j in leads.columns if leads.loc[i, j] < 0.05]
    st.write("**Possible leads:** " + ", ".join(f"{i} → {j}" for i, j in found) + "." if found else
             "**No bank leads another** over this period.")
    st.caption("Numbers are p-values from Granger tests. Blue with a tick is below 0.05. With 12 tests, about one can pass by "
               "chance, so a single tick is weak evidence.")
with drivers:
    ui.explain("fevd")
    share = surprises(returns[[source, *others]])
    text = (share * 100).map("{:.0f}%".format).values
    ui.show(ui.heat(share, text, ui.SEQUENTIAL, 80 + 46 * len(share), 0, 1,
                    hover="%{y}: %{text} from %{x}<extra></extra>"))
    own = {b: share.loc[b, b] for b in share.index}
    loner = max(own, key=own.get)
    st.write(f"Read across each row. **{loner}** moves most on its own news ({own[loner] * 100:.0f}%). "
             f"Big shares in the **{source}** column mean it sets the tone for the others.")
    st.caption("Forecast error variance decomposition. The bank chosen above is placed first, as in the shock chart, "
               "so it gets the credit for news that hits several banks on the same day.")

with long_run:
    ui.explain("vecm")
    if links == 0:
        st.write(f"**No long-run link found** between the prices over {ui.period_name(years)}. Each bank can drift its own way.")
    else:
        st.write(f"The test finds **{links} long-run link{'s' if links > 1 else ''}** between the prices.")
    st.dataframe(johansen, width="stretch", column_config={
        k: st.column_config.NumberColumn(format="%.2f") for k in johansen})
    st.caption("Johansen test. Read from the top: a link is found each time the statistic is above its limit. Stop at the first "
               "row where it is not.")
    if speed is not None:
        st.write("**How strongly each bank is pulled back** towards the long-run link (VECM):")
        st.dataframe(speed, width="stretch", column_config={
            k: st.column_config.NumberColumn(format="%.4f") for k in speed})
    else:
        st.write("A **VECM** is only used when there is a long-run link, so the VAR above is the right model here.")

with st.expander("How this works"):
    st.markdown(f"""
- **VAR** (Vector Autoregression) explains all the chosen banks at once, using the past returns of every bank.
  AIC chose **{lags} past day{'s' if lags > 1 else ''}**. The model is **{'stable' if stable else 'not stable'}**.
- The shock chart is an **impulse response**. The bank you choose is put first, so a same-day move in the others is counted
  as a reaction to it. In real life, both may be reacting to the same news.
- It shows an average, based on normal days. A real crisis can spread further.
- **Granger test:** "leading" means the past of one bank improves the forecast of another. It doesn't prove cause.
- **Total so far** is the cumulative impulse response: the day-by-day reactions added up. **Each day** shows them one by one.
- **Integrated** series, like share prices, wander without a fixed level. That is why the VAR uses returns. If the prices
  share a long-run link, a **VECM** (a VAR for integrated series) is used instead: see the last tab.
- **ARDL or VAR?** ARDL explains one chosen bank. VAR treats all the banks equally and shows how shocks spread.
""")

ui.next_step("views/shocks.py")
