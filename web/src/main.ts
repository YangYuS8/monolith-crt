import './style.css'
import parts from './data/parts.json'
import { studio, type View } from './studio'
import { sim, type Mode } from './scope'

const el = <T extends HTMLElement = HTMLElement>(id: string) =>
  document.getElementById(id) as T
const buttons = (selector: string) =>
  Array.from(document.querySelectorAll<HTMLButtonElement>(selector))
let model: Awaited<ReturnType<typeof studio>> | undefined
let active = parts[0].id
function inspect(id: string) {
  active = id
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
  buttons('[data-part]').forEach((b) =>
    b.setAttribute('aria-pressed', String(b.dataset.part === id)),
  )
  model?.select(id)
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
    if (currentView !== 'hero') scene.view(currentView)
    el('loading').hidden = true
  })
  .catch((error) => {
    el('loading').textContent = '三维模型加载失败，请检查 WebGL 后刷新。'
    console.error(error)
  })
