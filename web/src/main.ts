import './style.css'
import parts from './data/parts.json'
import { studio, type View } from './studio'
import { sim, type Mode } from './scope'
import {
  board,
  modules,
  wires,
  matches,
  palette,
  ledNote,
  type Filter,
} from './data/wiring'

const el = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T
const buttons = (selector: string) =>
  Array.from(document.querySelectorAll<HTMLButtonElement>(selector))
let model: Awaited<ReturnType<typeof studio>> | undefined
let active = parts[0].id
let enabled = false,
  xray = true,
  filter: Filter = 'all'
function syncWiring() {
  model?.configureWiring({ enabled, xray, filter, part: active })
}
function pinout(id: string) {
  const rows = wires.filter(
    (w) => (id === board || modules[w.bus] === id) && matches(w, filter),
  )
  if (!rows.length) return ''
  const colors = {
    power: '红',
    ground: '灰',
    spi: '琥珀',
    led: '绿',
    encoder: '青',
    toggle: '青',
    keys: '青',
  }
  const table = rows
    .map((w) => {
      const alert = sim.guard && w.pin === 'GPIO7'
      const prefix =
        id === board
          ? { spi: '屏', toggle: '拨杆', led: '灯板', keys: '', encoder: '' }[
              w.bus
            ]
          : ''
      return `<tr><td>${prefix} ${w.terminal}</td><td>${w.pin}</td><td>${w.purpose}</td><td><i style="--wire:${alert ? palette.mute : palette[w.group]}"></i>${alert ? '橙红' : colors[w.group]}</td></tr>`
    })
    .join('')
  const notes = ['参考模型示意针位，焊接时以实板丝印为准。']
  if (id === board)
    notes.unshift(
      '已用 GPIO 4–15。保留 19/20（USB）、0/3/45/46（启动）、26–37（存储）及 47（板载 RGB）。',
    )
  if (id === modules.led && filter !== 'led') notes.unshift(ledNote)
  return `<section class="pinout"><h4>接线映射 <small>/ PINOUT</small></h4><div class="pin-scroll" tabindex="0" aria-label="模块引脚映射"><table><thead><tr><th>模块端子</th><th>ESP32 引脚</th><th>信号用途</th><th>线色</th></tr></thead><tbody>${table}</tbody></table></div>${notes.map((n) => '<p>' + n + '</p>').join('')}</section>`
}
function inspect(id: string, busFilter: Filter = 'all') {
  active = id
  filter = busFilter
  const part = parts.find((p) => p.id === id)!
  const rows = [
    [part.printed ? '打印工艺' : '模块规格', part.spec],
    [
      part.printed ? 'CAD 尺寸' : '参考包络',
      part.dimensions.map((x) => +x.toFixed(2)).join(' × ') + ' mm',
    ],
    [
      'CAD 体积',
      part.volume === null
        ? '电子参考件，未单列'
        : part.volume.toLocaleString('zh-CN', { maximumFractionDigits: 2 }) +
          ' mm³',
    ],
    [
      '装配干涉',
      part.zeroInterference
        ? '0 mm³ · ' + part.checkedPairs + ' 对通过'
        : '需复查',
    ],
    ['参考预算', part.price],
  ]
  el('card').innerHTML =
    '<span class="part-code">' +
    part.id +
    '</span><h3>' +
    part.label +
    '</h3><p>' +
    part.role +
    '</p><dl>' +
    rows
      .map(
        ([label, value]) =>
          '<div><dt>' + label + '</dt><dd>' + value + '</dd></div>',
      )
      .join('') +
    '</dl>'
  if (enabled && !part.printed) {
    const dl = el('card').querySelector('dl')!
    dl.outerHTML =
      pinout(id) +
      '<details class="part-spec"><summary>模块规格与预算</summary>' +
      dl.outerHTML +
      '</details>'
  }
  buttons('[data-filter]').forEach((b) =>
    b.setAttribute('aria-pressed', String(b.dataset.filter === filter)),
  )
  el('circuit-note').hidden = filter !== 'led'
  buttons('[data-part]').forEach((b) =>
    b.setAttribute('aria-pressed', String(b.dataset.part === id)),
  )
  model?.select(id)
  syncWiring()
}
el('parts').innerHTML = parts
  .map(
    (p, i) =>
      '<button data-part="' +
      p.id +
      '"><span>' +
      String(i + 1).padStart(2, '0') +
      '</span>' +
      p.label +
      '<small>' +
      (p.printed ? 'PRINT' : 'MODULE') +
      '</small></button>',
  )
  .join('')
buttons('[data-part]').forEach(
  (b) => (b.onclick = () => inspect(b.dataset.part!)),
)
inspect(active)
el('circuit-note').textContent = ledNote
function toggleWiring() {
  enabled = !enabled
  el('wiring').setAttribute('aria-pressed', String(enabled))
  el('xray').hidden = el('wire-options').hidden = !enabled
  inspect(active, filter)
}
el('wiring').onclick = toggleWiring
el('xray').onclick = () => {
  xray = !xray
  el('xray').setAttribute('aria-pressed', String(xray))
  syncWiring()
}
document.addEventListener('keydown', (event) => {
  if (
    event.key.toLowerCase() !== 'w' ||
    event.repeat ||
    event.altKey ||
    event.ctrlKey ||
    event.metaKey ||
    (event.target instanceof Element &&
      event.target.closest('input, textarea, select, [contenteditable="true"]'))
  )
    return
  toggleWiring()
})
buttons('[data-filter]').forEach((b) => {
  b.onclick = () => {
    const next = b.dataset.filter as Filter
    const id =
      next === 'spi' || next === 'encoder' || next === 'led'
        ? modules[next]
        : board
    inspect(id, next)
  }
})

let dark = false
function theme(next: boolean) {
  dark = next
  document.documentElement.classList.toggle('dark', dark)
  el('bright').setAttribute('aria-pressed', String(!dark))
  el('dark').setAttribute('aria-pressed', String(dark))
  model?.theme(dark)
}
el('bright').onclick = () => theme(false)
el('dark').onclick = () => theme(true)

const explode = el<HTMLInputElement>('explode')
let target = 0,
  playing = false,
  travel = 1,
  currentView: View = 'hero'
function setAmount(fraction: number) {
  target = fraction
  const value = Math.round(target * 100)
  explode.value = String(value)
  el('amount').textContent = String(value).padStart(3, '0') + '%'
}
function play(on: boolean) {
  playing = on
  el('play').textContent = on ? 'Ⅱ 暂停演示' : '▷ 自动演示'
  el('play').setAttribute('aria-pressed', String(on))
}
explode.oninput = () => {
  play(false)
  setAmount(+explode.value / 100)
}
el('play').onclick = () => {
  if (target >= 1) travel = -1
  if (target <= 0) travel = 1
  play(!playing)
}
function tick(dt: number) {
  if (playing) {
    setAmount(Math.min(1, Math.max(0, target + (travel * dt) / 6)))
    if (target === 1 || target === 0) travel *= -1
  }
  return target
}
const captions = {
  hero: ['HERO', '装配主视角'],
  deck: ['TOP DECK', '控制顶板'],
  rear: ['REAR', '后盖与接口'],
  exploded: ['EXPLODED', '分解装配'],
}
buttons('[data-view]').forEach(
  (b) =>
    (b.onclick = () => {
      currentView = b.dataset.view as View
      buttons('[data-view]').forEach((n) =>
        n.setAttribute('aria-pressed', String(n === b)),
      )
      play(false)
      setAmount(currentView === 'exploded' ? 1 : 0)
      el('view-name').textContent = captions[currentView][0]
      el('view-zh').textContent = captions[currentView][1]
      model?.view(currentView)
    }),
)

const mode = el<HTMLSelectElement>('mode')
let previousMode: Mode = 'scope'
function setMode(next: Mode) {
  if (next !== 'mute') previousMode = next
  sim.mode = next
  mode.value = next
  sim.guard = next === 'mute'
  el('guard').textContent = sim.guard ? '合上护盖 · 已静音' : '打开护盖'
  el('guard').setAttribute('aria-pressed', String(sim.guard))
  if (enabled) inspect(active, filter)
}
mode.onchange = () => setMode(mode.value as Mode)
el('guard').onclick = () => setMode(sim.guard ? previousMode : 'mute')
el<HTMLInputElement>('led').oninput = (e) => {
  sim.led = (e.target as HTMLInputElement).value
}
const keyValues = [0.5, 0.75, 1, 1.25, 1.5]
function bump(key: 'key1' | 'key2', field: 'gain' | 'speed', part: string) {
  el(key).onclick = () => {
    const index = keyValues.indexOf(sim[field])
    sim[field] = keyValues[(index + 1) % keyValues.length]
    el(key).querySelector('b')!.textContent = sim[field] + '×'
    model?.pulse(part)
  }
}
bump('key1', 'speed', 'key_1_ridged')
bump('key2', 'gain', 'key_2_dotted')
el<HTMLInputElement>('wheel').oninput = (e) => {
  sim.wheel = +(e.target as HTMLInputElement).value
  el('wheel-value').textContent = String(sim.wheel)
}

studio(el<HTMLCanvasElement>('viewport'), inspect, tick)
  .then((scene) => {
    model = scene
    scene.theme(dark)
    syncWiring()
    if (active !== parts[0].id || enabled) scene.select(active)
    if (currentView !== 'hero') scene.view(currentView)
    el('loading').hidden = true
  })
  .catch((error) => {
    el('loading').textContent = '三维模型加载失败，请检查 WebGL 后刷新。'
    console.error(error)
  })
