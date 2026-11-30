/* Cairo Cool Walk: MapLibre + deck.gl, client-side heat-aware Dijkstra on a contracted OSM walk graph. */
const SPEED = 1.3, T0 = 35;
const $ = (s) => document.querySelector(s);
const state = { theme: matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light', layer: 'lst_p50', A: null, B: null, route: null, pareto: [], hotspots: [], districts: null };
try { const t = localStorage.getItem('theme'); if (t) state.theme = t; } catch (e) {}
document.documentElement.dataset.theme = state.theme;

const LAYERS = {
  lst_p50: { label: 'Summer typical', min: 32, max: 52, note: 'median of summer scenes' },
  lst_p90: { label: 'Summer hot (p90)', min: 34, max: 56 },
  lst_hot: { label: 'Hottest day', min: 34, max: 58 },
  lst_winter: { label: 'Winter', min: 10, max: 28, cmap: 'viridis' },
  air_15h: { label: 'Air 15:00', min: 32, max: 52, air: true },
  none: { label: 'Off' },
};
const STYLE = (t) => `https://basemaps.cartocdn.com/gl/${t === 'dark' ? 'dark-matter' : 'positron'}-gl-style/style.json`;

const map = new maplibregl.Map({ container: 'map', style: STYLE(state.theme), center: [31.27, 30.05], zoom: 10.6, minZoom: 8.5, maxZoom: 17, attributionControl: { compact: true } });
map.addControl(new maplibregl.NavigationControl({ showCompass: false }), 'bottom-right');
const overlay = new deck.MapboxOverlay({ interleaved: false, layers: [] });
map.addControl(overlay);

let META = null, G = null, AIR = null;
const ll = (p) => `${p[1].toFixed(4)}, ${p[0].toFixed(4)}`;
function setOD() { $('#oa').innerHTML = `<b>A</b>${state.A ? ll(state.A) : 'tap map'}`; $('#ob').innerHTML = `<b>B</b>${state.B ? ll(state.B) : 'tap map'}`; }
function fitRoute() {
  if (!state.A || !state.B) return; const b = new maplibregl.LngLatBounds();
  if (state.route) for (const r of [state.route.fast, state.route.cool]) for (const i of r.nodes) b.extend([G.lon[i], G.lat[i]]);
  b.extend(state.A); b.extend(state.B);
  const mob = innerWidth <= 760;
  map.fitBounds(b, { padding: mob ? { top: 80, left: 30, right: 30, bottom: Math.round(innerHeight * 0.46) + 30 } : { top: 70, left: 440, right: 280, bottom: 70 }, maxZoom: 16, duration: 0 });
}
function airAt(p) { if (!AIR) return null; let best = null, bd = 1e9; for (const g of AIR.points) { const d = Math.hypot((g.lon - p[0]) * 0.866, g.lat - p[1]); if (d < bd) { bd = d; best = g; } } return best; }
const fmt = (v, d = 0) => (v == null || !isFinite(v)) ? '–' : v.toFixed(d);

function heatLayer() {
  if (!META) return;
  try {
  const id = 'heat';
  const l = LAYERS[state.layer];
  if (map.getLayer(id)) map.removeLayer(id);
  if (map.getSource(id)) map.removeSource(id);
  if (state.layer === 'none') return;
  const [w, s, e, n] = l.air ? META.air_bounds : META.bounds;
  map.addSource(id, { type: 'image', url: `data/${state.layer}.png`, coordinates: [[w, n], [e, n], [e, s], [w, s]] });
  const firstSymbol = (map.getStyle().layers.find((x) => x.type === 'symbol') || {}).id;
  map.addLayer({ id, type: 'raster', source: id, paint: { 'raster-opacity': $('#op').value / 100, 'raster-fade-duration': 0, 'raster-resampling': 'nearest' } }, firstSymbol);
  $('#lmin').textContent = l.min; $('#lmax').textContent = l.max;
  $('#lunit').textContent = l.air ? '2 m air temp, °C' : 'surface temp, °C';
  $('#lnote-lst').style.display = l.air ? 'none' : ''; $('#lnote-air').style.display = l.air ? '' : 'none';
  $('.grad').style.background = l.cmap === 'viridis' ? 'linear-gradient(90deg,#440154,#3b528b,#21918c,#5ec962,#fde725)' : 'linear-gradient(90deg,#000004,#420a68,#932667,#dd513a,#fca50a,#fcffa4)';
  } catch (e) { map.once('idle', heatLayer); }
}
map.on('style.load', heatLayer);

function chips() {
  $('#lchips').innerHTML = Object.entries(LAYERS).map(([k, v]) => `<button class="chip ${k === state.layer ? 'on' : ''}" data-k="${k}">${v.label}</button>`).join('');
  document.querySelectorAll('#lchips .chip').forEach((b) => b.onclick = () => { state.layer = b.dataset.k; chips(); heatLayer(); });
}
chips();
$('#op').oninput = () => map.getLayer('heat') && map.setPaintProperty('heat', 'raster-opacity', $('#op').value / 100);
$('#theme').onclick = () => { state.theme = state.theme === 'dark' ? 'light' : 'dark'; document.documentElement.dataset.theme = state.theme; try { localStorage.setItem('theme', state.theme); } catch (e) {} map.setStyle(STYLE(state.theme)); redraw(); };
document.querySelectorAll('nav button').forEach((b) => b.onclick = () => { document.querySelectorAll('nav button').forEach((x) => x.classList.toggle('on', x === b)); document.querySelectorAll('.tab').forEach((t) => t.classList.toggle('on', t.id === 't-' + b.dataset.t)); redraw(); });
$('#grab').onclick = () => $('#side').classList.toggle('max');

// ---------- graph + routing ----------
async function loadGraph() {
  const info = await (await fetch('data/graph.json')).json();
  const gz = await fetch('data/graph.bin.gz');
  const buf = await new Response(gz.body.pipeThrough(new DecompressionStream('gzip'))).arrayBuffer();
  const n = info.n, m = info.m; let o = 0;
  const f32 = (c) => { const a = new Float32Array(buf, o, c); o += 4 * c; return a; };
  const i32 = (c) => { const a = new Int32Array(buf, o, c); o += 4 * c; return a; };
  const g = { info, n, m, lon: f32(n), lat: f32(n), u: i32(m), v: i32(m), len: f32(m), exc: f32(m), lenT: f32(m), len45: f32(m), shade: f32(m), excLo: f32(m), excHi: f32(m) };
  // CSR adjacency (undirected)
  const deg = new Int32Array(n + 1);
  for (let e = 0; e < m; e++) { deg[g.u[e] + 1]++; deg[g.v[e] + 1]++; }
  for (let i = 0; i < n; i++) deg[i + 1] += deg[i];
  const pos = deg.slice(0, n), adjN = new Int32Array(2 * m), adjE = new Int32Array(2 * m);
  for (let e = 0; e < m; e++) { let a = g.u[e], b = g.v[e]; adjN[pos[a]] = b; adjE[pos[a]++] = e; adjN[pos[b]] = a; adjE[pos[b]++] = e; }
  g.off = deg; g.adjN = adjN; g.adjE = adjE;
  // spatial hash for snapping
  const cs = 0.002; g.cs = cs; g.hash = new Map();
  for (let i = 0; i < n; i++) { const k = Math.floor(g.lon[i] / cs) * 100000 + Math.floor(g.lat[i] / cs); (g.hash.get(k) || g.hash.set(k, []).get(k)).push(i); }
  return g;
}
function snap(lon, lat) {
  const cs = G.cs; let best = -1, bd = 1e9;
  for (let r = 0; r < 6 && best < 0; r++) {
    for (let dx = -r; dx <= r; dx++) for (let dy = -r; dy <= r; dy++) {
      const l = G.hash.get((Math.floor(lon / cs) + dx) * 100000 + Math.floor(lat / cs) + dy); if (!l) continue;
      for (const i of l) { const d = Math.hypot((G.lon[i] - lon) * 96000, (G.lat[i] - lat) * 111000); if (d < bd) { bd = d; best = i; } }
    }
  }
  return bd < 600 ? best : -1;
}
// binary heap
class Heap { constructor() { this.k = []; this.v = []; }
  push(key, val) { const k = this.k, v = this.v; let i = k.length; k.push(key); v.push(val); while (i > 0) { const p = (i - 1) >> 1; if (k[p] <= key) break; k[i] = k[p]; v[i] = v[p]; i = p; } k[i] = key; v[i] = val; }
  pop() { const k = this.k, v = this.v, rk = k[0], rv = v[0], lk = k.pop(), lv = v.pop(); const n = k.length; if (n) { let i = 0; for (;;) { let c = 2 * i + 1; if (c >= n) break; if (c + 1 < n && k[c + 1] < k[c]) c++; if (k[c] >= lk) break; k[i] = k[c]; v[i] = v[c]; i = c; } k[i] = lk; v[i] = lv; } return [rk, rv]; }
  get size() { return this.k.length; } }
function dijkstra(s, t, lam) {
  const dist = new Float64Array(G.n).fill(Infinity), prev = new Int32Array(G.n).fill(-1), pe = new Int32Array(G.n).fill(-1);
  const h = new Heap(); dist[s] = 0; h.push(0, s);
  while (h.size) {
    const [d, u] = h.pop(); if (d > dist[u]) continue; if (u === t) break;
    for (let j = G.off[u]; j < G.off[u + 1]; j++) { const e = G.adjE[j], w = G.adjN[j]; const c = d + G.len[e] + lam * G.exc[e] / 10; if (c < dist[w]) { dist[w] = c; prev[w] = u; pe[w] = e; h.push(c, w); } }
  }
  if (!isFinite(dist[t])) return null;
  const edges = [], nodes = [t]; for (let x = t; x !== s; x = prev[x]) { edges.push(pe[x]); nodes.push(prev[x]); }
  edges.reverse(); nodes.reverse(); return { edges, nodes };
}
function metrics(r) {
  let L = 0, X = 0, XL = 0, XH = 0, LT = 0, L45 = 0, SH = 0;
  for (const e of r.edges) { L += G.len[e]; X += G.exc[e]; XL += G.excLo[e]; XH += G.excHi[e]; LT += G.lenT[e]; L45 += G.len45[e]; SH += G.shade[e]; }
  const k = 1 / SPEED / 60;
  return { km: L / 1000, min: L * k, expo: X * k, expoLo: XL * k, expoHi: XH * k, lst: LT / L, min45: L45 * k, shade: SH / L, ...r };
}
function compute() {
  if (!G || !state.A || !state.B) return;
  const s = snap(...state.A), t = snap(...state.B);
  if (s < 0 || t < 0 || s === t) { $('#res').innerHTML = '<div class="note">Point is outside the walk network coverage (lon 31.0–31.9, lat 29.7–30.3). Pick another.</div>'; return; }
  const lams = [0, 0.25, 0.5, 1, 2, 4, 8, 16, 32]; const pts = [];
  for (const l of lams) { const r = dijkstra(s, t, l); if (!r) { $('#res').innerHTML = '<div class="note">No walking path found between these points.</div>'; return; } pts.push({ lam: l, ...metrics(r) }); }
  state.pareto = pts; selectCool();
}
function selectCool() {
  const pts = state.pareto; if (!pts.length) return; const budget = +$('#detour').value / 100; const fast = pts[0];
  let cool = fast; for (const p of pts) if (p.min <= fast.min * (1 + budget) + 1e-6 && p.expo < cool.expo) cool = p;
  state.route = { fast, cool }; render(); redraw();
}
$('#detour').oninput = () => { $('#dv').textContent = '+' + $('#detour').value + '%'; selectCool(); };
function render() {
  const { fast, cool } = state.route, dm = cool.min - fast.min, red = fast.expo > 0 ? 100 * (1 - cool.expo / fast.expo) : 0;
  const card = (n, r, c) => `<div class="card" style="--c:${c}"><h3>${n}</h3><div class="big">${fmt(r.min, 0)}<small> min · ${fmt(r.km, 2)} km</small></div>
    <div class="kv"><span>Heat exposure</span><b>${fmt(r.expo, 0)} °C·min</b></div><div class="kv"><span>Min over 45 °C</span><b>${fmt(r.min45, 1)}</b></div>
    <div class="kv"><span>Mean surface T</span><b>${fmt(r.lst, 1)} °C</b></div><div class="kv"><span>Modelled shade 15:00</span><b>${fmt(100 * r.shade, 0)}%</b></div></div>`;
  const same = cool === fast || red < 2;
  const verdict = same ? `<div class="verdict">No meaningfully cooler path within +${$('#detour').value}% here: the fastest route is already near the cool optimum. That is a result too: heat is not the binding constraint on this walk.</div>`
    : `<div class="verdict">The cool route cuts <b>surface-heat exposure by ${fmt(red, 0)}%</b> (range ${fmt(100 * (1 - cool.expoLo / Math.max(fast.expoLo, 1e-6)), 0)} to ${fmt(100 * (1 - cool.expoHi / Math.max(fast.expoHi, 1e-6)), 0)}% if satellite LST is off by ±2 °C) for <b>${dm >= 0.05 ? '+' + fmt(dm, 1) : fmt(dm, 1)} min</b> (${fmt(100 * dm / fast.min, 0)}% longer).</div>`;
  $('#res').innerHTML = `<div class="cards">${card('Fastest', fast, 'var(--fast)')}${card('Cool', cool, 'var(--cool)')}</div>${verdict}${paretoSvg()}
  ${airNote()}
  <div class="note">Exposure = minutes walked × surface temperature above 35 °C (the 35 °C reference and the 1.3 m/s walking speed are assumed). Surface temperature is a satellite reading of the ground at about 10:30–11:30, not the air temperature you feel; absolute exposure is an index, the comparison between routes is the useful part. Shade is modelled, not measured.</div>`;
}
function airNote() {
  const a = state.A && airAt(state.A); if (!a) return '';
  const s = AIR.station;
  return `<div class="airbox"><b>Air temperature, for comparison</b><div class="kv"><span>ERA5-Land grid cell here, summer mean at 15:00</span><b>${fmt(a.t15, 1)} °C</b></div><div class="kv"><span>Same cell at satellite overpass (about 11:00)</span><b>${fmt(a.tov, 1)} °C</b></div><div class="kv"><span>Measured, Cairo airport station, summer mean at 15:00</span><b>${fmt(s.t15, 1)} °C</b></div><div class="small">Reanalysis value for a cell of about 9 km (not street level) and one weather station 2021–2025. On clear Landsat days the ground in the urban core read ${fmt(s.lst_minus_air, 1)} °C above the station's air temperature.</div></div>`;
}
function paretoSvg() {
  const P = state.pareto, W = 320, H = 130, pad = 28;
  const xs = P.map((p) => p.min), ys = P.map((p) => p.expo); const x0 = Math.min(...xs), x1 = Math.max(...xs) + 1e-6, y0 = Math.min(...ys), y1 = Math.max(...ys) + 1e-6;
  const X = (v) => pad + (W - pad - 8) * (v - x0) / (x1 - x0 || 1), Y = (v) => H - 22 - (H - 34) * (v - y0) / (y1 - y0 || 1);
  const path = P.map((p, i) => `${i ? 'L' : 'M'}${X(p.min).toFixed(1)},${Y(p.expo).toFixed(1)}`).join('');
  const dots = P.map((p) => { const sel = p === state.route.cool, f = p === state.route.fast; return `<circle cx="${X(p.min)}" cy="${Y(p.expo)}" r="${sel || f ? 5 : 3}" fill="${sel ? 'var(--cool)' : f ? 'var(--fast)' : 'var(--mute)'}"><title>λ=${p.lam}: ${fmt(p.min, 1)} min, ${fmt(p.expo, 0)} °C·min</title></circle>`; }).join('');
  return `<svg viewBox="0 0 ${W} ${H}" width="100%" style="margin-top:10px"><path d="${path}" fill="none" stroke="var(--mute)" stroke-width="1.2" stroke-dasharray="3 3"/>${dots}
   <text x="${pad}" y="${H - 6}">walking time, min  →</text><text x="2" y="12">exposure ↑</text><text x="${W - 8}" y="12" text-anchor="end">time/heat trade-off (λ sweep)</text></svg>`;
}

// ---------- map interaction + layers ----------
map.on('click', (e) => {
  if (!G) return; const p = [e.lngLat.lng, e.lngLat.lat];
  if (!state.A || (state.A && state.B)) { state.A = p; state.B = null; state.route = null; state.pareto = []; $('#res').innerHTML = ''; setOD(); $('#hint').textContent = 'Now tap the destination (B).'; }
  else { state.B = p; setOD(); $('#hint').textContent = 'Drag the detour slider; tap again to start a new route.'; setTimeout(() => { compute(); redraw(); }, 20); }
  redraw();
});
$('#clear').onclick = () => { state.A = state.B = state.route = null; state.pareto = []; $('#res').innerHTML = ''; setOD(); $('#hint').textContent = 'Tap the map to set a start (A) and a destination (B).'; redraw(); };

function redraw() {
  const L = [];
  const dark = state.theme === 'dark';
  if (state.route) {
    const path = (r) => r.nodes.map((i) => [G.lon[i], G.lat[i]]);
    const { fast, cool } = state.route;
    L.push(new deck.PathLayer({ id: 'fast', data: [{ p: path(fast) }], getPath: (d) => d.p, getColor: dark ? [255, 122, 69] : [228, 87, 46], getWidth: 5, widthUnits: 'pixels', capRounded: true, jointRounded: true }));
    if (cool !== fast) L.push(new deck.PathLayer({ id: 'cool', data: [{ p: path(cool) }], getPath: (d) => d.p, getColor: dark ? [45, 212, 191] : [15, 157, 138], getWidth: 6, widthUnits: 'pixels', capRounded: true, jointRounded: true }));
  }
  const pts = [state.A && { p: state.A, l: 'A' }, state.B && { p: state.B, l: 'B' }].filter(Boolean);
  L.push(new deck.ScatterplotLayer({ id: 'ab', data: pts, getPosition: (d) => d.p, getRadius: 9, radiusUnits: 'pixels', getFillColor: dark ? [243, 235, 224] : [42, 33, 24], getLineColor: dark ? [20, 17, 15] : [255, 250, 243], stroked: true, lineWidthMinPixels: 2 }));
  L.push(new deck.TextLayer({ id: 'abt', data: pts, getPosition: (d) => d.p, getText: (d) => d.l, getSize: 12, getColor: dark ? [20, 17, 15] : [255, 250, 243], fontWeight: 700 }));
  if ($('#t-hot').classList.contains('on')) L.push(new deck.ScatterplotLayer({ id: 'hot', data: state.hotspots, getPosition: (d) => [d.lon, d.lat], getRadius: 400, radiusUnits: 'meters', getFillColor: [15, 157, 138, 60], getLineColor: [15, 157, 138, 230], stroked: true, lineWidthMinPixels: 1.5, pickable: true, onHover: hover }));
  if ($('#t-dist').classList.contains('on') && state.districts) L.push(new deck.GeoJsonLayer({ id: 'dist', data: state.districts, stroked: true, filled: true, getFillColor: (f) => { const t = Math.min(1, Math.max(0, (f.properties.lst_p50_popw - 38) / 10)); return [255 * (0.5 + 0.5 * t), 140 * (1 - t) + 30, 40, 60 + 90 * t]; }, getLineColor: dark ? [243, 235, 224, 160] : [42, 33, 24, 160], lineWidthMinPixels: 1, pickable: true, onHover: hoverD }));
  overlay.setProps({ layers: L });
}
function tip(info, html) { const t = $('#tip'); if (!info.object) { t.style.display = 'none'; return; } t.innerHTML = html; t.style.display = 'block'; t.style.left = info.x + 14 + 'px'; t.style.top = info.y + 10 + 'px'; }
function hover(i) { tip(i, i.object && `<b>#${i.object.rank} ${i.object.district || ''}</b><br>surface ${fmt(i.object.lst_p50, 1)} °C · ${fmt(i.object.pop / 1000, 1)}k people within 400 m`); }
function hoverD(i) { const p = i.object && i.object.properties; tip(i, p && `<b>${p.name}</b><br>pop-weighted surface ${fmt(p.lst_p50_popw, 1)} °C<br>${fmt(p.pct_pop_gt45, 0)}% of people on &gt;45 °C ground`); }

// ---------- lists ----------
async function boot() {
  META = await (await fetch('data/meta.json')).json(); heatLayer();
  try { AIR = await (await fetch('data/air.json')).json(); const s = AIR.station; document.querySelectorAll('.air-st15').forEach((e) => e.textContent = fmt(s.t15, 1)); document.querySelectorAll('.air-stov').forEach((e) => e.textContent = fmt(s.tov, 1)); document.querySelectorAll('.air-gap').forEach((e) => e.textContent = fmt(s.lst_minus_air, 1)); document.querySelectorAll('.air-n').forEach((e) => e.textContent = s.n_scenes); } catch (e) {}
  state.hotspots = await (await fetch('data/hotspots.json')).json();
  state.districts = await (await fetch('data/districts.json')).json();
  const top = state.hotspots.slice(0, 30);
  $('#hotlist').innerHTML = top.map((h) => `<div class="row" data-lon="${h.lon}" data-lat="${h.lat}"><div class="rk">${h.rank}</div><div class="t"><div>${h.district || 'Greater Cairo'}</div><div>${fmt(h.pop / 1000, 1)}k people reached · ${fmt(h.lst_p50, 1)} °C surface</div></div><div class="val">${fmt(h.lst_p50, 0)}°</div></div>`).join('');
  document.querySelectorAll('#hotlist .row').forEach((r) => r.onclick = () => map.flyTo({ center: [+r.dataset.lon, +r.dataset.lat], zoom: 14.5 }));
  const fs = state.districts.features.map((f) => f.properties).sort((a, b) => b.lst_p50_popw - a.lst_p50_popw);
  $('#distlist').innerHTML = fs.map((p, i) => `<div class="row" data-n="${p.name}"><div class="rk">${i + 1}</div><div class="t"><div>${p.name}</div><div>${fmt(p.pop / 1000, 0)}k people · ${fmt(p.pct_pop_gt45, 0)}% on &gt;45 °C ground<div class="bar"><i style="width:${Math.max(4, Math.min(100, (p.lst_p50_popw - 36) * 100 / 12))}%"></i></div></div></div><div class="val">${fmt(p.lst_p50_popw, 1)}°</div></div>`).join('');
  document.querySelectorAll('#distlist .row').forEach((r) => r.onclick = () => { const f = state.districts.features.find((x) => x.properties.name === r.dataset.n); const b = new maplibregl.LngLatBounds(); (function w(c) { typeof c[0] === 'number' ? b.extend(c) : c.forEach(w); })(f.geometry.coordinates); map.fitBounds(b, { padding: 60, maxZoom: 13.5 }); });
  G = await loadGraph(); $('#hint').textContent = 'Tap the map to set a start (A) and a destination (B). Try 1–2.5 km, the distance of a feeder walk to a stop.';
  const q = new URLSearchParams(location.search);
  if (q.get('tab')) { const tb = document.querySelector(`nav button[data-t="${q.get('tab')}"]`); if (tb) tb.click(); }   // ?tab=hot|dist|about
  if (q.get('layer') && LAYERS[q.get('layer')]) { state.layer = q.get('layer'); chips(); heatLayer(); }                    // ?layer=air_15h etc.
  if (q.get('demo')) { const [a, b] = q.get('demo').split(';').map((s) => s.split(',').map(Number)); if (a && b && a.length === 2 && b.length === 2 && [...a, ...b].every(isFinite)) { state.A = a; state.B = b; setOD(); $('#hint').textContent = 'Demo route loaded. Drag the detour slider; tap the map to start a new route.'; compute(); redraw(); const fit = () => fitRoute(); fit(); map.once('idle', fit); } }
}
boot();
