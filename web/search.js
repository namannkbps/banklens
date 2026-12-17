// BankLens top-bar search: type a bank's name on any analysis page and jump straight to its profile.
// The box is placed in the app's top bar, between the menu and the toolbar, and stays there from page to page.
export default function (component) {
  const { data, setTriggerValue } = component;
  const D = typeof data === "string" ? JSON.parse(data) : data;
  if (!D || !D.banks) return;
  const S = (window.__ftTop = window.__ftTop || {});
  S.banks = D.banks; S.largest = D.largest || []; S.send = setTriggerValue;
  // Phone or desktop layout follows the screen: report the width when Python's guess is wrong
  S.view = D.view; S.cut = D.phone_width || 760;
  S.check = () => {
    const want = innerWidth < S.cut ? "Phone" : "Desktop";
    if (want !== S.view) { S.view = want; S.send("screen", { w: innerWidth, at: Date.now() }); }
  };
  S.check();
  // The visible height (it shrinks when the phone keyboard opens), so the list never runs under the keyboard
  if (!S.vv && window.visualViewport) {
    S.vv = true;
    const fit = () => document.documentElement.style.setProperty("--ft-vvh", `${visualViewport.height}px`);
    visualViewport.addEventListener("resize", fit); fit();
  }
  if (S.box && document.body.contains(S.box)) { S.place(); return; }

  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const ICON = '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" stroke-linecap="round"><circle cx="11" cy="11" r="7"/><path d="m20 20-3.5-3.5"/></svg>';
  const box = document.createElement("div");
  box.id = "ft-topsearch"; box.setAttribute("role", "search");
  box.innerHTML = `<button class="ts-open" aria-label="Search a bank">${ICON}</button>
    <label class="ts-field">${ICON}<input placeholder="Search a bank" aria-label="Search any Indian bank" autocomplete="off" spellcheck="false"><kbd>/</kbd></label>
    <div class="ts-list" role="listbox"></div>`;
  document.body.appendChild(box);
  S.box = box;
  const input = box.querySelector("input"), list = box.querySelector(".ts-list");
  let found = [], active = 0;

  const abbr = (n) => n.split(/\s+/).map((w) => w[0]).join("").toLowerCase();
  const find = (q) => {
    q = q.trim().toLowerCase();
    const byName = Object.fromEntries(S.banks.map((b) => [b.n, b]));
    if (!q) return S.largest.map((n) => byName[n]).filter(Boolean);
    const score = (b) => {
      const n = b.n.toLowerCase(), t = (b.t || "").toLowerCase();
      if (t === q || abbr(b.n) === q) return 0;
      if (n.startsWith(q) || t.startsWith(q)) return 1;
      if (n.split(/\s+/).some((w) => w.startsWith(q))) return 2;
      if (n.includes(q) || abbr(b.n).startsWith(q)) return 3;
      return 9;
    };
    return S.banks.map((b) => [score(b), b]).filter(([k]) => k !== 9).sort((a, b) => a[0] - b[0]).map(([, b]) => b).slice(0, 8);
  };
  const draw = () => {
    found = find(input.value);
    const head = input.value.trim() ? "" : `<div class="ts-h">Largest banks</div>`;
    list.innerHTML = head + (found.map((b, i) => `<div class="ts-row${i === active ? " on" : ""}" data-i="${i}" role="option">
        <div><b>${esc(b.n)}</b><span>NSE: ${esc(b.t || "")} · ${esc(b.g)}</span></div>
        <em>₹${b.p.toLocaleString("en-IN", { maximumFractionDigits: 2 })}<small class="${b.c >= 0 ? "up" : "down"}">${b.c >= 0 ? "+" : ""}${(b.c * 100).toFixed(2)}%</small></em></div>`).join("")
      || `<div class="ts-h">No listed bank matches "${esc(input.value)}"</div>`);
    box.classList.add("open");
  };
  const go = (b) => {
    if (!b) return;
    input.value = ""; input.blur(); box.classList.remove("open", "wide");
    box.classList.add("busy");
    S.send("pick", { bank: b.n, at: Date.now() });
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
    const row = e.target.closest(".ts-row");
    if (row) go(found[+row.dataset.i]);
  });
  box.querySelector(".ts-open").addEventListener("click", () => { box.classList.add("wide"); input.focus(); });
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
    const room = innerWidth - right - navEnd - 20;
    box.style.right = right + "px";
    box.style.top = (h.top + (h.height - 36) / 2) + "px";
    box.classList.toggle("tight", room < 190 || innerWidth <= 640);
    box.style.setProperty("--w", Math.max(190, Math.min(300, room)) + "px");
  };
  window.addEventListener("resize", S.place);
  let resized;
  window.addEventListener("resize", () => { clearTimeout(resized); resized = setTimeout(() => S.check(), 400); });
  new ResizeObserver(S.place).observe(document.body);
  setTimeout(S.place, 50); setInterval(S.place, 1000);  // the toolbar can change width (status messages)
}
