# AXIOM

**Smarter calls on Indian bank stocks.** A Financial Analytics project by Group 6, NMIMS Bangalore, mentored by Dr. Neha Chhabra Roy.

**Live app:** [https://banklens-india.streamlit.app](https://banklens-india.streamlit.app)

AXIOM analyses every bank listed on the NSE, with live prices from Yahoo Finance: 41 banks, including private, government, small finance and payments banks. Pick any 2 to 20 of them by typing a name on Compare Banks, or use a quick pick such as "Government banks". Pages that draw one coloured line per bank show 6 at a time and let you choose which, because six colours is the most that stay easy to tell apart. The app starts with the four banks our group studied: YES Bank, Federal Bank, Kotak Mahindra Bank and IndusInd Bank.

The Welcome page is an interactive website, written in HTML, CSS and JavaScript in `web/` and fed with live numbers from Python:

- a 3D particle wave (WebGL) that follows the mouse and the scroll;
- a map of all 41 banks by risk and return, where clicking a dot adds the bank to your list;
- a live dashboard for your banks that tilts into view as you scroll;
- the five steps of the journey, each with a small live chart (return bars, a correlation grid, a price range, a mix you can change with sliders, rating cards);
- a race showing what your money would have become, against a fixed deposit.

It has two layouts with the same design:

- **Desktop:** a top menu, wide charts and cards four to a row.
- **Phone:** an app layout with a bottom tab bar, a floating "Analyse" button, swipeable cards and Back/Next on every page. The app picks the layout from the screen width (under 760 pixels is phone), with nothing to switch, and changes it if the window is resized. On a phone, "Add to Home Screen" installs it like an app.

## The journey

The pages follow the questions an investor would ask, in order: how good is this bank, do the banks move together, where could prices go, how should I invest, and what do I do now?

| Step | Page | What it does |
|---|---|---|
| Start | Welcome | The interactive website described above |
| 1 · Meet the banks | Bank Screener | All 41 banks with live company figures (market value, P/E, P/B, ROE, ROA, net interest margin, cost to income, loan and profit growth, dividend yield, 52-week range, analyst targets) and share measures (return, risk, Sharpe, worst fall, beta). The main filters (name, kind, market value, P/E, P/B, ROE, loan growth, ROA) stay in view on the left and the list updates at once; "Advanced filters" adds 26 ready-made screens in seven themes, or your own screen from any measures. Ticked banks become your banks and carry into Compare. A price-against-profitability map, rankings and four years of accounts |
| | Compare Banks | A search bar (type a name, a short form like SBI, or a ticker, then press Enter) adds banks; tap one to remove it. 2 to 20 banks side by side: a scoreboard with Bank Nifty as the benchmark row and its latest value below, growth of ₹100, correlation, and annual and monthly performance. Starts with the banks ticked in the Screener |
| | Risk Forecast | Today's risk from GARCH or ARCH, Value at Risk and 2,000 simulated futures |
| 2 · How they move together | Shocks (VAR) | How a fall in one bank spreads to the others (cumulative or daily), variance decomposition, who leads whom, long-run links (VECM) |
| | ARDL | How each bank responds to its own past and to the other banks, a what-if tool, a bounds test, and short-run against long-run effects |
| 3 · Look ahead | Forecasting | Moving average, weighted moving average, single, double and triple exponential smoothing, AR, MA, ARMA and ARIMA, each tested on days it never saw |
| | Machine Learning | Logistic regression, a decision tree and a random forest predicting tomorrow's direction, with feature importance and the tree's rules |
| 4 · Put your money to work | Invest Planner | Enter your money, how many banks (2 to 20), how to choose them and how to split: get a buy list in whole shares, cash left over, expected dividends, a bad-year figure, how the plan would have done, a projection with monthly top-ups and where the risk comes from |
| | Portfolio | Best Sharpe, minimum risk, maximum return and other mixes, or your own, chosen on the left; the asset allocation, the efficient frontier, growth against other mixes and Bank Nifty, and how much each bank added |
| | Algo Trading | 21 rules in four kinds (trend, overbought / oversold, breakout, volume): SMA, EMA, Golden cross, MACD, TRIX, ADX, Parabolic SAR, Supertrend, Ichimoku, Aroon, Momentum, RSI, Stochastic, Williams %R, Bollinger Bands, Donchian, CCI, On-Balance Volume, Money Flow Index, Chaikin Money Flow and VWAP, with your own settings, a trade log and a search for the best settings |
| | Calculator | Monthly or one-time investing, compared with a safe deposit |
| 5 · Decide | Final Verdict | What the data shows first (insights, ratings, trading signals, predictability), then a sample mix from a three-question quiz, then a report to download |
| For bankers (outside the investor's journey) | Credit Risk | German Credit scoring: three models judge 1,000 borrowers, a cost-based cut-off (a bad loan costs 5 times a lost good one), what matters, the tree's rules in words, a fairness check, a loan applicant form, and upload of your own class file |

## Run it on your computer

Needs Python 3.12 or later.

```
pip install -r requirements.txt
streamlit run app.py
```

## Files

| File | Contents |
|---|---|
| `app.py` | Starts the app: menu, sidebar, bank picker and the Desktop/Phone switch |
| `core.py` | The list of banks, price download, portfolio, ARDL and trading calculations |
| `extras.py` | Risk (GARCH and ARCH), shocks (VAR), simulation and calculator |
| `predict.py` | Time-series forecasts and machine-learning models |
| `fundamentals.py` | Company figures for every bank from Yahoo Finance, and the bank ratios worked out from the accounts |
| `plan.py` | The Invest Planner: choosing banks, splitting money, the buy list and the projection |
| `web/` | The Welcome website: `landing.css`, `landing.js` and `landing.py`, which sends it the live numbers |
| `ui.py` | Prices, colours, chart style, the two layouts and the page order |
| `views/` | One file per page |
| `.streamlit/config.toml` | Colours and fonts |
| `data/prices_snapshot.csv` | Saved prices, used only if Yahoo Finance is unavailable |
| `data/fundamentals_snapshot.json` | Saved company figures, used only if Yahoo Finance is unavailable |
| `data/bank_health.json` | NPA, CASA, NIM, ROA and capital adequacy for the group's four banks, from their own Q2 FY27 results, with source links. Updated by hand each quarter |
| `slow.py` | The slow models in one place, so the home page can start them early |
| `web/share.js` | The Share button's panel, used by both search boxes |
| `data/events.json` | Dated events shown as flags on the charts, each with a source |
| `data/yesbank_history.csv` | YES Bank's weekly prices since 2005, used by the story page if Yahoo Finance is unavailable |
| `data/german_credit.csv` | The German Credit data in words (Statlog German Credit Data, H. Hofmann, 1994, UCI Machine Learning Repository, CC BY 4.0). Rebuild it from the UCI file with `python credit.py german.data` |
| `rates.py` | The risk-free rate, live from the RBI home page (T-bill and government bond yields), with `data/rates_snapshot.json` as the saved copy |
| `trading.py` | The 21 trading rules: each turns daily prices (and highs, lows and volume) into buy and sell signals |
| `credit.py` | Credit scoring: decoding the UCI file, the three models, cost of mistakes, tree rules and the fairness table |

Prices come from Yahoo Finance and are adjusted for dividends and splits. Yahoo does not publish bad loans (NPA), CASA or capital adequacy, so the screener leaves those out; for the group's four banks they come from `data/bank_health.json`. A bank listed recently has a shorter history; when one is chosen, every page starts from its listing day.

This is a class project, not investment advice. Released under the MIT licence (see `LICENSE`).

## Plain words

Every method has a short note right where its result is shown: what it is in one sentence and how to read it. The note is folded behind a "?", so a beginner can open it and everyone else can skip it.
The wording lives in `ui.TERMS` (and `ui.RULES` for the trading rules), so it is easy to change in one place.

## Live data and its sources

| What | Live source | Saved copy |
|---|---|---|
| Share prices and Bank Nifty | Yahoo Finance (refreshed in the background about every 10 minutes) | `data/prices_snapshot.csv` |
| Company figures | Yahoo Finance (every 6 hours) | `data/fundamentals_snapshot.json` |
| Risk-free rate | RBI home page: 91-day T-bill cut-off yield by default (every 3 hours) | `data/rates_snapshot.json` |
| German Credit borrowers | UCI Machine Learning Repository (daily) | `data/german_credit.csv` |

The home page also shows the **last trading day**: the best-performing bank with its chart, the top 5 gainers and losers, how many banks rose or fell, and the most traded bank, the best over 5 days and the one closest to its 52-week high. A **Start here** section says what AXIOM is and is not, and the three moves to use it. A **Menu** tab on the left edge is the one place that lists all five steps and their pages; each step on the home page opens the Menu at that step.

More on the home page and pages:

- **Our group's banks**: one tap picks YES Bank, Federal Bank, Kotak Mahindra Bank and IndusInd Bank (also under Change setup).
- **Heat map**: every listed bank as a tile, sized by market value and coloured by the day's move. Tap a tile for the bank's profile.
- **Bank Nifty benchmark**: a dotted line on the growth charts, and a "Beat Bank Nifty by" column on Compare Banks.
- **Banking health**: Gross and Net NPA, CASA, NIM, ROA and capital adequacy for the group's four banks, for the quarter to 30 September 2026 (Q2 FY27), with links to each bank's results (`data/bank_health.json`). Shown on Compare Banks and the bank profile. Yahoo Finance does not carry these, so update the file by hand each quarter.
- **Dates coming up**: next results date and last or next ex-dividend date on each bank profile, from Yahoo Finance's calendar.
- **How accurate?**: Forecasting and Machine Learning each open with a card comparing the best model with a coin flip, scored only on days the models never saw.
- **Methods**: one page with every model, what it does, its formula in one line and the page that uses it (from the Menu or any page's footer).
- **Shareable links**: the banks you pick go into the page address (for example `?banks=YESBANK,FEDERALBNK,KOTAKBANK,INDUSINDBK`), so a copied link opens with the same banks.
- **PDF report**: Final Verdict downloads the report as a PDF as well as a web page.
- **Freshness note**: if Yahoo has not yet published the latest day's closing prices, the sources line says so and names the day shown.
- **YES Bank's story**: our group's bank from 2005 to today in ten dated moments, each with a source. The chart draws itself as you scroll (from the Menu, or YES Bank's profile).
- **Present mode**: for a projector, a light theme with larger text; the arrow keys move between pages and Esc turns it off. Turn it on under Change setup, or add `?present=1` to any link.
- **Event flags**: numbered flags on the price charts mark dated events (rate moves, rulings, shocks), listed with sources under each chart (`data/events.json`).
- **In short**: a one-line takeaway under the main charts, written from the live numbers.
- **Grow, any week**: drag to any week in the past 5 years; Bank Nifty now runs in the race too.
- **Play**: Guess the bank (a year of prices with the name hidden) and Head to head (two banks, five rounds) on the home page.
- **Remembered picks**: the banks you pick are kept in your own browser, so the app opens with them next time. Nothing is stored on a server.
- **Loading screen**: a branded screen while the first prices download.
- **Search everything**: both search boxes find banks, pages ("forecast" opens Forecasting) and terms ("Sharpe" says what it means and opens the page that uses it).
- **Continue where you left off**: the home page offers the last step page you opened, and the step ticks survive a refresh. Kept only in your own browser; the × forgets it.
- **Faster slow pages**: while you are on the home page, the app quietly fits the models for Risk Forecast, Shocks, ARDL, Forecasting and Machine Learning (`slow.py`), so those pages open quickly with their default settings.
- **Share**: one button opens the phone's share sheet, or on a laptop a panel to copy the link or send it by WhatsApp or email. The link carries your banks.
- **Your banks follow you**: banks you pick on Compare Banks become your banks on the next pages too.

Search any bank from the home page, or type into the search box in the top bar of any page, for a one-page profile. Nothing is pre-picked: until a visitor chooses banks, pages show the four largest as a marked example. The setup line at the top of each page shows a green dot when the numbers are live; each page's closing card links to its sources. Banks, period, rate and offline mode are under **Change setup**.

## Offline mode

The sidebar switch **Offline mode (use saved data)** uses the prices, company figures, rates and borrowers saved in
`data/`, so the app works with no internet. If a live source is down, the app falls back to its saved copy on its own.
