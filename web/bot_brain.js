// AXIOM helper bot: works out the answer. No screen code here, so it can be tested on its own with Node.
// Everything it says about banks comes from the figures the app itself uses (sent by web/bot.py). Answers are
// { html, go: [buttons], ask: [follow-up questions] }. { wiki: "..." } means it does not know: ask the AI, or look it up on
// Wikipedia. open: true means it has an answer, but the AI (when there is one) will answer the whole question better.
const AXBrain = (() => {
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const has = (v) => v !== null && v !== undefined && !Number.isNaN(v);
  const num = (v, d = 2) => Number(v).toLocaleString("en-IN", { minimumFractionDigits: d, maximumFractionDigits: d });
  const pct = (v, d = 1, sign = false) => `${sign && v > 0 ? "+" : ""}${(v * 100).toFixed(d).replace("-", "−")}%`;
  const rs = (v) => "₹" + num(v), inr = (v) => "₹" + Math.round(v).toLocaleString("en-IN");
  const crore = (v) => v >= 1e5 ? `₹${num(v / 1e5, 2)} lakh crore` : `₹${num(v, 0)} crore`;
  const years = (y) => `${y} year${y === 1 ? "" : "s"}`;

  // ------------------------------------------------------------ what can be measured
  // key: [words people use, name, format, better, term to explain it]
  const M = {
    npa: [/\b(gross )?(npas?|bad loans?|non[- ]performing)\b/, "Gross NPA", (v) => v + "%", "low"],
    casa: [/\bcasa\b/, "CASA ratio", (v) => v + "%", "high"],
    car: [/\b(crar|capital adequacy|car ratio|car of)\b|^ (what is|explain|define|meaning of) (the )?car $/, "Capital adequacy", (v) => v + "%", "high"],
    beta: [/\bbeta\b/, "Beta", (v) => num(v), "low"],
    sharpe: [/\bsharpe?\b|risk[- ]adjusted/, "Sharpe ratio", (v) => num(v), "high"],
    fall: [/worst fall|draw ?down|biggest (fall|drop)|crash(ed)?\b/, "Worst fall", (v) => pct(v), "high"],
    pe: [/\bp ?\/ ?e\b|\bpe\b|price[- ]to[- ]earnings?/, "P/E", (v) => num(v, 1) + "×", "low"],
    pb: [/\bp ?\/ ?b\b|\bpb\b|price[- ]to[- ]book|book value|\bvaluation\b/, "P/B", (v) => num(v) + "×", "low"],
    roe: [/\broe\b|return on equity|profitab\w*/, "ROE", (v) => pct(v), "high"],
    roa: [/\broa\b|return on assets?/, "ROA", (v) => pct(v, 2), "high"],
    nim: [/\bnims?\b|net interest (margin|income)|\bnii\b|interest margin/, "NIM", (v) => pct(v, 2), "high"],
    ci: [/cost[- ]to[- ]income|efficien\w*/, "Cost to income", (v) => pct(v), "low"],
    lg: [/loan growth|(growth|growing) in loans|loans? grow\w*/, "Loan growth", (v) => pct(v, 1, true), "high"],
    pg: [/(profit|earnings?) growth|(profit|earnings?) grow\w*|growth\b/, "Profit growth", (v) => pct(v, 1, true), "high"],
    dy: [/dividends?/, "Dividend yield", (v) => pct(v, 2), "high"],
    cap: [/market ?(cap\w*|value|size)|\bbig(gest)?\b|\blarg(e|est)\b|\bsmallest\b|how big/, "Market cap", crore, "high"],
    up: [/\btargets?\b|analysts?|upside/, "Analyst target", rs, "high"],
    range: [/52[- ]?weeks?|year('?s)? (high|low)|(all|life)[- ]?time high/, "52-week range", null, "high"],
    risk: [/\brisk(y|ier|iest)?\b|volatil\w*|\bsafe(r|st|ty)?\b|stable|calm\w*|jumpy|steady/, "Yearly risk", (v) => pct(v), "low"],
    c: [/\btoday('?s)?\b|day('?s)? (change|move)|gain(ers?|ed)?\b|losers?\b|up or down|(fell|fallen|falling|rose|risen|jumped|dropped|moved)\b/, "Last day's move", (v) => pct(v, 2, true), "high"],
    ret: [/\breturns?\b|perform\w*|grown?\b|made money|yearly return/, "Yearly return", (v) => pct(v, 1, true), "high"],
    p: [/\bprice\b|\bquote\b|\bltp\b|\brate of\b|\bcost of\b|how much is|trading at|share price|current value/, "Share price", rs, "high"],
  };
  const measure = (q) => /gainers?|losers?/.test(q) || (/\btoday|yesterday/.test(q) && /fall|fell|drop|rise|rose|gain/.test(q)) ? "c" : Object.keys(M).find((k) => M[k][0].test(q));

  // ------------------------------------------------------------ things people ask about money and markets
  // [words, answer, page to open]
  const FACTS = [
    [/market (open|close|timing|hour|time)|when (does|do|is) .*(market|nse|bse|trading).*(open|close|start|end)|trading (hour|time|timing)|stock market tim/, "The NSE trades <b>Monday to Friday, 9:15 am to 3:30 pm</b>, followed by a short closing auction that ends at 3:40 pm (since 7 December 2026). It is shut on weekends and exchange holidays."],
    [/how (do|can|to|should).*(buy|purchase|trade|start investing|invest in (shares?|stocks?|the (stock|share) market))|open.*demat|demat account/, "To buy a share in India you need three things: a <b>bank account</b>, a <b>demat account</b> (it holds your shares) and a <b>trading account</b> with a SEBI-registered broker. Finish KYC with your PAN and Aadhaar, add money, search the share by its NSE code and place an order.<br><br>AXIOM does not sell shares. It helps you study them first.", "views/planner.py"],
    [/\bt ?\+ ?1\b|settlement/, "India settles shares on <b>T+1</b>: shares you buy today reach your demat account on the next trading day, and money from a sale arrives then too."],
    [/capital gains?|\bltcg\b|\bstcg\b|\btax(es|ed)?\b/, "For listed shares sold through the exchange: held <b>12 months or less</b>, the gain is taxed at <b>20%</b>. Held <b>longer</b>, it is <b>12.5%</b> on gains above ₹1.25 lakh a year. Surcharge and cess are extra. Dividends are added to your income. Tax rules change, so check the Income Tax website or a CA before you file."],
    [/deposit insurance|dicgc|(money|deposits?|savings|fd) .*(safe|insured|lose)|bank (fails?|collapses?|shuts?)/, "Deposits are insured by <b>DICGC</b>, part of the RBI, for up to <b>₹5 lakh per person per bank</b>, interest included. All your accounts in one bank count together. <b>Shares are not insured</b>: if a bank gets into trouble, shareholders can lose most of their money, as YES Bank's did in 2020.", "views/story.py"],
    [/repo rate/, "The <b>repo rate</b> is what the RBI charges banks for short loans. When it goes up, loans and deposits usually get costlier; when it falls, they get cheaper. Banks whose loans are linked to it feel the change first."],
    [/\bcrr\b|cash reserve/, "<b>CRR</b> (cash reserve ratio) is the share of deposits a bank must park with the RBI as cash, earning nothing. A higher CRR leaves less to lend."],
    [/\bslr\b|statutory liquidity/, "<b>SLR</b> (statutory liquidity ratio) is the share of deposits a bank must keep in safe assets such as government bonds."],
    [/at-?1|additional tier/, "<b>AT-1 bonds</b> are risky bonds banks sell to raise capital. They pay more interest, but can be written off if the bank is in deep trouble. YES Bank's were written off in 2020, which led to a long court fight.", "views/story.py"],
    [/basel/, "<b>Basel III</b> is the global rulebook on how much of its own capital a bank must hold against risky loans, so it can absorb losses. India's version is set by the RBI."],
    [/what (is|are) (a |an )?(stocks?|shares?|equit(y|ies))\b(?! price)/, "A <b>share</b> (or stock) is a small piece of a company. Own one and you own a slice of its profits and its future. You gain if the price rises or the company pays a dividend, and lose if the price falls."],
    [/bonus (issue|share)/, "A <b>bonus issue</b> gives you free extra shares in proportion to what you hold. The price falls by the same proportion, so your total value does not change that day."],
    [/stock split|share split/, "A <b>stock split</b> cuts each share into smaller ones, for example one ₹100 share into five ₹20 shares. Your total value stays the same."],
    [/\bipos?\b/, "An <b>IPO</b> is the first time a company sells its shares to the public. After it, the shares trade on an exchange such as the NSE."],
    [/\b(fii|dii|fpi)s?\b|foreign (institution|investor)/, "<b>FIIs/FPIs</b> are foreign funds that invest in India; <b>DIIs</b> are Indian ones, such as mutual funds and insurers. Bank shares are among their largest holdings, so their buying and selling moves prices."],
    [/bull(ish)?\b.*bear|bear(ish)?\b.*bull|\bbull market|\bbear market/, "In a <b>bull market</b> prices keep rising and people feel confident. In a <b>bear market</b> they keep falling, often by 20% or more from the top."],
    [/stop[- ]?loss/, "A <b>stop-loss</b> is an order that sells your share if it falls to a price you set, to limit the damage. In a sudden fall it may sell below that price."],
    [/short (sell|selling)|shorting/, "<b>Short selling</b> means selling a share you do not own, hoping to buy it back cheaper. If the price rises instead, the loss has no upper limit."],
    [/(difference|vs|versus).*(fd|fixed deposit)|(fd|fixed deposit).*(vs|versus|or|better).*(share|stock|equity)|(share|stock).*(vs|versus|or) (an? )?(fd|fixed deposit)/, "A <b>fixed deposit</b> pays a known rate and is insured up to ₹5 lakh. A <b>share</b> has no promised return: it can earn far more, or lose money. Many people keep money they need soon in deposits, and invest only what they can leave for years.", "views/calculator.py"],
    [/mutual funds?|\betfs?\b/, "A <b>mutual fund</b> pools money from many people and a manager invests it. An <b>ETF</b> does the same but trades like a share, and usually copies an index such as Bank Nifty. Both spread your risk across many companies."],
    [/\bsips?\b|lump ?sum|monthly invest/, "A <b>SIP</b> invests a fixed amount every month, so you buy more shares when prices are low. A <b>lump sum</b> goes in all at once. The Calculator shows what each would have grown to.", "views/calculator.py"],
    [/nse (vs|and|or|versus) bse|bse (vs|and|or|versus) nse|what is (the )?(nse|bse)\b/, "The <b>NSE</b> and <b>BSE</b> are India's two main stock exchanges. Most bank shares trade on both at almost the same price. AXIOM uses NSE prices."],
    [/what is (the )?(bank ?nifty|nifty bank)/, "<b>Bank Nifty</b> is an NSE index of the largest, most traded bank shares. AXIOM uses it as the yardstick: a bank that beats it has done better than the sector."],
    [/what is (the )?(nifty|sensex)( ?50)?\b/, "The <b>Nifty 50</b> tracks 50 large companies on the NSE, and the <b>Sensex</b> 30 on the BSE. They show how the whole market is doing. Banks are the biggest group in both."],
    [/what is (the )?rbi\b|reserve bank of india\b.*(do|role)|role of (the )?rbi/, "The <b>RBI</b> (Reserve Bank of India) is the central bank. It sets interest rates, issues currency, and supervises banks, stepping in when one is in trouble, as with YES Bank in 2020."],
    [/what is (the )?sebi\b|role of sebi/, "<b>SEBI</b> regulates India's stock markets and protects investors. Only buy through brokers registered with it."],
    [/diversif/, "<b>Diversification</b> means spreading money so one bad pick cannot sink you. Bank shares often fall together, so holding many banks helps less than holding different industries. Shocks and Portfolio show how closely your banks move.", "views/portfolio.py"],
    [/risk[- ]?free/, "The <b>risk-free rate</b> is what you could earn with almost no risk. AXIOM uses the RBI's 91-day Treasury bill, now <b>{rf}</b>. A share should beat it to be worth the worry."],
    [/interest rates? .*(bank|affect|rise|fall|cut|hike)|rate (cut|hike)/, "When rates <b>rise</b>, banks often earn more on loans at first, but borrowers can struggle and deposits cost more. When rates <b>fall</b>, margins can shrink, yet lending grows and the bonds banks hold gain value. It differs by bank, so check each one's NIM."],
    [/why .*(share|stock|bank)s?.*(price )?.*(move|change|rise|fall|go (up|down))/, "Bank shares move on <b>results</b> (profit, NIM, bad loans), <b>RBI decisions</b>, the <b>economy</b>, large investors buying or selling, and <b>news</b> about the bank. On many days a bank moves simply because the whole sector does.", "views/shocks.py"],
    [/private .*(vs|versus|or|and|difference).*(government|public|psu)|(government|public|psu).*(vs|versus|or|and|difference).*private/, "<b>Government banks</b> are majority-owned by the state and often trade at lower P/B. <b>Private banks</b> are owned by investors and often have stronger margins and higher prices. You can compare both groups in the Screener.", "views/screener.py"],
    [/inflation/, "<b>Inflation</b> is how fast prices rise. If your money earns 6% and inflation is 5%, you are only about 1% better off. The RBI raises rates to cool it."],
    [/\bgdp\b/, "<b>GDP</b> is the value of everything a country produces in a year. When it grows, businesses borrow more and banks usually do well."],
    [/\beps\b|earnings per share/, "<b>EPS</b> (earnings per share) is the year's profit divided by the number of shares. Divide the price by it and you get the P/E."],
    [/\bliquidity\b/, "<b>Liquidity</b> is how easily you can buy or sell without moving the price. Large banks are very liquid; a small bank's share can jump on a modest order."],
    [/\b(arima|arma|sarima)\b|auto ?regressi/, "<b>ARIMA</b> forecasts from patterns in past daily changes: how today relates to recent days (AR), to recent surprises (MA), after taking differences so the series is steady (I). For shares it rarely beats 'tomorrow equals today', which Forecasting shows honestly.", "views/forecast.py"],
    [/random forest/, "A <b>random forest</b> is hundreds of small yes/no decision trees, each trained on a different slice of the data. They vote, and the majority wins. That is steadier than any single tree.", "views/ml.py"],
    [/logistic regression/, "<b>Logistic regression</b> adds up the evidence from each factor and turns it into a chance between 0% and 100%, such as the chance a share rises tomorrow or a borrower repays.", "views/ml.py"],
    [/support and resistance|candle ?stick/, "<b>Candlesticks</b> show a day's open, high, low and close in one bar. <b>Support</b> is a price where falls have often stopped; <b>resistance</b> is where rises have. Both are habits, not rules.", "views/algo.py"],
    [/golden cross|death cross/, "A <b>golden cross</b> is when the 50-day average price climbs above the 200-day average; a <b>death cross</b> is the opposite. Some traders buy and sell on them. Test it in Algo Trading.", "views/algo.py"],
  ];

  // ------------------------------------------------------------ how to use the website
  const HELP = [
    [/(compare|versus).*(two|2|banks?|random|any)|how (do|can|to) .*compare/, "Open <b>Compare Banks</b>, type a bank in the search box at the top and press Enter. Add 2 to {most} banks. You get a scoreboard, a growth chart and how closely they move together.<br><br>Or just ask me: <b>compare HDFC and ICICI</b>.", "views/compare.py"],
    [/(pick|choose|select|add|change|remove).*(banks?)|change setup|(banks?).*(pick|choose|select)/, "On the <b>home page</b>, use <b>Banks to compare</b>: search a name or tap a quick pick. On any other page, tap <b>Change setup</b> at the top. Pick 2 to {most} banks and every page uses them.", "views/home.py"],
    [/(change|set|choose|select).*(period|years?|dates?|time)|(1|3|5) years? (period|option)/, "Tap <b>Change setup</b> at the top of any analysis page and choose <b>1, 3 or 5 years</b>. The risk-free rate is there too."],
    [/pdf|download|export|save.*(report|result|data)|report/, "Open <b>Final Verdict</b>, answer three questions, then press <b>Download my report (PDF)</b>. Tables on other pages also have a <b>Download</b> button for Excel or CSV use.", "views/verdict.py"],
    [/share (this|the|my|a)?\s*(page|link|website|site|app|result)|send .*(link|friend)/, "Press <b>Share</b> at the top of the page. The link opens with the same banks you picked, and you can send it on WhatsApp or by email."],
    [/present|projector|full ?screen/, "Tap <b>Change setup</b> and turn on <b>Present mode</b>. The page turns light with larger text, and the ← → keys change the page. Esc ends it."],
    [/offline|no internet|without internet/, "Tap <b>Change setup</b> and turn on <b>Offline mode</b> to use the saved copy of prices, figures and rates. The page itself must already be open."],
    [/(install|add|use|get|download).*(app|phone|mobile|home ?screen|android|iphone)|on (my|a) phone/, "Open the site in your phone's browser. On <b>Android (Chrome)</b>, tap ⋮ then <b>Add to Home screen</b>. On <b>iPhone (Safari)</b>, tap Share then <b>Add to Home Screen</b>. It then opens like an app."],
    [/refresh|not updat|out ?dated|old (data|price)|latest (data|price)/, "Prices refresh by themselves about every 10 minutes while people use the site. To force it, tap <b>Change setup</b> then <b>Refresh live data</b>. Prices now run to <b>{asof}</b>."],
    [/(where|what).*(data|prices?|numbers?|figures?).*(from|source|come)|data sources?|source of|how accurate|(is|are) .*(data|prices?).*(live|real|correct|accurate|true)|real[- ]?time/, "Share prices and company figures come from <b>Yahoo Finance</b>, and the risk-free rate from the <b>RBI</b>. NPA, CASA and capital figures for four banks come from their own results. These are daily closing prices, not second-by-second quotes. Prices now run to <b>{asof}</b>.", "views/methods.py"],
    [/who (made|built|created|developed|are the (team|makers|developers|members))|(team|group) members|about (the )?(team|makers|developers)|contact|your (creator|developer|maker)/, "AXIOM was made by {team}, MBA students at NMIMS Bangalore, for their Financial Analytics course{mentor}. Their contact links are in the team section at the bottom of the home page.", "views/home.py"],
    [/\b(free|cost|charges?|paid|subscription|fees?|sign ?up|log ?in|register|account)\b.*\b(site|website|app|axiom|use|need|this)\b|\b(site|website|app|axiom|this|i)\b.*\b(free|paid|subscription|sign ?up|log ?in|register)\b/, "AXIOM is <b>free</b>, with no sign-up. The banks you pick are remembered only in your own browser."],
    [/\bgames?\b|\bplay\b|\bquiz\b|bored/, "There are two quick games on real prices in the <b>Play</b> section of the home page, including one where you guess the bank from its chart.", "views/home.py"],
    [/filter|screen(er)?\b.*(use|work)|how .*screen/, "In the <b>Bank Screener</b>, set limits such as P/B at most 1× or ROE at least 14%, or open <b>Advanced filters</b> for ready-made screens. Tick banks in the table to compare them.", "views/screener.py"],
    [/(which|what|where) .*(page|section|tab|step)s?|menu|navigate|all (the )?(pages|features)|what can (i|we) do|what (does|can) (this|the) (site|website|app)|what is (axiom|this (web)?(site|app))|about (axiom|this (site|website|app))|features|(use|using) (this|the|axiom)( ?(website|site|app))?|how (do|does|to) .*(website|site|app|axiom|this) ?(work|use)?|where (do|should) i (start|begin)|get(ting)? started|guide me|tour/, null],
  ];

  // ------------------------------------------------------------ reading the question
  const NICK = { "State Bank of India": ["sbi", "state bank"], "Bank of Baroda": ["bob", "baroda"], "Punjab National Bank": ["pnb", "punjab national"],
    "Bank of India": ["boi"], "Union Bank of India": ["ubi", "union bank"], "Jammu & Kashmir Bank": ["j&k bank", "j&k", "jk bank", "jammu and kashmir bank", "jammu"],
    "IDFC First Bank": ["idfc", "idfc bank"], "HDFC Bank": ["hdfc"], "ICICI Bank": ["icici"], "Axis Bank": ["axis"], "Kotak Mahindra Bank": ["kotak", "kotak bank", "kotak mahindra", "kmb"],
    "IndusInd Bank": ["indusind", "indus ind", "indus", "indusind bank"], "YES Bank": ["yesbank"], "Federal Bank": ["fed bank"], "Central Bank of India": ["central bank of india", "cbi"],
    "Bank of Maharashtra": ["bom", "maharashtra bank", "mahabank"], "Indian Overseas Bank": ["iob", "overseas bank"], "UCO Bank": ["uco"], "IDBI Bank": ["idbi"], "Canara Bank": ["canara"],
    "Punjab & Sind Bank": ["punjab and sind bank", "punjab and sind", "p&s bank"], "Bandhan Bank": ["bandhan"], "RBL Bank": ["rbl"], "City Union Bank": ["city union", "cub"], "Karur Vysya Bank": ["kvb", "karur vysya", "karur"],
    "DCB Bank": ["dcb"], "South Indian Bank": ["sib", "south indian"], "Karnataka Bank": ["karnataka"], "Tamilnad Mercantile Bank": ["tmb", "tamilnad", "mercantile bank"], "CSB Bank": ["csb"],
    "Dhanlaxmi Bank": ["dhanlaxmi", "dhan laxmi", "dhanlakshmi", "dhan laxmi bank"], "AU Small Finance Bank": ["au bank", "au small finance", "au sfb"], "Equitas Small Finance Bank": ["equitas"],
    "Ujjivan Small Finance Bank": ["ujjivan"], "Suryoday Small Finance Bank": ["suryoday"], "ESAF Small Finance Bank": ["esaf"], "Utkarsh Small Finance Bank": ["utkarsh"],
    "Jana Small Finance Bank": ["jana", "jana bank"], "Capital Small Finance Bank": ["capital small finance"], "Fino Payments Bank": ["fino", "fino bank"] };
  const FUZZY = ["kotak", "indusind", "federal", "dhanlaxmi", "bandhan", "ujjivan", "utkarsh", "equitas", "suryoday", "canara", "karnataka", "baroda", "icici"];
  const PLAIN = new Set(["general", "several", "canary", "banda", "kota"]);  // real words close to a bank's name
  const far = (a, b) => {  // letters to change to turn a into b (swapped neighbours count once)
    const d = Array.from({ length: a.length + 1 }, (_, i) => [i]);
    for (let j = 0; j <= b.length; j++) d[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) {
      d[i][j] = Math.min(d[i - 1][j] + 1, d[i][j - 1] + 1, d[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
      if (i > 1 && j > 1 && a[i - 1] === b[j - 2] && a[i - 2] === b[j - 1]) d[i][j] = Math.min(d[i][j], d[i - 2][j - 2] + 1);
    }
    return d[a.length][b.length];
  };
  const clean = (s) => " " + String(s).toLowerCase().replace(/[’‘]/g, "'").replace(/'s\b/g, "").replace(/[?!,;:"()]+|\.(?!\d)/g, " ").replace(/\s+/g, " ").trim() + " ";

  // Words that belong to banking, money, this website or everyday questions. Anything else hints at another subject
  const EVERYDAY = new Set(`a about above account accounts across add after again against all allocate also am amount an and another any anyone anything app are around as ask at available average away back bad balance banking be because become been before began being below best better between big bigger biggest both bottom bought but buy buying by calculate calculated calm calmest can change changed cheap cheaper cheapest check choose click close closed closing come company compare compared comparison cost could current currently daily data date day days deep define definition details did difference different do does doing done down drop dropped during each earn earned earning earnings easy either else enough etc even ever every example expensive explain fall fallen falling far fast fell few figure figures find first five for four from full future gain gained gainer gainers gains get getting give given go goes going good got great group grow growing grown growth had happen happened happening has have having he help helpful her here high higher highest him his hold holding how i if important in india indian info information into invest invested investing investment investments investor investors is issue it its just keep kind know last latest learn least less let like likely list listed little long look lose loser losers losing loss losses lot low lower lowest made main make many market markets may me mean meaning means measure measures might minimum model money month monthly months more most move moved moves moving much must my name near need net never new next nifty no normal not now number numbers of off often ok old on once one only open or other others our out over overall own page pages paid part pay paying people per percent performance perform performed performing performs period pick place plan please point possible present price prices private profit profitable profits public put question quick quote range rank ranking rate rates ratio read really reason recent recently relation return returns right rise risen rising risk risks riskier riskiest risky rose run rupees safe safer safest safety same say score sector section see sell selling set share shareholder shareholders shares she should show side simple since site size small smaller smallest so some someone something sort start steady step still stock stocks strong stronger strongest study such suggest take tell term terms than that the their them then there these they thing think this those three through time times to today together tomorrow too top total trade traded trader traders trades trading trend true try two type types under understand up us use used useful user using value values very volatile volatility want was way we weak weaker weakest website week weeks well went were what when where whether which while who whom whose why will with within without word words work working works worst worth would wrong year yearly years yes yesterday yet yield you your crore crores lakh lakhs thousand k cr rs inr ago till until sir maam dear hi hello hey thanks tips tip recommend recommended good banks bank government govt psu sectors finance financial fund funds credit loan loans deposit deposits interest dividend dividends capital asset assets book equity debt income margin quality stable undervalued overvalued expensive analyst analysts target targets upside download report share screen compare filter button menu tab phone mobile chart charts graph table games game play decide calculator forecast predict prediction predictions historical history simulation fd vs versus sip etf demat kyc broker sensex rbi sebi nse bse ipo tax taxes repo inflation economy`.split(/\s+/));
  const PLACE = /\b(karnataka|axis|baroda|jammu|kashmir|maharashtra|federal|canara|jana|indian|capital|punjab|indus|jaipur|mercantile|union|equitas|bom|bob|sib|cub|au)\b/;

  function make(D) {
    const SUBJECT = new Set([...D.pages, ...D.terms, ...D.rules].flatMap((x) => `${x.t} ${x.k || ""}`.toLowerCase().split(/[^a-z0-9&%-]+/)));
    const foreign = (q) => q.split(/[^a-z0-9&%/-]+/).filter((w) => w.length > 1 && !/^[\d.,%/-]+(k|cr|yr|yrs)?$/.test(w) && !EVERYDAY.has(w) && !SUBJECT.has(w) && !Object.values(M).some(([re]) => re.test(` ${w} `)));
    const by = Object.fromEntries(D.banks.map((b) => [b.n, b]));
    const alias = [];
    D.banks.forEach((b) => [b.n.toLowerCase(), b.t.toLowerCase(), ...(NICK[b.n] || [])].forEach((a) => alias.push([a, b.n])));
    alias.sort((a, b) => b[0].length - a[0].length);  // longest first, so "Indian Overseas Bank" is never "Indian Bank"
    const banksIn = (q) => {
      let text = q; const found = [];
      const take = (a, n) => {
        const at = text.search(new RegExp(`(?<![a-z0-9&])${a.replace(/[.*+?^${}()|[\]\\]/g, "\\$&")}(?![a-z0-9])`));
        if (at < 0) return false;
        found.push([at, n]); text = text.slice(0, at) + "~".repeat(a.length) + text.slice(at + a.length); return true;
      };
      alias.forEach(([a, n]) => { if (by[n]) while (take(a, n)); });
      if (!/federal reserve|fed rate/.test(text) && by["Federal Bank"]) take("federal", "Federal Bank");
      text.split(/[^a-z&]+/).filter((w) => w.length >= 4 && !PLAIN.has(w)).forEach((w) => {
        const f = FUZZY.find((x) => far(w, x) <= (x.length >= 8 ? 2 : 1) && w[0] === x[0]);
        const n = f && alias.find(([a]) => a === f || a.startsWith(f + " "));
        if (n) { found.push([q.indexOf(w), n[1]]); text = text.replace(w, "~".repeat(w.length)); }
      });
      const left = text.replace(/~+/g, " ").replace(/\s+/g, " ");
      return [[...new Set(found.sort((a, b) => a[0] - b[0]).map((x) => x[1]))], ` ${left.trim()} `];
    };
    const kindIn = (q) => /\bsmall finance|\bsfbs?\b|payments? banks?/.test(q) ? "Small finance" : /\bprivate\b/.test(q) ? "Private" : /government|govt|\bpsus?\b|public sector|state[- ]owned/.test(q) ? "Government" : null;
    const val = (b, k) => k === "npa" || k === "casa" || k === "car" ? (D.health.banks[b.n] || {})[M[k][1]] : k === "up" ? (has(b.up) ? b.up : null) : b[k];
    const fill = (s) => s.replace("{most}", D.most).replace("{asof}", D.asof).replace("{rf}", pct(D.rf, 2)).replace("{team}", esc(D.team.length > 1 ? D.team.slice(0, -1).join(", ") + " and " + D.team[D.team.length - 1] : D.team[0] || "a student team"))
      .replace("{mentor}", D.mentor ? `, guided by ${esc(D.mentor)}` : "");
    const pageName = (p) => p === "views/home.py" ? "home page" : (D.pages.find((x) => x.p === p) || {}).t || "page";
    const open = (p, extra = {}) => ({ label: extra.label || `Open ${pageName(p)}`, go: p, ...extra });
    const profile = (n) => ({ label: `${n}'s full profile`, go: "views/bank.py", bank: n });
    const row = (k, v) => `<tr><td>${k}</td><td>${v}</td></tr>`;
    const table = (rows) => `<table>${rows.join("")}</table>`;
    const colour = (v, s) => `<span class="${v >= 0 ? "up" : "down"}">${s}</span>`;
    const span = years(D.years);
    const note = (k) => ["ret", "risk", "sharpe", "fall", "beta"].includes(k) ? `Over the last ${span}.` : k === "c" ? `On ${esc(D.day)}.` : ["npa", "casa", "car"].includes(k) ? `For the quarter to ${esc(D.health.as_of)}, from the bank's own results.` : "";
    const ORDER = (k, low, list) => list.filter((b) => has(val(b, k)) && !(["pe", "pb"].includes(k) && val(b, k) <= 0))
      .sort((a, b) => (low ? 1 : -1) * (val(a, k) - val(b, k)));
    const TERM = { pe: "P/E", pb: "P/B", roe: "ROE", roa: "ROA", nim: "NIM", ci: "Cost to income", lg: "Loan growth", pg: "Profit growth", dy: "Dividend yield", cap: "Market cap (₹ cr)", up: "Analyst target" };
    const meaning = (k) => {
      if (TERM[k]) return (D.means[TERM[k]] || "");
      if (["npa", "casa", "car"].includes(k)) return (D.health.measures[M[k][1]] || {}).means || "";
      return { beta: "How much a share moves when Bank Nifty moves 1%. Above 1 it swings more than the market, below 1 less.",
        sharpe: "The return earned for each unit of risk, above the risk-free rate. Higher is better, and above 1 is good.",
        fall: "The biggest drop from a high point to a later low: the worst you would have had to sit through.",
        risk: "How much the share price swings in a normal year. Lower means a calmer ride.",
        ret: "How much the share price grew in an average year.", range: "The lowest and highest price over the last year.",
        c: "How much the price moved on the last trading day.", p: "The latest closing price of one share." }[k] || "";
    };
    const formula = (k) => TERM[k] ? D.formulas[TERM[k]] : { beta: "Cov(bank, Bank Nifty) ÷ Var(Bank Nifty)", sharpe: "(return − risk-free rate) ÷ risk, for a year", npa: "Bad loans ÷ all loans", casa: "(Current + savings deposits) ÷ all deposits", car: "The bank's own capital ÷ its risky loans", risk: "Spread (σ) of daily returns × √252", fall: "Low price ÷ earlier high price − 1", ret: "(End price ÷ start price)^(1 ÷ years) − 1" }[k];

    // ---------------------------------------------------------- answers
    const define = (k) => ({ html: `<b>${M[k][1]}</b>: ${esc(meaning(k))}${formula(k) ? `<br><small>Formula: ${esc(formula(k))}</small>` : ""}`, go: [open("views/screener.py")], ask: k === "c" || k === "p" || k === "range" ? [] : [`Which bank has the ${M[k][3] === "low" ? "lowest" : "highest"} ${M[k][1]}?`, `${M[k][1]} of HDFC Bank`] });

    const oneMeasure = (b, k) => {
      if (k === "range") {
        const at = (b.p - b.lo) / (b.hi - b.lo);
        return { html: `<b>${esc(b.n)}</b> has traded between <b>${rs(b.lo)}</b> and <b>${rs(b.hi)}</b> over the last year (closing prices). At ${rs(b.p)} it sits ${at > .8 ? "near the top of" : at < .2 ? "near the bottom of" : `${Math.round(at * 100)}% of the way up`} that range.`, go: [profile(b.n)] };
      }
      if (k === "p" || k === "c") {
        return { html: `<b>${esc(b.n)}</b> ${D.trading ? "is trading at" : "closed at"} <b>${rs(b.p)}</b>, ${colour(b.c, pct(b.c, 2, true))} ${D.trading ? "so far today" : "on the day"} (${esc(D.day)}). Bank Nifty moved ${pct(D.index.c, 2, true)}.${has(b.c5) ? ` Over 5 trading days the share is ${pct(b.c5, 1, true)}.` : ""}`, go: [profile(b.n)], ask: [`Is ${b.n} risky?`, `P/B of ${b.n}`] };
      }
      const v = val(b, k);
      if (!has(v)) {
        const where = ["npa", "casa", "car"].includes(k);
        return { html: `I don't have ${esc(M[k][1])} for <b>${esc(b.n)}</b>. ${where ? `Yahoo Finance does not publish it, so AXIOM has it only for ${Object.keys(D.health.banks).map(esc).join(", ")}. For other banks, see their quarterly results.` : "Yahoo Finance has no figure for it, or the bank is too newly listed."}`, go: [profile(b.n)] };
      }
      if (k === "up") return { html: `Analysts' average target for <b>${esc(b.n)}</b> is <b>${rs(b.tp)}</b>, ${pct(v, 1, true)} from today's ${rs(b.p)}${has(b.an) ? ` (${b.an} analyst${b.an === 1 ? "" : "s"})` : ""}. Targets are opinions and are often wrong.`, go: [profile(b.n)] };
      const list = ORDER(k, M[k][3] === "low", D.banks), at = list.indexOf(b) + 1;
      const place = list.length > 5 && at ? ` That ranks <b>${at} of ${list.length}</b> banks (1 = ${k === "pe" || k === "pb" ? "cheapest" : k === "cap" ? "largest" : M[k][3] === "low" ? "lowest" : k === "fall" ? "smallest fall" : "highest"}).` : "";
      return { html: `<b>${esc(b.n)}</b>'s ${M[k][1]} is <b>${M[k][2](v)}</b>.${place} ${note(k)}<br><small>${esc(meaning(k))}</small>`, go: [profile(b.n)], ask: [`Which bank has the ${M[k][3] === "low" ? "lowest" : "highest"} ${M[k][1]}?`, `Tell me about ${b.n}`] };
    };

    const about = (b) => {
      const h = D.health.banks[b.n];
      const rows = [row("Share price", `${rs(b.p)} ${colour(b.c, pct(b.c, 2, true))}`)];
      [["ret", `Yearly return (${D.years}y)`], ["risk", "Yearly risk"], ["sharpe", "Sharpe ratio"], ["pb", "P/B"], ["pe", "P/E"], ["roe", "ROE"], ["nim", "NIM"], ["dy", "Dividend yield"], ["cap", "Market cap"]]
        .forEach(([k, t]) => { if (has(b[k])) rows.push(row(t, M[k][2](b[k]))); });
      if (h && has(h["Gross NPA"])) rows.push(row("Gross NPA", h["Gross NPA"] + "%"));
      return { html: `<b>${esc(b.n)}</b> (NSE: ${esc(b.t)}) is a ${{ Private: "private", Government: "government", "Small finance": "small finance or payments" }[b.g]} bank.${table(rows)}<small>Prices to ${esc(D.asof)}.</small>`,
        go: [profile(b.n), ...(b.n === "YES Bank" ? [open("views/story.py", { label: "YES Bank's story" })] : [])], ask: [`Should I buy ${b.n}?`, `Is ${b.n} risky?`, `Compare ${b.n} with ${b.n === "HDFC Bank" ? "ICICI Bank" : "HDFC Bank"}`] };
    };

    const median = (k) => { const v = D.banks.map((b) => val(b, k)).filter(has).sort((a, b) => a - b); return v.length ? v[Math.floor(v.length / 2)] : null; };
    const should = (b) => {
      const good = [], bad = [];
      const say = (k, better, up, down) => { const v = b[k], m = median(k); if (!has(v) || !has(m)) return; ((better === "high" ? v >= m : v <= m) ? good : bad).push(((better === "high" ? v >= m : v <= m) ? up : down) + ` (${M[k][1]} ${M[k][2](v)}, middle bank ${M[k][2](m)})`); };
      say("sharpe", "high", "Rewarded investors well for the risk", "Weaker return for the risk taken");
      say("risk", "low", "Calmer share than most", "Swings more than most");
      say("roe", "high", "Earns more on its owners' money than most", "Earns less on its owners' money than most");
      say("pb", "low", "Cheaper than most against its book value", "Costs more than most against its book value");
      const li = (list) => `<ul>${list.map((x) => `<li>${esc(x)}</li>`).join("")}</ul>`;
      return { html: `I can't tell you to buy or sell, but here is what the numbers say about <b>${esc(b.n)}</b>.${good.length ? `<br><b class="up">In its favour</b>${li(good)}` : "<br>"}${bad.length ? `<b class="down">Against it</b>${li(bad)}` : ""}<small>Return and risk cover the last ${span}. The past does not promise the future, and this is not investment advice.</small>`,
        go: [profile(b.n), open("views/verdict.py")], ask: [`Compare ${b.n} with ${b.n === "HDFC Bank" ? "ICICI Bank" : "HDFC Bank"}`, "Which bank is the safest?"] };
    };

    const compare = (names, k) => {
      const list = names.map((n) => by[n]), many = list.length > 4;
      if (k && k !== "range") {
        const rows = ORDER(k, M[k][3] === "low", list), gone = list.filter((b) => !rows.includes(b));
        if (rows.length) return { html: `<b>${M[k][1]}</b>, ${M[k][3] === "low" ? "lowest" : "highest"} first:${table(rows.map((b) => row(esc(b.n), k === "up" ? pct(b.up, 1, true) + " upside" : M[k][2](val(b, k)))))}${gone.length ? `<small>No figure for ${gone.map((b) => esc(b.n)).join(", ")}.</small> ` : ""}<small>${note(k)}</small>`, go: [open("views/compare.py", { label: "Compare them in full", banks: names })] };
      }
      const keys = ["p", "ret", "risk", "sharpe", "pb", "roe", "nim", "dy"];
      const head = `<tr><th></th>${list.slice(0, 4).map((b) => `<th>${esc(b.t.length > 8 && list.length > 2 && NICK[b.n] ? NICK[b.n][0].toUpperCase() : b.t)}</th>`).join("")}</tr>`;
      const wins = {};
      const body = keys.map((k2) => {
        const v = list.slice(0, 4).map((b) => b[k2]), ok = v.filter((x) => has(x) && !(k2 === "pb" && x <= 0));
        const best = k2 === "p" || ok.length < 2 ? null : M[k2][3] === "low" ? Math.min(...ok) : Math.max(...ok);
        const at = best === null ? -1 : v.indexOf(best); if (at >= 0) wins[at] = (wins[at] || 0) + 1;
        return `<tr><td>${M[k2][1]}</td>${v.map((x, i) => `<td${i === at ? ' class="best"' : ""}>${has(x) ? M[k2][2](x) : "–"}</td>`).join("")}</tr>`;
      });
      const top = Object.entries(wins).sort((a, b) => b[1] - a[1]), tie = top[1] && top[1][1] === top[0][1];
      return { html: `${many ? `Here are the first 4 side by side. Open the full page for all ${list.length}.` : `<b>${list.slice(0, -1).map((b) => esc(b.n)).join("</b>, <b>")}</b> and <b>${esc(list[list.length - 1].n)}</b>, side by side:`}<table class="wide">${head}${body.join("")}</table>${top.length ? (tie ? "Neither leads clearly. " : `<b>${esc(list[top[0][0]].n)}</b> leads on ${top[0][1]} of 7 measures (in lime). `) : ""}<small>Return, risk and Sharpe cover the last ${span}. Which matters most depends on what you want.</small>`, go: [open("views/compare.py", { label: "Compare them in full", banks: names })], ask: [`Should I buy ${list[0].n}?`, `Which is riskier, ${list[0].n} or ${list[1].n}?`] };
    };

    const ranking = (q, k, kind, count) => {
      const list = kind ? D.banks.filter((b) => b.g === kind) : D.banks;
      const asksLow = /\b(low|lowest|least|smallest|cheapest|cheap|minimum|worst|weakest|losers?|fell|fallen|dropped|safest|safe|calmest|stable|steady|bottom|losing)\b/.test(q), asksHigh = /\b(high|highest|most|biggest|largest|maximum|expensive|riskiest|risky|top|best|gainers?)\b/.test(q);
      let low = M[k][3] === "low";
      if (["risk", "beta"].includes(k)) low = /riskiest|risky\b|most (risky|volatile)|highest/.test(q) ? false : true;
      else if (/\b(best|good|top|strongest)\b/.test(q)) low = M[k][3] === "low";
      else if (/\bworst\b|weakest/.test(q)) low = M[k][3] !== "low";
      else if (asksLow) low = true; else if (asksHigh) low = false;
      if (k === "c") low = /\b(los\w*|fall\w*|fell|drop\w*|down|worst|weakest|lowest|least|bottom)\b/.test(q);
      if (k === "fall") low = /worst|biggest|most|largest|highest/.test(q);
      const rows = ORDER(k, low, list).slice(0, count);
      if (!rows.length) return null;
      const said = { cap: low ? "Smallest" : "Largest", c: low ? (D.trading ? "Weakest so far today" : "Weakest on the last trading day") : D.trading ? "Best so far today" : "Best on the last trading day", pb: low ? "Cheapest by P/B" : "Most expensive by P/B", pe: low ? "Cheapest by P/E" : "Most expensive by P/E", risk: low ? "Calmest shares (lowest yearly risk)" : "Riskiest shares (highest yearly risk)", up: "Most analyst upside", fall: low ? "Deepest falls from a high" : "Smallest falls from a high" }[k] || `${low ? "Lowest" : "Highest"} ${M[k][1]}`;
      const group = kind ? { Private: "private banks", Government: "government banks", "Small finance": "small finance and payments banks" }[kind] : ["npa", "casa", "car"].includes(k) ? "the four banks with this figure" : `${D.banks.length} listed banks`;
      return { html: `<b>${said}</b>, among ${group}:${table(rows.map((b, i) => row(`${i + 1}. ${esc(b.n)}`, k === "c" ? colour(b.c, pct(b.c, 2, true)) : k === "up" ? pct(b.up, 1, true) : M[k][2](val(b, k)))))}<small>${note(k)} ${esc(meaning(k))}</small>`,
        go: [open("views/screener.py"), ...(rows.length > 1 ? [open("views/compare.py", { label: "Compare these", banks: rows.map((b) => b.n) })] : [])], ask: [`Tell me about ${rows[0].n}`] };
    };

    const best = (q, kind) => {
      const list = (kind ? D.banks.filter((b) => b.g === kind) : D.banks);
      const line = (k) => { const r = ORDER(k, M[k][3] === "low", list)[0]; return r ? row(`${{ sharpe: "Best return for its risk", risk: "Calmest share", roe: "Most profitable (ROE)", pb: "Cheapest (P/B)", dy: "Highest dividend yield", cap: "Largest" }[k]}`, `${esc(r.n)}<br><small>${M[k][2](r[k])}</small>`) : ""; };
      return { html: `There is no single best ${kind ? kind.toLowerCase() + " " : ""}bank: it depends on what you want.${table(["sharpe", "risk", "roe", "pb", "dy", "cap"].map(line))}<small>Return and risk cover the last ${span}. Cheap can mean troubled, so look at more than one line. This is not investment advice.</small>`, go: [open("views/verdict.py", { label: "Get a mix that fits you" }), open("views/screener.py")], ask: ["Which bank is the safest?", "Highest dividend yield"] };
    };

    const tour = () => ({ html: `AXIOM helps you study India's ${D.banks.length} listed banks in five steps:<ol><li><b>Meet the banks</b>: Screener, Compare, Risk</li><li><b>Move together</b>: Shocks, ARDL</li><li><b>Look ahead</b>: Forecasting, Machine Learning</li><li><b>Invest</b>: Planner, Portfolio, Algo Trading, Calculator</li><li><b>Decide</b>: Final Verdict, with a report to download</li></ol>Start by picking 2 or more banks on the home page. Or ask me anything as you go.`, go: [open("views/screener.py", { label: "Start with the Screener" }), open("views/compare.py")], ask: ["How do I compare two banks?", "Which bank is the safest?", "How do I download a report?"] });

    const grew = (b, amount, y) => {
      const r = y === 1 ? b.r1 : b.r5, full = y === 1 ? 1 : b.y;
      if (!has(r)) return null;
      const end = amount * (1 + r) ** full;
      return { html: `${inr(amount)} put in <b>${esc(b.n)}</b> ${full < y - .1 ? `when it listed about ${num(full, 1)} years ago` : `${years(y)} ago`} would be about <b>${inr(end)}</b> now (${pct(r, 1, true)} a year). Dividends are counted; taxes and charges are not.`, go: [open("views/calculator.py")], ask: [`Is ${b.n} risky?`] };
    };

    const other = (text) => {
      const name = topic(text).replace(/^\s*(should|can|do|shall|may|will) (i|we|you) /i, "").replace(/\b(buy|sell|invest|good|latest|current|today'?s?|live|shares?|stocks?|price|prices|rate|value|of|the|is|what|now|today|target|in|nse|bse)\b/gi, " ").replace(/[^\w\s&.-]/g, " ").replace(/\s+/g, " ").trim();
      return { html: `AXIOM covers India's ${D.banks.length} listed <b>banks</b> only${name ? `, so I don't have figures for <b>${esc(name)}</b>` : ""}. ${name ? "You can look it up on Yahoo Finance." : "Name a bank, for example <b>price of SBI</b>."}`, go: name ? [{ label: `Find ${name.slice(0, 24)} on Yahoo`, url: "https://finance.yahoo.com/lookup/?s=" + encodeURIComponent(name) }] : [], ask: ["Price of SBI", "Top gainers today"] };
    };

    const HI = /^ (hi+|hello+|hey+|hii+|namaste|namaskar|good (morning|afternoon|evening)|yo|hola|sup)( (there|bot|axiom|axi|buddy|friend))? $/;
    const START = ["Which bank is the safest?", "Compare HDFC and ICICI", "How do I use this website?", "What is NPA?"];

    /** The answer to `text`. `last` remembers the banks and measure of the previous question. */
    function answer(text, last = {}) {
      const q0 = clean(text);
      if (!q0.trim()) return { html: "Type a question and I'll do my best.", ask: START };
      if (HI.test(q0)) return { html: "Hi! I'm <b>Axi</b>. Ask me about any listed Indian bank, a money term, or how to use this website.", ask: START };
      if (/^ (thanks?|thank you|thx|ok(ay)? thanks?|great|nice|cool|awesome|got it|ok(ay)?|perfect|good)( .{0,14})? $/.test(q0)) return { html: "Happy to help! Ask me anything else.", ask: START.slice(0, 2) };
      if (/^ (yes|no|yeah|yep|nope|sure|hmm+|okay) $/.test(q0)) return { html: "Tell me what you would like to know. You can name a bank, a money term or a page.", ask: START };
      if (/^ (bye|goodbye|see you|good night)/.test(q0)) return { html: "Bye! I'll be right here in the corner." };
      if (/who are you|your name|are you (a |an )?(bot|human|real|ai|robot|chatgpt)|what (are|can) you( do| help)?\b/.test(q0)) return { html: "I'm <b>Axi</b>, AXIOM's helper bot. I answer from the app's own bank figures and explanations, and look other topics up on Wikipedia. I can compare banks, explain terms, rank banks on a measure and show you around the site. I am a program, not a person or a financial adviser.", ask: START };
      if (/^ (help|start|menu|options?) $/.test(q0)) return tour();

      let [names, q] = banksIn(q0);
      if (/\b(my|chosen|picked|selected) (\w+ )?banks?\b/.test(q) && !/\b(in|with) my bank\b|my bank (account|deposit|balance)/.test(q)) {
        if (D.picks.length) names = names.concat(D.picks);
        else if (!names.length && /\bbanks\b/.test(q)) return { html: "You haven't picked any banks yet. On the <b>home page</b>, use <b>Banks to compare</b>, or name them here: <b>compare SBI, HDFC and Axis</b>.", go: [open("views/home.py")], ask: ["Compare HDFC and ICICI"] };
      }
      if (/\b(your|our|the) group('?s)? banks\b/.test(q)) names = names.concat(Object.keys(D.health.banks));
      names = [...new Set(names)].filter((n) => by[n]);
      let k = measure(q);
      if (/\bCAR\b/.test(text)) k = "car";
      const odd = k === "car" ? [] : foreign(q);
      // "Capital of Karnataka" is about the state, not Karnataka Bank
      if (names.length && odd.length + (/\bcapital of\b/.test(q0) ? 1 : 0) && !k && PLACE.test(q0) && !/\b(banks?|shares?|stocks?|nse|invest\w*|buy|sell)\b/.test(q0) && names.every((n) => !by[n].t.toLowerCase().split(" ").some((t) => q0.includes(` ${t} `)))) return { wiki: text.trim(), keep: last };
      const kind = kindIn(q), first = (list) => list.find(([re]) => re.test(q0));
      const site = /\b(website|site|app|axiom|page|button|click|screen|menu|tab|download|install)\b/.test(q0);

      // Follow-ups: "what about its ROE?", "and Axis?"
      const follow = /\b(it|its|it's|them|they|their|that|this|same|also)\b|^ (and|what about|how about|or) /.test(q0);
      if (!names.length && k && follow && !site && (last.banks || []).length) names = last.banks;
      else if (!names.length && follow && !k && !site && (last.banks || []).length && /\b(buy|sell|invest|good|bad|better|risky|worth|future|predict|forecast|news|more)\b/.test(q0)) names = last.banks;
      else if (!names.length && D.here && /\bthis (bank|share|stock)\b/.test(q0) && by[D.here]) names = [D.here];
      if (names.length === 1 && !k && last.k && /^ (and|what about|how about)\b/.test(q0) && q.trim().split(" ").length <= 4) k = last.k;
      if (names.length === 1 && /^ (compare|vs|versus)|\b(compare|with|against|versus|vs)\b/.test(q0) && (last.banks || []).length && follow && !last.banks.includes(names[0])) names = [last.banks[0], names[0]];
      const out = (a) => ({ ...a, keep: { banks: names.length ? names : last.banks, k: k || (names.length ? undefined : last.k) } });

      // Money already invested: "if I put 10,000 in SBI 5 years ago"
      const cash = q0.match(/(?:₹|rs\.? ?|inr ?)?(\d[\d,]*(?:\.\d+)?) ?(k|thousand|lakhs?|lacs?|crores?|cr)?\b(?! ?(?:years?|yrs?|months?|days?|banks?|%|percent))/);
      const amount = cash ? Number(cash[1].replace(/,/g, "")) * ({ k: 1e3, t: 1e3, l: 1e5, c: 1e7 }[(cash[2] || "")[0]] || 1) : 0;
      if (names.length === 1 && amount >= 100 && /ago|invested|had (put|bought)|would|grown?|worth|become/.test(q0)) {
        const y = (q0.match(/(\d+|one|five|a|last) ?(years?|yrs?)/) || [])[1], n = { one: 1, a: 1, last: 1, five: 5 }[y] || Number(y || 5);
        const a = [1, 5].includes(n) && grew(by[names[0]], amount, n);
        return out(a || { html: `The <b>Calculator</b> works that out for the period and amount you choose, monthly or all at once.`, go: [open("views/calculator.py")] });
      }

      // Using the website, when the question is clearly about it
      const titled = D.pages.find((p) => p.t.length > 4 && q0.includes(` ${p.t.toLowerCase().replace(/ \(.*/, "")} `));
      if (titled && !names.length && /\b(page|section|tab|work|use|used|open|find|where)\b/.test(q0)) return out({ html: `<b>${esc(titled.t)}</b>: ${esc(titled.x)} There is a "How this works" section at the bottom of the page.`, go: [open(titled.p)] });
      const help = first(HELP);
      const how = /\bhow (do|can|to|does|should)\b|\bwhere\b|\bcan i\b|\bi (want|need) to\b|\bunable\b|\bnot able\b/.test(q0);
      // "Which page is for SIP?": the page whose keywords match best
      const wanted = () => {
        const w = q0.split(/[^a-z0-9&/-]+/).filter((x) => x.length > 2 && !/^(which|what|where|page|the|for|can|see|find|section|tab|step|does|how|use|get|this|that|website|site|app|axiom|all|are|there|and|about|you|have)$/.test(x));
        const best = D.pages.map((p) => [w.filter((x) => ` ${p.t} ${p.k} ${p.x} `.toLowerCase().split(/[^a-z0-9&/-]+/).includes(x)).length, p]).sort((a, b) => b[0] - a[0])[0];
        return best && best[0] && /\b(which|where|what)\b.*\b(page|section|tab|find|see|step)/.test(q0) ? { html: `That is on <b>${esc(best[1].t)}</b>: ${esc(best[1].x)}`, go: [open(best[1].p)] } : null;
      };
      const helped = (h) => h[1] === null ? wanted() || tour() : { html: fill(h[1]), go: h[2] ? [open(h[2])] : [], ask: ["How do I use this website?", "Which bank is the safest?"] };
      const fact = first(FACTS), told = (f) => ({ html: fill(f[1]), go: f[2] ? [open(f[2])] : [], ask: START.slice(0, 2) });
      if (help && !names.length && (site || (how && !fact && !odd.length))) return out(helped(help));

      // One or more banks
      if (names.length) {
        if (names.length > 1) return out(compare(names.slice(0, D.most), k));
        const b = by[names[0]];
        if (/\bshould (i|we)|\b(buy|sell|hold)\b|worth (it|buying|investing)|good (investment|buy|stock|share|bank)|(is|are) .*(good|bad)\b|recommend|\binvest\b/.test(q0)) return out(should(b));
        if (/predict|forecast|future|next (week|month|year|day)|tomorrow|will .*(go|rise|fall|increase|reach|up|down)|2027|2028|2030/.test(q0)) return out({ html: `Nobody can know where <b>${esc(b.n)}</b>'s share goes next. <b>Forecasting</b> shows nine models' estimates and how often each was right before; <b>Machine Learning</b> judges up or down for the next day.${has(b.tp) ? ` For another view, analysts' average target is ${rs(b.tp)} against ${rs(b.p)} now.` : ""}`, go: [open("views/forecast.py", D.picks.length ? { banks: [...new Set([b.n, ...D.picks])].slice(0, D.most) } : {}), open("views/ml.py")], ask: [`Is ${b.n} risky?`] });
        if (b.n === "YES Bank" && /crisis|moratorium|story|history|rana|collapse|2020|what happened|scam/.test(q0)) return out({ html: "In March 2020 the RBI put <b>YES Bank</b> under a moratorium after bad loans piled up, and a group of banks led by SBI put in fresh money. Shareholders lost most of their value. The story page walks through it in ten moments.", go: [open("views/story.py", { label: "Read YES Bank's story" })] });
        if (/\b(news|why)\b|reason|happen/.test(q0)) {
          const rel = b.c - D.index.c;
          return out({ html: `<b>${esc(b.n)}</b> moved ${colour(b.c, pct(b.c, 2, true))} on ${esc(D.day)}, against ${pct(D.index.c, 2, true)} for Bank Nifty. ${Math.abs(rel) < .01 ? "So it moved roughly with the whole sector." : `So ${pct(Math.abs(rel), 1)} of ${rel > 0 ? "extra gain" : "extra fall"} was the bank's own.`} I don't read news, so for the reason see the headlines on Yahoo Finance.`, go: [{ label: "News on Yahoo Finance", url: `https://finance.yahoo.com/quote/${encodeURIComponent(b.t)}.NS/news/` }, profile(b.n)] });
        }
        if (/results?|quarter|ex-?dividend|earnings date/.test(q0) && !k) return out({ html: `The next results and dividend dates for <b>${esc(b.n)}</b> are on its profile page, when Yahoo Finance has them.`, go: [profile(b.n)] });
        if (/ifsc|customer care|helpline|toll ?free|branch|net ?banking|login|atm\b|open (an )?account|credit card|(home|car|personal|education) loan|kyc/.test(q0)) return out({ html: `That is a question for <b>${esc(b.n)}</b> itself: please use its official website or app. AXIOM covers the bank's shares and finances, not its accounts or services. Never share your PIN, OTP or password with anyone, including a chatbot.`, go: [profile(b.n)] });
        if (/\b(ceo|md|chairman|chairperson|founder|founded|head ?quarters?|head office|owner|owns|employees|established|started|based)\b/.test(q0)) return { wiki: b.n, src: b.n, facts: about(b).html, keep: { banks: names } };
        if (k) return out({ ...oneMeasure(b, k), src: b.n, open: odd.length >= 2 });
        if (odd.length || q.trim().split(" ").filter((w) => !/^(bank|banks|the|of|in|a|an|about|tell|me|what|is|how|show|give|details?|info(rmation)?|on|for|share|shares|stock|stocks|ltd|limited|please|explain|analysis|analyse|analyze|profile|and|i|want|to|know|doing|which|who|kind|type|good|overview|summary|does|do|with|compare|check|more|can|you|its|it)$/.test(w) && w).length >= 3) {
          return out({ ...about(b), html: `I'm not sure about that part, but here is what I have.<br>${about(b).html}`, facts: about(b).html, src: b.n, open: true });
        }
        return out(about(b));
      }

      // No bank named
      if (k && /\b(average|median|typical|normal)\b/.test(q0) && has(median(k)) && !["p", "range", "up"].includes(k)) return out({ html: `The middle bank's ${M[k][1]} is <b>${M[k][2](median(k))}</b>: half of the banks are above it and half below. ${note(k)}`, go: [open("views/screener.py")], ask: [`What is ${M[k][1]}?`] });
      if (/(one|a|another) bank (falls?|crash\w*|fails?|drops?)|spread|contagion|affect(s|ed)? other|react/.test(q0)) return out({ html: "<b>Shocks</b> answers that: pick a bank, make it fall, and see how the others usually react over the next 10 days, based on how they have moved together.", go: [open("views/shocks.py")], ask: ["What is a VAR model?"] });
      const asks = /\b(which|what|who|whose|list|show|top|best|highest|lowest|most|least|safest|cheapest|biggest|largest|smallest|worst|riskiest|gainers?|losers?|rank\w*|strongest|weakest)\b/.test(q0);
      const ranks = /\b(which|top|best|highest|lowest|most|least|safest|cheapest|cheap|biggest|largest|smallest|worst|riskiest|gainers?|losers?|rank\w*|strongest|weakest|bottom|high|low|calmest|good)\b/.test(q0) && !/^ (what is|what are|explain|define|meaning of|what does)\b.*\b(a|an)\b/.test(q0);
      const few = Number((q0.match(/\btop (\d+)\b|\b(\d+) (?:best|safest|cheapest|biggest|largest|banks)/) || []).slice(1).find(Boolean) || 5);
      const count = Math.max(1, Math.min(few, 10));
      if (/how many banks|list (of )?(all )?(the )?(\w+ ){0,3}banks|(all|which|what) (the )?(\w+ ){0,3}banks (are|do you|does|can|listed|available|covered)/.test(q0) && !k) {
        const list = kind ? D.banks.filter((b) => b.g === kind) : D.banks;
        return out({ html: `AXIOM covers <b>${list.length}</b> ${kind ? { Private: "private", Government: "government", "Small finance": "small finance and payments" }[kind] : "listed Indian"} banks: ${list.map((b) => esc(b.n)).join(", ")}.`, go: [open("views/screener.py")] });
      }
      if (/(how|what).*(is|did|was|about).*(the )?(market|bank ?nifty|sector|banks)( doing| do| perform\w*)?( today| now| yesterday)?|bank ?nifty( today| now| level| price)?/.test(q0) && !fact && (!k || k === "c" || k === "p" || k === "ret") && /market|nifty|sector|banks (doing|today|do)/.test(q0)) {
        const up = D.banks.filter((b) => b.c > 0).length, s = ORDER("c", false, D.banks);
        return out({ html: `On <b>${esc(D.day)}</b>, Bank Nifty ${D.trading ? "is at" : "closed at"} <b>${num(D.index.p)}</b>, ${colour(D.index.c, pct(D.index.c, 2, true))}. ${up} of ${D.banks.length} bank shares ${D.trading ? "are up so far" : "rose"}.${table([row("Best", `${esc(s[0].n)} ${colour(s[0].c, pct(s[0].c, 2, true))}`), row("Worst", `${esc(s[s.length - 1].n)} ${colour(s[s.length - 1].c, pct(s[s.length - 1].c, 2, true))}`)])}`, go: [open("views/home.py", { label: "See the movers" })], ask: ["Top gainers today", "Top losers today"] });
      }
      if (/\b(cheap(est)?|undervalued|expensive|overvalued)\b/.test(q0) && (!k || k === "p")) k = "pb";
      const bankish = /\bbanks?\b|\bshares?\b|\bstocks?\b|gainers?|losers?/.test(q0) || kind;
      if (odd.length && !bankish && !fact && !site) return { wiki: text.trim(), keep: last };  // another subject
      if (k && k !== "p" && k !== "range" && ranks && (bankish || !/^ (what is|what are|explain|define)\b/.test(q0))) { const a = ranking(q0, k, kind, count); if (a) return out(a); }
      if (!/\b(phone|mobile|laptop|bike|house|flat|gold|insurance)\b/.test(q0) && /tell me .*(tip|buy)|which .*(buy|invest)|what (should|to) .*(buy|invest)|\bbest\b.*\b(banks?|stocks?|shares?|invest\w*)\b|good banks?|recommend|suggest.*(banks?|stocks?|shares?)|\b(top|strongest) (\d+ )?(\w+ )?banks?\b/.test(q0)) return out(best(q0, kind));
      if (amount >= 500 && /invest|put|split|allocate|spend|have/.test(q0)) return out({ html: `With ${inr(amount)}, open the <b>Invest Planner</b>: type the amount, choose how many banks and how to split it, and it gives you a list of shares to consider. Keep money you may need soon out of shares.`, go: [open("views/planner.py")], ask: ["What is a SIP?", "Which bank is the safest?"] });
      if (fact) return out({ ...told(fact), open: odd.length >= 2 || /\b(19|20)\d\d\b/.test(q0) });
      if (help) return out(helped(help));

      if (odd.length && k !== "p" && /\b(share|stock)s?\b/.test(q0) && /\b(buy|sell|target|invest in)\b/.test(q0)) return out({ ...other(text), open: true });
      if (k === "p" || (/\b(share|stock)s?\b/.test(q0) && /\b(price|buy|sell|target|quote|invest in)\b/.test(q0))) return out(other(text));

      // What a word means: the app's measures first, then its models, trading rules and pages
      const words = q0.replace(/\b(what|is|are|the|a|an|does|do|mean|means|meaning|of|explain|define|definition|tell|me|about|please|by|in|simple|words|how|to|calculate|calculated|formula|for|work|works|test|model|ratio|can|you|i|understand)\b/g, " ").replace(/\s+/g, " ").trim();
      const flat = (s) => s.toLowerCase().replace(/[^a-z0-9]+/g, "");
      const score = (t) => { const key = flat(words); if (!key) return 0; const parts = t.t.toLowerCase().split(/[^a-z0-9&%]+/).map(flat).filter(Boolean); return flat(t.t) === key ? 5 : parts.includes(key) ? 4 : key.length > 3 && flat(t.t).includes(key) ? 3 : 0; };
      const term = D.terms.map((t) => [score(t), t]).filter(([s]) => s).sort((a, b) => b[0] - a[0])[0];
      const isVar = /\bvar\b|value at risk/.test(q0);
      if (isVar) { const t = D.terms.filter((x) => /Value at Risk \(VaR\)|VAR model/.test(x.t)); return out({ html: `Two things share this name:<br>` + t.map((x) => `<b>${esc(x.t)}</b>: ${esc(x.x)}`).join("<br><br>"), go: t.map((x) => open(x.p)) }); }
      if (term && !(k && term[0] < 5)) return out({ html: `<b>${esc(term[1].t)}</b>: ${esc(term[1].x)}${term[1].r ? `<br><small>How to read it: ${esc(term[1].r)}</small>` : ""}`, go: [open(term[1].p)] });
      const rule = D.rules.find((r) => flat(words) && (flat(r.t) === flat(words) || flat(r.t).startsWith(flat(words)) && words.length > 2));
      if (rule) return out({ html: `<b>${esc(rule.t)}</b> (trading rule): ${esc(rule.x)}`, go: [open("views/algo.py")] });
      if (k) { const only = q.trim().split(" ").length <= 9 || /^ (what|explain|define|meaning)/.test(q0); if (only) return out(define(k)); }
      if (/\bbanks?\b/.test(q0) && ranks && asks && !/world|usa|america|history|invent/.test(q0)) return out({ ...best(q0, kind), open: odd.length >= 1 });
      const key = words.split(" ").filter((w) => w.length > 3);
      const page = key.length && key.length <= 4 && D.pages.find((p) => key.some((w) => p.t.toLowerCase().split(/\W+/).includes(w) || (site || how) && ` ${p.k} `.includes(` ${w} `)));
      if (page) return out({ html: `<b>${esc(page.t)}</b>: ${esc(page.x)}`, go: [open(page.p)] });
      return { wiki: text.trim(), keep: last };
    }
    return { answer, START };
  }

  // ------------------------------------------------------------ anything else: Wikipedia
  // Only the words of the question are sent. Tries the topic as an article's name first, then a search.
  const topic = (s) => s.replace(/[?!.]+\s*$/, "").replace(/^\s*(please\s+)?(can you |could you )?(tell me |explain |define |describe )?(about )?((what|who|where|when|which|why|how)('s| is| are| was| were| does| do| did)?\s+)?(the |a |an )?/i, "").replace(/\s+(mean|means)$/i, "").trim() || s;
  const api = (p) => "https://en.wikipedia.org/w/api.php?origin=*&format=json&action=query&prop=extracts|info|pageprops&inprop=url&exintro=1&explaintext=1&exsentences=3&exlimit=3&ppprop=disambiguation&redirects=1&" + p;
  async function wiki(text, get) {
    const t = topic(text), none = { html: "I couldn't find an answer to that. I know Indian bank shares, money terms and this website best. Try one of these:", ask: ["Which bank is the safest?", "How do I use this website?", "What is NPA?"] };
    const pages = async (p) => Object.values(((await get(api(p))).query || {}).pages || {}).filter((x) => x.extract && x.missing === undefined && !(x.pageprops && "disambiguation" in x.pageprops));
    try {
      const titled = t.split(/\s+/).length <= 5 ? await pages("titles=" + encodeURIComponent(t[0].toUpperCase() + t.slice(1))) : [];
      const list = titled.length ? titled : (await pages("generator=search&gsrlimit=3&gsrsearch=" + encodeURIComponent(t))).sort((a, b) => a.index - b.index);
      if (!list.length) return none;
      const x = list[0], short = x.extract.length > 520 ? x.extract.slice(0, 520).replace(/\s+\S*$/, "") + "…" : x.extract;
      return { html: `${titled.length ? "" : "That's outside what I know, so here is the closest Wikipedia article.<br><br>"}<b>${esc(x.title)}</b>: ${esc(short)}<br><small>From Wikipedia. It may not answer your exact question.</small>`, go: list.slice(0, 3).map((p) => ({ label: p === x ? "Read more" : p.title, url: p.fullurl })) };
    } catch (e) { return { ...none, html: "I couldn't look that up just now (no connection to Wikipedia). I can still answer questions on banks, money terms and this website." }; }
  }

  // Text for the AI to answer from: the parts of the best Wikipedia articles that match the question, and their fact boxes.
  // One request per question, because Wikipedia limits how many a visitor can make
  const API = "https://en.wikipedia.org/w/api.php?origin=*&format=json&action=query&redirects=1&";
  const BOX = /^(key_people|founders?|founded|foundation|established|formation|hq_location|headquarters|location|num_employees|owners?|capital_?type|seat|parent|incumbent|incumbentsince|leader_name\d?|leader_title\d?|capital|largest_city|population\w*|currency|area_km2|winners?|champions?|author|director|inventor|birth_date|death_date|office|term_start|ceo|chairman|president|captain|coach|released?|height|length|predecessors?|successor|merged_into|fate)$/;
  const flatten = (s) => {
    s = s.replace(/<!--[\s\S]*?-->/g, "").replace(/<ref[^>]*\/>/gi, "").replace(/<ref[\s\S]*?<\/ref>/gi, "").replace(/\[\[(?:File|Image):[^\]]*\]\]/gi, "").replace(/\[\[(?:[^\]|]*\|)?([^\]]*)\]\]/g, "$1");
    for (let i = 0; i < 5 && /\{\{/.test(s); i++) s = s.replace(/\{\{([^{}]*)\}\}/g, (_, x) => { const p = x.split("|"); return p.length < 2 ? "" : p.slice(1).filter((y) => !/^\s*(df|mf|class|style|\w+_style)\s*=/.test(y)).map((y) => y.trim()).join(", "); });
    return s;
  };
  const unwiki = (s) => {
    return s.replace(/<br\s*\/?>/gi, ", ").replace(/<[^>]+>/g, "").replace(/'{2,}/g, "").replace(/&nbsp;/g, " ").replace(/[\s*]+/g, " ").replace(/(, )+/g, ", ").replace(/^[, ]+|[, ]+$/g, "").trim();
  };
  const box = (raw) => { const at = raw.search(/\{\{\s*infobox/i); if (at < 0) return ""; return flatten(raw.slice(at + 2)).split(/\n\s*\|\s*(?=[\w ]+=)/).slice(1).map((l) => { const i = l.indexOf("="), k = l.slice(0, i).trim().toLowerCase(); if (!BOX.test(k) || /^population_?(as_of|demonym|density|blank|rural|urban|footnotes|rank|est)/.test(k)) return ""; const v = unwiki(l.slice(i + 1).split(/\n\}\}/)[0]); return v ? `${k.replace(/_/g, " ")}: ${v.slice(0, 220)}` : ""; }).filter(Boolean).join("; ").slice(0, 800); };
  const STOP = new Set("what who when where which why how the and for are was were has have had did does can could would should its with from that this about into than then them they their tell explain please between much many bank banks india indian".split(" "));
  async function sources(text, get, title) {
    try {
      const from = title ? "titles=" + encodeURIComponent(title) : "generator=search&gsrlimit=2&gsrsearch=" + encodeURIComponent(topic(text).replace(/^(capital|population|currency|area)( city)? (of|in) (the )?/i, ""));
      const found = Object.values(((await get(API + "prop=revisions&rvprop=content&rvslots=main&" + from)).query || {}).pages || {}).filter((x) => x.revisions).sort((a, b) => (a.index || 0) - (b.index || 0));
      const words = [...new Set(text.toLowerCase().split(/[^a-z0-9]+/).filter((w) => w.length > 2 && !STOP.has(w)))].map((w) => w.replace(/(ers?|ing|ed|s)$/, "")).filter((w) => w.length > 2);
      const got = found.map((page) => {
        const raw = page.revisions[0].slots.main["*"] || "", start = raw.search(/\n'{3}/);
        const paras = flatten(raw.slice(Math.max(start, 0)).replace(/\{\|[\s\S]*?\n\|\}/g, "")).split(/\n+/).filter((x) => !/^\s*([=|!{}]|\[\[(File|Image|Category):)/i.test(x)).map(unwiki).filter((x) => x.length > 60 && !/\]\]$/.test(x) && (x.match(/ = /g) || []).length < 3);
        const best = paras.slice(1).map((x, i) => [words.filter((w) => x.toLowerCase().includes(w)).length, -i, x]).filter(([n]) => n).sort((a, b) => b[0] - a[0] || b[1] - a[1]).slice(0, title ? 4 : 2).map(([, , x]) => x.slice(0, 560));
        return `[${page.title}] ${[box(raw), (paras[0] || "").slice(0, 450), ...best].filter(Boolean).join(" / ")}`.slice(0, title ? 3000 : 1500);
      });
      return got.join("\n").slice(0, 3000);
    } catch (e) { return ""; }
  }
  return { make, wiki, sources, topic, esc };
})();
if (typeof module !== "undefined") module.exports = AXBrain;
