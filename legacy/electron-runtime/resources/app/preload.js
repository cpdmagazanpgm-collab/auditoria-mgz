const { contextBridge, ipcRenderer } = require('electron');

contextBridge.exposeInMainWorld('api', {
  loadConfig:     ()      => ipcRenderer.invoke('config:load'),
  saveConfig:     (cfg)   => ipcRenderer.invoke('config:save', cfg),
  loadBipados:    ()      => ipcRenderer.invoke('bipados:load'),
  saveBipados:    (d)     => ipcRenderer.invoke('bipados:save', d),
  loadRelatorio:  ()      => ipcRenderer.invoke('relatorio:load'),
  saveRelatorio:  (d)     => ipcRenderer.invoke('relatorio:save', d),
  openTxt:        ()      => ipcRenderer.invoke('dialog:openTxt'),
  saveTxt:        (s)     => ipcRenderer.invoke('dialog:saveTxt', s),
  readFile:       (p)     => ipcRenderer.invoke('fs:readFile', p),
  writeFile:      (p, c)  => ipcRenderer.invoke('fs:writeFile', p, c),
  print:          ()      => ipcRenderer.invoke('app:print'),
  printHtml:      (html)  => ipcRenderer.invoke('app:printHtml', html),
  savePdf:        (html, p) => ipcRenderer.invoke('app:savePdf', html, p)
});
