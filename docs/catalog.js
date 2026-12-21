'use strict';

const $ = selector => document.querySelector(selector);
const data = window.ICAI_CATALOG_DATA;
const items = data.items;
const byId = new Map(items.map(item => [item.id, item]));
const escapeHTML = value => String(value ?? '').replace(/[&<>"']/g, c =>
  ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' })[c]);

const paths = {
  search: 'M20.5 20.5 16 16 M18 10.5a7.5 7.5 0 1 1-15 0 7.5 7.5 0 1 1 15 0',
  bookmark: 'M6 3h12a1 1 0 0 1 1 1v17l-7-4-7 4V4a1 1 0 0 1 1-1Z',
  moon: 'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  sun: 'M17 12a5 5 0 1 1-10 0 5 5 0 1 1 10 0M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1',
  arrow: 'M4 12h16m-6-6 6 6-6 6', external: 'M5 19 18 6M6 6h12v12',
  left: 'm15 6-6 6 6 6', right: 'm9 6 6 6-6 6', close: 'm6 6 12 12M6 18 18 6',
  menu: 'M3 6h18M3 12h18M3 18h18',
  spark: 'M10 3Q10 13 1 13q9 0 9 9 0-9 9-9-9 0-9-10ZM19 2v6m-3-3h6m-2 12v4m-2-2h4',
  grid: 'M3 3h7v7H3zM14 3h7v7h-7zM3 14h7v7H3zM14 14h7v7h-7z',
  table: 'M3 4h18v16H3zM3 9h18M3 14h18M9 9v11',
  bulb: 'M9 17c0-4-4-4-4-9a7 7 0 0 1 14 0c0 5-4 5-4 9zM10 21h4',
  layers: 'm2 7 10-5 10 5-10 5zM2 12l10 5 10-5M2 17l10 5 10-5',
  play: 'M22 12a10 10 0 1 1-20 0 10 10 0 1 1 20 0M10 8l6 4-6 4z',
  shield: 'M12 2q4 3 8 3v6q0 7-8 11-8-4-8-11V5q4 0 8-3ZM8 12l3 3 5-6',
  star: 'm12 2 3 6.5 7 1-5 5 1 7-6-3.5L6 21.5l1-7-5-5 7-1z',
  case: 'M3 7h18v13H3zM8 7V4h8v3M3 12q9 3 18 0M12 12v3',
  chart: 'M4 3v17h17M9 16v-5m5 5V5m5 11V8',
  file: 'M5 2h10l4 4v16H5zM9 10h6m-6 4h6m-6 4h3',
  tax: 'M4 3h16v19l-4-2-4 2-4-2-4 2zM8 15l8-8M9 8a1 1 0 1 1-2 0 1 1 0 1 1 2 0M17 14a1 1 0 1 1-2 0 1 1 0 1 1 2 0',
  calc: 'M5 2h14v20H5zM8 6h8m-8 5h1m3 0h1m3 0h.1M8 15h1m3 0h1m3 0h.1M8 18h1m3 0h4',
  rupee: 'M6 4h13M6 9h13M8 4c9 0 9 10-1 10l8 7',
  lock: 'M5 10h14v11H5zM8 10V7a4 4 0 0 1 8 0v3M12 14v3',
  book: 'M2 5q6-2 10 1 4-3 10-1v15q-6-2-10 1-4-3-10-1zM12 6v15',
  court: 'M2 8l10-6 10 6zM5 11v6m5-6v6m4-6v6m5-6v6M2 21h20',
  copy: 'M8 8h13v13H8zM16 5V3H3v13h2'
};
function icon(name) {
  return `<svg aria-hidden="true" class="i i-${name}" viewBox="0 0 24 24" fill="none" stroke="currentColor"
    stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round"><path d="${paths[name]}"/></svg>`;
}
document.querySelectorAll('[data-icon]').forEach(el => el.innerHTML = icon(el.dataset.icon));

function updateTheme() {
  const dark = document.documentElement.dataset.theme === 'dark';
  $('#theme').innerHTML = icon(dark ? 'sun' : 'moon');
  $('#theme').setAttribute('aria-label', dark ? 'Use light mode' : 'Use dark mode');
}
updateTheme();
$('#theme').onclick = () => {
  const root = document.documentElement;
  root.dataset.theme = root.dataset.theme === 'dark' ? 'light' : 'dark';
  updateTheme();
  try { localStorage.setItem('icai-theme', root.dataset.theme); } catch {}
};

function toggleMenu(open) {
  $('#menu').setAttribute('aria-expanded', open);
  $('#navigation').classList.toggle('open', open);
}
$('#menu').onclick = () => toggleMenu(!$('#navigation').classList.contains('open'));
document.addEventListener('click', e => { if (!e.target.closest('#menu')) toggleMenu(false); });
document.addEventListener('keydown', e => { if (e.key === 'Escape') toggleMenu(false); });

// Fine contour lines fade out behind the search form.
function contours(mirror) {
  const lines = Array.from({length: 43}, (_, n) => {
    const t = n / 42;
    return `<path d="M-20 ${105 + 280*t} C165 ${90+445*t} 205 ${510-320*t} 600 ${460-95*t}"/>`;
  });
  return `<svg viewBox="0 0 600 500" preserveAspectRatio="none" class="${mirror ? 'mirror' : ''}" fill="none" stroke="currentColor" stroke-width=".85">${lines.join('')}</svg>`;
}
$('.waves').innerHTML = contours(false) + contours(true);

const features = items.filter(x => x.novelty_score === 5);
const stats = [
  ['grid', items.length, 'AI tools', 'all'], ['bulb', data.unique_clusters, 'Unique ideas', 'unique'],
  ['play', data.youtube_count, 'Demo links', 'video'], ['shield', data.offline_ready_count, 'Privacy flags', 'privacy']
];
$('#stats').innerHTML = stats.map(([symbol, count, title, filter]) =>
  `<button data-filter="${filter}">${icon(symbol)} <b>${count}</b> ${title}</button>`).join('');
$('#groups').textContent = `The catalog groups ${items.length} entries into ${data.unique_clusters} ideas by comparing descriptions in the same practice area. “Unique ideas only” shows one matching tool per group. Open a tool to see related entries. Automated grouping can miss similarities or combine different solutions.`;
$('#updated').textContent = 'Last updated ' + new Date(data.generated_at.slice(0, 10)).toLocaleDateString('en-GB',
  { day: 'numeric', month: 'short', year: 'numeric', timeZone: 'UTC' });

const categories = {
  'Practice Management': ['case', 'Practice management', 'blue'],
  'FP&A': ['chart', 'Valuation & advisory', 'green'],
  'Statutory Audit': ['file', 'Financial reporting', 'purple'],
  'GST': ['tax', 'GST & indirect tax', 'green'],
  'Accounting': ['calc', 'Accounting', 'blue'],
  'Tax Audit': ['rupee', 'Income tax', 'orange'],
  'Internal Audit': ['shield', 'Internal audit', 'purple'],
  'Data Privacy': ['lock', 'Data privacy', 'green'],
  'Learning': ['book', 'Learning & research', 'orange'],
  'MCA': ['court', 'Corporate law', 'blue']
};
function category(domain) {
  const key = Object.keys(categories).find(prefix => domain.startsWith(prefix));
  return categories[key] || ['grid', domain, 'blue'];
}
$('#domains').innerHTML = data.domains.map(({name, count}) => {
  const [symbol, , color] = category(name);
  $('#domain').add(new Option(name, name));
  return `<button class="tile ${color}" data-area="${escapeHTML(name)}">
    ${icon(symbol)}<strong>${escapeHTML(name)}</strong><small>${count} tools ${icon('arrow')}</small></button>`;
}).join('');

// Portal use-case IDs, which remain stable when the video index is rebuilt.
const collections = [
  ['Articleship essentials', 'book', [367, 163, 46, 370, 372]],
  ['Small firm toolkit', 'case', [407, 339, 398, 364, 359]],
  ['Statutory audit', 'shield', [404, 416, 370, 405, 391]],
  ['GST practitioners', 'tax', [408, 401, 377, 362, 355]]
];
$('#sets').innerHTML = collections.map(([label, symbol], i) =>
  `<button class="tile" data-set="${i}">${icon(symbol)} ${label} ${icon('arrow')}</button>`).join('');

let saved = new Set();
try {
  saved = new Set(JSON.parse(localStorage.getItem('icai-saved') || '[]'));
} catch {}
const keyFor = x => x.source === 'youtube' ? x.youtube_url : String(x.id);
const selected = new Set();
let setIndex = null;
let view = 'cards';
let limit = 24;
let offset = 0;
const dialog = $('dialog');

function updateSaved() {
  const count = items.filter(x => saved.has(keyFor(x))).length;
  $('#saved b').hidden = !count;
  $('#saved b').textContent = count;
  document.querySelectorAll('[data-save]').forEach(button => {
    const x = byId.get(+button.dataset.save);
    button.setAttribute('aria-pressed', saved.has(keyFor(x)));
  });
}
function bookmark(x) {
  return `<button class="icon save" data-save="${x.id}" aria-pressed="${saved.has(keyFor(x))}"
    aria-label="Save ${escapeHTML(x.project_name)}">${icon('bookmark')}</button>`;
}
function compareToggle(x) {
  return `<label class="choose"><input type="checkbox" data-compare="${x.id}" aria-label="Compare ${escapeHTML(x.project_name)}"
    ${selected.has(x.id) ? 'checked' : ''}>Compare</label>`;
}
function updateCompare() {
  $('#compare').textContent = `Compare (${selected.size}/3)`;
  $('#compare').disabled = selected.size === 0;
  document.querySelectorAll('[data-compare]').forEach(el => {
    el.checked = selected.has(+el.dataset.compare);
    el.disabled = !el.checked && selected.size >= 3;
  });
}
function score(x) {
  return `<span class="score" title="AI estimate of originality">${icon('star')} ${x.novelty_score}/5 <span>Novelty</span></span>`;
}
function sources(x, compact = false) {
  const link = (url, label, symbol) => url.startsWith('https://') ?
    `<a href="${escapeHTML(url)}" target="_blank" rel="noopener">${icon(symbol)}${label}</a>` : '';
  const demo = link(x.youtube_url, 'Watch demo', 'play');
  const portal = link(x.portal_url, 'ICAI portal', 'external');
  return compact ? demo || portal : demo + portal;
}
function titleLink(x) {
  return `<a class="title" href="#tool=${x.id}">${escapeHTML(x.project_name)}</a>`;
}
const highlights = {
  417: 'Find missed billing and revenue leaks by matching contracts to invoices and Ind AS 115 schedules.',
  416: 'Map ledgers, reclassify statements and prepare Ind AS 118 disclosures on your desktop.',
  408: 'Prepare GST returns in bulk and collect reports and notices across clients from one console.'
};
function card(x, featured = false) {
  const [symbol, label, color] = category(x.domain);
  const art = x.domain.startsWith('GST') ? 'gst' : ['lock', 'shield', 'calc'].includes(symbol) ? 'guard' : 'report';
  const banner = featured ? `<div class="art"><img src="${art}.svg" alt="">${score(x)}${bookmark(x)}</div>` : '';
  return `<article class="card ${color}">
    ${banner}
    <div class="copy">
      <div class="meta"><span class="category" title="${escapeHTML(x.domain)}">${icon(symbol)}${escapeHTML(label)}</span>
        ${featured ? '' : score(x) + bookmark(x)}</div>
      <h3>${titleLink(x)}</h3>
      <p>${escapeHTML(highlights[x.id] || x.unique_idea)}</p>
      ${featured ? '' : `<small>${escapeHTML(x.author.replace(/^Author\s*:\s*/i,''))}${x.offline_ready ? ' · Privacy features reported' : ''}</small>`}
      <div class="links">${sources(x, true)}
        <a href="#tool=${x.id}">How it works ${icon('arrow')}</a>${compareToggle(x)}</div>
    </div>
  </article>`;
}
function renderFeatures() {
  $('#picks').innerHTML = [0,1,2].slice(0, features.length).map(i =>
    card(features[(offset+i) % features.length], true)).join('');
  updateCompare();
}
document.querySelectorAll('[data-step]').forEach(btn => btn.onclick = () => {
  const count = [...$('#picks').children].filter(c => c.offsetWidth).length;
  offset = (offset + Number(btn.dataset.step)*count + features.length) % features.length;
  renderFeatures();
});

function normalise(text) {
  return text.toLowerCase().replace(/gstr[\s-]*(\d)/g, 'gstr$1')
    .replace(/reconcil\w*/g, 'reconcile').replace(/[^a-z0-9\u0900-\u097f]+/g, ' ').trim();
}
const index = items.map(x => ({
  x,
  title: normalise(x.project_name),
  body: normalise([x.project_name, x.original_title, x.domain, x.core_problem, x.unique_idea,
    x.inputs, x.outputs, x.target_user, x.author, ...x.tech_stack].join(' ')),
  date: Date.parse(x.published_date) || 0
}));
function matches() {
  const phrase = normalise($('#q').value);
  const words = phrase.split(' ').filter(w => !/^(i|want|need|to|the|a|with|my|how|can|do|for|an|automate|help|me|find|tools?|please|and|of|is)$/.test(w));
  const terms = words.length ? words : [phrase];
  const set = setIndex === null ? null : collections[setIndex][2];
  const ranked = [];
  for (const {x, title, body, date} of index) {
    if ((set && !set.includes(x.id)) || ($('#domain').value && x.domain !== $('#domain').value)
        || ($('#bookmarks').checked && !saved.has(keyFor(x))) || ($('#video').checked && !x.youtube_url)
        || ($('#privacy').checked && !x.offline_ready) || x.novelty_score < +$('#novelty').value
        || !terms.every(w => body.includes(w))) continue;
    const relevance = phrase ? (title === phrase ? 100 : 0) + (title.includes(phrase) ? 20 : 0)
      + (body.includes(phrase) ? 5 : 0) + terms.filter(w => title.includes(w)).length : 0;
    ranked.push({x, date, relevance, size: x.cluster_size, novelty: x.novelty_score});
  }
  const sort = $('#sort').value;
  const order = (a,b) => b[sort]-a[sort] || b.date-a.date || b.novelty-a.novelty;
  if (!$('#unique').checked) return ranked.sort(order).map(row => row.x);
  const groups = new Map();
  for (const row of ranked.sort(order)) {
    const key = row.x.cluster_id;
    if (!groups.has(key) || row.x.is_unique_rep) groups.set(key, row);
  }
  return [...groups.values()].sort(order).map(row => row.x);
}

function table(rows) {
  return `<div class="scroll"><table>
    <thead><tr><th>Tool</th><th>Practice area</th><th>Novelty</th><th>Privacy features</th><th>Sources</th><th>Shortlist</th></tr></thead>
    <tbody>${rows.map(x => `<tr><td>${titleLink(x)}<small>${escapeHTML(x.author)}</small></td>
      <td>${escapeHTML(x.domain)}</td><td>${score(x)}</td><td>${x.offline_ready ? 'Reported' : 'Unknown'}</td>
      <td>${sources(x)}</td><td>${bookmark(x)}${compareToggle(x)}</td></tr>`).join('')}</tbody></table></div>`;
}
function render(reset = true) {
  if (reset) limit = 24;
  const list = matches();
  const rows = list.slice(0,limit);
  $('#resultsTitle').textContent = setIndex !== null ? collections[setIndex][0] :
    $('#bookmarks').checked ? 'Saved tools' : $('#novelty').value === '5' ? 'Featured tools' : 'All tools';
  $('#summary').textContent = `Showing ${rows.length} of ${list.length} ${$('#unique').checked ? 'ideas' : 'tools'}`;
  $('#results').className = view === 'cards' ? 'grid' : '';
  $('#results').innerHTML = rows.length ? (view === 'table' ? table(rows) : rows.map(x => card(x)).join('')) :
    `<div class="empty">${$('#bookmarks').checked && !saved.size ?
      'No saved tools yet. Use the bookmark on a tool to save it here.' :
      'No matches. Try fewer keywords or clear your filters.'}</div>`;
  $('#more').hidden = rows.length >= list.length;
  updateCompare();
}
function browse({query = '', area = '', flag, set = null, featured = false} = {}) {
  $('#filters').reset();
  $('#query').value = $('#q').value = query;
  $('#domain').value = area;
  setIndex = set;
  if (flag && flag !== 'all') $('#'+flag).checked = true;
  if (featured) $('#novelty').value = '5';
  render();
  if (location.hash !== '#catalog') location.hash = 'catalog';
  $('#catalog').scrollIntoView();
  $('#resultsTitle').focus({preventScroll:true});
}
const narrow = matchMedia('(max-width: 650px)');
function searchHint() {
  $('#query').placeholder = narrow.matches ? 'Find a tool or task' : 'What accounting problem are you trying to solve?';
}
searchHint();
narrow.addEventListener('change', searchHint);
$('#search').onsubmit = e => { e.preventDefault(); browse({query: $('#query').value}); };
$('#filters').onsubmit = e => e.preventDefault();
$('#filters').oninput = () => { $('#query').value = $('#q').value; render(); };
$('#clearFilters').onclick = () => browse();
$('#saved').onclick = () => browse({flag:'bookmarks'});
$('#allFeatured').onclick = () => browse({featured:true});
$('#navigation a[href="#catalog"]').onclick = e => { e.preventDefault(); browse(); };
$('#more').onclick = () => { limit += 24; render(false); };
document.addEventListener('click', e => {
  const button = e.target.closest('button');
  if (!button) return;
  const d = button.dataset;
  if (button.closest('.popular')) browse({query:button.textContent});
  if (d.area) browse({area:d.area});
  if (d.filter) browse({flag:d.filter});
  if (d.set) browse({set:+d.set});
  if (d.view) {
    view = d.view;
    document.querySelectorAll('[data-view]').forEach(b => b.setAttribute('aria-pressed', b.dataset.view === view));
    render(false);
  }
  if (d.save) {
    const key = keyFor(byId.get(+d.save));
    if (saved.has(key)) saved.delete(key);
    else saved.add(key);
    try { localStorage.setItem('icai-saved', JSON.stringify([...saved])); } catch {}
    if ($('#bookmarks').checked) render(false);
    updateSaved();
  }
});
document.addEventListener('change', e => {
  if (!e.target.matches('[data-compare]')) return;
  const id = +e.target.dataset.compare;
  if (e.target.checked) selected.add(id);
  else selected.delete(id);
  updateCompare();
  if (dialog.open && $('#comparison')) compare();
});

function showPanel(title, html) {
  $('#panel').innerHTML = `<div class="heading"><h2 id="dialogTitle">${escapeHTML(title)}</h2>
    <button class="icon" aria-label="Close" id="close">${icon('close')}</button></div>${html}`;
  $('#close').onclick = () => dialog.close();
  if (!dialog.open) dialog.showModal();
  dialog.scrollTop = 0;
  $('#close').focus({preventScroll:true});
  updateCompare();
}
function compare() {
  const tools = [...selected].map(id => byId.get(id));
  if (!tools.length) return dialog.close();
  const fields = [
    ['Audience', x => x.target_user], ['Problem', x => x.core_problem],
    ['Approach', x => x.unique_idea], ['Inputs', x => x.inputs], ['Outputs', x => x.outputs],
    ['Technology', x => x.tech_stack.join(', ')], ['Privacy features', x => x.offline_ready ? 'Reported, unverified' : 'Unknown'],
    ['Novelty', x => x.novelty_score + '/5']
  ];
  showPanel('Compare tools', `<div class="scroll" id="comparison"><table><thead><tr><th>Tool</th>
    ${tools.map(x => `<th>${titleLink(x)}${compareToggle(x)}</th>`).join('')}</tr></thead>
    <tbody>${fields.map(([label, value]) => `<tr><th>${label}</th>${tools.map(x => `<td>${escapeHTML(value(x) || 'Not listed')}</td>`).join('')}</tr>`).join('')}
    <tr><th>Sources</th>${tools.map(x => `<td>${sources(x)}</td>`).join('')}</tr></tbody></table></div>
    <button class="btn" id="clearCompare">Clear comparison</button>`);
  $('#clearCompare').onclick = () => { selected.clear(); updateCompare(); dialog.close(); };
}
$('#compare').onclick = compare;
function details(x) {
  const related = items.filter(y => y.cluster_id === x.cluster_id && y.id !== x.id);
  const videoId = x.youtube_url.match(/[?&]v=([\w-]{11})/);
  const thumbnail = videoId && navigator.onLine ? `<a class="thumb" href="${escapeHTML(x.youtube_url)}" target="_blank" rel="noopener">
    <img alt="Watch demo on YouTube" referrerpolicy="no-referrer" src="https://i.ytimg.com/vi/${videoId[1]}/mqdefault.jpg">${icon('play')}</a>` : '';
  const workflow = [['Bottleneck', x.core_problem], ['Inputs', x.inputs], ['How it works', x.unique_idea],
    ['Technology', x.tech_stack.join(', ')], ['Outputs', x.outputs],
    ['Privacy', x.offline_ready ? 'Local processing or privacy measures reported. Confirm data handling with the creator.' : 'Data handling is unknown.']];
  showPanel(x.project_name, `<p>${escapeHTML([x.author.replace(/^Author\s*:\s*/i,''),x.published_date,x.domain].filter(Boolean).join(' · '))}</p>
    <div class="links">${score(x)}${bookmark(x)}${compareToggle(x)}<button class="link" id="share">${icon('copy')} Copy link</button></div>
    ${thumbnail}<p>Built for <strong>${escapeHTML(x.target_user)}</strong></p>
    <div class="links">${sources(x)}</div>
    <p class="note">${x.youtube_url ? 'Video demo' : 'Portal listing'} · Product availability unverified</p>
    <dl>${workflow.map(([name, text]) => `<dt>${name}</dt><dd>${escapeHTML(text || 'Not listed')}</dd>`).join('')}</dl>
    ${related.length ? `<h3>Similar tools</h3><div class="related">${related.map(titleLink).join('')}</div>` : ''}`);
  if ($('.thumb img')) $('.thumb img').onerror = e => e.target.parentNode.remove();
  $('#share').onclick = async e => {
    const btn = e.currentTarget;
    try { await navigator.clipboard.writeText(location.href); btn.textContent = 'Copied'; }
    catch { window.prompt('Copy this tool link', location.href); }
  };
}
let previousHash = '';
function route() {
  const hash = location.hash;
  const match = hash.match(/^#tool=(\d+)$/);
  const tool = match && byId.get(+match[1]);
  if (tool) return details(tool);
  if (dialog.open) dialog.close();
  if (hash === '#architecture') return location.replace('architecture.html');
  previousHash = hash;
  document.querySelectorAll('nav a').forEach(a => {
    if (a.hash === (hash || '#top')) a.setAttribute('aria-current','location');
    else a.removeAttribute('aria-current');
  });
}
dialog.onclick = e => { if (e.target === dialog) dialog.close(); };
dialog.onclose = () => {
  if (location.hash.startsWith('#tool=')) history.replaceState(null,'',previousHash || location.href.split('#')[0]);
};
window.addEventListener('hashchange', route);
renderFeatures();
render();
updateSaved();
route();
