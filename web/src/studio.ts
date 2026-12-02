import * as T from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import parts from './data/parts.json'
import { materials } from './materials'
import { oscilloscope } from './scope'
import type { AudioBench } from './audio'
import type { Panel } from './panel'
import type { EventName } from './protocol'
import { wiringOverlay, type WiringState } from './wiring'

const views = {
  hero: [-0.43, 0.44, 1],
  deck: [-0.15, 1.4, 0.45],
  rear: [-0.85, 0.46, -1],
  exploded: [-0.4, 0.5, 1],
}
export type View = keyof typeof views
const v = (x: number, y: number, z: number) => new T.Vector3(x, y, z)

export async function studio(
  canvas: HTMLCanvasElement,
  select: (id: string) => void,
  tick: (dt: number, now: number) => number,
  panel: Panel,
  audio: AudioBench,
  action: (name: EventName, value?: number) => void,
) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.VSMShadowMap
  renderer.toneMapping = T.ACESFilmicToneMapping
  const scene = new T.Scene()
  const pmrem = new T.PMREMGenerator(renderer)
  const room = new RoomEnvironment()
  const environment = pmrem.fromScene(room, 0.04)
  scene.environment = environment.texture
  room.dispose()
  pmrem.dispose()
  const camera = new T.OrthographicCamera(-1, 1, 1, -1, 0.001, 3)
  const controls = new OrbitControls(camera, canvas)
  controls.enableDamping = true
  controls.enablePan = false
  controls.minZoom = 0.5
  controls.maxZoom = 4
  controls.maxPolarAngle = Math.PI * 0.498
  const key = new T.DirectionalLight('#fff3dc', 2.0)
  key.position.set(-0.12, 0.29, 0.17)
  key.target.position.set(0.048, 0.02, -0.016)
  scene.add(key, key.target)
  key.castShadow = true
  Object.assign(key.shadow.camera, {
    left: -0.19,
    right: 0.19,
    top: 0.17,
    bottom: -0.17,
    near: 0.02,
    far: 0.65,
  })
  key.shadow.mapSize.set(1024, 1024)
  key.shadow.radius = 5
  key.shadow.blurSamples = 8
  key.shadow.normalBias = 0.00018
  key.shadow.bias = -0.0001
  const shadow = new T.ShadowMaterial({ opacity: 0.14, depthWrite: false })
  const floor = new T.Mesh(new T.PlaneGeometry(2, 2), shadow)
  floor.rotation.x = -Math.PI / 2
  floor.position.y = -0.00003
  floor.receiveShadow = true
  scene.add(floor)
  const scope = oscilloscope(panel, audio)
  const applyMaterial = materials(scope.material)
  const { scene: model } = await new GLTFLoader().loadAsync(
    import.meta.env.BASE_URL + 'models/monolith_crt_2a.glb',
  )
  scene.add(model)
  const picks: T.Mesh<T.BufferGeometry, T.Material>[] = []
  const movers = new Map<string, T.Group>()
  const originalMaterials = new Set<T.Material>()
  const paths = parts.map((part) => {
    const node = model.getObjectByName(part.id)
    if (!node) throw new Error('GLB 缺少零件 ' + part.id)
    const mover = new T.Group()
    model.add(mover)
    mover.add(node)
    movers.set(part.id, mover)
    node.traverse((obj) => {
      if (!(obj instanceof T.Mesh)) return
      obj.userData.part = part.id
      originalMaterials.add(obj.material)
      obj.material = applyMaterial(obj, part.id)
      obj.castShadow = obj.material.name !== 'smoke'
      obj.receiveShadow = false
      picks.push(obj)
    })
    return { mover, delta: new T.Vector3().fromArray(part.delta) }
  })
  let wiring: ReturnType<typeof wiringOverlay> | undefined
  let ghostTarget = false
  let ghost = 0
  const shell = picks.filter(
    (m) =>
      ['graphite', 'rear'].includes(m.material.name) &&
      ['shell_right_main', 'shell_back_plate'].includes(m.userData.part),
  )
  const shellEdges = new T.LineBasicMaterial({
    color: '#848981',
    transparent: true,
    depthWrite: false,
  })
  const outlines: T.LineSegments[] = []
  function configureWiring(state: WiringState) {
    if (state.enabled && !wiring) {
      wiring = wiringOverlay(model, movers)
      for (const mesh of shell) {
        const edges = new T.LineSegments(
          new T.EdgesGeometry(mesh.geometry, 42),
          shellEdges,
        )
        edges.visible = false
        mesh.add(edges)
        outlines.push(edges)
      }
    }
    wiring?.configure(state)
    ghostTarget = state.enabled && state.xray
  }
  function fadeShell(blend: number) {
    const goal = Number(ghostTarget)
    if (ghost === goal) return
    ghost = T.MathUtils.lerp(ghost, goal, blend)
    if (Math.abs(ghost - goal) < 0.003) ghost = goal
    for (const mesh of shell) {
      mesh.material.opacity = 1 - ghost * 0.8
      if (mesh.material.transparent !== ghost > 0) {
        mesh.material.transparent = ghost > 0
        mesh.material.needsUpdate = true
      }
      mesh.material.depthWrite = !ghost
      mesh.castShadow = !ghost
    }
    shellEdges.opacity = ghost * 0.24
    for (const edge of outlines) edge.visible = ghost > 0
  }
  function pivot(mesh: T.Object3D, center: T.Vector3) {
    const axis = new T.Group()
    mesh.parent!.add(axis)
    axis.position.copy(center)
    axis.attach(mesh)
    return axis
  }
  const guard = pivot(
    model.getObjectByName('toggle_guard_orange')!,
    v(0.0484, 0.0595, -0.0162),
  )
  const wheel = pivot(
    model.getObjectByName('thumbwheel')!,
    v(0.0918, 0.028, -0.008),
  )
  const lever = pivot(
    picks.find((m) => m.material.name === 'toggle_lever')!,
    v(0.05675, 0.0579, -0.0162),
  )
  const led = new T.PointLight('#4ce0ff', 0.0005, 0.085, 2)
  led.position.set(0.027, 0.036, -0.01455)
  movers.get('ws2812_backlight')!.add(led)
  const diode = picks.find((m) => m.material.name === 'amber')!
    .material as T.MeshStandardMaterial
  // Soft glow on the inner front wall. Its color and falloff follow the physical LED.
  const pixels = new Uint8Array(64 * 64 * 4)
  for (let i = 0; i < 64 * 64; i++) {
    const r = Math.hypot((i % 64) - 31.5, Math.floor(i / 64) - 31.5) / 32
    pixels.fill(255, i * 4, i * 4 + 3)
    pixels[i * 4 + 3] = 190 * Math.max(0, 1 - r) ** 2
  }
  const haloMap = new T.DataTexture(pixels, 64, 64)
  haloMap.magFilter = T.LinearFilter
  haloMap.needsUpdate = true
  const halo = new T.Sprite(
    new T.SpriteMaterial({
      map: haloMap,
      transparent: true,
      depthWrite: false,
      blending: T.AdditiveBlending,
      toneMapped: false,
    }),
  )
  halo.position.set(0.027, 0.036, -0.002)
  halo.scale.setScalar(0.034)
  movers.get('ws2812_backlight')!.add(halo)

  let dark = false,
    view: View = 'hero',
    tween = false,
    expanded = 0,
    opening = 0
  let selected = '',
    hover = ''
  const target = v(0.046, 0.03, -0.012)
  controls.target.copy(target)
  const direction = new T.Vector3().fromArray(views.hero).normalize()
  camera.position.copy(target).addScaledVector(direction, 0.45)
  controls.update()
  controls.addEventListener('start', () => {
    tween = false
  })
  let aspect = 1
  function size() {
    const { width, height } = canvas.getBoundingClientRect()
    aspect = width / Math.max(1, height)
    renderer.setSize(width, height, false)
  }
  const observer = new ResizeObserver(size)
  observer.observe(canvas)
  size()
  function highlight() {
    for (const mesh of picks) {
      const mat = mesh.material
      if (!(mat instanceof T.MeshStandardMaterial) || mat === diode) continue
      const id = mesh.userData.part
      mat.emissive.setHex(
        id === hover ? 0x653322 : id === selected ? 0x30180a : 0,
      )
    }
  }
  const ray = new T.Raycaster()
  const pointer = new T.Vector2()
  function hit(e: PointerEvent | WheelEvent) {
    const r = canvas.getBoundingClientRect()
    ray.setFromCamera(
      pointer.set(
        ((e.clientX - r.left) / r.width) * 2 - 1,
        1 - ((e.clientY - r.top) / r.height) * 2,
      ),
      camera,
    )
    const hits = ray.intersectObjects<(typeof picks)[number]>(picks, false)
    const front = hits[0]?.object
    if (
      ghostTarget &&
      front &&
      (shell.includes(front) || front.material.name === 'smoke')
    ) {
      const internal = hits.find(
        (h) =>
          ![
            'shell_left_smoked',
            'shell_right_main',
            'shell_back_plate',
          ].includes(h.object.userData.part),
      )
      if (internal) return internal.object.userData.part
    }
    return front?.userData.part ?? ''
  }
  const listeners = new AbortController()
  const { signal } = listeners
  const isLever = (id: string) =>
    id === 'mts102_toggle' || id === 'toggle_guard_orange'
  const isKey = (id: string) => id === 'key_1_ridged' || id === 'key_2_dotted'
  let down:
    { id: string; x: number; y: number; at: number; steps: number } | undefined
  let drag: 'click' | 'orbit' | 'control' = 'click'
  canvas.addEventListener(
    'pointerdown',
    (e) => {
      if (!e.isPrimary || e.button !== 0) {
        down = undefined
        return
      }
      down = {
        id: hit(e),
        x: e.clientX,
        y: e.clientY,
        at: performance.now(),
        steps: 0,
      }
      drag = 'click'
    },
    { capture: true, signal },
  )
  canvas.addEventListener(
    'pointermove',
    (e) => {
      if (down) {
        const dx = e.clientX - down.x,
          dy = e.clientY - down.y
        if (drag === 'click' && Math.hypot(dx, dy) > 5)
          drag =
            (isLever(down.id) || down.id === 'thumbwheel') &&
            Math.abs(dx) > 1.4 * Math.abs(dy)
              ? 'control'
              : 'orbit'
        if (drag === 'control') {
          e.stopImmediatePropagation()
          const steps = Math.trunc(dx / 10)
          if (steps !== down.steps) {
            if (down.id === 'thumbwheel')
              action('wheel_delta', steps - down.steps)
            else if (steps) action('toggle_mute', steps > 0 ? 1 : 0)
            down.steps = steps
          }
        }
        return
      }
      const id = e.pointerType === 'touch' ? '' : hit(e)
      if (id !== hover) {
        hover = id
        canvas.style.cursor = id ? 'pointer' : 'grab'
        highlight()
      }
    },
    { capture: true, signal },
  )
  canvas.addEventListener(
    'pointerup',
    (e) => {
      const press = down
      down = undefined
      if (
        !e.isPrimary ||
        !press ||
        drag !== 'click' ||
        Math.hypot(e.clientX - press.x, e.clientY - press.y) > 5
      )
        return
      const id = hit(e)
      if (!id || id !== press.id) return
      select(id)
      if (isLever(id)) action('toggle_mute', Number(!panel.localLock))
      else if (id === 'thumbwheel') action('wheel_press')
      else if (isKey(id)) {
        const long = performance.now() - press.at >= 650
        action(
          id === 'key_1_ridged'
            ? long
              ? 'key1_long'
              : 'key1_short'
            : long
              ? 'key2_long'
              : 'key2_short',
        )
      }
    },
    { signal },
  )
  canvas.addEventListener(
    'pointercancel',
    () => {
      down = undefined
    },
    { signal },
  )
  canvas.addEventListener(
    'pointerleave',
    () => {
      hover = ''
      highlight()
    },
    { signal },
  )
  canvas.addEventListener(
    'wheel',
    (e) => {
      if (hit(e) !== 'thumbwheel' || !e.deltaY) return
      e.preventDefault()
      e.stopImmediatePropagation()
      action('wheel_delta', -Math.sign(e.deltaY))
    },
    { capture: true, passive: false, signal },
  )

  let last = performance.now(),
    paintTime = 0,
    flash = 0,
    fps = 0
  const pulses = new Map<string, number>()
  const nextTarget = new T.Vector3(),
    offset = new T.Vector3(),
    pos = new T.Vector3()
  renderer.setAnimationLoop((now: number) => {
    const elapsed = Math.max(0.001, (now - last) / 1000)
    const dt = Math.min(elapsed, 0.1)
    fps += (1 / elapsed - fps) * (1 - Math.exp(-2 * elapsed))
    last = now
    const blend = 1 - Math.exp(-dt * 9)
    expanded = T.MathUtils.lerp(expanded, tick(dt, now), blend)
    for (const { mover, delta } of paths)
      mover.position.copy(delta).multiplyScalar(expanded)
    opening = T.MathUtils.lerp(
      opening,
      Number(panel.localLock || panel.hardwareLock),
      blend,
    )
    guard.rotation.z = T.MathUtils.degToRad(-113 * (1 - opening))
    lever.rotation.z = T.MathUtils.degToRad(-26 * opening)
    wheel.rotation.x = T.MathUtils.lerp(
      wheel.rotation.x,
      panel.wheel * (Math.PI / 10),
      blend,
    )
    for (const [id, remaining] of pulses) {
      const time = Math.max(0, remaining - dt)
      if (time) pulses.set(id, time)
      else pulses.delete(id)
      const travel = Math.sin((time / 0.22) * Math.PI)
      const mover = movers.get(id)!
      if (id === 'thumbwheel') mover.position.x -= 0.0007 * travel
      else mover.position.y -= 0.0012 * travel
    }
    flash = Math.max(0, flash - dt * 3)
    const glow = panel.glow
    wiring?.frame(expanded, now / 1000, panel.locked, glow)
    fadeShell(blend)
    led.color.set(glow)
    diode.emissive.set(glow)
    diode.color.set(glow)
    diode.emissiveIntensity = 1.7 + flash
    led.intensity = (dark ? 0.0028 : 0.0017) * (1 + flash * 0.8)
    halo.material.color.set(glow)
    halo.material.opacity = dark ? 0.82 : 0.48
    paintTime += dt
    if (paintTime >= 1 / 24) {
      scope.paint(paintTime, fps)
      paintTime = 0
    }
    nextTarget.set(
      0.046 + 0.006 * expanded,
      0.03 + 0.018 * expanded,
      -0.012 - 0.014 * expanded,
    )
    offset.copy(nextTarget).sub(controls.target)
    controls.target.copy(nextTarget)
    camera.position.add(offset)
    if (tween) {
      pos.copy(nextTarget).addScaledVector(direction, 0.45)
      camera.position.lerp(pos, blend)
      if (camera.position.distanceTo(pos) < 0.0001) tween = false
    }
    const frame = Math.max(
      0.094 + 0.079 * expanded,
      (0.13 + 0.14 * expanded) / aspect,
    )
    camera.top = frame / 2
    camera.bottom = -frame / 2
    camera.right = (frame * aspect) / 2
    camera.left = -camera.right
    camera.updateProjectionMatrix()
    controls.update()
    renderer.render(scene, camera)
  })
  return {
    configureWiring,
    select(id: string) {
      selected = id
      highlight()
    },
    pulse(id: string) {
      if (movers.has(id)) pulses.set(id, 0.22)
      flash = 1
    },
    flash() {
      flash = 1
    },
    dispose() {
      renderer.setAnimationLoop(null)
      listeners.abort()
      observer.disconnect()
      controls.dispose()
      const geometries = new Set<T.BufferGeometry>()
      const textures = new Set<T.Texture>([scope.texture])
      scene.traverse((object) => {
        if (
          object instanceof T.Mesh ||
          object instanceof T.LineSegments ||
          object instanceof T.Sprite
        ) {
          if (!(object instanceof T.Sprite)) geometries.add(object.geometry)
          const list = Array.isArray(object.material)
            ? object.material
            : [object.material]
          for (const material of list) originalMaterials.add(material)
        }
      })
      originalMaterials.add(shellEdges)
      for (const material of originalMaterials) {
        for (const value of Object.values(material))
          if (value instanceof T.Texture) textures.add(value)
        material.dispose()
      }
      for (const texture of textures) {
        texture.dispose()
        if (
          typeof ImageBitmap !== 'undefined' &&
          texture.image instanceof ImageBitmap
        )
          texture.image.close()
      }
      for (const g of geometries) g.dispose()
      environment.dispose()
      key.shadow.dispose()
      renderer.dispose()
    },
    view(next: View) {
      view = next
      direction.fromArray(views[view]).normalize()
      camera.zoom = 1
      tween = true
    },
    theme(next: boolean) {
      dark = next
      scene.environmentIntensity = dark ? 0.48 : 1
      key.intensity = dark ? 0.85 : 2
      shadow.opacity = dark ? 0.32 : 0.14
    },
  }
}
