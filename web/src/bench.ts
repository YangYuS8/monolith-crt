import { demo, MatrixInput, type Panel } from './panel'
import type { EventName, Frame, Diagnostic } from './protocol'
import { SerialBench, type SerialAPI } from './serial'
import { el, disable, pressed } from './dom'

export function mountBench(
  panel: Panel,
  syncPanel: () => void,
  flash: () => void,
  action: (
    name: EventName,
    value: number,
    physical: boolean,
    gesture: boolean,
  ) => void,
) {
  const capacity = 64
  const rows: string[] = new Array(capacity)
  let next = 0,
    stored = 0
  function log(dir: string, message: string) {
    rows[next] = dir.padEnd(6) + message
    next = (next + 1) % capacity
    stored = Math.min(stored + 1, capacity)
    const output = el('serial-log')
    output.textContent = (
      stored < capacity
        ? rows.slice(0, stored)
        : rows.slice(next).concat(rows.slice(0, next))
    ).join('\n')
    output.scrollTop = output.scrollHeight
  }
  const matrix = new MatrixInput()
  let streamTimer = 0,
    sending = false
  function receive(frame: Frame, physical: boolean) {
    if (physical) panel.link = 'USB'
    flash()
    if (frame.type === 'event') action(frame.name, frame.value, physical, false)
    if (frame.type === 'telemetry')
      panel.telemetry(frame, performance.now(), !physical)
    if (frame.type === 'diag')
      matrix.read(frame, performance.now(), (n, v) =>
        action(n, v, physical, false),
      )
    syncPanel()
  }
  const serial = new SerialBench(
    (navigator as Navigator & { serial?: SerialAPI }).serial,
    (frame) => receive(frame, true),
    log,
    syncSerial,
  )
  function syncSerial() {
    const open = serial.state === 'open'
    const busy = serial.state === 'opening' || serial.state === 'closing'
    disable('connect', !serial.api || busy)
    disable('diag', open || busy)
    disable('stream', !open)
    el('connect').textContent = open ? '断开连接' : '连接设备'
    el('serial-status').textContent = !serial.api
      ? '当前浏览器无 WebSerial · Chrome / Edge 可连接设备'
      : {
          open: 'USB 已连接',
          offline: '离线 · 本地回环',
          opening: '正在连接…',
          closing: '正在断开…',
        }[serial.state]
    stopStream()
    matrix.previous = undefined
    panel.resetStream()
    panel.hardwareLock = false
    panel.link = open ? 'WAIT' : 'DEMO'
    syncPanel()
  }
  function stopStream() {
    window.clearInterval(streamTimer)
    streamTimer = 0
    pressed('stream', false)
  }
  el('connect').onclick = () => {
    if (serial.state === 'open') void serial.disconnect()
    else void serial.connect()
  }
  function loopback(dir: string, frame: Frame) {
    log('SIM ' + dir, JSON.stringify(frame))
    receive(frame, false)
  }
  el('ping').onclick = () => {
    const ping = { v: 1, type: 'ping' } as const
    if (serial.state === 'open') void serial.send(ping)
    else {
      log('SIM TX', JSON.stringify(ping))
      loopback('RX', { v: 1, type: 'pong', pins_ok: true })
    }
  }
  let diagCount = 0
  el('diag').onclick = () => {
    const locked = Number(panel.localLock)
    const level = { mute: locked, k1: 1, k2: 1, sw: 1, a: 1, b: 1 }
    const count = { mute: ++diagCount, k1: 0, k2: 0, sw: 0, a: 0, b: 0 }
    const frame: Diagnostic = {
      v: 1,
      type: 'diag',
      level,
      count,
      detents: 0,
      direction: '--',
    }
    loopback('RX', frame)
  }
  let seq = 0
  async function pushTelemetry() {
    if (sending) return
    const frame = demo(seq++)
    if (serial.state === 'open') {
      sending = true
      try {
        if ((await serial.send(frame)) && serial.state === 'open') {
          panel.telemetry(frame, performance.now(), true)
          syncPanel()
        }
      } finally {
        sending = false
      }
    } else if (serial.state === 'offline') loopback('TX', frame)
  }
  el('telemetry').onclick = () => {
    void pushTelemetry()
  }
  el('stream').onclick = () => {
    if (streamTimer) stopStream()
    else if (serial.state === 'open') {
      void pushTelemetry()
      streamTimer = window.setInterval(() => void pushTelemetry(), 125)
      pressed('stream', true)
    }
  }
  syncSerial()
  return () => {
    stopStream()
    void serial.disconnect()
  }
}
