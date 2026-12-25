// Arzi for laptops: a window around Arzi's own site, and the few things that a site cannot do by itself.
//   - a shortcut that opens Arzi and starts listening, from any program
//   - a place near the clock that keeps reminders ringing after the window is closed
//   - a notice given as a file, and both copies of a letter saved as one PDF
// The page comes over the network, so it gets no Node, and whatever it sends goes through rules.js.
'use strict';
const {app, BrowserWindow, Menu, Notification, Tray, dialog, globalShortcut, ipcMain, net, screen, session, shell, systemPreferences} = require('electron');
const fs = require('node:fs'), path = require('node:path');
const rules = require('./rules'), pkg = require('./package.json');

const HOME = new URL((!app.isPackaged && process.env.ARZI_URL) || pkg.arziUrl).origin;
const MAC = process.platform === 'darwin', KEYS = 'CommandOrControl+Shift+Space', HIDDEN = '--hidden';
const icon = name => path.join(__dirname, 'icons', name), KEPT = () => path.join(app.getPath('userData'), 'arzi.json');
let win = null, near = null, ready = false, asked = null, leaving = false, closing = false, waiting = null, keys = null, menu = rules.menu(null), kept = {};

// the window --------------------------------------------------------------------------------------------------
function open(hidden) {
  win = new BrowserWindow({
    ...rules.place(kept.box, screen.getAllDisplays().map(d => d.workArea)), minWidth: 640, minHeight: 560, show: false, paintWhenInitiallyHidden: !hidden,
    title: 'Arzi', icon: icon('app.png'), backgroundColor: '#14163a', titleBarStyle: MAC ? 'hiddenInset' : 'hidden', titleBarOverlay: MAC ? {height: 44} : {color: '#00000000', symbolColor: '#ffffff', height: 44},
    webPreferences: {preload: path.join(__dirname, 'preload.js'), sandbox: true, contextIsolation: true, nodeIntegration: false, spellcheck: false},
  });
  const page = win.webContents;
  if (kept.box?.full) win.maximize();
  if (!hidden) win.once('ready-to-show', show);
  page.setWindowOpenHandler(({url}) => { away(url); return {action: 'deny'}; });
  page.on('will-navigate', e => { if (!rules.same(e.url, HOME)) { e.preventDefault(); away(e.url); } });
  page.on('did-navigate', (_, url, status) => { ready = false; if (rules.same(url, HOME)) { if (status >= 500) offline(); else clearInterval(waiting); } });
  page.on('did-fail-load', (_, code, why, url, main) => { if (main && code !== -3 && rules.same(url, HOME)) offline(); });   // -3: another page took its place
  page.on('render-process-gone', (_, x) => { if (x.reason !== 'clean-exit') home(); });
  page.on('context-menu', (_, p) => {
    const can = p.editFlags, items = p.isEditable ? [{role: 'cut', enabled: can.canCut}, {role: 'copy', enabled: can.canCopy}, {role: 'paste', enabled: can.canPaste}] : p.selectionText.trim() ? [{role: 'copy'}] : [];
    if (items.length) Menu.buildFromTemplate(items).popup({window: win});
  });
  win.on('close', e => {
    kept.box = {...win.getNormalBounds(), full: win.isMaximized()}; keep();
    closing = leaving || !(MAC || menu.dates.length); if (closing) return;      // nothing to remind of: closing the window closes Arzi
    e.preventDefault(); win.hide();
    if (menu.dates.length && !kept.told) { kept.told = true; keep(); new Notification({title: 'Arzi', body: menu.words.stays, icon: icon('app.png')}).show(); }
  });
  page.on('will-prevent-unload', e => { if (closing) e.preventDefault(); });     // a call may hold the page, but never the window
  win.on('session-end', () => { leaving = true; });
  home(hidden ? '#/work' : '');                                                // the list needs no drawing while nobody looks
}
const home = (where = '') => win.loadURL(`${HOME}/${where}`).catch(() => {});  // a failure shows the page below
function show() { if (!win) return; if (win.isMinimized()) win.restore(); win.show(); win.focus(); }
function away(url) { if (rules.outside(url)) shell.openExternal(url); }
function offline() {                                                           // and it goes away by itself when the connection is back
  win.loadFile('offline.html', {query: {home: HOME, lang: menu.lang, words: menu.words.offline, again: menu.words.again}});
  clearInterval(waiting); waiting = setInterval(async () => { try { if ((await net.fetch(`${HOME}/health`)).ok) { clearInterval(waiting); home(); } } catch { /* still away */ } }, 3000);
}

// what the shell asks of the page. Before the page is ready, the last wish waits. --------------------------------
function tell(what) {
  show(); if (ready) return win.webContents.send('arzi', what);
  asked = {what, at: Date.now()}; const at = win.webContents.getURL(); if (rules.same(at, HOME) && new URL(at).pathname !== '/') home();
}
const act = {
  talk: () => tell({do: 'talk'}), open: id => tell({do: 'open', id}), quit: () => { leaving = true; app.quit(); },
  login: on => app.setLoginItemSettings({openAtLogin: on, args: [HIDDEN]}),
  notice: async () => { show(); const {filePaths: [file]} = await dialog.showOpenDialog(win, {properties: ['openFile'], filters: [{name: menu.words.notice, extensions: ['jpg', 'jpeg', 'png', 'webp', 'pdf']}]}); if (file) read(file); },
};
async function read(file) {
  let type = null, bytes;
  try { if ((await fs.promises.stat(file)).size <= rules.MOST) { bytes = await fs.promises.readFile(file); type = rules.kind(bytes); } } catch { /* it says so below */ }
  tell(type ? {do: 'notice', type, bytes} : {do: 'unread'});
}
function draw() {
  const items = rules.tray({...menu, keys, login: process.platform === 'linux' ? null : app.getLoginItemSettings({args: [HIDDEN]}).openAtLogin}, act);
  try { near ??= new Tray(icon(MAC ? 'trayTemplate.png' : 'tray.png')); } catch { return; }   // some Linux desktops have no such place
  near.setToolTip('Arzi'); near.setContextMenu(Menu.buildFromTemplate(items)); near.removeAllListeners('click'); if (!MAC) near.on('click', show);
}

// what the page asks of the shell ------------------------------------------------------------------------------------
const ours = e => e.senderFrame === win?.webContents.mainFrame && rules.same(e.senderFrame.url, HOME);
ipcMain.on('menu', (e, x) => {
  if (!ours(e)) return; menu = rules.menu(x); kept.menu = {words: menu.words, lang: menu.lang}; keep(); draw(); ready = true;
  if (asked && Date.now() - asked.at < 15000) tell(asked.what); asked = null;   // later, a microphone that opens by itself would only surprise
});
ipcMain.on('look', (e, dark) => { if (ours(e) && !MAC) win.setTitleBarOverlay({color: '#00000000', symbolColor: dark === true ? '#ffffff' : '#14162e'}); });
ipcMain.on('show', e => { if (ours(e)) show(); });
ipcMain.handle('pdf', async (e, title) => {
  if (!ours(e)) return false;
  const {filePath} = await dialog.showSaveDialog(win, {defaultPath: path.join(app.getPath('documents'), `${rules.fileName(title)}.pdf`), filters: [{name: 'PDF', extensions: ['pdf']}]});
  if (!filePath) return false;
  await fs.promises.writeFile(filePath, await win.webContents.printToPDF({preferCSSPageSize: true, printBackground: true, generateTaggedPDF: true}));
  shell.openPath(filePath); return true;
});

function keep() { try { fs.writeFileSync(KEPT(), JSON.stringify(kept)); } catch { /* a full disk must not stop Arzi */ } }
function guard(s) {
  const may = (what, url, media) => rules.same(url, HOME) && (['notifications', 'clipboard-sanitized-write'].includes(what) || (what === 'media' && media.every(m => m === 'audio')));
  s.setPermissionRequestHandler(async (_, what, answer, d) => { const yes = may(what, d.requestingUrl, d.mediaTypes ?? []); answer(yes && (what !== 'media' || !MAC || await systemPreferences.askForMediaAccess('microphone'))); });
  s.setPermissionCheckHandler((_, what, from, d) => may(what, from, d.mediaType ? [d.mediaType] : []));
  s.on('will-download', (_, item) => {                                          // only a reminder is ever downloaded: it opens in the calendar
    if (!rules.same(item.getURL(), HOME) || !item.getURL().endsWith('/reminder.ics')) return item.cancel();
    const file = path.join(app.getPath('temp'), `arzi-reminder-${Date.now()}.ics`); item.setSavePath(file);
    item.once('done', async (_, how) => { if (how === 'completed' && await shell.openPath(file)) shell.showItemInFolder(file); });
  });
}

if (!app.requestSingleInstanceLock()) app.quit();
else {
  app.setAppUserModelId(pkg.build?.appId ?? 'in.arzi.desktop');                 // Windows shows reminders under this name
  app.on('second-instance', (_, argv) => { const file = rules.given(argv); if (file) read(file); else show(); });
  app.on('before-quit', () => { leaving = true; }); app.on('window-all-closed', () => app.quit()); app.on('activate', show);
  app.on('open-file', (e, file) => { e.preventDefault(); app.whenReady().then(() => read(file)); });
  app.whenReady().then(() => {
    try { kept = JSON.parse(fs.readFileSync(KEPT(), 'utf8')) ?? {}; } catch { /* the first start */ }
    menu = rules.menu(kept.menu); guard(session.defaultSession);
    Menu.setApplicationMenu(Menu.buildFromTemplate([...(MAC ? [{role: 'appMenu'}] : []), {role: 'editMenu'}, {label: 'View', submenu: [{role: 'reload'}, {role: 'resetZoom'}, {role: 'zoomIn'}, {role: 'zoomOut'}, {role: 'togglefullscreen'}, ...(app.isPackaged ? [] : [{role: 'toggleDevTools'}])]}, {role: 'windowMenu'}]));
    open(process.argv.includes(HIDDEN)); if (globalShortcut.register(KEYS, act.talk)) keys = KEYS; draw();
    const file = rules.given(process.argv); if (file) read(file);
  });
}
