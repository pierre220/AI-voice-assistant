const { contextBridge, ipcRenderer } = require("electron")

contextBridge.exposeInMainWorld("jarvis", {
  sendToPython: (payload) => ipcRenderer.send("py:send", payload),
  onPythonEvent: (callback) =>
    ipcRenderer.on("py:event", (_event, msg) => callback(msg)),
  onPanel: (callback) =>
    ipcRenderer.on("ui:panel", (_event, panel) => callback(panel)),
})
