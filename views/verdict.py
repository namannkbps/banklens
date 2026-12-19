import plotly.graph_objects as go
import streamlit as st

import core
import ui

close, volume, _ = ui.prices(limit=ui.FOCUS)
_, rf = ui.settings()
banks = list(close)

ui.title("Final Verdict")
st.write("First, what the data shows. Then your own mix, based on three questions.")


@st.cache_data(show_spinner="Combining the results...")
def work(close, volume, rf):
    table = core.verdict(close, volume, rf)
    five = core.last_years(close.pct_change().dropna(), 5)
    past = {b: core.run_ardl(close, 5, b)["past_r2"] for b in close}
    wins = 0
    for bank in close:
        for years in (1, 5):
            _, algo, hold = core.backtest(close[bank], volume[bank], years, "SMA crossover", rf, short=False)
            wins += int(algo["Total return"] > hold["Total return"])
    return table, five, core.efficient_frontier(five, 0.6, 31), past, wins


table, five, frontier, past, wins = work(close, volume, rf)

st.subheader("What the data shows")
st.caption("Model-generated insights from the last 1 and 5 years of share prices. They describe the past and are not recommendations.")
best = table["5-year Sharpe"].astype(float).idxmax()
worst = table["Worst fall"].astype(float).idxmin()
calmest = table["Yearly risk"].astype(float).idxmin()
for col, label, bank, note in zip(
        ui.grid(3, 3, 1),
        ["Best reward for risk, 5 years", "Lowest risk, 5 years", "Biggest fall, 5 years"],
        [best, calmest, worst],
        [f"Sharpe ratio {table.loc[best, '5-year Sharpe']:.2f}",
         f"{ui.pct(table.loc[calmest, 'Yearly risk'], 0)} yearly risk",
         f"{ui.pct(table.loc[worst, 'Worst fall'], 0)} from its peak"]):
    with col.container(border=True):
        st.caption(label)
        st.markdown(f"#### {bank}")
        st.write(note)

# ---------------------------------------------------------------- banks
st.subheader("Bank ratings")
icon = {"Strong": "🟢 Strong", "Mixed": "🟡 Mixed", "Weak": "🔴 Weak"}
shown = table.copy()
shown["Verdict"] = shown["Verdict"].map(icon)
shown = shown.rename(columns={"1-year return": "Yearly return (1 yr)", "5-year return": "Yearly return (5 yrs)"})
percent = ["Yearly return (1 yr)", "Yearly return (5 yrs)", "Yearly risk", "Worst fall"]
sharpes = ["1-year Sharpe", "5-year Sharpe"]
for k in percent:
    shown[k] = shown[k].astype(float) * 100
for k in sharpes:
    shown[k] = shown[k].astype(float)
shown = shown[["Verdict", *percent[:2], *sharpes, *percent[2:], "Signal now"]]
st.dataframe(shown, width="stretch", column_config={
    **ui.percent_columns(percent), **{k: st.column_config.NumberColumn(format="%.2f") for k in sharpes}})
st.caption(f"**Strong**: earned more per year than the {rf * 100:.2f}% risk-free rate over both 1 and 5 years. "
           "**Mixed**: over only one of them. **Weak**: over neither. Yearly risk and worst fall are over 5 years. "
           "**Signal now** is from the SMA 12/26 rule.")

left, right = st.columns(2)
top = max(max(past.values()), 0)
with left.container(border=True, height="stretch"):
    st.markdown("**Trading signals**")
    st.write(f"The SMA 12/26 rule beat simply holding in **{wins} of {2 * len(banks)}** tests "
             f"({len(banks)} banks, 1 and 5 years, staying in cash on sell signals). " + ("Holding was usually better." if wins <= len(banks) else "The rule often helped."))
with right.container(border=True, height="stretch"):
    st.markdown("**Predictability**")
    st.write(f"Past prices say very little. The last 5 days explain **at most {ui.pct(top)}** of any bank's daily moves (ARDL model).")

# ---------------------------------------------------------------- quiz
st.subheader("Your sample mix")
st.caption("Based on your three answers and the past 5 years. An illustration to learn from, not personal investment advice.")
ui.explain("frontier")
QUESTIONS = {
    "When will you need this money?": ["Within 3 years", "In 3 to 5 years", "After 5 years"],
    "Your shares fall 20% in a month. You would...": ["Sell", "Wait", "Buy more"],
    "What matters most to you?": ["Not losing money", "A balance", "Growing it fast"],
}
answers = {q: col.radio(q, options, index=1) for col, (q, options) in zip(st.columns(3), QUESTIONS.items())}
score = sum(QUESTIONS[q].index(a) for q, a in answers.items())
kind = "Cautious" if score <= 1 else "Balanced" if score <= 4 else "Bold"
chosen = frontier.iloc[round(score / 6 * (len(frontier) - 1))]
weights = chosen[banks].to_numpy(dtype=float)
ret, risk, sharpe = core.portfolio_point(weights, five, rf)

left, right = st.columns([2, 3])
with left.container(border=True, height="stretch"):
    st.markdown(f"#### You are a {kind.lower()} investor")
    st.progress(score / 6, text=f"Risk level {score} of 6")
    for weight, bank in sorted(zip(weights, banks), reverse=True):
        if weight >= 0.005:
            st.markdown(f"- {bank}: **{weight * 100:.0f}%**")
    st.caption(f"Past 5 years: {ui.pct(ret, 0)} average yearly return, {ui.pct(risk, 0)} yearly risk. No bank gets more than 60%.")
    if answers["When will you need this money?"] == "Within 3 years":
        st.warning("Shares can fall sharply in a short time. Money you need soon may be safer in a deposit.")
with right:
    fig = go.Figure()
    fig.add_trace(go.Scatter(x=frontier["risk"], y=frontier["return"], mode="lines", name="Best mixes",
                             line=dict(color=ui.INK, width=2), hovertemplate="Risk %{x:.1%}, return %{y:.1%}<extra></extra>"))
    fig.add_trace(go.Scatter(x=[chosen["risk"]], y=[chosen["return"]], mode="markers+text", name="Your mix", text=["You"],
                             textposition="middle right", marker=dict(size=20, symbol="star", color=ui.RED),
                             hovertemplate="Risk %{x:.1%}, return %{y:.1%}<extra></extra>"))
    ui.style(fig, 340, x="Yearly risk", y="Average yearly return", x_pct=True, y_pct=True)
    fig.update_layout(hovermode="closest")
    ui.show(fig)

# ---------------------------------------------------------------- report
mix_rows = "".join(f"<tr><td>{b}</td><td>{w * 100:.0f}%</td></tr>" for w, b in sorted(zip(weights, banks), reverse=True) if w >= 0.005)
printed = shown.copy()
printed["Verdict"] = table["Verdict"]
for k in percent:
    printed[k] = printed[k].map("{:.1f}%".format)
for k in sharpes:
    printed[k] = printed[k].map("{:.2f}".format)
report = f"""<!DOCTYPE html><html lang="en"><head><meta charset="utf-8"><title>BankLens report</title><style>
body{{font-family:system-ui,'Segoe UI',sans-serif;color:#191919;max-width:860px;margin:40px auto;padding:0 20px;line-height:1.5}}
h1{{color:#0f2547;margin-bottom:0}}h2{{color:#1d4a8f;margin-top:32px}}table{{border-collapse:collapse;width:100%;font-size:14px}}
td,th{{border-bottom:1px solid #ddd;padding:8px;text-align:left}}small{{color:#666}}</style></head><body>
<h1>BankLens report</h1><p>Prices up to {close.index[-1]:%d %B %Y}</p>
<h2>Your mix: {kind} investor</h2><table><tr><th>Bank</th><th>Share of money</th></tr>{mix_rows}</table>
<p>Over the past 5 years this mix had an average yearly return of {ui.pct(ret)} and yearly risk of {ui.pct(risk)} (Sharpe ratio {sharpe:.2f}).</p>
<p>Your answers: {"; ".join(answers.values())}.</p>
<h2>Bank by bank</h2>{printed.to_html(border=0)}
<h2>What we found</h2><ul><li>{best} gave the best reward for its risk over 5 years.</li><li>{calmest} had the smallest swings.</li>
<li>{worst} had the biggest fall: {ui.pct(table.loc[worst, 'Worst fall'], 0)} from its peak.</li>
<li>The SMA 12/26 rule beat simply holding in {wins} of {2 * len(banks)} tests.</li>
<li>Past days explain at most {ui.pct(top)} of any bank's daily moves.</li></ul>
<p><small>Made by Group 6, NMIMS Bangalore, for a class project. Based on past share prices only. Not investment advice.</small></p>
</body></html>"""


def plain(text):
    """The PDF's built-in font has no rupee sign or curly symbols, so spell them out."""
    for x, y in {"₹": "Rs ", "–": "-", "—": "-", "×": "x", "·": "-", "’": "'", "“": '"', "”": '"', "≤": "<=", "≥": ">="}.items():
        text = str(text).replace(x, y)
    return text.encode("latin-1", "replace").decode("latin-1")


def pdf_report():
    """The same report as a PDF: an A4 page or two with the mix, the bank-by-bank table and the findings."""
    from fpdf import FPDF

    pdf = FPDF(format="A4")
    pdf.set_auto_page_break(True, 15)
    pdf.add_page()
    pdf.set_margins(15, 15, 15)
    navy, blue, grey = (15, 37, 71), (29, 74, 143), (110, 110, 110)

    def heading(text, size=13):
        pdf.ln(3)
        pdf.set_font("Helvetica", "B", size)
        pdf.set_text_color(*blue)
        pdf.cell(0, 8, plain(text), new_x="LMARGIN", new_y="NEXT")
        pdf.set_text_color(25, 25, 25)

    def para(text, size=10):
        pdf.set_font("Helvetica", "", size)
        pdf.multi_cell(0, 5.2, plain(text), new_x="LMARGIN", new_y="NEXT")

    def table(header, rows, widths):
        pdf.set_font("Helvetica", "B", 8)
        pdf.set_fill_color(232, 237, 247)
        for h, w in zip(header, widths):
            pdf.cell(w, 7, plain(h), border="B", fill=True)
        pdf.ln()
        pdf.set_font("Helvetica", "", 8)
        for row in rows:
            for v, w in zip(row, widths):
                pdf.cell(w, 6.5, plain(v), border="B")
            pdf.ln()

    pdf.set_font("Helvetica", "B", 22)
    pdf.set_text_color(*navy)
    pdf.cell(0, 12, "BankLens report", new_x="LMARGIN", new_y="NEXT")
    pdf.set_font("Helvetica", "", 10)
    pdf.set_text_color(*grey)
    pdf.cell(0, 6, plain(f"Prices up to {close.index[-1]:%d %B %Y} - Smarter calls on Indian bank stocks"),
             new_x="LMARGIN", new_y="NEXT")
    pdf.set_text_color(25, 25, 25)

    heading(f"Your mix: {kind} investor")
    table(["Bank", "Share of money"], [[b, f"{w * 100:.0f}%"] for w, b in sorted(zip(weights, banks), reverse=True)
                                       if w >= 0.005], [110, 40])
    pdf.ln(2)
    para(f"Over the past 5 years this mix had an average yearly return of {ui.pct(ret)} and yearly risk of "
         f"{ui.pct(risk)} (Sharpe ratio {sharpe:.2f}). No bank gets more than 60%.")
    para("Your answers: " + "; ".join(answers.values()) + ".")

    heading("Bank by bank")
    cols = ["Verdict", *percent[:2], *sharpes, *percent[2:], "Signal now"]
    short = {"Yearly return (1 yr)": "Return 1y", "Yearly return (5 yrs)": "Return 5y", "1-year Sharpe": "Sharpe 1y",
             "5-year Sharpe": "Sharpe 5y", "Yearly risk": "Risk", "Worst fall": "Worst fall", "Signal now": "Signal"}
    table(["Bank", *[short.get(c, c) for c in cols]], [[b, *[printed.loc[b, c] for c in cols]] for b in printed.index],
          [44, 16, 17, 17, 17, 17, 16, 18, 18])
    pdf.ln(2)
    para(f"Strong: earned more per year than the {rf * 100:.2f}% risk-free rate over both 1 and 5 years. Mixed: over "
         "only one of them. Weak: over neither. Signal now is from the SMA 12/26 rule.", 8.5)

    heading("What we found")
    for line in [f"{best} gave the best reward for its risk over 5 years.", f"{calmest} had the smallest swings.",
                 f"{worst} had the biggest fall: {ui.pct(table_data.loc[worst, 'Worst fall'], 0)} from its peak.",
                 f"The SMA 12/26 rule beat simply holding in {wins} of {2 * len(banks)} tests.",
                 f"Past days explain at most {ui.pct(top)} of any bank's daily moves."]:
        para("- " + line)

    pdf.ln(4)
    pdf.set_text_color(*grey)
    para("Made by Group 6, NMIMS Bangalore, for a class project (MBA, Financial Analytics). Based on past share prices "
         "from Yahoo Finance and the RBI's risk-free rate. Not investment advice.", 8)
    return bytes(pdf.output())


table_data = table
one, two = st.columns(2)
one.download_button("Download my report (PDF)", pdf_report(), "BankLens_report.pdf", "application/pdf", type="primary",
                    icon=":material/picture_as_pdf:", width="stretch")
two.download_button("Download as a web page", report, "BankLens_report.html", "text/html",
                    icon=":material/description:", width="stretch")
st.caption("The PDF is ready to attach or print. The web page opens in any browser.")

st.caption("Made for a class project, using past share prices only. It does not look at the banks' accounts, bad loans or "
           "news, and it is not investment advice.")

ui.next_step("views/verdict.py")
