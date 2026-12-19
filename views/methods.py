"""Methods: every model and measure the app uses, what it does, its formula in one line, and where to find it."""
import pandas as pd
import streamlit as st

import ui

with st.container(key="pagehead"):
    st.html('<div class="ph"><div class="ph-row"><span class="ph-kick">Reference · every method in one place</span></div>'
            '<h1 class="ph-title">The <em>methods</em></h1>'
            '<p class="ph-q">What each model does, its formula in one line, and the page that uses it.</p></div>')

# (family, method, what it does, formula in one line, pages)
METHODS = [
    ("Return and risk", "Yearly return", "The yearly growth rate that turns the starting price into today's (compound).",
     "(end value ÷ start value)^(252 ÷ trading days) − 1", "Screener, Compare, Bank profile"),
    ("Return and risk", "Yearly risk (volatility)", "How much the share swings in a normal year.",
     "σ(daily returns) × √252", "Screener, Compare, Portfolio"),
    ("Return and risk", "Sharpe ratio", "Return earned for each unit of risk, above the risk-free rate.",
     "average daily (return − risk-free) ÷ σ(daily returns) × √252", "Screener, Compare, Portfolio, Final Verdict"),
    ("Return and risk", "Beta", "How much a bank moves when Bank Nifty moves 1%.",
     "β = Cov(bank, Bank Nifty) ÷ Var(Bank Nifty)", "Screener, Compare, Bank profile"),
    ("Return and risk", "Worst fall (maximum drawdown)", "The biggest drop from a peak to a later low.",
     "min over t of (Pₜ ÷ max(P up to t) − 1)", "Compare, Final Verdict"),
    ("Risk today", "GARCH(1,1) and ARCH(1)", "Estimates how jumpy a share is today; rough days come in bunches.",
     "σ²ₜ = ω + α·ε²ₜ₋₁ + β·σ²ₜ₋₁ (ARCH drops the β term), Student-t errors", "Risk Forecast"),
    ("Risk today", "Value at Risk (VaR 95%) and CVaR", "A loss so big it should happen on only 1 day in 20, and the "
     "average loss on those days.", "VaR = 5th percentile of daily returns; CVaR = mean of returns ≤ VaR",
     "Risk Forecast, Portfolio"),
    ("Risk today", "Monte Carlo simulation", "Replays real past days in a random order to see many possible futures.",
     "2,000 paths of resampled daily returns; bands at the 5th to 95th percentiles", "Risk Forecast"),
    ("Moving together", "VAR (vector autoregression)", "Models all chosen banks together, so a shock to one spreads "
     "to the rest.", "yₜ = c + A₁yₜ₋₁ + … + Aₚyₜ₋ₚ + eₜ, with p chosen by AIC", "Shocks (VAR)"),
    ("Moving together", "Impulse response and variance decomposition", "Who else falls when one bank falls, and how "
     "much of each bank's surprise moves come from the others.", "Responses to a one-standard-deviation shock in eₜ",
     "Shocks (VAR)"),
    ("Moving together", "Granger causality", "Does one bank's yesterday help guess another bank's today?",
     "F-test that the lags of x add nothing to a model of y", "Shocks (VAR)"),
    ("Moving together", "Johansen test and VECM", "Finds prices that wander but stay tied, and how hard the tie pulls "
     "them back.", "Δyₜ = αβ′yₜ₋₁ + Σ ΓᵢΔyₜ₋ᵢ + eₜ", "Shocks (VAR)"),
    ("Moving together", "ARDL", "Explains a bank's move from its own past days and other banks' moves, short run "
     "and long run.", "yₜ = c + Σ φᵢyₜ₋ᵢ + Σ βⱼxₜ₋ⱼ + eₜ, lags by AIC or BIC", "ARDL"),
    ("Looking ahead", "Moving averages and exponential smoothing", "Follow the recent level of the price; Holt adds "
     "a trend and Holt-Winters a weekly pattern.", "ŷₜ₊₁ = α·yₜ + (1 − α)·ŷₜ", "Forecasting"),
    ("Looking ahead", "AR, MA, ARMA and ARIMA", "Look for patterns in daily changes; ARIMA works on the price after "
     "taking daily changes.", "ARMA(p,q): rₜ = c + Σ φᵢrₜ₋ᵢ + Σ θⱼeₜ₋ⱼ + eₜ; ARIMA(p,1,q) on log prices",
     "Forecasting"),
    ("Looking ahead", "Forecast errors (MAPE, RMSE) and direction", "How far off each model was on days it never saw, "
     "and how often it got up or down right.", "MAPE = mean |actual − forecast| ÷ actual", "Forecasting"),
    ("Looking ahead", "ADF and Ljung-Box tests", "Is the price a random walk? Do daily returns have a pattern?",
     "ADF: Δyₜ = α + γyₜ₋₁ + … ; random walk if γ = 0 can't be rejected", "Forecasting"),
    ("Machine learning", "Logistic regression, decision tree, random forest",
     "Learn from factors (recent returns, risk, volume, Bank Nifty) whether a share rises tomorrow.",
     "Logistic: P(rise) = 1 ÷ (1 + e^−(b₀ + b·x)); forest = majority vote of many trees", "Machine Learning"),
    ("Machine learning", "Permutation importance", "Which factors really helped on unseen days.",
     "Accuracy lost when one factor is shuffled", "Machine Learning"),
    ("Machine learning", "Credit scoring", "Would a bank lend to this person? The same three models on 1,000 real "
     "borrowers (German Credit data).", "AUC, and the cost when a bad loan costs 5 times a lost good one",
     "Credit Risk"),
    ("Investing", "Efficient frontier (Markowitz)", "The mixes of banks with the least risk for each level of return.",
     "minimise wᵀΣw subject to wᵀμ = target, Σw = 1, w ≥ 0", "Portfolio, Final Verdict"),
    ("Investing", "Most Sharpe and least-risk mixes", "The mix with the best return per unit of risk, and the calmest "
     "mix.", "maximise (wᵀμ − r_f) ÷ √(wᵀΣw)", "Portfolio, Invest Planner"),
    ("Investing", "21 trading rules and backtesting", "Fixed rules (moving averages, RSI, MACD, Bollinger Bands and "
     "more) buy and sell; backtesting tries them on past prices.", "Return of the rule after trading costs (0.1% a trade by default) vs. buy and hold",
     "Algo Trading, Bank profile"),
    ("Investing", "Monthly investing (SIP) vs all at once", "What a fixed monthly amount would have grown to, against "
     "putting it all in on day one.", "Value = Σ amount × (P_today ÷ P_on day bought)", "Calculator"),
    ("Banking health", "NPA, CASA, NIM, ROA, capital adequacy", "The numbers banks are judged on, from their own "
     "results.", "Gross NPA = bad loans ÷ all loans; CASA = (current + savings) ÷ all deposits",
     "Bank profile, Compare"),
]

table = pd.DataFrame(METHODS, columns=["Family", "Method", "What it does", "In one line", "Used on"])
families = list(dict.fromkeys(table["Family"]))
pick = st.pills("Show", ["All", *families], default="All", key="methods_family") or "All"
query = st.text_input("Find a method", placeholder="For example GARCH, Sharpe or ARIMA", key="methods_find")
shown = table if pick == "All" else table[table["Family"] == pick]
if query:
    q = query.lower()
    shown = shown[shown.apply(lambda r: q in " ".join(r).lower(), axis=1)]

from html import escape

rows = ""
for family in dict.fromkeys(shown["Family"]):
    part = shown[shown["Family"] == family]
    rows += f'<tr class="fam"><td colspan="4">{escape(family)}</td></tr>'
    for _, r in part.iterrows():
        rows += (f'<tr><td><b>{escape(r["Method"])}</b></td><td>{escape(r["What it does"])}</td>'
                 f'<td><code>{escape(r["In one line"])}</code></td><td>{escape(r["Used on"])}</td></tr>')
st.html(f"""<style>
.mtab{{width:100%;border-collapse:collapse;font-size:.9rem;line-height:1.45}}
.mtab th{{text-align:left;font-weight:500;color:{ui.MUTED};font-size:.75rem;letter-spacing:.08em;text-transform:uppercase;
  padding:8px 12px;border-bottom:1px solid rgba(255,255,255,.12)}}
.mtab td{{padding:10px 12px;border-bottom:1px solid rgba(255,255,255,.06);vertical-align:top;color:{ui.INK}}}
.mtab td:nth-child(2),.mtab td:nth-child(4){{color:{ui.MUTED}}}
.mtab td:first-child{{width:22%}}.mtab td:nth-child(3){{width:32%}}.mtab td:nth-child(4){{width:16%;font-size:.82rem}}
.mtab code{{font-size:.8rem;background:rgba(139,147,255,.1);color:#cfd3ff;padding:2px 6px;border-radius:6px;white-space:normal}}
.mtab tr.fam td{{padding:18px 12px 6px;color:{ui.LIME};font-size:.72rem;letter-spacing:.14em;text-transform:uppercase;border:none}}
@media (max-width: 720px){{.mtab thead{{display:none}}.mtab tr{{display:block;padding:10px 0;border-bottom:1px solid rgba(255,255,255,.08)}}
  .mtab tr.fam{{border:none;padding:0}}.mtab td{{display:block;width:auto !important;border:none;padding:3px 4px}}}}
</style><table class="mtab"><thead><tr><th>Method</th><th>What it does</th><th>In one line</th><th>Used on</th></tr></thead>
<tbody>{rows}</tbody></table>""")
st.caption(f"{len(shown)} of {len(table)} methods. Daily returns use prices adjusted for dividends and splits; "
           "252 is the number of trading days in a year.")
ui.download(table, "methods", "Download all methods")

with st.container(key="pagefoot"):
    st.caption("Sources: " + ui.sources())
    st.page_link("views/home.py", label="Home", icon=":material/home:")
