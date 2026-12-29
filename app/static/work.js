// The person's paperwork as the page knows it, and the stream that fills it in while Arzi is still writing.
import {S, api, stream, Fail, setLang, t, toast, oops, langOf} from '/static/core.js';
import {play} from '/static/voice.js';

export const cases = new Map();                                                // id -> what the server said last
const tell = (id, kind) => dispatchEvent(new CustomEvent('case', {detail: {id, kind}}));
export const put = (c, kind = 'all') => { cases.set(c.id, {...cases.get(c.id), ...c}); tell(c.id, kind); return cases.get(c.id); };
export async function fetchCase(id) { return put(await api(`/api/cases/${id}`)); }
export const act = async (id, path, body) => put(await api(`/api/cases/${id}${path}`, body));

const WAITS = [600, 1500, 3000, 6000], LAST = ['done', 'empty', 'unread', 'error'];
const nap = ms => new Promise(done => { const go = () => { clearTimeout(timer); removeEventListener('online', go); done(); }, timer = setTimeout(go, ms); addEventListener('online', go); });
export const newKey = () => Array.from(crypto.getRandomValues(new Uint8Array(16)), b => b.toString(16).padStart(2, '0')).join('');

// The parts of one request, each once. When the connection breaks, it comes back with the same key and goes on where it stopped.
async function* parts(path, form) {
  let seen = 0;
  for (let miss = 0; ; miss++) {
    let at = 0, ended = false;
    try {
      for await (const e of stream(path, form)) {
        if (e.type === 'joined') { if (!e.again) seen = 0; continue; }
        if (at++ < seen) continue;
        seen = at; miss = 0; ended ||= LAST.includes(e.type); yield e;
      }
      if (ended) return; throw new Fail('offline');                            // it closed before the end
    } catch (e) { if (e.code !== 'offline' || miss >= WAITS.length) throw e; if (!navigator.onLine) toast(t('e_net'), true); await nap(WAITS[miss]); }
  }
}

// Sends words, a recording or a photo, and passes each part on as it comes. Gives back the id of the paperwork, if any.
// on.lost: it could not be sent or done. Calling request again with the same fields.key does not do or pay for anything twice.
export async function request(path, fields, on = {}) {
  const form = new FormData(); let id = fields.case || null, said = false, lost = false; fields = {...fields, key: fields.key ?? newKey()};
  for (const [k, v] of Object.entries({lang: S.picked || fields.case ? S.lang : 'auto', state: S.place, office: fields.case ? '' : S.office, who: fields.case ? '' : S.who, ...fields})) if (Array.isArray(v)) { if (v[0]) form.set(k, ...v); } else if (v) form.set(k, v);
  if (id) put({id, busy: {letter: true}}, 'busy');
  try {
    for await (const e of parts(path, form)) {
      if (e.type === 'heard') { if (e.lang !== S.lang && !fields.case) await setLang(e.lang, S.picked); on.heard?.(e); if (e.note) toast(e.note); }
      else if (e.type === 'empty') { toast(t('e_empty'), true); on.nothing?.(); }
      else if (e.type === 'unread') { toast(t('e_unread'), true); on.nothing?.(); }
      else if (e.type === 'reply') on.reply?.(e);
      else if (e.type === 'receipt') on.receipt?.(e);
      else if (e.type === 'case') { id = e.case.id; S.who = ''; put({letter: null, steps: [], ...cases.get(id), ...e.case, notice: on.notice ?? cases.get(id)?.notice, busy: path.endsWith('ask') ? {letter: !e.case.submitted, answer: !fields.case} : {answer: true}}, 'new'); on.case?.(id); }
      else if (e.type === 'notice') { on.notice = e.notice; if (id) put({id, notice: e.notice}, 'notice'); on.read?.(e.notice); }
      else if (e.type === 'answer') { const {type, ...a} = e; put({id, ...a, busy: {...cases.get(id).busy, answer: false}}, 'answer'); }
      else if (e.type === 'letter') { put({...cases.get(id), ...e.case, letter: e.letter, busy: {...cases.get(id).busy, letter: false}}, 'letter'); }
      else if (e.type === 'choices') put({id, choices: e}, 'choices');
      else if (e.type === 'say' && !said) { said = true; if (langOf(S.lang).voice) play(`/api/say/${e.id}`).catch(() => {}); }
      else if (e.type === 'failed') { put({id, busy: {...cases.get(id).busy, [e.part]: false}}, 'failed'); toast(t('e_failed'), true); }
      else if (e.type === 'error') { lost = true; toast(t('e_failed'), true); on.nothing?.(); }
    }
    if (id) { const c = cases.get(id); put({...await api(`/api/cases/${id}`), choices: c.choices, busy: {}}); }
  } catch (e) { lost = true; oops(e); if (id) put({id, busy: {}}); on.nothing?.(); }
  if (lost && !id) on.lost?.(fields.key);
  return id;
}

export async function watch(id) {                                             // Arzi is still writing, but for a page that is gone: look until it is there
  for (let miss = 0; cases.get(id)?.writing && miss < 5;) { await nap(1500); if (cases.get(id)?.busy?.letter) return; try { await fetchCase(id); miss = 0; } catch { miss++; } }
}
export async function writeAgain(id) {                                         // what is missing, from the words that are saved
  put({id, busy: {letter: !cases.get(id).letter, answer: !cases.get(id).steps?.length}}, 'busy');
  try { for await (const e of stream(`/api/cases/${id}/again`, new FormData())) if (e.type === 'failed' || e.type === 'error') toast(t('e_failed'), true); } catch (e) { if (e.code !== 'not_missing') oops(e); }
  try { put({...await api(`/api/cases/${id}`), busy: {}}); } catch { put({id, busy: {}}); } watch(id);
}

export async function smallPhoto(file) {                                       // a smaller copy, which also leaves out where the photo was taken
  if (!/^image\//.test(file.type)) return file;
  try {
    const pic = await createImageBitmap(file, {imageOrientation: 'from-image'}), k = Math.min(1, 2000 / Math.max(pic.width, pic.height)), c = document.createElement('canvas');
    c.width = pic.width * k; c.height = pic.height * k; c.getContext('2d').drawImage(pic, 0, 0, c.width, c.height);
    return await new Promise(done => c.toBlob(b => done(b ?? file), 'image/jpeg', .88));
  } catch { return file; }
}
export async function readNotice(file, on = {}, key = newKey()) {
  const small = await smallPhoto(file), url = /^image\//.test(small.type) ? URL.createObjectURL(small) : null;
  return request('/api/notice', {key, lang: S.lang, image: [small, small.type === 'application/pdf' ? 'notice.pdf' : 'notice.jpg']}, {...on, case: id => { put({id, photo: url}, 'photo'); on.case?.(id); }});
}
