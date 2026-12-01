import * as T from 'three'
import { LineSegments2 } from 'three/addons/lines/LineSegments2.js'
import { LineSegmentsGeometry } from 'three/addons/lines/LineSegmentsGeometry.js'
import { LineMaterial } from 'three/addons/lines/LineMaterial.js'
import {
  board,
  modules,
  wires,
  matches,
  palette,
  type Filter,
  type Point,
  type Wire,
} from './data/wiring'

export interface WiringState {
  enabled: boolean
  xray: boolean
  filter: Filter
  part: string
}
const cad = ([x, y, z]: Point) => new T.Vector3(x, z, -y).multiplyScalar(0.001)
const segments = 48

// The two ends of each harness have independent strain relief. Rear-pocket guides
// follow their respective modules, so the free span bends as the assembly separates.
function guides(w: Wire, lane: number) {
  const [x, y, z] = w.contact
  const [bx, , bz] = w.header
  const depth = 20 + (lane % 8) * 0.78
  const lift =
    w.bus === 'spi' ? 5 + lane * 0.63 : Math.max(12, z - 6 - (lane % 5))
  let relief: Point = [x, y + 2.2, z]
  if (w.bus === 'keys' || w.bus === 'toggle') relief = [x, y, z - 2.4]
  if (w.bus === 'encoder') relief = [80.02, Math.max(y + 2, 15), z]
  return [
    cad(w.contact),
    cad(relief),
    cad([x, depth, lift]),
    cad([bx + (w.bus === 'led' ? -2 : 4), depth, bz - 2 + (lane % 5)]),
    cad([bx, 14.3, bz]),
    cad(w.header),
  ]
}

// The TFT travels 39 mm rearward. Keep the free span behind its moving PCB,
// and take the control leads around the nearest side of the display.
function route(
  curve: T.CatmullRomCurve3,
  local: T.Vector3[],
  wire: Wire,
  source: T.Group,
  esp: T.Group,
  screen: T.Group,
  expanded: number,
) {
  const p = curve.points
  const control =
    wire.bus === 'keys' || wire.bus === 'encoder' || wire.bus === 'toggle'
  const middle = control ? 3 : 2
  for (let n = 0; n < local.length; n++) {
    const index = control && n >= 2 ? n + 1 : n
    p[index].copy(local[n]).applyMatrix4(n < 3 ? source.matrix : esp.matrix)
  }
  if (control) {
    const side = wire.bus === 'toggle' ? 0.045 : 0.082
    const edge = side + screen.position.x
    const bypass =
      wire.bus === 'toggle' ? Math.min(p[1].x, edge) : Math.max(p[1].x, edge)
    p[2].copy(p[1])
    p[2].x = T.MathUtils.lerp(
      p[1].x,
      bypass,
      T.MathUtils.smoothstep(expanded, 0, 0.25),
    )
    p[2].z -= 0.001
    p[middle].x = p[2].x
  }
  if (wire.bus !== 'led') {
    const rear = screen.position.z - 0.013
    p[middle].z = Math.min(p[middle].z, rear)
    p[middle + 1].z = Math.min(p[middle + 1].z, rear)
  }
}

export function wiringOverlay(model: T.Object3D, movers: Map<string, T.Group>) {
  const group = new T.Group()
  model.add(group)
  group.visible = false
  const sample = new T.Vector3()
  const tangent = new T.Vector3()
  const up = new T.Vector3(0, 1, 0)
  const beadGeometry = new T.SphereGeometry(0.00067, 8, 6)
  const contactGeometry = new T.SphereGeometry(0.00064, 10, 6)
  const solder = new T.MeshStandardMaterial({
    color: '#c4ad83',
    metalness: 0.65,
    roughness: 0.38,
  })
  const entries = wires.map((wire, index) => {
    const local = guides(wire, index)
    const curve = new T.CatmullRomCurve3(local.map((p) => p.clone()))
    if (wire.bus === 'keys' || wire.bus === 'encoder' || wire.bus === 'toggle')
      curve.points.splice(2, 0, local[1].clone())
    const geometry = new LineSegmentsGeometry().setPositions(
      new Float32Array(segments * 6),
    )
    const starts = geometry.getAttribute(
      'instanceStart',
    ) as T.InterleavedBufferAttribute
    const ends = geometry.getAttribute(
      'instanceEnd',
    ) as T.InterleavedBufferAttribute
    starts.data.setUsage(T.DynamicDrawUsage)
    const material = new LineMaterial({
      color: palette[wire.group],
      linewidth: 1.75,
      toneMapped: false,
    })
    const line = new LineSegments2(geometry, material)
    line.frustumCulled = false
    group.add(line)
    const source = movers.get(modules[wire.bus])!
    const schematic = ['encoder', 'keys', 'led'].includes(wire.bus)
    const pad = schematic ? new T.Mesh(contactGeometry, solder) : undefined
    if (pad) {
      if (wire.bus === 'encoder') pad.scale.x = 0.42
      else if (wire.bus === 'keys') pad.scale.y = 0.42
      else pad.scale.z = 0.42
      pad.position.copy(local[0])
      source.add(pad)
      pad.visible = false
    }
    const bead =
      ['spi', 'led'].includes(wire.group) || wire.pin === 'GPIO7'
        ? new T.Mesh(
            beadGeometry,
            new T.MeshBasicMaterial({ toneMapped: false }),
          )
        : undefined
    if (bead) group.add(bead)
    const sleeve =
      wire.pin === 'GPIO15'
        ? new T.Mesh(
            new T.CylinderGeometry(0.0009, 0.0009, 0.0035, 10),
            new T.MeshStandardMaterial({
              color: '#698577',
              metalness: 0.58,
              roughness: 0.35,
              transparent: true,
            }),
          )
        : undefined
    if (sleeve) group.add(sleeve)
    return {
      wire,
      local,
      curve,
      line,
      source,
      pad,
      bead,
      sleeve,
      starts,
      ends,
      active: true,
    }
  })
  let previous = NaN
  let muted = false
  let state: WiringState
  const esp = movers.get(board)!
  const screen = movers.get(modules.spi)!
  function style() {
    for (const e of entries) {
      const { wire, line } = e
      const focus =
        !Object.values<string>(modules).includes(state.part) ||
        modules[wire.bus] === state.part
      e.active = focus && matches(wire, state.filter)
      const alert = wire.pin === 'GPIO7' && muted
      line.material.color.set(alert ? palette.mute : palette[wire.group])
      line.material.opacity = e.active ? 1 : 0.14
      line.material.transparent = !e.active
      line.material.depthWrite = e.active
      line.material.linewidth = alert && e.active ? 3 : e.active ? 1.75 : 1.2
      if (e.pad) e.pad.visible = state.enabled
      if (e.sleeve) e.sleeve.material.opacity = line.material.opacity
      if (e.bead) {
        e.bead.visible = e.active && (wire.pin !== 'GPIO7' || muted)
        e.bead.material.color.set(alert ? '#ffb091' : '#ffe0a6')
      }
    }
  }
  return {
    configure(next: WiringState) {
      state = { ...next }
      if (!group.visible && next.enabled) previous = NaN
      group.visible = next.enabled
      style()
    },
    frame(expanded: number, time: number, guard: boolean, ledColor: string) {
      if (!group.visible) return
      if (muted !== guard) {
        muted = guard
        style()
      }
      const moved =
        !Number.isFinite(previous) || Math.abs(previous - expanded) > 0.00001
      for (const [i, e] of entries.entries()) {
        if (moved) {
          // Movers and the overlay are siblings in GLB assembly space.
          e.source.updateMatrix()
          esp.updateMatrix()
          route(e.curve, e.local, e.wire, e.source, esp, screen, expanded)
          for (let n = 0; n <= segments; n++) {
            e.curve.getPoint(n / segments, sample)
            if (n < segments) e.starts.setXYZ(n, sample.x, sample.y, sample.z)
            if (n > 0) e.ends.setXYZ(n - 1, sample.x, sample.y, sample.z)
          }
          e.starts.data.needsUpdate = true
          if (e.sleeve) {
            e.curve.getPoint(0.54, e.sleeve.position)
            e.sleeve.quaternion.setFromUnitVectors(
              up,
              e.curve.getTangent(0.54, tangent),
            )
          }
        }
        if (e.bead?.visible) {
          const phase = (time * 0.38 + i * 0.17) % 1
          e.curve.getPoint(
            e.wire.pin === 'GPIO7' ? phase : 1 - phase,
            e.bead.position,
          )
          if (e.wire.group === 'led') e.bead.material.color.set(ledColor)
        }
      }
      if (moved) previous = expanded
    },
  }
}
