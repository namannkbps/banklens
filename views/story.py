"""YES Bank's story: our group's assigned bank, from listing to today. The chart draws itself as you scroll."""
from pathlib import Path

import pandas as pd
import streamlit as st

import ui

weekly, live = ui.yes_history()
weekly = weekly.dropna()


def at(day):
    """The weekly close on or just after a date."""
    after = weekly[weekly.index >= pd.Timestamp(day)]
    return float(after.iloc[0]) if len(after) else float(weekly.iloc[-1])


peak_day, peak = weekly.idxmax(), float(weekly.max())
covid = weekly["2020"]
low_day, low = covid.idxmin(), float(covid.min())
now_day, now = weekly.index[-1], float(weekly.iloc[-1])
WIKI = "https://en.wikipedia.org/wiki/Yes_Bank"

chapters = [
    ("2005-07-15", "2005", "A new bank lists",
     "YES Bank, started in 2004 by Rana Kapoor and Ashok Kapur, lists on the stock market. It grows fast by lending to companies.",
     WIKI),
    (f"{peak_day:%Y-%m-%d}", f"{peak_day:%b %Y}", "The peak",
     f"Years of fast loan growth take the share to its highest weekly close: ₹{peak:,.0f} (prices adjusted for splits). "
     "Investors rate it among India's leading private banks.", WIKI),
    ("2018-09-21", "Sep 2018", "The RBI says no",
     "The RBI cuts founder Rana Kapoor's term short, to January 2019, citing governance concerns. "
     "The share closes 29% lower that day, and was down 34% at its worst.",
     "https://www.business-standard.com/article/markets/yes-bank-tumbles-over-20-on-rbi-s-denial-to-rana-kapoor-s-tenure-extension-118092100131_1.html"),
    ("2020-03-06", "Mar 2020", "The RBI takes over",
     "Bad loans pile up and new capital never arrives. On 5 March the RBI puts the bank under a moratorium, "
     "limits withdrawals to ₹50,000, and the share falls 56% the next day.", WIKI),
    ("2020-03-13", "Mar 2020", "The rescue",
     "A rescue led by SBI is notified on 13 March. The next day ₹8,415 crore of AT-1 bonds are written off to zero, "
     "a loss for the people who held them.",
     "https://www.barandbench.com/news/litigation/yes-bank-crisis-bombay-high-court-quashes-rbi-appointed-administrator-order-writing-down-8000-crore-bonds"),
    (f"{low_day:%Y-%m-%d}", "Jul 2020", "₹15,000 crore at ₹12 a share",
     f"To rebuild its capital the bank sells new shares at ₹12 to ₹13. Soon after, the share hits its lowest weekly close: ₹{low:,.2f}.",
     "https://www.business-standard.com/article/finance/yes-bank-floor-price-at-rs-12-share-for-fpo-minimum-bid-lot-1-000-shares-120071000558_1.html"),
    ("2023-01-20", "Jan 2023", "Bondholders win in court",
     "The Bombay High Court rules that writing off the AT-1 bonds was invalid. The bank appeals to the Supreme Court.",
     "https://www.barandbench.com/news/litigation/yes-bank-crisis-bombay-high-court-quashes-rbi-appointed-administrator-order-writing-down-8000-crore-bonds"),
    ("2025-09-18", "Sep 2025", "A new largest shareholder",
     "Japan's SMBC completes buying 20% of the bank, mostly from SBI, and puts two directors on the board.",
     "https://www.business-standard.com/industry/banking/smbc-becomes-largest-shareholder-of-yes-bank-125091800972_1.html"),
    ("2026-10-15", "Oct 2026", "The Supreme Court decides",
     "The Supreme Court upholds the 2023 ruling: the AT-1 write-off was invalid. The bank's own estimate of the cost "
     "turns its September quarter into a loss of about ₹5,217 crore.",
     "https://www.barandbench.com/news/litigation/supreme-court-upholds-quashing-of-yes-banks-8415-crore-at1-bond-write-off"),
    (f"{now_day:%Y-%m-%d}", "Today", "Where it stands",
     f"₹{now:,.2f} a share. ₹100 put in at the 2018 peak is worth ₹{100 * now / peak:,.0f} today; "
     f"₹100 put in at the 2020 low is worth ₹{100 * now / low:,.0f}.", "https://finance.yahoo.com/quote/YESBANK.NS/"),
]

with st.container(key="pagehead"):
    st.html('<div class="ph"><div class="ph-row"><span class="ph-kick">Our group\'s bank · a story in ten moments</span></div>'
            '<h1 class="ph-title">The YES Bank <em>story</em></h1>'
            '<p class="ph-q">From one of India\'s most valued private banks to a rescue, and what came after. '
            'Scroll, and the chart follows.</p></div>')

points = [[d.strftime("%Y-%m-%d"), round(float(v), 2)] for d, v in weekly.items()]
data = {"p": points, "c": [{"d": d, "k": k, "t": t, "x": x, "s": s} for d, k, t, x, s in chapters]}

HERE = Path(__file__).resolve().parent.parent / "web"


@st.cache_resource(show_spinner=False)
def _chart(stamp):
    return st.components.v2.component("banklens_story", css=(HERE / "story.css").read_text(encoding="utf-8"),
                                      js=(HERE / "story.js").read_text(encoding="utf-8"), isolate_styles=False)


data["css"] = (HERE / "story.css").read_text(encoding="utf-8")
_chart(tuple((HERE / f).stat().st_mtime for f in ("story.css", "story.js")))(key="yes_story", data=data)

st.subheader("What the story teaches")
lessons = [
    ("Fast growth can hide risk", "Loans grew very fast for years. Many went to companies that later could not repay."),
    ("Who runs the bank matters", "The share fell 29% in a day when the RBI questioned how the bank was run, long before the rescue."),
    ("A share can fall 95% and stay low", f"From ₹{peak:,.0f} to ₹{low:,.2f}. Six years after the rescue it is still about ₹{now:,.0f}."),
    ("Bonds can lose too", "AT-1 bonds were written off in the rescue. Their holders spent six years in court to win them back."),
]
for col, (head, text) in zip(ui.grid(4, 4, 1), lessons):
    with col.container(border=True, height="stretch"):
        st.markdown(f"**{head}**")
        st.caption(text)
st.caption("A class project's reading of public events, not investment advice. Each moment links to its source.")

left, right = st.columns(2)
if left.button("Open YES Bank's profile", icon=":material/search:", type="primary", width="stretch"):
    st.session_state["profile_pick"] = "YES Bank"
    st.switch_page("views/bank.py")
if right.button("Compare it with our group's other banks", icon=":material/compare_arrows:", width="stretch"):
    st.session_state["banks"] = [b for b in ui.GROUP]
    st.switch_page("views/compare.py")

with st.container(key="pagefoot"):
    st.caption(("Prices live from " if live else "Saved prices from ") + "[Yahoo Finance](https://finance.yahoo.com/quote/YESBANK.NS/), "
               f"weekly closes from July 2005 to {now_day:%d %B %Y}, adjusted for splits.")
    st.page_link("views/home.py", label="Home", icon=":material/home:")
