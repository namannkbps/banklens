// BankLens Share: on phones the phone's own share sheet; elsewhere a small panel to copy the link or send it
// by WhatsApp or email. The link is the page's own address with the visitor's banks in it (present mode left out).
// Loaded with the top-bar search and the home page (see web/landing.py), and defined once per page.
(() => {
  let win = window;
  try { if (!document.querySelector("[data-testid=stApp]") && window.parent.document.querySelector("[data-testid=stApp]")) win = window.parent; } catch (e) {}
  if (win.__blShare) return;
  const doc = win.document;
  const esc = (s) => String(s).replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
  const link = (banks) => {
    let u;
    try { u = new URL(win.top.location.href); } catch (e) { u = new URL(win.location.href); }
    u.pathname = u.pathname.replace("/~/+", "");
    u.searchParams.delete("present");
    if (banks) { if (banks.length) u.searchParams.set("banks", banks.join(",")); else u.searchParams.delete("banks"); }
    u.hash = "";
    return u.toString().replace(/%2C/gi, ",");
  };
  const copy = async (text, field) => {
    try { await win.navigator.clipboard.writeText(text); return true; } catch (e) {}
    try { field.focus(); field.select(); return doc.execCommand("copy"); } catch (e) { return false; }
  };
  const style = doc.createElement("style");
  style.textContent = `
#bl-share {position:fixed; inset:0; z-index:1000010; display:grid; place-items:center; background:rgba(4,6,20,.6); backdrop-filter:blur(6px);
  font-family:'DM Sans','Segoe UI',system-ui,sans-serif; animation:bl-sh-in .18s ease-out}
@keyframes bl-sh-in {from {opacity:0}}
#bl-share .card {width:min(440px, calc(100vw - 28px)); padding:20px; border-radius:18px; background:#0c1133; color:#eef0ff;
  border:1px solid rgba(255,255,255,.14); box-shadow:0 40px 90px -20px rgba(0,0,0,.9)}
#bl-share .top {display:flex; justify-content:space-between; align-items:center}
#bl-share .top b {font-size:1.05rem}
#bl-share .x {background:none; border:0; color:#8186b0; font-size:1.5rem; line-height:1; cursor:pointer; padding:0 4px}
#bl-share p {margin:6px 0 14px; color:#8186b0; font-size:.86rem; line-height:1.45}
#bl-share .row {display:flex; gap:8px}
#bl-share input {flex:1; min-width:0; padding:10px 12px; border-radius:10px; background:rgba(255,255,255,.06); color:#eef0ff;
  border:1px solid rgba(255,255,255,.14); font:inherit; font-size:.85rem}
#bl-share .copy {padding:0 16px; border-radius:10px; border:0; background:#d7ff3f; color:#0a0d26; font:inherit; font-weight:700; cursor:pointer; white-space:nowrap}
#bl-share .apps {display:flex; gap:8px; margin-top:10px}
#bl-share .apps a {flex:1; text-align:center; padding:9px; border-radius:10px; border:1px solid rgba(255,255,255,.14);
  color:#eef0ff; text-decoration:none; font-size:.86rem}
#bl-share .apps a:hover {border-color:rgba(215,255,63,.55)}
@media (max-width: 640px) {#bl-share {place-items:end center; padding-bottom:16px}}`;
  doc.head.appendChild(style);
  win.__blShare = async (opts = {}) => {
    const url = link(opts.banks), text = opts.text || "Indian bank shares, compared on BankLens";
    if (win.matchMedia("(pointer: coarse)").matches && win.navigator.share) {
      try { await win.navigator.share({ title: "BankLens", text, url }); return; }
      catch (e) { if (e && e.name === "AbortError") return; }
    }
    doc.getElementById("bl-share")?.remove();
    const box = doc.createElement("div");
    box.id = "bl-share";
    box.innerHTML = `<div class="card" role="dialog" aria-label="Share this page">
      <div class="top"><b>Share this page</b><button class="x" aria-label="Close">×</button></div>
      <p>The link opens BankLens on this page${url.includes("banks=") ? ", with the same banks picked" : ""}.</p>
      <div class="row"><input readonly value="${esc(url)}" aria-label="Link to this page"><button class="copy">Copy link</button></div>
      <div class="apps"><a target="_blank" rel="noopener" href="https://wa.me/?text=${encodeURIComponent(text + " " + url)}">WhatsApp</a>
        <a target="_top" href="mailto:?subject=${encodeURIComponent("BankLens")}&body=${encodeURIComponent(text + "\n" + url)}">Email</a></div></div>`;
    doc.body.appendChild(box);
    const field = box.querySelector("input"), btn = box.querySelector(".copy");
    const close = () => { box.remove(); doc.removeEventListener("keydown", onKey); };
    const onKey = (e) => { if (e.key === "Escape") close(); };
    doc.addEventListener("keydown", onKey);
    box.addEventListener("click", (e) => { if (e.target === box || e.target.closest(".x")) close(); });
    field.addEventListener("focus", () => field.select());
    btn.addEventListener("click", async () => {
      const ok = await copy(url, field);
      btn.textContent = ok ? "Copied ✓" : "Select and copy";
      if (!ok) field.select();
      setTimeout(() => { btn.textContent = "Copy link"; }, 2200);
    });
    btn.focus();
  };
})();
