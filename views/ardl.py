import numpy as np
import plotly.graph_objects as go
import streamlit as st

import core
import ui

close, _, _ = ui.prices(limit=ui.FOCUS)
years, rf = ui.settings()

ui.title("ARDL")
st.write("Does a bank's price move today depend on its own past moves and on the other banks?")
ui.explain("ardl")
a, c = st.columns(2, vertical_alignment="bottom")
target = a.selectbox("Bank to explain", list(close))
others = [x for x in close if x != target]
using = st.pills("Explain it using", others, selection_mode="multi", default=others, key=f"using_{target}") or others
with c.popover("Model settings", icon=":material/tune:", width="stretch"):
    maxlag = st.slider("Most past days to test", 1, 6, 5)
    rule = st.radio("How to choose the number of lags", ["AIC", "BIC"], horizontal=True,
                    help="A lag is a past day. AIC keeps more of them. BIC is stricter and keeps fewer.")


@st.cache_data(show_spinner="Testing different lags...")
def work(close, years, target, ic, maxlag):
    return (core.run_ardl(close, years, target, ic, maxlag), core.bounds_test(close, years, target, maxlag),
            core.stationarity(core.last_years(close, years)))


res, bounds, adf = work(close[[target, *using]], years, target, rule.lower(), maxlag)
table = res["table"].copy()


def readable(name):
    if name == "const":
        return "Constant"
    bank, lag = name.rsplit(".L", 1)
    return f"{bank}, " + {"0": "same day", "1": "1 day ago"}.get(lag, f"{lag} days ago")


past_share = ui.pct(max(res["past_r2"], 0))
a, b, c = ui.grid(3, 3, 2)
a.metric("Explained by the model", ui.pct(res["r2"], 0), border=True,
         help="R²: share of the bank's daily moves explained, including what other banks did the same day.")
b.metric("Explained by the past alone", past_share, border=True,
         help="Adjusted R² using only past days of the banks chosen. This is what could help you predict. "
              "Shown as 0% if the past adds nothing.")
c.metric("Days used", f"{res['days']:,}", border=True)

same = table[table.index.str.endswith(".L0")]
parts = []
if len(same):
    key = same["Effect"].abs().idxmax()
    parts.append(f"{target} responds most to **{key.rsplit('.L', 1)[0]}**: when that bank rises 1%, {target} "
                 f"moves about **{same.loc[key, 'Effect']:+.2f}%** the same day, with the others unchanged.")
if res["past_p"] is None:
    parts.append("The model kept **no past days**, so past moves did not help explain today's.")
elif res["past_p"] < 0.05:
    amount = "almost none" if res["past_r2"] < 0.0005 else f"only about {past_share}"
    parts.append(f"Past days are **statistically significant** (p = {res['past_p']:.3f}), but they explain {amount} "
                 "of daily moves, so they are of little use for prediction.")
else:
    parts.append(f"Past days are **not statistically significant** (p = {res['past_p']:.3f}), so recent moves "
                 "tell you little about today's.")
st.info(" ".join(parts))

effects, whatif, fit, checks = st.tabs(["What moves the share", "What if?", "Model against reality", "Long run and checks"])

with effects:
    rows = table.drop(index="const")
    if len(rows):
        fig = ui.bars(rows["Effect"], [readable(n) for n in rows.index],
                      [ui.BLUE if p < 0.05 else ui.PALE for p in rows["p-value"]],
                      [f"{v:+.2f}" for v in rows["Effect"]], 110 + 38 * len(rows),
                      x=f"Change in {target} (%) for a 1% move")
        ui.show(fig)
        st.caption("Blue bars are statistically significant (p-value below 0.05). Grey bars could be chance.")
    with st.expander("Full results table"):
        full = table.copy()
        full.index = [readable(n) for n in full.index]
        full["Significant?"] = np.where(full["p-value"] < 0.05, "Yes", "No")
        st.dataframe(full, width="stretch", column_config={
            "Effect": st.column_config.NumberColumn(format="%.4f"),
            "p-value": st.column_config.NumberColumn(format="%.4f")})
        ui.download(full.round(4), "ardl")

with whatif:
    st.write(f"Suppose the other banks move today. What does the model expect for **{target}**?")
    moves = {bank: col.slider(f"{bank} (%)", -10.0, 10.0, 2.0 if i == 0 else 0.0, 0.5, key=f"move_{target}_{bank}")
             for i, (col, bank) in enumerate(zip(st.columns(len(using)), using))}
    path = core.what_if(table, target, moves)
    total = float(np.sum(path))
    left, right = st.columns([1, 2])
    left.metric(f"{target} today", f"{path[0]:+.2f}%", border=True)
    left.metric("After 5 more days", f"{total:+.2f}%", border=True)
    with right:
        names = ["Today", "Day 1", "Day 2", "Day 3", "Day 4", "Day 5"]
        fig = go.Figure(go.Bar(x=names, y=path, width=0.55, marker_color=ui.COLOURS[target],
                               text=[f"{v:+.2f}" if abs(v) >= 0.005 else "0" for v in path], textposition="outside",
                               cliponaxis=False, hovertemplate="%{x}: %{y:+.2f}%<extra></extra>"))
        ui.style(fig, 280, y="Expected move (%)", legend=False)
        fig.update_layout(hovermode="closest")
        fig.update_yaxes(zeroline=True, zerolinecolor="#c2c2c2")
        ui.show(fig)
    st.caption(f"This is an average. The model explains only {ui.pct(res['r2'], 0)} of {target}'s daily moves, so a real day "
               "can look very different.")

with fit:
    days = st.slider("Days to show", 30, min(250, res["days"]), 90, 10)
    recent = res["history"].tail(days)
    fig = go.Figure()
    ui.line(fig, recent["Actual"], "What happened", ui.PALE, 2, ":+.2f")
    ui.line(fig, recent["Model"], "What the model says", ui.COLOURS[target], 2, ":+.2f")
    ui.show(ui.style(fig, 360, y="Daily move (%)"))
    right_way = float((np.sign(res["history"]["Actual"]) == np.sign(res["history"]["Model"])).mean())
    st.write(f"The model gets the direction right on **{ui.pct(right_way, 0)}** of days. It already knows the other banks' "
             "moves that day, so this is explaining, not predicting.")

with checks:
    st.markdown("**Do these banks move together in the long run?**")
    if bounds["stat"] > bounds["upper"]:
        answer = (f"**Yes, this test finds a long-run link** between {target} and the others. The Shocks (VAR) page runs "
                  "a second test. Treat the link as weak unless both agree.")
    elif bounds["stat"] < bounds["lower"]:
        answer = f"**No long-run link found.** {target}'s price can drift away from the others."
    else:
        answer = "**Unclear.** The result falls between the two limits, so the test can't decide."
    st.write(answer)
    st.caption(f"Bounds test: F = {bounds['stat']:.2f}, against 5% limits of {bounds['lower']:.2f} and "
               f"{bounds['upper']:.2f}. Above the upper limit means a link, below the lower limit means none.")
    st.markdown("**Short run and long run**")
    ui.explain("runs")
    runs = bounds["runs"].copy()
    runs.index.name = f"A 1% move in"
    st.dataframe(runs, width="stretch", column_config={
        c: st.column_config.NumberColumn(format="%+.2f%%", help=h) for c, h in (
            ("Short run (same day)", f"Same-day change in {target} (%) for a 1% move."),
            ("Long run", f"Settled change in {target}'s price (%) for a lasting 1% change in that bank's price."))})
    pull = bounds["speed"]
    if bounds["stat"] <= bounds["upper"]:
        st.caption("The test above found no firm long-run link, so treat the long-run column as rough. The short-run "
                   "column still holds.")
    elif pull < 0:
        half = np.log(0.5) / np.log(1 + pull)
        st.write(f"**Speed back to the long-run path:** {target} closes about **{-pull * 100:.1f}%** of any gap each "
                 f"day, so half a gap is gone in about **{half:.0f} trading days**.")
    else:
        st.write(f"**Speed back to the long-run path:** none. {target} does not get pulled back, so the long-run "
                 "numbers above are not reliable.")
    ok_adf = bool((adf["Return p-value"] < 0.05).all())
    ok_left = res["leftover_p"] > 0.05
    st.markdown(
        "**Is the model sound?**\n"
        f"- {'✅' if ok_adf else '⚠️'} **Daily returns are stable over time (stationary):** "
        f"{'all the banks pass' if ok_adf else 'at least one bank fails'} the ADF test.\n"
        f"- {'✅' if ok_left else '⚠️'} **No pattern left over:** the Ljung-Box p-value is {res['leftover_p']:.2f}"
        f"{', so the model has not missed a clear pattern' if ok_left else ', so some pattern remains unexplained'}.")

with st.expander("How this works"):
    st.markdown("""
- **Autoregressive** means the bank's own past. **Distributed lag** means the other banks' moves today and on past days.
- The model uses **daily returns**, because prices wander over time while returns are stable. The ADF test checks this.
- It tries combinations of past days and keeps the one with the best AIC or BIC score. With more than three other banks, they all share one number of past days, because trying every mix would take tens of thousands of models.
- A **p-value** below 0.05 means the effect is unlikely to be chance. Because the lags were picked from the same data,
  treat results close to 0.05 with caution.
- Same-day effects show that banks **move together**. They don't prove that one causes the other, and they can't
  be used to predict.
- The **bounds test** uses prices instead of returns, to look for a long-run link.
""")

ui.next_step("views/ardl.py")
