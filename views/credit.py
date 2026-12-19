import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import credit
import ui

ui.title("Credit Risk", tag="German Credit", source="Borrowers from the [UCI Machine Learning Repository](https://archive.ics.uci.edu/dataset/144/statlog+german+credit+data)")
st.write("Three models learn from past borrowers who repaid or defaulted, then judge new ones. This page is for the lender's "
         "side of banking.")
st.caption("Studying a bank as an investor? Its bad loans (NPA) and capital strength are on its Bank profile and on Compare Banks.")
# ---------------------------------------------------------------- the data
a, b = st.columns([3, 2], vertical_alignment="bottom")
source = a.segmented_control("Data", ["Public UCI copy", "Upload your class file"], default="Public UCI copy",
                             help="The UCI copy is the original German Credit data. If your class shared its own "
                                  "version, upload it and every result below uses it.") or "Public UCI copy"


@st.cache_data(show_spinner=False)
def read(file_bytes, name):
    from io import BytesIO
    if name.lower().endswith((".xlsx", ".xls")):
        return pd.read_excel(BytesIO(file_bytes), keep_default_na=False, na_values=credit.NA)
    return pd.read_csv(BytesIO(file_bytes), sep=None, engine="python", keep_default_na=False, na_values=credit.NA)


def guess_bad(values):
    words = [v for v in values if any(w in str(v).lower() for w in ("bad", "default", "risky", "yes"))]
    if words:
        return words[0]
    as_text = {str(v) for v in values}
    return "2" if as_text == {"1", "2"} else "1" if as_text == {"0", "1"} else str(values[-1])


@st.cache_data(ttl=24 * 3600, show_spinner="Getting the German Credit data from UCI...")
def uci_data(offline):
    return (credit.load_saved(), False) if offline else credit.load()


data, uci_live = uci_data(bool(st.session_state.get("offline")))
target, bad = credit.TARGET, credit.BAD
if source == "Upload your class file":
    upload = st.file_uploader("Class file (CSV or Excel)", type=["csv", "xlsx", "xls"])
    if upload is None:
        st.info("Upload a file with one row per borrower and a column saying whether each one repaid or defaulted. "
                "Until then, the public UCI copy is used.")
    else:
        try:
            mine = read(upload.getvalue(), upload.name).dropna(axis=1, how="all")
            mine.columns = [str(c).strip() for c in mine.columns]
            mine = mine.loc[:, ~mine.columns.str.lower().str.startswith("unnamed")]  # a saved row number
            for c in mine:  # a blank answer is an answer too ("Unknown"); blank numbers drop the row
                if not pd.api.types.is_numeric_dtype(mine[c]):
                    mine[c] = mine[c].fillna("Unknown").astype(str)
            mine = mine.dropna().reset_index(drop=True)
        except Exception as error:
            mine = None
            st.error(f"Could not read that file: {error}")
        if mine is not None:
            hints = ("risk", "credit", "class", "default", "outcome", "target", "good", "bad", "response")
            two = [c for c in mine if mine[c].nunique() == 2]
            best = next((c for c in reversed(two) if any(h in c.lower() for h in hints)), two[-1] if two else None)
            x, y = st.columns(2)
            pick = x.selectbox("Column that says repaid or defaulted", two, index=two.index(best) if best else 0) \
                if two else None
            if pick is None or len(mine) < 50:
                st.error("The file needs at least 50 rows and a column with exactly two answers (such as good/bad).")
            else:
                values = sorted(mine[pick].astype(str).unique())
                bad = y.selectbox("Which answer means defaulted?", values, index=values.index(str(guess_bad(values))))
                mine[pick] = mine[pick].astype(str)
                data, target = mine, pick
                st.success(f"Using your file: {len(mine):,} borrowers and {mine.shape[1] - 1} facts.")

columns = [c for c in data if c != target]
defaulted = int((data[target].astype(str) == str(bad)).sum())
ui.explain("credit", what="How a bank guesses, from a loan application, how likely the borrower is to default. Here "
                          f"three models learn it from {len(data):,} past borrowers, {defaulted:,} of whom defaulted.")
with b.popover("Model settings", icon=":material/tune:", width="stretch"):
    held_out = st.slider("Borrowers kept aside for testing", 20, 40, 30, 5, format="%d%%",
                         help="The models never see these borrowers while learning. 30% is the usual class split.")
    depth = st.slider("Tree depth", 2, 8, 4, help="Deeper trees learn more detail, and more noise.")
    seed = st.number_input("Random seed", 0, 9999, 42, help="Changes which borrowers are kept aside. Same seed, "
                                                            "same split, so results can be repeated.")
    leave_out = st.multiselect("Leave these out of the model", columns, default=credit.sensitive(columns),
                               help="Sex and foreign-worker status are left out by default: lending on them is "
                                    "discrimination. Add them back to see what changes.")
features = [c for c in columns if c not in leave_out]
if len(features) < 2:
    st.warning("Keep at least two facts in the model.")
    st.stop()


@st.cache_data(show_spinner="Training the three models...")
def train(data, features, target, bad, share, depth, seed):
    return credit.train(data, list(features), target, bad, share / 100, depth, 300, seed)


out = train(data, tuple(features), target, bad, held_out, depth, seed)
y_test = out["y_test"]
scores = out["scores"]
best = max(scores, key=lambda m: scores[m]["AUC"])

for col, name in zip(ui.grid(3, 3, 1), credit.MODELS):
    col.metric(name, f"AUC {scores[name]['AUC']:.2f}", f"{ui.pct(scores[name]['Accuracy'], 0)} judged right",
               delta_color="off", delta_arrow="off", border=True,
               help="Tested on borrowers the model never saw. Accuracy uses a 50% cut-off.")
ui.explain("auc", read=f"Here {ui.pct(out['bad_share'], 0)} of borrowers defaulted, so approving everyone is "
                       f"{ui.pct(1 - out['bad_share'], 0)} 'right' and still costly. Best AUC: {best}.")

cut, matter, score, rules, fair, raw = st.tabs(["Set the approval limit", "What influences the decision?", "Score an applicant",
                                                "How the model decides", "Fairness check", "The data"])

# ---------------------------------------------------------------- cut-off and cost
with cut:
    ui.explain("cutoff")
    a, b = st.columns(2)
    model = a.selectbox("Model", credit.MODELS, index=credit.MODELS.index(best), key="credit_model")
    cutoff = b.slider("Approve if the chance of default is below", 5, 95, 17, 1, format="%d%%",
                      help="17% is about 1 in 6, the break-even point when a bad loan costs 5 times a lost good one.") / 100
    chance = out["chance"][model]
    approve = credit.decide(chance, cutoff)
    curve = credit.cost_curve(y_test, chance)
    everyone = credit.cost(y_test, np.ones_like(y_test, bool))
    total = credit.cost(y_test, approve)
    m = ui.grid(4, 4, 2)
    m[0].metric("Approved", f"{approve.sum()} of {len(approve)}", border=True)
    m[1].metric("Bad loans approved", int((approve & (y_test == 1)).sum()), border=True,
                help="Borrowers who defaulted but were approved. Each costs 5.")
    m[2].metric("Good ones rejected", int((~approve & (y_test == 0)).sum()), border=True,
                help="Borrowers who would have repaid but were rejected. Each costs 1.")
    m[3].metric("Cost of mistakes", f"{total:,}", f"{(total / everyone - 1) * 100:+.0f}% vs approving everyone",
                delta_color="inverse", border=True, help=f"Approving everyone would cost {everyone:,}.")
    left, right = st.columns(2)
    with left:
        st.markdown("**Cost at each cut-off**")
        fig = go.Figure()
        ui.line(fig, curve, "Cost of mistakes", ui.ACCENT, 2.4, ":,.0f")
        fig.add_vline(x=cutoff, line_color=ui.LIME, line_width=1.5, line_dash="dot")
        fig.add_hline(y=everyone, line_color=ui.GREY, line_width=1, annotation_text="Approve everyone",
                      annotation_position="bottom left")
        ui.style(fig, 300, x="Cut-off: chance of default", y="Cost", legend=False)
        fig.update_xaxes(tickformat=".0%")
        ui.show(fig)
        st.caption(f"Cheapest cut-off for {model}: **{curve.idxmin():.0%}**, with a cost of {curve.min():,}.")
    with right:
        st.markdown("**Who was approved, and how they turned out**")
        table = credit.confusion(y_test, approve)
        ui.show(ui.heat(table, table.astype(str).values, ui.SEQUENTIAL, 300, 0, int(table.values.max()),
                        hover="%{y}, %{x}: %{text}<extra></extra>"))
        st.caption("Top left and bottom right are right calls. Bottom left is the expensive mistake.")
    with st.expander("ROC curve: every cut-off at once"):
        fig = go.Figure()
        for i, name in enumerate(credit.MODELS):
            fpr, tpr = out["roc"][name]
            ui.line(fig, pd.Series(tpr, index=fpr), f"{name} (AUC {scores[name]['AUC']:.2f})", ui.PALETTE[i], 2, ":.2f")
        fig.add_trace(go.Scatter(x=[0, 1], y=[0, 1], mode="lines", name="Coin toss",
                                 line=dict(color=ui.GREY, dash="dot", width=1)))
        ui.show(ui.style(fig, 340, x="Good borrowers wrongly flagged", y="Defaulters caught", x_pct=True, y_pct=True))
        st.caption("The higher the curve, the better. AUC is the area under it.")

# ---------------------------------------------------------------- what matters
with matter:
    ui.explain("importance")
    model_m = st.selectbox("Model", credit.MODELS, index=credit.MODELS.index(best), key="credit_imp")
    imp = out["importance"][model_m]
    fig = go.Figure(go.Bar(x=imp.values, y=imp.index, orientation="h", marker_cornerradius=4,
                           marker_color=[ui.ACCENT if v > 0.005 else ui.PALE for v in imp],
                           text=[f"{v:+.3f}" for v in imp], textposition="outside", cliponaxis=False,
                           hovertemplate="%{y}: AUC drops by %{x:.3f}<extra></extra>"))
    ui.style(fig, 110 + 26 * len(imp), x="Drop in AUC when the fact is shuffled", legend=False)
    fig.update_xaxes(range=[min(imp.min() * 1.3, 0), max(imp.max() * 1.3, 0.01)])
    fig.update_layout(hovermode="closest")
    ui.show(fig)
    st.write(f"{model_m} relies most on **{imp.index[-1]}**, then **{imp.index[-2]}** and **{imp.index[-3]}**.")

# ---------------------------------------------------------------- score one applicant
with score:
    ui.explain("credit", what="Fill in a loan application. Each model gives the chance this person defaults, and the "
                              "cut-off from the first tab decides.", read="Start from a typical borrower and change "
                                                                           "one answer at a time to see what moves it.")
    numbers, categories = out["numbers"], out["categories"]
    with st.form("applicant"):
        answers = {}
        for col, name in zip(ui.grid(len(features), 3, 1), features):
            if name in numbers:
                column = data[name]
                if pd.api.types.is_integer_dtype(column):  # months, amounts, ages: whole numbers
                    answers[name] = col.number_input(name, int(column.min()), int(column.max()),
                                                     int(round(column.median())), step=1)
                else:
                    answers[name] = col.number_input(name, float(column.min()), float(column.max()),
                                                     float(column.median()))
            else:
                options = sorted(data[name].astype(str).unique())
                common = str(data[name].astype(str).mode()[0])
                answers[name] = col.selectbox(name, options, index=options.index(common))
        sent = st.form_submit_button("Score this applicant", icon=":material/how_to_reg:", type="primary")
    person = pd.DataFrame([answers])
    for name in categories:
        if pd.api.types.is_numeric_dtype(data[name]):
            person[name] = pd.to_numeric(person[name])
    results = {name: float(out["models"][name].predict_proba(person[features])[0, 1]) for name in credit.MODELS}
    for col, (name, p) in zip(ui.grid(3, 3, 1), results.items()):
        verdict = "Approve" if p < cutoff else "Reject"
        col.metric(name, f"{p * 100:.0f}% chance of default", verdict, delta_color="normal" if verdict == "Approve"
                   else "inverse", delta_arrow="off", border=True)
    p = results[model]
    st.write(f"With the {cutoff:.0%} cut-off, **{model}** would **{'approve' if p < cutoff else 'reject'}** this "
             f"applicant. The average borrower here has a {ui.pct(out['bad_share'], 0)} chance of default.")

# ---------------------------------------------------------------- the tree
with rules:
    ui.explain("tree")
    st.code(credit.tree_rules(out["models"]["Decision tree"], min(depth, 3)), language=None)
    st.caption("The first three levels of the decision tree. The full tree goes deeper (see Model settings). "
               "A tree only finds patterns in the data. It cannot say why they happen.")

# ---------------------------------------------------------------- fairness
with fair:
    ui.explain("fairness")
    groups = credit.sensitive(columns) or [c for c in categories if data[c].nunique() <= 6][:3]
    if not groups:
        st.write("No column in this file describes a group of people, so there is nothing to compare.")
    else:
        column = st.selectbox("Compare groups by", groups)
        approve_f = credit.decide(out["chance"][model], cutoff)
        table = credit.by_group(data, out["x_test"], y_test, approve_f, column)
        shown = table.copy()
        shown[["Defaulted", "Approved by the model"]] *= 100
        shown.index.name = column
        st.dataframe(shown, width="stretch", column_config={
            "Defaulted": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100,
                                                         help="Share of these test borrowers who really defaulted."),
            "Approved by the model": st.column_config.ProgressColumn(format="%.0f%%", min_value=0, max_value=100)})
        gap = table["Approved by the model"].max() - table["Approved by the model"].min()
        used = column in features
        st.write(f"Using **{model}** with a {cutoff:.0%} cut-off, approval rates differ by up to **{gap * 100:.0f} "
                 f"points** between groups. {column} is **{'used' if used else 'not used'}** by the model."
                 + ("" if used else " Any gap comes from other facts linked to it, or from real differences in "
                                    "defaults."))
        st.caption("Groups with few borrowers can show big gaps by chance.")

# ---------------------------------------------------------------- the data
with raw:
    counts = data[target].value_counts()
    st.write(f"**{len(data):,} borrowers**, {len(columns)} facts each. "
             + ", ".join(f"{k}: {v:,}" for k, v in counts.items()) + ".")
    st.dataframe(data, width="stretch", height=360)
    ui.download(data, "german_credit", "Download the data")
    if data is not None and target == credit.TARGET:
        st.caption(f"Source: {credit.SOURCE} The UCI file stores answers as codes such as A11; they are shown here "
                   "in words. Amounts are in Deutsche Mark (DM), from the 1970s. A 2019 review by U. Grömping found "
                   "some coding errors in this dataset, so treat it as a teaching example.")

with st.expander("How this works"):
    st.markdown(f"""
- **The question:** did the borrower default? Yes = 1, no = 0. {ui.pct(out['bad_share'], 0)} of borrowers did.
- **Split:** {held_out}% of borrowers are kept aside (stratified, so they have the same share of defaulters), seed {seed}.
  The models learn from the other {out['train_days']:,}.
- **Models:** logistic regression (numbers scaled, categories one-hot encoded), a decision tree of depth {depth}, and a
  random forest of 300 trees.
- **Cost of mistakes:** the UCI cost matrix. Approving a defaulter costs 5, rejecting a good borrower costs 1. The
  break-even chance of default is 1 / (1 + 5) ≈ 17%.
- **What matters** is permutation importance on the test borrowers, measured as the drop in AUC.
- **Left out:** {', '.join(leave_out) if leave_out else 'nothing'}.
""")

ui.next_step("views/credit.py")
