import { test, after } from 'node:test'
import assert from 'node:assert/strict'
import { createServer } from 'vite'

// Load the same TypeScript modules Vite serves, including on Pages' Node 20.
const vite = await createServer({
  optimizeDeps: { noDiscovery: true },
  server: { middlewareMode: true },
  appType: 'custom',
})
after(() => vite.close())
const { encode, validate, LineReader } =
  await vite.ssrLoadModule('/src/protocol.ts')
const { Panel, demo, MatrixInput } = await vite.ssrLoadModule('/src/panel.ts')
const { synthetic } = await vite.ssrLoadModule('/src/audio.ts')
const { SerialBench } = await vite.ssrLoadModule('/src/serial.ts')
const ping = { v: 1, type: 'ping' },
  pong = { v: 1, type: 'pong', pins_ok: true }
const level = { mute: 1, k1: 1, k2: 1, sw: 1, a: 1, b: 1 }
const count = { mute: 0, k1: 0, k2: 0, sw: 0, a: 0, b: 0 }
const diag = { v: 1, type: 'diag', level, count, detents: 0, direction: '--' }

test('fragmented UTF-8, CRLF, exact 256-byte boundary, overflow recovery', () => {
  const lines = new LineReader(),
    frames = []
  let dropped = 0
  const feed = (bytes) =>
    lines.feed(
      bytes,
      (f) => frames.push(f),
      () => dropped++,
    )
  for (const frame of [ping, pong, diag])
    for (const n of encode(frame)) feed([n])
  const exact = JSON.stringify(ping).padEnd(254) + '\r\n'
  const utf = new TextEncoder()
  feed(
    utf.encode(
      exact +
        ' ' +
        exact +
        '{bad}\n' +
        JSON.stringify({ ...ping, label: '中'.repeat(100) }) +
        '\n',
    ),
  )
  feed([0xff, 10])
  const sample = demo(77)
  for (const n of utf.encode(
    JSON.stringify({ ...sample, ai_label: '智能' }) + '\n',
  ))
    feed([n])
  assert.deepEqual(frames.slice(0, 4), [ping, pong, diag, ping])
  assert.equal(frames[4].ai_label, '??')
  assert.equal(dropped, 4)
  const largeCounts = Object.fromEntries(
    Object.keys(count).map((key) => [key, Number.MAX_SAFE_INTEGER]),
  )
  assert.throws(() =>
    encode({
      ...diag,
      count: largeCounts,
      detents: Number.MAX_SAFE_INTEGER,
      direction: 'CCW -',
    }),
  )
  assert.equal(
    JSON.parse(
      new TextDecoder().decode(encode({ ...sample, ai_label: '智能' })),
    ).ai_label,
    '??',
  )
})
test('firmware field normalization, aliases, optional mask and invalid frames', () => {
  const sample = demo(13)
  const out = validate({
    ...sample,
    cpu: 250,
    gpu: null,
    ram: 12.34,
    ai_state: 'active',
    net_rx: -1,
  })
  assert.deepEqual(
    [out.cpu, out.gpu, out.ram, out.ai_state, out.net_rx, out.os_mask],
    [100, null, 12.3, 'busy', 0, 0],
  )
  for (const invalid of [
    null,
    [],
    { v: 2, type: 'ping' },
    { v: 1, type: 'unknown' },
    { ...sample, gpu: Infinity },
    { ...sample, mute_req: undefined },
    ...[true, 128, 1.5].map((os_mask) => ({ ...sample, os_mask })),
    { ...diag, count: {} },
    { ...diag, level: { ...level, mute: 3 } },
    { ...pong, pins_ok: 1 },
    { v: 1, type: 'event', name: 'wheel_delta', value: 0 },
    { v: 1, type: 'event', name: 'constructor', value: 1 },
  ])
    assert.throws(() => validate(invalid))
})
test('Layout 2A controls, independent interlocks, mask and watchdog', () => {
  const p = new Panel()
  p.control('key1_short', 1)
  p.control('key2_short', 1)
  p.control('key2_long', 1)
  assert.deepEqual([p.hold, p.timebase, p.brightness], [true, 2, 1])
  p.control('wheel_delta', -1)
  assert.equal(p.gain, 48)
  p.control('key1_long', 1)
  assert.equal(p.gain, 50)
  p.control('wheel_press', 1)
  assert.equal(p.view, 'system')
  p.control('wheel_press', 1)
  assert.equal(p.view, 'ai')
  p.telemetry({ ...demo(42), mute_req: true, os_mask: 127 }, 500)
  p.control('toggle_mute', 1, true)
  p.control('toggle_mute', 0)
  p.control('wheel_press', 1)
  p.update(3500)
  assert.equal(p.softwareLock, true)
  p.update(3501)
  assert.equal(p.softwareLock, false)
  assert.equal(p.mask, 0)
  assert.equal(p.view, 'mute')
  p.control('toggle_mute', 0, true)
  assert.equal(p.view, 'ai')
  p.telemetry({ ...demo(43), os_mask: 32 }, 4000)
  p.control('wheel_delta', 1, true)
  assert.equal(p.gain, 50)
  p.control('wheel_press', 1)
  assert.equal(p.view, 'scope')
})
test('diagnostic heartbeats are idempotent and use active-low inputs and relative detents', () => {
  const m = new MatrixInput(),
    events = []
  const run = (row, t) => m.read(row, t, (n, v) => events.push([n, v]))
  run(diag, 0)
  const pressed = {
    ...diag,
    level: { ...level, mute: 0, k1: 0 },
    count: { ...count, mute: 1, k1: 1 },
    detents: -2,
  }
  run(pressed, 50)
  run(pressed, 400)
  run(
    { ...diag, detents: -2, count: { ...count, mute: 2, k1: 2, k2: 2, sw: 2 } },
    800,
  )
  assert.deepEqual(
    events.filter(([n]) => n !== 'toggle_mute'),
    [
      ['wheel_delta', -2],
      ['key1_long', 1],
      ['key2_short', 1],
      ['wheel_press', 1],
    ],
  )
  assert.deepEqual(
    events.filter(([n]) => n === 'toggle_mute').map((e) => e[1]),
    [0, 1, 1, 0],
  )
})
test('synthetic time and X/Y traces fill reusable arrays, phase and timebase affect signal', () => {
  const x = new Float32Array(240),
    y = new Float32Array(240)
  for (const pattern of ['wave', 'xy']) {
    synthetic(x, y, 0, 1, pattern)
    assert.ok(x.every((v) => Number.isFinite(v) && Math.abs(v) <= 1))
    assert.ok(Math.max(...y) - Math.min(...y) > 1)
    assert.notDeepEqual(x, y)
    assert.ok(
      Math.abs(
        x[20] -
          (pattern === 'xy'
            ? Math.sin(((6 * Math.PI * 20) / 239) * 2)
            : 0.7 * Math.sin((6 * Math.PI * 20) / 239) +
              0.25 * Math.sin((15 * Math.PI * 20) / 239)),
      ) < 1e-6,
    )
    const original = x.slice()
    synthetic(x, y, 0.4, 0.5, pattern)
    assert.notDeepEqual(x, original)
  }
})
test('absent WebSerial leaves simulator offline', async () => {
  const b = new SerialBench(undefined, assert.fail, assert.fail, assert.fail)
  await b.connect()
  assert.equal(b.state, 'offline')
  assert.equal(await b.send(ping), false)
})
function port() {
  const writes = [],
    opens = []
  let rx,
    closed = 0
  return {
    opens,
    writes,
    get closed() {
      return closed
    },
    get rx() {
      return rx
    },
    open: async (options) => opens.push(options),
    close: async () => closed++,
    readable: new ReadableStream({
      start(c) {
        rx = c
      },
    }),
    writable: new WritableStream({
      write(bytes) {
        writes.push(new TextDecoder().decode(bytes))
      },
    }),
  }
}
test('mock USB duplex, unplug releases both stream locks, partial line cannot cross reconnect', async () => {
  const first = port(),
    second = port(),
    ports = [first, second],
    frames = [],
    logs = []
  const bench = new SerialBench(
    { requestPort: async () => ports.shift() },
    (f) => frames.push(f),
    (...args) => logs.push(args),
    () => {},
  )
  await bench.connect()
  assert.deepEqual(first.opens, [
    { baudRate: 115200, dataBits: 8, stopBits: 1, parity: 'none' },
  ])
  await bench.send(ping)
  assert.deepEqual(first.writes, [JSON.stringify(ping) + '\n'])
  first.rx.enqueue(encode(pong))
  first.rx.enqueue(new Uint8Array([123]))
  first.rx.close()
  await new Promise((r) => setTimeout(r, 10))
  assert.equal(first.closed, 1)
  assert.equal(bench.state, 'offline')
  assert.equal(first.writable.locked || first.readable.locked, false)
  await bench.connect()
  second.rx.enqueue(encode(diag))
  await new Promise((r) => setTimeout(r, 10))
  await Promise.all([bench.disconnect(), bench.disconnect()])
  assert.deepEqual(frames, [pong, diag])
  assert.equal(second.closed, 1)
})
test('disconnect during port chooser prevents a stale open', async () => {
  const candidate = port()
  let choose
  const bench = new SerialBench(
    { requestPort: () => new Promise((r) => (choose = r)) },
    assert.fail,
    assert.fail,
    () => {},
  )
  const pending = bench.connect()
  await bench.disconnect()
  choose(candidate)
  await pending
  assert.equal(candidate.opens.length, 0)
  assert.equal(bench.state, 'offline')
})
