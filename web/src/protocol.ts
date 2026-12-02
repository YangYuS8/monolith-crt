export const eventNames = [
  'toggle_mute',
  'key1_short',
  'key1_long',
  'key2_short',
  'key2_long',
  'wheel_delta',
  'wheel_press',
] as const
export type EventName = (typeof eventNames)[number]
const pins = ['mute', 'k1', 'k2', 'sw', 'a', 'b'] as const
type Matrix = Record<(typeof pins)[number], number>
export interface Diagnostic {
  v: 1
  type: 'diag'
  level: Matrix
  count: Matrix
  detents: number
  direction: 'CW +' | 'CCW -' | '--'
}
export interface Telemetry {
  v: 1
  type: 'telemetry'
  seq: number
  cpu: number
  gpu: number | null
  ram: number
  net_rx: number
  net_tx: number
  ai_state: 'busy' | 'rendering' | 'idle'
  ai_label: string
  mute_req: boolean | null
  os_mask?: number
}
export type Frame =
  | Telemetry
  | Diagnostic
  | { v: 1; type: 'event'; name: EventName; value: number }
  | { v: 1; type: 'ping' }
  | { v: 1; type: 'pong'; pins_ok: boolean }

function record(x: unknown): x is Record<string, unknown> {
  return typeof x === 'object' && x !== null && !Array.isArray(x)
}
function integer(x: unknown): x is number {
  return typeof x === 'number' && Number.isSafeInteger(x)
}
function matrix(x: unknown, levels: boolean): x is Matrix {
  return (
    record(x) &&
    pins.every((pin) => {
      const n = x[pin]
      return integer(n) && n >= 0 && (!levels || n <= 1)
    })
  )
}
function number(x: unknown, max: number, fraction = false) {
  if (typeof x !== 'number' || !Number.isFinite(x))
    throw new Error('Invalid number')
  const n = Math.max(0, Math.min(max, x))
  return fraction ? Math.round(n * 10) / 10 : Math.trunc(n)
}
export function validate(x: unknown): Frame {
  if (!record(x) || x.v !== 1) throw new Error('Expected v1')
  if (x.type === 'ping') return { v: 1, type: 'ping' }
  if (x.type === 'pong' && typeof x.pins_ok === 'boolean')
    return { v: 1, type: 'pong', pins_ok: x.pins_ok }
  if (x.type === 'event') {
    const name = eventNames.find((n) => n === x.name)
    const value = x.value
    if (
      name &&
      integer(value) &&
      (value === 1 ||
        (name === 'toggle_mute' && value === 0) ||
        (name === 'wheel_delta' && value === -1))
    )
      return { v: 1, type: 'event', name, value }
  }
  if (
    x.type === 'diag' &&
    matrix(x.level, true) &&
    matrix(x.count, false) &&
    integer(x.detents) &&
    (x.direction === '--' || x.direction === 'CW +' || x.direction === 'CCW -')
  )
    return {
      v: 1,
      type: 'diag',
      level: x.level,
      count: x.count,
      detents: x.detents,
      direction: x.direction,
    }
  if (x.type === 'telemetry') {
    const state = x.ai_state === 'active' ? 'busy' : x.ai_state
    const mask = x.os_mask === undefined ? 0 : x.os_mask
    if (
      (state === 'idle' || state === 'rendering' || state === 'busy') &&
      typeof x.ai_label === 'string' &&
      (x.mute_req === null || typeof x.mute_req === 'boolean') &&
      integer(mask) &&
      mask >= 0 &&
      mask <= 127
    )
      return {
        v: 1,
        type: 'telemetry',
        seq: number(x.seq, 2147483647),
        cpu: number(x.cpu, 100, true),
        ram: number(x.ram, 100, true),
        gpu: x.gpu === null ? null : number(x.gpu, 100, true),
        net_rx: number(x.net_rx, 9999999),
        net_tx: number(x.net_tx, 9999999),
        ai_state: state,
        ai_label: Array.from(x.ai_label)
          .slice(0, 10)
          .map((c) => (/^[ -~]$/.test(c) ? c : '?'))
          .join(''),
        mute_req: x.mute_req,
        os_mask: mask,
      }
  }
  throw new Error('Invalid v1 frame')
}

const encoder = new TextEncoder()
export function encode(frame: Frame) {
  const bytes = encoder.encode(JSON.stringify(validate(frame)) + '\n')
  if (bytes.length > 256) throw new Error('Frame exceeds 256 bytes')
  return bytes
}

export class LineReader {
  private bytes = new Uint8Array(255)
  private length = 0
  private decoder = new TextDecoder('utf-8', { fatal: true })
  feed(
    chunk: Uint8Array,
    receive: (frame: Frame, line: string) => void,
    rejected: () => void,
  ) {
    for (const byte of chunk) {
      if (byte !== 10) {
        if (this.length < 255) this.bytes[this.length++] = byte
        else this.length = 256
        continue
      }
      const size = this.length
      this.length = 0
      if (!size) continue
      let frame, line
      try {
        if (size > 255) throw new Error()
        line = this.decoder
          .decode(this.bytes.subarray(0, size))
          .replace(/\r$/, '')
        frame = validate(JSON.parse(line))
      } catch {
        rejected()
        continue
      }
      receive(frame, line)
    }
  }
}
