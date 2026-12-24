import { app, BrowserWindow, Menu, ipcMain } from "electron"
import path from "path"
import { spawn } from "child_process"
import { fileURLToPath } from "url"

const __filename = fileURLToPath(import.meta.url)
const __dirname = path.dirname(__filename)
// ================================
// GLOBALS
// ================================

let mainWindow
let pyProcess = null

// ================================
// CREATE WINDOW
// ================================
function createWindow() {
  mainWindow = new BrowserWindow({
    width: 1000,
    height: 700,
    autoHideMenuBar: false,
    webPreferences: {
      preload: path.join(__dirname, "preload.js"),
      contextIsolation: true,
    }

  })

  mainWindow.loadURL("http://localhost:5173")



}

// ================================
// START PYTHON ENGINE
// ================================
function startPython() {
  const scriptPath = path.join(
    process.cwd(),
    "..",
    "backend",
    "jarvis_engine.py"
  )

  console.log("Starting Python engine:", scriptPath)

  pyProcess = spawn("python", [scriptPath], {
    stdio: ["pipe", "pipe", "pipe"],
    windowsHide: true
  })

  pyProcess.stdout.setEncoding("utf8")
  pyProcess.stdout.on("data", (data) => {
    const lines = data.split("\n").map(l => l.trim()).filter(Boolean)

    for (const line of lines) {
      try {
        const msg = JSON.parse(line)
        mainWindow?.webContents.send("py:event", msg)
      } catch {
        console.log("[PYTHON]", line)
      }
    }
  })

  pyProcess.stderr.setEncoding("utf8")
  pyProcess.stderr.on("data", (err) => {
    console.error("[PYTHON ERROR]", err)
    mainWindow?.webContents.send("py:event", {
      type: "error",
      message: err
    })
  })

  pyProcess.on("close", (code) => {
    console.log("Python exited with code", code)
    mainWindow?.webContents.send("py:event", {
      type: "state",
      state: "python-exited",
      code
    })
  })
}

// ================================
// SEND COMMANDS TO PYTHON
// ================================
ipcMain.on("py:send", (_evt, payload) => {
  if (!pyProcess || !pyProcess.stdin.writable) return
  pyProcess.stdin.write(JSON.stringify(payload) + "\n")
})

// ================================
// MENU
// ================================
function createMenu() {
  const template = [
    {
      label: "Menu",
      submenu: [
        { label: "Settings", click: () => mainWindow.webContents.send("ui:panel", "settings") },
        { label: "Command History", click: () => mainWindow.webContents.send("ui:panel", "history") },
        { label: "Chat Log", click: () => mainWindow.webContents.send("ui:panel", "chatlog") },
        { type: "separator" },
        { label: "Exit", role: "quit" }
      ]
    }
  ]

  Menu.setApplicationMenu(Menu.buildFromTemplate(template))
}

// ================================
// APP LIFECYCLE
// ================================
app.whenReady().then(() => {
  createMenu()
  createWindow()
  startPython()
})

app.on("before-quit", () => {
  try {
    pyProcess?.stdin?.write(JSON.stringify({ type: "exit" }) + "\n")
    pyProcess?.kill()
  } catch {}
})
