import { useEffect, useState } from "react"
import Waveform from "./Waveform"

export default function App() {
  const [state, setState] = useState("idle")
  const [panel, setPanel] = useState(null)

  useEffect(() => {
    window.jarvis.onPythonEvent((msg) => {
      if (msg.type === "state") setState(msg.state)
    })

    window.jarvis.onPanel((name) => {
      setPanel(name)
    })
  }, [])

  return (
    <div className="app">
      <Waveform mode={state} />
      {panel && <Panel name={panel} onClose={() => setPanel(null)} />}
    </div>
  )
}

function Panel({ name, onClose }) {
  return (
    <div style={panelStyle}>
      <div style={panelHeader}>
        <span>{name}</span>
        <button onClick={onClose}>✕</button>
      </div>

      <div style={{ padding: 20 }}>
        {name === "settings" && "Settings go here"}
        {name === "history" && "Command history goes here"}
        {name === "chatlog" && "Chat log goes here"}
      </div>
    </div>
  )
}

const panelStyle = {
  position: "fixed",
  top: 0,
  right: 0,
  width: 320,
  height: "100%",
  background: "#111",
  color: "white",
  boxShadow: "-4px 0 20px rgba(0,0,0,0.6)",
  zIndex: 10,
}

const panelHeader = {
  display: "flex",
  justifyContent: "space-between",
  padding: "12px 16px",
  borderBottom: "1px solid #333",
}
