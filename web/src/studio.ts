import * as T from 'three'
import { OrbitControls } from 'three/addons/controls/OrbitControls.js'
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import parts from './data/parts.json'
import { materials } from './materials'
import { sim, oscilloscope } from './scope'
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
  tick: (dt: number) => number,
) {
  const renderer = new T.WebGLRenderer({ canvas, antialias: true, alpha: true })
  renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2))
  renderer.shadowMap.enabled = true
  renderer.shadowMap.type = T.VSMShadowMap
  renderer.toneMapping = T.ACESFilmicToneMapping
  const scene = new T.Scene()
  const pmrem = new T.PMREMGenerator(renderer)
  const room = new RoomEnvironment()
  scene.environment = pmrem.fromScene(room, 0.04).texture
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
  const scope = oscilloscope()
  const applyMaterial = materials(scope.texture)
  const { scene: model } = await new GLTFLoader().loadAsync(
    import.meta.env.BASE_URL + 'models/monolith_crt_2a.glb',
  )
  scene.add(model)
  const picks: T.Mesh<T.BufferGeometry, T.Material>[] = []
  const movers = new Map<string, T.Group>()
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
  const led = new T.PointLight(sim.led, 0.0005, 0.07, 2)
  led.position.set(0.027, 0.037, -0.0132)
  movers.get('ws2812_backlight')!.add(led)
  const diode = picks.find((m) => m.material.name === 'amber')!
    .material as T.MeshStandardMaterial
  // Soft glow on the inner front wall. Its color and falloff follow the physical LED.
  const haloCanvas = document.createElement('canvas')
  haloCanvas.width = haloCanvas.height = 64
  const ctx = haloCanvas.getContext('2d')!
  const gradient = ctx.createRadialGradient(32, 32, 0, 32, 32, 32)
  gradient.addColorStop(0, 'rgba(255,255,255,0.6)')
  gradient.addColorStop(0.28, 'rgba(255,255,255,0.24)')
  gradient.addColorStop(1, 'rgba(255,255,255,0)')
  ctx.fillStyle = gradient
  ctx.fillRect(0, 0, 64, 64)
  const halo = new T.Sprite(
    new T.SpriteMaterial({
      map: new T.CanvasTexture(haloCanvas),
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
  new ResizeObserver(size).observe(canvas)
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
  function hit(e: PointerEvent | WheelEvent) {
    const r = canvas.getBoundingClientRect()
    ray.setFromCamera(
      new T.Vector2(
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
  let down: [number, number] | null = null,
    dragged = false
  canvas.addEventListener('pointerdown', (e) => {
    if (!e.isPrimary) {
      dragged = true
      return
    }
    down = [e.clientX, e.clientY]
    dragged = false
  })
  canvas.addEventListener('pointermove', (e) => {
    if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) > 5)
      dragged = true
    const id = down || e.pointerType === 'touch' ? '' : hit(e)
    if (id !== hover) {
      hover = id
      highlight()
    }
  })
  canvas.addEventListener('pointerup', (e) => {
    if (
      e.isPrimary &&
      down &&
      !dragged &&
      Math.hypot(e.clientX - down[0], e.clientY - down[1]) <= 5
    ) {
      const id = hit(e)
      if (id) select(id)
    }
    if (e.isPrimary) down = null
  })
  canvas.addEventListener('pointercancel', () => {
    down = null
  })
  canvas.addEventListener('pointerleave', () => {
    hover = ''
    highlight()
  })
  const dial = document.querySelector<HTMLInputElement>('#wheel')!
  canvas.addEventListener(
    'wheel',
    (e) => {
      if (hit(e) !== 'thumbwheel') return
      e.preventDefault()
      e.stopImmediatePropagation()
      dial.value = String(
        T.MathUtils.clamp(sim.wheel - Math.sign(e.deltaY), -8, 8),
      )
      dial.dispatchEvent(new Event('input'))
    },
    { capture: true, passive: false },
  )

  let last = performance.now(),
    paintTime = 0,
    pulseKey = '',
    pulseTime = 0
  renderer.setAnimationLoop((now: number) => {
    const dt = Math.min((now - last) / 1000, 0.1)
    last = now
    const blend = 1 - Math.exp(-dt * 9)
    expanded = T.MathUtils.lerp(expanded, tick(dt), blend)
    for (const { mover, delta } of paths)
      mover.position.copy(delta).multiplyScalar(expanded)
    opening = T.MathUtils.lerp(opening, Number(sim.guard), blend)
    guard.rotation.z = T.MathUtils.degToRad(-113 * (1 - opening))
    lever.rotation.z = T.MathUtils.degToRad(-26 * opening)
    wheel.rotation.x = T.MathUtils.lerp(
      wheel.rotation.x,
      sim.wheel * 0.27,
      blend,
    )
    if (pulseTime > 0) {
      pulseTime = Math.max(0, pulseTime - dt)
      movers.get(pulseKey)!.position.y -=
        0.0009 * Math.sin((pulseTime / 0.24) * Math.PI)
    }
    const glow = sim.mode === 'mute' ? '#ff4318' : sim.led
    wiring?.frame(expanded, now / 1000, sim.guard, glow)
    fadeShell(blend)
    led.color.set(glow)
    diode.emissive.set(glow)
    halo.material.color.set(glow)
    halo.material.opacity = dark ? 0.78 : 0.25
    paintTime += dt
    if (paintTime >= 1 / 24) {
      scope.paint(paintTime)
      paintTime = 0
    }
    const nextTarget = v(
      0.046 + 0.006 * expanded,
      0.03 + 0.018 * expanded,
      -0.012 - 0.014 * expanded,
    )
    const offset = nextTarget.clone().sub(controls.target)
    controls.target.copy(nextTarget)
    camera.position.add(offset)
    if (tween) {
      const pos = nextTarget.clone().addScaledVector(direction, 0.45)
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
      pulseKey = id
      pulseTime = 0.24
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
      led.intensity = dark ? 0.0018 : 0.00045
      shadow.opacity = dark ? 0.32 : 0.14
    },
  }
}
