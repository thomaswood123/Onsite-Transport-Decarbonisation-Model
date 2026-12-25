// Files are stored by column to stay small. These loaders only turn them back into rows.
const unpack = {description: 'Turns a table stored by column into rows.', fn: ({answer}) => ({
  columns: answer.columns,
  data: answer.cells.map((c) => Object.fromEntries(answer.columns.map((k, i) => [k, c[i]]))),
})};
for (const id of ['sites', 'detail', 'sources', 'vehicles', 'areas', 'premises_fleet', 'mines_years', 'mines_sites', 'mines_cases', 'paths_groups', 'site_paths', 'coal_mines', 'co_assets', 'co_machines', 'macc_curve', 'macc_curve_owner', 'macc_curve_low', 'macc_curve_owner_low', 'macc_ways', 'macc_parity', 'macc_sites', 'macc_options', 'site_facts']) dash.loader(id, unpack);

dash.calc('ranking', {
  title: 'Sites ranked by evidence', description: 'Each site with its two best sources.',
  inputs: ['sites', 'sources'],
  fn: (sites, sources) => {
    const used = new Map();
    for (const s of sources) {
      if (!used.has(s.site_id)) used.set(s.site_id, []);
      used.get(s.site_id).push(s.source);
    }
    return sites.filter((s) => s.kind !== 'Store' && s.rank < 6).map((s) => {
      const names = [...new Set(used.get(s.site_id) ?? [])];
      return {site_id: s.site_id, facility: s.facility, kind: s.kind, state: s.state, rank: s.rank,
        rank_name: s.rank_name, vehicles: s.vehicles, diesel_total: s.diesel_total,
        best: names[0] ?? null, second: names[1] ?? null, agreement: s.agreement};
    }).sort((a, b) => a.rank - b.rank || (b.vehicles ?? 0) - (a.vehicles ?? 0)
      || (b.diesel_total ?? 0) - (a.diesel_total ?? 0));
  },
});

dash.calc('source_use', {
  title: 'How often each source is used', description: 'Sites by source, in rank order.',
  inputs: ['sources'],
  fn: (sources) => {
    const order = ['Published fleet count', 'Published company fleet', 'Planning or derived count', 'Published partial count',
      'Published trip total', 'Safeguard gas data', 'Published diesel for the company',
      'Pollutant inventory nitrogen oxides', 'Model rules from other mines', 'Fleet lists at similar sites', 'OpenStreetMap',
      'KILN', 'Company or trade source', 'Pollutant inventory'];
    return order.map((name) => {
      const rows = sources.filter((s) => s.source === name);
      const sets = new Set(rows.filter((s) => s.role.startsWith('Sets')).map((s) => s.site_id));
      const other = new Set(rows.map((s) => s.site_id).filter((id) => !sets.has(id)));
      return {source: name, sets: sets.size, checks: other.size};
    });
  },
});

dash.calc('machines_ranked', {
  title: 'Largest machine groups, 2005', description: 'The 12 largest groups in the inventory.',
  inputs: ['machines'],
  fn: (machines) => [...machines].sort((a, b) => b.count - a.count).slice(0, 12)
    .map((m) => ({...m, sector: m.sector.replace(/_/g, ' and ').replace(/^./, (c) => c.toUpperCase())
      .replace('Light and commercial', 'Light commercial')})),
});

dash.calc('road_wide', {
  title: 'Road vehicles by year', description: 'Census counts grown with Recon, one row a type.',
  inputs: ['road'],
  fn: (road) => ['cars', 'light_commercials', 'rigid_trucks', 'articulated_trucks', 'buses'].map((type) => {
    const rows = road.filter((r) => r.type === type);
    return Object.assign({type, name: rows[0]?.name ?? type}, ...rows.map((r) => ({[`y${r.year}`]: r.vehicles})));
  }),
});

dash.calc('concentration', {
  title: 'Diesel by number of sites', description: 'Running share of off-road diesel, largest site first.',
  inputs: ['sites'],
  fn: (sites) => {
    const v = sites.map((s) => s.diesel_ml).filter((x) => x > 0).sort((a, b) => b - a);
    const total = v.reduce((a, b) => a + b, 0);
    let run = 0;
    return v.map((x, i) => ({sites: i + 1, share: (run += x) / total}));
  },
});

dash.calc('input_status', {
  title: 'Inputs by result of the source check', description: 'Number of inputs with each result, and how many have a high effect.',
  inputs: ['input_register'],
  fn: (rows) => [
    ['Confirmed', 'Two independent sources agree, or nearly so'], ['Set by rule', 'The body that sets the number publishes it, so others can only repeat it'],
    ['Same origin', 'A second source agrees, but rests on the same data or people'], ['Sources differ', 'Two sources give different answers; the choice is noted'],
    ['One source', 'No second source found so far'], ['Judgement', 'A modelling choice that no source gives'],
  ].map(([status, meaning]) => {
    const r = rows.filter((d) => d.status === status);
    return {status, meaning, inputs: r.length, high: r.filter((d) => d.effect === 'High').length};
  }),
});

// ---------- small helpers ----------
const F = {
  int: d3.format(',.0f'), pct: (v) => d3.format(Math.abs(v) < 0.1 ? '.1%' : '.0%')(v), d1: d3.format(',.1f'), d2: d3.format(',.2f'),
  x: (v) => `${d3.format('.1f')(v)} times`, year: (v) => String(v),
};
const ok = (...ids) => ids.every((id) => dash.data(id).status === 'ok');
const el = (tag, props = {}, ...kids) => {
  const e = document.createElement(tag);
  for (const [k, v] of Object.entries(props)) {
    if (k === 'class') e.className = v; else if (k === 'text') e.textContent = v; else e.setAttribute(k, v);
  }
  e.append(...kids);
  return e;
};
const DASH = '\u2014';
const num = (v, f = F.int) => (v === null || v === undefined ? DASH : f(v));
const enc = encodeURIComponent;
const mark = (id, field, value, fmt = F.int, source = 'detail') => el('b', {
  'data-source': source, 'data-field': field, 'data-where': `site_id=${enc(id)}`, text: num(value, fmt)});
const fact = (key, fmt) => {
  const r = dash.data('facts').data.find((d) => d.key === key);
  return el('b', {'data-source': 'facts', 'data-field': 'value', 'data-where': `key=${key}`, text: num(r?.value, fmt)});
};
const say = (tag, ...parts) => { const e = el(tag); e.append(...parts); return e; };
const failed = (node, ...ids) => {
  node.classList.remove('dash-skeleton');
  if (ids.some((id) => dash.data(id).status === 'error')) { node.replaceChildren(el('p', {class: 'ot-muted', text: 'This part could not load its data.'})); }
};
const P = () => ({show: 'vehicles', state: '', rank: '', kind: '', site: 'SG25-082', ...dash.params()});
const colour = {1: ['a', 1], 2: ['a', 0.62], 3: ['a', 0.32], 4: ['b', 0.45], 5: ['grey', 0.6]};
const hue = (k) => (k === 'a' ? dash.colors[0] : k === 'b' ? dash.colors[1] : 'var(--cds-chart-muted)');
const css = (node, value) => {
  const probe = el('i'); probe.style.color = value; node.append(probe);
  const c = getComputedStyle(probe).color; probe.remove(); return c;
};
const plural = (n, w) => `${F.int(n)} ${w}${n === 1 ? '' : 's'}`;

function pick(id, go) {
  dash.setParams({site: id});
  if (go) { open('map'); document.querySelectorAll('#site-panel').forEach((n) => n.scrollIntoView({block: 'start'})); }
}

// ---------- tabs ----------
function open(name) {
  let found = false;
  document.querySelectorAll('.ot-page').forEach((p) => { p.hidden = p.id !== name; found ||= p.id === name; });
  if (!found) return open('map');
  document.querySelectorAll('.ot-tab').forEach((b) => {
    b.setAttribute('aria-selected', String(b.dataset.page === name));
    b.tabIndex = b.dataset.page === name ? 0 : -1;
  });
}
document.querySelectorAll('.ot-tab').forEach((b, i, all) => {
  b.addEventListener('click', () => { open(b.dataset.page); dash.setLink(b.dataset.page); });
  b.addEventListener('keydown', (e) => {
    const step = {ArrowRight: 1, ArrowLeft: -1}[e.key];
    if (step) { const n = all[(i + step + all.length) % all.length]; n.focus(); n.click(); }
  });
});
const start = location.hash.slice(1);
if ([...document.querySelectorAll('.ot-page')].some((p) => p.id === start)) open(start);
let before = null;
addEventListener('beforeprint', () => {
  before ??= [...document.querySelectorAll('.ot-page')].map((p) => [p, p.hidden]);
  before.forEach(([p]) => { p.hidden = false; });
});
addEventListener('afterprint', () => { before?.forEach(([p, h]) => { p.hidden = h; }); before = null; });

// ---------- controls ----------
document.querySelectorAll('[data-param]').forEach((s) => s.addEventListener('change', () => {
  dash.setParams({[s.dataset.param]: s.value}); }));
dash.onData(() => {
  const p = P();
  document.querySelectorAll('[data-param]').forEach((s) => { if (document.activeElement !== s) s.value = p[s.dataset.param] ?? ''; });
  document.querySelectorAll('#legend-evidence').forEach((n) => { const off = p.show.includes(':'); if (n.hidden !== off) n.hidden = off; });
});
const findSite = (e) => {
  const q = e.target.value.trim().toLowerCase();
  if (!q) return;
  const rows = dash.data('sites').data.filter((s) => s.kind !== 'Store');
  const hit = rows.find((s) => label(s).toLowerCase() === q)
    ?? (e.type === 'change' ? rows.filter((s) => s.facility.toLowerCase().includes(q)).sort((a, b) => a.rank - b.rank)[0] : null);
  if (hit && hit.site_id !== P().site) pick(hit.site_id);
};
document.querySelectorAll('#site-search').forEach((i) => { i.addEventListener('input', findSite); i.addEventListener('change', findSite); });
const label = (s) => `${s.facility}${s.state ? `, ${s.state}` : ''}`;

document.querySelectorAll('.ot-dot').forEach((d) => {
  const r = ['1', '2', '3', '4', '5'].find((k) => d.classList.contains(`ot-r${k}`));
  if (d.classList.contains('ot-open')) { d.style.border = `2px solid ${dash.colors[0]}`; return; }
  d.style.background = hue(colour[r][0]);
  d.style.opacity = r === '5' ? 1 : colour[r][1];
});

// ---------- facts in sentences ----------
dash.draw('fact', (n) => {
  const g = dash.data('facts');
  const r = g.status === 'ok' ? g.data.find((d) => d.key === n.dataset.key) : null;
  n.textContent = r ? F[n.dataset.fmt](r.value) : DASH;
  if (r) { n.setAttribute('data-source', 'facts'); n.setAttribute('data-field', 'value'); n.setAttribute('data-where', `key=${r.key}`); }
});

// ---------- map ----------
dash.draw('names', (n) => n.replaceChildren(...dash.data('sites').data.filter((s) => s.kind !== 'Store')
  .map((s) => el('option', {value: label(s)}))));

function points() {
  // "area:" shows registered vehicles by SA2, "biz:" modelled vehicles at business premises.
  const p = P(), group = p.show.includes(':') ? p.show.split(':')[0] : null, area = group ? p.show.split(':')[1] : null;
  const rows = dash.data(group === 'biz' ? 'premises_fleet' : group ? 'areas' : 'sites').data;
  const f = area ?? p.show;
  return {area, group, field: f, rows: rows.filter((r) => r[f] > 0 && r.x !== null && (!p.state || r.state === p.state)
    && (area || !p.rank || String(r.rank) === p.rank)
    && (f !== 'trips_per_week' || r.kind === 'Store')).sort((a, b) => b[f] - a[f])};
}
const UNIT = {diesel_total: 'ML of diesel a year', trips_per_week: 'deliveries a week'};
const typeName = (f) => document.querySelector(`[data-param="show"] option[value="${CSS.escape(f)}"]`)?.textContent ?? f;

dash.draw('map-note', (n) => {
  if (!ok('sites', 'areas', 'premises_fleet')) { n.textContent = DASH; return; }
  const {area, group, field, rows} = points();
  const total = d3.sum(rows, (r) => r[field]);
  const what = group === 'biz' ? `${field === 'total' ? 'vehicles' : typeName(`biz:${field}`).toLowerCase()} at ${F.int(rows.length)} business premises. These are typical numbers for each kind of business, not counts. Only premises with 20 or more vehicles are drawn.`
    : area ? `${typeName(`area:${field}`).toLowerCase()} registered across ${plural(rows.length, 'area')}, from the 2026 vehicle census.`
    : field === 'diesel_total' ? `ML of diesel a year at ${plural(rows.length, 'site')}.`
      : field === 'trips_per_week' ? `deliveries a week to ${plural(rows.length, 'store')}.`
        : `${field === 'vehicles' ? 'vehicles' : typeName(field).toLowerCase()} at ${plural(rows.length, 'site')}.`;
  const lost = area ? 0 : dash.data('sites').data.filter((r) => r[field] > 0 && r.x === null).length;
  n.textContent = rows.length ? `${F.int(total)} ${what}${lost ? ` Another ${plural(lost, 'operator')} without one location ${lost === 1 ? 'is' : 'are'} not shown.` : ''}` : 'No site matches these filters. Set one back to All.';
});

const view = {k: 1, x: 0, y: 0, state: null};
dash.draw('map', {
  mount(box) {
    const canvas = el('canvas', {role: 'img', tabindex: '0'});
    const tip = el('div', {class: 'ot-tip'});
    const zoomBox = el('div', {class: 'ot-zoom'});
    const m = {canvas, tip, shown: [], base: null};
    const zoom = d3.zoom().scaleExtent([1, 60])
      .filter((e) => (e.type === 'wheel' ? e.ctrlKey || e.metaKey : e.type.startsWith('touch') ? e.touches.length > 1 : !e.button))
      .on('zoom', (e) => { Object.assign(view, {k: e.transform.k, x: e.transform.x, y: e.transform.y}); m.paint?.(); });
    m.zoom = zoom;
    d3.select(canvas).call(zoom).on('dblclick.zoom', null);
    for (const [t, name, f] of [['+', 'Zoom in', 2], ['\u2212', 'Zoom out', 0.5], ['Reset', 'Show all of Australia', 0]]) {
      const b = el('button', {class: 'ot-btn', type: 'button', 'aria-label': name, text: t});
      b.addEventListener('click', () => (f ? d3.select(canvas).call(zoom.scaleBy, f) : d3.select(canvas).call(zoom.transform, d3.zoomIdentity)));
      zoomBox.append(b);
    }
    const near = (e, r = 14) => {
      const [mx, my] = d3.pointer(e, canvas);
      let best = null, bd = Infinity;
      for (const s of m.shown) {
        const d = Math.hypot(s.sx - mx, s.sy - my) - s.r;
        if (d < r && (d < bd - 0.5)) { bd = Math.max(d, 0); best = s; if (d < 0 && s.r < 6) break; }
      }
      // Small circles sit on large ones, so the smallest under the pointer wins.
      const under = m.shown.filter((s) => Math.hypot(s.sx - mx, s.sy - my) <= s.r);
      return under.length ? under[under.length - 1] : best;
    };
    canvas.addEventListener('pointermove', (e) => {
      const s = near(e);
      canvas.style.cursor = s && !m.area ? 'pointer' : 'grab';
      if (!s) { tip.style.visibility = 'hidden'; return; }
      const v = s.d[m.field];
      const unit = UNIT[m.field] ?? (m.field === 'vehicles' ? 'vehicles' : m.field === 'total' ? 'vehicles' : typeName(m.area ? `${m.group}:${m.field}` : m.field).toLowerCase());
      tip.replaceChildren(el('strong', {text: `${v < 10 ? F.d1(v).replace(/\.0$/, '') : F.int(v)} ${unit}`}),
        el('span', {text: m.group === 'biz' ? `${s.d.name}, ${s.d.state}` : m.area ? `${s.d.sa2_name}, ${s.d.state}` : label(s.d)}),
        ...(m.group === 'biz' ? [el('span', {text: `${s.d.kind}. Modelled`})] : []),
        ...(m.area ? [] : [el('span', {text: `${s.d.kind}. ${s.d.rank_name}`})]));
      const w = box.clientWidth, tw = tip.offsetWidth;
      tip.style.left = `${Math.max(0, Math.min(w - tw, s.sx + 14 + tw > w ? s.sx - tw - 14 : s.sx + 14))}px`;
      tip.style.top = `${Math.max(0, s.sy - tip.offsetHeight - 8)}px`;
      tip.style.visibility = 'visible';
    });
    canvas.addEventListener('pointerleave', () => { tip.style.visibility = 'hidden'; });
    canvas.addEventListener('click', (e) => { const s = near(e); if (s && !m.area) pick(s.d.site_id); });
    canvas.addEventListener('keydown', (e) => {
      const f = {'+': 2, '=': 2, '-': 0.5}[e.key], pan = {ArrowLeft: [40, 0], ArrowRight: [-40, 0], ArrowUp: [0, 40], ArrowDown: [0, -40]}[e.key];
      if (f) d3.select(canvas).call(zoom.scaleBy, f);
      if (pan) { e.preventDefault(); d3.select(canvas).call(zoom.translateBy, pan[0] / view.k, pan[1] / view.k); }
    });
    box.append(canvas, zoomBox, tip);
    return m;
  },
  update(box, m) {
    if (dash.data('sites').status !== 'loading') box.classList.remove('dash-skeleton');
    if (!ok('sites', 'areas', 'basemap', 'premises_fleet')) return;
    const {canvas} = m, w = Math.max(260, box.clientWidth), h = Math.round(Math.min(620, w * 0.92));
    const X = [-2050, 2150], Y = [1050, 4950];
    const s = Math.min(w / (X[1] - X[0]), h / (Y[1] - Y[0]));
    const ox = (w - s * (X[1] - X[0])) / 2 - s * X[0], oy = (h - s * (Y[1] - Y[0])) / 2 - s * Y[0];
    const {area, group, field, rows} = points();
    Object.assign(m, {area, group, field});
    const dpr = devicePixelRatio || 1;
    if (canvas.width !== w * dpr || canvas.height !== h * dpr) { canvas.width = w * dpr; canvas.height = h * dpr; canvas.style.height = `${h}px`; }
    m.zoom.extent([[0, 0], [w, h]]).translateExtent([[-40, -40], [w + 40, h + 40]]);
    const st = P().state;
    if (view.state !== st) {  // a chosen state fills the map
      view.state = st;
      const on = rows.length ? rows : [];
      let t = d3.zoomIdentity;
      if (st && on.length) {
        const ex = d3.extent(on, (r) => r.x * s + ox), ey = d3.extent(on, (r) => r.y * s + oy);
        const k = Math.min(12, 0.8 / Math.max((ex[1] - ex[0]) / w, (ey[1] - ey[0]) / h, 0.05));
        t = d3.zoomIdentity.translate(w / 2, h / 2).scale(k).translate(-(ex[0] + ex[1]) / 2, -(ey[0] + ey[1]) / 2);
      }
      d3.select(canvas).call(m.zoom.transform, t);
    }
    const max = d3.max(rows, (r) => r[field]) || 1;
    const big = group === 'biz' ? 7 : area ? 9 : field === 'trips_per_week' ? 5 : Math.min(26, w / 22);
    const size = (v) => Math.max(area ? 0.7 : 2, big * Math.sqrt(v / max));
    const C = {a: css(box, dash.colors[0]), b: css(box, dash.colors[1]), grey: css(box, 'var(--cds-chart-muted)'), land: css(box, 'var(--color-bg)'),
      line: css(box, 'var(--cds-chart-axis)'), ring: css(box, 'var(--color-panel)'), ink: css(box, 'var(--color-fg)')};
    const land = dash.data('basemap').data.map((b) => new Path2D(b.path));
    const chosen = P().site;
    canvas.setAttribute('aria-label', `Map of Australia with ${rows.length} circles sized by ${typeName(area ? `${group}:${field}` : field).toLowerCase()}. The same sites are listed under Evidence.`);
    m.paint = () => {
      const g = canvas.getContext('2d');
      g.setTransform(dpr, 0, 0, dpr, 0, 0); g.clearRect(0, 0, w, h);
      g.save(); g.translate(view.x + ox * view.k, view.y + oy * view.k); g.scale(s * view.k, s * view.k);
      g.lineWidth = 1 / (s * view.k); g.strokeStyle = C.line; g.fillStyle = C.land;
      land.forEach((l) => { g.fill(l); g.stroke(l); }); g.restore();
      const grow = Math.min(2.2, view.k ** 0.35);
      m.shown = rows.map((d) => ({d, sx: (d.x * s + ox) * view.k + view.x, sy: (d.y * s + oy) * view.k + view.y, r: size(d[field]) * grow}))
        .filter((q) => q.sx > -30 && q.sy > -30 && q.sx < w + 30 && q.sy < h + 30);
      for (const q of m.shown) {
        g.beginPath(); g.arc(q.sx, q.sy, q.r, 0, 7);
        const [key, op] = area || field === 'trips_per_week' ? ['a', area ? 0.55 : 0.6] : colour[q.d.rank];
        g.globalAlpha = 0.9; g.fillStyle = C.ring; if (q.r > 3) g.fill();
        g.globalAlpha = q.r > 3 ? op : Math.max(op, 0.6);
        g.fillStyle = C[key]; g.fill();
        if (q.r > 3) { g.globalAlpha = 1; g.lineWidth = 1; g.strokeStyle = C[key]; g.stroke(); }
      }
      g.globalAlpha = 1;
      const c = m.shown.find((q) => q.d.site_id === chosen);
      if (c && !area) { g.beginPath(); g.arc(c.sx, c.sy, c.r + 4, 0, 7); g.lineWidth = 2.5; g.strokeStyle = C.ink; g.stroke(); }
    };
    m.paint();
  },
});

// ---------- the chosen site ----------
const chosen = () => {
  const id = P().site, find = (t) => dash.data(t).data.find((r) => r.site_id === id);
  return {id, s: find('sites'), d: find('detail') ?? {}, v: dash.data('vehicles').data.filter((r) => r.site_id === id),
    src: dash.data('sources').data.filter((r) => r.site_id === id)};
};
dash.draw('site-head', (n) => {
  if (!ok('sites')) return failed(n, 'sites');
  const {s} = chosen();
  if (!s) { n.replaceChildren(el('h2', {text: 'Select a site on the map'})); return; }
  const chip = el('span', {class: 'ot-chip'});
  const dot = el('i', {class: 'ot-dot'}); const [c, o] = colour[s.rank] ?? ['grey', 0.4];
  dot.style.background = hue(c); dot.style.opacity = o;
  chip.append(dot, `Evidence: ${s.rank_name.toLowerCase()}`);
  const who = [s.kind, s.responsible_emitter, [s.sa2_name, s.state].filter(Boolean).join(', ')].filter(Boolean).join('. ');
  n.replaceChildren(el('h2', {text: s.facility}), el('p', {class: 'ot-muted ot-small', text: who}), chip);
});
dash.draw('site-none', (n) => {
  if (!ok('sites', 'vehicles')) { n.textContent = DASH; return; }
  const {s, v} = chosen();
  n.textContent = v.length ? '' : s?.kind === 'Store' ? 'Stores do not hold trucks. Select its distribution centre to see them.'
    : s?.rank === 5 ? 'The diesel here most likely runs generators, drilling rigs or ships, so it is not turned into vehicles.' : 'No vehicle estimate for this site.';
});
const BASIS = {'A stated': 'Published count', 'B planning document': 'Planning document', 'A derived': 'Worked out from published data', 'B derived': 'Worked out from published data',
  'A stated minimum': 'Published minimum', 'A company fleet': 'Published for the whole company', 'E indicative': 'Indicative',
  'E indicative, stated minimum': 'Indicative, above a published minimum', 'D modelled': 'Modelled', 'D modelled, stated minimum': 'Modelled, above a published minimum'};
dash.draw('site-fleet', (n) => {
  const {v} = chosen();
  n.replaceChildren(...v.sort((a, b) => b.central - a.central).map((r) => el('tr', {'data-key': `${enc(r.site_id)},${enc(r.type)}`},
    el('td', {text: r.type_name}), el('td', {class: 'n', text: num(r.low)}), el('td', {class: 'n', text: num(r.central)}),
    el('td', {class: 'n', text: num(r.high)}), el('td', {text: BASIS[r.level] ?? r.level}))));
});
const CLASS = {
  surface: ['Small mines run smaller trucks that each burn less. The fuel per truck is read off a curve between a quarry with 2 trucks and a coal mine with 16, then held at the tested rule for large mines.',
    'Dozers, loaders and other support plant follow the numbers per truck at three mines with published lists.', 'The site is assumed to be an open-cut mine unless it is known to be underground.'],
  quarry: ['Quarries run small dump trucks. The fuel per truck is read off a curve that starts at a quarry with 2 trucks burning 455,000 litres a year on site.',
    'Loaders, excavators and other plant follow the numbers per truck at two quarries with published lists.'],
  underground: ['The site is treated as an underground mine. Trucks, loaders, drills and support vehicles are set in proportion to diesel at Newmont\u2019s Tanami mine, which has published its fleet.',
    'At block cave mines, where ore leaves by conveyor or shaft, no trucks are given.'],
  mixed: ['The site has open-cut and underground mining. Half the diesel is given to each, for want of a published split.', 'Surface plant follows the curve for small mines. Underground plant follows Newmont\u2019s Tanami mine.'],
  underground_coal: ['One Queensland underground coal mine had 89 diesel vehicles on site during a longwall move. This mine gets that number, scaled by its diesel and held between 20 and 130. Types are not known.'],
  container_port: ['Diesel is divided by about 54,000 litres a year for each straddle carrier, the average across five terminals with published counts.'],
  factory: ['Diesel is shared between forklifts (45%), wheel loaders (40%) and yard trucks (15%), then divided by typical yearly fuel for each. The shares are a judgement.'],
  waste: ['Diesel is shared between dozers and compactors, loaders, dump trucks, excavators and water carts, then divided by typical yearly fuel for each. The shares are a judgement.'],
  bulk_port: ['Diesel is shared between stockpile dozers, wheel loaders and service trucks, then divided by typical yearly fuel for each. Both steps are judgements.'],
  feedlot: ['Diesel is shared between wheel loaders, feed trucks and tractors, then divided by typical yearly fuel for each. The shares are a judgement.'],
  airport: ['Diesel is divided by the average yearly fuel of airport support equipment in a 2005 national inventory.'],
};
dash.draw('site-steps', (n) => {
  if (!ok('sites', 'detail', 'vehicles', 'facts')) { n.replaceChildren(); return; }
  const {id, s, d, v} = chosen(), out = [];
  if (!s) { n.replaceChildren(); return; }
  const D = (f, fmt) => mark(id, f, d[f], fmt), S = (f, fmt) => mark(id, f, s[f], fmt, 'sites');
  const V = (r, f = 'central') => el('b', {'data-source': 'vehicles', 'data-field': f, 'data-where': `site_id=${enc(id)}&type=${r.type}`, text: num(r[f])});
  if (s.kind === 'Store') {
    const names = (d.dcs ?? '').split(';').map((c) => dash.data('sites').data.find((r) => r.site_id === `DC-${c}`)?.facility).filter(Boolean);
    out.push(say('li', 'The store was found in OpenStreetMap.'),
      say('li', `It was linked to the quickest centre by road that serves its state: ${names.join(' for one product group and ') || 'none found'}.`),
      say('li', 'Woolworths Group\u2019s published 28,000 trips a week were shared across its stores, with small formats counted as half. Coles stores get the same rate. This store gets ', S('trips_per_week', F.d1), ' deliveries a week.'),
      say('li', 'The average round trip is ', S('median_round_trip_km'), ` km.${d.long_haul ? ' At least one leg is over 1,500 km, where rail, sea or road trains are likely, so it is left out of the truck totals.' : ''}`));
  } else if (s.kind === 'Distribution centre') {
    if (v.length) {
      out.push(say('li', 'Each store was linked to the quickest eligible centre by road. This one serves ', D('stores'), ' stores.'),
        say('li', 'Its share of the published trip total is ', S('trips_per_week'), ' a week, on round trips of up to 1,500 km. The middle round trip is ', S('median_round_trip_km'), ' km.'),
        say('li', 'Driving time plus 1.5 hours to load and unload, over an 84 hour truck week, keeps ', V(v[0]), ' trucks busy.'),
        say('li', 'Those trips burn ', D('road_ml_low', F.d1), ' to ', S('road_ml', F.d1), ' ML of diesel a year. The low end uses rigid truck fuel use, the high end articulated trucks.'));
    } else out.push(say('li', `This centre is listed but has no store trips, because its role is ${d.dc_role ?? 'not known'}. Linehaul between centres is not modelled yet.`));
  } else {
    if (d.method === 'n2o_only') {
      out.push(say('li', 'The regulator published ', D('n2o_t'), ' t CO2-e of nitrous oxide for this site. At a coal mine that gas comes mainly from diesel engines.'),
        say('li', 'Dividing by ', fact('n2o_factor', d3.format('.1f')), ' kg per GJ and ', fact('gj_per_kl', d3.format('.1f')), ' GJ per kL gives ', D('offroad_ml', F.d1), ' ML of off-road diesel, limited by the site\u2019s reported CO2.'));
      if (d.mine_type !== 'open_cut') out.push(say('li', 'This mine is underground or mixed. Gas flaring and gas engines can look like diesel, so that figure is treated as unreliable.'));
    } else if (d.method === 'three_gas') {
      out.push(say('li', 'The regulator published CO2 (', D('co2_t'), ' t), methane (', D('ch4_t'), ' t) and nitrous oxide (', D('n2o_t'), ' t). Each fuel gives off these gases in a different ratio.'),
        say('li', 'The simplest fuel mix that matches all three gives ', D('offroad_ml', F.d1), ' ML of off-road diesel, ', D('road_rail_ml', F.d1), ' ML of rail or road diesel and ', D('gas_tj'), ' TJ of natural gas. The worst mismatch is ', D('fit_error', F.pct), '.'));
    } else if (d.covered_t != null) out.push(say('li', 'The regulator\u2019s gas data could not separate diesel here, because other fuels or gas releases dominate.'));
    if (s.diesel_method === 'NPI nitrogen oxides') {
      out.push(say('li', 'The site reported ', D('fugitive_nox_t'), ' t of nitrogen oxides that did not come from a stack. Its fine particles are in the range that diesel plant gives.'),
        say('li', 'Mines with known diesel release about ', fact('nox_factor', d3.format('.1f')), ' t per ML. That gives ', S('diesel_ml', F.d1), ' ML, with a range of ', S('diesel_ml_low', F.d1), ' to ', S('diesel_ml_high', F.d1), ` ML.${d.capped === true ? ' It was capped, because sites outside the Safeguard Mechanism emit under 100,000 t.' : ''}`));
    }
    const how = CLASS[d.site_class];
    if (how && v.some((r) => r.basis === 'indicative')) {
      out.push(...how.map((x) => say('li', x)));
      if (v.some((r) => r.basis === 'counted')) out.push(say('li', 'Published counts were found for some types and replace the estimates.'));
      out.push(say('li', 'These rules have had little testing. At one site, treat the count as right to within a factor of two at best.'));
    } else if (v.length && v.every((r) => r.basis === 'counted') && !v.some((r) => ['haul_trucks', 'locomotives'].includes(r.type))) {
      out.push(say('li', 'The vehicles come from the operator\u2019s published fleet. Diesel was not used to count them.'));
    }
    const haul = how ? null : v.find((r) => r.type === 'haul_trucks'), loco = v.find((r) => r.type === 'locomotives');
    if (haul) {
      const pub = haul.level.startsWith('A') || haul.level.startsWith('B');
      if (pub) out.push(say('li', 'A published figure sets the haul trucks at ', V(haul), '. The model rule is not used for them.'));
      else out.push(say('li', 'Nine mines with known fleets burn ', fact('ml_rule', F.d2), ' ML of site diesel per haul truck. Applied here, that gives ', V(haul), ' trucks. The spread between those mines gives ', V(haul, 'low'), ' to ', V(haul, 'high'), '.'),
        ...(haul.level.includes('minimum') ? [say('li', 'A published partial count was used as a floor.')] : []));
      if (d.split_year) out.push(say('li', 'This mine changed owner during the year, so it is listed twice. The published count is split between the two entries by diesel use.'));
      const counted = v.filter((r) => r.type !== 'haul_trucks' && r.basis === 'counted').length;
      out.push(say('li', counted ? 'Published counts also set some or all of the support plant. Anything left uses ratios per truck from three NSW coal mines.'
        : 'Dozers, excavators and other support plant use ratios per haul truck from three NSW coal mines, with a 30% margin either side.'));
      out.push(say('li', 'When the rule is tested on a mine it has not seen, errors run from ', fact('loo_low', F.pct), ' to +', fact('loo_high', F.pct), '.'));
    } else if (loco) out.push(say('li', 'The operator\u2019s published fleet sets the locomotives at ', V(loco), '. Diesel is a separate estimate and was not used to count them.'));
    else if (s.rank === 5) out.push(say('li', 'The diesel is not turned into vehicles. At this kind of site it most likely runs generators, drilling rigs or ships, or its source is not clear.'));
    if (!out.length || (s.rank === 6 && !out.length)) out.push(say('li', 'The site is listed in the pollutant inventory but reports no diesel-like emissions, usually because it is under the reporting threshold. No figure was made up for it.'));
  }
  n.replaceChildren(...out);
});
dash.draw('site-sources', (n) => {
  const {src} = chosen();
  n.replaceChildren(...src.map((r) => {
    const name = /^https?:\/\//.test(r.url ?? '') ? el('a', {href: r.url, target: '_blank', rel: 'noopener', text: r.source}) : document.createTextNode(r.source);
    return el('tr', {'data-key': `${enc(r.site_id)},${r.rank}`}, el('td', {class: 'n', text: r.rank}), el('td', {}, name),
      el('td', {text: r.role}), el('td', {text: r.value ?? DASH}), el('td', {text: r.note ?? DASH}));
  }));
});
dash.draw('site-checks', (n) => {
  if (!ok('sites', 'detail')) { n.replaceChildren(); return; }
  const {id, s, d} = chosen(), out = [];
  if (!s) { n.replaceChildren(); return; }
  const D = (f, fmt) => mark(id, f, d[f], fmt);
  if (s.agreement != null) out.push(say('li', 'The pollutant inventory gives a second diesel estimate of ', D('nox_ml', F.d1), ' ML, which is ', mark(id, 'agreement', s.agreement, F.pct, 'sites'), ' of the figure used. Its conversion factor was set on these same mines, so this tests the site, not the method.'));
  if (d.used != null && d.covered_t) out.push(d.method === 'three_gas'
    ? say('li', 'Vehicles and KILN heat together fit the site\u2019s reported emissions. That is by design here, because diesel was worked out from them.')
    : say('li', 'Vehicles and KILN heat together come to ', D('used', F.pct), ' of the site\u2019s reported emissions.', d.used > 1.02 ? ' That is over the limit and needs review.' : ''));
  if (d.electrify_gwh > 0 && d.electricity_gwh > 0) out.push(say('li', 'Running this diesel plant on batteries would take about ', D('electrify_gwh'), ' GWh a year. KILN estimates the site uses ', D('electricity_gwh'), ' GWh now.'));
  if (d.output_2036 != null && s.vehicles > 0) out.push(say('li', 'Recon has real output for this industry and state at ', D('output_2036', F.pct), ' of its 2026 level by 2036. Vehicles would follow if the site stays open.'));
  if (!out.length) out.push(el('li', {class: 'ot-muted', text: 'No second source to check against.'}));
  n.replaceChildren(...out);
});

// ---------- charts ----------
function frame(n) {
  let tip = n.querySelector('.ot-tip');
  n.replaceChildren(); tip = el('div', {class: 'ot-tip'});
  const svg = d3.select(n).append('svg').attr('role', 'img'); n.append(tip);
  const show = (e, head, ...lines) => {
    tip.replaceChildren(el('strong', {text: head}), ...lines.filter(Boolean).map((t) => el('span', {text: t})));
    const [x, y] = d3.pointer(e, n), w = n.clientWidth;
    tip.style.left = `${Math.max(0, Math.min(w - tip.offsetWidth, x + 14))}px`;
    tip.style.top = `${Math.max(0, y - tip.offsetHeight - 10)}px`; tip.style.visibility = 'visible';
  };
  return {svg, show, hide: () => { tip.style.visibility = 'hidden'; }, w: Math.max(240, n.clientWidth)};
}
const widest = (svg, texts, cls = '') => {
  const t = svg.append('text').attr('class', cls); let m = 0;
  for (const s of texts) { t.text(s); m = Math.max(m, t.node().getComputedTextLength()); }
  t.remove(); return m;
};

dash.draw('fleet-chart', (n) => {
  if (!ok('types')) return failed(n, 'types');
  const rows = dash.data('types').data, {svg, show, hide, w} = frame(n);
  const row = 30, left = Math.min(w * 0.52, widest(svg, rows.map((r) => r.type_name)) + 12);
  let y = 0; const at = [], heads = []; let last = null;
  for (const r of rows) { if (r.group !== last) { if (last) y += 10; heads.push([r.group, y]); y += 26; last = r.group; } at.push(y); y += row; }
  const h = y + 26, x = d3.scaleLinear([0, d3.max(rows, (r) => r.high ?? r.central)], [left, w - 52]).nice(4);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Vehicles by type, split into published, modelled and indicative counts, with ranges');
  const ax = svg.append('g');
  for (const t of x.ticks(w < 500 ? 3 : 6)) {
    ax.append('line').attr('class', 'grid').attr('x1', x(t)).attr('x2', x(t)).attr('y1', 22).attr('y2', h - 22);
    ax.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 6).attr('text-anchor', 'middle').text(F.int(t));
  }
  svg.selectAll('text.head').data(heads).join('text').attr('x', 0).attr('y', (d) => d[1] + 16).style('font-weight', 'var(--cds-font-weight-medium)').text((d) => d[0]);
  const g = svg.selectAll('g.r').data(rows).join('g').attr('class', 'r').attr('transform', (d, i) => `translate(0,${at[i]})`);
  g.append('text').attr('x', left - 10).attr('y', 18).attr('text-anchor', 'end').text((d) => d.type_name);
  const part = (key, from, [k, o]) => g.filter((d) => d[key] > 0).append('rect').attr('x', (d) => x(from(d)) + (from(d) > 0 ? 1 : 0)).attr('y', 6).attr('height', 16).attr('rx', 2)
    .attr('width', (d) => Math.max(1, x(from(d) + d[key]) - x(from(d)) - (from(d) > 0 ? 1 : 0))).style('fill', hue(k)).style('opacity', o);
  part('counted', () => 0, colour[1]); part('modelled', (d) => d.counted, colour[3]); part('indicative', (d) => d.counted + d.modelled, colour[4]);
  g.filter((d) => d.low !== null && d.low !== d.high).append('path').attr('d', (d) => `M${x(d.low)},14H${x(d.high)}M${x(d.low)},10V18M${x(d.high)},10V18`)
    .style('stroke', 'var(--color-fg)').style('stroke-width', 1.5).style('fill', 'none');
  g.append('text').attr('x', (d) => x(Math.max(d.high ?? 0, d.central)) + 8).attr('y', 18).text((d) => F.int(d.central));
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent')
    .on('pointermove', (e, d) => show(e, `${F.int(d.central)} ${d.type_name.toLowerCase()}`, d.low !== null ? `Range ${F.int(d.low)} to ${F.int(d.high)}` : 'No range yet',
      `Published ${F.int(d.counted)}, modelled ${F.int(d.modelled)}, indicative ${F.int(d.indicative)}`, `${plural(d.sites, 'site')}`)).on('pointerleave', hide);
});

// ---------- transport moves ----------
const ENERGY = [['site', 'Takes on energy on site, during the shift'], ['base', 'Takes on energy at base, between shifts'], ['route', 'Takes on energy along the way']];
const energyColour = (k) => dash.colors[ENERGY.findIndex((e) => e[0] === k)] ?? 'var(--cds-chart-muted)';
let picked = null, chosenMove = null;
const order = () => new Map(dash.data('archetypes').data.map((a, i) => [a.archetype, i + 1]));
const short = (v) => (v < 10 ? F.d1(v) : F.int(v));
// What each control can show: value, range if there is one, axis title and scale.
const AXES = {
  km_day: {v: (d) => d.km_day, range: (d) => [d.km_low, d.km_high], title: 'Kilometres on a typical working day', domain: [1, 1500]},
  km_year: {v: (d) => d.km_day * d.days, range: (d) => [d.km_low * d.days, d.km_high * d.days], title: 'Kilometres in a year', domain: [150, 600000]},
  days: {v: (d) => d.days, title: 'Days worked in a year', domain: [70, 380], linear: true},
  weight_t: {v: (d) => d.weight_t, range: (d) => [d.weight_low, d.weight_high], title: 'Loaded weight, tonnes', domain: [1, 50000]},
  litres_day: {v: (d) => d.litres_day, title: 'Litres a day, each vehicle', domain: [3, 6000]},
  vehicles: {v: (d) => d.vehicles, title: 'Number of vehicles', domain: [300, 6000000]},
};
const moveControl = Object.fromEntries(['x', 'y', 'size'].map((k) => [k, document.querySelector(`#moves-${k}`)]));
const redrawMoves = () => ['moves-key', 'moves-chart', 'moves-detail', 'moves-note'].forEach((k) => dash.draw(k));
Object.values(moveControl).forEach((c) => c?.addEventListener('change', redrawMoves));
document.querySelector('#moves-reset')?.addEventListener('click', () => {
  Object.values(moveControl).forEach((c) => { c.selectedIndex = 0; }); picked = null; chosenMove = null; redrawMoves();
});
dash.draw('moves-energy', (n) => n.replaceChildren(...ENERGY.map(([k, t]) => {
  const dot = el('i', {class: 'ot-dot'}); dot.style.background = energyColour(k);
  const s = el('span', {class: 'ot-key'}); s.append(dot, t); return s;
})));
dash.draw('moves-key', (n) => n.replaceChildren(...(ok('archetypes') ? dash.data('archetypes').data : []).map((a, i) => {
  const b = el('button', {type: 'button', 'aria-pressed': String(picked === a.archetype)}), dot = el('i', {class: 'ot-dot'});
  dot.style.background = energyColour(a.energy); b.append(dot, `${i + 1}. ${a.name}`);
  b.addEventListener('click', () => {
    picked = picked === a.archetype ? null : a.archetype; chosenMove = null; redrawMoves();
    document.querySelectorAll('[data-draw="moves-key"] button')[i]?.focus();
  });
  return b;
})));
dash.draw('moves-note', (n) => {
  const logs = [moveControl.x, moveControl.y].filter((c) => !AXES[c.value].linear).length;
  n.textContent = `${moveControl.size.value === 'vehicles' ? 'Bigger circles hold more vehicles.' : 'Bigger circles burn more fuel in a year.'} ${logs === 2 ? 'Both scales go' : 'The upright scale goes'} up ten times at each main line.`;
});
dash.draw('moves-detail', (n) => {
  const d = ok('moves', 'archetypes') && chosenMove ? dash.data('moves').data.find((r) => r.move === chosenMove) : null;
  if (!d) { n.replaceChildren(); return; }
  const a = dash.data('archetypes').data.find((r) => r.archetype === d.archetype);
  const V = (f, fmt) => el('b', {'data-source': 'moves', 'data-field': f, 'data-where': `move=${enc(d.move)}`, text: fmt(d[f])});
  const item = (t, ...v) => { const w = el('div'); const dd = el('dd'); dd.append(...v); w.append(el('dt', {text: t}), dd); return w; };
  const dl = el('dl');
  dl.append(item('Vehicles', V('vehicles', F.int)), item('Fuel in a year', V('fuel_ml', F.int), ' ML, ', V('fuel_share', F.pct), ' of the total'),
    item('Fuel a day, each vehicle', V('litres_day', short), ' L'), item('Working day', V('km_day', F.int), ' km, from ', V('km_low', F.int), ' to ', V('km_high', F.int)),
    item('Loaded weight', V('weight_t', short), ' t, from ', V('weight_low', short), ' to ', V('weight_high', short)), item('Days worked in a year', V('days', F.int)),
    item('Distance comes from', d.km_basis === 'Model' ? 'The model' : 'Judgement'));
  n.replaceChildren(el('h3', {text: d.name}), el('p', {text: `${order().get(d.archetype)}. ${a.name}. ${a.why}`}), dl);
  n.firstChild.style.marginTop = 0;
});
const lastSpot = new Map();
dash.draw('moves-chart', (n) => {
  if (!ok('moves', 'archetypes')) return failed(n, 'moves', 'archetypes');
  const {svg, show, hide, w} = frame(n), no = order(), wide = w >= 640, h = wide ? 600 : 520;
  const ax = AXES[moveControl.x.value], ay = AXES[moveControl.y.value], sz = moveControl.size.value;
  const rows = [...dash.data('moves').data].sort((a, b) => b[sz] - a[sz]);
  const scale = (o, r) => (o.linear ? d3.scaleLinear(o.domain, r) : d3.scaleLog(o.domain, r).clamp(true));
  const ticks = (o) => (o.linear ? [100, 200, 300] : d3.range(0, 8).map((k) => 10 ** k).filter((t) => t >= o.domain[0] && t <= o.domain[1]));
  const left = widest(svg, ticks(ay).map((t) => F.int(t)), 'm') + 14, foot = 44;
  const x = scale(ax, [left, w - 12]), y = scale(ay, [h - foot, 8]);
  const r = d3.scaleSqrt([0, d3.max(rows, (d) => d[sz])], [0, wide ? 40 : 24]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('role', 'group').attr('aria-label', `Transport moves. Across: ${ax.title}. Up: ${ay.title}. The table below lists every move.`);
  const clear = () => { if (chosenMove) { chosenMove = null; redrawMoves(); } };
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').on('click', clear);
  for (const t of ticks(ax)) {
    svg.append('line').attr('class', 'grid').attr('x1', x(t)).attr('x2', x(t)).attr('y1', 8).attr('y2', h - foot);
    svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - foot + 16).attr('text-anchor', 'middle').text(F.int(t));
  }
  for (const t of ticks(ay)) {
    svg.append('line').attr('class', 'grid').attr('x1', left).attr('x2', w - 12).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', left - 8).attr('y', y(t) + 4).attr('text-anchor', 'end').text(F.int(t));
  }
  svg.append('text').attr('class', 'm').attr('x', left).attr('y', h - 6).text(ax.title);
  svg.append('text').attr('class', 'm').attr('x', left + 6).attr('y', 18).text(ay.title);
  const pts = rows.map((d) => ({d, x: x(ax.v(d)), y: y(ay.v(d)), r: Math.max(5, r(d[sz]))}));
  const dim = (d) => (chosenMove ? (d.move === chosenMove ? 1 : 0.2) : picked && d.archetype !== picked ? 0.12 : 1);
  // Moves in the chosen archetype are joined, so the group can be seen.
  const group = pts.filter((p) => p.d.archetype === picked), over = svg.append('g').style('pointer-events', 'none');
  if (group.length > 1 && !chosenMove) over.append('path').attr('d', d3.line((p) => p.x, (p) => p.y)([...group].sort((a, b) => a.x - b.x))).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.5);
  const press = (p) => { chosenMove = chosenMove === p.d.move ? null : p.d.move; hide(); redrawMoves(); };
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  const from = (p) => (still ? null : lastSpot.get(p.d.move)) ?? p;
  const dots = svg.selectAll('circle').data(pts).join('circle').attr('class', 'pt').attr('data-move', (p) => p.d.move)
    .attr('tabindex', 0).attr('role', 'button').attr('aria-pressed', (p) => String(p.d.move === chosenMove))
    .attr('aria-label', (p) => `${p.d.name}, ${p.d.archetype_name}`)
    .attr('cx', (p) => from(p).x).attr('cy', (p) => from(p).y).attr('r', (p) => from(p).r)
    .style('fill', (p) => energyColour(p.d.energy)).style('fill-opacity', 0.6).style('stroke', (p) => (p.d.move === chosenMove ? 'var(--color-fg)' : 'var(--color-panel)')).style('stroke-width', (p) => (p.d.move === chosenMove ? 2 : 1.5)).style('opacity', (p) => dim(p.d))
    .on('pointermove', (e, {d}) => show(e, d.name, `${no.get(d.archetype)}. ${d.archetype_name}`, `${plural(Math.round(d.vehicles), 'vehicle')}, ${F.int(d.fuel_ml)} ML a year`,
      `${F.int(d.km_day)} km a day, ${F.int(d.days)} days a year`, `${short(d.weight_t)} t loaded`, `${short(d.litres_day)} L a day for each vehicle`)).on('pointerleave', hide)
    .on('click', (e, p) => press(p)).on('keydown', (e, p) => {
      if (e.key !== 'Enter' && e.key !== ' ') return;
      e.preventDefault(); press(p); document.querySelector(`[data-draw="moves-chart"] [data-move="${p.d.move}"]`)?.focus();
    });
  const moved = pts.some((p) => Math.hypot(from(p).x - p.x, from(p).y - p.y) > 1 || Math.abs(from(p).r - p.r) > 1);
  if (moved) dots.transition().duration(500).attr('cx', (p) => p.x).attr('cy', (p) => p.y).attr('r', (p) => p.r);
  for (const p of pts) lastSpot.set(p.d.move, {x: p.x, y: p.y, r: p.r});
  // The chosen move shows its range each way.
  const sel = pts.find((p) => p.d.move === chosenMove), marks = svg.append('g').style('pointer-events', 'none');
  if (sel) {
    const bar = [];
    if (ax.range) { const [a, b] = ax.range(sel.d).map(x); bar.push(`M${a},${sel.y}H${b}M${a},${sel.y - 5}v10M${b},${sel.y - 5}v10`); }
    if (ay.range) { const [a, b] = ay.range(sel.d).map(y); bar.push(`M${sel.x},${a}V${b}M${sel.x - 5},${a}h10M${sel.x - 5},${b}h10`); }
    marks.append('path').attr('d', bar.join('')).style('fill', 'none').style('stroke', 'var(--color-fg)').style('stroke-width', 1.5);
  }
  // Labels take the first free spot around their circle. Narrow screens show the number only.
  const taken = pts.map((p) => [p.x - p.r * 0.7, p.y - p.r * 0.7, p.x + p.r * 0.7, p.y + p.r * 0.7]);
  if (sel && ax.range) { const [a, b] = ax.range(sel.d).map(x); taken.push([a - 2, sel.y - 7, b + 2, sel.y + 7]); }
  if (sel && ay.range) { const [a, b] = ay.range(sel.d).map(y); taken.push([sel.x - 7, b - 2, sel.x + 7, a + 2]); }
  const hit = (a, b) => Math.max(0, Math.min(a[2], b[2]) - Math.max(a[0], b[0])) * Math.max(0, Math.min(a[3], b[3]) - Math.max(a[1], b[1]));
  const probe = svg.append('text').style('visibility', 'hidden');
  for (const p of [...pts].sort((a, b) => a.r - b.r)) {
    const text = wide ? `${no.get(p.d.archetype)}. ${p.d.name}` : String(no.get(p.d.archetype));
    const tw = probe.text(text).node().getComputedTextLength();
    let best = null;
    for (const gap of [4, 14, 26, 40, 58, 80]) for (let a = 0; a < 16; a++) {
      const t = a * Math.PI / 8, cx = p.x + Math.cos(t) * (p.r + gap + (Math.cos(t) * tw) / 2 * Math.sign(Math.cos(t) || 1)), cy = p.y + Math.sin(t) * (p.r + gap + 6);
      const b = [cx - tw / 2 - 2, cy - 8, cx + tw / 2 + 2, cy + 7];
      if (b[0] < left + 2 || b[2] > w - 2 || b[1] < 24 || b[3] > h - foot - 2) continue;
      const cost = d3.sum(taken, (o) => hit(b, o)) * 4 + gap * 3 + (a % 4 ? 4 : 0);
      if (!best || cost < best.cost) best = {cost, b, cx, cy, gap};
    }
    if (!best) continue;
    taken.push(best.b);
    if (best.gap > 14) marks.append('line').attr('x1', p.x).attr('y1', p.y).attr('x2', Math.max(best.b[0], Math.min(best.b[2], p.x))).attr('y2', best.cy > p.y ? best.b[1] : best.b[3])
      .style('stroke', 'var(--cds-text-secondary)').style('stroke-width', 1).style('opacity', dim(p.d));
    marks.append('text').attr('x', best.cx).attr('y', best.cy + 4).attr('text-anchor', 'middle').style('opacity', dim(p.d))
      .style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 3).text(text);
  }
  probe.remove();
  if (moved) [over, marks].forEach((g) => g.style('opacity', 0).transition().delay(400).duration(200).style('opacity', 1));
});

// ---------- switching a whole mine ----------
const RUNS = {current: 'Current settings', tax_cap: 'Fuel tax credit cap', carbon: '$88 carbon price', both: 'Cap and carbon price', voucher: 'Electric truck vouchers'};
const legend = (items) => { const lg = el('div', {class: 'ot-legend'}); lg.append(...items.map(([t, c]) => { const s = el('span', {class: 'ot-key'}), d = el('i', {class: 'ot-dot'}); d.style.background = c; s.append(d, t); return s; })); return lg; };
const swPick = {mine: document.querySelector('#switch-mine'), run: document.querySelector('#switch-run')};
const swData = () => {
  if (!ok('mines_cases', 'mines_sites')) return null;
  const mines = [...dash.data('mines_sites').data].sort((a, b) => b.trucks - a.trucks);
  if (!swPick.mine.options.length) {
    swPick.mine.append(...mines.map((m) => el('option', {value: m.site_id, text: m.facility})));
    swPick.mine.value = (mines.find((m) => m.facility === 'Jimblebar Mine') ?? mines[0]).site_id;
  }
  const m = mines.find((r) => r.site_id === swPick.mine.value);
  return {m, mines, c: dash.data('mines_cases').data.find((r) => r.site_id === m.site_id && r.run === swPick.run.value)};
};
swPick.mine?.addEventListener('change', () => ['switch-says', 'switch-chart', 'days-chart'].forEach((k) => dash.draw(k)));
swPick.run?.addEventListener('change', () => ['switch-says', 'switch-chart', 'days-chart'].forEach((k) => dash.draw(k)));
const money = (v) => `$${F.int(Math.abs(v))} million`;
dash.draw('switch-says', (n) => {
  const d = swData();
  if (!d) { n.textContent = DASH; return; }
  const {m, c} = d, b = (source, field, text) => el('b', {'data-source': source, 'data-field': field, 'data-where': `site_id=${m.site_id}${source === 'mines_cases' ? `&run=${c.run}` : ''}`, text});
  const out = [`${m.facility} has about `, b('mines_sites', 'trucks', F.int(m.trucks)), ' haul trucks and will likely close ', m.last_year > 2055 ? 'after 2055' : `around ${m.last_year}`, '. A day of its output is worth about $', b('mines_sites', 'day_m', F.d1(m.day_m)), ' million. '];
  if (!c.open) out.push('It is likely to shut before 2035, so there is no case to show.');
  else {
    out.push('Converting in 2035 would ', c.gain > 0 ? 'gain ' : 'cost ', b('mines_cases', 'gain', money(c.gain)), ' overall. ');
    out.push(...(c.bear_days > 0.05 ? ['In its best year, ', String(c.bear_year), ', it could lose up to ', b('mines_cases', 'bear_days', F.int(c.bear_days)), ` days of output and still break even. The model expects ${F.int(c.days)}.`]
      : ['It would not pay in any year to 2050, even with no output lost.']));
    if (m.owners === 'Fortescue') out.push(' The model still converts it from 2028, because the owner has announced it.');
  }
  n.replaceChildren(...out);
});
const PARTS = [['running', 'Haul truck fuel, power and upkeep'], ['support', 'Support machines plugged in'], ['trucks', 'Price of haul trucks'], ['early', 'Trucks replaced early'], ['chargers', 'Chargers'],
  ['site_works', 'Power supply and site works'], ['lost_output', 'Output lost'], ['gain', 'Overall']];
dash.draw('switch-chart', (n) => {
  const d = swData();
  if (!d) return failed(n, 'mines_cases');
  const {svg, show, hide, w} = frame(n), {c, m} = d;
  if (!c.open) { svg.attr('height', 40).attr('viewBox', `0 0 ${w} 40`); svg.append('text').attr('class', 'm').attr('x', 0).attr('y', 24).text('Likely to shut before 2035'); return; }
  const row = 34, h = PARTS.length * row + 8, f = (v) => `${v < 0 ? '\u2212' : '+'}${F.int(Math.abs(v))}`;
  const left = Math.min(w * 0.48, widest(svg, PARTS.map((p) => p[1])) + 14), mine = dash.data('mines_cases').data.filter((r) => r.site_id === m.site_id);
  const vals = mine.flatMap((r) => PARTS.map(([k]) => r[k])), x = d3.scaleLinear([Math.min(0, d3.min(vals)), Math.max(0, d3.max(vals))], [left + 48, w - 48]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Business case for converting ${m.facility} in 2035: ${PARTS.map(([k, t]) => `${t} ${f(c[k])}`).join(', ')} million dollars`);
  svg.append('line').attr('x1', x(0)).attr('x2', x(0)).attr('y1', 0).attr('y2', h).style('stroke', 'var(--cds-chart-axis)');
  PARTS.forEach(([k, t], i) => {
    const v = c[k], y = i * row + 4, all = k === 'gain';
    if (all) svg.append('line').attr('class', 'grid').attr('x1', 0).attr('x2', w).attr('y1', y - 1).attr('y2', y - 1);
    svg.append('text').attr('x', left - 10).attr('y', y + 20).attr('text-anchor', 'end').style('font-weight', all ? 'var(--cds-font-weight-medium)' : null).text(t)
      .each(function () { let s = t; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
    svg.append('rect').attr('x', Math.min(x(0), x(v))).attr('width', Math.max(1, Math.abs(x(v) - x(0)))).attr('y', y + 5).attr('height', 20).attr('rx', 3).style('fill', all ? 'var(--color-fg)' : v >= 0 ? dash.colors[0] : dash.colors[1]);
    svg.append('text').attr('x', x(v) + (v < 0 ? -6 : 6)).attr('y', y + 20).attr('text-anchor', v < 0 ? 'end' : 'start').style('font-weight', all ? 'var(--cds-font-weight-medium)' : null).text(f(v));
    svg.append('rect').attr('width', w).attr('height', row).attr('y', y).style('fill', 'transparent').on('pointermove', (e) => show(e, t, ...mine.map((r) => `${RUNS[r.run]}: ${f(r[k])} million`))).on('pointerleave', hide);
  });
  n.append(legend([['Saves money', dash.colors[0]], ['Costs money', dash.colors[1]]]));
});
const MINERALS = [['coal', 'Coal'], ['iron', 'Iron ore'], ['gold', 'Gold'], ['lithium', 'Lithium'], ['other', 'Bauxite and other']];
dash.draw('days-chart', (n) => {
  const d = swData();
  if (!d) return failed(n, 'mines_cases');
  const {svg, show, hide, w} = frame(n), run = swPick.run.value, kind = new Map(d.mines.map((m) => [m.site_id, m]));
  const rows = dash.data('mines_cases').data.filter((r) => r.run === run && r.open).map((r) => ({...r, m: kind.get(r.site_id)}));
  const row = 48, h = MINERALS.length * row + 40, left = widest(svg, MINERALS.map((p) => p[1])) + 14, zero = 92, x = d3.scaleLinear([0, 100], [left + zero, w - 14]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Most days of lost output each large mine could bear, by mineral. The table on the next tab lists every mine.');
  for (const t of [0, 20, 40, 60, 80, 100]) {
    svg.append('line').attr('class', 'grid').attr('x1', x(t)).attr('x2', x(t)).attr('y1', 4).attr('y2', h - 34);
    svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 18).attr('text-anchor', 'middle').text(t);
  }
  svg.append('text').attr('class', 'm').attr('x', x(50)).attr('y', h - 2).attr('text-anchor', 'middle').text('Days of whole-mine output');
  svg.append('line').attr('class', 'ref').attr('x1', x(rows[0].days)).attr('x2', x(rows[0].days)).attr('y1', 0).attr('y2', h - 34);
  MINERALS.forEach(([k, t], i) => {
    const y = i * row + row / 2 + 4, of = rows.filter((r) => (k === 'other' ? ['other', 'bauxite'].includes(r.m.mineral) : r.m.mineral === k)), can = of.filter((r) => r.bear_days > 0.05).sort((a, b) => a.bear_days - b.bear_days), put = [];
    svg.append('text').attr('x', left - 10).attr('y', y + 4).attr('text-anchor', 'end').text(t);
    svg.append('text').attr('class', 'm').attr('x', left).attr('y', y + 4).text(`None: ${of.length - can.length} of ${of.length}`);
    for (const r of can) {
      const cx = x(Math.min(100, r.bear_days));
      const dy = [0, -9, 9, -18, 18].find((o) => put.every((q) => Math.hypot(q[0] - cx, q[1] - o) > 9)) ?? 0;
      put.push([cx, dy]);
      const on = r.site_id === d.m.site_id;
      svg.append('circle').attr('cx', cx).attr('cy', y + dy).attr('r', on ? 6 : 4.5).style('fill', on ? 'var(--color-fg)' : dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 1)
        .on('pointermove', (e) => show(e, r.m.facility, `Could bear ${F.int(r.bear_days)} days, in ${r.bear_year}`, `A day is worth $${F.d1(r.day_m)} million`)).on('pointerleave', hide);
    }
  });
  n.append(legend([['A large mine', dash.colors[0]], [d.m.facility, 'var(--color-fg)']]));
});
dash.draw('days-rows', (n) => {
  if (!ok('mines_years')) { n.replaceChildren(); return; }
  const at = new Map(dash.data('mines_years').data.map((r) => [`${r.run},${r.year}`, r.share])), z = d3.format('.0%');
  n.replaceChildren(...[['5', 'short', 'short_cap'], ['20, as used', 'current', 'tax_cap'], ['60', 'long', 'long_cap']].map(([t, a, b]) => el('tr', {'data-key': `${a},2050`}, td(t), ...[[a, 2040], [a, 2050], [b, 2040], [b, 2050]].map(([r, y]) => td(z(at.get(`${r},${y}`)), 'n')))));
});

// ---------- all large mines ----------
const CASES = {...RUNS, fast: 'Four-year ramp-up', fast_cap: 'Cap and four-year ramp-up', no_hybrid: 'No hybrids or swap', short: 'Five days lost', short_cap: 'Cap and five days lost', long: 'Sixty days lost', long_cap: 'Cap and sixty days lost', no_plan: 'Without the Fortescue plan'};
const REGIONS = {bowen_basin: 'East coast grid', pilbara: 'Pilbara', goldfields: 'Off the grid', swis: 'South west WA grid'};
const casePick = document.querySelector('#mine-run'), regionPick = document.querySelector('#mine-region');
casePick?.addEventListener('change', () => dash.draw('mine-chart'));
regionPick?.addEventListener('change', () => dash.draw('mine-rows'));
dash.draw('mine-chart', (n) => {
  if (!ok('mines_years')) return failed(n, 'mines_years');
  const {svg, show, hide, w} = frame(n), h = 320, run = casePick.value, all = d3.group(dash.data('mines_years').data, (r) => r.run);
  const keys = [...new Set(['current', 'tax_cap', 'fast_cap', run])], band = all.get(run);
  const paint = {current: 'var(--cds-text-secondary)', tax_cap: dash.colors[0], fast_cap: dash.colors[1]}, ink = (k) => paint[k] ?? dash.colors[2];
  const names = w >= 620, right = names ? widest(svg, keys.map((k) => CASES[k])) + 16 : 12;
  const x = d3.scaleLinear([2026, 2050], [44, w - right]), y = d3.scaleLinear([0, 1], [h - 28, 10]), z = d3.format('.0%');
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Battery share of haulage at large open-cut mines from 2026 to 2050, by case');
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    svg.append('line').attr('class', 'grid').attr('x1', 44).attr('x2', w - right).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(z(t));
  }
  for (const t of [2030, 2035, 2040, 2045, 2050]) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 8).attr('text-anchor', 'middle').text(t);
  svg.append('path').attr('d', d3.area((d) => x(d.year), (d) => y(d.p10), (d) => y(d.p90))(band)).style('fill', ink(run)).style('opacity', 0.16);
  for (const k of keys) svg.append('path').attr('d', d3.line((d) => x(d.year), (d) => y(d.share))(all.get(k))).style('fill', 'none').style('stroke', ink(k)).style('stroke-width', k === run ? 3 : 2);
  if (names) {
    let prev = -99;
    for (const k of [...keys].sort((a, b) => all.get(b).at(-1).share - all.get(a).at(-1).share)) {
      prev = Math.max(prev + 16, y(all.get(k).at(-1).share) + 4);
      svg.append('text').attr('x', w - right + 8).attr('y', prev).style('font-weight', k === run ? 'var(--cds-font-weight-medium)' : null).text(CASES[k]);
    }
  } else n.append(legend(keys.map((k) => [CASES[k], ink(k)])));
  const rule = svg.append('line').attr('y1', 10).attr('y2', h - 28).style('stroke', 'var(--cds-text-secondary)').style('visibility', 'hidden');
  svg.append('rect').attr('width', w - right + 6).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const yr = Math.max(2026, Math.min(2050, Math.round(x.invert(d3.pointer(e)[0])))), b = band.find((r) => r.year === yr);
    rule.attr('x1', x(yr)).attr('x2', x(yr)).style('visibility', 'visible');
    show(e, String(yr), ...keys.map((k) => `${CASES[k]}: ${z(all.get(k).find((r) => r.year === yr).share)}`), `Likely range for the chosen case: ${z(b.p10)} to ${z(b.p90)}`);
  }).on('pointerleave', () => { hide(); rule.style('visibility', 'hidden'); });
});
dash.draw('refine-chart', (n) => {
  if (!ok('mines_refine')) return failed(n, 'mines_refine');
  const {svg, show, hide, w} = frame(n), row = 40, rows = [...dash.data('mines_refine').data].sort((a, b) => Math.max(b.site, b.share) - Math.max(a.site, a.share)).slice(0, 11);
  const left = Math.min(w * 0.46, widest(svg, rows.map((r) => r.input)) + 14), h = rows.length * row + 24, x = d3.scaleLinear([0, d3.max(rows, (r) => Math.max(r.site, r.share))], [left, w - 48]), z = d3.format('.0%');
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Share of the uncertainty in the 2040 result that each input causes, for one mine and for the nation');
  const g = svg.selectAll('g.r').data(rows).join('g').attr('transform', (d, i) => `translate(0,${i * row})`);
  g.append('text').attr('x', left - 10).attr('y', 22).attr('text-anchor', 'end').text((d) => d.input)
    .each(function (d) { let s = d.input; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
  [['site', 0], ['share', 1]].forEach(([k, i]) => {
    g.append('rect').attr('x', left).attr('y', 5 + i * 14).attr('height', 12).attr('rx', 2).attr('width', (d) => Math.max(1, x(d[k]) - left)).style('fill', dash.colors[i]);
    g.append('text').attr('class', 'm').attr('x', (d) => Math.max(left + 1, x(d[k])) + 5).attr('y', 15 + i * 14).text((d) => (d[k] < 0.005 ? '<1%' : z(d[k])));
  });
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent').on('pointermove', (e, d) => show(e, d.input, `One mine: ${F.pct(d.site)} of the uncertainty`, `All mines: ${F.pct(d.share)}`, d.kind === 'now' ? 'Can be found out now' : 'Only time will tell')).on('pointerleave', hide);
  n.append(legend([['A single mine, on average', dash.colors[0]], ['All large mines together', dash.colors[1]]]));
});
dash.draw('refine-rows', (n) => {
  const rows = ok('mines_refine') ? [...dash.data('mines_refine').data].filter((r) => r.kind === 'now').sort((a, b) => b.site + b.share - a.site - a.share) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': enc(r.input)}, td(r.get), td(r.where), td(F.pct(r.site), 'n'), td(F.pct(r.share), 'n'))));
});
dash.draw('mine-rows', (n) => {
  const z = (v) => (v === null ? DASH : d3.format('.0%')(v)), days = (v) => (v === null ? DASH : v < 0.05 ? 'None' : F.int(v));
  const rows = ok('mines_sites') ? dash.data('mines_sites').data.filter((r) => !regionPick.value || r.region === regionPick.value) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': r.site_id}, td(r.facility), td(r.owners), td(REGIONS[r.region]), td(F.int(r.trucks), 'n'), td(r.last_year > 2055 ? 'After 2055' : String(r.last_year), 'n'), td(z(r.open_2040), 'n'), td(F.d1(r.day_m), 'n'), td(F.int(r.lost_m), 'n'), td(days(r.bear_current), 'n'), td(days(r.bear_tax_cap), 'n'),
    td(z(r.share_current_2040), 'n'), td(z(r.share_tax_cap_2040), 'n'), td(z(r.hybrid_2040), 'n'), td(z(r.share_current_2050), 'n'), td(z(r.share_tax_cap_2050), 'n'), td(r.learn_first))));
});

// ---------- paths to 2050 ----------
const PLANS = {current: 'Current settings', tax_cap: 'Fuel tax credit cap', carbon: '$88 carbon price', voucher: 'Electric truck vouchers', clean_fuel: '10% renewable diesel mandate', network: 'SERVO highway program', all: 'All five together', net_zero: 'Net zero package'};
const planPick = document.querySelector('#path-run');
planPick?.addEventListener('change', () => { dash.draw('path-chart'); dash.draw('left-chart'); dash.draw('mix-chart'); });
dash.draw('path-chart', (n) => {
  if (!ok('paths_total')) return failed(n, 'paths_total');
  const {svg, show, hide, w} = frame(n), h = 320, run = planPick.value, all = d3.group(dash.data('paths_total').data, (r) => r.run);
  const keys = [...new Set(['current', 'all', run])], band = all.get(run);
  const ink = (k) => ({current: 'var(--cds-text-secondary)', all: dash.colors[0]}[k] ?? dash.colors[1]);
  const names = w >= 620, right = names ? widest(svg, keys.map((k) => PLANS[k])) + 16 : 12;
  const x = d3.scaleLinear([2026, 2050], [44, w - right]), y = d3.scaleLinear([0, 80], [h - 28, 10]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Vehicle emissions from 2026 to 2050 by policy');
  for (const t of [0, 20, 40, 60, 80]) {
    svg.append('line').attr('class', 'grid').attr('x1', 44).attr('x2', w - right).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(t);
  }
  for (const t of [2030, 2035, 2040, 2045, 2050]) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 8).attr('text-anchor', 'middle').text(t);
  svg.append('path').attr('d', d3.area((d) => x(d.year), (d) => y(d.low), (d) => y(d.high))(band)).style('fill', ink(run)).style('opacity', 0.16);
  for (const k of keys) svg.append('path').attr('d', d3.line((d) => x(d.year), (d) => y(d.mt))(all.get(k))).style('fill', 'none').style('stroke', ink(k)).style('stroke-width', k === run ? 3 : 2);
  if (names) {
    let prev = -99;
    for (const k of [...keys].sort((a, b) => all.get(b).at(-1).mt - all.get(a).at(-1).mt)) {
      prev = Math.max(prev + 16, y(all.get(k).at(-1).mt) + 4);
      svg.append('text').attr('x', w - right + 8).attr('y', prev).style('font-weight', k === run ? 'var(--cds-font-weight-medium)' : null).text(PLANS[k]);
    }
  } else n.append(legend(keys.map((k) => [PLANS[k], ink(k)])));
  const rule = svg.append('line').attr('y1', 10).attr('y2', h - 28).style('stroke', 'var(--cds-text-secondary)').style('visibility', 'hidden');
  svg.append('rect').attr('width', w - right + 6).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const yr = Math.max(2026, Math.min(2050, Math.round(x.invert(d3.pointer(e)[0])))), b = band.find((r) => r.year === yr);
    rule.attr('x1', x(yr)).attr('x2', x(yr)).style('visibility', 'visible');
    show(e, String(yr), ...keys.map((k) => `${PLANS[k]}: ${F.d1(all.get(k).find((r) => r.year === yr).mt)} Mt`), `Likely range for the chosen policy: ${F.int(b.low)} to ${F.int(b.high)} Mt`);
  }).on('pointerleave', () => { hide(); rule.style('visibility', 'hidden'); });
});
dash.draw('left-chart', (n) => {
  if (!ok('paths_groups')) return failed(n, 'paths_groups');
  const {svg, show, hide, w} = frame(n), row = 34, all = dash.data('paths_groups').data.filter((r) => r.run === planPick.value), at = d3.group(all, (r) => r.move);
  const rows = [...at.values()].map((g) => ({name: g[0].name, now: g.find((r) => r.year === 2026).mt, then: g.find((r) => r.year === 2050).mt, mid: g.find((r) => r.year === 2040).mt, share: g.find((r) => r.year === 2050)})).sort((a, b) => b.then - a.then).slice(0, 16);
  const left = Math.min(w * 0.46, widest(svg, rows.map((r) => r.name)) + 14), h = rows.length * row + 10, x = d3.scaleLinear([0, d3.max(rows, (r) => Math.max(r.now, r.then))], [left, w - 44]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Emissions by kind of work in 2026 and 2050');
  const g = svg.selectAll('g.r').data(rows).join('g').attr('transform', (d, i) => `translate(0,${i * row})`);
  g.append('text').attr('x', left - 10).attr('y', 20).attr('text-anchor', 'end').text((d) => d.name)
    .each(function (d) { let s = d.name; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
  [['now', 0], ['then', 1]].forEach(([k, i]) => {
    g.append('rect').attr('x', left).attr('y', 3 + i * 13).attr('height', 11).attr('rx', 2).attr('width', (d) => Math.max(1, x(d[k]) - left)).style('fill', i ? dash.colors[0] : 'var(--cds-chart-muted)');
    g.append('text').attr('class', 'm').attr('x', (d) => Math.max(left + 1, x(d[k])) + 5).attr('y', 12 + i * 13).text((d) => F.d1(d[k]));
  });
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent').on('pointermove', (e, d) => show(e, d.name, `2026: ${F.d1(d.now)} Mt`, `2040: ${F.d1(d.mid)} Mt`, `2050: ${F.d1(d.then)} Mt`, ...(d.share.battery === null ? [] : [`On batteries in 2050: ${F.pct(d.share.battery + d.share.swap)}`, `Hybrids in 2050: ${F.pct(d.share.hybrid)}`]))).on('pointerleave', hide);
  n.append(legend([['2026', 'var(--cds-chart-muted)'], ['2050', dash.colors[0]]]));
});
dash.draw('score-rows', (n) => {
  const m = (v, f = '.1f') => (v === null || v === undefined ? DASH : d3.format(f)(Math.abs(v) < 0.05 ? 0 : v).replace('\u2212', '-'));
  const rows = ok('paths_policy') ? dash.data('paths_policy').data.filter((r) => r.run !== 'current').sort((a, b) => b.cut_mt - a.cut_mt) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': r.run}, td(PLANS[r.run]), td(F.int(r.cut_mt), 'n'), td(F.d1(r.cut_2040_mt), 'n'), td(m(r.public_bn), 'n'), td(m(r.fuel_bn), 'n'),
    td(['voucher', 'network'].includes(r.run) ? m(r.public_per_t, ',.0f') : DASH, 'n'), td(['clean_fuel'].includes(r.run) ? m(r.fuel_per_t, ',.0f') : DASH, 'n'))));
});
const MIX = [['battery', 'Fixed charging', 0], ['swap', 'Battery swap', 2], ['hybrid', 'Plug-in hybrid', 3], ['hydrogen', 'Hydrogen', 1], ['diesel', 'Diesel', null]];
const mixInk = (i) => (i === null ? 'var(--cds-chart-muted)' : dash.colors[i]);
const mixYear = document.querySelector('#mix-year');
mixYear?.addEventListener('change', () => dash.draw('mix-chart'));
dash.draw('mix-chart', (n) => {
  if (!ok('paths_groups')) return failed(n, 'paths_groups');
  const {svg, show, hide, w} = frame(n), row = 28, z = d3.format('.0%');
  const rows = dash.data('paths_groups').data.filter((r) => r.run === planPick.value && r.year === +mixYear.value && r.battery !== null)
    .map((r) => ({...r, diesel: Math.max(0, 1 - r.battery - r.swap - r.hybrid - r.hydrogen)})).sort((a, b) => a.diesel - b.diesel);
  const left = Math.min(w * 0.46, widest(svg, rows.map((r) => r.name)) + 14), h = rows.length * row + 6, x = d3.scaleLinear([0, 1], [left, w - 10]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `What each kind of work runs on in ${mixYear.value}`);
  const g = svg.selectAll('g.r').data(rows).join('g').attr('transform', (d, i) => `translate(0,${i * row})`);
  g.append('text').attr('x', left - 10).attr('y', 18).attr('text-anchor', 'end').text((d) => d.name)
    .each(function (d) { let t = d.name; while (this.getComputedTextLength() > left - 12 && t.length > 4) { t = t.slice(0, -2); this.textContent = `${t}\u2026`; } });
  g.each(function (d) {
    let at = 0;
    for (const [k, , c] of MIX) {
      const v = d[k], a = x(at), b = x(at + v);
      if (b - a > 2.5) d3.select(this).append('rect').attr('x', a).attr('y', 5).attr('height', 18).attr('width', b - a - 2).attr('rx', 2).style('fill', mixInk(c));
      at += v;
    }
  });
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent').on('pointermove', (e, d) => show(e, `${d.name}, ${d.year}`, ...MIX.map(([k, t]) => `${t}: ${z(d[k])}`))).on('pointerleave', hide);
  n.append(legend(MIX.map(([, t, c]) => [t, mixInk(c)])));
});
dash.draw('coal-rows', (n) => {
  const z = (v) => d3.format('.0%')(v), rows = ok('coal_mines') ? dash.data('coal_mines').data : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': r.site_id}, td(r.facility), td(r.kind === 'thermal' ? 'Thermal' : 'Metallurgical'), td(F.int(r.diesel_ml), 'n'), td(r.last_year ? (r.last_year > 2055 ? 'After 2055' : String(r.last_year)) : DASH, 'n'),
    td(z(r.open_2030), 'n'), td(z(r.open_2035), 'n'), td(z(r.open_2040), 'n'), td(z(r.open_2050), 'n'))));
});
dash.draw('test-rows', (n) => {
  const m = (v) => (Math.abs(v) < 0.05 ? '0.0' : d3.format('+.1f')(v)), rows = ok('paths_tests') ? [...dash.data('paths_tests').data].sort((a, b) => b.change_total - a.change_total) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': r.run}, td(r.name), td(m(r.change_2035), 'n'), td(m(r.change_2050), 'n'), td(m(r.change_total), 'n'))));
});
dash.draw('group-rows', (n) => {
  const when = (y) => (y === 2026 ? 'Now' : y > 2050 ? 'After 2050' : String(y));
  const gap = (v) => (v === null || v === undefined ? DASH : Math.abs(v) < 0.005 ? 'Equal' : d3.format('+.0%')(v)), z = (v) => (v < 0.005 ? '<1%' : d3.format('.0%')(v));
  const rows = ok('paths_costs') ? [...dash.data('paths_costs').data].sort((a, b) => a.battery_2035 - b.battery_2035) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': `${r.move},${r.band}`}, td(r.name), td(r.cheapest), ...['battery_2035', 'swap_2035', 'hybrid_2035', 'hydrogen_2035', 'battery_2045'].map((k) => td(gap(r[k]), 'n')),
    td(when(r.cheaper_from ?? 9999), 'n'), td(z(r.lost_share), 'n'))));
});
dash.draw('site-path', (n) => {
  if (!ok('site_paths', 'sites')) return failed(n, 'site_paths');
  const r = dash.data('site_paths').data.find((q) => q.site_id === P().site);
  if (!r) { n.replaceChildren(el('p', {class: 'ot-muted ot-small', text: 'No yearly path here. Paths cover named sites with a diesel estimate. Store trucks are in the national figures.'})); return; }
  n.replaceChildren();
  const {svg, show, hide, w} = frame(n), h = 170, years = [2026, 2030, 2035, 2040, 2045, 2050], top = Math.max(r.c2026, ...years.map((y) => r[`c${y}`] ?? 0)), k = top >= 5000 ? 1000 : 1;
  const x = d3.scaleLinear([2026, 2050], [48, w - 14]), y = d3.scaleLinear([0, top / k], [h - 26, 10]).nice(3), f = k === 1000 ? F.int : F.int;
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Vehicle emissions at this site to 2050');
  for (const t of y.ticks(3)) {
    svg.append('line').attr('class', 'grid').attr('x1', 48).attr('x2', w - 14).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 42).attr('y', y(t) + 4).attr('text-anchor', 'end').text(f(t));
  }
  for (const t of years.filter((q) => q !== 2035 && q !== 2045)) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 6).attr('text-anchor', 'middle').text(t);
  for (const [p, c] of [['c', 'var(--cds-text-secondary)'], ['a', dash.colors[0]]]) {
    svg.append('path').attr('d', d3.line((q) => x(q), (q) => y((r[`${p}${q}`] ?? 0) / k))(years)).style('fill', 'none').style('stroke', c).style('stroke-width', 2.5);
    svg.selectAll(`circle.${p}`).data(years).join('circle').attr('cx', (q) => x(q)).attr('cy', (q) => y((r[`${p}${q}`] ?? 0) / k)).attr('r', 4).style('fill', c)
      .on('pointermove', (e, q) => show(e, String(q), `Current settings: ${F.int(r[`c${q}`])} t`, `All five policies: ${F.int(r[`a${q}`])} t`)).on('pointerleave', hide);
  }
  n.append(legend([['Current settings', 'var(--cds-text-secondary)'], ['All five policies', dash.colors[0]]]));
  n.append(el('p', {class: 'ot-muted ot-small', text: `${k === 1000 ? 'Thousand tonnes' : 'Tonnes'} of CO2-e a year.${(r.o2050 ?? 1) < 0.995 ? ` The line allows for closure: the chance the site is still open is ${d3.format('.0%')(r.o2035)} in 2035 and ${d3.format('.0%')(r.o2050)} in 2050.` : ''}${r.lost_m ? ` Converting this mine would cost about $${F.int(r.lost_m)} million in lost output. With the fuel tax credit cap it could ${r.bear_tax_cap > 0.05 ? `lose up to ${F.int(r.bear_tax_cap)} days of output and still gain` : 'not gain, even with no output lost'}.` : ''} Charging would need about ${F.d1(r.g2040 ?? 0)} GWh in 2040 and ${F.d1(r.g2050 ?? 0)} GWh in 2050. Low confidence for any single site.`}));
});

dash.draw('road-chart', (n) => {
  if (!ok('road')) return failed(n, 'road');
  const rows = dash.data('road').data, {svg, show, hide, w} = frame(n), h = 260;
  const lines = d3.groups(rows, (r) => r.name).map(([name, v]) => ({name, v: [...v].sort((a, b) => a.year - b.year)})).sort((a, b) => b.v.at(-1).index - a.v.at(-1).index);
  const right = widest(svg, lines.map((l) => `${l.name} +00%`)) + 14, years = [...new Set(rows.map((r) => r.year))].sort();
  const x = d3.scaleLinear(d3.extent(years), [40, w - right]), y = d3.scaleLinear([1, 1.6], [h - 26, 12]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Growth in road vehicles since 2026 by type');
  for (const t of [1, 1.2, 1.4, 1.6]) {
    svg.append('line').attr('class', 'grid').attr('x1', 40).attr('x2', w - right).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 34).attr('y', y(t) + 4).attr('text-anchor', 'end').text(t === 1 ? '0%' : `+${d3.format('.0%')(t - 1)}`);
  }
  for (const t of (w < 520 ? [2026, 2051] : years)) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 6).attr('text-anchor', 'middle').text(t);
  const truck = (s) => /truck/i.test(s);
  const g = svg.selectAll('g.l').data(lines).join('g');
  g.append('path').attr('d', (l) => d3.line((d) => x(d.year), (d) => y(d.index))(l.v)).style('fill', 'none').style('stroke-width', 2)
    .style('stroke', (l) => (truck(l.name) ? dash.colors[0] : 'var(--cds-chart-muted)'));
  let prev = -99;
  g.each(function (l) { const p = Math.max(prev + 15, y(l.v.at(-1).index) + 4); prev = p;
    d3.select(this).append('text').attr('x', w - right + 8).attr('y', p).text(`${l.name} +${d3.format('.0%')(l.v.at(-1).index - 1)}`); });
  svg.append('rect').attr('width', w - right).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const yr = d3.least(years, (t) => Math.abs(x(t) - d3.pointer(e)[0]));
    show(e, String(yr), ...lines.map((l) => { const r = l.v.find((d) => d.year === yr); return `${l.name}: ${F.int(r.vehicles)} (+${d3.format('.0%')(r.index - 1)})`; }));
  }).on('pointerleave', hide);
});

dash.draw('balance', (n) => {
  if (!ok('balance')) return failed(n, 'balance');
  const rows = dash.data('balance').data, {svg, show, hide, w} = frame(n), total = d3.sum(rows, (r) => r.ml);
  const left = Math.min(w * 0.42, widest(svg, rows.map((r) => r.part)) + 12), row = 30, h = rows.length * row + 6;
  const x = d3.scaleLinear([0, d3.max(rows, (r) => r.ml)], [left, w - 130]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'National diesel by part, in megalitres');
  const g = svg.selectAll('g').data(rows).join('g').attr('transform', (d, i) => `translate(0,${i * row})`);
  g.append('text').attr('x', left - 10).attr('y', 19).attr('text-anchor', 'end').text((d) => d.part);
  g.append('rect').attr('x', left).attr('y', 6).attr('height', 18).attr('rx', 3).attr('width', (d) => Math.max(1, x(d.ml) - left))
    .style('fill', (d) => (d.part === 'Not explained' ? 'var(--cds-chart-muted)' : dash.colors[0])).style('opacity', (d) => (d.part === 'Off-road elsewhere' ? 0.32 : 1));
  g.append('text').attr('x', (d) => x(d.ml) + 8).attr('y', 19).text((d) => `${F.int(d.ml)} ML`);
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent')
    .on('pointermove', (e, d) => show(e, `${F.int(d.ml)} ML`, d.part, `${F.pct(d.ml / total)} of the national total`, d.basis)).on('pointerleave', hide);
});

dash.draw('ratios', (n) => {
  if (!ok('checks')) return failed(n, 'checks');
  const rows = dash.data('checks').data, {svg, show, hide, w} = frame(n);
  const names = rows.map((r) => r.item), left = Math.min(w * 0.46, widest(svg, names) + 14), row = 22, gap = 28;
  let y = 24; const at = [], heads = []; let last = null;
  for (const r of rows) { if (r.group !== last) { heads.push([r.group, y]); y += gap; last = r.group; } at.push(y); y += row; if (r !== rows.at(-1) && rows[rows.indexOf(r) + 1].group !== r.group) y += 8; }
  const h = y + 8, x = d3.scaleLinear([0.5, 1.3], [left + 6, w - 16]).clamp(true);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Model as a share of each comparison figure');
  for (const t of (w < 520 ? [0.6, 1] : [0.6, 0.8, 1, 1.2])) {
    svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', 12).attr('text-anchor', t === 1.2 ? 'end' : 'middle').text(d3.format('.0%')(t));
    svg.append('line').attr('class', t === 1 ? 'ref' : 'grid').attr('x1', x(t)).attr('x2', x(t)).attr('y1', 18).attr('y2', h);
  }
  svg.selectAll('text.head').data(heads).join('text').attr('x', 0).attr('y', (d) => d[1] + 18).style('font-weight', 'var(--cds-font-weight-medium)').text((d) => d[0]);
  const g = svg.selectAll('g.r').data(rows).join('g').attr('class', 'r').attr('transform', (d, i) => `translate(0,${at[i]})`);
  g.append('text').attr('class', 'm').attr('x', left - 8).attr('y', 15).attr('text-anchor', 'end').text((d) => d.item)
    .each(function (d) { let s = d.item; while (this.getComputedTextLength() > left - 10 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
  g.append('line').attr('x1', x(1)).attr('x2', (d) => x(d.ratio)).attr('y1', 11).attr('y2', 11).style('stroke', 'var(--cds-chart-axis)').style('stroke-width', 2);
  g.append('circle').attr('cx', (d) => x(d.ratio)).attr('cy', 11).attr('r', 5)
    .style('fill', (d) => (d.test === 'Independent' ? dash.colors[0] : d.test === 'Different basis' ? 'var(--cds-chart-muted)' : 'var(--color-panel)'))
    .style('stroke', (d) => (d.test === 'Different basis' ? 'var(--cds-chart-muted)' : dash.colors[0])).style('stroke-width', 2);
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent')
    .on('pointermove', (e, d) => show(e, `${F.pct(d.ratio)} of the comparison`, `${d.item}: ${F.int(d.model)} against ${F.int(d.comparison)} ${d.unit}`, d.source, /^http/.test(d.note) ? null : d.note)).on('pointerleave', hide);
});

dash.draw('ceiling', (n) => {
  if (!ok('ceiling')) return failed(n, 'ceiling');
  const rows = dash.data('ceiling').data.filter((r) => r.over), {svg, show, hide, w} = frame(n);
  const parts = (r) => [r.onsite_t / r.covered_t, r.kiln_t / r.covered_t];
  const left = Math.min(w * 0.44, widest(svg, rows.map((r) => r.facility)) + 12), row = 26, h = 24 + rows.length * row;
  const x = d3.scaleLinear([0, 2.2], [left, w - 104]).clamp(true);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Sites where vehicles and heat together exceed reported emissions');
  const g = svg.selectAll('g').data(rows).join('g').attr('transform', (d, i) => `translate(0,${24 + i * row})`);
  g.append('text').attr('x', left - 10).attr('y', 17).attr('text-anchor', 'end').text((d) => d.facility)
    .each(function (d) { let s = d.facility; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
  g.append('rect').attr('x', left).attr('y', 5).attr('height', 16).attr('width', (d) => x(parts(d)[0]) - left).style('fill', dash.colors[0]);
  g.append('rect').attr('x', (d) => x(parts(d)[0]) + (parts(d)[0] > 0.01 ? 2 : 0)).attr('y', 5).attr('height', 16).attr('rx', 2)
    .attr('width', (d) => Math.max(1, x(d.used) - x(parts(d)[0]) - 2)).style('fill', dash.colors[0]).style('opacity', 0.32);
  g.append('text').attr('x', (d) => x(d.used) + 6).attr('y', 17).text((d) => F.pct(d.used) + (d.used > 2.2 ? ', cut short' : ''));
  svg.append('line').attr('class', 'ref').attr('x1', x(1)).attr('x2', x(1)).attr('y1', 18).attr('y2', h);
  svg.append('text').attr('class', 'm').attr('x', x(1)).attr('y', 12).attr('text-anchor', 'middle').text('Reported emissions, 100%');
  g.append('rect').attr('width', w).attr('height', row).style('fill', 'transparent').style('cursor', 'pointer').on('click', (e, d) => pick(d.site_id, true))
    .on('pointermove', (e, d) => show(e, `${F.pct(d.used)} of reported emissions`, d.facility, `Vehicles ${F.int(d.onsite_t)} t, heat ${F.int(d.kiln_t)} t`, `Reported ${F.int(d.covered_t)} t. Main fuel: ${d.main_fuel}`)).on('pointerleave', hide);
});

dash.draw('curve', (n) => {
  if (!ok('concentration')) return failed(n, 'sites');
  const rows = dash.data('concentration').data, {svg, show, hide, w} = frame(n), h = 220;
  const x = d3.scaleLinear([0, rows.length], [40, w - 12]), y = d3.scaleLinear([0, 1], [h - 34, 10]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', 'Running share of off-road diesel as sites are added, largest first');
  for (const t of [0, 0.5, 1]) {
    svg.append('line').attr('class', 'grid').attr('x1', 40).attr('x2', w - 12).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 34).attr('y', y(t) + 4).attr('text-anchor', 'end').text(d3.format('.0%')(t));
  }
  for (const t of x.ticks(3)) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 18).attr('text-anchor', 'middle').text(F.int(t));
  svg.append('text').attr('class', 'm').attr('x', w - 12).attr('y', h - 2).attr('text-anchor', 'end').text('Number of sites, largest first');
  svg.append('path').attr('d', d3.line((d) => x(d.sites), (d) => y(d.share))([{sites: 0, share: 0}, ...rows])).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 2);
  const dot = svg.append('circle').attr('r', 5).style('fill', dash.colors[0]).style('stroke', 'var(--color-panel)').style('stroke-width', 2);
  const put = (r) => dot.attr('cx', x(r.sites)).attr('cy', y(r.share));
  const half = rows.find((r) => r.share >= 0.5); if (half) put(half);
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const i = Math.max(0, Math.min(rows.length - 1, Math.round(x.invert(d3.pointer(e)[0])) - 1)), r = rows[i];
    put(r); show(e, `${F.pct(r.share)} of diesel`, `Largest ${plural(r.sites, 'site')}`);
  }).on('pointerleave', () => { hide(); if (half) put(half); });
});

// ---------- reaching net zero ----------
// Rows of a running total. Each row is {name, from, to, total, note}.
const steps = (n, rows, label) => {
  const {svg, show, hide, w} = frame(n), row = 36, h = rows.length * row + 6, f = (v) => (Math.abs(v) < 0.05 ? '0.0' : `${v < 0 ? '\u2212' : '+'}${F.d1(Math.abs(v))}`);
  const left = Math.min(w * 0.5, widest(svg, rows.map((r) => r.name)) + 14), x = d3.scaleLinear([0, d3.max(rows, (r) => Math.max(r.from, r.to))], [left, w - 52]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `${label}: ${rows.map((r) => `${r.name} ${r.total ? F.d1(r.to) : f(r.to - r.from)}`).join(', ')}`);
  svg.append('line').attr('x1', left).attr('x2', left).attr('y1', 0).attr('y2', h).style('stroke', 'var(--cds-chart-axis)');
  rows.forEach((r, i) => {
    const y = i * row + 4, a = x(Math.min(r.from, r.to)), b = x(Math.max(r.from, r.to)), up = r.to > r.from;
    svg.append('text').attr('x', left - 10).attr('y', y + 18).attr('text-anchor', 'end').style('font-weight', r.total ? 'var(--cds-font-weight-medium)' : null).text(r.name)
      .each(function () { let s = r.name; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
    svg.append('rect').attr('x', a).attr('width', Math.max(1.5, b - a)).attr('y', y + 3).attr('height', 22).attr('rx', 3).style('fill', r.total ? 'var(--cds-chart-muted)' : up ? dash.colors[1] : dash.colors[0]);
    svg.append('text').attr('x', b + 6).attr('y', y + 18).style('font-weight', r.total ? 'var(--cds-font-weight-medium)' : null).text(r.total ? F.d1(r.to) : f(r.to - r.from));
    svg.append('rect').attr('width', w).attr('height', row).attr('y', y - 2).style('fill', 'transparent').on('pointermove', (e) => show(e, r.name, r.total ? `${F.d1(r.to)} Mt` : `${f(r.to - r.from)} Mt, to ${F.d1(r.to)} Mt`, ...(r.note ? [r.note] : []))).on('pointerleave', hide);
  });
  if (rows.some((r) => !r.total)) n.append(legend([['Cuts emissions', dash.colors[0]], ...(rows.some((r) => !r.total && r.to > r.from) ? [['Adds emissions', dash.colors[1]]] : [])]));
};
dash.draw('nz-change', (n) => {
  if (!ok('nz_change')) return failed(n, 'nz_change');
  let at = 0;
  steps(n, dash.data('nz_change').data.map((r) => { const from = r.kind === 'total' ? 0 : at; at = r.kind === 'total' ? r.mt : at + r.mt; return {name: r.part, from, to: at, total: r.kind === 'total'}; }), 'Change in emissions from 2026 to 2050');
});
dash.draw('nz-fixes', (n) => {
  if (!ok('nz_fixes')) return failed(n, 'nz_fixes');
  const d = dash.data('nz_fixes').data;
  steps(n, [...d.map((r, i) => ({name: r.part, from: i ? d[i - 1].mt : 0, to: r.mt, total: !i})), {name: 'Now', from: 0, to: d.at(-1).mt, total: true}], 'Emissions in 2050 as inputs were corrected');
});
dash.draw('nz-steps', (n) => {
  if (!ok('nz_steps')) return failed(n, 'nz_steps');
  const d = dash.data('nz_steps').data;
  steps(n, [{name: 'Current settings', from: 0, to: d[0].mt_2050 + d[0].cut_2050, total: true}, ...d.map((r) => ({name: r.name, from: r.mt_2050 + r.cut_2050, to: r.mt_2050}))], 'Emissions in 2050 as each step is added');
});
const REASONS = [['long', 'Long trips with no charger on the road'], ['cost', 'Buyers still choose diesel or a hybrid'], ['unsuited', 'No battery machine can do the work yet'], ['site', 'The mine has not converted'], ['old', 'Older vehicles still in use'], ['fixed', 'Generators and pumps']];
dash.draw('nz-why', (n) => {
  if (!ok('nz_why')) return failed(n, 'nz_why');
  const {svg, show, hide, w} = frame(n), all = [...dash.data('nz_why').data].sort((a, b) => b.mt - a.mt), row = 32, ink = (i) => dash.colors[i] ?? 'var(--cds-chart-muted)';
  const rest = all.slice(12), rows = [...all.slice(0, 12), {name: 'All other work', mt: d3.sum(rest, (r) => r.mt), ...Object.fromEntries(REASONS.map(([k]) => [k, d3.sum(rest, (r) => r[k])]))}];
  const left = Math.min(w * 0.46, widest(svg, rows.map((r) => r.name)) + 14), h = rows.length * row + 6, x = d3.scaleLinear([0, d3.max(rows, (r) => r.mt)], [left, w - 40]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Emissions left in 2050 by kind of work: ${rows.map((r) => `${r.name} ${F.d1(r.mt)}`).join(', ')} Mt`);
  rows.forEach((r, i) => {
    const y = i * row + 3; let at = 0;
    svg.append('text').attr('x', left - 10).attr('y', y + 16).attr('text-anchor', 'end').text(r.name)
      .each(function () { let s = r.name; while (this.getComputedTextLength() > left - 12 && s.length > 4) { s = s.slice(0, -2); this.textContent = `${s}\u2026`; } });
    REASONS.forEach(([k], j) => {
      if (r[k] > 0.005) svg.append('rect').attr('x', x(at)).attr('y', y + 2).attr('height', 20).attr('width', Math.max(1, x(at + r[k]) - x(at) - 2)).attr('rx', 2).style('fill', ink(j));
      at += r[k];
    });
    svg.append('text').attr('class', 'm').attr('x', x(r.mt) + 6).attr('y', y + 16).text(F.d1(r.mt));
    svg.append('rect').attr('width', w).attr('height', row).attr('y', y - 1).style('fill', 'transparent').on('pointermove', (e) => show(e, `${r.name}: ${F.d1(r.mt)} Mt`, ...REASONS.filter(([k]) => r[k] > 0.05).map(([k, t]) => `${t}: ${F.d1(r[k])}`))).on('pointerleave', hide);
  });
  n.append(legend(REASONS.map(([k, t], j) => [`${t}, ${F.d1(d3.sum(all, (r) => r[k]))} Mt`, ink(j)])));
});
dash.draw('nz-fuel', (n) => {
  if (!ok('nz_years')) return failed(n, 'nz_years');
  const {svg, show, hide, w} = frame(n), h = 300, d = dash.data('nz_years').data, f = Object.fromEntries(dash.data('facts').data.map((r) => [r.key, r.value]));
  const x = d3.scaleLinear([2026, 2050], [34, w - 14]), y = d3.scaleLinear([0, 16], [h - 28, 10]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Renewable diesel needed rises to ${F.d1(d.at(-1).fuel_bl)} billion litres in 2050`);
  for (const t of [0, 4, 8, 12].slice(0, 3)) {
    svg.append('line').attr('class', 'grid').attr('x1', 34).attr('x2', w - 14).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 28).attr('y', y(t) + 4).attr('text-anchor', 'end').text(t);
  }
  svg.append('text').attr('class', 'm').attr('x', 28).attr('y', y(12) + 4).attr('text-anchor', 'end').text(12);
  for (const t of [2030, 2035, 2040, 2045, 2050]) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 8).attr('text-anchor', 'middle').text(t);
  for (const [v, t] of [[f.z_supply, 'All clean fuel open to Australia'], [f.z_ours, 'Left after aircraft and others']]) {
    svg.append('line').attr('class', 'ref').attr('x1', 34).attr('x2', w - 14).attr('y1', y(v)).attr('y2', y(v));
    svg.append('text').attr('class', 'm').attr('x', 40).attr('y', y(v) - 6).text(t);
  }
  svg.append('path').attr('d', d3.line((r) => x(r.year), (r) => y(r.fuel_bl))(d)).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 3);
  svg.append('text').attr('x', w - 14).attr('y', y(d.at(-1).fuel_bl) - 10).attr('text-anchor', 'end').style('font-weight', 'var(--cds-font-weight-medium)').text(`${F.d1(d.at(-1).fuel_bl)} needed`);
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const r = d[Math.max(0, Math.min(24, Math.round(x.invert(d3.pointer(e)[0])) - 2026))];
    show(e, String(r.year), `${F.d1(r.fuel_bl)} billion litres`, `Charging: ${F.int(r.twh)} TWh`);
  }).on('pointerleave', hide);
});

// ---------- tables ----------
const table = (name, source, make) => dash.draw(name, (n) => n.replaceChildren(...(ok(source) ? dash.data(source).data.map(make) : [])));
const td = (text, cls = '') => el('td', {class: cls, text: text ?? DASH});
table('nz-step-rows', 'nz_steps', (r) => el('tr', {'data-key': r.step}, td(r.name, 'ot-wide'), td(r.why, 'ot-wide'), td(F.int(r.cut_total), 'n'), td(`${r.cost_bn < 0 ? '-' : ''}${F.int(Math.abs(r.cost_bn))}`, 'n'), td(num(r.fuel_without, F.d1), 'n')));
table('state-rows', 'types_state', (r) => el('tr', {'data-key': r.type}, td(r.type_name), ...['WA', 'QLD', 'NSW', 'VIC', 'SA', 'NT', 'TAS'].map((s) => td(num(r[s]), 'n'))));
table('trial-rows', 'trials', (r) => el('tr', {'data-key': `${enc(r.facility)},${enc(r.type)}`}, td(r.facility), td(r.name), td(F.int(r.published), 'n'), td(F.int(r.central), 'n'), td(F.int(r.low), 'n'), td(F.int(r.high), 'n'), td(F.pct(r.ratio), 'n'), td(r.test)));
table('road-rows', 'road_wide', (r) => el('tr', {'data-key': r.type}, td(r.name), ...[2026, 2031, 2036, 2041, 2046, 2051].map((y) => td(num(r[`y${y}`]), 'n'))));
// ---------- by company ----------
const firmPick = document.querySelector('#firm-pick');
let firm = null, asset = null;
const FIRM = ['firm-kpis', 'firm-title', 'firm-rows', 'firm-chart', 'firm-plan-says', 'firm-plan-rows', 'firm-all-rows'];
const ASSET = ['firm-rows', 'firm-site', 'firm-site-says', 'firm-machine-rows'];
const redraw = (names) => [...new Set(names)].forEach((k) => dash.draw(k));
const firmTotals = () => (ok('co_totals') ? dash.data('co_totals').data : []);
const firmNow = () => firmTotals().find((r) => r.company === firm) ?? firmTotals()[0];
const firmAssets = () => (ok('co_assets') ? dash.data('co_assets').data.filter((r) => r.company === firmNow()?.company) : []);
const assetNow = () => { const a = firmAssets(); return a.find((r) => r.site_id === asset) ?? a.find((r) => r.converts) ?? a.find((r) => r.machines) ?? a[0]; };
const goFirm = (name) => { firm = name; asset = null; if (firmPick) firmPick.value = name; redraw([...FIRM, ...ASSET]); };
const count = (v) => (v === null || v === undefined ? DASH : v > 0 && v < 1 ? '<1' : F.int(v));
const sentence = (t) => (t ? t[0].toUpperCase() + t.slice(1) : '');
firmPick?.addEventListener('change', () => goFirm(firmPick.value));
dash.onData(() => {
  if (!firmPick || !ok('co_totals') || firmPick.options.length) return;
  firmPick.replaceChildren(...firmTotals().map((r) => el('option', {value: r.company, text: r.company})));
  firmPick.value = firmNow().company;
});
dash.draw('firm-kpis', (n) => {
  const r = firmNow(); if (!r) return failed(n, 'co_totals');
  const cell = (field, fmt = F.int) => el('span', {'data-source': 'co_totals', 'data-field': field, 'data-where': `company=${enc(r.company)}`, text: num(r[field], fmt)});
  const kpi = (head, value, note) => { const v = say('div', ...value); v.className = 'ot-kpi'; return el('div', {class: 'ot-card'}, el('div', {class: 'ot-muted ot-small', text: head}), v, el('div', {class: 'ot-muted ot-small', text: note})); };
  n.replaceChildren(
    kpi('Diesel now', [cell('diesel_ml'), ' ML'], `a year, at ${plural(r.sites, 'site')}`),
    kpi('Large mines to convert', [cell('converts')], 'each as a whole site'),
    kpi('Electric machines by 2035', [cell('e2035')], `and ${F.int(r.e2050)} by 2050, from ${F.int(r.machines)} machines now`),
    kpi('Extra power', [cell('mw_peak'), ' MW'], 'at the peak of each site, added up'),
    kpi('Extra cost up front', r.cost_m >= 1000 ? ['$', cell('cost_m', (v) => F.d1(v / 1000)), ' billion'] : r.cost_m > 0 ? ['$', cell('cost_m'), ' million'] : ['Not costed'], 'before savings on fuel'),
    kpi('Renewable diesel', [cell('fuel2050', (v) => (v < 10 ? F.d1(v) : F.int(v))), ' ML'], 'a year in 2050'));
});
dash.draw('firm-title', (n) => { n.textContent = firmNow() ? `${firmNow().company}, site by site` : 'Site by site'; });
dash.draw('firm-rows', (n) => {
  const on = assetNow()?.site_id;
  n.replaceChildren(...firmAssets().map((r) => {
    const own = [r.share < 1 ? `${F.pct(r.share)} share${r.others ? `, with ${r.others}` : ''}` : null, r.kind, r.state].filter(Boolean).join('. ');
    const go = () => { asset = r.site_id; redraw(ASSET); }, seen = (v) => td(r.machines ? count(v) : DASH, 'n');
    const last = say('td', r.last_year ? String(Math.round(r.last_year)) : DASH, ...(r.last_year && r.last_known ? [el('small', {text: 'sourced'})] : [])); last.className = 'n';
    const tr = el('tr', {class: 'ot-pick', tabindex: '0', 'data-key': enc(r.site_id), ...(r.site_id === on ? {'aria-current': 'true'} : {})},
      el('td', {class: 'ot-wide'}, r.asset, el('small', {text: own})), td(r.action, 'ot-wide'), td(r.by ? String(Math.round(r.by)) : DASH, 'n'), last, td(F.d1(r.diesel_ml), 'n'),
      td(count(r.machines), 'n'), seen(r.e2035), seen(r.e2050), seen(r.n2050), td(count(r.mw_peak), 'n'), td(F.d1(r.fuel2050 ?? 0), 'n'), td(count(r.cost_m), 'n'));
    tr.addEventListener('click', go); tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
    return tr;
  }));
});
dash.draw('firm-chart', (n) => {
  const r = firmNow(); if (!r) return failed(n, 'co_totals');
  const {svg, show, hide, w} = frame(n), h = 280, years = [2026, 2030, 2035, 2040, 2045, 2050];
  const line = (k) => years.map((y) => ({y, v: r[`${k}${y}`] ?? 0})), runs = [['Current settings', 'var(--cds-text-secondary)', line('c')], ['Net zero package', dash.colors[0], line('z')]];
  const x = d3.scaleLinear([2026, 2050], [52, w - 14]), y = d3.scaleLinear([0, d3.max(runs.flatMap((q) => q[2]), (d) => d.v)], [h - 28, 22]).nice(4);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `${r.company}, emissions in thousand tonnes. ${runs.map((q) => `${q[0]}: ${q[2].map((d) => `${d.y} ${F.int(d.v)}`).join(', ')}`).join('. ')}`);
  svg.append('text').attr('class', 'm').attr('x', 0).attr('y', 10).text('Thousand tonnes a year');
  for (const t of y.ticks(4)) {
    svg.append('line').attr('class', 'grid').attr('x1', 52).attr('x2', w - 14).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 46).attr('y', y(t) + 4).attr('text-anchor', 'end').text(d3.format(',')(t));
  }
  years.forEach((t) => svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 8).attr('text-anchor', t === 2050 ? 'end' : 'middle').text(t));
  for (const [, ink, d] of runs) {
    svg.append('path').attr('d', d3.line((q) => x(q.y), (q) => y(q.v))(d)).style('fill', 'none').style('stroke', ink).style('stroke-width', 2);
    svg.append('g').selectAll('circle').data(d).join('circle').attr('cx', (q) => x(q.y)).attr('cy', (q) => y(q.v)).attr('r', 4).style('fill', ink).style('stroke', 'var(--color-panel)').style('stroke-width', 2);
  }
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const t = x.invert(d3.pointer(e)[0]), i = d3.leastIndex(years, (a, b) => Math.abs(a - t) - Math.abs(b - t));
    show(e, String(years[i]), ...runs.map((q) => `${q[0]}: ${F.int(q[2][i].v)} kt`));
  }).on('pointerleave', hide);
  n.append(legend(runs.map((q) => [q[0], q[1]])));
});
dash.draw('firm-site', (n) => { n.textContent = assetNow() ? `Machines at ${assetNow().asset}` : 'Machines at the chosen site'; });
dash.draw('firm-site-says', (n) => {
  const r = assetNow(); if (!r) return;
  const shut = r.last_year ? ` The model has it closing around ${Math.round(r.last_year)}, ${r.last_known ? 'from published dates or reserves' : 'which is an estimate'}.` : '';
  const now = r.now_chance === null ? '' : ` On current settings the chance it converts by 2050 is ${d3.format('.0%')(r.now_chance)}.`;
  n.textContent = `${r.action}${r.by && r.converts ? `, with ${Math.round(r.by)} the middle year` : r.by && !r.last_year ? `. From ${Math.round(r.by)} that applies to all work a battery can do` : ''}.${shut}${now}`;
  if (maccSites().some((q) => q.site_id === r.site_id)) {
    const b = el('button', {class: 'ot-btn', type: 'button', text: 'See the cost of each option here'});
    b.addEventListener('click', () => { open('macc'); goSite(r.site_id, true); }); n.append(' ', b);
  }
});
dash.draw('firm-machine-rows', (n) => {
  const id = assetNow()?.site_id, rows = ok('co_machines') ? dash.data('co_machines').data.filter((r) => r.site_id === id) : [];
  n.replaceChildren(...rows.map((r) => el('tr', {'data-key': `${enc(r.site_id)},${enc(r.name)}`}, el('td', {}, r.name, ...(r.low !== null && r.low !== r.high ? [el('small', {text: `${F.int(r.low)} to ${F.int(r.high)}`})] : [])), td(count(r.central), 'n'),
    ...['z2030', 'z2035', 'z2040', 'z2050', 'c2050'].map((k) => td(r.central === null ? DASH : count(r[k]), 'n')))));
});
const firmPlans = () => (ok('co_plans') ? dash.data('co_plans').data.filter((r) => r.company === firmNow()?.company) : []);
dash.draw('firm-plan-says', (n) => { n.textContent = firmPlans().length ? `${plural(firmPlans().length, 'statement')} found.` : 'No public statement on diesel, trucks or power has been collected for this company. The search covered the largest users first.'; });
dash.draw('firm-plan-rows', (n) => n.replaceChildren(...firmPlans().map((r) => el('tr', {}, td(sentence(r.topic)), td(r.asset), td(r.what, 'ot-wide'), td(r.amount ?? ''), td(r.year ?? ''), td(sentence(r.status)),
  el('td', {}, el('a', {href: r.url, target: '_blank', rel: 'noopener', text: r.source_name ?? 'Link'}))))));
dash.draw('firm-all-rows', (n) => n.replaceChildren(...firmTotals().map((r) => {
  const go = () => { goFirm(r.company); document.querySelector('#firms').scrollIntoView({block: 'start'}); };
  const tr = el('tr', {class: 'ot-pick', tabindex: '0', 'data-key': enc(r.company), ...(r.company === firmNow().company ? {'aria-current': 'true'} : {})}, td(r.company), td(F.int(r.sites), 'n'), td(F.d1(r.diesel_ml), 'n'), td(F.int(r.converts), 'n'), td(count(r.machines), 'n'), td(count(r.e2035), 'n'), td(count(r.e2050), 'n'), td(count(r.mw_peak), 'n'), td(r.cost_m > 0 ? count(r.cost_m) : DASH, 'n'), td(F.int(r.z2035), 'n'), td(F.int(r.c2035), 'n'));
  tr.addEventListener('click', go); tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') go(); });
  return tr;
})));

// ---------- cost of cutting ----------
const KINDS = [['Hybrid machines', ['hybrid']], ['Battery machines, whole mines and overhead lines', ['battery', 'battery_clean', 'convert', 'convert_clean', 'trolley', 'trolley_clean']], ['Power for generators and pumps', ['grid', 'grid_clean']], ['Renewable diesel', ['renewable_diesel']]];
const kindOf = (o) => KINDS.findIndex(([, k]) => k.includes(o));
const kindInk = (i) => [dash.colors[1], dash.colors[0], dash.colors[2], 'var(--cds-chart-muted)', dash.colors[3]][i];
const maccYear = document.querySelector('#macc-year'), maccView = document.querySelector('#macc-view'), maccPick = document.querySelector('#macc-pick'), maccFirm = document.querySelector('#macc-firm'), maccDiesel = document.querySelector('#macc-diesel'), maccPlay = document.querySelector('#macc-play');
const EVERY = 'All companies', SPAN = d3.range(2026, 2051), SHOWN = [2026, 2030, 2035, 2040, 2045, 2050];
const maccSites = () => (ok('macc_sites') ? dash.data('macc_sites').data : []);
const maccName = (k) => dash.data('macc_names').data?.find((r) => r.key === k)?.name ?? k;
let maccSite = null;
const firmSites = () => maccSites().filter((r) => maccFirm.value === EVERY || r.company === maccFirm.value);
// The host hands out fresh copies of the rows, so a site is found by its id and not by its object.
const siteIndex = (r) => (r ? maccSites().findIndex((q) => q.site_id === r.site_id) : -1);
const maccNow = () => firmSites().find((r) => r.site_id === maccSite) ?? firmSites()[0];
const maccSet = () => `macc_curve${maccView.value === 'owner' ? '_owner' : ''}${maccDiesel.value === 'low' ? '_low' : ''}`;
// The curve is stored as one row for each site, kind of work and option, with a list of years held as text.
const years = (text) => String(text ?? '').split(',').map((v) => (v === '' ? null : +v));
const rowsRead = new Map();
const readRows = (id, fields) => {
  const data = dash.data(id).data, had = rowsRead.get(id);
  if (had && (had.from === data || (had.rows.length === data.length && had.mark === data[0]?.[fields[0]]))) return had.rows;
  const rows = data.map((r) => ({...r, ...Object.fromEntries(fields.map((f) => [f, years(r[f])]))}));
  rowsRead.set(id, {from: data, mark: data[0]?.[fields[0]], rows}); return rows;
};
const maccSteps = (site, year = +maccYear.value) => {
  if (!ok(maccSet())) return [];
  const all = maccFirm.value === EVERY, mine = all ? null : new Set(maccSites().map((r, i) => (r.company === maccFirm.value ? i : -1)));
  const out = [];
  for (const r of readRows(maccSet(), ['kt', 'per_t', 'capital_m'])) {
    if (site !== undefined ? r.site !== site : !all && !mine.has(r.site)) continue;
    const i = year - r.y0, kt = r.kt[i];
    if (kt > 0) out.push({site: r.site, move: r.move, option: r.option, kt, per_t: r.per_t[i], capital_m: r.capital_m[i], cost_m: kt * r.per_t[i] / 1000});
  }
  return out.sort((a, b) => a.per_t - b.per_t);
};
const cents = (v) => (v === null || v === undefined ? DASH : `$${F.d2(v)}`);
const dollars = (v) => (v === null || v === undefined ? DASH : `${v < 0 ? '\u2212' : ''}$${F.int(Math.abs(v))}`);
const MACC_ALL = ['macc-title', 'macc-kpis', 'macc-says', 'macc-chart', 'macc-years', 'macc-years-says', 'macc-fuel-price', 'macc-fuel-mix', 'macc-race-title', 'macc-race-says', 'macc-race', 'macc-parity-says', 'macc-parity-chart', 'macc-parity-rows', 'macc-steps-title', 'macc-step-rows', 'macc-steps-note', 'macc-list-title', 'macc-site-list'], MACC_FIRM = ['macc-ways-says', 'macc-way-rows'], MACC_SITE = ['macc-chart', 'macc-race-title', 'macc-race-says', 'macc-race', 'macc-site-title', 'macc-site-short', 'macc-site-detail', 'macc-site-says', 'macc-site-chart', 'macc-site-rows', 'macc-options-note', 'macc-option-rows', 'macc-facts-note', 'macc-fact-rows'];
const goSite = (id, go) => { if (!firmSites().some((r) => r.site_id === id)) goMaccFirm(EVERY); maccSite = id; if (maccPick) maccPick.value = id; redraw(MACC_SITE); if (go) document.querySelector('#macc-curve-card').scrollIntoView({block: 'start'}); };
const fillSites = () => {
  maccPick.replaceChildren(...firmSites().sort((a, b) => d3.ascending(a.asset, b.asset)).map((r) => el('option', {value: r.site_id, text: r.asset})));
  maccSite = maccNow()?.site_id ?? maccSite; maccPick.value = maccSite;
};
const goMaccFirm = (name) => { maccFirm.value = name; if (!maccFirm.value) maccFirm.value = EVERY; fillSites(); redraw([...MACC_ALL, ...MACC_FIRM, ...MACC_SITE]); };
const goYear = (y) => { maccYear.value = y; document.querySelector('#macc-year-now').textContent = y; redraw([...MACC_ALL, 'macc-site-title', 'macc-site-short', 'macc-site-detail', 'macc-site-chart', 'macc-site-rows', 'macc-site-says']); };
let playing = null;
const stopPlay = () => { clearInterval(playing); playing = null; maccPlay.textContent = 'Play the years'; };
maccPlay?.addEventListener('click', () => {
  if (playing) return stopPlay();
  if (+maccYear.value >= 2050) goYear(2026);
  maccPlay.textContent = 'Stop'; playing = setInterval(() => (+maccYear.value >= 2050 ? stopPlay() : goYear(+maccYear.value + 1)), 700);
});
maccYear?.addEventListener('input', () => { stopPlay(); goYear(+maccYear.value); });
[maccView, maccDiesel].forEach((s) => s?.addEventListener('change', () => redraw([...MACC_ALL, ...MACC_FIRM, ...MACC_SITE])));
maccFirm?.addEventListener('change', () => goMaccFirm(maccFirm.value));
document.querySelector('#firm-macc')?.addEventListener('click', () => { open('macc'); goMaccFirm(firmNow()?.company ?? EVERY); });
maccPick?.addEventListener('change', () => goSite(maccPick.value));
dash.onData(() => {
  if (!maccPick || !ok('macc_sites') || maccPick.options.length) return;
  const firms = d3.rollups(maccSites(), (v) => d3.sum(v, (r) => r.ml), (r) => r.company).sort((a, b) => b[1] - a[1]);
  maccFirm.replaceChildren(el('option', {value: EVERY, text: EVERY}), ...firms.map(([k, ml]) => el('option', {value: k, text: `${k} (${F.int(ml)} ML)`})));
  maccFirm.value = EVERY; fillSites();
});
const fuelAt = (y = +maccYear.value) => dash.data('macc_fuel').data?.find((r) => +r.year === y);
const fuelAhead = (y = +maccYear.value) => fuelAt(y)?.[`ahead_${maccView.value}`];
const outlookAt = (y) => dash.data('macc_outlook').data?.find((r) => +r.year === y);
const priceLine = () => { const v = Math.round(outlookAt(+maccYear.value)?.value ?? 157); return maccView.value === 'owner' ? {v: 88, name: 'Safeguard price ceiling, $88'} : {v, name: `Official value of a tonne, $${v}`}; };
// Scales that hold for every year, so that a change in the curve is a change in the numbers.
const maccScale = (site) => { let most = 0, low = 0, high = 200; for (const y of SPAN) { const r = maccSteps(site, y); most = Math.max(most, d3.sum(r, (q) => q.kt)); low = Math.min(low, d3.min(r, (q) => q.per_t) ?? 0); high = Math.max(high, d3.max(r, (q) => q.per_t) ?? 0); } return {most, low: Math.max(-400, low), high: Math.min(1400, high * 1.08)}; };
const kept = new Map();
const scaleFor = (site) => { const k = [maccSet(), site ?? maccFirm.value].join('|'); if (!kept.has(k)) kept.set(k, maccScale(site)); return kept.get(k); };
const curveChart = (n, rows, label, h, scale, chosen, choose) => {
  const {svg, show, hide, w} = frame(n); let at = 0;
  const {most, low, high: top} = scale;
  const d = rows.map((r) => { const q = {...r, from: at, to: at + r.kt, h: Math.max(low, Math.min(top, r.per_t))}; at = q.to; return q; }), mega = most > 2000;
  const x = d3.scaleLinear([0, most], [52, w - 10]), y = d3.scaleLinear([low, top], [h - 34, 12]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', label);
  for (const t of y.ticks(6)) {
    svg.append('line').attr('class', 'grid').attr('x1', 52).attr('x2', w - 10).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 46).attr('y', y(t) + 4).attr('text-anchor', 'end').text(dollars(t));
  }
  for (const t of x.ticks(Math.max(3, Math.floor(w / 130)))) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 16).attr('text-anchor', 'middle').text(mega ? F.d1(t / 1000) : F.int(t));
  svg.append('text').attr('class', 'm').attr('x', w - 10).attr('y', h - 2).attr('text-anchor', 'end').text(mega ? 'Million tonnes cut a year' : 'Thousand tonnes cut a year');
  svg.append('g').selectAll('rect').data(d).join('rect').attr('x', (r) => x(r.from)).attr('width', (r) => Math.max(0.4, x(r.to) - x(r.from) - (d.length < 40 ? 1.5 : 0)))
    .attr('y', (r) => y(Math.max(0, r.h))).attr('height', (r) => Math.max(1, Math.abs(y(r.h) - y(0)))).style('fill', (r) => kindInk(kindOf(r.option)));
  // Every litre costs the same, so a renewable diesel block is split by height into where the fuel comes from.
  const made = 1 - (fuelAt()?.[`hefa_${maccView.value}`] ?? 1), fuel = d.filter((r) => kindOf(r.option) === 3 && r.h > 0);
  if (made > 0.005) svg.append('g').selectAll('rect').data(fuel).join('rect').attr('x', (r) => x(r.from)).attr('width', (r) => Math.max(0.4, x(r.to) - x(r.from) - (d.length < 40 ? 1.5 : 0)))
    .attr('y', (r) => y(r.h)).attr('height', (r) => (y(0) - y(r.h)) * made).style('fill', kindInk(4));
  if (chosen !== undefined) svg.append('g').selectAll('rect').data(d.filter((r) => r.site === chosen)).join('rect').attr('x', (r) => x(r.from)).attr('width', (r) => Math.max(2, x(r.to) - x(r.from))).attr('y', h - 33).attr('height', 4).style('fill', 'var(--color-fg)');
  svg.append('line').attr('x1', 52).attr('x2', w - 10).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-axis)');
  const p = priceLine();
  svg.append('line').attr('x1', 52).attr('x2', w - 10).attr('y1', y(p.v)).attr('y2', y(p.v)).style('stroke', 'var(--cds-text-secondary)').style('stroke-dasharray', '4 4');
  svg.append('text').attr('x', w - 14).attr('y', y(p.v) - 6).attr('text-anchor', 'end').style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 4).text(p.name);
  const under_ = (e) => { const t = x.invert(d3.pointer(e)[0]); return t > at ? null : d[Math.max(0, Math.min(d.length - 1, d3.bisector((q) => q.to).left(d, t)))]; };
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').style('cursor', choose ? 'pointer' : null).on('click', (e) => { const r = under_(e); if (r && choose) choose(r.site); }).on('pointermove', (e) => {
    const r = under_(e); if (!r) return hide();
    show(e, maccSites()[r.site]?.asset ?? '', `${maccName(r.option)}: ${maccName(r.move).toLowerCase()}`, `${dollars(r.per_t)} a tonne, ${r.kt < 10 ? F.d1(r.kt) : F.int(r.kt)} kt a year`);
  }).on('pointerleave', hide);
  n.append(legend([...KINDS.map(([t], i) => [i === 3 ? 'Renewable diesel, share from fats and oils' : t, kindInk(i)]).filter((_, i) => d.some((r) => kindOf(r.option) === i)), ...(fuel.length && made > 0.005 ? [['Renewable diesel, share made here by AtJ and FT', kindInk(4)]] : [])]));
};
const under = (rows, v) => d3.sum(rows.filter((r) => r.per_t <= v), (r) => r.kt) / 1000;
dash.draw('macc-kpis', (n) => {
  const rows = maccSteps(); if (!rows.length) return ok(maccSet()) ? n.replaceChildren() : failed(n, maccSet());
  const kpi = (head, value, note) => el('div', {class: 'ot-card'}, el('div', {class: 'ot-muted ot-small', text: head}), el('div', {class: 'ot-kpi', text: value}), el('div', {class: 'ot-muted ot-small', text: note}));
  const rd = rows.filter((r) => r.option === 'renewable_diesel'), p = priceLine(), size = (v) => { const t = v === Infinity ? d3.sum(rows, (r) => r.kt) : under(rows, v) * 1000; return t >= 1000 ? `${F.d1(t / 1000)} Mt` : `${F.int(t)} kt`; };
  const saved = -d3.sum(rows.filter((r) => r.per_t < 0), (r) => r.cost_m), fuel = d3.sum(rd, (r) => r.kt);
  n.replaceChildren(kpi('At no net cost', size(0), saved > 0.5 ? `a year, saving $${F.int(saved)} million if the model has every cost` : 'a year'), kpi(`Up to $${p.v} a tonne`, size(p.v), 'a year in all'),
    kpi('Up to $200 a tonne', size(200), 'a year in all'), kpi('Everything', size(Infinity), `a year, ${F.pct(fuel / d3.sum(rows, (r) => r.kt))} of it from renewable diesel`),
    kpi('Renewable diesel', rd.length ? `$${F.int(d3.median(rd, (r) => r.per_t))}` : DASH, `a tonne, at ${cents(fuelAhead())} a litre over the years ahead`));
});
dash.draw('macc-title', (n) => { n.textContent = `${maccFirm.value}, ${maccYear.value}`; });
dash.draw('macc-says', (n) => {
  const rows = maccSteps(), many = firmSites().length, open_ = new Set(rows.map((r) => r.site)).size;
  n.textContent = `${plural(open_, 'site')} of ${F.int(many)} still running in ${maccYear.value}, of those that burn 1 ML of diesel a year or more. ${maccView.value === 'economy' ? 'Cost to the economy uses a 7% rate and leaves out fuel tax and credits.' : 'Cost to the owner uses the return each kind of owner needs, about 10 to 14%, and diesel after tax credits.'}${maccFirm.value === EVERY ? '' : ' The company runs these sites. Tonnes are for the whole site, whatever share it owns.'}`;
});
dash.draw('macc-chart', (n) => {
  const rows = maccSteps(); if (!ok(maccSet())) return failed(n, maccSet());
  if (!rows.length) return n.replaceChildren(el('p', {class: 'ot-muted', text: `Nothing to show for ${maccYear.value}: the model has every site shut by then.`}));
  curveChart(n, rows, `Cost curve for ${maccFirm.value} in ${maccYear.value}. ${F.d1(under(rows, 0))} million tonnes at no net cost, ${F.d1(under(rows, 200))} at up to $200 a tonne and ${F.d1(under(rows, Infinity))} in all.`, 340, scaleFor(), siteIndex(maccNow()), (i) => goSite(maccSites()[i].site_id));
});
const LEVELS = [[0, 'No net cost', 100], [100, 'Up to $100', 78], [200, 'Up to $200', 58], [400, 'Up to $400', 42]];
const levelInk = (p) => `color-mix(in srgb, ${dash.colors[0]} ${p}%, var(--color-panel))`;
dash.draw('macc-years-says', (n) => { n.textContent = `${maccFirm.value}. ${d3.max(SPAN, (y) => under(maccSteps(undefined, y), 400)) >= 2 ? 'Million' : 'Thousand'} tonnes a year at or below each cost a tonne, for a change made in each year.`; });
dash.draw('macc-years', (n) => {
  if (!ok(maccSet())) return failed(n, maccSet());
  const d = SPAN.map((year) => { const r = maccSteps(undefined, year); return {year, v: LEVELS.map(([k]) => under(r, k) * 1000)}; }), top = d3.max(d, (r) => r.v[3]) || 1, mega = top >= 2000, f = (v) => (mega ? F.d1(v / 1000) : F.int(v));
  const {svg, show, hide, w} = frame(n), h = 300, x = d3.scaleLinear([2026, 2050], [44, w - 86]), y = d3.scaleLinear([0, top * 1.05], [h - 26, 10]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Tonnes on offer by year for ${maccFirm.value}. Up to $200 a tonne: ${f(d[0].v[2])} in 2026, ${f(d[9].v[2])} in 2035 and ${f(d[24].v[2])} in 2050`);
  for (const t of y.ticks(5)) {
    svg.append('line').attr('class', 'grid').attr('x1', 44).attr('x2', w - 86).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(f(t));
  }
  for (const t of [2026, 2030, 2035, 2040, 2045, 2050]) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 6).attr('text-anchor', 'middle').text(t);
  svg.append('line').attr('class', 'ref').attr('x1', x(+maccYear.value)).attr('x2', x(+maccYear.value)).attr('y1', 10).attr('y2', h - 26);
  let last = Infinity;
  LEVELS.forEach(([, name, p], i) => {
    svg.append('path').attr('d', d3.line((r) => x(r.year), (r) => y(r.v[i]))(d)).style('fill', 'none').style('stroke', levelInk(p)).style('stroke-width', 2.5);
    const at = Math.min(y(d[24].v[i]) + 4, last - 14); last = at;
    svg.append('text').attr('x', w - 80).attr('y', at).text(name);
  });
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').style('cursor', 'pointer').on('pointermove', (e) => {
    const r = d[Math.max(0, Math.min(24, Math.round(x.invert(d3.pointer(e)[0])) - 2026))];
    show(e, String(r.year), ...LEVELS.map(([, name], i) => `${name}: ${f(r.v[i])} ${mega ? 'Mt' : 'kt'}`));
  }).on('pointerleave', hide).on('click', (e) => { stopPlay(); goYear(Math.max(2026, Math.min(2050, Math.round(x.invert(d3.pointer(e)[0]))))); });
});
dash.draw('macc-price-rows', (n) => {
  if (!ok('macc_outlook')) return;
  const m = (k) => (r) => `$${F.d1(r[k])} m`, rows = [['Renewable diesel at site, $ a litre', (r) => cents(r.fuel)], ['Battery haul truck, 240 tonnes', m('battery_truck_m')], ['Diesel haul truck', m('diesel_truck_m')], ['Hybrid kit for a haul truck', m('kit_m')],
    ['Battery support machine, added price', (r) => F.pct(r.support_extra)], ['Battery locomotive, added price', (r) => F.pct(r.loco_extra)],
    ['Queensland grid, t a MWh', (r) => F.d2(r.grid_qld)], ['NSW grid', (r) => F.d2(r.grid_nsw)], ['South west WA grid', (r) => F.d2(r.grid_wa_south)], ['Pilbara grid', (r) => F.d2(r.grid_wa_north)], ['Official value of a tonne', (r) => `$${F.int(r.value)}`]];
  n.replaceChildren(...rows.map(([name, f]) => el('tr', {}, td(name), ...SHOWN.map((y) => td(f(outlookAt(y)), 'n')))));
});
dash.draw('macc-ways-says', (n) => { n.textContent = `${maccFirm.value}, cost to the ${maccView.value}, diesel at ${maccDiesel.value === 'low' ? '$1.55' : '$1.85'} a litre.`; });
dash.draw('macc-way-rows', (n) => {
  if (!ok('macc_ways')) return failed(n, 'macc_ways');
  const rows = readRows('macc_ways', ['per_t']).filter((r) => r.company === maccFirm.value && r.view === maccView.value && r.at_price === maccDiesel.value).sort((a, b) => d3.ascending(a.per_t[9] ?? 1e6, b.per_t[9] ?? 1e6));
  const y = d3.scaleLinear([-300, 700], [20, 2]).clamp(true), x = d3.scaleLinear([0, 24], [2, 94]);
  n.replaceChildren(...rows.map((r) => {
    const s = d3.create('svg').attr('class', 'ot-spark').attr('viewBox', '0 0 96 22').attr('aria-hidden', 'true');
    s.append('line').attr('x1', 2).attr('x2', 94).attr('y1', y(0)).attr('y2', y(0)).style('stroke', 'var(--cds-chart-grid)');
    s.append('path').attr('d', d3.line().defined((v) => v !== null).x((_, i) => x(i)).y((v) => y(v))(r.per_t)).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 1.8);
    return el('tr', {'data-key': r.way}, td(maccName(r.way)), ...SHOWN.map((q) => td(dollars(r.per_t[q - 2026]), 'n')), el('td', {}, s.node()));
  }));
});
const siteRow = (r, id, cells) => { const has = maccSites().some((q) => q.site_id === id), tr = el('tr', {'data-key': enc(id), ...(has ? {class: 'ot-pick', tabindex: '0'} : {})}, ...cells);
  if (has) { tr.addEventListener('click', () => goSite(id, true)); tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') goSite(id, true); }); } return tr; };
const STEP_ROWS = 150;
const parityRows = () => {
  if (!ok('macc_parity', 'macc_sites')) return [];
  const names = maccSites(), y = +maccYear.value;
  return readRows('macc_parity', ['price', 'own_power', 'with_hybrids', 'ml']).filter((r) => r.view === maccView.value && (maccFirm.value === EVERY || names[r.site].company === maccFirm.value))
    .map((r) => ({site: names[r.site], price: r.price[y - r.y0], own: r.own_power[y - r.y0], hybrid: r.with_hybrids[y - r.y0], ml: r.ml[y - r.y0]})).filter((r) => r.price !== undefined && r.price !== null).sort((a, b) => a.price - b.price);
};
dash.draw('macc-parity-says', (n) => {
  const rows = parityRows(), all = d3.sum(rows, (r) => r.ml), win = rows.filter((r) => r.price <= fuelAhead());
  n.textContent = rows.length ? `If a site has to stop burning ordinary diesel, it can buy renewable diesel or electrify. For ${maccFirm.value === EVERY ? 'all companies' : maccFirm.value} in ${maccYear.value}, with renewable diesel averaging ${cents(fuelAhead())} a litre over the years ahead, electrifying is the cheaper of the two at ${F.int(win.length)} of ${plural(rows.length, 'site')}, with ${F.pct(d3.sum(win, (r) => r.ml) / all)} of the diesel that batteries could replace. Cost to the ${maccView.value}.` : `No site has a battery option in ${maccYear.value}.`;
});
dash.draw('macc-parity-chart', (n) => {
  if (!ok('macc_parity')) return failed(n, 'macc_parity');
  const rows = parityRows(), all = d3.sum(rows, (r) => r.ml); if (!rows.length) return n.replaceChildren();
  const {svg, show, hide, w} = frame(n), h = 260, x = d3.scaleLinear([1, 7], [44, w - 14]), y = d3.scaleLinear([0, 1], [h - 40, 10]);
  const at = (v) => { const r = rows.filter((q) => q.price <= v); return {sites: r.length, share: d3.sum(r, (q) => q.ml) / all}; };
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Share of diesel where electrifying beats renewable diesel: ${F.pct(at(2.5).share)} at $2.50 a litre, ${F.pct(at(3).share)} at $3.00 and ${F.pct(at(3.5).share)} at $3.50`);
  for (const t of [0, 0.25, 0.5, 0.75, 1]) {
    svg.append('line').attr('class', 'grid').attr('x1', 44).attr('x2', w - 14).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(F.pct(t));
  }
  for (const t of [1, 2, 3, 4, 5, 6, 7]) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 22).attr('text-anchor', 'middle').text(`$${t}`);
  svg.append('text').attr('class', 'm').attr('x', w - 14).attr('y', h - 4).attr('text-anchor', 'end').text('Renewable diesel price, $ a litre');
  svg.append('path').attr('d', d3.line((v) => x(v), (v) => y(at(v).share)).curve(d3.curveStepAfter)(d3.range(1, 7.001, 0.02))).style('fill', 'none').style('stroke', dash.colors[0]).style('stroke-width', 2.5);
  svg.append('line').attr('class', 'ref').attr('x1', x(fuelAhead())).attr('x2', x(fuelAhead())).attr('y1', 10).attr('y2', h - 40);
  svg.append('text').attr('x', x(fuelAhead()) + 6).attr('y', h - 50).style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 4).text(`Price in the model, ${cents(fuelAhead())}`);
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').on('pointermove', (e) => {
    const v = Math.max(1, Math.min(7, x.invert(d3.pointer(e)[0]))), r = at(v); show(e, `${cents(v)} a litre`, `Electrifying is cheaper at ${plural(r.sites, 'site')}`, `${F.pct(r.share)} of the diesel batteries could replace`);
  }).on('pointerleave', hide);
});
const YEARS_SHOWN = [2026, 2030, 2035, 2040, 2045, 2050];
// A yearly line chart with one or more named lines and an optional band.
const yearLines = (n, {lines, band, h, top, bottom = 0, label, mark, tip}) => {
  const {svg, show, hide, w} = frame(n), x = d3.scaleLinear([2026, 2050], [44, w - 16]), y = d3.scaleLinear([bottom, top], [h - 26, 12]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', label);
  for (const t of y.ticks(5)) {
    svg.append('line').attr('class', 'grid').attr('x1', 44).attr('x2', w - 16).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 38).attr('y', y(t) + 4).attr('text-anchor', 'end').text(`$${t}`);
  }
  for (const t of YEARS_SHOWN) svg.append('text').attr('class', 'm').attr('x', x(t)).attr('y', h - 6).attr('text-anchor', t === 2050 ? 'end' : 'middle').text(t);
  if (band) svg.append('path').attr('d', d3.area((r) => x(r.year), (r) => y(Math.max(bottom, r.low)), (r) => y(Math.min(top, r.high)))(band)).style('fill', 'var(--cds-chart-muted)').style('opacity', 0.3);
  svg.append('line').attr('class', 'ref').attr('x1', x(+maccYear.value)).attr('x2', x(+maccYear.value)).attr('y1', 12).attr('y2', h - 26);
  if (mark) svg.append('text').attr('class', 'm').attr('x', x(mark.year)).attr('y', y(mark.at) + 4).attr('text-anchor', 'middle').style('paint-order', 'stroke').style('stroke', 'var(--color-panel)').style('stroke-width', 4).text(mark.text);
  for (const l of lines) svg.append('path').attr('d', d3.line().defined((r) => r[1] !== null && r[1] !== undefined).x((r) => x(r[0])).y((r) => y(Math.max(bottom, Math.min(top, r[1]))))(l.at)).style('fill', 'none').style('stroke', l.ink).style('stroke-width', 2.5).style('stroke-dasharray', l.dash ?? null);
  svg.append('rect').attr('width', w).attr('height', h).style('fill', 'transparent').style('cursor', 'pointer').on('pointermove', (e) => { const v = Math.max(2026, Math.min(2050, Math.round(x.invert(d3.pointer(e)[0])))); show(e, String(v), ...tip(v)); }).on('pointerleave', hide)
    .on('click', (e) => { stopPlay(); goYear(Math.max(2026, Math.min(2050, Math.round(x.invert(d3.pointer(e)[0]))))); });
};
dash.draw('macc-fuel-price', (n) => {
  if (!ok('macc_fuel')) return failed(n, 'macc_fuel');
  const d = dash.data('macc_fuel').data;
  yearLines(n, {h: 250, top: 8, bottom: 0, band: d, lines: [{at: d.map((r) => [r.year, r.price]), ink: dash.colors[0]}, {at: d.map((r) => [r.year, r[`ahead_${maccView.value}`]]), ink: dash.colors[0], dash: '5 4'}],
    label: `Renewable diesel price: ${cents(d[0].price)} a litre in 2026, ${cents(d[14].price)} in 2040 and ${cents(d[24].price)} in 2050`,
    tip: (y) => { const r = fuelAt(y); return [`Price: ${cents(r.price)} a litre`, `Range: ${cents(r.low)} to ${cents(r.high)}`, `Average over the next 15 years: ${cents(r[`ahead_${maccView.value}`])}`]; }});
  n.append(legend([['Price in the year, with its range', dash.colors[0]]]), el('p', {class: 'ot-muted ot-small', text: 'The dashed line is the average over the next 15 years, which is what an asset that starts in that year is charged.'}));
});
const FUELS = [['hefa', 'Fats and oils (HEFA), with imports', () => 'var(--cds-chart-muted)'], ['atj', 'Sugar and grain (AtJ), made here', () => dash.colors[3]], ['ft', 'Straw and waste (FT), made here', () => dash.colors[1]]];
dash.draw('macc-fuel-mix', (n) => {
  if (!ok('macc_fuel')) return failed(n, 'macc_fuel');
  const d = dash.data('macc_fuel').data, {svg, show, hide, w} = frame(n), h = 250, x = d3.scaleBand([...SPAN], [34, w - 6]).paddingInner(0.18), y = d3.scaleLinear([0, 12], [h - 26, 12]);
  svg.attr('height', h).attr('viewBox', `0 0 ${w} ${h}`).attr('aria-label', `Litres by source. In 2050, ${F.d1(d[24].hefa)} billion from fats and oils, ${F.d1(d[24].atj)} from AtJ and ${F.d1(d[24].ft)} from FT`);
  for (const t of [0, 4, 8, 12]) {
    svg.append('line').attr('class', 'grid').attr('x1', 34).attr('x2', w - 6).attr('y1', y(t)).attr('y2', y(t));
    svg.append('text').attr('class', 'm').attr('x', 28).attr('y', y(t) + 4).attr('text-anchor', 'end').text(t);
  }
  for (const t of YEARS_SHOWN) svg.append('text').attr('class', 'm').attr('x', x(t) + x.bandwidth() / 2).attr('y', h - 6).attr('text-anchor', t === 2050 ? 'end' : 'middle').text(t);
  for (const r of d) {
    let at = 0;
    for (const [k, , ink] of FUELS) { if (r[k] > 0.005) svg.append('rect').attr('x', x(r.year)).attr('width', x.bandwidth()).attr('y', y(at + r[k])).attr('height', Math.max(0.5, y(at) - y(at + r[k]) - (at ? 1 : 0))).style('fill', ink()).style('opacity', r.year === +maccYear.value ? 1 : 0.8); at += r[k]; }
    svg.append('rect').attr('x', x(r.year)).attr('width', x.step()).attr('y', 0).attr('height', h - 26).style('fill', 'transparent')
      .on('pointermove', (e) => show(e, String(r.year), ...FUELS.map(([k, t]) => `${t}: ${F.d1(r[k])}`), `Sites in this model use ${F.d1(r.sites_gl)}, aircraft and others ${F.d1(r.outside_gl)}`)).on('pointerleave', hide);
  }
  n.append(legend(FUELS.map(([, t, ink]) => [t, ink()])));
});
const raceRow = () => { const i = siteIndex(maccNow()); return ok('macc_parity') && i >= 0 ? readRows('macc_parity', ['price', 'own_power', 'with_hybrids', 'ml']).find((r) => r.site === i && r.view === maccView.value) : undefined; };
dash.draw('macc-race-title', (n) => { n.textContent = `${maccNow()?.asset ?? 'Asset'}: electrify or buy renewable diesel?`; });
dash.draw('macc-race-says', (n) => {
  const r = raceRow(), name = maccNow()?.asset; if (!r) { n.textContent = `No battery option is on sale for the work at ${name} while it is open, so its choice is hybrids or renewable diesel.`; return; }
  const on = r.price.map((v, i) => ({year: r.y0 + i, v, fuel: fuelAhead(r.y0 + i)})).filter((q) => q.v !== null), wins = on.filter((q) => q.v <= q.fuel);
  n.textContent = !wins.length ? `Renewable diesel is the cheaper of the two at ${name} in every year a battery option exists.` : wins.length === on.length ? `Electrifying costs less than renewable diesel at ${name} in every year from ${on[0].year}, when a battery option is first on sale, to ${on.at(-1).year}.` : `Electrifying costs less than renewable diesel at ${name} in ${wins.length} of the ${on.length} years a battery option exists, first in ${wins[0].year}.`;
});
dash.draw('macc-race', (n) => {
  const r = raceRow(); n.style.minHeight = r ? '' : '0'; if (!r) return n.replaceChildren();
  const at = (y) => r.price[y - r.y0] ?? null, most = Math.max(7, Math.min(12, (d3.max(r.price.filter((v) => v !== null)) ?? 7) * 1.05));
  yearLines(n, {h: 240, top: most, bottom: 0, lines: [{at: SPAN.map((y) => [y, fuelAhead(y)]), ink: 'var(--cds-text-secondary)', dash: '5 4'}, {at: SPAN.map((y) => [y, at(y)]), ink: dash.colors[0]}],
    label: `Cost of electrifying ${maccNow().asset} for each litre replaced, against the price of renewable diesel, by year of change`,
    tip: (y) => [`Electrifying: ${cents(at(y))} for each litre replaced`, `Renewable diesel: ${cents(fuelAhead(y))} a litre`]});
  n.append(legend([['Electrifying, $ for each litre replaced', dash.colors[0]], ['Renewable diesel, average over the next 15 years', 'var(--cds-text-secondary)']]));
});
dash.draw('macc-steps-title', (n) => { n.textContent = `Every step for ${maccFirm.value === EVERY ? 'all companies' : maccFirm.value}, cheapest first, ${maccYear.value}`; });
dash.draw('macc-step-rows', (n) => {
  let sum = 0; const names = maccSites();
  n.replaceChildren(...maccSteps().slice(0, STEP_ROWS).map((r) => { sum += r.kt; const site = names[r.site]; return siteRow(r, site.site_id, [td(site.asset), td(maccName(r.option)), td(maccName(r.move)), td(F.d1(r.kt), 'n'), td(dollars(r.per_t), 'n'), td(F.d1(r.cost_m), 'n'), td(sum < 10 ? F.d1(sum) : F.int(sum), 'n')]); }));
});
dash.draw('macc-parity-rows', (n) => n.replaceChildren(...parityRows().map((r) => siteRow(r, r.site.site_id, [td(r.site.asset), td(r.site.company), td(cents(r.price), 'n'), td(cents(r.own), 'n'), td(cents(r.hybrid), 'n'), td(F.d1(r.ml), 'n')]))));
dash.draw('macc-steps-note', (n) => { const k = maccSteps().length; n.textContent = `${k > STEP_ROWS ? `The first ${STEP_ROWS} of ${F.int(k)} steps. ` : ''}Tonnes and cost are for each added step. Select a row to see the site.`; });
dash.draw('macc-part-rows', (n) => {
  if (!ok('macc_parts')) return failed(n, 'macc_parts');
  n.replaceChildren(...[...dash.data('macc_parts').data].sort((a, b) => a.per_t - b.per_t).map((r) => el('tr', {}, td(maccName(r.option)), td(maccName(r.move)), ...['fuel', 'power', 'machines', 'works', 'lost', 'upkeep', 'total'].map((k) => td(Math.abs(r[k]) < 0.5 ? DASH : dollars(r[k]), 'n')), td(F.pct(r.kept), 'n'), td(dollars(r.per_t), 'n'))));
});
table('macc-change-rows', 'macc_changes', (r) => el('tr', {}, td(r.step), td(F.d1(r.neg_mt), 'n'), td(F.int(r.saves_m), 'n'), td(dollars(r.lowest), 'n'), td(F.d1(r.upto_200), 'n'), td(r.why ?? '', 'ot-wide')));
dash.draw('macc-site-title', (n) => { n.textContent = `${maccNow()?.asset ?? 'Chosen asset'}, ${maccYear.value}`; });
dash.draw('macc-site-detail', (n) => { n.textContent = `Every step at ${maccNow()?.asset ?? 'the asset'}, change made in ${maccYear.value}`; });
dash.draw('macc-site-short', (n) => {
  const r = maccNow(); if (!r) return; const s = maccSteps(siteIndex(r)), all = d3.sum(s, (q) => q.kt), f = (v) => (v < 0.05 ? 'none' : v < 10 ? F.d1(v) : F.int(v)), up = (v) => under(s, v) * 1000;
  n.textContent = all ? `${r.company}. ${f(all)} kt a year can be cut in ${maccYear.value}: ${f(up(0))} at no net cost, ${f(up(200))} at up to $200 a tonne, and ${f(d3.sum(s.filter((q) => q.option === 'renewable_diesel'), (q) => q.kt))} that falls to renewable diesel.` : `${r.company}. The model has this asset shut by ${maccYear.value}.`;
});
dash.draw('macc-site-says', (n) => {
  const r = maccNow(); if (!r) return;
  const w = ok('macc_power') ? dash.data('macc_power').data.find((q) => q.site_id === r.site_id) : null;
  const mix = w?.share_now > 0 ? `, with about ${F.pct(w.share_now)} from wind and solar now` : '';
  const later = w?.share_later > (w?.share_now ?? 0) ? `${mix ? ' and' : ', with'} ${F.pct(w.share_later)}${mix ? '' : ' from wind and solar'} expected by 2030` : '';
  const last = r.left >= 35 ? 'No end date is in the model.' : r.left > 0 ? `The model has it running for about ${plural(Math.round(r.left), 'year')} from 2035.` : 'The model has it shut by 2035, so choose 2030 above to see its options.';
  n.textContent = `Burns ${F.d1(r.ml)} ML of diesel a year in vehicles and plant. ${last} Power: ${r.supply.toLowerCase()}${r.found ? '' : ' (assumed, no source found)'}${mix}${later}.${w?.contract ? ` Contract: ${w.contract}.` : ''}${w?.note ? ` ${w.note}.` : ''}`;
});
dash.draw('macc-site-chart', (n) => {
  const r = maccNow(); if (!r) return failed(n, 'macc_sites');
  const rows = maccSteps(siteIndex(r));
  if (!rows.length) return n.replaceChildren(el('p', {class: 'ot-muted', text: `Nothing to show for ${maccYear.value}: the model has this site shut by then. Choose an earlier year.`}));
  curveChart(n, rows, `Cost curve for ${r.asset} in ${maccYear.value}`, 340, scaleFor(siteIndex(r)));
});
dash.draw('macc-site-rows', (n) => {
  const r = maccNow(); if (!r) return;
  n.replaceChildren(...maccSteps(siteIndex(r)).map((s) => el('tr', {}, td(maccName(s.option)), td(maccName(s.move)), td(F.d1(s.kt), 'n'), td(dollars(s.per_t), 'n'), td(F.d1(s.cost_m), 'n'), td(s.capital_m > 0 ? F.int(s.capital_m) : DASH, 'n'))));
});
const maccOptions = () => { const r = maccNow(), i = siteIndex(r); return ok('macc_options') ? dash.data('macc_options').data.filter((o) => o.site === i) : []; };
dash.draw('macc-options-note', (n) => { n.textContent = maccOptions().length ? 'Cost to the economy, $ million over the years shown, in today\u2019s value. A minus sign is a saving. Options for the same work are alternatives and do not add up.' : 'Listed only for sites that burn 5 ML a year or more and still run in 2035.'; });
dash.draw('macc-option-rows', (n) => {
  const cell = (v) => td(Math.abs(v) < 0.05 ? DASH : `${v < 0 ? '\u2212' : ''}${F.d1(Math.abs(v))}`, 'n');
  n.replaceChildren(...maccOptions().map((o) => el('tr', {}, td(maccName(o.option)), td(maccName(o.move)), td(dollars(o.per_t), 'n'), td(F.d1(o.net_kt), 'n'), td(F.d1(o.tail_kt), 'n'), td(F.int(o.years), 'n'),
    ...['machines', 'chargers', 'site_works', 'early', 'lost_output', 'upkeep', 'diesel', 'power'].map((k) => cell(o[k])))));
});
const maccFacts = () => (ok('site_facts') ? dash.data('site_facts').data.filter((f) => f.site_id === maccNow()?.site_id) : []);
dash.draw('macc-facts-note', (n) => { const k = maccFacts().length; n.textContent = k ? `${plural(k, 'fact')}, read in December 2026. Figures for a whole network or company are marked in the detail. Check a figure against its source before quoting it.` : 'Nothing has been found for this site yet.'; });
dash.draw('macc-fact-rows', (n) => n.replaceChildren(...maccFacts().map((f) => el('tr', {}, td(f.topic), td(f.amount || DASH), td(f.detail ?? '', 'ot-wide'), td(f.who ?? ''), td(sentence((f.status ?? '').replace(/_/g, ' '))), td(f.year ?? ''),
  el('td', {}, el('a', {href: f.url, target: '_blank', rel: 'noopener', text: f.source_name ?? 'Link'}))))));
dash.draw('macc-power-rows', (n) => { if (!ok('macc_power', 'macc_sites')) return failed(n, 'macc_power');
  n.replaceChildren(...dash.data('macc_power').data.map((r) => siteRow(r, r.site_id, [td(r.facility), td(r.supply), td(num(r.share_now, F.pct), 'n'), td(num(r.share_later, F.pct), 'n'), ...['solar', 'wind', 'battery', 'gas_generation', 'diesel_generation'].map((k) => td(num(r[k]), 'n')),
    td(num(r.ef_now, F.d2), 'n'), td(num(r.ef_2035, F.d2), 'n'), td(r.contract ?? '', 'ot-wide'), td(r.note ?? '', 'ot-wide')]))); });
dash.draw('macc-list-title', (n) => { n.textContent = `${maccFirm.value === EVERY ? 'Every site' : `Sites run by ${maccFirm.value}`}, largest cut first, ${maccYear.value}`; });
dash.draw('macc-site-list', (n) => { if (!ok('macc_sites', maccSet())) return failed(n, 'macc_sites');
  const by = d3.group(maccSteps(), (r) => r.site), names = maccSites();
  const place = new Map(names.map((q, i) => [q.site_id, i])), rows = firmSites().map((r) => { const s = by.get(place.get(r.site_id)) ?? [], own = s.filter((q) => q.option !== 'renewable_diesel'), main = d3.greatest(own, (q) => q.kt), upto = (v) => d3.sum(s.filter((q) => q.per_t <= v), (q) => q.kt);
    return {r, main, at: [0, 100, 200, Infinity].map(upto), money: d3.sum(d3.rollups(own, (v) => d3.max(v, (q) => q.capital_m ?? 0), (q) => q.move), ([, v]) => v)}; }).sort((a, b) => b.at[3] - a.at[3]);
  n.replaceChildren(...rows.map(({r, main, at, money}) => siteRow(r, r.site_id, [td(r.asset), td(F.d1(r.ml), 'n'), td(main ? maccName(main.option) : at[3] > 0 ? 'Renewable diesel only' : 'Shut', 'ot-wide'), td(main ? dollars(main.per_t) : DASH, 'n'), ...at.map((v) => td(v > 0 ? (v < 10 ? F.d1(v) : F.int(v)) : DASH, 'n')), td(money > 0.5 ? F.int(money) : DASH, 'n'), td(`${r.supply}${r.found ? '' : ', assumed'}`)]))); });
table('macc-test-rows', 'macc_tests', (r) => el('tr', {'data-key': r.test}, td(r.name), ...['upto_0', 'upto_100', 'upto_200', 'upto_400'].map((k) => td(F.d1(r[k] / 1000), 'n'))));
table('macc-truck-rows', 'trucks_found', (r) => el('tr', {'data-key': enc(r.site_id)}, td(r.facility), td(F.int(r.found), 'n'), el('td', {}, el('a', {href: r.url, target: '_blank', rel: 'noopener', text: r.basis})), td(r.date, 'ot-keep'), td(F.int(r.used), 'n'), td(F.int(r.rule), 'n'), td(r.note ?? '', 'ot-wide')));

const BIZ = ['light_commercials', 'rigid_trucks', 'articulated_trucks', 'buses', 'cars', 'forklifts', 'tractors', 'construction_machines'];
table('biz-rows', 'business_industry', (r) => el('tr', {'data-key': r.division}, td(r.name), ...BIZ.map((t) => td(num(r[t]), 'n'))));
table('where-rows', 'business_where', (r) => el('tr', {'data-key': r.type}, td(r.name), td(F.int(r.mapped), 'n'), td(F.int(r.placed_by_area), 'n'), td(F.int(r.home_based), 'n'), td(F.int(r.not_placed), 'n'), td(F.int(r.total), 'n'), td(r.low === null ? DASH : `${F.int(r.low)} to ${F.int(r.high)}`, 'n')));
table('bizcheck-rows', 'business_checks', (r) => { const f = r.unit === 'share' ? F.pct : r.unit === 'million' ? F.d1 : F.int;
  return el('tr', {'data-key': enc(r.check)}, td(r.check), td(f(r.model), 'n'), td(f(r.comparison), 'n'), td(r.unit === 'share' ? '' : r.unit), td(F.pct(r.ratio), 'n'), td(r.test), td(r.source)); });
table('premises-rows', 'premises', (r) => el('tr', {'data-key': r.division}, td(r.name), td(F.int(r.with_premises), 'n'), td(F.int(r.mapped), 'n'), td(F.int(r.branches), 'n'), td(F.int(r.firm), 'n'), td(F.int(r.placed), 'n')));
table('company-rows', 'company', (r) => el('tr', {'data-key': `${enc(r.company)},${enc(r.vehicles)}`}, td(r.company), td(r.vehicles), td(F.int(r.count), 'n')));
table('machine-rows', 'machines_ranked', (r) => el('tr', {'data-key': r.machine}, td(r.machine), td(r.sector), td(F.int(r.count), 'n')));
table('check-rows', 'checks', (r) => el('tr', {'data-key': `${enc(r.group)},${enc(r.item)}`}, td(r.group), td(r.item), td(F.int(r.model), 'n'), td(F.int(r.comparison), 'n'), td(r.unit), td(F.pct(r.ratio), 'n'), td(r.test), td(r.source)));
table('archetype-rows', 'archetypes', (r) => el('tr', {'data-key': r.archetype}, td(`${order().get(r.archetype)}. ${r.name}`), td(r.moves, 'ot-wide'), td(r.energy_name), td(r.why, 'ot-wide'), td(F.int(r.vehicles), 'n'), td(F.int(r.fuel_ml), 'n'), td(F.pct(r.fuel_share), 'n')));
table('move-rows', 'moves', (r) => el('tr', {'data-key': r.move}, td(r.name), td(r.archetype_name), td(F.int(r.vehicles), 'n'), td(F.int(r.km_day), 'n'), td(`${F.int(r.km_low)} to ${F.int(r.km_high)}`, 'n'), td(r.km_basis),
  td(r.weight_t < 10 ? F.d1(r.weight_t) : F.int(r.weight_t), 'n'), td(F.int(r.days), 'n'), td(r.litres_day < 10 ? F.d1(r.litres_day) : F.int(r.litres_day), 'n'), td(F.int(r.fuel_ml), 'n')));
table('status-rows', 'input_status', (r) => el('tr', {'data-key': r.status}, td(r.status), td(r.meaning), td(F.int(r.inputs), 'n'), td(F.int(r.high), 'n')));
const inputFilter = document.querySelector('#input-filter'), kindFilter = document.querySelector('#kind-filter');
const cited = (name, value, url) => {
  const c = el('td'); if (!name) { c.textContent = DASH; return c; }
  c.append(url ? el('a', {href: url, target: '_blank', rel: 'noopener', text: name}) : name); if (value) c.append(el('small', {text: value})); return c;
};
dash.draw('input-rows', (n) => {
  const rank = {High: 0, Medium: 1, Low: 2};
  const rows = ok('input_register') ? dash.data('input_register').data.filter((r) => (!inputFilter.value || r.status === inputFilter.value) && (!kindFilter.value || r.kind === kindFilter.value)) : [];
  n.replaceChildren(...[...rows].sort((a, b) => rank[a.effect] - rank[b.effect]).map((r) => el('tr', {'data-key': r.id}, td(r.input), td(r.used),
    cited(r.source_1, r.value_1, r.url_1), cited(r.source_2, r.value_2, r.url_2), td(r.kind), td(r.status), td(r.effect), td(r.note ?? '', 'ot-wide'))));
});
[inputFilter, kindFilter].forEach((f) => f?.addEventListener('change', () => dash.draw('input-rows')));
table('scheme-rows', 'source_use', (r) => el('tr', {'data-key': r.source}, td(r.source), td(F.int(r.sets), 'n'), td(F.int(r.checks), 'n')));

let sort = {key: 'rank', up: true}, limit = 50;
const ranked = () => {
  const p = P();
  const rows = dash.data('ranking').data?.filter((r) => (!p.kind || r.kind === p.kind) && (!p.state || r.state === p.state) && (!p.rank || String(r.rank) === p.rank)) ?? [];
  if (sort.key === 'rank' && sort.up) return rows;  // already in evidence order
  const v = (r) => r[sort.key];
  return [...rows].sort((a, b) => (v(a) == null) - (v(b) == null) || (sort.up ? d3.ascending(v(a), v(b)) : d3.descending(v(a), v(b))));
};
dash.draw('ranking-count', (n) => { n.textContent = ok('ranking') ? `${plural(ranked().length, 'site')}, showing up to ${F.int(limit)}.` : DASH; });
dash.draw('ranking-rows', (n) => n.replaceChildren(...(ok('ranking') ? ranked().slice(0, limit) : []).map((r) => {
  const tr = el('tr', {class: 'ot-pick', tabindex: '0', 'data-key': r.site_id}, td(r.facility), td(r.kind), td(r.state), td(r.rank_name), td(num(r.vehicles), 'n'),
    td(num(r.diesel_total, F.d1), 'n'), td(r.best), td(r.second), td(num(r.agreement, F.pct), 'n'));
  tr.addEventListener('click', () => pick(r.site_id, true));
  tr.addEventListener('keydown', (e) => { if (e.key === 'Enter') pick(r.site_id, true); });
  return tr;
})));
document.querySelectorAll('[data-sort]').forEach((b) => b.addEventListener('click', () => {
  sort = {key: b.dataset.sort, up: sort.key === b.dataset.sort ? !sort.up : ['facility', 'kind', 'rank'].includes(b.dataset.sort)};
  document.querySelectorAll('[data-sort]').forEach((o) => o.setAttribute('aria-pressed', String(o === b)));
  dash.draw('ranking-rows');
}));
document.querySelectorAll('#more-rows').forEach((b) => b.addEventListener('click', () => { limit += 50; dash.draw('ranking-rows'); dash.draw('ranking-count'); }));
