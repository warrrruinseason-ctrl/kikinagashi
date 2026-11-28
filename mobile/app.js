// 聞き流し iPhone player. Plays playlists exported by the PC app (mp3 + json timeline),
// stored offline in IndexedDB.
'use strict';

const $ = id => document.getElementById(id);
const audio = $('audio');
let current = null;       // { name, meta, url }
let timeline = [];        // [{start, end, word, ...}]
let cardIdx = -1;
let sleepTimer = null;

// ---------- small helpers ----------
const fmt = s => { s = Math.max(0, Math.floor(s || 0)); return `${Math.floor(s / 60)}:${String(s % 60).padStart(2, '0')}`; };
const esc = s => String(s ?? '').replace(/[&<>"']/g, c => ({ '&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;', "'": '&#39;' }[c]));
const showName = deck => (deck || '').split('::').slice(-2).join(' › ');
const store = {
  get(k, d) { try { const v = localStorage.getItem('kk.' + k); return v === null ? d : JSON.parse(v); } catch { return d; } },
  set(k, v) { try { localStorage.setItem('kk.' + k, JSON.stringify(v)); } catch {} },
};
function toast(msg, ms = 2600) {
  const t = $('toast'); t.textContent = msg; t.hidden = false;
  clearTimeout(toast.t); toast.t = setTimeout(() => { t.hidden = true; }, ms);
}
function sentenceHTML(sentence, target) {
  const s = esc(sentence);
  if (!target) return s;
  const t = esc(target);
  const i = s.indexOf(t);
  return i < 0 ? s : s.slice(0, i) + '<b>' + t + '</b>' + s.slice(i + t.length);
}

// ---------- IndexedDB ----------
let dbp = null;
function db() {
  if (!dbp) dbp = new Promise((res, rej) => {
    const r = indexedDB.open('kikinagashi', 1);
    r.onupgradeneeded = () => r.result.createObjectStore('playlists', { keyPath: 'name' });
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
  return dbp;
}
async function tx(mode, fn) {
  const d = await db();
  return new Promise((res, rej) => {
    const t = d.transaction('playlists', mode);
    const req = fn(t.objectStore('playlists'));
    t.oncomplete = () => res(req && req.result);
    t.onerror = () => rej(t.error);
    t.onabort = () => rej(t.error);
  });
}
const putPlaylist = p => tx('readwrite', s => s.put(p));
const getPlaylist = name => tx('readonly', s => s.get(name));
const delPlaylist = name => tx('readwrite', s => s.delete(name));
const allPlaylists = () => tx('readonly', s => s.getAll());

// ---------- import ----------
$('file').addEventListener('change', async e => {
  const files = [...e.target.files];
  e.target.value = '';
  if (!files.length) return;
  const stem = f => f.name.replace(/\.[^.]+$/, '');
  const mp3s = files.filter(f => /\.(mp3|m4a|aac|wav)$/i.test(f.name) || f.type.startsWith('audio/'));
  const jsons = files.filter(f => /\.json$/i.test(f.name));
  if (!mp3s.length) { toast('Pick the .mp3 file too (along with its .json).'); return; }

  const metas = [];
  for (const j of jsons) {
    try { metas.push(JSON.parse(await j.text())); } catch { toast(`Couldn't read ${j.name}`); }
  }
  let added = 0, last = null;
  for (const m of mp3s) {
    const meta = metas.find(x => x.mp3 === m.name) || metas.find(x => x.name === stem(m)) ||
      (mp3s.length === 1 && metas.length === 1 ? metas[0] : null) ||
      { name: stem(m), timeline: [], decks: [] };
    const name = meta.name || stem(m);
    // Copy into a Blob we own, so it survives after the picker's file handle goes away.
    const audioBlob = new Blob([await m.arrayBuffer()], { type: m.type || 'audio/mpeg' });
    await putPlaylist({ name, meta, audio: audioBlob, added: Date.now() });
    added++; last = name;
  }
  toast(added === 1 ? `Added “${last}”` : `Added ${added} playlists`);
  if (!metas.length) toast('Added, but without its .json the words won’t show. Import the .json too.', 4000);
  await renderLibrary();
  if (last) { await load(last); switchTab('play'); }
});

// ---------- library ----------
async function renderLibrary() {
  const list = (await allPlaylists()).sort((a, b) => b.added - a.added);
  const ul = $('lib');
  ul.innerHTML = '';
  for (const p of list) {
    const li = document.createElement('li');
    if (current && current.name === p.name) li.className = 'now';
    const n = (p.meta.timeline || p.meta.cards || []).length;
    const shows = [...new Set((p.meta.decks || []).map(showName))].join(', ');
    li.innerHTML = `<div class="info"><b>${esc(p.name)}</b><span class="muted small">${n} words · ${fmt(p.meta.duration)}${shows ? ' · ' + esc(shows) : ''}</span></div>
      <button class="play">Play</button><button class="del">Delete</button>`;
    li.querySelector('.play').onclick = async () => { await load(p.name); switchTab('play'); audio.play(); };
    li.querySelector('.del').onclick = async () => {
      if (!confirm(`Delete “${p.name}” from this phone? (The file in OneDrive stays.)`)) return;
      await delPlaylist(p.name);
      if (current && current.name === p.name) unload();
      renderLibrary();
    };
    ul.appendChild(li);
  }
  if (!list.length) ul.innerHTML = '<li class="muted">Nothing imported yet.</li>';
  if (navigator.storage && navigator.storage.estimate) {
    const { usage } = await navigator.storage.estimate();
    $('storage').textContent = `Using ${(usage / 1e6).toFixed(1)} MB on this phone.`;
  }
  if (navigator.storage && navigator.storage.persist) navigator.storage.persist().catch(() => {});
}

// ---------- player ----------
function unload() {
  audio.pause();
  if (current) URL.revokeObjectURL(current.url);
  current = null; timeline = []; cardIdx = -1;
  $('player').hidden = true; $('empty').hidden = false;
  $('wordlist').innerHTML = '';
  store.set('last', null);
}

async function load(name) {
  const p = await getPlaylist(name);
  if (!p) return false;
  if (current) URL.revokeObjectURL(current.url);
  current = { name, meta: p.meta, url: URL.createObjectURL(p.audio) };
  timeline = (p.meta.timeline || []).slice().sort((a, b) => a.start - b.start);
  cardIdx = -1;
  audio.src = current.url;
  audio.loop = $('o-loop').checked;
  audio.playbackRate = audio.defaultPlaybackRate = +$('o-rate').value;
  $('pl-name').textContent = name;
  $('player').hidden = false; $('empty').hidden = true;
  store.set('last', name);
  renderWords();
  renderLibrary();
  showCard(timeline.length ? 0 : -1);
  return true;
}

function idxAt(t) {
  let i = -1;
  for (let k = 0; k < timeline.length; k++) { if (timeline[k].start <= t + 0.05) i = k; else break; }
  return i;
}

function showCard(i) {
  cardIdx = i;
  const c = timeline[i];
  $('c-deck').textContent = c ? showName(c.deck) : '';
  $('c-word').textContent = c ? c.word : (current ? '…' : '');
  $('c-reading').textContent = c && c.reading && c.reading !== c.word ? c.reading : '';
  $('c-meaning').textContent = c ? c.meaning : '';
  $('c-sentence').innerHTML = c ? sentenceHTML(c.sentence, c.target) : '';
  $('c-pos').textContent = c ? `${i + 1} / ${timeline.length}` : '';
  document.querySelectorAll('#wordlist li').forEach((li, k) => li.classList.toggle('now', k === i));
  setMediaMeta(c);
}

function setMediaMeta(c) {
  if (!('mediaSession' in navigator) || !current) return;
  navigator.mediaSession.metadata = new MediaMetadata({
    title: c ? `${c.word}${c.reading && c.reading !== c.word ? '（' + c.reading + '）' : ''}` : current.name,
    artist: c ? c.meaning : '聞き流し',
    album: c ? showName(c.deck) : current.name,
    artwork: [{ src: 'icon-512.png', sizes: '512x512', type: 'image/png' }],
  });
}

function seekCard(i) {
  if (!timeline.length) return;
  i = (i + timeline.length) % timeline.length;
  audio.currentTime = timeline[i].start;
  showCard(i);
}
function nextCard() { seekCard(cardIdx + 1); }
function prevCard() {
  const c = timeline[cardIdx];
  if (c && audio.currentTime - c.start > 2) seekCard(cardIdx); else seekCard(cardIdx - 1);
}

audio.addEventListener('timeupdate', () => {
  const t = audio.currentTime, d = audio.duration || current?.meta.duration || 0;
  $('t-now').textContent = fmt(t);
  $('t-total').textContent = fmt(d);
  $('bar-fill').style.width = d ? `${(t / d) * 100}%` : '0';
  if (!timeline.length) return;
  // "Repeat this card": jump back once we reach the next card (or the end).
  if ($('o-hold').checked && cardIdx >= 0) {
    const c = timeline[cardIdx], nxt = timeline[cardIdx + 1];
    const end = nxt ? nxt.start : d;
    if (t >= end - 0.15) { audio.currentTime = c.start; return; }
  }
  const i = idxAt(t);
  if (i !== cardIdx) showCard(i);
  if (Math.floor(t) % 5 === 0) store.set('pos', { name: current.name, t });
});
audio.addEventListener('play', () => { $('b-play').textContent = '❚❚'; $('b-play').setAttribute('aria-label', 'Pause'); });
audio.addEventListener('pause', () => { $('b-play').textContent = '▶'; $('b-play').setAttribute('aria-label', 'Play'); });
audio.addEventListener('ended', () => { if (!audio.loop) showCard(timeline.length ? 0 : -1); });

$('b-play').onclick = () => { if (!current) return; audio.paused ? audio.play() : audio.pause(); };
$('b-next').onclick = nextCard;
$('b-prev').onclick = prevCard;
$('bar').onclick = e => {
  const r = e.currentTarget.getBoundingClientRect();
  if (audio.duration) audio.currentTime = ((e.clientX - r.left) / r.width) * audio.duration;
};

if ('mediaSession' in navigator) {
  const ms = navigator.mediaSession;
  const on = (a, f) => { try { ms.setActionHandler(a, f); } catch {} };
  on('play', () => audio.play());
  on('pause', () => audio.pause());
  on('nexttrack', nextCard);
  on('previoustrack', prevCard);
  on('seekto', e => { audio.currentTime = e.seekTime; });
}

// ---------- options ----------
function bindOpt(id, apply) {
  const el = $(id), key = 'opt.' + id;
  const saved = store.get(key, null);
  if (saved !== null) { if (el.type === 'checkbox') el.checked = saved; else el.value = saved; }
  el.addEventListener('change', () => { store.set(key, el.type === 'checkbox' ? el.checked : el.value); apply(); });
  apply();
}
bindOpt('o-loop', () => { audio.loop = $('o-loop').checked; });
bindOpt('o-hold', () => {});
bindOpt('o-rate', () => { audio.playbackRate = audio.defaultPlaybackRate = +$('o-rate').value; });
$('o-sleep').addEventListener('change', () => {
  clearTimeout(sleepTimer);
  const m = +$('o-sleep').value;
  if (m) { sleepTimer = setTimeout(() => { audio.pause(); $('o-sleep').value = '0'; }, m * 60000); toast(`Stops in ${m} min`); }
});

// ---------- words tab ----------
function renderWords() {
  const ol = $('wordlist');
  ol.innerHTML = '';
  timeline.forEach((c, i) => {
    const li = document.createElement('li');
    li.innerHTML = `<span class="w">${esc(c.word)}</span>${c.reading && c.reading !== c.word ? `<span class="r">${esc(c.reading)}</span>` : ''}
      <div class="m">${esc(c.meaning)}</div><div class="small">${sentenceHTML(c.sentence, c.target)}</div>`;
    li.onclick = () => { seekCard(i); audio.play(); switchTab('play'); };
    ol.appendChild(li);
  });
  if (!timeline.length) ol.innerHTML = '<li class="muted">No word list for this playlist.</li>';
}

// ---------- tabs ----------
function switchTab(name) {
  document.querySelectorAll('nav button').forEach(b => b.classList.toggle('on', b.dataset.tab === name));
  document.querySelectorAll('.tab').forEach(s => s.classList.toggle('on', s.id === 'tab-' + name));
}
document.querySelectorAll('nav button').forEach(b => { b.onclick = () => switchTab(b.dataset.tab); });

// ---------- start ----------
(async () => {
  if ('serviceWorker' in navigator) navigator.serviceWorker.register('sw.js').catch(() => {});
  await renderLibrary();
  const last = store.get('last', null);
  if (last && await load(last)) {
    const pos = store.get('pos', null);
    if (pos && pos.name === last) {
      audio.addEventListener('loadedmetadata', () => { audio.currentTime = pos.t; showCard(idxAt(pos.t)); }, { once: true });
    }
  }
})();
