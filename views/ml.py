import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import predict
import ui

close, volume, _ = ui.prices()
years, rf = ui.settings()

ui.title("Machine Learning")
st.write("Three models study 11 factors, such as recent returns and volume, then estimate whether the share will rise or "
         "fall on the next trading day.")

a, b, c = st.columns(3)
bank = a.selectbox("Bank", list(close))
depth = b.slider("Tree depth", 2, 8, 4, help="Deeper trees learn more detail, but also more noise.")
trees = c.select_slider("Trees in the forest", [50, 100, 200, 300, 500], 300)
ui.explain("ml")
if years == 1:
    st.warning("One year is only about 250 days, so the test is small. Choose 5 years under Change setup for a fairer test.")


from slow import train  # shared, so the home page can start it early


market = ui.index_returns(done=True)
data, out = train(core.last_years(close, years), core.last_years(volume, years), bank, market, depth, trees)
results = out["results"]
best = max(results, key=lambda m: results[m]["Accuracy"])
edge = results[best]["Accuracy"] - out["baseline"]
st.subheader("Will the stock rise or fall?")
st.caption("Classification models: logistic regression, decision tree and random forest")
for col, name in zip(ui.grid(3, 3, 1), predict.MODELS):
    p = out["next"][name]
    with col.container(border=True, key=f"call-{predict.MODELS.index(name)}"):
        st.markdown(f"**{name}**")
        st.markdown(f"## {'▲' if p >= 0.5 else '▼'} {max(p, 1 - p):.0%} {'rise' if p >= 0.5 else 'fall'}")
        st.progress(p, text=f"Chance of a rise: {p:.0%}")
        st.caption(("Close to a coin flip. " if abs(p - 0.5) < 0.05 else "A lean, not a certainty. ")
                   + f"Right {ui.pct(results[name]['Accuracy'], 0)} of the time in tests.")
st.caption(f"For {bank} on the trading day after {close.index[-1]:%d %B %Y}. An estimate for learning, not a signal to buy or sell.")
st.info(f"Tested on **{out['test_days']} days** from {out['test_start']:%d %B %Y}. The best model, **{best}**, was right "
        f"**{ui.pct(results[best]['Accuracy'], 0)}** of the time. Always guessing the more common outcome was right "
        f"**{ui.pct(out['baseline'], 0)}** of the time"
        + (", so the models found **no real edge**." if edge < 0.02 else f", so the edge is **{edge * 100:.0f} points**."))

with st.container(border=True, key="honest"):
    st.markdown(f"**How accurate is this?** Every score below is on {out['test_days']} days the models never saw")
    k1, k2, k3 = st.columns(3)
    k1.metric("Best model", ui.pct(results[best]["Accuracy"], 0), best, delta_color="off")
    k2.metric("Always guess the common day", ui.pct(out["baseline"], 0), "the bar to beat", delta_color="off")
    k3.metric("A coin flip", "50%", "pure guessing", delta_color="off")
    st.caption("Calling tomorrow's direction right about half the time is normal: daily share moves are close to random. "
               "An edge of a few points can vanish once trading costs are paid (see 'Historical strategy performance').")

for col, name in zip(ui.grid(3, 3, 2), predict.MODELS):
    r = results[name]
    col.metric(name, ui.pct(r["Accuracy"], 0), f"{(r['Accuracy'] - out['baseline']) * 100:+.1f} points vs guessing",
               border=True, help="Share of test days where the model called the direction right.")

important, rules, money, detail = st.tabs(
    ["What factors influence the prediction?", "How does the model reach its decision?", "Historical strategy performance", "All the scores"])

with important:
    st.caption("Feature importance: longer bars had more influence on the prediction.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Random forest: importance of each factor**")
        forest = out["forest"]
        fig = go.Figure(go.Bar(x=forest.values, y=forest.index, orientation="h", marker_color=ui.ACCENT,
                               marker_cornerradius=4, text=[ui.pct(v) for v in forest], textposition="outside",
                               cliponaxis=False, hovertemplate="%{y}: %{x:.1%}<extra></extra>"))
        ui.style(fig, 420, legend=False)
        fig.update_xaxes(tickformat=".0%", range=[0, forest.max() * 1.3])
        fig.update_layout(hovermode="closest")
        ui.show(fig)
        st.caption("How much each factor helped the trees split the days into rises and falls. Adds up to 100%.")
    with right:
        st.markdown("**Check on unseen days: accuracy lost when a factor is shuffled**")
        shuffle = out["shuffle"]["Random forest"].sort_values()
        fig = go.Figure(go.Bar(x=shuffle.values, y=shuffle.index, orientation="h", marker_cornerradius=4,
                               marker_color=[ui.GREEN if v > 0 else ui.PALE for v in shuffle],
                               text=[f"{v * 100:+.1f}" for v in shuffle], textposition="outside", cliponaxis=False,
                               hovertemplate="%{y}: %{x:+.2%}<extra></extra>"))
        ui.style(fig, 420, legend=False)
        span = max(abs(shuffle).max() * 1.4, 0.005)
        fig.update_xaxes(tickformat=".1%", range=[min(shuffle.min() * 1.4, 0), span], zeroline=True,
                         zerolinecolor="#3a4170")
        fig.update_layout(hovermode="closest")
        ui.show(fig)
        st.caption("Points of accuracy lost on test days when that factor is scrambled. Green factors really helped. "
                   "Grey ones did nothing, or helped only by luck in training.")
    top, real = forest.index[-1], shuffle.index[-1]
    st.write(f"The forest leaned most on **{top}**. On unseen days, the factor that mattered most was **{real}**"
             + (", so they agree." if top == real else ". When they disagree, trust the test on unseen days."))

with rules:
    ui.explain("tree", read="Follow a path from the top. Class 1 means a rise tomorrow, class 0 a fall.")
    st.write("The first three questions the decision tree asks:")
    st.code(out["rules"], language=None)
    both = pd.DataFrame({"Decision tree": out["tree"], "Random forest": out["forest"]}).sort_values("Random forest",
                                                                                                    ascending=False) * 100
    both["Logistic regression (effect)"] = out["logistic"]
    st.dataframe(both, width="stretch", column_config={
        **ui.percent_columns(["Decision tree", "Random forest"]),
        "Logistic regression (effect)": st.column_config.NumberColumn(
            format="%+.3f", help="Change in the log-odds of a rise for a one-standard-deviation increase in the factor.")})

with money:
    cost = 0.001
    calls = results[best]["calls"]
    tomorrow = out["tomorrow"]
    held = calls.astype(float)
    strategy = tomorrow * held - cost * held.diff().abs().fillna(held.iloc[0])
    fig = go.Figure()
    ui.line(fig, (1 + strategy).cumprod() * 100, f"Buy only when {best} says 'rise'", ui.ACCENT, fmt=":,.0f")
    ui.line(fig, (1 + tomorrow).cumprod() * 100, "Simply hold", ui.GREY, fmt=":,.0f")
    ui.show(ui.style(fig, 360, y="Value of ₹100"))
    algo, hold = core.performance(strategy, rf), core.performance(tomorrow, rf)
    better = algo["Total return"] > hold["Total return"]
    (st.success if better else st.warning)(
        f"On the test days, ₹100 became **₹{100 * (1 + algo['Total return']):,.0f}** following the model and "
        f"**₹{100 * (1 + hold['Total return']):,.0f}** by simply holding {bank}. "
        + ("The model did better." if better else "Holding did better."))
    st.caption("The model's call for each day is made with that evening's information, so it never sees the future. "
               "Each switch between holding and cash costs 0.1%.")

with detail:
    ui.explain("auc", read="Accuracy: compare it with 'always guess the common day'. AUC: 0.5 is a coin toss, 1 is perfect. "
                           "<b>Up calls right</b>: when the model said 'rise', how often it did. <b>Days called up</b>: how often it said 'rise'.")
    scores = pd.DataFrame({n: {k: v for k, v in r.items() if k not in ("calls", "chance")}
                           for n, r in results.items()}).T
    for k in ("Accuracy", "Up calls right", "Days called up"):
        scores[k] *= 100
    st.dataframe(scores, width="stretch", column_config={
        **ui.percent_columns(["Accuracy", "Up calls right", "Days called up"]),
        "AUC": st.column_config.NumberColumn(format="%.2f", help="0.5 is a coin toss, 1 is perfect.")})
    st.caption(f"The share rose on {ui.pct(out['up_share'], 0)} of test days. Trained on {out['train_days']} earlier days.")

with st.expander("How this works"):
    st.markdown("""
- **The question:** will the share close higher tomorrow than today? Yes = 1, no = 0.
- **The 11 factors** are known at the end of each day: recent returns, RSI, MACD, distance from the 20-day average,
  recent risk, trading volume, and what Bank Nifty and the other chosen banks did today.
- **Logistic regression** fits a straight-line formula for the chance of a rise. **A decision tree** asks yes/no
  questions. **A random forest** averages hundreds of trees, each grown on a random sample of days and factors.
- Models learn from the **first 70% of days** and are tested on the **last 30%**, in time order, so they never
  learn from the future.
- **Importance** in a random forest measures how much each factor helped split the days during training.
  **Shuffle importance** checks the same thing on the unseen test days, which is more honest.
- Share prices are close to random from day to day, so accuracy near 50% is normal. That is a finding, not a failure.
""")

ui.next_step("views/ml.py")
