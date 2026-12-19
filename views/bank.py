"""Bank profile: search any listed Indian bank and see everything about it on one page."""
import numpy as np
import pandas as pd
import plotly.graph_objects as go
import streamlit as st

import core
import extras
import trading
import ui

raw, live = ui.market()
names = core.available(raw)
figures, history, figures_live = ui.company_figures()
_, rf = ui.settings()
kind_of = ui.group_of()
ticker = {b: core.BANKS[b].replace(".NS", "") for b in names}

# ---------------------------------------------------------------- which bank
start = st.session_state.get("profile_pick")
if start not in names:
    picked = ui.chosen()
    st.session_state["profile_pick"] = picked[0] if picked else ("HDFC Bank" if "HDFC Bank" in names else names[0])
bank = st.session_state["profile_pick"]  # chosen in the search box in the top bar, or on the home page

price = raw["Close"][bank].dropna()
daily = price.pct_change().dropna()
index = raw["Close"][core.INDEX].reindex(price.index).ffill()
kind = kind_of.get(bank, "Private")
row = figures.loc[bank] if bank in figures.index else pd.Series(dtype=float)
peers = figures[figures.index.map(lambda b: kind_of.get(b) == kind)] if len(figures) else figures


def fig_of(col):
    value = row.get(col, np.nan)
    return None if pd.isna(value) else float(value)


# ---------------------------------------------------------------- header
change = price.iloc[-1] / price.iloc[-2] - 1
high, low = fig_of("52-week high"), fig_of("52-week low")
year = price[price.index > price.index[-1] - pd.DateOffset(years=1)]
high, low = high or float(year.max()), low or float(year.min())
where = 0 if high == low else (price.iloc[-1] - low) / (high - low)
cap = fig_of("Market cap (₹ cr)")
# Results and dividend dates from Yahoo Finance's calendar (skipped in offline mode)
dates = {} if st.session_state.get("offline") else ui.coming_up(core.BANKS[bank])
*head, last = bank.split()
with st.container(key="pagehead"):
    st.html(f"""<div class="ph"><div class="ph-row"><span class="ph-kick">Bank profile · {kind} bank · NSE: {ticker[bank]}</span></div>
<h1 class="ph-title">{" ".join(head)} <em>{last}</em></h1>
<div class="pf-price"><b>₹{price.iloc[-1]:,.2f}</b><span class="{'up' if change >= 0 else 'down'}">{change:+.2%} today</span>
<span class="m">on {price.index[-1]:%d %b %Y}</span></div>
<div class="pf-range"><span>52-week low ₹{low:,.0f}</span><div class="bar"><i style="left:{where * 100:.0f}%"></i></div><span>high ₹{high:,.0f}</span></div>
<div class="pf-facts">{f'<span><b>₹{cap:,.0f} cr</b> market value</span>' if cap else ''}
<span><b>{price.index[0]:%b %Y}</b> prices since</span><span><b>{len(names)}</b> banks to compare with</span>
{"".join(f'<span><b>{v}</b> {k.lower()}</span>' for k, v in dates.items())}</div></div>""")
    move = st.container(horizontal=True, gap="small", key="profilemoves")
    mine = ui.chosen()
    if bank in mine:
        move.button("In your banks", icon=":material/check:", disabled=True)
    else:
        def add(b=bank):
            st.session_state["banks"] = [*ui.chosen(), b][-ui.MOST:]
        move.button("Add to my banks", icon=":material/add:", type="primary", on_click=add,
                    help="Adds this bank to the banks every analysis page uses.")
    if move.button("Compare it with other banks", icon=":material/compare_arrows:"):
        st.session_state["compare_first"] = bank
        st.switch_page("views/compare.py")

# ---------------------------------------------------------------- 1. price and returns
st.subheader("Price and returns")
span = st.segmented_control("Period", ["1M", "6M", "1Y", "3Y", "5Y", "All"], default="1Y", key="profile_span") or "1Y"
months = {"1M": 1, "6M": 6, "1Y": 12, "3Y": 36, "5Y": 60}.get(span)
shown = price if months is None else price[price.index > price.index[-1] - pd.DateOffset(months=months)]
nifty = index.loc[shown.index]
fig = go.Figure()
ui.line(fig, shown, bank, ui.PALETTE[0], fmt=":,.2f")
ui.line(fig, nifty / nifty.iloc[0] * shown.iloc[0], "Bank Nifty (same start)", "#8a90b8", 1.4, ":,.2f")
flags = ui.flag_events(fig, [bank], shown.index[0], shown.index[-1])
ui.style(fig, 380, y="Price (₹)")
ui.show(fig)
# Measured from the last close before the period, the same way as the return boxes below
before = price[price.index <= price.index[-1] - pd.DateOffset(months=months)] if months else price.iloc[:0]
anchor = before.index[-1] if len(before) else shown.index[0]
mine_move = price.iloc[-1] / price.loc[anchor] - 1
sector_move = index.iloc[-1] / index.loc[:anchor].iloc[-1] - 1
span_words = {"1M": "the past month", "6M": "the past 6 months", "1Y": "the past year", "3Y": "the past 3 years",
              "5Y": "the past 5 years"}.get(span, f"since {shown.index[0]:%B %Y}")
gap = (mine_move - sector_move) * 100
ui.takeaway(f"Over {span_words}, {bank} {'rose' if mine_move >= 0 else 'fell'} {ui.pct(abs(mine_move))} while Bank Nifty "
            f"{'rose' if sector_move >= 0 else 'fell'} {ui.pct(abs(sector_move))}: "
            + (f"{abs(gap):.0f} points {'ahead of' if gap > 0 else 'behind'} the sector." if abs(gap) >= 1 else "about level with the sector."))
ui.events_note(flags)
if bank == "YES Bank":
    st.page_link("views/story.py", label="Read YES Bank's story, from 2005 to today", icon=":material/auto_stories:")


def back(months):
    then = price[price.index <= price.index[-1] - pd.DateOffset(months=months)]
    return None if then.empty else price.iloc[-1] / then.iloc[-1] - 1


def yearly(years):
    total = back(12 * years)
    return None if total is None else (1 + total) ** (1 / years) - 1


returns = [("1 month", back(1)), ("6 months", back(6)), ("1 year", back(12)),
           ("3 years, a year", yearly(3)), ("5 years, a year", yearly(5))]
for col, (label, value) in zip(ui.grid(5, 5, 2), returns):
    col.metric(label, "–" if value is None else ui.pct(value), border=True)
st.caption("3 and 5 years show the average yearly return. Prices are adjusted for dividends and splits.")

# ---------------------------------------------------------------- 2. risk
st.subheader("How risky is it?")


@st.cache_data(show_spinner="Measuring today's risk...", max_entries=50)
def risk_now(bank, stamp):
    r = ui.market()[0]["Close"][bank].dropna().pct_change().dropna()
    try:
        return float(extras.garch(core.last_years(r, 5))["history"].iloc[-1])
    except Exception:
        return float(r.tail(20).std() * np.sqrt(core.DAYS))


one = core.performance(core.last_years(daily, 1), rf)
five = core.performance(core.last_years(daily, 5), rf)
market_daily = index.pct_change().dropna()
b = extras.beta(core.last_years(daily, 1), market_daily.reindex(core.last_years(daily, 1).index))
bad_day = float(np.percentile(core.last_years(daily, 1), 5))
today = risk_now(bank, str(price.index[-1]))
for col, (label, value, note) in zip(ui.grid(4, 4, 2), [
        ("Risk today (GARCH)", ui.pct(today, 0), f"{'above' if today > one['Yearly risk'] else 'below'} its 1-year {ui.pct(one['Yearly risk'], 0)}"),
        ("Beta to Bank Nifty", f"{b:.2f}", "swings more than the market" if b > 1 else "swings less than the market"),
        ("Loss on a bad day (VaR 95%)", ui.rupees(-bad_day * 100000), "on ₹1 lakh, 1 day in 20"),
        ("Worst fall, 5 years", ui.pct(five["Worst fall"], 0), "from a peak to the bottom")]):
    col.metric(label, value, note, delta_color="off", border=True)
ui.explain("garch", read="Risk is yearly: 30% means a normal year could end roughly 30% above or below the average.")

# ---------------------------------------------------------------- 3. business and valuation
st.subheader("The business, and what you pay for it")
if row.empty or row.isna().all():
    st.info("Company figures for this bank are not available from Yahoo Finance right now.")
else:
    items = [("P/B", "×", "lower is cheaper"), ("P/E", "×", "lower is cheaper"), ("ROE", "%", "higher is better"),
             ("ROA", "%", "higher is better"), ("NIM", "%", "higher is better"),
             ("Cost to income", "%", "lower is better"), ("Loan growth", "%", "higher is faster"),
             ("Profit growth", "%", "higher is faster"), ("Dividend yield", "%", "higher pays more")]
    lines = []
    for item, unit, sense in items:
        value = fig_of(item)
        if value is None:
            continue
        middle = peers[item].median()
        rank = int(figures[item].rank(ascending=not sense.startswith("higher")).get(bank, 0))
        count = int(figures[item].notna().sum())
        show = (lambda v: f"{v:.2f}×") if unit == "×" else (lambda v: f"{v * 100:.1f}%")
        lines.append({"Measure": f"{item} (YoY)" if "growth" in item else item, bank: show(value), f"Median of {kind.lower()} banks": show(middle),
                      "Rank of all banks": f"{rank} of {count}", "Read it as": sense})
    table = pd.DataFrame(lines).set_index("Measure")
    st.dataframe(table, width="stretch")
    target = fig_of("Analyst target")
    if target:
        st.caption(f"Analysts tracked by Yahoo Finance expect ₹{target:,.0f} on average, "
                   f"{target / price.iloc[-1] - 1:+.0%} from today. Their view, not ours.")
    ui.explain("pb_roe", read="Rank 1 is the best of all listed banks on that measure (cheapest, most "
                              "profitable or fastest growing).")
    accounts = history.get(bank, {})
    if accounts:
        item = st.segmented_control("Yearly accounts", ["Net interest income", "Profit", "Loans"],
                                    default="Profit", key="profile_item") or "Profit"
        series = pd.Series(accounts.get(item, {}), dtype=float)
        if len(series):
            fig = go.Figure(go.Bar(x=series.index, y=series.values, marker_color=ui.PALETTE[0], marker_cornerradius=4,
                                   hovertemplate=f"{item}: ₹%{{y:,.0f}} cr<extra></extra>"))
            ui.show(ui.style(fig, 280, y=f"{item} (₹ crore)", legend=False))

if not ui.health_table([bank], "Banking health, from its own results"):
    st.caption(f"Bad loans (NPA), CASA, capital adequacy and margins from the banks' own results are included for "
               f"{', '.join(ui.GROUP)}. Yahoo Finance does not carry them for other banks.")

# ---------------------------------------------------------------- 4. what the trading rules say
st.subheader("What 21 trading rules say today")


@st.cache_data(show_spinner="Asking every trading rule...", max_entries=50)
def rules_now(bank, stamp, rf):
    r = ui.market()[0]
    close, vol = r["Close"][bank].dropna(), r["Volume"][bank]
    high, low = r["High"][bank].reindex(close.index), r["Low"][bank].reindex(close.index)
    out = []
    for rule, (family, _) in trading.RULES.items():
        data, algo, hold = core.backtest(close, vol.reindex(close.index).fillna(0), 1, rule, rf, False, 0.001,
                                         False, high, low)
        out.append({"Rule": rule, "Kind": family, "Signal now": "Buy" if data["Position"].iloc[-1] == 1 else "Sell",
                    "Rule, last year": algo["Total return"] * 100, "Holding, last year": hold["Total return"] * 100})
    return pd.DataFrame(out)


signals = rules_now(bank, str(price.index[-1]), rf)
buys = int((signals["Signal now"] == "Buy").sum())
left, right = st.columns([1, 2], vertical_alignment="center")
left.metric("Rules saying Buy", f"{buys} of {len(signals)}",
            "mostly up-beat" if buys > len(signals) * 0.6 else "mostly cautious" if buys < len(signals) * 0.4 else "split",
            delta_color="off", border=True)
by_kind = signals.groupby("Kind", sort=False)["Signal now"].apply(lambda s: f"{(s == 'Buy').sum()} of {len(s)} say Buy")
right.markdown("\n".join(f"- **{k}** rules: {v}" for k, v in by_kind.items()))
with st.expander("See every rule"):
    st.dataframe(signals, width="stretch", hide_index=True,
                 column_config=ui.percent_columns(["Rule, last year", "Holding, last year"]))
ui.explain("algo", read="Signals are the rules' mechanical view of recent prices, not advice. Over the last year, "
                        f"{int((signals['Rule, last year'] > signals['Holding, last year']).sum())} of 21 rules "
                        "beat simply holding this bank.")

# ---------------------------------------------------------------- 5. in short
st.subheader("Summary")
good = int(one["Yearly return"] > rf) + int(five["Yearly return"] > rf)
rating = ["Weak", "Mixed", "Strong"][good]
points = [
    f"**Return:** {ui.pct(returns[2][1]) if returns[2][1] is not None else '–'} over the last year"
    + (f" and {ui.pct(returns[4][1])} a year over 5 years" if returns[4][1] is not None else "")
    + f", against {rf * 100:.2f}% risk-free. Rating: **{rating}** (same rule as the home page).",
    f"**Risk:** it swings {'more' if b > 1 else 'less'} than Bank Nifty (beta {b:.2f}), and its worst fall in 5 "
    f"years was {ui.pct(five['Worst fall'], 0)}.",
    f"**Price:** {where:.0%} of the way from its 52-week low to its high.",
]
roe, pb = fig_of("ROE"), fig_of("P/B")
if roe is not None and pb is not None and len(peers):
    points.append(f"**Value:** ROE {roe:.1%} against {peers['ROE'].median():.1%} for the median {kind.lower()} bank, "
                  f"at {pb:.2f}× book against {peers['P/B'].median():.2f}×.")
points.append(f"**Trading rules:** {buys} of 21 say Buy today.")
st.markdown("\n".join(f"- {p}" for p in points))
st.caption("A summary of past numbers for learning, not investment advice.")

with st.container(key="pagefoot"):
    st.html('<div class="pf"><span class="ph-kick">Go deeper</span><h3>Study it with other banks</h3>'
            '<p>Add it to your banks, then follow the five steps: risk, shocks, forecasts, portfolios and a verdict.</p></div>')
    st.caption("Sources: " + ui.sources("Company figures from [Yahoo Finance](https://finance.yahoo.com/)"))
    foot = st.container(horizontal=True, gap="small")
    with foot.container(key="fnext2", width="content"):
        st.page_link("views/screener.py", label="Start step 1: Bank Screener", icon=":material/arrow_forward:",
                     icon_position="right")
    with foot.container(key="fhome", width="content"):
        st.page_link("views/home.py", label="Home", icon=":material/home:")
