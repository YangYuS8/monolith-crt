import * as T from 'three'

function grain() {
  const size = 128,
    data = new Uint8Array(size * size)
  let seed = 37
  for (let i = 0; i < data.length; i++) {
    seed = (1664525 * seed + 1013904223) >>> 0
    data[i] = seed >>> 24
  }
  const map = new T.DataTexture(data, size, size, T.RedFormat)
  map.wrapS = map.wrapT = T.RepeatWrapping
  map.magFilter = T.LinearFilter
  map.minFilter = T.LinearMipMapLinearFilter
  map.generateMipmaps = map.needsUpdate = true
  return map
}

export function materials(screen: T.Texture) {
  const bump = grain()
  const steel = { color: '#acaca2', metalness: 0.83, roughness: 0.36 }
  const finish: Record<string, T.MeshPhysicalMaterialParameters> = {
    graphite: {
      color: '#dbd6bf',
      roughness: 0.66,
      bumpMap: bump,
      bumpScale: 0.000023,
    },
    key: {
      color: '#ede9d8',
      roughness: 0.67,
      bumpMap: bump,
      bumpScale: 0.000025,
    },
    rear: { color: '#424642', metalness: 0.19, roughness: 0.65 },
    signal: { color: '#ff5c14', roughness: 0.36, clearcoat: 0.2 },
    smoke: {
      color: '#666456',
      roughness: 0.16,
      clearcoat: 1,
      clearcoatRoughness: 0.13,
      transparent: true,
      opacity: 0.31,
      depthWrite: false,
      side: T.DoubleSide,
    },
    pcb: { color: '#183a33', roughness: 0.51, metalness: 0.17 },
    shield: { color: '#999c91', roughness: 0.55, metalness: 0.54 },
    steel,
    toggle_lever: steel,
    tin: steel,
    gold: { color: '#d6ad61', metalness: 0.83, roughness: 0.33 },
  }
  return (mesh: T.Mesh, part: string) => {
    const src = mesh.material as T.MeshStandardMaterial
    if (src.name.includes('phosphor'))
      return new T.MeshBasicMaterial({ map: screen, toneMapped: false })
    const spec =
      part === 'thumbwheel'
        ? { color: '#414442', roughness: 0.6, metalness: 0.25 }
        : finish[src.name]
    if (!spec) return src.clone()
    if (spec.bumpMap) {
      const g = mesh.geometry,
        pos = g.attributes.position,
        n = g.attributes.normal
      const uv = new Float32Array(pos.count * 2)
      for (let i = 0; i < pos.count; i++) {
        const nx = Math.abs(n.getX(i)),
          ny = Math.abs(n.getY(i)),
          nz = Math.abs(n.getZ(i))
        uv[i * 2] = (nx > nz && nx > ny ? pos.getZ(i) : pos.getX(i)) * 240
        uv[i * 2 + 1] = (ny > nx && ny > nz ? pos.getZ(i) : pos.getY(i)) * 240
      }
      g.setAttribute('uv', new T.BufferAttribute(uv, 2))
    }
    return new T.MeshPhysicalMaterial({ ...spec, name: src.name })
  }
}
