// The person's paperwork as the page knows it, and the stream that fills it in while Arzi is still writing.
import {S, api, stream, setLang, t, toast, oops, langOf} from '/static/core.js';
import {play} from '/static/voice.js';

export const cases = new Map();                                                // id -> what the server said last
const tell = (id, kind) => dispatchEvent(new CustomEvent('case', {detail: {id, kind}}));
export const put = (c, kind = 'all') => { cases.set(c.id, {...cases.get(c.id), ...c}); tell(c.id, kind); return cases.get(c.id); };
export async function fetchCase(id) { return put(await api(`/api/cases/${id}`)); }
export const act = async (id, path, body) => put(await api(`/api/cases/${id}${path}`, body));

// Sends words, a recording or a photo, and passes each part on as it comes. Gives back the id of the paperwork, if any.
export async function request(path, fields, on = {}) {
  const form = new FormData(); let id = fields.case || null, said = false;
  for (const [k, v] of Object.entries({lang: S.picked || fields.case ? S.lang : 'auto', state: S.place, who: fields.case ? '' : S.who, ...fields})) if (Array.isArray(v)) form.set(k, ...v); else if (v) form.set(k, v);
  if (id) put({id, busy: {letter: true}}, 'busy');
  try {
    for await (const e of stream(path, form)) {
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
      else if (e.type === 'error') { toast(t('e_failed'), true); on.nothing?.(); }
    }
    if (id) { const c = cases.get(id); put({...await api(`/api/cases/${id}`), choices: c.choices, busy: {}}); }
  } catch (e) { oops(e); if (id) put({id, busy: {}}); on.nothing?.(); }
  return id;
}

export async function smallPhoto(file) {                                       // a smaller copy, which also leaves out where the photo was taken
  if (!/^image\//.test(file.type)) return file;
  try {
    const pic = await createImageBitmap(file, {imageOrientation: 'from-image'}), k = Math.min(1, 2000 / Math.max(pic.width, pic.height)), c = document.createElement('canvas');
    c.width = pic.width * k; c.height = pic.height * k; c.getContext('2d').drawImage(pic, 0, 0, c.width, c.height);
    return await new Promise(done => c.toBlob(b => done(b ?? file), 'image/jpeg', .88));
  } catch { return file; }
}
export async function readNotice(file, on = {}) {
  const small = await smallPhoto(file), url = /^image\//.test(small.type) ? URL.createObjectURL(small) : null;
  return request('/api/notice', {lang: S.lang, image: [small, small.type === 'application/pdf' ? 'notice.pdf' : 'notice.jpg']}, {...on, case: id => { put({id, photo: url}, 'photo'); on.case?.(id); }});
}
