const T = new URLSearchParams(location.search).get('t') || '', $ = (q, e = document) => e.querySelector(q), main = $('#main'), APP = document.title;
const BARS = ['#f2f2f2', '#e8d21d', '#1fc4c9', '#22b14c', '#c93fc0', '#d3261e', '#2538c4'];
const LANG = { '': 'Find out by itself', en: 'English', hu: 'Hungarian', de: 'German', fr: 'French', es: 'Spanish', it: 'Italian', pt: 'Portuguese', nl: 'Dutch', pl: 'Polish', cs: 'Czech', sk: 'Slovak', ro: 'Romanian', hr: 'Croatian', sr: 'Serbian', uk: 'Ukrainian' };
const MODELS = { '': 'The best one for this PC', small: 'Small, 0.5 GB, quick', turbo: 'Turbo, 1.6 GB, good', 'large-v3': 'Large, 3.1 GB, slow without a strong card' };
const esc = s => String(s).replace(/[&<>"']/g, c => `&#${c.charCodeAt(0)};`), url = p => `${p}?t=${encodeURIComponent(T)}`, many = (n, w) => `${n} ${w}${n === 1 ? '' : 's'}`;
const clock = s => { s = Math.max(0, Math.floor(s)); const h = Math.floor(s / 3600), p = x => String(x).padStart(2, '0'); return (h ? h + ':' + p(Math.floor(s / 60) % 60) : Math.floor(s / 60)) + ':' + p(s % 60); };
const tm = s => { const ms = Math.round(s * 1000), h = Math.floor(ms / 3600000), p = (x, n = 2) => String(x).padStart(n, '0'); return (h ? h + ':' : '') + `${h ? p(Math.floor(ms / 60000) % 60) : Math.floor(ms / 60000)}:${p(Math.floor(ms / 1000) % 60)}.${p(ms % 1000, 3)}`; };
const secs = t => { const m = /^\s*(?:(\d+):)?(\d+):(\d{1,2})(?:[.,](\d{1,3}))?\s*$/.exec(t); if (!m) throw new Error('Write the time like 1:23.4'); return (+m[1] || 0) * 3600 + +m[2] * 60 + +m[3] + +`0.${m[4] || 0}`; };
const masked = t => t.replace(/\*([^*]+)\*/g, (_, w) => w.replace(/[\p{L}\p{N}_]+/gu, x => x[0] + '*'.repeat(x.length - 1)));
const busy = f => ['waiting', 'preparing', 'listening', 'making'].includes(f.state);
let view = 0, F = null, E = null, S = null, quiet, snd = null;

async function api(path, body, method) {
  let r;
  try { r = await fetch('/api' + path, { method: method || (body ? 'POST' : 'GET'), headers: { 'x-token': T, 'content-type': 'application/json' }, body: body ? JSON.stringify(body) : undefined }); }
  catch { throw new Error('The program is not running any more. Start it again.'); }
  const d = await r.json().catch(() => ({})); if (!r.ok) throw new Error(typeof d.detail === 'string' ? d.detail : 'That did not work.'); return d;
}
function say(t) { $('#live').textContent = t; clearTimeout(quiet); quiet = setTimeout(() => { $('#live').textContent = ''; }, 7000); }
const safe = async f => { try { return await f(); } catch (e) { if ($('#dlg').open) $('#dlg').close(); say(e.message); } };
function dialog(html) { const d = $('#dlg'); d.innerHTML = html; if (!d.open) d.showModal(); }
const at = () => '/files/' + encodeURIComponent(F.id);

/* ---- the list */
const state = f => busy(f) ? (f.state === 'waiting' ? 'Waiting for its turn' : `${f.step}, ${Math.round(f.progress * 100)}%`) : f.message || (f.made ? 'Clean copy made' : f.count ? `${many(f.count, 'line')}, ${many(f.found, 'swear word')}, ${many(f.bleeps, 'bleep')}` : 'No subtitles yet');
async function start(id) {
  F = E = null; $('#where').textContent = ''; document.title = APP;
  main.innerHTML = `<div class="start"><div class="drop"><h1>Swear first, bleep later</h1><p>Add a video or a sound file. It writes the subtitles, marks the swear words, and you decide which ones get the bleep. Everything stays on this computer.</p>
    <div class="acts" id="picks" hidden><button class="btn main" data-do="files">Choose files</button><button class="btn" data-do="folder">Choose a folder</button></div>
    <form class="path" data-form="path"><label for="p">Path of a file or a folder</label><input type="text" id="p" name="p" autocomplete="off" spellcheck="false"><button class="btn main" id="add">Add it</button></form></div>
    <div id="bad" class="say bad" role="alert" hidden></div><section aria-labelledby="l"><h2 id="l">Your files</h2><div id="list"><p class="muted">Loading the list</p></div></section><section aria-labelledby="w"><h2 id="w">For all files</h2><form id="own" class="own"></form></section></div>`;
  hasWindow(); safe(async () => { S = await api('/settings'); if (id === view) settings(); }); let last = '';
  while (id === view) {
    try {
      const L = await api('/files'); if (id !== view) return; const now = JSON.stringify(L);
      if (now !== last) { last = now; const had = document.activeElement?.dataset?.id; $('#list').innerHTML = L.length ? `<ul class="list">${L.map(f => `<li><div><a href="#/f/${encodeURIComponent(f.id)}">${esc(f.name)}</a><p class="small muted">${clock(f.seconds)}, ${esc(state(f))}</p></div><button class="btn" data-do="remove" data-id="${esc(f.id)}" data-name="${esc(f.name)}" aria-label="Remove ${esc(f.name)} from the list" ${busy(f) ? 'disabled' : ''}>Remove</button></li>`).join('')}</ul>` : '<p class="muted">Nothing here yet. Add a file above. The original is only read, never changed.</p>'; if (had) $(`[data-id="${CSS.escape(had)}"]`)?.focus(); }
    } catch (e) { if (id !== view) return; $('#list').innerHTML = `<p class="say bad">${esc(e.message)}</p>`; last = ''; }
    await new Promise(r => setTimeout(r, 1000));
  }
}
function settings() {
  const s = S.settings, pads = { 0: 'Exactly on the word', .1: 'A little wider', .2: 'Wide', .3: 'Very wide' }; if (!(s.pad in pads)) pads[s.pad] = `${s.pad} seconds wider`;
  $('#own').innerHTML = `<div><label class="top-l" for="more">Also swear words</label><input type="text" id="more" name="more" value="${esc(s.more)}" autocomplete="off" spellcheck="false" aria-describedby="more-h"><p class="small muted" id="more-h">Words with a comma between them. A star at the end takes every ending: scheiß*</p></div>
    <div><label class="top-l" for="fine">Never mark these</label><input type="text" id="fine" name="fine" value="${esc(s.fine)}" autocomplete="off" spellcheck="false" aria-describedby="fine-h"><p class="small muted" id="fine-h">English and Hungarian swear words are known already.</p></div>
    <fieldset><legend>Sound over the word</legend><label class="tick"><input type="radio" name="sound" value="beep" ${s.sound === 'beep' ? 'checked' : ''}>Bleep</label><label class="tick"><input type="radio" name="sound" value="silence" ${s.sound === 'silence' ? 'checked' : ''}>Silence</label></fieldset>
    <div><label class="top-l" for="pad">How much it covers</label><select id="pad" name="pad">${Object.entries(pads).sort((a, b) => a[0] - b[0]).map(([k, t]) => `<option value="${k}" ${+k === s.pad ? 'selected' : ''}>${t}</option>`).join('')}</select></div>
    <div><label class="top-l" for="model">Speech model</label><select id="model" name="model" ${S.speech ? '' : 'disabled'}>${Object.entries(MODELS).map(([k, t]) => `<option value="${k}" ${k === s.model ? 'selected' : ''}>${t}</option>`).join('')}</select><p class="small muted">${!S.speech ? 'The speech part is not installed. You can still load .srt files or type.' : S.here ? 'It is on this PC already.' : `${S.size} GB are downloaded once, the first time you use it.`}</p></div>`;
}
async function addThem(ps) {
  if (!ps?.length) return; if (location.hash.length > 2) { location.hash = '#/'; await new Promise(r => setTimeout(r, 60)); }
  const r = await api('/files', { paths: ps }), b = $('#bad'); if (b) { b.hidden = !r.problems.length; b.textContent = r.problems.join(' '); }
  if (r.new.length) { if ($('#p')) $('#p').value = ''; if (r.new.length === 1 && !r.problems.length) location.hash = '#/f/' + encodeURIComponent(r.new[0]); else say(`${many(r.new.length, 'file')} added.`); }
}
window.addPaths = ps => safe(() => addThem(ps));
const hasWindow = () => { if (window.pywebview?.api && $('#picks')) { $('#picks').hidden = false; $('#add').classList.remove('main'); } };

/* ---- one file */
async function open(name, id) {
  main.innerHTML = '<p class="muted">Opening the file</p>'; F = E = null; let made = null, known = false;
  try { S = await api('/settings'); } catch {}
  while (id === view) {
    try {
      if (!F || busy(F)) {
        const f = await api('/files/' + encodeURIComponent(name)); if (id !== view) return; F = f; document.title = `${f.name}, ${APP}`; $('#where').textContent = f.name;
        if (busy(f) || !f.playable) { E = null; if (!$('#wn')) wait(); waiting(); if (!busy(f)) return; } else { if (!E) desk(); if (known && F.made && F.made.folder !== made?.folder) say('The clean copy is ready.'); made = F.made; known = true; }
      }
    } catch (e) { if (id !== view) return; main.innerHTML = `<p class="say bad">${esc(e.message)}</p><a class="btn" href="#/">Back to your files</a>`; return; }
    await new Promise(r => setTimeout(r, 500));
  }
}
function wait() { main.innerHTML = '<div class="wait"><h1 id="wn"></h1><p id="ws" role="status"></p><progress id="wp" max="1" aria-label="Progress"></progress><div class="acts"><button class="btn" data-do="stop" id="wb">Stop</button><a class="btn" href="#/">Back to your files</a></div></div>'; $('#wn').textContent = F.name; }
function waiting() { const on = busy(F); $('#ws').textContent = on ? state(F) : F.message || 'The original is not there any more.'; $('#wp').hidden = $('#wb').hidden = !on; $('#wp').value = F.progress; }
const begin = f => { F = { ...F, ...f, state: 'waiting' }; E = null; wait(); waiting(); };
const langs = () => Object.entries(LANG).map(([k, t]) => `<option value="${k}" ${k === (F.count ? F.lang : '') ? 'selected' : ''}>${t}</option>`).join('');
function desk() {
  E = { lines: F.lines, hand: F.hand, marks: F.marks, undo: [], cur: -1, ask: 0 }; const m = F.made;
  main.innerHTML = `${F.message ? `<p class="say ${F.message === 'Stopped.' ? '' : 'bad'}">${esc(F.message)}</p>` : ''}<div class="desk"><section class="look" aria-label="Player and bleeps">
    <div class="screen ${F.w ? '' : 'ear'}" ${F.w ? `style="--shape:${F.w} / ${F.h}"` : ''}><video id="v" controls preload="auto" src="${url('/api' + at() + '/play')}"></video><div id="cap"></div></div>
    <canvas id="strip" tabindex="0" role="slider" aria-label="Place in the file" aria-valuemin="0" aria-valuemax="${Math.round(F.seconds)}" aria-valuenow="0"></canvas>
    <div class="found" id="sw"></div><div class="found hand" id="ha"></div>
    <div class="done"><h2>Clean copy</h2><label class="tick"><input type="checkbox" id="mask" checked>Write f*** in the subtitles</label>${F.w ? '<label class="tick"><input type="checkbox" id="burn">Put the subtitles into the picture</label>' : ''}${F.tracks > 1 ? `<p class="small">This file has ${F.tracks} sound tracks. The copy gets only the first one, so nothing slips through on another.</p>` : ''}
      <div class="acts"><button class="btn main" data-do="make">Make the clean copy</button>${m ? '<button class="btn" data-do="show">Open the folder</button>' : ''}</div>${m ? `<p class="small">Last one: ${esc(m.file)}, ${many(m.bleeps, 'bleep')}, in<br>${esc(m.folder)}</p>` : ''}</div></section>
    <section aria-labelledby="sh"><div class="head"><h2 id="sh">Subtitles</h2><div class="acts"><button class="btn" data-do="undo" id="un" disabled>Undo</button><button class="btn" data-do="line">New line here</button></div></div>
    <div class="tools"><div class="acts"><select id="lang" aria-label="Language that is spoken">${langs()}</select><button class="btn ${F.count ? '' : 'main'}" data-do="${F.count ? 'again' : 'listen'}" ${S?.speech ? '' : 'disabled'}>${F.count ? 'Write them again' : 'Write the subtitles'}</button><label class="btn">Load an .srt file<input type="file" id="srt" accept=".srt" class="skip"></label></div>
      ${S && !S.speech ? '<p class="small muted">The speech part is not installed, so load an .srt file or type the lines.</p>' : S && !S.here && !F.count ? `<p class="small muted">The first time, a speech model of ${S.size} GB is downloaded. After that it works without the internet.</p>` : ''}
      <form data-form="swap"><div><label for="fr">Find</label><input type="text" id="fr" name="p" autocomplete="off"></div><div><label for="to">Replace with</label><input type="text" id="to" autocomplete="off"></div><button class="btn">Replace all</button></form></div>
    <ul class="lines" id="sl"></ul></section></div>`;
  draw(); watch();
}
function draw() {
  $('#sl').innerHTML = E.lines.map((l, i) => `<li data-l="${i}"><div class="tm"><input type="text" aria-label="Start of line ${i + 1}" data-t="0" value="${tm(l[0])}"><input type="text" aria-label="End of line ${i + 1}" data-t="1" value="${tm(l[1])}"></div><textarea rows="2" aria-label="Line ${i + 1}">${esc(l[2])}</textarea><div class="acts"><button class="link" data-do="bleep">Bleep the word</button><button class="link" data-do="split">Split</button>${i + 1 < E.lines.length ? '<button class="link" data-do="join">Join with next</button>' : ''}<button class="link" data-do="delline">Delete</button></div></li>`).join('') || '<li class="none">No subtitles yet. Let the program write them, load an .srt file, or play and press “New line here”.</li>';
  found();
}
function found() {
  const m = E.marks, open = m.filter(x => !x.bleep).length; $('#un').disabled = !E.undo.length; document.querySelectorAll('#sl [data-l]').forEach(li => li.classList.toggle('flag', m.some(x => x.line === +li.dataset.l && !x.bleep)));
  $('#sw').innerHTML = `<div class="head"><h2>${m.length ? `${many(m.length, 'word')}, ${m.length - open} bleeped` : 'No swear words found'}</h2>${open ? '<button class="btn main" data-do="all">Bleep all</button>' : ''}</div>${m.length ? `<ul>${m.map((x, k) => `<li class="${x.bleep ? 'off' : 'open'}"><button class="jump" data-do="hear" data-at="${x.start}"><b>${esc(x.text)}</b><span class="small">${clock(x.start)}, ${x.bleep ? 'bleeped' : 'can be heard'}</span></button><button class="link" data-do="mark" data-k="${k}" aria-label="${x.bleep ? 'Take the bleep off' : 'Bleep'} ${esc(x.text)}, ${clock(x.start)}">${x.bleep ? 'Take off' : 'Bleep'}</button></li>`).join('')}</ul>` : '<p class="small muted">For any other word, put the cursor into it and press “Bleep the word”.</p>'}`;
  $('#ha').innerHTML = `<div class="head"><h2>Bleeps by hand</h2><button class="btn" data-do="hand">Bleep here</button></div>${E.hand.length ? `<ul>${E.hand.map((h, k) => `<li><input type="text" data-h="${k}" data-t="0" aria-label="Start of bleep ${k + 1}" value="${tm(h[0])}"><input type="text" data-h="${k}" data-t="1" aria-label="End of bleep ${k + 1}" value="${tm(h[1])}"><button class="link" data-do="hear" data-at="${h[0]}">Listen</button><button class="link" data-do="delhand" data-k="${k}">Delete</button></li>`).join('')}</ul>` : '<p class="small muted">For a noise, a name, or a word that is not in the subtitles. It covers half a second, then set it exactly.</p>'}`;
}

/* ---- changes: every one is kept at once, and can be undone */
const snap = () => { E.undo.push(JSON.stringify([E.lines, E.hand])); if (E.undo.length > 100) E.undo.shift(); $('#un').disabled = false; };
function save(now) {
  const e = E; clearTimeout(e.timer); e.timer = 0;
  const go = async () => { e.timer = 0; const k = ++e.ask, d = await api(at() + '/lines', { lines: e.lines, hand: e.hand }, 'PUT').catch(x => { throw new Error('Not saved: ' + x.message); }); if (k !== e.ask || e.timer || E !== e) return; if (d.lines.length === e.lines.length) d.lines.forEach((l, i) => { e.lines[i][0] = l[0]; e.lines[i][1] = l[1]; }); e.hand = d.hand; e.marks = d.marks;
    document.querySelectorAll('#sl [data-t]').forEach(x => { const l = E.lines[x.closest('li').dataset.l]; if (l && x !== document.activeElement) x.value = tm(l[x.dataset.t]); }); if (!$('#ha').contains(document.activeElement) || document.activeElement.matches('button')) found(); };
  if (now) return go(); e.timer = setTimeout(() => safe(go), 500);
}
async function edit(f, focus) { snap(); f(E.lines); E.lines.sort((a, b) => a[0] - b[0]); draw(); if (focus !== undefined) focusLine(focus); return save(true); }
function focusLine(i, seek = true) { const t = $(`#sl [data-l="${i}"] textarea`); if (!t) return; E.still = !seek; t.focus({ preventScroll: true }); t.scrollIntoView({ block: 'nearest' }); E.still = false; }
function star(l, a, b) { const t = E.lines[l][2], on = [...t.matchAll(/\*([^*]+)\*/g)].find(m => m.index < a + 1 && m.index + m[0].length > a); return on ? t.slice(0, on.index) + on[1] + t.slice(on.index + on[0].length) : t.slice(0, a) + '*' + t.slice(a, b) + '*' + t.slice(b); }

/* ---- the picture shows the line; the bleep lies over the muted voice, as in the clean copy */
function watch() {
  const v = $('#v'), e = E, c = $('#strip'), g = c.getContext('2d');
  v.addEventListener('play', () => { if (snd?.v !== v) { snd?.x.close(); const x = new AudioContext(), voice = x.createGain(), tone = x.createGain(), o = x.createOscillator(); x.createMediaElementSource(v).connect(voice).connect(x.destination); o.frequency.value = 1000; tone.gain.value = 0; o.connect(tone).connect(x.destination); o.start(); snd = { v, x, voice, tone }; } snd.x.resume(); });
  v.addEventListener('error', () => say('The original is not there any more. Put it back, or connect its disk.'));
  const seek = m => { const r = c.getBoundingClientRect(); v.currentTime = Math.max(0, Math.min(1, (m.clientX - r.left) / r.width)) * F.seconds; };
  c.onpointerdown = m => { c.setPointerCapture(m.pointerId); seek(m); c.onpointermove = seek; }; c.onpointerup = c.onpointercancel = () => { c.onpointermove = null; };
  c.onkeydown = k => { const d = { ArrowLeft: -1, ArrowRight: 1, ArrowDown: -1, ArrowUp: 1, PageDown: -10, PageUp: 10, Home: -1e9, End: 1e9 }[k.key]; if (d) { k.preventDefault(); v.currentTime = Math.max(0, Math.min(F.seconds, v.currentTime + d)); } };
  (function look() {
    if (E !== e || !v.isConnected) return; const t = v.currentTime, i = e.lines.findIndex(l => l[0] <= t && t < l[1]), text = i < 0 ? '' : masked(e.lines[i][2]), now = $('#cap'); if (now.textContent !== text) now.textContent = text;
    if (i !== e.at) { document.querySelectorAll('#sl .on').forEach(x => x.classList.remove('on')); const li = $(`#sl [data-l="${i}"]`); li?.classList.add('on'); if (li && !v.paused && !$('#sl').contains(document.activeElement)) li.scrollIntoView({ block: 'nearest' }); e.at = i; }
    const on = [...e.marks.filter(m => m.bleep).map(m => [m.start, m.end]), ...e.hand], b = !v.paused && on.some(r => r[0] <= t && t < r[1]); if (snd?.v === v) { snd.voice.gain.value = b ? 0 : 1; snd.tone.gain.value = b && !v.muted && S?.settings.sound !== 'silence' ? .11 * v.volume : 0; } e.tone = b;
    const q = devicePixelRatio || 1, w = Math.round(c.clientWidth * q), h = Math.round(c.clientHeight * q); if (c.width !== w || c.height !== h) { c.width = w; c.height = h; } g.clearRect(0, 0, w, h); const x = s => s / F.seconds * w;
    g.fillStyle = '#5d6467'; for (const l of e.lines) g.fillRect(x(l[0]), h * .42, Math.max(1, x(l[1] - l[0]) - q), h * .16); g.fillStyle = '#ffe04a'; for (const m of e.marks) if (!m.bleep) g.fillRect(x(m.start), h * .2, Math.max(3 * q, x(m.end - m.start)), h * .6);
    for (const [a, z] of on) { const n = Math.max(7 * q, x(z - a)); BARS.forEach((k, j) => { g.fillStyle = k; g.fillRect(x(a) + n * j / 7, 0, n / 7 + .5, h); }); } g.fillStyle = '#fff'; g.fillRect(Math.min(w - 2 * q, x(t)), 0, 2 * q, h); const s = String(Math.round(t)); if (c.getAttribute('aria-valuenow') !== s) { c.setAttribute('aria-valuenow', s); c.setAttribute('aria-valuetext', clock(t)); }
    requestAnimationFrame(look);
  })();
}

/* ---- what can be pressed */
const lineOf = e => +e.closest('[data-l]').dataset.l, box = e => e.closest('li').querySelector('textarea');
const DO = {
  async files() { await addThem(await window.pywebview.api.pick_files()); }, async folder() { await addThem(await window.pywebview.api.pick_folder()); },
  remove(b) { dialog(`<h2 id="dlg-t">Remove “${esc(b.dataset.name)}”?</h2><p>Its subtitles and bleeps in this program are deleted. The original and the clean copies stay where they are.</p><div class="acts"><button class="btn main" data-do="remove2" data-id="${esc(b.dataset.id)}">Remove it</button><button class="btn" data-do="close">Keep it</button></div>`); },
  async remove2(b) { $('#dlg').close(); await api('/files/' + encodeURIComponent(b.dataset.id), null, 'DELETE'); say('Removed from the list.'); }, close() { $('#dlg').close(); },
  async stop() { await api(at() + '/stop', {}); },
  async listen() { if (E.timer) await save(true); const lang = $('#lang').value; $('#v').pause(); begin(await api(at() + '/listen', { lang })); },
  again() { dialog('<h2 id="dlg-t">Write the subtitles again?</h2><p>The lines you have now, with your corrections and bleeps in them, are replaced. Bleeps by hand stay.</p><div class="acts"><button class="btn main" data-do="again2">Write them again</button><button class="btn" data-do="close">Keep my lines</button></div>'); }, async again2() { $('#dlg').close(); await DO.listen(); },
  async make() { await save(true); $('#v').pause(); begin(await api(at() + '/make', { burn: !!$('#burn')?.checked, mask: $('#mask').checked })); }, async show() { await api(at() + '/open', {}); },
  undo() { if (!E.undo.length) return; [E.lines, E.hand] = JSON.parse(E.undo.pop()); E.typed = false; draw(); return save(true); },
  line() { const t = $('#v').currentTime, nl = [t, Math.min(t + 2, F.seconds), ''], inside = E.lines.find(l => l[0] <= t && t < l[1]); if (inside) nl[1] = Math.max(inside[1], t + .5); const next = E.lines.find(l => l[0] > t); if (next) nl[1] = Math.min(nl[1], next[0]); const s = edit(L => { if (inside) inside[1] = t; L.push(nl); }); focusLine(E.lines.indexOf(nl), false); return s; },
  delline(b) { const i = lineOf(b); return edit(L => { L.splice(i, 1); }); },
  join(b) { const i = lineOf(b); return edit(L => { L[i][2] = [L[i][2], L[i + 1][2]].map(x => x.trim()).filter(Boolean).join(' '); L[i][1] = L[i + 1][1]; L.splice(i + 1, 1); }, i); },
  split(b) { const i = lineOf(b), t = E.lines[i][2]; let c = box(b).selectionStart; if (c <= 0 || c >= t.length) { c = t.search(/\s/) < 0 ? -1 : t.indexOf(' ', t.length / 2); if (c < 0) c = t.lastIndexOf(' '); } if (c <= 0) throw new Error('There is only one word in this line.'); return edit(L => { const [a, z] = L[i], m = a + (z - a) * c / t.length; L.splice(i, 1, [a, m, t.slice(0, c).trim()], [m, z, t.slice(c).trim()]); }, i + 1); },
  bleep(b) { const i = lineOf(b), x = box(b), t = E.lines[i][2], w = /[\p{L}\p{N}'’-]/u; let [a, z] = [x.selectionStart, x.selectionEnd]; if (a === z) { while (a > 0 && w.test(t[a - 1])) a--; while (z < t.length && w.test(t[z])) z++; } else { while (a < z && !w.test(t[a])) a++; while (z > a && !w.test(t[z - 1])) z--; } if (a >= z) throw new Error('Put the cursor into the word first.'); return edit(L => { L[i][2] = star(i, a, z); }, i); },
  mark(b) { const m = E.marks[b.dataset.k]; return edit(L => { L[m.line][2] = star(m.line, m.at, m.to); }); },
  all() { const ms = E.marks.filter(m => !m.bleep).reverse(); return edit(L => { for (const m of ms) L[m.line][2] = star(m.line, m.at, m.to); }); },
  hear(b) { const v = $('#v'); v.currentTime = Math.max(0, b.dataset.at - 1.5); return v.play(); },
  hand() { const t = $('#v').currentTime; if (t > F.seconds - .1) throw new Error('This is the end of the file.'); snap(); E.hand.push([t, Math.min(t + .5, F.seconds)]); E.hand.sort((a, b) => a[0] - b[0]); found(); return save(true); }, delhand(b) { snap(); E.hand.splice(b.dataset.k, 1); found(); return save(true); }
};
document.addEventListener('click', e => { const b = e.target.closest('[data-do]'); if (b && !b.disabled) safe(() => DO[b.dataset.do](b)); });
document.addEventListener('submit', e => { e.preventDefault(); const f = e.target, n = f.dataset.form && String(new FormData(f).get('p') || '').trim();
  if (f.dataset.form === 'path') safe(async () => { if (!n) throw new Error('Paste the path first.'); await addThem([n]); });
  if (f.dataset.form === 'swap') safe(async () => { if (!n) throw new Error('Write what to look for first.'); const to = $('#to').value, rx = new RegExp(n.replace(/[.*+?^${}()|[\]\\]/g, '\\$&'), 'gi'); let c = 0; E.lines.forEach(l => { c += (l[2].match(rx) || []).length; }); if (c) await edit(L => { for (const l of L) l[2] = l[2].replace(rx, () => to); }); say(c ? `Replaced ${c === 1 ? 'once' : c + ' times'}.` : 'Not found in the subtitles.'); }); });
document.addEventListener('focusin', e => { const li = E && e.target.closest('#sl [data-l]'); if (!li) return; const i = +li.dataset.l; if (i !== E.cur) { E.cur = i; E.typed = false; if (!E.still && e.target.matches('textarea') && $('#v').paused) $('#v').currentTime = E.lines[i][0] + .01; } });
document.addEventListener('input', e => { if (!E || !e.target.matches('#sl textarea')) return; if (!E.typed) { snap(); E.typed = true; } E.lines[lineOf(e.target)][2] = e.target.value; save(); });
document.addEventListener('keydown', e => { if (E && e.ctrlKey && e.code === 'Space') { e.preventDefault(); const v = $('#v'); v.paused ? v.play() : v.pause(); } });
document.addEventListener('change', e => { const t = e.target;
  if (t.closest('#own')) safe(async () => { S = await api('/settings', { [t.name]: t.name === 'pad' ? +t.value : t.value }, 'PUT'); if (t.name === 'model') settings(); say('Kept.'); });
  else if (t.id === 'srt') safe(async () => { const file = t.files[0]; if (!file) return; const raw = await file.arrayBuffer(); let text; try { text = new TextDecoder('utf-8', { fatal: true }).decode(raw); } catch { text = new TextDecoder('windows-1250').decode(raw); } t.value = ''; const d = await api(at() + '/srt', { text }); await edit(L => { L.splice(0, L.length, ...d.lines); }); say(`${many(d.lines.length, 'line')} loaded.`); });
  else if (t.dataset.h) safe(async () => { const h = E.hand[t.dataset.h], s = secs(t.value), n = [...h]; n[t.dataset.t] = s; if (n[1] <= n[0]) n[1 - t.dataset.t] = t.dataset.t === '0' ? s + .5 : Math.max(0, s - .5); snap(); E.hand[t.dataset.h] = n; await save(true); found(); }).then(() => { if (E && t.isConnected) found(); });
  else if (t.closest('#sl') && t.dataset.t) safe(async () => { const l = E.lines[lineOf(t)]; let s; try { s = secs(t.value); } catch (x) { t.value = tm(l[t.dataset.t]); throw x; } await edit(() => { l[t.dataset.t] = s; if (l[1] <= l[0]) l[1 - t.dataset.t] = t.dataset.t === '0' ? s + 1 : Math.max(0, s - 1); }); }); });
addEventListener('dragover', e => { e.preventDefault(); $('.drop')?.classList.add('over'); }); addEventListener('dragleave', e => { if (!e.relatedTarget) $('.drop')?.classList.remove('over'); });
addEventListener('drop', e => { e.preventDefault(); $('.drop')?.classList.remove('over'); if (!window.pywebview) say('A browser does not tell where a dropped file is. Paste its path instead.'); });
addEventListener('pywebviewready', hasWindow);

async function route() { if (E?.timer) await safe(() => save(true)); const m = location.hash.match(/^#\/f\/(.+)$/), id = ++view; m ? open(decodeURIComponent(m[1]), id) : start(id); }
addEventListener('hashchange', route); addEventListener('pagehide', () => { if (E?.timer) { clearTimeout(E.timer); fetch('/api' + at() + '/lines', { method: 'PUT', keepalive: true, headers: { 'x-token': T, 'content-type': 'application/json' }, body: JSON.stringify({ lines: E.lines, hand: E.hand }) }); } });
route();
