// AXIOM landing page: a WebGL hero, scroll storytelling and live bank data from Python.
export default function (component) {
  const { data, parentElement, setTriggerValue } = component;
  if (window.__ftCleanup) { try { window.__ftCleanup(); } catch (e) { /* already gone */ } }
  const D = typeof data === "string" ? JSON.parse(data) : data;
  if (!D || !D.banks) return;

  // ------------------------------------------------------------ helpers
  const PAL = ["#338ced", "#e76624", "#00a888", "#d28e05", "#e24d8b", "#0aac23"];
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
  const pct = (x, d = 1, sign = false) => (x == null || isNaN(x)) ? "–" :
    ((x < 0 ? "−" : sign ? "+" : "") + Math.abs(x * 100).toFixed(d) + "%");
  const inr = (x) => "₹" + Math.round(x).toLocaleString("en-IN");
  const inr2 = (x) => "₹" + x.toLocaleString("en-IN", { minimumFractionDigits: 2, maximumFractionDigits: 2 });
  const initials = (n) => n.replace(/&/g, "").split(/\s+/).filter((w) => w && !/^(of|and|bank)$/i.test(w)).slice(0, 2).map((w) => w[0]).join("").toUpperCase();
  const byName = Object.fromEntries(D.banks.map((b) => [b.n, b]));
  const ICON = {
    share: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>',
    linkedin: '<svg viewBox="0 0 24 24" fill="currentColor"><path d="M4.98 3.5a2.5 2.5 0 1 1 0 5 2.5 2.5 0 0 1 0-5zM3 9.5h4V21H3zM9.5 9.5h3.8v1.6h.1c.5-.9 1.8-1.9 3.7-1.9 4 0 4.7 2.6 4.7 6V21h-4v-5.1c0-1.2 0-2.8-1.7-2.8s-2 1.3-2 2.7V21h-4z"/></svg>',
    mail: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><rect x="3" y="5" width="18" height="14" rx="2.5"/><path d="M3.5 7l8.5 6 8.5-6"/></svg>',
    cap: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M2.5 9 12 4.5 21.5 9 12 13.5z"/><path d="M6.5 11v4.5c1.5 1.6 3.5 2.4 5.5 2.4s4-.8 5.5-2.4V11"/></svg>',
    arrow: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12h14M13 6l6 6-6 6"/></svg>',
    lens: '<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 120 120" fill="none"><mask id="axr-m"><rect width="120" height="120" fill="#fff"/><path d="M48 84 59 72 69 79 101 42" fill="none" stroke="#000" stroke-width="19" stroke-linejoin="round" stroke-linecap="round"/></mask><g mask="url(#axr-m)"><path class="axr-a" pathLength="100" d="M20 102 58 20 96 102" fill="none" stroke="#f1f2ff" stroke-width="12" stroke-linejoin="round" stroke-linecap="round"/></g><path class="axr-b" pathLength="100" d="M48 84 59 72 69 79 101 42" fill="none" stroke="#d7ff3f" stroke-width="8" stroke-linejoin="round" stroke-linecap="round"/><circle class="axr-c" cx="101" cy="42" r="8.5" fill="#d7ff3f"/></svg>',
    spark: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round"><path d="M12 2.5v6M12 15.5v6M2.5 12h6M15.5 12h6M5.3 5.3l4.2 4.2M14.5 14.5l4.2 4.2M5.3 18.7l4.2-4.2M14.5 9.5l4.2-4.2"/></svg>',
    phone: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="6.5" y="2.5" width="11" height="19" rx="2.5"/><path d="M10.5 18.5h3"/></svg>',
    desk: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><rect x="2.5" y="4" width="19" height="13" rx="2"/><path d="M8 21h8M12 17v4"/></svg>',
    home: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linejoin="round"><path d="M3 11l9-7 9 7v9a1 1 0 0 1-1 1h-5v-6H9v6H4a1 1 0 0 1-1-1z"/></svg>',
    orbit: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><circle cx="12" cy="12" r="3"/><ellipse cx="12" cy="12" rx="10" ry="4.5" transform="rotate(-30 12 12)"/></svg>',
    chart: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="M3 20h18M5 16l4-5 4 3 6-8"/></svg>',
    route: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" stroke-linecap="round"><circle cx="6" cy="18" r="2.5"/><circle cx="18" cy="6" r="2.5"/><path d="M8.5 18H15a3 3 0 0 0 0-6H9a3 3 0 0 1 0-6h6.5"/></svg>',
    coins: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8"><ellipse cx="9" cy="7" rx="6" ry="3"/><path d="M3 7v5c0 1.7 2.7 3 6 3s6-1.3 6-3V7"/><path d="M9 15v3c0 1.7 2.7 3 6 3s6-1.3 6-3v-5c0-1.7-2.7-3-6-3"/></svg>',
    x: '<svg viewBox="0 0 24 24" width="14" height="14" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><path d="M6 6l12 12M18 6L6 18"/></svg>',
    search: '<svg viewBox="0 0 24 24" width="16" height="16" fill="none" stroke="currentColor" stroke-width="2"><circle cx="11" cy="11" r="7"/><path d="M20 20l-3.5-3.5"/></svg>',
  };
  const LOGO = (k) => ICON.lens.replace(/axr-m/g, "axr-m" + k);  // the AXIOM mark; each copy needs its own mask id
  const PAGE_ICON = { "Compare Banks": "orbit", "Risk Forecast": "chart", "Shocks (VAR)": "route", "ARDL": "chart",
    "Forecasting": "chart", "Machine Learning": "spark", "Portfolio": "coins", "Algo Trading": "chart",
    "Calculator": "coins", "Final Verdict": "route" };

  // The market heat map: one tile per bank, sized by market value and coloured by the day's move
  function squarify(items, x, y, w, h) {
    const out = [];
    let rest = items.slice();
    while (rest.length) {
      const short = Math.min(w, h);
      const worst = (r) => { const s = r.reduce((t, z) => t + z.a, 0), mx = Math.max(...r.map((z) => z.a)), mn = Math.min(...r.map((z) => z.a));
        return Math.max(short * short * mx / (s * s), (s * s) / (short * short * mn)); };
      const row = [rest[0]];
      let i = 1;
      while (i < rest.length && worst([...row, rest[i]]) <= worst(row)) { row.push(rest[i]); i++; }
      const s = row.reduce((t, z) => t + z.a, 0);
      if (w >= h) { const cw = s / h; let cy = y; row.forEach((r) => { const rh = r.a / cw; out.push({ ...r, x, y: cy, w: cw, h: rh }); cy += rh; }); x += cw; w -= cw; }
      else { const rh = s / w; let cx = x; row.forEach((r) => { const rw = r.a / rh; out.push({ ...r, x: cx, y, w: rw, h: rh }); cx += rw; }); y += rh; h -= rh; }
      rest = rest.slice(i);
    }
    return out;
  }
  function drawHeat() {
    const box = $(".heatmap");
    if (!box) return;
    const W = box.clientWidth, H = phone ? 560 : 440;
    box.style.height = H + "px";
    const caps = D.caps || {};
    const live = D.banks.filter((b) => b.c != null && !isNaN(b.c));
    const weight = (b) => Math.pow(caps[b.n] || 2000, 0.55);
    const total = live.reduce((t, b) => t + weight(b), 0);
    const items = live.map((b) => ({ b, a: weight(b) / total * W * H })).sort((p, q) => q.a - p.a);
    const tint = (c) => { const k = Math.min(Math.abs(c) / 0.04, 1);
      return c >= 0 ? `rgba(83,197,86,${(0.1 + k * 0.7).toFixed(2)})` : `rgba(255,123,123,${(0.1 + k * 0.7).toFixed(2)})`; };
    box.innerHTML = squarify(items, 0, 0, W, H).map((t) => {
      const big = t.w > 92 && t.h > 46, mid = t.w > 46 && t.h > 30;
      const label = big ? esc(t.b.n.replace(/ Bank$/, "")) : mid ? esc(t.b.t || initials(t.b.n)) : "";
      return `<a class="ht" data-go="${esc(D.profile)}" data-bank="${esc(t.b.n)}" title="${esc(t.b.n)}: ${pct(t.b.c, 2, true)}"
        style="left:${t.x.toFixed(1)}px;top:${t.y.toFixed(1)}px;width:${t.w.toFixed(1)}px;height:${t.h.toFixed(1)}px;background:${tint(t.b.c)}">
        ${label ? `<b>${label}</b>` : ""}${mid ? `<em>${pct(t.b.c, 1, true)}</em>` : ""}</a>`;
    }).join("");
  }

  // Start here: what the site is, what it is not, and the three moves to use it
  function howBlock() {
    const verdict = (D.pages[D.pages.length - 1] || {}).p || "";
    const move = (n, title, text, button) => `<div class="howcard"><span class="hown">${n}</span><h3>${title}</h3><p>${text}</p>${button}</div>`;
    const tick = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M5 12.5l4.5 4.5L19 7"/></svg>';
    return `<section class="block how" id="ft-how"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">Start here</div><h2>What AXIOM <span class="it">does.</span></h2></div>
      <p>Find strong banks, understand the risks and test your plan before you invest.</p></div>
    <div class="howsteps" data-reveal>
      ${move("01", "Pick your banks", `Search by name, or ${isTouch ? "tap" : "click"} dots on the bank map. Choose 2 to ${MOST}.`,
        `<a class="howgo" href="#ft-universe">Pick banks ${ICON.arrow}</a>`)}
      ${move("02", "Follow the five steps", "Each step answers one question. Find them all in the <b>Menu</b> on the left.",
        `<a class="howgo" data-menu="0">Open the Menu ${ICON.arrow}</a>`)}
      ${move("03", "Make your call", "Get your own mix of banks and a report to download.",
        `<a class="howgo" data-go="${esc(verdict)}">See the Final Verdict ${ICON.arrow}</a>`)}
    </div>
    <div class="isnt" data-reveal>
      <div class="isbox yes"><h6>${tick}What it is</h6><ul>
        <li><b>A free study tool</b> for all ${D.banks.length} listed Indian banks.</li>
        <li><b>Live data.</b> Prices from Yahoo Finance, refreshed about every 10 minutes. Interest rates from the RBI.</li>
        <li><b>Real analysis, simple words.</b> Tap any ? to learn a term. <a class="inl" data-go="${esc(D.methods)}">See all methods</a></li>
        <li><b>A student project</b> by Group 6, NMIMS Bangalore.</li></ul></div>
      <div class="isbox no"><h6>${ICON.x}What it is not</h6><ul>
        <li><b>Not investment advice.</b> We provide data and insights to help you decide. The final decision is yours.</li>
        <li><b>Not a promise.</b> Historical returns do not guarantee future performance.</li>
        <li><b>Not a guarantee.</b> Our models provide estimates, not guaranteed outcomes.</li>
        <li><b>Not a broker.</b> You cannot buy or sell shares here.</li></ul></div>
    </div>
  </div></section>`;
  }

  // The last trading day: the best bank, the top risers and fallers, and how the whole market did
  function moversBlock() {
    const live = D.banks.filter((b) => b.c != null && !isNaN(b.c));
    if (live.length < 3) return "";
    const byDay = [...live].sort((a, b) => b.c - a.c), best = byDay[0];
    const up = live.filter((b) => b.c > 0.0005).length, down = live.filter((b) => b.c < -0.0005).length, flat = live.length - up - down;
    const avg = live.reduce((t, b) => t + b.c, 0) / live.length;
    const cls = (x) => (x >= 0 ? "up" : "down");
    const go = (b) => `data-go="${esc(D.profile)}" data-bank="${esc(b.n)}"`;
    const row = (b, i) => `<a class="mvrow" ${go(b)}><span class="mvrk">${i + 1}</span><div><b>${esc(b.n)}</b><span>${inr2(b.p)}</span></div><em class="${cls(b.c)}">${pct(b.c, 2, true)}</em></a>`;
    const losers = byDay.slice(-5).reverse();
    const traded = live.filter((b) => b.tv != null).sort((a, b) => b.tv - a.tv)[0];
    const week = live.filter((b) => b.c5 != null).sort((a, b) => b.c5 - a.c5)[0];
    const nearHigh = live.filter((b) => b.hi).sort((a, b) => b.p / b.hi - a.p / a.hi)[0];
    const s = best.s || [], W = 320, H = 86, line = sparkPath(s, W, H, 4);
    const chip = (label, b, value) => b ? `<a class="mvchip" ${go(b)}><span>${label}</span><b>${esc(b.n)}</b><em>${value}</em></a>` : "";
    return `<section class="block movers" id="ft-movers"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">Last trading day · ${esc(D.day || D.asof)}</div>
      <h2>${esc(best.n)} <span class="it">${best.c > 0 ? "led the day." : "held up best."}</span></h2></div>
      <p>How all ${live.length} listed banks closed on the last day the NSE was open, against ${esc(D.prev || "the day before")}. ${isTouch ? "Tap" : "Click"} any bank for its full profile.</p></div>
    ${D.fresh ? `<div class="fresh" data-reveal>${ICON.x.replace('width="14" height="14"', 'width="0" height="0"')}<span class="fi">i</span>${esc(D.fresh)}</div>` : ""}
    <div class="mv" data-reveal>
      <a class="mvbest" ${go(best)}>
        <div class="mvtag">${ICON.spark}Best performer</div>
        <div class="mvname"><b>${esc(best.n)}</b><span>NSE: ${esc(best.t || "")} · ${esc(best.g)}</span></div>
        <div class="mvbig ${cls(best.c)}">${pct(best.c, 2, true)}</div>
        <div class="mvprice">${inr2(best.p)} <span>closing price</span></div>
        ${line ? `<svg class="mvspark" viewBox="0 0 ${W} ${H}" preserveAspectRatio="none"><defs><linearGradient id="mvg" x1="0" y1="0" x2="0" y2="1"><stop offset="0" stop-color="#d7ff3f" stop-opacity=".28"/><stop offset="1" stop-color="#d7ff3f" stop-opacity="0"/></linearGradient></defs>
          <path d="${line}L${W - 4},${H}L4,${H}Z" fill="url(#mvg)"/><path class="draw" d="${line}" fill="none" stroke="#d7ff3f" stroke-width="2" vector-effect="non-scaling-stroke"/></svg>
          <div class="mvaxis"><span>60 trading days ago</span><span>Last close</span></div>` : ""}
        <div class="mvfacts"><span>5 days<b class="${cls(best.c5 || 0)}">${pct(best.c5, 1, true)}</b></span><span>1 year<b class="${cls(best.r1)}">${pct(best.r1, 1, true)}</b></span>
          ${best.hi ? `<span>52-week range<b>${inr2(best.lo)} – ${inr2(best.hi)}</b></span>` : ""}</div>
        <span class="mvopen">Open the full profile ${ICON.arrow}</span>
      </a>
      <div class="mvside">
        <div class="mvcard mvbreadth">
          <div class="mvbt"><b class="up">${up} rose</b><b class="down">${down} fell</b>${flat ? `<b>${flat} flat</b>` : ""}</div>
          <div class="mvbar"><i class="up" style="flex:${up}"></i>${flat ? `<i class="flat" style="flex:${flat}"></i>` : ""}<i class="down" style="flex:${down}"></i></div>
          <div class="mvavg">The average bank moved <b class="${cls(avg)}">${pct(avg, 2, true)}</b>. ${up > down ? "More banks rose than fell." : up < down ? "More banks fell than rose." : "Risers and fallers were even."}</div>
        </div>
        <div class="mvlists">
          <div class="mvcard"><h6>${ICON.chart}Top gainers</h6>${byDay.slice(0, 5).map(row).join("")}</div>
          <div class="mvcard"><h6 class="mvlose">${ICON.chart}Top losers</h6>${losers.map(row).join("")}</div>
        </div>
        <div class="mvchips" data-chips>
          ${chip("Most traded", traded, traded ? `₹${traded.tv.toLocaleString("en-IN")} cr` : "")}
          ${chip("Best over 5 days", week, week ? pct(week.c5, 1, true) : "")}
          ${chip("Closest to its 52-week high", nearHigh, nearHigh ? (nearHigh.p >= nearHigh.hi ? "At the high" : pct(nearHigh.p / nearHigh.hi - 1, 1, true)) : "")}
        </div>
      </div>
    </div>
    <div class="mheat" data-reveal>
      <div class="heathead"><div><b>The whole market on the day</b><span>Every listed bank. Bigger tile, bigger bank (market value, scaled so small banks stay visible). Colour shows the day's move.</span></div>
        <div class="heatkey"><i style="background:rgba(255,123,123,.8)"></i>−4%<i style="background:rgba(255,255,255,.08)"></i>0<i style="background:rgba(83,197,86,.8)"></i>+4%</div></div>
      <div class="heatmap"></div>
    </div>
  </div></section>`;
  }

  function teamBlock() {
    const T = D.team || {}, people = T.members || [];
    if (!people.length) return "";
    const initials = (n) => n.split(" ").filter(Boolean).map((w) => w[0]).slice(0, 2).join("").toUpperCase();
    const isMail = (v) => /@/.test(v || "");
    const link = (href, icon, label, ext) => `<a class="tlink" href="${esc(href)}" ${ext ? 'target="_blank" rel="noopener"' : ""} aria-label="${esc(label)}" title="${esc(label)}">${icon}</a>`;
    // The address itself is on the card, so it can be read and copied even where no mail app is set up.
    // On a computer it opens a new Gmail message; on a phone, the mail app.
    const mailRow = (addr, icon, label) => !isMail(addr) ? "" : `<div class="tmail"><a href="${isTouch ? "mailto:" + esc(addr)
      : "https://mail.google.com/mail/?view=cm&fs=1&to=" + encodeURIComponent(addr)}" target="${isTouch ? "_top" : "_blank"}" rel="noopener" title="${esc(label)}">${icon}<span>${esc(addr)}</span></a>
      <button type="button" data-copy="${esc(addr)}" aria-label="Copy ${esc(addr)}">Copy</button></div>`;
    const card = (m) => {
      const links = [
        m.linkedin ? link(m.linkedin.startsWith("http") ? m.linkedin : "https://" + m.linkedin, ICON.linkedin, `${m.name} on LinkedIn`, true) : "",
      ].join("");
      const mails = [mailRow(m.email, ICON.mail, `Email ${m.name}`),
        isMail(m.college) ? mailRow(m.college, ICON.cap, `Email ${m.name} at college`) : ""].join("");
      const id = m.college && !isMail(m.college) ? `<span class="tid">${esc(m.college)}</span>` : "";
      return `<div class="tcard"><span class="tav">${esc(initials(m.name))}</span>
        <div class="tinfo"><b>${esc(m.name)}</b>${id}</div>${links ? `<div class="tlinks">${links}</div>` : ""}${mails ? `<div class="tmails">${mails}</div>` : ""}</div>`;
    };
    return `<section class="team" id="ft-team"><div class="wrap">
      <div class="thead" data-reveal><div class="kick">Made by</div><p>${esc(T.course || "")}</p></div>
      <div class="tgrid" data-reveal>${people.map(card).join("")}</div>
      ${T.mentor ? `<div class="tmentor" data-reveal><span>${esc(T.mentor.role || "Mentor")}</span><b>${esc(T.mentor.name)}</b></div>` : ""}
    </div></section>`;
  }

  function sparkPath(vals, w, h, pad = 2) {
    const v = vals.filter((x) => x != null);
    if (v.length < 2) return "";
    const mn = Math.min(...v), mx = Math.max(...v), sx = (w - 2 * pad) / (vals.length - 1);
    let d = "", on = false;
    vals.forEach((y, i) => {
      if (y == null) return;
      d += (on ? "L" : "M") + (pad + i * sx).toFixed(1) + "," + (h - pad - (y - mn) / (mx - mn || 1) * (h - 2 * pad)).toFixed(1);
      on = true;
    });
    return d;
  }
  function niceTicks(min, max, count) {
    const step0 = (max - min) / count, mag = Math.pow(10, Math.floor(Math.log10(step0))), err = step0 / mag;
    const step = (err >= 7.5 ? 10 : err >= 3.5 ? 5 : err >= 1.5 ? 2 : 1) * mag, out = [];
    for (let v = Math.ceil(min / step) * step; v <= max + 1e-9; v += step) out.push(+v.toFixed(10));
    return out;
  }
  function countUp(el, to, fmt, ms = 1100) {
    const from = el._v ?? 0, t0 = performance.now();
    el._v = to;
    const tick = (t) => {
      const k = clamp((t - t0) / ms), e = 1 - Math.pow(1 - k, 4);
      el.textContent = fmt(from + (to - from) * e);
      if (k < 1) el._raf = requestAnimationFrame(tick);
    };
    cancelAnimationFrame(el._raf);
    el._raf = requestAnimationFrame(tick);
  }

  // ------------------------------------------------------------ state
  const MOST = D.most || 6;
  let picks = (() => {
    try {
      const saved = JSON.parse(sessionStorage.getItem("ft-picks") || "null");
      if (saved && saved.sig === D.picks.join("|")) return saved.list.filter((n) => byName[n]);
    } catch (e) { /* storage blocked */ }
    return D.picks.filter((n) => byName[n]);
  })();
  let largest = (D.largest || []).filter((n) => byName[n]);
  if (!largest.length) largest = D.banks.slice(0, 6).map((b) => b.n);  // never leave the page with no banks to draw
  const pool = () => (picks.length ? picks : largest);  // what the dashboard and the race show
  const colourOf = () => Object.fromEntries(pool().map((n, i) => [n, PAL[i] || "#aab0d8"]));
  const savePicks = () => { try { sessionStorage.setItem("ft-picks", JSON.stringify({ sig: D.picks.join("|"), list: picks })); } catch (e) { /* ignore */ } };
  const send = (payload) => setTriggerValue("action", { ...payload, banks: picks });

  // ------------------------------------------------------------ page
  const root = document.createElement("div");
  root.className = "ft";
  const isTouch = matchMedia("(pointer: coarse)").matches;
  if (isTouch) root.classList.add("touch");
  const phone = innerWidth < (D.phone_width || 760);  // the layout follows the screen, no switch needed
  if (phone) root.classList.add("phone");
  if (/\.streamlit\.app$/.test(location.hostname)) root.classList.add("hosted");
  parentElement.querySelectorAll(":scope > .ft").forEach((el) => el.remove());  // keep Streamlit's <style>
  parentElement.appendChild(root);
  if (!document.getElementById("ft-fonts")) {
    const l = document.createElement("link");
    l.id = "ft-fonts"; l.rel = "stylesheet";
    l.href = "https://fonts.googleapis.com/css2?family=DM+Sans:opsz,wght@9..40,400;9..40,500;9..40,600;9..40,700&family=Instrument+Serif:ital@0;1&display=swap";
    document.head.appendChild(l);
  }

  const steps = D.story;
  const words = (txt) => txt.split(" ").map((w) => `<span class="w"><span>${w}</span></span>`).join(" ");
  const tickerItems = D.banks.map((b) => `<span class="tk" data-pick="${esc(b.n)}"><b>${esc(b.n)}</b>
      <span class="p">${inr2(b.p)}</span><span class="${b.c >= 0 ? "up" : "down"}">${b.c >= 0 ? "▲" : "▼"} ${pct(Math.abs(b.c), 2)}</span>
      <svg viewBox="0 0 54 18"><path d="${sparkPath(b.s, 54, 18)}" fill="none" stroke="${b.c >= 0 ? "#53c556" : "#ff7b7b"}" stroke-width="1.4"/></svg></span>`).join("");

  root.innerHTML = `
  <div class="grain"></div><div class="progress"></div><div class="cur"></div><div class="cur-ring"></div>
  <header class="nav"><div class="wrap">
    <a class="logo" href="#ft-top">${LOGO("t")}<span>AXI<b>OM</b></span></a>
    <nav class="pill">
      <span class="links">
        <a href="#ft-universe">Universe</a><a href="#ft-dash">Dashboard</a><a href="#ft-journey">Journey</a><a href="#ft-grow">Grow</a><a href="#ft-play">Play</a>
      </span>
      <div class="bsearch nav-s" role="search">${ICON.search}<input placeholder="Search banks, pages, terms" aria-label="Search banks, pages and terms" autocomplete="off" spellcheck="false"><kbd>/</kbd><button class="sclose" type="button">Cancel</button><div class="sugg" role="listbox"></div></div>
      <a class="cta mag" data-go="${esc(steps[0].pages[0].p)}">Start analysing <span class="dot">${ICON.arrow}</span></a>
    </nav>
  </div></header>

  <section class="hero" id="ft-top">
    <canvas></canvas><div class="planet"></div><div class="shade"></div>
    <div class="wrap">
      <div>
        <h1>${words("Smarter calls on")}<br>${words("Indian bank")} <span class="w"><span class="it">stocks.</span></span></h1>
        <div class="sub fade" style="transition-delay:.5s"><span class="live"><i></i>Live · NSE</span>
          <span><b class="cnt" data-to="${D.banks.length}">0</b> listed banks · prices to ${esc(D.asof)}</span></div>
      </div>
      <div class="side fade" style="transition-delay:.7s">
        <p>Compare India's listed banks, see their risks and plan your investment. All in one place, in simple words.</p>
        <div class="bsearch hero-s" role="search">${ICON.search}<input placeholder="Search a bank, a page or a term, like HDFC or Sharpe" aria-label="Search banks, pages and terms" autocomplete="off" spellcheck="false"><kbd>/</kbd><button class="sclose" type="button">Cancel</button><div class="sugg" role="listbox"></div></div>
        <div class="btns"><a class="cta mag" href="#ft-universe">Compare banks <span class="dot">${ICON.arrow}</span></a>
          <a class="ghost" href="#ft-how">How it works</a>
          <button class="ghost shr" type="button" aria-label="Share AXIOM">${ICON.share}Share</button></div>
        <div class="cont-slot"></div>
        ${D.quick[D.group] ? `<button class="heroq" data-q="${esc(D.group)}" data-jump="#ft-universe">${ICON.spark}<span><b>${esc(D.group)}</b>${D.quick[D.group].map((b) => esc(b.replace(/ (Mahindra )?Bank$/, ""))).join(" · ")}</span>${ICON.arrow}</button>` : ""}
      </div>
    </div>
    <div class="scrollcue"></div>
  </section>

  <div class="ticker"><div class="track">${tickerItems}${tickerItems}</div></div>

  ${howBlock()}

  ${moversBlock()}

  <section class="block" id="ft-universe"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">The bank universe</div>
      <h2>Every listed bank, <span class="it">one</span> map.</h2></div>
      <p>Each dot is a bank. Higher means better returns, further right means more risk. ${isTouch ? "Tap" : "Click"} dots to pick up to ${MOST}.</p></div>
    <div class="uni" data-reveal>
      <div class="panel">
        <div class="controls">
          <div class="seg" data-seg="period"><span class="thumb"></span><button data-v="5" class="on">5 years</button><button data-v="1">1 year</button></div>
          <span class="chipf on" data-g="All">All</span>
          ${D.groups.map((g) => `<span class="chipf" data-g="${esc(g)}">${esc(g)}</span>`).join("")}
          <label class="search">${ICON.search}<input placeholder="Find a bank" aria-label="Find a bank"></label>
        </div>
        <div class="chart"><svg></svg><div class="tip"></div></div>
      </div>
      <div class="panel picks">
        <div><h3>Banks to compare</h3><div class="n"></div></div>
        <div class="padd"><label class="psearch">${ICON.search}<input placeholder="Search any bank to add" aria-label="Search any bank to add" autocomplete="off" enterkeyhint="done"></label>
          <div class="pres" role="listbox"></div></div>
        <div class="plist"></div>
        <div class="quick">${Object.keys(D.quick).map((q) => `<button data-q="${esc(q)}">${esc(q)}</button>`).join("")}</div>
        <div class="note">Not sure? Try a quick pick. Recently listed banks have a shorter history.</div>
        <a class="cta go2" data-need="2" data-go="${esc(steps[0].pages[0].p)}">Analyse these banks <span class="dot">${ICON.arrow}</span></a>
      </div>
    </div>
  </div></section>

  <section class="dash-sec" id="ft-dash"><div class="dash-stick">
    <div class="dash-bg"></div>
    <div class="dash-copy"><div class="wrap" data-reveal><div><div class="kick" style="color:#dfe2ff">Live dashboard</div>
      <h2>The market, <span class="it">at a glance.</span></h2></div>
      <p class="dash-note"></p></div></div>
    <div class="app">
      <aside class="side"><div class="brand">${LOGO("s")}AXI<b>OM</b></div>
        <a class="on">${ICON.home}Overview</a>
        ${D.pages.slice(1, 8).map((p) => `<a data-go="${esc(p.p)}">${ICON[PAGE_ICON[p.t] || "chart"]}${esc(p.t)}${p.t === "Machine Learning" ? '<span class="new">New</span>' : ""}</a>`).join("")}
      </aside>
      <div class="main">
        <div class="top"><div><div class="crumb">AXIOM / Market overview</div><div class="title dash-who"></div></div>
          <div class="tabs" data-tabs="dash"><button data-v="1M">1M</button><button data-v="6M">6M</button><button data-v="1Y" class="on">1Y</button><button data-v="5Y">5Y</button></div></div>
        <div class="card"><div class="lbl">₹10,000 split equally is now</div>
          <div class="big"><span class="dv">₹0</span><small class="dc"></small></div>
          <div class="area"><svg></svg><div class="bub"></div></div><div class="legend"></div></div>
        <div class="card"><div class="lbl">Equal split</div><div class="donut"><svg viewBox="0 0 200 200"></svg>
          <div class="mid"><b class="dn"></b><span>banks</span></div></div><div class="legend dl"></div></div>
        <div class="card tbl"><table><thead><tr><th>Bank</th><th>Price</th><th>Today</th><th>1 year</th><th>Yearly risk</th><th>Rating</th><th>60 days</th></tr></thead><tbody></tbody></table></div>
      </div>
    </div>
  </div></section>

  <section class="block" id="ft-journey"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">The five steps</div><h2>Five questions. <span class="it">One</span> decision.</h2></div>
      <p>The questions every investor asks, in order. Each step uses the banks you pick.</p></div>
    <div class="steps">${steps.map((s, i) => `
      <div class="step">
        <div class="vis" data-vis="${i}" data-reveal><span class="num">${s.n}</span><div class="orb"></div><div class="in"></div></div>
        <div class="copy" data-reveal><div class="kick">${esc(s.k)}</div><h3>${esc(s.t)}</h3><p>${esc(s.d)}</p>
          <div class="stepin"><span class="stepn">${s.pages.length} ${s.pages.length === 1 ? "page" : "pages"} inside</span>${s.pages.map((p) => esc(p.t)).join(" · ")}</div>
          <a class="cta stepgo" data-menu="${i}">Open step ${i + 1} <span class="dot">${ICON.arrow}</span></a></div>
      </div>`).join("")}</div>
  </div></section>

  <section class="block" id="ft-grow"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">Grow</div><h2>What would your money <span class="it">have become?</span></h2></div>
      <p>Drag the amount and pick a period. See how the banks did against a safe deposit at ${pct(D.rf, 2)} a year.</p></div>
    <div class="grow" data-reveal>
      <div class="panel amt"><div class="lbl" style="color:var(--soft)">If you had invested</div>
        <div class="val"><span class="gv">₹10,000</span></div>
        <input type="range" min="0" max="1000" value="333" class="gr" aria-label="Amount invested">
        <div class="marks"><span>₹1,000</span><span>₹10,000</span><span>₹1,00,000</span><span>₹10,00,000</span></div>
        <div class="seg" data-seg="grow"><span class="thumb"></span><button data-v="1">1 year ago</button><button data-v="3">3 years ago</button><button data-v="5" class="on">5 years ago</button></div>
        <div class="lbl when">Or drag to any week: <b class="gdv"></b></div>
        <input type="range" min="0" max="100" value="0" class="gd" aria-label="Date invested">
      </div>
      <div class="panel race"><div class="lanes"></div><div class="verdict"></div>
        <a class="cta plan-go" data-go="${esc(D.planner)}">Plan with your own money <span class="dot">${ICON.arrow}</span></a></div>
    </div>
  </div></section>


  <section class="block" id="ft-play"><div class="wrap">
    <div class="head" data-reveal><div><div class="kick">Play</div><h2>Learn the banks <span class="it">by playing.</span></h2></div>
      <p>Two quick games on real prices.</p></div>
    <div class="play" data-reveal>
      <div class="panel guess"><div class="gtop"><b>Guess the bank</b><span class="gscore">0 of 0 right</span></div>
        <p class="gq">A year of one bank's share price, with the name hidden. Which bank is it?</p>
        <div class="gchart"><svg></svg><span class="gperiod"></span></div>
        <div class="gopts"></div><div class="gres"></div>
        <button class="ghost gnext">Next chart</button></div>
      <div class="panel duel"><div class="gtop"><b>Head to head</b><span>Five rounds</span></div>
        <div class="dpick"><select class="dsel" data-side="0" aria-label="First bank"></select><span class="vs">vs</span><select class="dsel" data-side="1" aria-label="Second bank"></select></div>
        <div class="drounds"></div><div class="dwin"></div>
        <button class="cta dgo">Start the match <span class="dot">${ICON.arrow}</span></button></div>
    </div>
  </div></section>

  <section class="final"><div class="glow"></div><div class="wrap">
    <h2 data-reveal>Make your <span class="it">call.</span></h2>
    <p data-reveal>Start with any bank. End with your own plan.</p>
    <a class="cta mag" data-go="${esc(steps[0].pages[0].p)}" data-reveal>Start the journey <span class="dot">${ICON.arrow}</span></a>
  </div>
  ${teamBlock()}
  <footer class="foot"><div class="wrap">
    <div><a class="logo" href="#ft-top" style="display:inline-flex">${LOGO("f")}<span>AXI<b>OM</b></span></a>
      <p>A Financial Analytics project by Group 6, NMIMS Bangalore. Prices live from Yahoo Finance, adjusted for dividends and splits. Risk-free rate live from the Reserve Bank of India. For learning, not investment advice. MIT licence.</p></div>
    <div><h5>The journey</h5>${D.pages.slice(1, 7).map((p) => `<a data-go="${esc(p.p)}">${esc(p.t)}</a>`).join("")}</div>
    <div><h5>&nbsp;</h5>${D.pages.slice(7).map((p) => `<a data-go="${esc(p.p)}">${esc(p.t)}</a>`).join("")}</div>
  </div></footer></section>

  <nav class="tabbar">
    <a href="#ft-top" data-t="ft-top">${ICON.home}Home</a><a href="#ft-universe" data-t="ft-universe">${ICON.orbit}Banks</a>
    <a href="#ft-dash" data-t="ft-dash">${ICON.chart}Live</a><a href="#ft-journey" data-t="ft-journey">${ICON.route}Steps</a>
    <a href="#ft-grow" data-t="ft-grow">${ICON.coins}Grow</a><a href="#ft-top" class="tsearch">${ICON.search}Search</a></nav>
  <a class="fab" data-need="2" data-go="${esc(steps[0].pages[0].p)}">Analyse <span class="fabn"></span> ${ICON.arrow.replace("<svg", '<svg width="16" height="16"')}</a>
  <button class="sidetab" type="button" aria-label="Open the menu" aria-expanded="false"><span class="bars"><i></i><i></i><i></i></span><span class="lbl">Menu</span></button>
  <div class="sidescrim"></div>
  <aside class="sidemenu" aria-label="All pages" aria-hidden="true">
    <div class="smhead"><span class="logo">${LOGO("m")}<span>AXI<b>OM</b></span></span>
      <button class="smclose" type="button" aria-label="Close the menu">${ICON.x}</button></div>
    <div class="smbody">
      <a class="smhome" href="#ft-top">${ICON.home}<div><b>Home</b><span>This page: every bank, live</span></div></a>
      <a class="smhome" href="#ft-movers">${ICON.spark}<div><b>Last trading day</b><span>Best bank, top risers and fallers</span></div></a>
      <a class="smhome" data-go="${esc(D.yes_story)}">${ICON.spark}<div><b>YES Bank's story</b><span>Our bank, 2005 to today, in ten moments</span></div></a>
      <a class="smhome" href="#ft-play">${ICON.orbit || ICON.spark}<div><b>Play</b><span>Guess the bank, or a head-to-head</span></div></a>
      <a class="smhome" data-go="${esc(D.methods)}">${ICON.route}<div><b>Methods</b><span>Every model and formula, in one table</span></div></a>
      ${(D.menu || []).map((g, gi) => `<div class="smgroup" style="--i:${gi}"><h6>${esc(g.s)}</h6>
        ${g.pages.map((p) => `<a class="smlink" data-go="${esc(p.p)}">${ICON[PAGE_ICON[p.t] || "chart"]}<div><b>${esc(p.t)}</b><span>${esc(p.x)}</span>${p.m ? `<em>${esc(p.m)}</em>` : ""}</div></a>`).join("")}</div>`).join("")}
    </div>
  </aside>
  <div class="toast"></div>`;

  const $ = (s) => root.querySelector(s), $$ = (s) => [...root.querySelectorAll(s)];
  const scroller = document.querySelector('[data-testid="stMain"]') || document.scrollingElement;
  const cleanups = [];
  const on = (el, ev, fn, opt) => { el.addEventListener(ev, fn, opt); cleanups.push(() => el.removeEventListener(ev, fn, opt)); };
  let toastTimer;
  const toast = (msg) => {
    const t = $(".toast"); t.textContent = msg; t.classList.add("on");
    clearTimeout(toastTimer); toastTimer = setTimeout(() => t.classList.remove("on"), 2200);
  };

  // ------------------------------------------------------------ links and actions
  on(root, "click", (e) => {
    const a = e.target.closest("a, button, [data-pick]");
    if (!a || !root.contains(a)) return;
    if (a.dataset.copy) {
      const text = a.dataset.copy, done = () => { a.textContent = "Copied"; toast(`Copied ${text}`); setTimeout(() => { a.textContent = "Copy"; }, 2200); };
      const old = () => {  // browsers that block the clipboard inside a frame
        const t = document.createElement("textarea"); t.value = text; t.style.cssText = "position:fixed;opacity:0";
        document.body.appendChild(t); t.select(); let ok = false;
        try { ok = document.execCommand("copy"); } catch (err) { ok = false; }
        t.remove(); ok ? done() : toast(text);
      };
      navigator.clipboard && navigator.clipboard.writeText ? navigator.clipboard.writeText(text).then(done, old) : old();
      return;
    }
    const href = a.getAttribute("href");
    if (href && href.startsWith("#ft-")) {
      e.preventDefault();
      const target = root.querySelector(href);
      if (target) scroller.scrollTo({ top: target.getBoundingClientRect().top + scroller.scrollTop - (phone ? 10 : 0), behavior: "smooth" });
      return;
    }
    if (a.dataset.need && picks.length < 2) {
      e.preventDefault(); toast(picks.length ? "Pick one more bank to compare" : "Pick at least 2 banks first, or search one bank");
      scroller.scrollTo({ top: $("#ft-universe").getBoundingClientRect().top + scroller.scrollTop, behavior: "smooth" });
      return;
    }
    if (a.dataset.go) { e.preventDefault(); a.style.opacity = ".6"; send({ go: a.dataset.go, bank: a.dataset.bank }); return; }
    if (a.dataset.q) {
      picks = D.quick[a.dataset.q].slice(0, MOST); refreshPicks(); toast(`${a.dataset.q}: ${picks.length} banks picked`);
      const to = a.dataset.jump && root.querySelector(a.dataset.jump);
      if (to) scroller.scrollTo({ top: to.getBoundingClientRect().top + scroller.scrollTop, behavior: "smooth" });
      return;
    }
    if (a.dataset.rm) { togglePick(a.dataset.rm); return; }
    if (a.classList.contains("tk")) { togglePick(a.dataset.pick); return; }
  });

  // ------------------------------------------------------------ search any bank
  const abbr = (n) => n.split(/\s+/).map((w) => w[0]).join("").toLowerCase();
  // Pages and terms too: "forecast" finds Forecasting, "Sharpe" says what it means and opens the page that uses it
  const tokens = (s) => String(s || "").toLowerCase().split(/[^a-z0-9/&-]+/).filter(Boolean);
  const hit = (q, title, extra) => {
    const t = title.toLowerCase();
    if (t.startsWith(q)) return 1;
    if (tokens(title).some((w) => w.startsWith(q))) return 2;
    if (q.length >= 2 && tokens(extra).some((w) => w.startsWith(q))) return 3;
    if (q.length >= 4 && extra.toLowerCase().includes(q)) return 4;
    return 9;
  };
  const ranked = (items, score, most) => items.map((x) => [score(x), x]).filter(([k]) => k < 9).sort((a, b) => a[0] - b[0]).slice(0, most);
  function findAll(q) {
    const banks = findBanks(q);
    q = q.trim().toLowerCase();
    if (!q) return banks.map((b) => ({ kind: "bank", b }));
    const F = D.find || { pages: [], terms: [] };
    const pages = ranked(F.pages, (p) => hit(q, p.t, `${p.k} ${p.x}`), 4), terms = ranked(F.terms, (t) => hit(q, t.t, t.x), 3);
    const bankScore = banks.length ? bankRank(banks[0], q) : 9;
    const groups = [["bank", banks.slice(0, phone ? 8 : 6).map((b) => [bankScore, b]), "Banks"], ["page", pages, "Pages"], ["term", terms, "What it means"]]
      .filter((g) => g[1].length);
    groups.sort((a, b) => a[1][0][0] - b[1][0][0]);
    return groups.flatMap(([kind, rows, head]) => rows.map(([, x], i) => ({ kind, head: i === 0 ? head : "", ...(kind === "bank" ? { b: x } : { x }) })));
  }
  const bankRank = (b, q) => {
    const n = b.n.toLowerCase(), t = (b.t || "").toLowerCase();
    if (t === q || abbr(b.n) === q) return 0;
    if (n.startsWith(q) || t.startsWith(q)) return 1;
    if (n.split(/\s+/).some((w) => w.startsWith(q))) return 2;
    return 3;
  };
  function findBanks(q) {
    q = q.trim().toLowerCase();
    if (!q) return largest.map((n) => byName[n]);
    const score = (b) => {
      const n = b.n.toLowerCase(), t = (b.t || "").toLowerCase();
      if (t === q || abbr(b.n) === q) return 0;
      if (n.startsWith(q) || t.startsWith(q)) return 1;
      if (n.split(/\s+/).some((w) => w.startsWith(q))) return 2;
      if (n.includes(q) || abbr(b.n).startsWith(q)) return 3;
      return 9;
    };
    return D.banks.map((b) => [score(b), b]).filter(([k]) => k < 9).sort((a, b) => a[0] - b[0]).map(([, b]) => b).slice(0, phone ? 25 : 7);
  }
  // The visible part of the screen (it shrinks when the phone keyboard opens)
  const fitSheet = () => {
    const vv = window.visualViewport;
    root.style.setProperty("--vvh", `${vv ? vv.height : innerHeight}px`);
    root.style.setProperty("--vvt", `${vv ? vv.offsetTop : 0}px`);
  };
  if (window.visualViewport) {
    on(window.visualViewport, "resize", fitSheet);
    on(window.visualViewport, "scroll", fitSheet);
  }
  const openBank = (name) => { toast(`Opening ${name}`); send({ go: D.profile, bank: name }); };
  $$(".bsearch").forEach((box) => {
    const input = box.querySelector("input"), list = box.querySelector(".sugg");
    let found = [], active = 0;
    const row = (r, i) => {
      const on = i === active ? " on" : "", head = r.head ? `<div class="sh">${r.head}</div>` : "";
      if (r.kind !== "bank") {
        const x = r.x, sub = r.kind === "page" ? `${esc(x.s)} · ${esc(x.x)}` : esc(x.x);
        return `${head}<div class="sg ${r.kind === "page" ? "pg" : "tm"}${on}" data-i="${i}" role="option">
          <div><b>${esc(x.t)}</b><span>${sub}</span></div><em class="go">${r.kind === "page" ? "Open" : esc(x.w)} →</em></div>`;
      }
      const b = r.b;
      return `${head}<div class="sg${on}" data-i="${i}" role="option">
          <div><b>${esc(b.n)}</b><span>NSE: ${esc(b.t || "")} · ${esc(b.g)}</span></div>
          <em>₹${b.p.toLocaleString("en-IN", { maximumFractionDigits: 2 })}<small class="${b.c >= 0 ? "up" : "down"}">${b.c >= 0 ? "+" : ""}${(b.c * 100).toFixed(2)}%</small></em>
          <button class="sgadd${picks.includes(b.n) ? " in" : ""}" data-add="${esc(b.n)}" title="${picks.includes(b.n) ? "Remove from" : "Add to"} compare">${picks.includes(b.n) ? "✓" : "+"}</button></div>`;
    };
    const draw = () => {
      found = findAll(input.value);
      const q = input.value.trim();
      const head = q ? "" : `<div class="sh">Largest banks</div>`;
      const tip = q ? "" : `<div class="stip">Also finds pages and terms: try <b>forecast</b> or <b>Sharpe</b></div>`;
      list.innerHTML = head + (found.map(row).join("")
        || `<div class="sh none">Nothing matches "${esc(q)}". Try a bank, a page or a term like Sharpe.</div>`) + tip;
      box.classList.add("open");
      const cur = list.querySelector(".sg.on");
      if (cur) cur.scrollIntoView({ block: "nearest" });
    };
    const open = (r) => {
      if (!r) return;
      if (r.kind === "bank") { openBank(r.b.n); return; }
      toast(`Opening ${r.x.kind === "term" ? r.x.w : r.x.t}`); send({ go: r.x.p });
    };
    // On a phone the list opens as a full-screen panel above the keyboard, so it has room to scroll
    const sheet = (open) => {
      if (!phone) return;
      box.classList.toggle("sheet", open);
      root.classList.toggle("searching", open);
      if (open) fitSheet();
    };
    on(input, "focus", () => { active = 0; draw(); sheet(true); });
    on(box.querySelector(".sclose"), "click", (e) => { e.preventDefault(); input.value = ""; input.blur(); box.classList.remove("open"); sheet(false); });
    on(input, "input", () => { active = 0; draw(); sheet(true); });
    on(input, "keydown", (e) => {
      if (e.key === "ArrowDown" || e.key === "ArrowUp") {
        e.preventDefault(); active = (active + (e.key === "ArrowDown" ? 1 : -1) + found.length) % Math.max(found.length, 1); draw();
      } else if (e.key === "Enter" && found[active]) { e.preventDefault(); open(found[active]); }
      else if (e.key === "Escape") { input.blur(); box.classList.remove("open"); }
    });
    on(list, "mousedown", (e) => {
      e.preventDefault();  // keep the focus in the box
      const add = e.target.closest("[data-add]");
      if (add) { togglePick(add.dataset.add); draw(); return; }
      const hitRow = e.target.closest(".sg");
      if (hitRow) open(found[+hitRow.dataset.i]);
    });
    on(input, "blur", () => setTimeout(() => { box.classList.remove("open"); sheet(false); }, 120));
  });
  on(document, "keydown", (e) => {
    if (e.key !== "/" || /input|textarea|select/i.test(document.activeElement?.tagName || "")) return;
    e.preventDefault();
    const nav = $(".nav-s input"), hero = $(".hero-s input");
    (hero.getBoundingClientRect().bottom > 0 || phone ? hero : nav).focus();
  });

  // ------------------------------------------------------------ continue where you left off
  // The last step page this visitor opened is kept in their own browser (see web/search.js); nothing goes to a server.
  (function continueChip() {
    const slot = $(".cont-slot");
    if (!slot) return;
    let last = null, seen = [];
    try {
      last = JSON.parse(localStorage.getItem("banklens_last") || "null");
      seen = JSON.parse(localStorage.getItem("banklens_seen") || "[]");
    } catch (e) { return; }
    const valid = new Set((D.pages || []).map((p) => p.p));
    if (!last || !valid.has(last.p) || Date.now() - (last.at || 0) > 60 * 864e5) return;
    const total = D.steps_total || 13, opened = Math.min(seen.filter((t) => (D.pages || []).some((p) => p.t === t)).length, total);
    slot.innerHTML = `<div class="cont"><a data-go="${esc(last.p)}">${ICON.arrow}<span><small>Continue where you left off</small>
      <b>${esc(last.s)} · ${esc(last.t)}</b></span><em>${opened} of ${total} pages opened</em></a>
      <button class="cx" type="button" aria-label="Forget where I left off" title="Forget">×</button></div>`;
    on(slot.querySelector(".cx"), "click", () => {
      try { localStorage.removeItem("banklens_last"); localStorage.removeItem("banklens_seen"); } catch (e) {}
      slot.innerHTML = ""; toast("Forgotten. Your next visit starts fresh.");
    });
  })();
  on($(".shr"), "click", () => {
    if (!window.__blShare) return;
    const names = picks.slice(0, 3).join(", ") + (picks.length > 3 ? ` and ${picks.length - 3} more` : "");
    window.__blShare({ banks: picks.map((n) => byName[n] && byName[n].t).filter(Boolean),
                       text: picks.length ? `${names} on AXIOM` : "Indian bank shares, compared on AXIOM" });
  });

  function togglePick(name) {
    if (picks.includes(name)) {
      picks = picks.filter((n) => n !== name); toast(`Removed ${name}`);
    } else {
      if (picks.length >= MOST) { toast(`Up to ${MOST} banks at once. Remove one first.`); return; }
      picks = [...picks, name]; toast(`Added ${name}`);
    }
    refreshPicks();
  }

  // ------------------------------------------------------------ search any bank and add it to the picks
  {
    const box = $(".padd"), input = box.querySelector("input"), list = box.querySelector(".pres");
    let found = [], active = 0;
    const draw = () => {
      const q = input.value.trim();
      found = q ? findBanks(q).slice(0, phone ? 6 : 5) : [];
      list.innerHTML = !q ? "" : found.map((b, i) => {
        const has = picks.includes(b.n);
        return `<div class="pr${i === active ? " on" : ""}${has ? " in" : ""}" data-i="${i}" role="option" aria-selected="${has}">
          <div><b>${esc(b.n)}</b><span>NSE: ${esc(b.t || "")} · ${esc(b.g)}</span></div><em>${has ? "✓ Added" : "+ Add"}</em></div>`;
      }).join("") || `<div class="pnone">No bank matches "${esc(q)}". Try its name or NSE code.</div>`;
      box.classList.toggle("open", !!q);
    };
    const choose = (b) => {
      if (!b) return;
      togglePick(b.n);
      input.value = ""; active = 0; draw();
    };
    on(input, "input", () => { active = 0; draw(); });
    on(input, "keydown", (e) => {
      if ((e.key === "ArrowDown" || e.key === "ArrowUp") && found.length) {
        e.preventDefault(); active = (active + (e.key === "ArrowDown" ? 1 : -1) + found.length) % found.length; draw();
      } else if (e.key === "Enter") { e.preventDefault(); choose(found[active]); }
      else if (e.key === "Escape") { input.value = ""; draw(); input.blur(); }
    });
    on(list, "mousedown", (e) => {
      e.preventDefault();  // keep the keyboard up, so the next bank can be typed straight away
      const r = e.target.closest(".pr");
      if (r) choose(found[+r.dataset.i]);
    });
  }

  // ------------------------------------------------------------ segmented controls
  function seg(name, onChange) {
    const box = $(`[data-seg="${name}"]`), thumb = box.querySelector(".thumb");
    const place = () => { const b = box.querySelector("button.on"); thumb.style.left = b.offsetLeft + "px"; thumb.style.width = b.offsetWidth + "px"; };
    on(box, "click", (e) => {
      const b = e.target.closest("button"); if (!b) return;
      box.querySelectorAll("button").forEach((x) => x.classList.toggle("on", x === b)); place(); onChange(b.dataset.v);
    });
    requestAnimationFrame(place); setTimeout(place, 400);
    return place;
  }

  // ------------------------------------------------------------ universe
  let period = "5", group = "All", query = "";
  const chartBox = $(".chart"), svg = chartBox.querySelector("svg"), tip = chartBox.querySelector(".tip");
  const NS = "http://www.w3.org/2000/svg";
  const dots = {};
  let gAxis, gDots, rfBox = null;
  // Put each picked bank's name where it does not cover another name: right, left, below-right or below-left.
  function placeLabels() {
    const taken = rfBox ? [rfBox] : [], fs = phone ? 11.5 : 12.5;
    picks.forEach((n) => { const g = dots[n]; taken.push({ x0: g._x - 10, x1: g._x + 10, y0: g._y - 10, y1: g._y + 10 }); });
    picks.forEach((n) => {
      const g = dots[n], t = g.querySelector("text"), w = n.length * fs * 0.56;
      const tries = [[12, -11, 0], [-12, -11, 1], [12, 22, 0], [-12, 22, 1], [12, -26, 0], [-12, 30, 1]];
      let pick = tries[0];
      for (const tr of tries) {
        const x0 = g._x + (tr[2] ? tr[0] - w : tr[0]), x1 = x0 + w, y0 = g._y + tr[1] - fs, y1 = g._y + tr[1] + 3;
        const inside = x0 > 2 && x1 < g._w - 2;
        if (inside && !taken.some((b) => x0 < b.x1 && x1 > b.x0 && y0 < b.y1 && y1 > b.y0)) { pick = tr; break; }
      }
      const x0 = g._x + (pick[2] ? pick[0] - w : pick[0]);
      taken.push({ x0, x1: x0 + w, y0: g._y + pick[1] - fs, y1: g._y + pick[1] + 3 });
      t.setAttribute("x", pick[0]); t.setAttribute("y", pick[1]); t.setAttribute("text-anchor", pick[2] ? "end" : "start");
    });
    D.banks.forEach((b) => { if (!picks.includes(b.n)) { const t = dots[b.n].querySelector("text"); t.setAttribute("x", 12); t.setAttribute("y", -11); t.setAttribute("text-anchor", "start"); } });
  }
  function initUniverse() {
    svg.innerHTML = "";
    gAxis = document.createElementNS(NS, "g"); gAxis.setAttribute("class", "axis");
    gDots = document.createElementNS(NS, "g");
    svg.append(gAxis, gDots);
    D.banks.forEach((b) => {
      const g = document.createElementNS(NS, "g");
      g.setAttribute("class", "dot"); g.dataset.pick = b.n;
      g.innerHTML = `<circle class="halo" r="17"></circle><circle class="core" r="6.5"></circle><text x="12" y="-11">${esc(b.n)}</text>`;
      gDots.appendChild(g); dots[b.n] = g;
      on(g, "pointerenter", () => showTip(b, g));
      on(g, "pointerleave", () => { if (!phone) hideTip(); });
      on(g, "click", (e) => { e.stopPropagation(); if (phone) showTip(b, g, true); else togglePick(b.n); });
    });
    layoutUniverse();
  }
  function layoutUniverse() {
    const W = chartBox.clientWidth, H = chartBox.clientHeight, m = { l: 58, r: 26, t: 26, b: 46 };
    svg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    const xs = D.banks.map((b) => b["v" + period]), ys = D.banks.map((b) => b["r" + period]);
    let x0 = Math.min(...xs), x1 = Math.max(...xs), y0 = Math.min(...ys, 0), y1 = Math.max(...ys, D.rf);
    const px = (x1 - x0) * 0.08, py = (y1 - y0) * 0.1; x0 -= px; x1 += px; y0 -= py; y1 += py;
    const X = (v) => m.l + (v - x0) / (x1 - x0) * (W - m.l - m.r), Y = (v) => H - m.b - (v - y0) / (y1 - y0) * (H - m.t - m.b);
    let a = "";
    niceTicks(y0, y1, phone ? 4 : 6).forEach((t) => {
      a += `<line x1="${m.l}" x2="${W - m.r}" y1="${Y(t)}" y2="${Y(t)}" class="${t === 0 ? "zero" : ""}"/><text x="${m.l - 10}" y="${Y(t) + 4}" text-anchor="end">${pct(t, 0)}</text>`;
    });
    niceTicks(x0, x1, phone ? 4 : 7).forEach((t) => {
      a += `<text x="${X(t)}" y="${H - m.b + 22}" text-anchor="middle">${pct(t, 0)}</text>`;
    });
    a += `<text x="${W - m.r}" y="${H - 6}" text-anchor="end">Yearly risk →</text><text x="${m.l}" y="${m.t - 10}">↑ Yearly return</text>`;
    a += `<g class="rf"><line x1="${m.l}" x2="${W - m.r}" y1="${Y(D.rf)}" y2="${Y(D.rf)}"/><text x="${W - m.r}" y="${Y(D.rf) - 8}" text-anchor="end">Risk-free ${pct(D.rf, 2)}</text></g>`;
    gAxis.innerHTML = a;
    rfBox = { x0: W - m.r - 90, x1: W - m.r, y0: Y(D.rf) - 22, y1: Y(D.rf) - 4 };
    D.banks.forEach((b) => {
      const g = dots[b.n]; g._x = X(b["v" + period]); g._y = Y(b["r" + period]); g._w = W;
      g.style.transform = `translate(${g._x.toFixed(1)}px, ${g._y.toFixed(1)}px)`;
    });
    paintDots();
  }
  function paintDots() {
    const col = colourOf(), q = query.toLowerCase();
    D.banks.forEach((b) => {
      const g = dots[b.n], sel = !!col[b.n];
      const match = (group === "All" || b.g === group) && (!q || b.n.toLowerCase().includes(q));
      g.classList.toggle("sel", sel); g.classList.toggle("dim", !match && !sel);
      g.classList.toggle("hl", !!q && match);
      g.querySelector(".core").setAttribute("fill", sel ? col[b.n] : "#6f76a8");
      g.querySelector(".core").setAttribute("r", sel ? 8 : 6.5);
      g.querySelector(".halo").setAttribute("fill", sel ? col[b.n] : "transparent");
      if (sel) gDots.appendChild(g);
    });
    if (rfBox) placeLabels();
  }
  function showTip(b, g, sticky) {
    const sel = picks.includes(b.n), yrs = b.y < 4.9 ? ` (since listing, ${b.y.toFixed(1)} yrs)` : "";
    tip.innerHTML = `<h4>${esc(b.n)}</h4><div class="g">${esc(b.g)} · <span class="badge ${b.rt}">${b.rt}</span></div>
      <div class="row"><span>Price</span><b>${inr2(b.p)} <span class="${b.c >= 0 ? "up" : "down"}">${pct(b.c, 2, true)}</span></b></div>
      <svg viewBox="0 0 228 44" preserveAspectRatio="none"><path d="${sparkPath(b.s, 228, 44)}" fill="none" stroke="${b.c >= 0 ? "#53c556" : "#ff7b7b"}" stroke-width="1.6"/></svg>
      <div class="row"><span>Yearly return, ${period === "5" ? "5 years" + yrs : "1 year"}</span><b>${pct(b["r" + period])}</b></div>
      <div class="row"><span>Yearly risk</span><b>${pct(b["v" + period])}</b></div>
      <div class="row"><span>Worst fall</span><b>${pct(b.f5, 0)}</b></div>
      ${phone ? `<button class="cta" data-pick="${esc(b.n)}" style="margin-top:12px;width:100%;justify-content:space-between">${sel ? "Remove from my banks" : "Add to my banks"}<span class="dot">${ICON.arrow}</span></button>`
              : `<div class="hint">${sel ? "Click to remove" : "Click to add to your banks"}</div>`}`;
    if (!phone) {
      const r = chartBox.getBoundingClientRect(), d = g.getBoundingClientRect();
      let left = d.left - r.left + 22, top = d.top - r.top - 30;
      if (left + 270 > r.width) left = d.left - r.left - 282;
      top = clamp(top, 6, r.height - 250);
      tip.style.left = left + "px"; tip.style.top = top + "px";
    }
    tip.classList.add("on");
    tip._sticky = sticky;
  }
  const hideTip = () => tip.classList.remove("on");
  on(tip, "click", (e) => { const b = e.target.closest("[data-pick]"); if (b) { e.stopPropagation(); togglePick(b.dataset.pick); hideTip(); } });
  on(root, "pointerdown", (e) => { if (phone && tip.classList.contains("on") && !tip.contains(e.target) && !e.target.closest(".dot")) hideTip(); });
  on($(".controls"), "click", (e) => {
    const c = e.target.closest(".chipf"); if (!c) return;
    group = c.dataset.g; $$(".chipf").forEach((x) => x.classList.toggle("on", x === c)); paintDots();
  });
  on($(".search input"), "input", (e) => { query = e.target.value.trim(); paintDots(); });
  seg("period", (v) => { period = v; hideTip(); layoutUniverse(); });

  // ------------------------------------------------------------ data series for the pool()
  function series(kind, n) {
    // kind: "dy" daily for the last year, "wk" weekly for 5 years. n = how many points from the end.
    const src = D[kind], len = src.d.length, start = Math.max(0, len - n);
    const dates = src.d.slice(start);
    const out = {};
    pool().forEach((p) => { out[p] = (src.p[p] || []).slice(start); });
    let i0 = 0;
    while (i0 < dates.length && pool().some((p) => out[p][i0] == null)) i0++;
    return { dates: dates.slice(i0), vals: Object.fromEntries(pool().map((p) => [p, out[p].slice(i0)])), late: i0 > 0 };
  }
  function weeklyReturns() {
    const s = series("wk", 1e9), R = {};
    pool().forEach((p) => { const v = s.vals[p]; R[p] = v.slice(1).map((x, i) => Math.log(x / v[i])); });
    return R;
  }

  // ------------------------------------------------------------ dashboard
  let dashPeriod = "1Y";
  const area = $(".area"), aSvg = area.querySelector("svg"), bub = area.querySelector(".bub");
  function renderDash() {
    const col = colourOf();
    const s = dashPeriod === "5Y" ? series("wk", 1e9) : series("dy", { "1M": 22, "6M": 127, "1Y": 1e9 }[dashPeriod]);
    const n = pool().length, T = s.dates.length;
    const each = pool().map((p) => s.vals[p].map((x) => 10000 * x / s.vals[p][0]));
    const port = s.dates.map((_, t) => each.reduce((acc, v) => acc + v[t], 0) / n);
    countUp($(".dv"), port[T - 1], inr);
    const ch = port[T - 1] / 10000 - 1;
    const dc = $(".dc"); dc.textContent = pct(ch, 1, true) + (s.late ? " · since all were listed" : ""); dc.className = "dc " + (ch >= 0 ? "up" : "down");
    const W = area.clientWidth, H = area.clientHeight, pad = { l: 4, r: 4, t: 8, b: 18 };
    const all = [...port, ...each.flat()], lo = Math.min(...all), hi = Math.max(...all);
    const X = (t) => pad.l + t / (T - 1) * (W - pad.l - pad.r), Y = (v) => pad.t + (1 - (v - lo) / (hi - lo || 1)) * (H - pad.t - pad.b);
    const path = (arr) => arr.map((v, t) => (t ? "L" : "M") + X(t).toFixed(1) + "," + Y(v).toFixed(1)).join("");
    aSvg.setAttribute("viewBox", `0 0 ${W} ${H}`);
    aSvg.innerHTML = `<defs><linearGradient id="ftg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#8b93ff" stop-opacity=".35"/><stop offset="1" stop-color="#8b93ff" stop-opacity="0"/></linearGradient></defs>
      <line x1="0" x2="${W}" y1="${Y(10000)}" y2="${Y(10000)}" stroke="rgba(255,255,255,.12)" stroke-dasharray="2 5"/>
      ${each.map((v, i) => `<path d="${path(v)}" fill="none" stroke="${col[pool()[i]]}" stroke-width="1.4" opacity=".75" data-l="${i}"/>`).join("")}
      <path d="${path(port)}L${X(T - 1)},${H - pad.b}L${X(0)},${H - pad.b}Z" fill="url(#ftg)"/>
      <path d="${path(port)}" fill="none" stroke="#fff" stroke-width="2.4"/>
      <text x="${W - 4}" y="${H - 2}" text-anchor="end" fill="#8186b0" font-size="11">${s.dates[T - 1]}</text>
      <text x="4" y="${H - 2}" fill="#8186b0" font-size="11">${s.dates[0]}</text>
      <line class="cross" y1="${pad.t}" y2="${H - pad.b}" x1="-10" x2="-10"/>`;
    const more = pool().length > 6 ? `<span class="more">+${pool().length - 6} more in grey</span>` : "";
    $(".area").nextElementSibling.innerHTML = `<span><i style="background:#fff;height:3px"></i>Split equally</span>` +
      pool().slice(0, 6).map((p) => `<span><i style="background:${col[p]}"></i>${esc(p)}</span>`).join("") + more;
    const cross = aSvg.querySelector(".cross");
    area.onpointermove = (e) => {
      const r = area.getBoundingClientRect(), t = Math.round(clamp((e.clientX - r.left - pad.l) / (W - pad.l - pad.r)) * (T - 1));
      cross.setAttribute("x1", X(t)); cross.setAttribute("x2", X(t));
      bub.innerHTML = `<b>${s.dates[t]}</b><br>Split equally: ${inr(port[t])}<br>` + pool().map((p, i) => `<span style="color:${col[p]}">●</span> ${esc(p)}: ${inr(each[i][t])}`).join("<br>");
      bub.style.left = (X(t) > W * 0.6 ? X(t) - bub.offsetWidth - 12 : X(t) + 12) + "px";
      bub.classList.add("on");
    };
    area.onpointerleave = () => { bub.classList.remove("on"); cross.setAttribute("x1", -10); cross.setAttribute("x2", -10); };
    // donut
    const C = 2 * Math.PI * 78;
    $(".donut svg").innerHTML = pool().map((p, i) => `<circle cx="100" cy="100" r="78" fill="none" stroke="${col[p]}" stroke-width="22"
      stroke-dasharray="${C / n - 3} ${C}" stroke-dashoffset="${-i * C / n}"/>`).join("");
    $(".dn").textContent = n;
    $(".dl").innerHTML = pool().slice(0, 6).map((p) => `<span><i style="background:${col[p]};height:9px;width:9px;border-radius:3px"></i>${esc(p)} ${(100 / n).toFixed(0)}%</span>`).join("")
      + (n > 6 ? `<span class="more">+${n - 6} more, ${(100 / n).toFixed(0)}% each</span>` : "");
    // table
    $(".tbl tbody").innerHTML = pool().map((p) => {
      const b = byName[p];
      return `<tr><td><div class="nm"><i style="background:${col[p]}">${initials(p)}</i>${esc(p)}</div></td>
        <td data-l="Price">${inr2(b.p)}</td><td data-l="Today" class="${b.c >= 0 ? "up" : "down"}">${pct(b.c, 2, true)}</td>
        <td data-l="1 year">${pct(b.r1)}</td><td data-l="Yearly risk">${pct(b.v1)}</td>
        <td data-l="Rating"><span class="badge ${b.rt}">${b.rt}</span></td>
        <td><svg viewBox="0 0 80 24"><path d="${sparkPath(b.s, 80, 24)}" fill="none" stroke="${col[p]}" stroke-width="1.5"/></svg></td></tr>`;
    }).join("");
  }
  on($('[data-tabs="dash"]'), "click", (e) => {
    const b = e.target.closest("button"); if (!b) return;
    $$('[data-tabs="dash"] button').forEach((x) => x.classList.toggle("on", x === b)); dashPeriod = b.dataset.v; renderDash();
  });

  // ------------------------------------------------------------ journey visuals
  let weights = {};
  function renderJourney() {
    const fp = pool().slice(0, 6);  // six colours at most
    if (!fp.length) return;
    const col = colourOf(), vis = (i) => $(`[data-vis="${i}"] .in`);
    // 1. returns over 5 years, bars either side of zero
    const mx = Math.max(...fp.map((p) => Math.abs(byName[p].r5)), 0.01);
    vis(0).innerHTML = `<div class="lbl" style="color:var(--soft);font-size:.82rem;margin-bottom:12px">Yearly return over 5 years</div><div class="hbars">${fp.map((p) => {
      const r = byName[p].r5, w = Math.abs(r) / mx * 100;
      return `<div class="hb"><span>${esc(p)}</span><div class="lane"><div>${r < 0 ? `<i class="bar neg" data-w="${w}" style="background:${col[p]}"></i>` : ""}</div>
        <div>${r >= 0 ? `<i class="bar" data-w="${w}" style="background:${col[p]}"></i>` : ""}</div></div><em class="${r >= 0 ? "up" : "down"}">${pct(r)}</em></div>`;
    }).join("")}</div>`;
    // 2. correlation of weekly returns
    const R = weeklyReturns(), n = fp.length;
    const corr = (a, b) => { const x = R[a], y = R[b], k = Math.min(x.length, y.length); const xs = x.slice(-k), ys = y.slice(-k);
      const mx_ = xs.reduce((s, v) => s + v, 0) / k, my = ys.reduce((s, v) => s + v, 0) / k; let c = 0, vx = 0, vy = 0;
      for (let i = 0; i < k; i++) { c += (xs[i] - mx_) * (ys[i] - my); vx += (xs[i] - mx_) ** 2; vy += (ys[i] - my) ** 2; } return c / Math.sqrt(vx * vy); };
    let cells = `<div class="lab"></div>` + fp.map((p) => `<div class="lab">${initials(p)}</div>`).join("");
    fp.forEach((a, i) => { cells += `<div class="lab">${initials(a)}</div>` + fp.map((b, j) => { const c = corr(a, b);
      return `<div style="background:rgba(51,140,237,${(0.12 + 0.85 * clamp(c)).toFixed(2)});transition-delay:${(i * n + j) * 30}ms" title="${esc(a)} and ${esc(b)}: ${c.toFixed(2)}">${c.toFixed(2)}</div>`; }).join(""); });
    vis(1).innerHTML = `<div class="lbl" style="color:var(--soft);font-size:.82rem;margin-bottom:10px">How closely weekly returns move together (1 = in step)</div>
      <div class="heat" style="grid-template-columns:28px repeat(${n},1fr);max-width:${70 * n + 40}px">${cells}</div>`;
    // 3. a price range for the next six months
    const p0 = fp[0], d = series("dy", 1e9).vals[p0], lr = d.slice(1).map((x, i) => Math.log(x / d[i]));
    const mu = lr.reduce((s, v) => s + v, 0) / lr.length, sd = Math.sqrt(lr.reduce((s, v) => s + (v - mu) ** 2, 0) / lr.length);
    const ahead = 126, last = d[d.length - 1], hiB = [], loB = [];
    for (let t = 0; t <= ahead; t += 3) { hiB.push([t, last * Math.exp(1.645 * sd * Math.sqrt(t))]); loB.push([t, last * Math.exp(-1.645 * sd * Math.sqrt(t))]); }
    const W = 520, H = 250, all = [...d, ...hiB.map((x) => x[1]), ...loB.map((x) => x[1])], lo = Math.min(...all), hi = Math.max(...all);
    const T = d.length + ahead, X = (t) => t / T * W, Y = (v) => 12 + (1 - (v - lo) / (hi - lo)) * (H - 30);
    const hist = d.map((v, t) => (t ? "L" : "M") + X(t).toFixed(1) + "," + Y(v).toFixed(1)).join("");
    const band = hiB.map(([t, v]) => `${X(d.length - 1 + t).toFixed(1)},${Y(v).toFixed(1)}`).join(" ") + " " +
      loB.slice().reverse().map(([t, v]) => `${X(d.length - 1 + t).toFixed(1)},${Y(v).toFixed(1)}`).join(" ");
    vis(2).innerHTML = `<div class="lbl" style="color:var(--soft);font-size:.82rem">${esc(p0)}: the last year, and where the price could be in 6 months</div>
      <div class="fc" style="height:250px"><svg viewBox="0 0 ${W} ${H}" preserveAspectRatio="none">
      <polygon points="${band}" fill="${col[p0]}" opacity=".18"/>
      <line x1="${X(d.length - 1)}" x2="${W}" y1="${Y(last)}" y2="${Y(last)}" stroke="${col[p0]}" stroke-dasharray="3 5"/>
      <path class="line draw" d="${hist}" stroke="${col[p0]}" vector-effect="non-scaling-stroke"/>
      <text x="${W - 4}" y="${Y(hiB[hiB.length - 1][1]) - 6}" text-anchor="end" fill="#b9bde3" font-size="12">${inr(hiB[hiB.length - 1][1])}</text>
      <text x="${W - 4}" y="${Y(loB[loB.length - 1][1]) + 16}" text-anchor="end" fill="#b9bde3" font-size="12">${inr(loB[loB.length - 1][1])}</text>
      </svg></div><div class="note">Shaded: 9 in 10 outcomes if the past year's daily swings continue. The Forecasting page tests nine real models.</div>`;
    // 4. your own mix: sliders change the risk and return
    fp.forEach((p) => { if (weights[p] == null) weights[p] = 50; });
    Object.keys(weights).forEach((p) => { if (!fp.includes(p)) delete weights[p]; });
    vis(3).innerHTML = `<div class="mix"><svg viewBox="0 0 200 200"></svg><div class="sliders">${fp.map((p) =>
      `<label class="sl"><span>${esc(p)}</span><b data-w="${esc(p)}"></b><input type="range" min="0" max="100" value="${weights[p]}" data-s="${esc(p)}" style="--c:${col[p]}"></label>`).join("")}</div></div>
      <div class="mixstats"><div><b class="ms-r"></b><span>Yearly return</span></div><div><b class="ms-v"></b><span>Yearly risk</span></div><div><b class="ms-s"></b><span>Sharpe ratio</span></div></div>`;
    vis(3).querySelectorAll("input").forEach((inp) => on(inp, "input", () => { weights[inp.dataset.s] = +inp.value; renderMix(); }));
    renderMix();
    // 5. ratings that flip over
    vis(4).innerHTML = `<div class="flips">${fp.map((p) => { const b = byName[p];
      return `<div class="flip"><div><div class="f"><b>${esc(p)}</b><span><span class="badge ${b.rt}">${b.rt}</span></span></div>
        <div class="b"><span>1 year: <b style="color:#fff">${pct(b.r1)}</b><br>5 years: <b style="color:#fff">${pct(b.r5)}</b></span><span>vs ${pct(D.rf, 2)} risk-free</span></div></div></div>`; }).join("")}</div>
      <div class="note" style="margin-top:12px">Strong: beat the risk-free rate over both periods. Mixed: one. Weak: neither.</div>`;
    vis(4).querySelectorAll(".flip").forEach((f) => on(f, "click", () => f.classList.toggle("open")));
    $$(".vis.in .bar").forEach((b) => { b.style.width = b.dataset.w + "%"; });
  }
  function renderMix() {
    const fp = pool().slice(0, 6);
    const col = colourOf(), tot = fp.reduce((s, p) => s + weights[p], 0) || 1, w = fp.map((p) => weights[p] / tot);
    const R = weeklyReturns(), k = Math.min(...fp.map((p) => R[p].length)), M = fp.map((p) => R[p].slice(-k));
    const mean = M.map((r) => r.reduce((s, v) => s + v, 0) / k);
    let ret = 0, vr = 0;
    fp.forEach((_, i) => { ret += w[i] * mean[i] * 52; fp.forEach((__, j) => {
      let c = 0; for (let t = 0; t < k; t++) c += (M[i][t] - mean[i]) * (M[j][t] - mean[j]); vr += w[i] * w[j] * c / (k - 1) * 52; }); });
    const risk = Math.sqrt(vr), simple = Math.exp(ret) - 1;
    const v = $(`[data-vis="3"] .in`);
    v.querySelector(".ms-r").textContent = pct(simple); v.querySelector(".ms-v").textContent = pct(risk);
    v.querySelector(".ms-s").textContent = ((simple - D.rf) / risk).toFixed(2);
    fp.forEach((p, i) => { const b = v.querySelector(`[data-w="${CSS.escape(p)}"]`); if (b) b.textContent = (w[i] * 100).toFixed(0) + "%"; });
    const C = 2 * Math.PI * 78; let off = 0;
    v.querySelector("svg").innerHTML = fp.map((p, i) => { const len = w[i] * C, s = `<circle cx="100" cy="100" r="78" fill="none" stroke="${col[p]}" stroke-width="24"
      stroke-dasharray="${Math.max(len - 2.5, 0)} ${C}" stroke-dashoffset="${-off}"/>`; off += len; return s; }).join("");
  }

  // ------------------------------------------------------------ grow race
  let growYears = 5, amount = 10000, growStart = null;
  const amountFrom = (v) => Math.round(1000 * Math.pow(1000, v / 1000) / 100) * 100;
  function renderGrow() {
    const col = colourOf(), wk = D.wk, len = wk.d.length;
    const start = growStart != null ? growStart : Math.max(0, len - 1 - Math.round(growYears * 52.18));
    growYears = Math.max((len - 1 - start) / 52.18, 1 / 52);
    const gd = $(".gd");
    if (gd) { gd.max = len - 2; gd.value = start; gd.style.setProperty("--p", (start / (len - 2) * 100) + "%");
      $(".gdv").textContent = `${wk.d[start]} (${growYears < 1 ? Math.round(growYears * 12) + " months" : growYears.toFixed(1) + " years"} ago)`; }
    const rows = pool().map((p) => {
      const arr = wk.p[p]; let i = start; while (arr[i] == null) i++;
      return { n: p, v: amount * arr[len - 1] / arr[i], late: i > start, c: col[p] };
    });
    rows.push({ n: `Risk-free T-bill, ${pct(D.rf, 2)}`, v: amount * Math.pow(1 + D.rf, growYears), fd: true });
    if (wk.i && wk.i[start] && wk.i[len - 1]) rows.push({ n: "Bank Nifty (the sector)", v: amount * wk.i[len - 1] / wk.i[start], c: "#8a90b8", idx: true });
    rows.sort((a, b) => b.v - a.v);
    const mx = rows[0].v, lanes = $(".lanes");
    if (lanes.children.length !== rows.length) lanes.innerHTML = rows.map(() => `<div class="rr"><span class="nm"></span><div class="lane"><div class="fill"><b></b></div></div></div>`).join("");
    rows.forEach((r, i) => {
      const el = lanes.children[i], fill = el.querySelector(".fill"), w = Math.max(r.v / mx * 100, 2);
      el.className = "rr" + (r.fd ? " fd" : "") + (r.idx ? " idx" : "") + (i === 0 ? " win" : "");
      el.querySelector(".nm").innerHTML = esc(r.n) + (r.late ? '<br><span class="note">since listing</span>' : "");
      fill.style.background = r.fd ? "" : r.c; fill.style.width = w + "%";
      fill.classList.toggle("out", w < 34);
      countUp(fill.querySelector("b"), r.v, inr, 1200);
    });
    const best = rows.find((r) => !r.fd && !r.idx), fd = rows.find((r) => r.fd);
    const ago = growYears < 1 ? `${Math.round(growYears * 12)} months` : `${+growYears.toFixed(1)} year${growYears >= 1.05 ? "s" : ""}`;
    $(".verdict").innerHTML = `${inr(amount)} in <b>${esc(best.n)}</b> ${ago} ago would be about <b>${inr(best.v)}</b> today, `
      + (best.v > fd.v ? `<b>${(best.v / fd.v).toFixed(1)}×</b> what the risk-free T-bill gave.` : "less than the risk-free T-bill would have given.");
  }
  const gr = $(".gr");
  on(gr, "input", () => { amount = amountFrom(+gr.value); gr.style.setProperty("--p", gr.value / 10 + "%"); $(".gv").textContent = inr(amount); renderGrow(); });
  gr.style.setProperty("--p", "33.3%");
  seg("grow", (v) => { growYears = +v; growStart = null; renderGrow(); });
  on($(".gd"), "input", (e) => { growStart = +e.target.value; renderGrow(); });

  // ------------------------------------------------------------ play: guess the bank
  const game = { score: 0, played: 0, streak: 0, answer: null, done: false };
  const allNames = D.banks.map((b) => b.n);
  const shuffle = (a) => { a = a.slice(); for (let i = a.length - 1; i > 0; i--) { const j = Math.floor(Math.random() * (i + 1)); [a[i], a[j]] = [a[j], a[i]]; } return a; };
  function lineSvg(svg, values, colour) {
    const w = svg.clientWidth || 420, h = svg.clientHeight || 180, lo = Math.min(...values), hi = Math.max(...values), pad = 10;
    const x = (i) => pad + i / (values.length - 1) * (w - 2 * pad), y = (v) => pad + (hi - v) / ((hi - lo) || 1) * (h - 2 * pad);
    const d = values.map((v, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(v).toFixed(1)}`).join("");
    const base = y(values[0]);
    svg.innerHTML = `<line x1="${pad}" x2="${w - pad}" y1="${base}" y2="${base}" stroke="rgba(255,255,255,.15)" stroke-dasharray="3 4"/>
      <path d="${d}" fill="none" stroke="${colour}" stroke-width="2.4" stroke-linejoin="round" stroke-linecap="round" class="gline"/>`;
    const path = svg.querySelector(".gline"), L = path.getTotalLength();
    path.style.strokeDasharray = L; path.style.strokeDashoffset = L;
    requestAnimationFrame(() => { path.style.transition = "stroke-dashoffset 1.1s ease-out"; path.style.strokeDashoffset = 0; });
  }
  function newRound() {
    const wk = D.wk, len = wk.d.length, span = 52;
    let bank, from, tries = 0;
    do { bank = allNames[Math.floor(Math.random() * allNames.length)]; from = Math.floor(Math.random() * Math.max(len - span, 1));
      tries++; } while (tries < 60 && wk.p[bank].slice(from, from + span).some((v) => v == null));
    const values = wk.p[bank].slice(from, from + span);
    game.answer = { bank, from, to: Math.min(from + span - 1, len - 1), move: values[values.length - 1] / values[0] - 1 };
    game.done = false;
    const others = shuffle(allNames.filter((n) => n !== bank)).slice(0, 2);
    $(".gopts").innerHTML = shuffle([bank, ...others]).map((n) => `<button class="gopt" data-pick="${esc(n)}">${esc(n)}</button>`).join("");
    $(".gres").innerHTML = ""; $(".gnext").classList.remove("show");
    $(".gperiod").textContent = "52 weeks · dashed line = where it started";
    lineSvg($(".gchart svg"), values, "#8b93ff");
  }
  on($(".gopts"), "click", (e) => {
    const b = e.target.closest(".gopt"); if (!b || game.done) return;
    game.done = true; game.played++;
    const right = b.dataset.pick === game.answer.bank;
    if (right) { game.score++; game.streak++; } else game.streak = 0;
    $$(".gopt").forEach((o) => { o.classList.toggle("right", o.dataset.pick === game.answer.bank); o.classList.toggle("wrong", o === b && !right); o.disabled = true; });
    const a = game.answer, wk = D.wk;
    $(".gres").innerHTML = `${right ? "<b class='ok'>Right!</b>" : "<b class='no'>Not this time.</b>"} It was <b>${esc(a.bank)}</b>, ${wk.d[a.from]} to ${wk.d[a.to]}:
      <b>${pct(a.move, 0, true)}</b>.${game.streak >= 3 ? ` ${game.streak} in a row!` : ""}`;
    $(".gscore").textContent = `${game.score} of ${game.played} right`;
    $(".gperiod").textContent = `${wk.d[a.from]} to ${wk.d[a.to]}`;
    $(".gnext").classList.add("show");
  });
  on($(".gnext"), "click", newRound);

  // ------------------------------------------------------------ play: head to head
  const ROUNDS = [
    { k: "r1", t: "Return, last year", hi: true, f: (v) => pct(v, 1, true) },
    { k: "r5", t: "Yearly return, 5 years", hi: true, f: (v) => pct(v, 1, true) },
    { k: "v5", t: "Yearly risk (lower wins)", hi: false, f: (v) => pct(v, 0) },
    { k: "f5", t: "Worst fall, 5 years (smaller wins)", hi: true, f: (v) => pct(v, 0) },
    { k: "c5", t: "Last 5 trading days", hi: true, f: (v) => pct(v, 1, true) },
  ];
  const sels = $$(".dsel"), opts = allNames.slice().sort().map((n) => `<option value="${esc(n)}">${esc(n)}</option>`).join("");
  sels.forEach((s) => { s.innerHTML = opts; });
  const firstTwo = (picks.length >= 2 ? picks : ["YES Bank", "Federal Bank"]).filter((n) => byName[n]);
  sels[0].value = firstTwo[0] || allNames[0]; sels[1].value = firstTwo[1] || allNames[1];
  let duelTimer = null;
  function duel() {
    clearTimeout(duelTimer);
    const A = byName[sels[0].value], B = byName[sels[1].value];
    if (!A || !B || A === B) { $(".dwin").innerHTML = "Pick two different banks."; return; }
    const col = ["#338ced", "#e76624"], score = [0, 0];
    $(".drounds").innerHTML = ROUNDS.map((r) => `<div class="dr"><span class="dt">${esc(r.t)}</span>
      <div class="dbar"><b class="dv l"></b><div class="dtrack"><i class="dl"></i><i class="dm"></i><i class="dri"></i></div><b class="dv r"></b></div></div>`).join("");
    $(".dwin").innerHTML = "";
    ROUNDS.forEach((r, i) => {
      duelTimer = setTimeout(() => {
        const a = A[r.k], b = B[r.k], row = $$(".dr")[i];
        if (!row) return;
        const ok = a != null && b != null && !isNaN(a) && !isNaN(b);
        const win = !ok || a === b ? -1 : ((a > b) === r.hi ? 0 : 1);
        if (win >= 0) score[win]++;
        row.querySelector(".dv.l").textContent = ok ? r.f(a) : "–"; row.querySelector(".dv.r").textContent = ok ? r.f(b) : "–";
        const sa = Math.abs(a) || 0, sb = Math.abs(b) || 0, tot = sa + sb || 1;
        row.querySelector(".dl").style.cssText = `width:${sa / tot * 50}%;background:${col[0]}`;
        row.querySelector(".dri").style.cssText = `width:${sb / tot * 50}%;background:${col[1]}`;
        row.classList.add("in", win === 0 ? "lw" : win === 1 ? "rw" : "tie");
        if (i === ROUNDS.length - 1) {
          const msg = score[0] === score[1] ? `A draw, ${score[0]}–${score[1]}.`
            : `<b>${esc((score[0] > score[1] ? A : B).n)}</b> wins ${Math.max(...score)}–${Math.min(...score)}.`;
          $(".dwin").innerHTML = `${msg} <a data-go="${esc(D.profile)}" data-bank="${esc((score[0] >= score[1] ? A : B).n)}">See its profile</a>`;
        }
      }, 450 + i * 650);
    });
    $(".dpick").style.setProperty("--a", col[0]); $(".dpick").style.setProperty("--b", col[1]);
  }
  on($(".dgo"), "click", duel);
  requestAnimationFrame(newRound);

  // ------------------------------------------------------------ everything that follows the picks
  function refreshPicks() {
    savePicks();
    const col = colourOf();
    $(".picks .n").textContent = picks.length ? `${picks.length} of ${MOST} picked` : "None yet";
    $(".plist").innerHTML = picks.map((p) => `<div class="pk"><i style="background:${col[p]}"></i><span>${esc(p)}</span>
      <em>${pct(byName[p].r5)}</em><button data-rm="${esc(p)}" aria-label="Remove ${esc(p)}">${ICON.x}</button></div>`).join("")
      || `<div class="pempty">Search for any bank above, ${isTouch ? "tap" : "click"} dots on the map, or try a quick pick below.</div>`;
    $(".go2").classList.toggle("off", picks.length < 2);
    $(".dash-who").textContent = picks.length ? `${picks.length} bank${picks.length > 1 ? "s" : ""} you picked` : "Six largest banks";
    $(".dash-note").textContent = picks.length ? "Prices, growth and ratings for the banks you picked, live from the market."
      : "Live prices, growth and ratings for the six largest listed banks. Pick banks above and this follows your choice.";
    $(".fabn").textContent = picks.length >= 2 ? picks.length + " banks" : "";
    paintDots(); renderDash(); renderJourney(); renderGrow();
  }

  // ------------------------------------------------------------ WebGL particle wave
  const canvas = $(".hero canvas");
  let gl = null, prog, raf = 0, heroOn = true;
  const mouse = { x: 0, y: 0, tx: 0, ty: 0 };
  let scrollK = 0;
  try { gl = canvas.getContext("webgl", { antialias: true, alpha: true, premultipliedAlpha: false }); } catch (e) { gl = null; }
  if (gl) {
    const vs = `attribute vec2 g; uniform float t, sc, asp, size; uniform vec2 m; varying float h; varying float f;
      void main(){ float x=g.x*2.4, z=g.y*1.5;
        float y=sin(x*1.9+t*.55)*.16+sin(z*3.1-t*.42)*.11+sin((x+z)*4.2+t*.9)*.045;
        float d=distance(vec2(x,z), vec2(m.x*2.4, -m.y*1.5));
        y+=.2*exp(-d*d*2.6)*sin(d*9.-t*3.);
        h=y; vec3 p=vec3(x, y-.42-sc*.35, z);
        float a=.5+sc*.45, c=cos(a), s=sin(a);
        vec3 q=vec3(p.x, p.y*c-p.z*s, p.y*s+p.z*c+2.55);
        gl_Position=vec4(q.x*1.55/asp, q.y*1.55+.05, 0., q.z);
        gl_PointSize=size/q.z;
        f=smoothstep(4.2,2.,q.z)*smoothstep(1.,.72,abs(g.x))*(1.-sc*.6); }`;
    const fs = `precision mediump float; varying float h; varying float f;
      void main(){ vec2 c=gl_PointCoord-.5; float r=length(c); if(r>.5) discard;
        float a=smoothstep(.5,0.,r);
        vec3 col=mix(vec3(.16,.30,.92), vec3(.62,.58,1.), clamp(h*2.6+.5,0.,1.));
        col=mix(col, vec3(.84,1.,.25), smoothstep(.2,.3,h)*.7);
        gl_FragColor=vec4(col, a*f*.9); }`;
    const sh = (type, src) => { const s = gl.createShader(type); gl.shaderSource(s, src); gl.compileShader(s); return s; };
    prog = gl.createProgram();
    gl.attachShader(prog, sh(gl.VERTEX_SHADER, vs)); gl.attachShader(prog, sh(gl.FRAGMENT_SHADER, fs)); gl.linkProgram(prog);
    if (!gl.getProgramParameter(prog, gl.LINK_STATUS)) gl = null;
  }
  if (gl) {
    const nx = phone ? 110 : 210, nz = phone ? 60 : 110, pts = new Float32Array(nx * nz * 2);
    let k = 0;
    for (let i = 0; i < nx; i++) for (let j = 0; j < nz; j++) { pts[k++] = i / (nx - 1) * 2 - 1; pts[k++] = j / (nz - 1) * 2 - 1; }
    gl.useProgram(prog);
    const buf = gl.createBuffer(); gl.bindBuffer(gl.ARRAY_BUFFER, buf); gl.bufferData(gl.ARRAY_BUFFER, pts, gl.STATIC_DRAW);
    const loc = gl.getAttribLocation(prog, "g"); gl.enableVertexAttribArray(loc); gl.vertexAttribPointer(loc, 2, gl.FLOAT, false, 0, 0);
    const U = Object.fromEntries(["t", "sc", "asp", "size", "m"].map((u) => [u, gl.getUniformLocation(prog, u)]));
    gl.enable(gl.BLEND); gl.blendFunc(gl.SRC_ALPHA, gl.ONE);
    const t0 = performance.now();
    const resize = () => {
      const dpr = Math.min(devicePixelRatio || 1, 2), w = canvas.clientWidth, h = canvas.clientHeight;
      canvas.width = w * dpr; canvas.height = h * dpr; gl.viewport(0, 0, canvas.width, canvas.height);
      gl.uniform1f(U.asp, w / h); gl.uniform1f(U.size, (phone ? 5 : 6.5) * dpr);
    };
    resize();
    on(window, "resize", resize);
    const frame = (now) => {
      raf = requestAnimationFrame(frame);
      if (!heroOn) return;
      mouse.x += (mouse.tx - mouse.x) * 0.05; mouse.y += (mouse.ty - mouse.y) * 0.05;
      gl.clearColor(0, 0, 0, 0); gl.clear(gl.COLOR_BUFFER_BIT);
      gl.uniform1f(U.t, (now - t0) / 1000); gl.uniform1f(U.sc, scrollK); gl.uniform2f(U.m, mouse.x, mouse.y);
      gl.drawArrays(gl.POINTS, 0, nx * nz);
    };
    raf = requestAnimationFrame(frame);
  }
  on($(".hero"), "pointermove", (e) => {
    const r = canvas.getBoundingClientRect();
    mouse.tx = (e.clientX - r.left) / r.width * 2 - 1; mouse.ty = (e.clientY - r.top) / r.height * 2 - 1;
  });

  // ------------------------------------------------------------ scroll: progress, parallax, the dashboard tilt
  const progress = $(".progress"), planet = $(".planet"), app = $(".app"), fab = $(".fab");
  const tabs = $$(".tabbar a"), navLinks = $$(".pill .links a");
  // The left-hand menu: a tab on the left edge slides out every step and page
  const sideTab = $(".sidetab"), sideMenu = $(".sidemenu");
  const setMenu = (open, step) => {
    root.classList.toggle("menu-open", open);
    // Opened from a step on the page: jump to that step's pages and light them up
    $$(".smgroup").forEach((g, gi) => g.classList.toggle("focus", open && step === gi));
    const body = $(".smbody"), target = step != null ? $$(".smgroup")[step] : null;
    if (open && target) body.scrollTo({ top: target.getBoundingClientRect().top - body.getBoundingClientRect().top + body.scrollTop - 6, behavior: "instant" });
    else if (open) body.scrollTo({ top: 0, behavior: "instant" });
    sideTab.setAttribute("aria-expanded", String(open));
    sideMenu.setAttribute("aria-hidden", String(!open));
  };
  on(sideTab, "click", (e) => { e.preventDefault(); setMenu(!root.classList.contains("menu-open")); });
  $$("[data-menu]").forEach((a) => on(a, "click", (e) => { e.preventDefault(); e.stopPropagation(); setMenu(true, +a.dataset.menu); }));
  on($(".sidescrim"), "click", () => setMenu(false));
  on($(".smclose"), "click", (e) => { e.preventDefault(); setMenu(false); });
  $$(".smhome").forEach((a) => on(a, "click", () => setMenu(false)));
  on(document, "keydown", (e) => { if (e.key === "Escape" && root.classList.contains("menu-open")) setMenu(false); });
  // The phone's Search tab: back to the top and straight into the search box
  on($(".tabbar .tsearch"), "click", (e) => {
    e.preventDefault();
    scroller.scrollTo({ top: 0, behavior: "smooth" });
    setTimeout(() => { const box = $(".hero-s input"); if (box) box.focus({ preventScroll: true }); }, 550);
  });
  const onScroll = () => {
    const st = scroller.scrollTop, vh = scroller.clientHeight, max = scroller.scrollHeight - vh;
    progress.style.transform = `scaleX(${clamp(st / (max || 1))})`;
    root.classList.toggle("scrolled", st > (phone ? 4 : 40));
    scrollK = clamp(st / vh);
    heroOn = st < vh * 1.1;
    planet.style.transform = `translate3d(0, ${st * 0.25}px, 0) rotate(${st * 0.02}deg)`;
    if (!phone) {
      // Tilted while it comes up from the bottom, flat once its top reaches a third of the way down the screen
      const r = app.getBoundingClientRect(), k = clamp((vh - r.top) / (vh * 0.67));
      app.style.transform = `perspective(1600px) rotateX(${(1 - k) * 24}deg) scale(${0.9 + 0.1 * k})`;
    }
    fab.classList.toggle("on", st > vh * 0.8);
    const ids = ["ft-top", "ft-universe", "ft-dash", "ft-journey", "ft-grow"];
    let cur = ids[0];
    ids.forEach((id) => { const el = root.querySelector("#" + id); if (el && el.getBoundingClientRect().top < vh * 0.45) cur = id; });
    tabs.forEach((a) => a.classList.toggle("on", a.dataset.t === cur));
    navLinks.forEach((a) => a.classList.toggle("on", a.getAttribute("href") === "#" + cur));
  };
  on(scroller, "scroll", onScroll, { passive: true });

  // ------------------------------------------------------------ reveal on scroll
  const io = new IntersectionObserver((entries) => entries.forEach((en) => {
    if (!en.isIntersecting) return;
    en.target.classList.add("in");
    en.target.querySelectorAll(".bar").forEach((b) => { b.style.width = b.dataset.w + "%"; });
    io.unobserve(en.target);
  }), { threshold: 0.18 });
  $$("[data-reveal]").forEach((el) => io.observe(el));
  cleanups.push(() => io.disconnect());

  // ------------------------------------------------------------ cursor and magnetic buttons
  if (!isTouch) {
    const cur = $(".cur"), ring = $(".cur-ring"), pos = { x: -100, y: -100, rx: -100, ry: -100 };
    let craf;
    on(window, "pointermove", (e) => {
      pos.x = e.clientX; pos.y = e.clientY;
      cur.style.transform = `translate(${pos.x}px, ${pos.y}px)`;
      ring.classList.toggle("big", !!e.target.closest?.(".ft a, .ft button, .ft [data-pick], .ft input"));
    });
    const loop = () => { pos.rx += (pos.x - pos.rx) * 0.16; pos.ry += (pos.y - pos.ry) * 0.16;
      ring.style.transform = `translate(${pos.rx}px, ${pos.ry}px)`; craf = requestAnimationFrame(loop); };
    craf = requestAnimationFrame(loop);
    cleanups.push(() => cancelAnimationFrame(craf));
    $$(".mag").forEach((b) => {
      on(b, "pointermove", (e) => { const r = b.getBoundingClientRect();
        b.style.transform = `translate(${(e.clientX - r.left - r.width / 2) * 0.22}px, ${(e.clientY - r.top - r.height / 2) * 0.3}px)`; });
      on(b, "pointerleave", () => { b.style.transform = ""; });
    });
  }

  // ------------------------------------------------------------ start
  if ((phone ? "Phone" : "Desktop") !== D.view) setTimeout(() => send({ w: innerWidth }), 300);  // tell Python the real screen
  initUniverse();
  drawHeat();
  refreshPicks();
  onScroll();
  requestAnimationFrame(() => requestAnimationFrame(() => root.classList.add("ready")));
  const cnt = $(".cnt"); setTimeout(() => countUp(cnt, +cnt.dataset.to, (v) => Math.round(v), 1600), 500);
  let rt;
  on(window, "resize", () => { clearTimeout(rt); rt = setTimeout(() => { layoutUniverse(); renderDash(); drawHeat(); }, 150); });

  const cleanup = () => {
    cancelAnimationFrame(raf);
    cleanups.forEach((f) => { try { f(); } catch (e) { /* ignore */ } });
    if (gl) { const ext = gl.getExtension("WEBGL_lose_context"); if (ext) ext.loseContext(); }
    if (window.__ftCleanup === cleanup) window.__ftCleanup = null;
  };
  window.__ftCleanup = cleanup;
  return cleanup;
}
