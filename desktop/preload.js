// The only door between the page and the shell. The page can ask for exactly these things.
const {contextBridge, ipcRenderer} = require('electron');
let hear = () => {};
ipcRenderer.on('arzi', (_, what) => hear(what));
contextBridge.exposeInMainWorld('arziDesktop', {
  mac: process.platform === 'darwin',
  menu: x => ipcRenderer.send('menu', x),               // the person's words and next dates, for the menu near the clock
  look: dark => ipcRenderer.send('look', dark === true),   // light window buttons on a dark page
  show: () => ipcRenderer.send('show'),
  pdf: title => ipcRenderer.invoke('pdf', String(title)),
  on: fn => { hear = fn; },
});
