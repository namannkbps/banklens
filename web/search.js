// AXIOM top-bar search on every analysis page: find a bank (opens its profile), a page (opens it)
// or a term such as "Sharpe" (shows what it means and opens the page that uses it).
// It also keeps the visitor's place: the last step page they opened is remembered in their own browser,
// so the home page can offer "Continue where you left off". Nothing is stored on a server.
export default function (component) {
  const { data, setTriggerValue } = component;
  const D = typeof data === "string" ? JSON.parse(data) : data;
  if (!D || !D.banks) return;
  const S = (window.__ftTop = window.__ftTop || {});
  S.banks = D.banks; S.largest = D.largest || []; S.send = setTriggerValue;
  S.pages = (D.find && D.find.pages) || []; S.terms = (D.find && D.find.terms) || [];
  S.share = D.share || "";
  // Phone or desktop layout follows the screen: report the width when Python's guess is wrong
  S.view = D.view; S.cut = D.phone_width || 760;
  S.check = () => {
    const want = innerWidth < S.cut ? "Phone" : "Desktop";
    if (want !== S.view) { S.view = want; S.send("screen", { w: innerWidth, at: Date.now() }); }
  };
  S.check();
  remember(D, S);
  // The visible height (it shrinks when the phone keyboard opens), so the list never runs under the keyboard
  if (!S.vv && window.visualViewport) {
    S.vv = true;
    const fit = () => document.documentElement.style.setProperty("--ft-vvh", `${visualViewport.height}px`);
    visualViewport.addEventListener("resize", fit); fit();
  }
  if (S.box && document.body.contains(S.box)) { S.place(); return; }

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
  const SHARE = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round" stroke-linejoin="round"><circle cx="18" cy="5" r="3"/><circle cx="6" cy="12" r="3"/><circle cx="18" cy="19" r="3"/><path d="m8.6 13.5 6.8 4M15.4 6.5l-6.8 4"/></svg>';
  const box = document.createElement("div");
  box.id = "ft-topsearch"; box.setAttribute("role", "search");
  box.innerHTML = `<button class="ts-share" aria-label="Share this page" title="Share this page">${SHARE}<span>Share</span></button>
    <button class="ts-open" aria-label="Search">${ICON}</button>
    <label class="ts-field">${ICON}<input placeholder="Search banks, pages, terms" aria-label="Search banks, pages and terms" autocomplete="off" spellcheck="false"><kbd>/</kbd></label>
    <div class="ts-list" role="listbox"></div>`;
  document.body.appendChild(box);
  S.box = box;
  const input = box.querySelector("input"), list = box.querySelector(".ts-list");
  let found = [], active = 0;

  const abbr = (n) => n.split(/\s+/).map((w) => w[0]).join("").toLowerCase();
  const words = (s) => String(s || "").toLowerCase().split(/[^a-z0-9/&-]+/).filter(Boolean);
  // 1: title starts with it, 2: a word of the title does, 3: a keyword does, 4: it appears in the description
  const hit = (q, title, extra) => {
    const t = title.toLowerCase();
    if (t.startsWith(q)) return 1;
    if (words(title).some((w) => w.startsWith(q))) return 2;
    if (q.length >= 2 && words(extra).some((w) => w.startsWith(q))) return 3;
    if (q.length >= 4 && extra.toLowerCase().includes(q)) return 4;
    return 9;
  };
  const ranked = (items, score, most) => items.map((x) => [score(x), x]).filter(([k]) => k < 9).sort((a, b) => a[0] - b[0]).slice(0, most);
  const find = (q) => {
    q = q.trim().toLowerCase();
    const byName = Object.fromEntries(S.banks.map((b) => [b.n, b]));
    if (!q) return S.largest.map((n) => byName[n]).filter(Boolean).map((b) => ({ kind: "bank", b }));
    const banks = ranked(S.banks, (b) => {
      const n = b.n.toLowerCase(), t = (b.t || "").toLowerCase();
      if (t === q || abbr(b.n) === q) return 0;
      if (n.startsWith(q) || t.startsWith(q)) return 1;
      if (n.split(/\s+/).some((w) => w.startsWith(q))) return 2;
      if (n.includes(q) || abbr(b.n).startsWith(q)) return 3;
      return 9;
    }, 6);
    const pages = ranked(S.pages, (p) => hit(q, p.t, `${p.k} ${p.x}`), 4);
    const terms = ranked(S.terms, (t) => hit(q, t.t, t.x), 3);
    // The group with the closest match comes first; banks win a tie
    const groups = [["bank", banks, "Banks"], ["page", pages, "Pages"], ["term", terms, "What it means"]].filter((g) => g[1].length);
    groups.sort((a, b) => a[1][0][0] - b[1][0][0]);
    return groups.flatMap(([kind, rows, head]) => rows.map(([, x], i) => ({ kind, head: i === 0 ? head : "", ...(kind === "bank" ? { b: x } : { x }) })));
  };
  const row = (r, i) => {
    const on = i === active ? " on" : "";
    const head = r.head ? `<div class="ts-h">${r.head}</div>` : "";
    if (r.kind === "bank") {
      const b = r.b;
      return `${head}<div class="ts-row${on}" data-i="${i}" role="option">
        <div><b>${esc(b.n)}</b><span>NSE: ${esc(b.t || "")} · ${esc(b.g)}</span></div>
        <em>₹${b.p.toLocaleString("en-IN", { maximumFractionDigits: 2 })}<small class="${b.c >= 0 ? "up" : "down"}">${b.c >= 0 ? "+" : ""}${(b.c * 100).toFixed(2)}%</small></em></div>`;
    }
    const x = r.x;
    if (r.kind === "page") {
      return `${head}<div class="ts-row pg${on}" data-i="${i}" role="option">
        <div><b>${esc(x.t)}</b><span>${esc(x.s)} · ${esc(x.x)}</span></div><em class="go">Open →</em></div>`;
    }
    return `${head}<div class="ts-row tm${on}" data-i="${i}" role="option">
      <div><b>${esc(x.t)}</b><span>${esc(x.x)}</span></div><em class="go">${esc(x.w)} →</em></div>`;
  };
  const draw = () => {
    found = find(input.value);
    const q = input.value.trim();
    const head = q ? "" : `<div class="ts-h">Largest banks</div>`;
    const tip = q ? "" : `<div class="ts-tip">Also finds pages and terms: try <b>forecast</b> or <b>Sharpe</b></div>`;
    list.innerHTML = head + (found.map(row).join("") || `<div class="ts-h none">Nothing matches "${esc(q)}". Try a bank, a page or a term like Sharpe.</div>`) + tip;
    box.classList.add("open");
    const on = list.querySelector(".ts-row.on");
    if (on) on.scrollIntoView({ block: "nearest" });
  };
  const go = (r) => {
    if (!r) return;
    input.value = ""; input.blur(); box.classList.remove("open", "wide");
    box.classList.add("busy");
    if (r.kind === "bank") S.send("pick", { bank: r.b.n, at: Date.now() });
    else S.send("pick", { page: r.x.p, at: Date.now() });
  };
  input.addEventListener("focus", () => { active = 0; box.classList.add("wide"); draw(); });
  input.addEventListener("input", () => { active = 0; draw(); });
  input.addEventListener("keydown", (e) => {
    if (e.key === "ArrowDown" || e.key === "ArrowUp") {
      e.preventDefault(); active = (active + (e.key === "ArrowDown" ? 1 : found.length - 1)) % Math.max(found.length, 1); draw();
    } else if (e.key === "Enter") { e.preventDefault(); go(found[active]); }
    else if (e.key === "Escape") { input.blur(); }
  });
  input.addEventListener("blur", () => setTimeout(() => box.classList.remove("open", "wide"), 120));
  list.addEventListener("mousedown", (e) => {
    e.preventDefault();
    const r = e.target.closest(".ts-row");
    if (r) go(found[+r.dataset.i]);
  });
  box.querySelector(".ts-open").addEventListener("click", () => { box.classList.add("wide"); input.focus(); });
  box.querySelector(".ts-share").addEventListener("click", () => {
    if (window.__blShare) window.__blShare({ text: S.share });
  });
  document.addEventListener("keydown", (e) => {
    if (e.key !== "/" || document.querySelector(".ft") || /input|textarea|select/i.test(document.activeElement?.tagName || "")) return;
    e.preventDefault(); input.focus();
  });

  // Sit in the top bar: just left of the toolbar, and never over the menu links
  S.place = () => {
    box.classList.remove("busy");
    const header = document.querySelector('[data-testid="stHeader"]');
    if (!header) return;
    const h = header.getBoundingClientRect();
    let edge = innerWidth - 8;  // left edge of the toolbar buttons on the right
    header.querySelectorAll('[data-testid="stStatusWidget"], [data-testid="stToolbarActions"], [data-testid="stMainMenu"], [data-testid="stAppDeployButton"]')
      .forEach((el) => { const r = el.getBoundingClientRect(); if (r.width > 0 && r.left > innerWidth / 2) edge = Math.min(edge, r.left); });
    const right = innerWidth - edge + 10;
    let navEnd = 0;
    document.querySelectorAll('[data-testid="stTopNavLink"], [data-testid="stTopNavSection"], [data-testid="stExpandSidebarButton"], [data-testid="stSidebarCollapsedControl"]')
      .forEach((el) => { const r = el.getBoundingClientRect(); if (r.width && r.top >= h.top - 5 && r.bottom <= h.bottom + 5) navEnd = Math.max(navEnd, r.right); });
    // The menu does not know about these boxes, so tell it where to stop. What does not fit goes into its own "more" list
    const nav = document.querySelector('[data-testid="stTopNav"]'), more = nav && nav.querySelector(".rc-overflow-item-rest");
    if (nav && navEnd && !(more && more.getBoundingClientRect().width && getComputedStyle(more).opacity !== "0")) S.navFull = navEnd + 6;
    if (nav) navEnd = S.navFull || 926;
    const room = innerWidth - right - navEnd - 14 - 96;  // 96: the Share button
    box.style.right = right + "px";
    box.style.top = (h.top + (h.height - 36) / 2) + "px";
    const tight = room < 170 || innerWidth <= 640;
    box.classList.toggle("tight", tight);
    if (nav) nav.style.maxWidth = (tight ? innerWidth - right - 80 - 14 : navEnd + 4) + "px";
    box.style.setProperty("--w", Math.max(170, Math.min(300, room)) + "px");
  };
  window.addEventListener("resize", S.place);
  let resized;
  window.addEventListener("resize", () => { clearTimeout(resized); resized = setTimeout(() => S.check(), 400); });
  new ResizeObserver(S.place).observe(document.body);
  setTimeout(S.place, 50); setInterval(S.place, 1000);  // the toolbar can change width (status messages)
}

// Keep the visitor's place in their own browser: the last step page and every page opened so far.
// Once per visit, pages opened on earlier visits are sent back, so the step ticks survive a refresh.
function remember(D, S) {
  try {
    const seen = new Set(JSON.parse(localStorage.getItem("banklens_seen") || "[]"));
    if (D.here) {
      localStorage.setItem("banklens_last", JSON.stringify({ ...D.here, at: Date.now() }));
      seen.add(D.here.t);
      localStorage.setItem("banklens_seen", JSON.stringify([...seen]));
    }
    if (!sessionStorage.getItem("banklens_seen_sent")) {
      sessionStorage.setItem("banklens_seen_sent", "1");
      const have = new Set(D.seen || []);
      if ([...seen].some((t) => !have.has(t))) S.send("seen", { titles: [...seen], at: Date.now() });
    }
  } catch (e) { /* storage blocked: the app works as before */ }
}
