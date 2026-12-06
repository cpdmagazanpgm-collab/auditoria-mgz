// Auditoria Magazan - Electron main process
const { app, BrowserWindow, ipcMain, dialog, Menu } = require('electron');
const path = require('path');
const fs = require('fs');
const os = require('os');

const APP_DIR = path.join(os.homedir(), '.auditoria_magazan');
if (!fs.existsSync(APP_DIR)) fs.mkdirSync(APP_DIR, { recursive: true });

const CONFIG_FILE   = path.join(APP_DIR, 'config.json');
const BIPADOS_FILE  = path.join(APP_DIR, 'bipados.json');
const RELATORIO_FILE = path.join(APP_DIR, 'relatorio.json');

function readJson(file, def) {
  for (const candidate of [file, file + '.bak']) {
    try { return JSON.parse(fs.readFileSync(candidate, 'utf8')); }
    catch (e) {}
  }
  return def;
}
function writeJson(file, data) {
  const tmp = file + '.tmp';
  const bak = file + '.bak';
  try {
    if (fs.existsSync(file)) {
      try { fs.copyFileSync(file, bak); } catch (e) {}
    }
    fs.writeFileSync(tmp, JSON.stringify(data, null, 2), 'utf8');
    fs.renameSync(tmp, file);
    return true;
  } catch (e) {
    try { if (fs.existsSync(tmp)) fs.unlinkSync(tmp); } catch (err) {}
    return false;
  }
}

function tempHtmlPath(prefix) {
  const safePrefix = String(prefix || 'relatorio').replace(/[^a-z0-9_-]/gi, '_');
  return path.join(APP_DIR, `${safePrefix}_${Date.now()}_${Math.random().toString(16).slice(2)}.html`);
}

function writeTempHtml(htmlContent, prefix) {
  const file = tempHtmlPath(prefix);
  fs.writeFileSync(file, htmlContent, 'utf8');
  return file;
}

function cleanupFile(file) {
  try { if (file && fs.existsSync(file)) fs.unlinkSync(file); } catch (e) {}
}

let mainWindow;

function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1280,
    height: 780,
    minWidth: 1100,
    minHeight: 620,
    autoHideMenuBar: true,
    backgroundColor: '#0B2A64',
    webPreferences: {
      preload: path.join(__dirname, 'preload.js'),
      contextIsolation: true,
      nodeIntegration: false
    }
  });
  Menu.setApplicationMenu(null);
  mainWindow.loadFile(path.join(__dirname, 'index.html'));
}

app.whenReady().then(createWindow);
app.on('window-all-closed', () => { if (process.platform !== 'darwin') app.quit(); });
app.on('activate', () => { if (BrowserWindow.getAllWindows().length === 0) createWindow(); });

// ---------- IPC ----------
ipcMain.handle('config:load', () => readJson(CONFIG_FILE, { banco_txt: '', loja: 'LOJA 36 - PARAGOMINAS' }));
ipcMain.handle('config:save', (e, cfg) => writeJson(CONFIG_FILE, cfg));

ipcMain.handle('bipados:load',    () => readJson(BIPADOS_FILE, []));
ipcMain.handle('bipados:save',    (e, data) => writeJson(BIPADOS_FILE, data));

ipcMain.handle('relatorio:load',  () => readJson(RELATORIO_FILE, []));
ipcMain.handle('relatorio:save',  (e, data) => writeJson(RELATORIO_FILE, data));

ipcMain.handle('dialog:openTxt', async () => {
  const r = await dialog.showOpenDialog(mainWindow, {
    title: 'Selecionar banco de produtos',
    filters: [{ name: 'Texto', extensions: ['txt'] }, { name: 'Todos', extensions: ['*'] }],
    properties: ['openFile']
  });
  return r.canceled ? null : r.filePaths[0];
});

ipcMain.handle('dialog:saveTxt', async (e, sugestao) => {
  const sug = String(sugestao || 'auditoria.txt');
  const ehBanco = /banco_produtos|banco.*editado/i.test(sug) || /\.txt$/i.test(sug);
  const r = await dialog.showSaveDialog(mainWindow, {
    title: ehBanco ? 'Salvar como' : 'Salvar relatório',
    defaultPath: sug,
    filters: [{ name: 'PDF', extensions: ['pdf'] }, { name: 'Texto', extensions: ['txt'] }, { name: 'CSV', extensions: ['csv'] }]
  });
  return r.canceled ? null : r.filePath;
});

ipcMain.handle('fs:readFile', (e, filePath) => {
  try { return fs.readFileSync(filePath, 'utf8'); }
  catch (err) {
    try { return fs.readFileSync(filePath, 'latin1'); }
    catch (err2) { return null; }
  }
});

ipcMain.handle('fs:writeFile', (e, filePath, content) => {
  try { fs.writeFileSync(filePath, content, 'utf8'); return true; }
  catch (err) { return false; }
});

ipcMain.handle('app:print', () => {
  if (mainWindow) mainWindow.webContents.print({ silent: false, printBackground: true });
});

// Abre uma janela dedicada com o HTML já pronto e dispara impressão.
// Usa arquivo temporário em vez de data:URL para suportar relatórios grandes.
ipcMain.handle('app:printHtml', async (e, htmlContent) => {
  let tempFile = null;
  try {
    tempFile = writeTempHtml(htmlContent, 'relatorio_print');
    const printWin = new BrowserWindow({
      width: 1100, height: 780,
      autoHideMenuBar: true,
      backgroundColor: '#ffffff',
      title: 'Imprimir - Auditoria Magazan',
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    printWin.on('closed', () => cleanupFile(tempFile));
    await printWin.loadFile(tempFile);
    setTimeout(() => {
      printWin.webContents.print({ silent: false, printBackground: true }, () => {
        cleanupFile(tempFile);
      });
    }, 300);
    return true;
  } catch (err) {
    cleanupFile(tempFile);
    return false;
  }
});

ipcMain.handle('app:savePdf', async (e, htmlContent, filePath) => {
  let pdfWin;
  let tempFile = null;
  try {
    tempFile = writeTempHtml(htmlContent, 'relatorio_pdf');
    pdfWin = new BrowserWindow({
      width: 1100, height: 780,
      show: false,
      autoHideMenuBar: true,
      backgroundColor: '#ffffff',
      title: 'Salvar PDF - Auditoria Magazan',
      webPreferences: { contextIsolation: true, nodeIntegration: false }
    });
    await pdfWin.loadFile(tempFile);
    const pdf = await pdfWin.webContents.printToPDF({
      printBackground: true,
      landscape: true,
      pageSize: 'A4'
    });
    fs.writeFileSync(filePath, pdf);
    return true;
  } catch (err) {
    return false;
  } finally {
    cleanupFile(tempFile);
    if (pdfWin && !pdfWin.isDestroyed()) pdfWin.close();
  }
});
