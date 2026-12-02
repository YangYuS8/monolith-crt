import {
  eventNames,
  type Diagnostic,
  type EventName,
  type Telemetry,
} from './protocol'

export const pages = ['scope', 'system', 'ai'] as const
export type Page = (typeof pages)[number]
export const timebases = [0.5, 1, 2]

export function demo(seq: number): Telemetry {
  const t = seq / 8
  const phase = Math.floor(seq / 48) % 3
  return {
    v: 1,
    type: 'telemetry',
    seq,
    cpu: Math.round(42 + 26 * Math.sin(1.7 * t) + 12 * Math.cos(4 * t)),
    gpu: Math.round(51 + 35 * Math.cos(t)),
    ram: Math.round(58 + 6 * Math.sin(t / 3)),
    net_rx: Math.trunc(940 + 680 * Math.sin(t)),
    net_tx: Math.trunc(180 + 130 * Math.cos(t)),
    ai_state: (['busy', 'rendering', 'idle'] as const)[phase],
    ai_label: ['CODEX x4', 'BLENDER', 'STANDBY'][phase],
    mute_req: null,
  }
}

export class Panel {
  page: Page = 'scope'
  tint = ''
  simulated = true
  get glow() {
    if (this.locked) return '#ff2b18'
    return (
      this.tint ||
      { scope: '#3fe8d1', system: '#6df290', ai: '#40c9ff' }[this.page]
    )
  }
  low: number | null = null
  high: number | null = null
  hold = false
  gain = 50
  timebase = 1
  brightness = 0
  wheel = 0
  localLock = false
  hardwareLock = false
  softwareLock = false
  mask = 0
  lastSample = -Infinity
  data = demo(0)
  link: 'USB' | 'WAIT' | 'DEMO' = 'DEMO'
  get locked() {
    return this.localLock || this.hardwareLock || this.softwareLock
  }
  get view() {
    return this.locked ? 'mute' : this.page
  }

  control(name: EventName, value: number, hardware = false) {
    if (name === 'toggle_mute') {
      if (hardware) this.hardwareLock = !!value
      else this.localLock = !!value
      return
    }
    if (name === 'wheel_delta') this.wheel += value
    if (
      this.locked ||
      (hardware && this.mask & (1 << eventNames.indexOf(name)))
    )
      return
    switch (name) {
      case 'key1_short':
        this.hold = !this.hold
        break
      case 'key1_long':
        this.low = this.high = null
        this.gain = 50
        break
      case 'key2_short':
        this.timebase = (this.timebase + 1) % 3
        break
      case 'key2_long':
        this.brightness = (this.brightness + 1) % 3
        break
      case 'wheel_delta':
        this.gain = Math.max(0, Math.min(100, this.gain + 2 * value))
        break
      case 'wheel_press':
        this.page = pages[(pages.indexOf(this.page) + 1) % 3]
        break
    }
  }
  telemetry(frame: Telemetry, now: number, simulated = false) {
    this.simulated = simulated
    this.data = frame
    this.lastSample = now
    this.mask = frame.os_mask ?? 0
    if (frame.mute_req !== null) this.softwareLock = frame.mute_req
  }
  resetStream() {
    this.mask = 0
    this.lastSample = -Infinity
    this.softwareLock = false
  }
  update(now: number) {
    if (now - this.lastSample <= 3000) return
    if (Number.isFinite(this.lastSample)) this.resetStream()
    this.simulated = true
    const seq = Math.floor(now / 125) % 2147483648
    if (this.data.seq !== seq) this.data = demo(seq)
  }
}

// The diagnostic firmware reports absolute counters at 5 Hz. A complete tap
// between two reports is still visible in the edge count.
export class MatrixInput {
  previous?: Diagnostic
  private pressed = { k1: -Infinity, k2: -Infinity, sw: -Infinity }
  read(
    row: Diagnostic,
    now: number,
    action: (name: EventName, value: number) => void,
  ) {
    const prev = this.previous
    this.previous = row
    action('toggle_mute', 1 - row.level.mute)
    for (const pin of ['k1', 'k2', 'sw'] as const) {
      if (!prev || row.count[pin] < prev.count[pin]) {
        this.pressed[pin] = row.level[pin] ? -Infinity : now
        continue
      }
      const edges = row.count[pin] - prev.count[pin]
      if (!edges) continue
      const releases = Math.floor((edges + (prev.level[pin] === 0 ? 1 : 0)) / 2)
      if (releases) {
        const long =
          Number.isFinite(this.pressed[pin]) && now - this.pressed[pin] >= 650
        const key = pin === 'k1' ? 'key1' : 'key2'
        // One observed gesture per sample; lost timing cannot classify intervening holds.
        action(
          pin === 'sw' ? 'wheel_press' : long ? `${key}_long` : `${key}_short`,
          1,
        )
      }
      this.pressed[pin] = row.level[pin] ? -Infinity : now
    }
    if (prev && prev.detents !== row.detents)
      action('wheel_delta', row.detents - prev.detents)
  }
}
