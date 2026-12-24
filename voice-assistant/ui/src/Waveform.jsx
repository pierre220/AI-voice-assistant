import { useEffect, useRef } from "react"

export default function Waveform() {
  const svgRef = useRef(null)
  const time = useRef(0)
  const audio = useRef(0)
  const noise = useRef(
    Array.from({ length: 18 }, () => Math.random() * 10)
  )

  // 🎤 microphone input
  useEffect(() => {
    navigator.mediaDevices.getUserMedia({ audio: true }).then(stream => {
      const ctx = new AudioContext()
      const src = ctx.createMediaStreamSource(stream)
      const analyser = ctx.createAnalyser()
      analyser.fftSize = 256

      const data = new Uint8Array(analyser.frequencyBinCount)
      src.connect(analyser)

      const loop = () => {
        analyser.getByteFrequencyData(data)
        audio.current =
          data.reduce((a, b) => a + b, 0) / data.length / 255
        requestAnimationFrame(loop)
      }

      loop()
    })
  }, [])

  // 🌊 scribbled waveform animation
  useEffect(() => {
    let raf

    const WIDTH = 900
    const HEIGHT = 240
    const MID = HEIGHT / 2
    const STEP = 6

    const animate = () => {
      time.current += 0.012

      const paths = svgRef.current.querySelectorAll("path.wave")

      paths.forEach((path, i) => {
        let d = ""
        const phase = i * 0.6 + noise.current[i]
        const drift = Math.sin(time.current * 0.4 + i) * 4

        for (let x = 0; x <= WIDTH; x += STEP) {
          // smooth edge taper
          const edge = Math.sin(Math.PI * x / WIDTH)

          const amp =
            (18 +
              i * 2 +
              audio.current * 40 +
              Math.sin(x * 0.03 + phase) * 6 +
              drift) *
            edge

          const y =
            MID +
            Math.sin(
              x * 0.02 +
                time.current +
                phase +
                Math.sin(x * 0.01)
            ) *
              amp

          d += x === 0 ? `M ${x} ${y}` : ` L ${x} ${y}`
        }

        path.setAttribute("d", d)
      })

      raf = requestAnimationFrame(animate)
    }

    animate()
    return () => cancelAnimationFrame(raf)
  }, [])

  return (
    <div style={container}>
      <svg
        ref={svgRef}
        width="900"
        height="240"
        viewBox="0 0 900 240"
      >
        {/* ✨ Subtle Glow Filter */}
        <defs>
          <filter id="softGlow" x="-50%" y="-50%" width="200%" height="200%">
            <feGaussianBlur stdDeviation="2.2" result="blur" />
            <feMerge>
              <feMergeNode in="blur" />
              <feMergeNode in="SourceGraphic" />
            </feMerge>
          </filter>
        </defs>

        {/* glow layer */}
        {Array.from({ length: 18 }).map((_, i) => (
          <path
            key={`glow-${i}`}
            className="wave"
            fill="none"
            stroke="white"
            strokeWidth="1.8"
            opacity="0.08"
            filter="url(#softGlow)"
          />
        ))}

        {/* main scribble layer */}
        {Array.from({ length: 18 }).map((_, i) => (
          <path
            key={`line-${i}`}
            className="wave"
            fill="none"
            stroke="white"
            strokeWidth="0.9"
            opacity="0.35"
          />
        ))}
      </svg>
    </div>
  )
}

const container = {
  width: "100vw",
  height: "100vh",
  display: "flex",
  justifyContent: "center",
  alignItems: "center",
  background: "black",
}
