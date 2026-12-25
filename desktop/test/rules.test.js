// What the shell allows. The page comes over the network, so nothing that it sends is taken as it is.
const test = require('node:test'), assert = require('node:assert/strict');
const rules = require('../rules');
const HOME = 'https://arzi.example';

test('only Arzi itself opens inside the window', () => {
  assert.ok(rules.same('https://arzi.example/#/work', HOME));
  for (const url of ['http://arzi.example/', 'https://arzi.example.evil.com/', 'https://arzi.example:8443/', 'file:///C:/x.html', 'about:blank', 'nonsense', '']) assert.ok(!rules.same(url, HOME), url);
});

test('links to other sites go to the browser, and nothing else can be started from a page', () => {
  for (const url of ['https://cic.gov.in/x.pdf', 'https://wa.me/?text=a', 'mailto:a@b.in', 'tel:1950']) assert.ok(rules.outside(url), url);
  for (const url of ['file:///C:/Windows/System32/calc.exe', 'javascript:alert(1)', 'ms-msdt:/id', 'http://plain.example/', 'C:\\x.exe', '']) assert.ok(!rules.outside(url), url);
});

test('a notice is a photo or a PDF, by its first bytes and not by its name', () => {
  assert.equal(rules.kind(Buffer.from([0xff, 0xd8, 0xff])), 'image/jpeg');
  assert.equal(rules.kind(Buffer.from('%PDF-1.7')), 'application/pdf');
  assert.equal(rules.kind(Buffer.from([0x89, 0x50, 0x4e, 0x47])), 'image/png');
  assert.equal(rules.kind(Buffer.from('RIFF0000WEBPVP8 ')), 'image/webp');
  assert.equal(rules.kind(Buffer.from('RIFF0000WAVEfmt ')), null);
  assert.equal(rules.kind(Buffer.from('MZ')), null);
});

test('a file name keeps every script and drops what a disk refuses', () => {
  assert.equal(rules.fileName('राशन कार्ड: मुलीचे नाव / 2026?'), 'राशन कार्ड मुलीचे नाव 2026');
  assert.equal(rules.fileName('..\\..\\evil'), 'evil');
  assert.equal(rules.fileName('   '), 'Arzi');
  assert.ok(rules.fileName('अ'.repeat(400)).length <= 80);
});

test('the tray takes short plain words and at most three dates', () => {
  const got = rules.menu({words: {talk: 'क्या चाहिए, बोलिए', quit: 'x'.repeat(500), evil: 'no', work: 7}, dates: [
    {id: 'abc-1', title: 'Ration card', when: '9 January'}, {id: '../x', title: 'a', when: 'b'}, {id: 'c2', title: 'B'.repeat(300), when: '1'}, {id: 'c3', title: 'C', when: '2'}, {id: 'c4', title: 'D', when: '3'}]});
  assert.equal(got.words.talk, 'क्या चाहिए, बोलिए');
  assert.equal(got.words.quit.length, 200);
  assert.equal(got.words.evil, undefined);
  assert.equal(got.words.work, rules.WORDS.work);
  assert.deepEqual(got.dates.map(d => d.id), ['abc-1', 'c2', 'c3']);
  assert.ok(got.dates[1].title.length <= 60);
  assert.deepEqual(rules.menu(null), {words: rules.WORDS, dates: [], lang: 'en-IN'});
  assert.equal(rules.menu({lang: 'kok-IN'}).lang, 'kok-IN');
  assert.equal(rules.menu({lang: '"><script>'}).lang, 'en-IN');
  assert.deepEqual(rules.menu({dates: 'x', words: []}).dates, []);
});

test('a file given at the start is found among the switches', () => {
  assert.equal(rules.given(['C:\\Arzi.exe', '--hidden', 'C:\\Users\\a\\notice.PDF']), 'C:\\Users\\a\\notice.PDF');
  assert.equal(rules.given(['/usr/bin/arzi', '.']), null);
  assert.equal(rules.given(['x', '--file=a.pdf']), null);
});

test('the tray shows the next dates, and each line does one thing', () => {
  const did = [], act = new Proxy({}, {get: (_, k) => (...x) => did.push([k, ...x.filter(v => typeof v !== 'object')])});
  const {words, dates} = rules.menu({words: {quit: 'Band karo'}, dates: [{id: 'a1', title: 'Ration card', when: '9 January'}]});
  const items = rules.tray({words, dates, keys: 'Control+Shift+Space', login: true}, act);
  const line = text => items.find(i => i.label?.startsWith(text));
  assert.equal(line('Say what you need').accelerator, 'Control+Shift+Space');
  assert.equal(line('Ration card').label, 'Ration card: 9 January');
  assert.equal(line('Open when').checked, true);
  for (const text of ['Say what', 'Read a', 'Ration card', 'My paperwork', 'Band karo']) line(text).click();
  assert.deepEqual(did, [['talk'], ['notice'], ['open', 'a1'], ['open', ''], ['quit']]);
  const few = rules.tray({words, dates: [], keys: null, login: null}, act);
  assert.equal(few.find(i => i.label === words.talk).accelerator, undefined);
  assert.ok(!few.some(i => i.type === 'checkbox'), 'no line for what this system cannot do');
  assert.ok(few.every((i, n) => i.type !== 'separator' || (few[n - 1] && few[n - 1].type !== 'separator')), 'no two lines in a row');
});

test('an ampersand in a title is shown, not taken as a shortcut letter', () => {
  const {words, dates} = rules.menu({dates: [{id: 'a', title: 'Shop & Co', when: '1 May'}]});
  assert.ok(rules.tray({words, dates}, {}).some(i => i.label === 'Shop && Co: 1 May'));
});

test('a window comes back where it was, unless that screen is gone', () => {
  const screens = [{x: 0, y: 0, width: 1920, height: 1040}];
  assert.deepEqual(rules.place({x: 100, y: 80, width: 1200, height: 800}, screens), {x: 100, y: 80, width: 1200, height: 800});
  assert.deepEqual(rules.place({x: 2500, y: 80, width: 1200, height: 800}, screens), {width: 1200, height: 800});
  assert.deepEqual(rules.place({x: 'a', width: 9e9}, screens), {width: 1280, height: 820});
  assert.deepEqual(rules.place(null, screens), {width: 1280, height: 820});
  assert.deepEqual(rules.place(undefined, [{x: 0, y: 0, width: 1093, height: 574}]), {width: 1093, height: 574}, 'a small laptop screen');
});
