// YES Bank's story: a sticky chart that draws itself up to the chapter being read.
export default function (component) {
  const { data, parentElement } = component;
  const D = typeof data === "string" ? JSON.parse(data) : data;
  if (!D || !D.p) return;
  // The styles travel with the data, so they are on the page before the chart draws
  let sheet = document.getElementById("ys-style");
  if (!sheet) { sheet = document.createElement("style"); sheet.id = "ys-style"; document.head.appendChild(sheet); }
  if (D.css && sheet.textContent !== D.css) sheet.textContent = D.css;
  parentElement.innerHTML = `<div class="ys"><div class="ys-chart"><div class="ys-box"><div class="ys-now"><b></b><span></span></div><svg></svg></div></div>
<div class="ys-steps"></div></div>`;
  const box = parentElement.querySelector(".ys");
  const svg = box.querySelector("svg"), steps = box.querySelector(".ys-steps");
  const nowB = box.querySelector(".ys-now b"), nowS = box.querySelector(".ys-now span");
  const P = D.p.map(([d, v]) => [new Date(d).getTime(), v]);
  steps.innerHTML = D.c.map((c, i) => `<div class="ys-step" data-i="${i}"><div class="ys-card"><em>${c.k}</em><h3>${c.t}</h3><p>${c.x}</p>
    <a href="${c.s}" target="_blank" rel="noopener">Source</a></div></div>`).join("");
  const NS = "http://www.w3.org/2000/svg";
  let current = 0, shownTo = P[0][0], anim = null, geom = null;
  function draw() {
    const w = svg.clientWidth || 600, h = svg.clientHeight || 360, padL = 42, padB = 22, padT = 26;
    const t0 = P[0][0], t1 = P[P.length - 1][0];
    const lo = Math.log(Math.min(...P.map((p) => p[1])) * 0.85), hi = Math.log(Math.max(...P.map((p) => p[1])) * 1.1);
    const x = (t) => padL + (t - t0) / (t1 - t0) * (w - padL - 6);
    const y = (v) => padT + (hi - Math.log(v)) / (hi - lo) * (h - padT - padB);
    geom = { x, y, w, h, padL, padB, padT };
    let g = "";
    [5, 10, 20, 50, 100, 200, 400].forEach((v) => {
      if (Math.log(v) < lo || Math.log(v) > hi) return;
      g += `<line class="ys-grid" x1="${padL}" x2="${w}" y1="${y(v)}" y2="${y(v)}"/><text class="ys-axis" x="${padL - 6}" y="${y(v) + 4}" text-anchor="end">₹${v}</text>`;
    });
    for (let yr = 2006; yr <= new Date(t1).getFullYear(); yr += (w < 520 ? 4 : 2)) {
      const t = new Date(`${yr}-01-01`).getTime();
      g += `<text class="ys-axis" x="${x(t)}" y="${h - 4}" text-anchor="middle">${yr}</text>`;
    }
    const line = P.map((p, i) => `${i ? "L" : "M"}${x(p[0]).toFixed(1)},${y(p[1]).toFixed(1)}`).join("");
    const area = `${line}L${x(t1)},${h - padB}L${x(t0)},${h - padB}Z`;
    const dots = D.c.map((c, i) => { const t = new Date(c.d).getTime(); const v = P.reduce((a, p) => Math.abs(p[0] - t) < Math.abs(a[0] - t) ? p : a)[1];
      return `<circle class="ys-dot" data-i="${i}" cx="${x(t)}" cy="${y(v)}" r="4.5"/>`; }).join("");
    svg.innerHTML = `<defs><linearGradient id="ysg" x1="0" x2="0" y1="0" y2="1"><stop offset="0" stop-color="#8b93ff" stop-opacity=".35"/><stop offset="1" stop-color="#8b93ff" stop-opacity="0"/></linearGradient>
      <clipPath id="ysclip"><rect x="0" y="0" height="${h}" width="0"/></clipPath></defs>${g}
      <path d="${line}" fill="none" stroke="rgba(255,255,255,.08)" stroke-width="1.5"/>
      <g clip-path="url(#ysclip)"><path d="${area}" fill="url(#ysg)"/><path d="${line}" fill="none" stroke="#8b93ff" stroke-width="2.2" stroke-linejoin="round"/></g>
      ${dots}<text class="ys-tag" text-anchor="middle"></text>`;
    reveal(shownTo, true);
    mark(current);
  }
  function valueAt(t) { let v = P[0][1]; for (const p of P) { if (p[0] > t) break; v = p[1]; } return v; }
  function reveal(t, instant) {
    const rect = svg.querySelector("#ysclip rect");
    if (!rect || !geom) return;
    const from = shownTo, start = performance.now(), dur = instant ? 0 : 900;
    cancelAnimationFrame(anim);
    const step = (now) => {
      const k = dur ? Math.min((now - start) / dur, 1) : 1, e = 1 - Math.pow(1 - k, 3);
      const cur = from + (t - from) * e;
      rect.setAttribute("width", Math.max(geom.x(cur), 0));
      const v = valueAt(cur);
      nowB.textContent = "₹" + v.toLocaleString("en-IN", { maximumFractionDigits: v < 100 ? 2 : 0 });
      nowS.textContent = new Date(cur).toLocaleDateString("en-IN", { month: "short", year: "numeric" });
      if (k < 1) anim = requestAnimationFrame(step); else shownTo = t;
    };
    anim = requestAnimationFrame(step);
  }
  function mark(i) {
    svg.querySelectorAll(".ys-dot").forEach((d) => { const j = +d.dataset.i; d.classList.toggle("past", j < i); d.classList.toggle("on", j === i); });
    const dot = svg.querySelector(`.ys-dot[data-i="${i}"]`), tag = svg.querySelector(".ys-tag");
    if (dot && tag) { tag.setAttribute("x", Math.min(Math.max(+dot.getAttribute("cx"), 60), geom.w - 60)); tag.setAttribute("y", +dot.getAttribute("cy") - 14); tag.textContent = D.c[i].t; }
  }
  function go(i) {
    if (i === current && shownTo !== P[0][0]) return;
    current = i;
    steps.querySelectorAll(".ys-step").forEach((s) => s.classList.toggle("on", +s.dataset.i === i));
    reveal(new Date(D.c[i].d).getTime() + 3 * 864e5);
    mark(i);
  }
  const io = new IntersectionObserver((list) => list.forEach((en) => { if (en.isIntersecting) go(+en.target.dataset.i); }),
    { rootMargin: "-45% 0px -45% 0px" });
  steps.querySelectorAll(".ys-step").forEach((s) => io.observe(s));
  draw();
  go(0);
  let rt; const ro = new ResizeObserver(() => { clearTimeout(rt); rt = setTimeout(draw, 120); }); ro.observe(svg);
  return () => { io.disconnect(); ro.disconnect(); cancelAnimationFrame(anim); };
}
