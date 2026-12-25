// Scanning, on the person's own device: find the paper in a photo, straighten and whiten it, and put the letter and the
// papers into one PDF. The pictures are kept in this browser only. Nothing in this file sends anything anywhere.
import {S, $, $$, h, t, icon, button, tongue, toast, oops, ask} from '/static/core.js';
import {words} from '/static/sheet.js';

// kept in this browser ----------------------------------------------------------------------------------------------
let opening;
const db = () => opening ??= new Promise((ok, no) => { const r = indexedDB.open('arzi-scans', 1); r.onupgradeneeded = () => r.result.createObjectStore('pages', {keyPath: 'id', autoIncrement: true}); r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); });
const run = async (mode, what) => { const r = what((await db()).transaction('pages', mode).objectStore('pages')); return new Promise((ok, no) => { r.onsuccess = () => ok(r.result); r.onerror = () => no(r.error); }); };
export async function scans(of) {                                             // the pages of one application, or of all
  const all = await run('readonly', s => s.getAll()), old = Date.now() - (S.setup?.keep_days ?? 90) * 864e5;
  for (const x of all) if (x.at < old) await run('readwrite', s => s.delete(x.id));
  return all.filter(x => x.at >= old && (of === undefined || x.of === of));
}
export async function forget(of) { try { for (const x of await scans(of)) await run('readwrite', s => s.delete(x.id)); } catch { /* no storage, so nothing to delete */ } }
export async function tidy(ids) { try { for (const x of await scans()) if (x.of !== 'loose' && !ids.includes(x.of)) await run('readwrite', s => s.delete(x.id)); } catch { /* the same */ } }

// the picture -------------------------------------------------------------------------------------------------------
const sheetOf = (w, h1) => Object.assign(document.createElement('canvas'), {width: Math.round(w), height: Math.round(h1)});
const pen = c => c.getContext('2d', {willReadFrequently: true});
export async function load(file) {
  const pic = await createImageBitmap(file, {imageOrientation: 'from-image'}), k = Math.min(1, 2200 / Math.max(pic.width, pic.height)), c = sheetOf(pic.width * k, pic.height * k);
  pen(c).drawImage(pic, 0, 0, c.width, c.height); pic.close(); return c;
}
function grey(c, most) {
  const k = Math.min(1, most / Math.max(c.width, c.height)), s = sheetOf(c.width * k, c.height * k), g = pen(s); g.imageSmoothingQuality = 'high'; g.drawImage(c, 0, 0, s.width, s.height);
  const d = g.getImageData(0, 0, s.width, s.height).data, v = new Uint8Array(s.width * s.height); for (let i = 0; i < v.length; i++) v[i] = d[4 * i] * .3 + d[4 * i + 1] * .59 + d[4 * i + 2] * .11;
  return {v, w: s.width, h: s.height};
}
const WHOLE = [[.03, .03], [.97, .03], [.97, .97], [.03, .97]];

export function edges(c) {                                                    // the paper's four corners as parts of the width and height: the largest bright area
  const {v, w, h: hh} = grey(c, 260), n = v.length, count = new Array(256).fill(0); for (const x of v) count[x]++;
  let sum = 0, back = 0, dark = 0, best = -1, cut = 128; count.forEach((x, i) => { sum += i * x; });
  for (let i = 0; i < 256; i++) { back += count[i]; if (!back || back === n) continue; dark += i * count[i]; const gap = dark / back - (sum - dark) / (n - back), score = back * (n - back) * gap * gap; if (score > best) [best, cut] = [score, i]; }
  const seen = new Uint8Array(n); let paper = [];
  for (let from = 0; from < n; from++) {
    if (seen[from] || v[from] <= cut) continue; const part = [from]; seen[from] = 1;
    for (let i = 0; i < part.length; i++) { const p = part[i], x = p % w; for (const q of [x && p - 1, x < w - 1 && p + 1, p - w, p + w]) if (q !== false && q >= 0 && q < n && !seen[q] && v[q] > cut) { seen[q] = 1; part.push(q); } }
    if (part.length > paper.length) paper = part;
  }
  const far = [[-1, -1], [1, -1], [1, 1], [-1, 1]].map(([a, b]) => { let top = -Infinity, at = [0, 0]; for (const p of paper) { const x = p % w, y = (p - x) / w, s = a * x + b * y; if (s > top) [top, at] = [s, [x, y]]; } return [(at[0] + (at[0] > w / 2)) / w, (at[1] + (at[1] > hh / 2)) / hh]; });
  const size = Math.abs(far.reduce((s, [x, y], i) => { const [p, q] = far[(i + 1) % 4]; return s + x * q - p * y; }, 0)) / 2, share = paper.length / n;
  return share > .12 && share < .97 && size > .15 && share / size > .55 ? far : WHOLE.map(p => [...p]);
}

export function sharpness(c, q) {                                             // how steep ink is beside its own darkness, spot by spot: near 1 in a sharp picture, near 0 in a soft one; null without ink
  const {v, w, h: hh} = grey(c, 1100), xs = q.map(p => p[0]), ys = q.map(p => p[1]), [a, b, d, e] = [Math.min(...xs) * w, Math.max(...xs) * w, Math.min(...ys) * hh, Math.max(...ys) * hh].map(Math.round), inset = Math.round((b - a) * .12), size = 28, spots = []; let light = 0, n = 0;
  for (let y = d + inset; y + size < e - inset; y += size) for (let x = a + inset; x + size < b - inset; x += size) {
    let low = 255, high = 0, steep = 0;
    for (let r = y; r < y + size; r++) for (let l = x; l < x + size; l++) { const p = r * w + l, s = v[p]; if (s < low) low = s; if (s > high) high = s; steep = Math.max(steep, Math.abs(v[p + 1] - v[p - 1]), Math.abs(v[p + w] - v[p - w])); }
    light += high; n++; if (high - low > high * .14) spots.push(steep / (high - low));
  }
  spots.sort((x, y) => x - y); return {light: n ? light / n : 255, sharp: spots.length < 6 ? null : spots[spots.length >> 1]};
}
export const clear = (c, q) => { const {light, sharp} = sharpness(c, q); return light > 60 && (sharp === null || sharp > .42); };

const TRIM = .007;                                                             // leaves out the last sliver of table around the paper
export function flatten(c, q) {                                               // the paper as if it lay straight under the camera, with a white ground
  const P = q.map(([x, y]) => [x * c.width, y * c.height]), len = (a, b) => Math.hypot(P[a][0] - P[b][0], P[a][1] - P[b][1]); let W = (len(0, 1) + len(3, 2)) / 2, H = (len(0, 3) + len(1, 2)) / 2; const A4 = Math.SQRT2;
  if (Math.abs(H / W - A4) < .14) H = W * A4; else if (Math.abs(W / H - A4) < .14) W = H * A4;
  const k = Math.min(1700 / Math.max(W, H), 1.5), out = sheetOf(W * k, H * k), from = pen(c).getImageData(0, 0, c.width, c.height).data, to = pen(out).createImageData(out.width, out.height), d = to.data, w = c.width;
  const [[x0, y0], [x1, y1], [x2, y2], [x3, y3]] = P, sx = x0 - x1 + x2 - x3, sy = y0 - y1 + y2 - y3, a1 = x1 - x2, a2 = x3 - x2, b1 = y1 - y2, b2 = y3 - y2, den = a1 * b2 - a2 * b1, g = (sx * b2 - a2 * sy) / den, m = (a1 * sy - sx * b1) / den;
  const ax = x1 - x0 + g * x1, bx = x3 - x0 + m * x3, ay = y1 - y0 + g * y1, by = y3 - y0 + m * y3;
  for (let j = 0, i = 0; j < out.height; j++) for (let l = 0; l < out.width; l++, i += 4) {
    const u = TRIM + (1 - 2 * TRIM) * (l + .5) / out.width, r = TRIM + (1 - 2 * TRIM) * (j + .5) / out.height, z = g * u + m * r + 1, x = Math.min(Math.max((ax * u + bx * r + x0) / z, 0), c.width - 1.001), y = Math.min(Math.max((ay * u + by * r + y0) / z, 0), c.height - 1.001), fx = x | 0, fy = y | 0, p = x - fx, o = y - fy, s = 4 * (fy * w + fx), e = s + 4 * w;
    for (let n = 0; n < 3; n++) d[i + n] = (from[s + n] * (1 - p) + from[s + 4 + n] * p) * (1 - o) + (from[e + n] * (1 - p) + from[e + 4 + n] * p) * o;
    d[i + 3] = 255;
  }
  balance(d); whiten(d, out.width, out.height); pen(out).putImageData(to, 0, 0); return out;
}
function balance(d) {                                                         // cream paper or a yellow lamp: the ground becomes grey, so that whitening makes it white
  const top = [0, 1, 2].map(n => { const count = new Uint32Array(256); let all = 0; for (let i = n; i < d.length; i += 44) { count[d[i]]++; all++; } let v = 255, left = all * .3; while (v > 1 && (left -= count[v]) > 0) v--; return v; }), most = Math.max(...top);
  for (const n of [0, 1, 2]) { const k = Math.min(1.6, most / top[n]); if (k > 1.01) for (let i = n; i < d.length; i += 4) d[i] *= k; }
}
function whiten(d, w, hh) {                                                   // divides each spot by the paper's own brightness around it, so shadows go and stamps keep their colour
  const cell = Math.max(24, Math.round(w / 40)), cols = Math.ceil(w / cell), rows = Math.ceil(hh / cell); let light = new Float32Array(cols * rows);
  for (let r = 0; r < rows; r++) for (let c = 0; c < cols; c++) { const seen = []; for (let y = r * cell; y < Math.min(hh, (r + 1) * cell); y += 3) for (let x = c * cell; x < Math.min(w, (c + 1) * cell); x += 3) { const i = 4 * (y * w + x); seen.push(d[i] * .3 + d[i + 1] * .59 + d[i + 2] * .11); } seen.sort((a, b) => a - b); light[r * cols + c] = seen[Math.floor(seen.length * .8)]; }
  for (let turn = 0; turn < 2; turn++) light = light.map((_, i) => { const c = i % cols, r = (i - c) / cols; let s = 0, n = 0; for (let y = Math.max(0, r - 1); y <= Math.min(rows - 1, r + 1); y++) for (let x = Math.max(0, c - 1); x <= Math.min(cols - 1, c + 1); x++) { s += light[y * cols + x]; n++; } return s / n; });
  const usual = [...light].sort((a, b) => a - b)[Math.floor(light.length * .6)];
  for (let y = 0, i = 0; y < hh; y++) { const v = Math.min(Math.max(y / cell - .5, 0), rows - 1), r = Math.min(v | 0, rows - 2 < 0 ? 0 : rows - 2), a = Math.min(v - r, 1), r2 = Math.min(r + 1, rows - 1);
    for (let x = 0; x < w; x++, i += 4) { const u = Math.min(Math.max(x / cell - .5, 0), cols - 1), c = Math.min(u | 0, cols - 2 < 0 ? 0 : cols - 2), b = Math.min(u - c, 1), c2 = Math.min(c + 1, cols - 1);
      const here = (light[r * cols + c] * (1 - b) + light[r * cols + c2] * b) * (1 - a) + (light[r2 * cols + c] * (1 - b) + light[r2 * cols + c2] * b) * a, k = 262 / Math.max(here, usual * .55, 40);
      for (let n = 0; n < 3; n++) d[i + n] = (Math.min(255, d[i + n] * k) - 22) * 1.095; } }
}
const jpeg = c => new Promise(ok => c.toBlob(ok, 'image/jpeg', .8));

// taking one --------------------------------------------------------------------------------------------------------
const choose = () => new Promise(ok => { const i = h('input', {type: 'file', accept: 'image/*', capture: S.big ? 'environment' : null}); i.onchange = () => ok(i.files[0]); i.oncancel = () => ok(null); i.click(); });
const turned = c => { const o = sheetOf(c.height, c.width), g = pen(o); g.translate(o.width, 0); g.rotate(Math.PI / 2); g.drawImage(c, 0, 0); return o; };
export async function scan(of, label = '') {
  for (;;) {
    const file = await choose(); if (!file) return false; let pic; try { pic = await load(file); } catch { toast(t('e_big'), true); return false; }
    const done = await fit(pic); if (done === 'again') continue; if (!done) return false;
    try { await run('readwrite', s => s.add({of, label, at: Date.now(), ...done})); return true; } catch (e) { oops(e); return false; }
  }
}
function fit(pic) {                                                           // the person sees where the paper is, and can move a corner
  return ask(end => {
    let q = edges(pic); const view = h('div.photo1'), line = document.createElementNS('http://www.w3.org/2000/svg', 'svg'), area = document.createElementNS('http://www.w3.org/2000/svg', 'polygon'), warn = h('p.warned', {role: 'status'}); line.setAttribute('viewBox', '0 0 100 100'); line.setAttribute('preserveAspectRatio', 'none'); line.append(area);
    const place = () => { area.setAttribute('points', q.map(([x, y]) => `${x * 100},${y * 100}`).join(' ')); dots.forEach((b, i) => { b.style.left = `${q[i][0] * 100}%`; b.style.top = `${q[i][1] * 100}%`; }); };
    const move = (i, x, y) => { q[i] = [Math.min(1, Math.max(0, x)), Math.min(1, Math.max(0, y))]; place(); };
    const dots = q.map((_, i) => h('button.corner', {type: 'button', 'aria-label': `${t('s_edges')} ${i + 1}`, onpointerdown: e => { e.preventDefault(); e.currentTarget.setPointerCapture(e.pointerId); },
      onpointermove: e => { if (!e.currentTarget.hasPointerCapture(e.pointerId)) return; const r = view.getBoundingClientRect(); move(i, (e.clientX - r.left) / r.width, (e.clientY - r.top) / r.height); },
      onkeydown: e => { const [x, y] = {ArrowLeft: [-1, 0], ArrowRight: [1, 0], ArrowUp: [0, -1], ArrowDown: [0, 1]}[e.key] ?? []; if (x === undefined) return; e.preventDefault(); move(i, q[i][0] + x * .01, q[i][1] + y * .01); }}));
    const show = () => { view.style.aspectRatio = `${pic.width}/${pic.height}`; view.style.setProperty('--r', pic.width / pic.height); view.replaceChildren(pic, line, ...dots); place(); warn.textContent = clear(pic, q) ? '' : t('s_blur'); }; show();
    return h('div.scanner', {}, h('h2', {}, t('s_edges')), warn, view, h('div.row', {}, button('btn strong', 'check', t('s_use'), async e => { e.currentTarget.disabled = true; await new Promise(requestAnimationFrame); const out = flatten(pic, q); end({blob: await jpeg(out), w: out.width, h: out.height}); }),
      button('btn', 'photo', t('again'), () => end('again')), button('btn', 'turn', t('s_turn'), () => { pic = turned(pic); q = q.map(([x, y]) => [1 - y, x]); q = [q[3], q[0], q[1], q[2]]; show(); })));
  });
}

// what goes with the letter -----------------------------------------------------------------------------------------
let last = {};
export function papers(c) {                                                   // the same box is used again while the page around it is redrawn
  const key = JSON.stringify([c.id, S.lang, c.documents, !!c.letter]); if (last.key !== key) last = {key, box: h('section.papers', c.lang ? tongue(c.lang) : {})};
  fill(last.box, c); return last.box;
}
async function fill(box, c) {
  let have = []; try { have = await scans(c.id); } catch { /* a browser without storage still shows what to take along */ }
  const docs = c.documents ?? [], again = () => fill(box, c), add = async label => { if (await scan(c.id, label)) again(); }, small = x => h('button.thumb', {type: 'button', 'aria-label': `${x.label || t('s_scan')}, ${t('delete')}`, onclick: () => look(x).then(gone => gone && again())}, picture(x));
  const own = have.filter(x => !docs.includes(x.label));
  box.replaceChildren(...[docs.length > 0 && h('h3', {}, t('documents')), docs.length > 0 && h('ul', {}, ...docs.map(d => { const mine = have.filter(x => x.label === d); return h('li', {class: mine.length ? 'has' : ''}, h('span', {}, d), h('div', {}, ...mine.map(small), h('button.add', {type: 'button', 'data-do': 'scan', 'aria-label': `${t('s_scan')}: ${d}`, title: t('s_scan'), onclick: () => add(d)}, icon('scan')))); })),
    !docs.length && c.letter && h('h3', {}, t('s_title')), own.length > 0 && h('div.loose', {}, ...own.map(small)), h('div.row', {}, button('btn', 'scan', t('s_scan'), () => add(''), {'data-do': 'more'}), (have.length > 0 || c.letter) && button('btn strong', 'paper', t('s_file'), e => ready(c, e.currentTarget), {'data-do': 'file'})), h('p.stay', {}, icon('shield'), h('span', {}, t('s_stay')))].filter(Boolean));
}
function picture(x) { const url = URL.createObjectURL(x.blob); return h('img', {src: url, alt: '', onload: () => URL.revokeObjectURL(url)}); }
const look = x => ask(end => h('div.looked', {}, h('h2', {}, x.label || t('s_scan')), picture(x), h('div.row', {}, button('btn danger', 'trash', t('delete'), async () => { try { await run('readwrite', s => s.delete(x.id)); } catch (e) { oops(e); } end(true); }))));
export function table() { return h('section.table', {}, h('h1', {}, t('s_scan')), papers({id: 'loose'})); }   // scanning without an application

// one file ----------------------------------------------------------------------------------------------------------
async function typeset(x) {                                                   // the office's copy of the letter as A4 pages of 150 dots to the inch
  const W = 1240, H = 1754, M = 150, size = 29, rtl = tongue(x.lang).dir === 'rtl', step = size * (rtl ? 2.3 : 1.72), css = getComputedStyle(document.documentElement).getPropertyValue('--serif'), face = b => `${b ? 600 : 400} ${size}px ${x.lang === 'mr-IN' ? "'Tiro Devanagari Marathi'," : ''}${css}`, all = [];
  const text = [x.labels.to, x.to, x.subject, ...x.lines.map(l => l.text)].join(' '); await Promise.all([document.fonts.load(face(), text), document.fonts.load(face(true), text)]).catch(() => {});
  let g, y; const page = () => { const c = sheetOf(W, H); g = c.getContext('2d'); g.fillStyle = '#fff'; g.fillRect(0, 0, W, H); g.fillStyle = '#000'; g.direction = rtl ? 'rtl' : 'ltr'; g.textBaseline = 'alphabetic'; all.push(c); y = M + size; }; page();
  const put = (words1, bold, after = .55) => { g.font = face(bold); let row = ''; const out = () => { if (y > H - M) { page(); g.font = face(bold); } g.textAlign = 'start'; g.fillText(row, rtl ? W - M : M, y); y += step; row = ''; }; for (const w of words1.split(/\s+/)) { const more = row ? `${row} ${w}` : w; if (row && g.measureText(more).width > W - 2 * M) { out(); row = w; } else row = more; } if (row) out(); y += step * after; };
  put(`${x.labels.to},`, false, 0); put(words(x.to), false, 1); put(`${x.labels.subject}: ${words(x.subject)}`, true, 1); if (x.labels.greeting) put(x.labels.greeting); for (const l of x.lines) put(words(l.text));
  if (y + step * 3 > H - M) page(); y += step * 2; g.font = face(); g.textAlign = 'start'; g.fillText(`${x.labels.date}:`, rtl ? W - M : M, y); g.fillText(`${x.labels.sign}:`, rtl ? W / 2 - 40 : W / 2 + 40, y);
  return Promise.all(all.map(async c => ({blob: await jpeg(c), w: W, h: H, whole: true})));
}
export async function pdf(pages, title) {                                     // one picture to a page, A4, written by hand so that no library is needed
  const enc = new TextEncoder(), parts = [], at = []; let size = 0; const put = x => { const b = typeof x === 'string' ? enc.encode(x) : x; parts.push(b); size += b.length; };
  const obj = (n, head, data) => { at[n] = size; put(`${n} 0 obj\n${head}\n`); if (data) { put('stream\n'); put(data); put('\nendstream\n'); } put('endobj\n'); }, hex = [...title].map(c => c.charCodeAt(0) < 65536 && c.length === 1 ? c.charCodeAt(0).toString(16).padStart(4, '0') : '').join('');
  put('%PDF-1.4\n'); obj(1, '<</Type/Catalog/Pages 2 0 R>>'); obj(2, `<</Type/Pages/Count ${pages.length}/Kids[${pages.map((_, i) => `${4 + 3 * i} 0 R`).join(' ')}]>>`); obj(3, `<</Title<feff${hex}>/Producer(Arzi)>>`);
  for (const [i, p] of pages.entries()) {
    const [W, H] = p.w > p.h ? [841.89, 595.28] : [595.28, 841.89], m = p.whole ? 0 : 18, k = Math.min((W - 2 * m) / p.w, (H - 2 * m) / p.h), [w, hh] = [p.w * k, p.h * k], n = 4 + 3 * i, draw = enc.encode(`q ${w.toFixed(2)} 0 0 ${hh.toFixed(2)} ${((W - w) / 2).toFixed(2)} ${((H - hh) / 2).toFixed(2)} cm /I Do Q`), data = new Uint8Array(await p.blob.arrayBuffer());
    obj(n, `<</Type/Page/Parent 2 0 R/MediaBox[0 0 ${W} ${H}]/Contents ${n + 1} 0 R/Resources<</XObject<</I ${n + 2} 0 R>>>>>>`); obj(n + 1, `<</Length ${draw.length}>>`, draw); obj(n + 2, `<</Type/XObject/Subtype/Image/Width ${p.w}/Height ${p.h}/ColorSpace/DeviceRGB/BitsPerComponent 8/Filter/DCTDecode/Length ${data.length}>>`, data);
  }
  const start = size, n = at.length; put(`xref\n0 ${n}\n0000000000 65535 f \n${at.slice(1).map(x => `${String(x).padStart(10, '0')} 00000 n \n`).join('')}trailer\n<</Size ${n}/Root 1 0 R/Info 3 0 R>>\nstartxref\n${start}\n%%EOF\n`);
  return new Blob(parts, {type: 'application/pdf'});
}
async function ready(c, b) {
  b.disabled = true;
  try {
    const docs = c.documents ?? [], place = x => (docs.indexOf(x.label) + 1 || docs.length + 1), own = (await scans(c.id).catch(() => [])).sort((x, y) => place(x) - place(y) || x.at - y.at), pages = [...(c.letter ? await typeset(c.letter.copies[0]) : []), ...own], title = c.title ?? 'Arzi';
    const name = `${title.replace(/[\\/:*?"<>|]+/g, ' ').trim().slice(0, 60)}.pdf`, file = new File([await pdf(pages, title)], name, {type: 'application/pdf'}), url = URL.createObjectURL(file), big = file.size >= 1e6 ? `${(file.size / 1e6).toFixed(1)} MB` : `${Math.ceil(file.size / 1000)} KB`;
    await ask(() => h('div.ready', {}, h('h2', {}, t('s_ready', {n: pages.length, size: big})), h('div.loose', {}, ...pages.map(picture)), h('div.row', {}, navigator.canShare?.({files: [file]}) && button('btn strong', 'share', t('s_share'), () => navigator.share({files: [file], title}).catch(e => { if (e.name !== 'AbortError') oops(e); })), h('a.btn', {class: `btn${navigator.canShare?.({files: [file]}) ? '' : ' strong'}`, href: url, download: name}, icon('save'), h('span', {}, t('d_pdf'))))));
    URL.revokeObjectURL(url);
  } catch (e) { oops(e); } finally { b.disabled = false; }
}
