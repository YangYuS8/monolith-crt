import { CanvasTexture, SRGBColorSpace, ShaderMaterial } from 'three'
import { type AudioBench } from './audio'
import { type Panel, timebases } from './panel'

const amber = '#ffb000',
  cyan = '#4ce0ff',
  red = '#ff5835',
  ink = '#0d1014',
  grey = '#afbdba'
const grid = '#344246'

export function oscilloscope(panel: Panel, audio: AudioBench) {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 240
  const ctx = canvas.getContext('2d')!
  const phosphor = canvas.cloneNode() as HTMLCanvasElement
  const trace = phosphor.getContext('2d')!
  const x = new Float32Array(240),
    y = new Float32Array(240)
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  texture.flipY = false // GLB top-left is (0,0). Use the authored face, including its depth.
  const material = new ShaderMaterial({
    uniforms: { screen: { value: texture }, brightness: { value: 1 } },
    vertexShader: `varying vec2 st;
      void main() { st = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.); }`,
    fragmentShader: `uniform sampler2D screen;
      uniform float brightness;
      varying vec2 st;
      void main() {
        vec2 p = 2. * st - 1.;
        vec2 uv = .5 + .5 * p * (1. + .009 * dot(p,p));
        float scan = .96 + .04 * cos(uv.y * 240. * 3.14159) * (1.-smoothstep(.003,.012,fwidth(uv.y)));
        float vignette = 1. - .095 * dot(p,p);
        gl_FragColor = vec4(texture2D(screen, uv).rgb * brightness * scan * vignette, 1.);
        #include <colorspace_fragment>
      }`,
    toneMapped: false,
  })
  function text(
    value: string,
    px: number,
    py: number,
    color: string,
    size = 14,
    align: CanvasTextAlign = 'left',
  ) {
    ctx.font = 'bold ' + size + 'px Consolas, monospace'
    ctx.fillStyle = color
    ctx.textAlign = align
    ctx.fillText(value, px, py)
  }
  function bar(
    px: number,
    py: number,
    width: number,
    height: number,
    color: string,
  ) {
    ctx.fillStyle = color
    ctx.fillRect(px, py, width, height)
  }
  let phase = 0,
    lastTrace = ''
  function paint(dt: number, fps: number) {
    const view = panel.view,
      frame = panel.data,
      color = panel.locked ? red : amber
    const identity = panel.locked ? 'locked' : audio.pattern + audio.mic
    const sourceChanged =
      identity !== lastTrace && (view === 'scope' || panel.locked)
    if (sourceChanged) {
      trace.clearRect(0, 0, 240, 240)
      panel.low = panel.high = null
      lastTrace = identity
    }
    ctx.fillStyle = view === 'mute' ? '#210909' : ink
    ctx.fillRect(0, 0, 240, 240)
    const title = {
      scope: 'A/B  LOGIC SCOPE',
      system: 'SYSTEM MONITOR',
      ai: 'AGENT ACTIVITY',
      mute: 'SAFE LOCK',
    }[view]
    text(title, 10, 21, color, 15)
    const source = panel.simulated && view !== 'scope' ? 'DEMO' : panel.link
    text(
      panel.locked ? 'LOCK' : panel.hold && view === 'scope' ? 'HOLD' : source,
      230,
      21,
      panel.locked ? red : cyan,
      13,
      'right',
    )
    bar(9, 27, 222, 2, color)
    bar(9, 202, 222, 2, color)
    let footer: string
    if (view === 'scope') {
      for (let n = 0; n <= 10; n++) bar(10 + 22 * n, 39, 1, 156, grid)
      for (let n = 0; n <= 7; n++) bar(10, 39 + 22 * n, 220, 1, grid)
      if (!panel.hold || sourceChanged) {
        phase += dt * 2.4
        audio.trace(x, y, phase, timebases[panel.timebase], audio.pattern)
        if (!panel.hold) {
          let peak = 0
          for (const sample of x) peak = Math.max(peak, Math.abs(sample))
          const percent = Math.round(100 * peak)
          panel.low = Math.min(panel.low ?? percent, percent)
          panel.high = Math.max(panel.high ?? percent, percent)
        }
        // Phosphor decay applies only to the trace. Labels and the interlock stay sharp.
        trace.globalCompositeOperation = 'destination-out'
        trace.fillStyle = 'rgba(0,0,0,0.53)'
        trace.fillRect(0, 0, 240, 240)
        trace.globalCompositeOperation = 'source-over'
        const xy = audio.pattern === 'xy',
          gain = 0.18 + panel.gain / 100
        for (let ch = 0; ch < (xy ? 1 : 2); ch++) {
          trace.beginPath()
          trace.strokeStyle = ch || xy ? cyan : amber
          trace.lineWidth = 2
          for (let i = 0; i < x.length; i++) {
            const px = xy
              ? 120 + x[i] * 82 * gain
              : 11 + (i * 218) / (x.length - 1)
            const py = xy
              ? 124 - y[i] * 57 * gain
              : (ch ? 155 : 86) - (ch ? y[i] : x[i]) * 32 * gain
            if (!i) trace.moveTo(px, py)
            else trace.lineTo(px, py)
          }
          trace.stroke()
        }
      }
      ctx.drawImage(phosphor, 0, 0)
      text(audio.pattern === 'xy' ? 'X/Y' : 'A/B', 12, 51, amber, 12)
      text(audio.mic === 'live' ? 'MIC' : 'SYNTH', 228, 51, grey, 12, 'right')
      text(
        'LO ' + (panel.low ?? '--') + '  HI ' + (panel.high ?? '--') + '%',
        120,
        51,
        grey,
        11,
        'center',
      )
      footer =
        'GAIN ' + panel.gain + '    TIME ' + timebases[panel.timebase] + 'x'
    } else if (view === 'system') {
      const metrics = [
        ['CPU', frame.cpu],
        ['GPU', frame.gpu],
        ['RAM', frame.ram],
        ['RX', frame.net_rx],
        ['TX', frame.net_tx],
      ] as const
      metrics.forEach(([label, val], i) => {
        const py = 52 + i * 31
        text(label, 12, py, grey)
        text(
          val === null ? '--' : i < 3 ? Math.round(val) + '%' : val + ' KiB/s',
          228,
          py,
          '#edebdb',
          15,
          'right',
        )
        bar(12, py + 6, 216, 4, grid)
        const fraction =
          i < 3 ? (val ?? 0) / 100 : Math.log1p(val ?? 0) / Math.log(100001)
        bar(12, py + 6, 216 * Math.min(1, fraction), 4, i % 2 ? cyan : amber)
      })
      footer = Math.round(fps) + ' FPS    LINK ' + panel.link
    } else if (view === 'ai') {
      for (let i = 0; i < 40; i++) {
        const a = (i * Math.PI) / 20
        ctx.beginPath()
        ctx.moveTo(120 + 41 * Math.cos(a), 95 + 41 * Math.sin(a))
        ctx.lineTo(120 + 47 * Math.cos(a), 95 + 47 * Math.sin(a))
        ctx.strokeStyle = i < (frame.seq % 32) + 6 ? cyan : grid
        ctx.lineWidth = 3
        ctx.stroke()
      }
      text('AI', 120, 103, amber, 23, 'center')
      text(frame.ai_label, 120, 165, '#edebdb', 20, 'center')
      text(frame.ai_state.toUpperCase(), 120, 187, cyan, 15, 'center')
      footer = 'TASK PULSE    ' + String(frame.seq % 10000).padStart(4, '0')
    } else {
      for (let i = 0; i < 14; i++) {
        ctx.fillStyle = red
        ctx.beginPath()
        ctx.moveTo(12 + i * 16, 45)
        ctx.lineTo(19 + i * 16, 35)
        ctx.lineTo(25 + i * 16, 35)
        ctx.lineTo(18 + i * 16, 45)
        ctx.fill()
      }
      ctx.strokeStyle = red
      ctx.lineWidth = 5
      ctx.strokeRect(96, 78, 48, 39)
      bar(84, 103, 72, 43, red)
      bar(118, 116, 5, 14, ink)
      text('M U T E D', 120, 169, '#fff1dd', 19, 'center')
      text('INPUTS LOCKED', 120, 190, grey, 14, 'center')
      footer = 'MTS-102   /   INTERLOCK'
    }
    text(footer, 10, 227, color, 14)
    material.uniforms.brightness.value = [1, 0.72, 0.46][panel.brightness]
    texture.needsUpdate = true
  }
  paint(0, 0)
  return { material, texture, paint }
}
