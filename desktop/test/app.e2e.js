// Drives the real laptop app against a real Arzi server without a key (so nothing is sent to Sarvam and nothing costs).
// The one saved letter comes from case.json. Run with: npm run e2e
const test = require('node:test'), assert = require('node:assert/strict');
const {spawn} = require('node:child_process'), fs = require('node:fs'), os = require('node:os'), path = require('node:path');
const {_electron} = require('playwright-core');

const ROOT = path.join(__dirname, '..', '..'), APP = path.join(__dirname, '..'), PORT = 8033, HOME = `http://localhost:${PORT}`, tmp = fs.mkdtempSync(path.join(os.tmpdir(), 'arzi-e2e-'));
const soon = n => new Date(Date.now() + n * 864e5).toISOString().slice(0, 10), letter = JSON.parse(fs.readFileSync(path.join(__dirname, 'case.json'), 'utf8'));
const wait = async (fn, what, ms = 15000) => { for (const end = Date.now() + ms; ;) { const got = await Promise.resolve().then(fn).catch(() => null); if (got) return got; if (Date.now() > end) throw new Error(`never happened: ${what}`); await new Promise(r => setTimeout(r, 100)); } };
let server; const running = new Set();

function serve() {
  server = spawn(process.platform === 'win32' ? 'python' : 'python3', ['-m', 'uvicorn', 'app.main:app', '--port', PORT, '--log-level', 'warning'], {cwd: ROOT, env: {...process.env, SARVAM_API_KEY: '', SAMVAAD_API_KEY: '', ARZI_DB: path.join(tmp, 'e2e.db'), PYTHONPATH: ROOT}, stdio: 'ignore'});
  return wait(async () => (await fetch(`${HOME}/health`)).ok, 'the server starts', 30000);
}
async function start(name, args = [], cases = []) {
  const at = path.join(tmp, name), app = await _electron.launch({args: [APP, `--user-data-dir=${at}`, ...args], env: {...process.env, ARZI_URL: HOME}}); running.add(app); app.on('close', () => running.delete(app));
  await app.context().route('**/api/cases', r => r.fulfill({json: cases})); await app.context().route('**/api/cases/demo-1', r => r.fulfill({json: cases[0]}));
  const page = await app.firstWindow(); app.kept = () => JSON.parse(fs.readFileSync(path.join(at, 'arzi.json'), 'utf8')); return {app, page, at};
}
const seen = app => app.evaluate(({BrowserWindow}) => BrowserWindow.getAllWindows().map(w => w.isVisible()));
const send = (app, what) => app.evaluate(({BrowserWindow}, x) => BrowserWindow.getAllWindows()[0].webContents.send('arzi', x), what);
const up = page => wait(() => page.evaluate(() => document.documentElement.classList.contains('desk') && !!document.querySelector('.talk .askbar, .work .shelf, .sheet .pair')), 'the page is up');

test.before(serve); test.after(async () => { for (const a of running) await a.close().catch(() => {}); server.kill(); });

test('the page runs without Node, and its header is the title bar', async () => {
  const {app, page} = await start('a'); await up(page);
  assert.deepEqual(await page.evaluate(() => [typeof require, typeof process, typeof module, Object.keys(arziDesktop).sort().join()]), ['undefined', 'undefined', 'undefined', 'look,mac,menu,on,pdf,show']);
  const bar = await page.evaluate(() => { const css = s => getComputedStyle(document.querySelector(s)); return [css('.top').webkitAppRegion ?? css('.top').getPropertyValue('-webkit-app-region') ?? css('.top').getPropertyValue('app-region'), css('#lang').getPropertyValue('-webkit-app-region') || css('#lang').getPropertyValue('app-region'), innerWidth - document.querySelector('#lang').getBoundingClientRect().right]; });
  if (process.platform === 'win32') assert.ok(bar[2] >= 138, `the language button stays clear of the window's own buttons, ${bar[2]}`);
  assert.equal(bar[1], 'no-drag');

  // the menu near the clock follows the person's language
  await page.evaluate(() => { localStorage.setItem('arzi-lang', 'mr-IN'); localStorage.setItem('arzi-picked', '1'); location.reload(); }); await wait(() => app.kept().menu.lang === 'mr-IN', 'the shell hears the language');
  assert.match(app.kept().menu.words.work, /[\u0900-\u097f]/); assert.match(app.kept().menu.words.quit, /[\u0900-\u097f]/); await up(page);

  // links to other sites open in the browser; the window stays with Arzi
  await app.evaluate(({shell}) => { globalThis.went = []; shell.openExternal = async u => { globalThis.went.push(u); }; });
  await page.evaluate(() => { const a = Object.assign(document.createElement('a'), {href: 'https://cic.gov.in/', target: '_blank'}); a.click(); window.open('file:///C:/Windows/notepad.exe'); location.href = 'https://example.com/'; });
  await wait(async () => (await app.evaluate(() => globalThis.went)).length === 2, 'both links leave'); assert.deepEqual(await app.evaluate(() => globalThis.went), ['https://cic.gov.in/', 'https://example.com/']);
  assert.ok(page.url().startsWith(HOME)); assert.equal((await seen(app)).length, 1);

  // the camera, the place and other sites' requests are refused; the microphone is allowed
  assert.deepEqual(await page.evaluate(async () => Promise.all(['geolocation', 'camera', 'microphone', 'notifications'].map(async name => (await navigator.permissions.query({name})).state))), ['denied', 'denied', 'granted', 'granted']);

  // with nothing to remind of, closing the window closes Arzi
  const over = new Promise(done => app.on('close', done)); await app.evaluate(({BrowserWindow}) => BrowserWindow.getAllWindows()[0].close()); await over;
});

test('a letter is saved as a PDF, and its dates keep Arzi open', async () => {
  const mine = {...letter, submitted: soon(-1), clock: {...letter.clock, late: false, last: soon(14)}, plans: []}, {app, page} = await start('b', [], [mine]); await up(page);
  const pdf = path.join(tmp, 'letter.pdf');
  await app.evaluate(({dialog, shell}, file) => { dialog.showSaveDialog = async (_, o) => { globalThis.offered = o.defaultPath; return {filePath: file, canceled: false}; }; shell.openPath = async f => { globalThis.opened = f; return ''; }; }, pdf);
  await page.evaluate(() => { location.hash = '#/work/demo-1/letter'; }); await wait(() => page.evaluate(() => !!document.querySelector('.sheet .pair')), 'the letter opens');
  await page.click('.does .pdf'); await wait(() => app.evaluate(() => globalThis.opened), 'the PDF opens');
  const bytes = fs.readFileSync(pdf); assert.equal(bytes.subarray(0, 5).toString(), '%PDF-'); assert.equal((bytes.toString('latin1').match(/\/Type\s*\/Page\b/g) ?? []).length, 2, 'one page for each copy');
  assert.match(path.basename(await app.evaluate(() => globalThis.offered)), /[\u0900-\u097f].*\.pdf$/, "the file has the person's own title");

  await app.evaluate(({Notification}) => { globalThis.rang = 0; Notification.prototype.show = () => { globalThis.rang++; }; });
  await app.evaluate(({BrowserWindow}) => BrowserWindow.getAllWindows()[0].close()); assert.deepEqual(await seen(app), [false]); assert.equal(await app.evaluate(() => globalThis.rang), 1);

  // a second start shows the same window again, and a file that comes with it is read
  const notice = path.join(ROOT, 'app', 'static', 'sample-notice.jpg'); let sent = 0; await app.context().route('**/api/notice', r => { sent++; r.fulfill({contentType: 'application/x-ndjson', body: '{"type":"unread"}\n'}); });
  await new Promise(done => spawn(require('electron'), [APP, `--user-data-dir=${path.join(tmp, 'b')}`, notice], {env: {...process.env, ARZI_URL: HOME}, stdio: 'ignore'}).on('close', done));
  await wait(() => sent === 1, 'the notice is sent to be read'); assert.deepEqual(await seen(app), [true]);
  await send(app, {do: 'open', id: 'demo-1'}); await wait(() => page.evaluate(() => location.hash === '#/work/demo-1'), 'a date in the menu opens its paperwork');
  await send(app, {do: 'talk'}); await wait(() => page.evaluate(() => !!document.querySelector('.talk .typed:not([hidden])')), 'without a key, talking becomes typing');
});

test('started with the laptop, it stays out of sight', async () => {
  const {app, page} = await start('c', ['--hidden']); await wait(() => page.evaluate(() => location.hash === '#/work' && document.documentElement.classList.contains('desk')), 'the list is loaded');
  assert.deepEqual(await seen(app), [false]); await app.close();
});

test('without a connection it says so in the person\'s language, and comes back by itself', async () => {
  const at = path.join(tmp, 'd'); fs.mkdirSync(at, {recursive: true}); fs.writeFileSync(path.join(at, 'arzi.json'), JSON.stringify({menu: {lang: 'ur-IN', words: {offline: 'انٹرنیٹ نہیں ہے', again: 'پھر سے'}}}));
  server.kill(); await wait(() => fetch(`${HOME}/health`).then(() => false, () => true), 'the server is gone');
  const {app, page} = await start('d'); await wait(() => page.evaluate(() => document.querySelector('p')?.textContent === 'انٹرنیٹ نہیں ہے'), 'the words show');
  assert.deepEqual(await page.evaluate(() => [document.documentElement.dir, document.querySelector('a').textContent, document.querySelector('img').naturalWidth > 0]), ['rtl', 'پھر سے', true]);
  await serve(); await up(page); assert.ok(page.url().startsWith(HOME)); await app.close();
});
