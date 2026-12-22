// Axi, the helper bot: draws the waving bot and its chat window, on every page. The answers come from AXBrain
// (web/bot_brain.js, joined to the top of this file). The chat is kept for this visit in the visitor's own browser.
export default function (component) {
  const { data, setTriggerValue } = component;
  const D = typeof data === "string" ? JSON.parse(data) : data;
  if (!D || !D.banks) return;
  const S = (window.__axBot = window.__axBot || {});
  S.send = setTriggerValue;
  S.brain = AXBrain.make(D);
  S.ai = !!D.ai; S.wait = S.wait || {};
  if (D.reply && S.wait[D.reply.id]) { S.wait[D.reply.id](D.reply); delete S.wait[D.reply.id]; }
  S.fine = () => { const f = S.box && S.box.querySelector(".ax-fine"); if (f) f.textContent = S.ai ? "For learning, not investment advice. Open questions go to an AI service, which can be wrong: don't share personal details." : "For learning, not investment advice. Topics I don't know are looked up on Wikipedia."; };
  S.fine();
  if (S.box && document.body.contains(S.box)) return;
  document.getElementById("ax-bot")?.remove();

  const keep = (k, v) => { try { if (v === undefined) return JSON.parse(sessionStorage.getItem(k)); sessionStorage.setItem(k, JSON.stringify(v)); } catch (e) { return null; } };
  const esc = AXBrain.esc;
  const FACE = `<svg viewBox="0 0 100 100" aria-hidden="true">
    <defs><linearGradient id="ax-bg" x1="0" y1="0" x2="1" y2="1"><stop offset="0" stop-color="#8b93ff"/><stop offset="1" stop-color="#3a42b8"/></linearGradient>
    <clipPath id="ax-cut"><circle cx="50" cy="50" r="47"/></clipPath></defs>
    <circle cx="50" cy="50" r="48" fill="url(#ax-bg)" stroke="#d7ff3f" stroke-width="3"/>
    <g clip-path="url(#ax-cut)"><rect x="25" y="68" width="50" height="40" rx="16" fill="#eef0ff"/><path d="M39 84l7-6 6 4 9-9" fill="none" stroke="#3a42b8" stroke-width="3.4" stroke-linecap="round" stroke-linejoin="round"/>
      <path d="M27 76q-10 6-11 20" fill="none" stroke="#eef0ff" stroke-width="8" stroke-linecap="round"/></g>
    <path d="M50 23v-9" stroke="#eef0ff" stroke-width="4" stroke-linecap="round"/><circle class="ax-tip" cx="50" cy="11" r="5" fill="#d7ff3f"/>
    <rect x="21" y="23" width="58" height="42" rx="17" fill="#eef0ff"/><rect x="28" y="31" width="44" height="26" rx="12" fill="#0c1133"/>
    <g class="ax-eyes" fill="#d7ff3f"><circle cx="41" cy="42" r="4.6"/><circle cx="59" cy="42" r="4.6"/></g><path d="M44 50q6 4.5 12 0" fill="none" stroke="#d7ff3f" stroke-width="2.8" stroke-linecap="round"/>
    <g class="ax-arm"><path d="M77 78Q95 72 99 46" fill="none" stroke="#eef0ff" stroke-width="9" stroke-linecap="round"/>
      <g transform="translate(3 -6)"><g stroke="#eef0ff" stroke-width="6" stroke-linecap="round"><path d="M93 38l-6-10M98 35l0-13M103 38l6-10M91 45l-9-4"/></g><circle cx="98" cy="42" r="10" fill="#eef0ff"/><circle cx="98" cy="43" r="4" fill="#8b93ff"/></g></g></svg>`;
  const box = document.createElement("div");
  box.id = "ax-bot";
  if (/\.streamlit\.app$/.test(location.hostname)) box.classList.add("hosted");
  box.innerHTML = `<div class="ax-win" role="dialog" aria-label="Chat with Axi">
      <div class="ax-top"><div><b>Axi</b><span>Banks, money terms and how to use AXIOM</span></div>
        <button class="ax-new" title="Clear this chat">Clear</button><button class="ax-x" aria-label="Close chat">×</button></div>
      <div class="ax-log" role="log" aria-live="polite"></div>
      <form><input maxlength="300" placeholder="Ask me anything" aria-label="Your question" autocomplete="off" enterkeyhint="send">
        <button class="ax-send" aria-label="Send"><svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"><path d="M12 19V5M5 12l7-7 7 7"/></svg></button></form>
      <div class="ax-fine"></div></div>
    <button class="ax-say">Hi! Need help? Ask me anything about banks or this site.</button>
    <button class="ax-face" aria-label="Open the helper chat" aria-expanded="false" title="Ask Axi">${FACE}</button>`;
  document.body.appendChild(box);
  S.box = box; S.fine();
  const $ = (s) => box.querySelector(s), log = $(".ax-log"), input = $("input"), say = $(".ax-say"), face = $(".ax-face");
  let chat = keep("axiom_chat") || [], last = keep("axiom_chat_last") || {}, busy = false;

  const bubble = (m, i) => {
    if (m.me) return `<div class="ax-m me">${esc(m.me)}</div>`;
    const go = (m.go || []).map((g, j) => g.url ? `<a href="${esc(g.url)}" target="_blank" rel="noopener">${esc(g.label)} ↗</a>` : `<button data-m="${i}" data-g="${j}">${esc(g.label)}</button>`).join("");
    const ask = i === chat.length - 1 && (m.ask || []).length ? `<div class="ax-ask">${m.ask.map((a) => `<button data-ask="${esc(a)}">${esc(a)}</button>`).join("")}</div>` : "";
    return `<div class="ax-m bot">${m.html}${go ? `<div class="ax-go">${go}</div>` : ""}</div>${ask}`;
  };
  const draw = () => {
    log.innerHTML = chat.map(bubble).join("") + (busy ? `<div class="ax-m bot"><span class="ax-dots" aria-label="Thinking"><i></i><i></i><i></i></span></div>` : "");
    log.querySelectorAll(".wide").forEach((t) => t.classList.toggle("many", t.rows[0].cells.length > 3));
    // Show the start of a long answer, not its end
    const mine = [...log.querySelectorAll(".me")].pop();
    log.scrollTop = mine && !busy ? Math.max(0, mine.offsetTop - log.offsetTop - 12) : log.scrollHeight;
  };
  const save = () => { chat = chat.slice(-40); keep("axiom_chat", chat); keep("axiom_chat_last", last); };
  const greet = () => { chat = [{ html: "Hi! I'm <b>Axi</b>. Ask me about any listed Indian bank, a money term, or how to use this website.", ask: S.brain.START }]; last = {}; save(); };
  const pause = (ms) => new Promise((r) => setTimeout(r, ms));
  const get = async (url) => { const c = new AbortController(), t = setTimeout(() => c.abort(), 8000); try { const r = await fetch(url, { signal: c.signal }); if (!r.ok) throw Error(r.status); return await r.json(); } finally { clearTimeout(t); } };
  // An open question goes to the AI through the app's server, which holds the key. No answer in time: carry on without it
  const plain = (h) => { const d = new DOMParser().parseFromString(String(h).replace(/<\/(tr|li|p)>|<br>/g, "; "), "text/html"); return d.body.textContent.replace(/\s+/g, " ").trim().slice(0, 1200); };
  const askAI = (q, facts, wiki) => new Promise((done) => {
    const id = `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
    const past = chat.slice(0, -1).slice(-4).map((m) => m.me ? { role: "user", text: m.me } : { role: "assistant", text: plain(m.html).slice(0, 400) });
    S.wait[id] = done; setTimeout(() => { delete S.wait[id]; done(null); }, 30000);
    S.send("question", { id, q, past, facts: facts ? plain(facts) : "", wiki });
  });
  const pretty = (t) => esc(t).replace(/\*\*(.+?)\*\*/g, "<b>$1</b>").replace(/(^|\n)#+ +(.+)/g, "$1<b>$2</b>").split(/\n{2,}/).map((p) => {
    const lines = p.split("\n"), list = lines.filter((l) => /^\s*([-*•]|\d+\.) +/.test(l)), rest = lines.filter((l) => !list.includes(l));
    return (rest.length ? rest.join("<br>") : "") + (list.length ? `<ul>${list.map((l) => `<li>${l.replace(/^\s*([-*•]|\d+\.) +/, "")}</li>`).join("")}</ul>` : "");
  }).join("<br><br>").replace(/<\/ul><br><br>/g, "</ul>").replace(/<br><br><ul>/g, "<ul>");
  const solve = async (a) => {
    if (S.ai && (a.wiki || a.open)) {
      const q = chat[chat.length - 1].me, src = await AXBrain.sources(q, get, a.src);
      const r = await askAI(q, a.facts || (a.open && a.html), src);
      if (r && r.text) return { html: `${pretty(r.text)}<br><small>Answered by AI (${esc(r.by)})${src ? ", with help from Wikipedia" : ""}. It can be wrong, so check anything important.</small>`, go: a.go && a.go.filter((g) => !g.url) };
    }
    return a.wiki ? AXBrain.wiki(a.wiki, get) : a;
  };
  const ask = async (text) => {
    text = text.trim();
    if (!text || busy) return;
    chat.push({ me: text }); busy = true; draw();
    let a;
    try {
      a = S.brain.answer(text, last);
      if (a.keep) last = a.keep;
      [a] = await Promise.all([solve(a), pause(420)]);
    } catch (e) { a = { html: "Sorry, I tripped over that one. Could you ask it another way?", ask: S.brain.START }; }
    busy = false; chat.push({ html: a.html, go: a.go, ask: a.ask }); save(); draw();
  };
  const phone = () => matchMedia("(max-width: 640px)").matches;
  const fit = () => {  // on phones, stay above the keyboard
    const v = window.visualViewport;
    box.style.setProperty("--ax-h", `${v ? v.height : innerHeight}px`); box.style.setProperty("--ax-top", `${v ? v.offsetTop : 0}px`);
  };
  const toggle = (open) => {
    box.classList.toggle("open", open); face.setAttribute("aria-expanded", open); face.setAttribute("aria-label", open ? "Close the helper chat" : "Open the helper chat");
    say.classList.remove("on"); keep("axiom_chat_open", open);
    if (open) { keep("axiom_chat_met", true); if (!chat.length) greet(); fit(); draw(); if (!phone()) input.focus(); }
  };
  face.addEventListener("click", () => toggle(!box.classList.contains("open")));
  say.addEventListener("click", () => toggle(true));
  $(".ax-x").addEventListener("click", () => { toggle(false); face.focus({ preventScroll: true }); });
  $(".ax-new").addEventListener("click", () => { greet(); draw(); input.focus(); });
  $("form").addEventListener("submit", (e) => { e.preventDefault(); const t = input.value; if (busy) return; input.value = ""; ask(t); });
  log.addEventListener("click", (e) => {
    const q = e.target.closest("[data-ask]"); if (q) { ask(q.dataset.ask); return; }
    const b = e.target.closest("[data-g]"); if (!b) return;
    const g = chat[+b.dataset.m].go[+b.dataset.g];
    b.textContent = "Opening…";
    S.send("go", { page: g.go, bank: g.bank, banks: g.banks, at: Date.now() });
    if (phone()) toggle(false); else setTimeout(draw, 2500);
  });
  box.addEventListener("keydown", (e) => { e.stopPropagation(); if (e.key === "Escape") { toggle(false); face.focus({ preventScroll: true }); } });
  if (window.visualViewport) { visualViewport.addEventListener("resize", fit); visualViewport.addEventListener("scroll", fit); }

  // Say hello a few times until the visitor has opened the chat once
  let times = 0;
  const hello = () => {
    if (keep("axiom_chat_met") || times >= 3) return;
    if (!box.classList.contains("open") && !document.hidden) { times++; say.classList.add("on"); setTimeout(() => say.classList.remove("on"), 7000); }
    setTimeout(hello, 40000);
  };
  setTimeout(hello, 3500);
  if (keep("axiom_chat_open") && !phone()) { box.classList.add("open"); face.setAttribute("aria-expanded", true); draw(); }
}
