import { CanvasTexture, SRGBColorSpace } from 'three'

export type Mode = 'scope' | 'telemetry' | 'mute'
export const sim = {
  mode: 'scope' as Mode,
  speed: 1,
  gain: 1,
  wheel: 0,
  guard: false,
  led: '#ffad47',
}

export function oscilloscope() {
  const canvas = document.createElement('canvas')
  canvas.width = canvas.height = 240
  const ctx = canvas.getContext('2d')!
  const texture = new CanvasTexture(canvas)
  texture.colorSpace = SRGBColorSpace
  texture.flipY = false // glTF texture coordinates
  let phase = 0
  function paint(dt: number) {
    phase += dt * 3 * sim.speed
    const amber = '#FFB000',
      cyan = '#4CE0FF'
    ctx.fillStyle = '#091312'
    ctx.fillRect(0, 0, 240, 240)
    ctx.strokeStyle = '#25403b'
    ctx.lineWidth = 1
    ctx.beginPath()
    for (let i = 0; i < 240; i += 20) {
      ctx.moveTo(i, 35)
      ctx.lineTo(i, 198)
      if (i >= 40) {
        ctx.moveTo(0, i)
        ctx.lineTo(240, i)
      }
    }
    ctx.stroke()
    ctx.font = 'bold 15px monospace'
    ctx.fillStyle = amber
    ctx.fillText(
      sim.mode === 'telemetry'
        ? 'SYSTEM / TELEMETRY'
        : sim.mode === 'mute'
          ? 'HOLD / MUTE'
          : 'AI / OSCILLOSCOPE',
      9,
      22,
    )
    if (sim.mode === 'telemetry') {
      ;['CLOCK', 'GAIN', 'ENCODER'].forEach((label, i) => {
        const y = 68 + i * 47
        ctx.fillStyle = cyan
        ctx.fillText(label, 10, y)
        ctx.fillStyle = amber
        ctx.fillText(
          [
            sim.speed.toFixed(1) + 'x',
            sim.gain.toFixed(1) + 'x',
            String(sim.wheel),
          ][i],
          164,
          y,
        )
        ctx.fillRect(12, y + 9, 58 + 58 * (1 + Math.sin(phase * 0.42 + i)), 3)
      })
    } else {
      for (let ch = 0; ch < 2; ch++) {
        ctx.strokeStyle = ch ? cyan : amber
        ctx.lineWidth = ch ? 2 : 3
        ctx.beginPath()
        for (let x = 0; x < 240; x++) {
          const q = x * (0.047 + sim.wheel * 0.002) + phase
          const beat = ch
            ? Math.sin(q * 1.8) * Math.cos(q * 0.31)
            : Math.sin(q) * (0.55 + 0.45 * Math.cos(q * 0.47))
          const y =
            (ch ? 152 : 98) + (sim.mode === 'mute' ? 0 : beat * 34 * sim.gain)
          if (x === 0) ctx.moveTo(x, y)
          else ctx.lineTo(x, y)
        }
        ctx.stroke()
      }
    }
    ctx.fillStyle = cyan
    ctx.font = '14px monospace'
    ctx.fillText('CH 01', 10, 222)
    ctx.fillStyle = amber
    ctx.fillText(sim.mode === 'mute' ? 'LOCKED' : '2A  /  RUN', 138, 222)
    texture.needsUpdate = true
  }
  paint(0)
  return { texture, paint }
}
