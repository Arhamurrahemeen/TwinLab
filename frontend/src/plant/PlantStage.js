// Plant hall: grated floor, back wall, beams, pipes and the detailed machine models, with DOM status tags on top.
// Own renderer per mount (twin/stage.js and the console stage are untouched). Transparent canvas: the CSS grid shows through.
// Status is only drawn here, never derived: it arrives in state.machines[].status from /fleet.
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { clone as cloneSkinned } from 'three/addons/utils/SkeletonUtils.js'
import { modelKeyFor } from '../console/consoleModel'
import { hallBounds, pipeRoutes } from './plantModel'

const SCALE = { motor: 1.5, pump: 1.3, compressor: 1.2, genset: 1.0, chiller: 1.0 }
const FLIP = { pump: true, compressor: true, genset: true }      // models are turned so their detailed side faces the camera
const GLOW = { danger: new THREE.Color(0xff2a1a), check: new THREE.Color(0xffc400) }
const Z = { ok: 1, no_signal: 2, check: 3, danger: 4 }
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches

function canvasTex(w, h, draw, repeat) {
  const c = document.createElement('canvas'); c.width = w; c.height = h
  draw(c.getContext('2d'))
  const t = new THREE.CanvasTexture(c)
  if (repeat) { t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(repeat[0], repeat[1]); t.anisotropy = 8 }
  return t
}
const floorTex = (base, line, slot, repeat) => canvasTex(256, 256, (g) => {
  g.fillStyle = base; g.fillRect(0, 0, 256, 256); g.strokeStyle = line; g.lineWidth = 3; g.strokeRect(1, 1, 254, 254); g.lineWidth = 1
  for (let i = 64; i < 256; i += 64) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i, 256); g.stroke(); g.beginPath(); g.moveTo(0, i); g.lineTo(256, i); g.stroke() }
  g.fillStyle = slot; for (let a = 0; a < 4; a++) for (let b = 0; b < 4; b++) g.fillRect(a * 64 + 22, b * 64 + 28, 20, 8)
}, repeat)
const wallTex = (base, line) => canvasTex(1024, 324, (g) => {
  g.fillStyle = base; g.fillRect(0, 0, 1024, 324); g.strokeStyle = line; g.lineWidth = 2
  for (let x = 0; x <= 1024; x += 108) { g.beginPath(); g.moveTo(x, 0); g.lineTo(x, 324); g.stroke() }
  g.beginPath(); g.moveTo(0, 130); g.lineTo(1024, 130); g.stroke(); g.beginPath(); g.moveTo(0, 270); g.lineTo(1024, 270); g.stroke()
})
const blobTex = () => canvasTex(128, 128, (g) => {
  const r = g.createRadialGradient(64, 64, 4, 64, 64, 64); r.addColorStop(0, 'rgba(0,0,0,1)'); r.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128)
})

/**
 * mountPlantStage(el, { theme, tagsEl, onPick, onStatus })
 *   set({ machines: [{ id, assetType, x, z, rot, status, tag: { id, word, detail } }], selected })
 *   setTheme('dark'|'light'), dispose()
 */
export function mountPlantStage(el, { theme, tagsEl, onPick, onStatus }) {
  const noop = { set() {}, setTheme() {}, dispose() {} }
  let renderer
  try { renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true }) } catch {
    onStatus('error', 'This browser could not start WebGL, so the 3D view is off.')
    return noop
  }
  renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
  renderer.setClearColor(0x000000, 0)
  const cv = renderer.domElement
  cv.style.cssText = 'position:absolute;inset:0;width:100%;height:100%;display:block;cursor:grab;touch-action:pan-y'
  el.appendChild(cv)

  const scene = new THREE.Scene()
  const hemi = new THREE.HemisphereLight(0xffffff, 0x2a3442, 1.0)
  const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(6, 12, 8)
  const rim = new THREE.DirectionalLight(0xffffff, 0.6); rim.position.set(-8, 5, -6)
  scene.add(hemi, key, rim)
  const cam = new THREE.PerspectiveCamera(38, 1, 0.1, 160)
  const orb = { az: 10, el: 27, dist: 24 }, target = new THREE.Vector3(0, 0.7, 0)
  let dist0 = 24, themeName = theme, disposed = false, raf = 0

  const room = new THREE.Group(), pipes = new THREE.Group(), things = new THREE.Group()
  scene.add(room, pipes, things)
  const floorMat = new THREE.MeshStandardMaterial({ roughness: 0.95, metalness: 0 })
  const wallMat = new THREE.MeshStandardMaterial({ roughness: 1, metalness: 0 })
  const beamMat = new THREE.MeshStandardMaterial({ roughness: 0.7, metalness: 0.3 })
  const cabMat = new THREE.MeshStandardMaterial({ roughness: 0.7, metalness: 0.2 })
  const pipeMats = [0, 1, 2].map(() => new THREE.MeshStandardMaterial({ roughness: 0.45, metalness: 0.35 }))   // blue, violet, air grey
  const frameMat = new THREE.LineBasicMaterial({ color: 0x4da3ff })
  const shadowTex = blobTex()
  const frame = new THREE.LineLoop(new THREE.BufferGeometry().setFromPoints([[-.5, 0, -.5], [.5, 0, -.5], [.5, 0, .5], [-.5, 0, .5]].map((p) => new THREE.Vector3(...p))), frameMat)
  frame.position.y = 0.012; frame.visible = false; scene.add(frame)
  const trash = []   // geometries/textures to free on rebuild or dispose

  const applyTheme = (t) => {
    themeName = t; const L = t === 'light'
    hemi.groundColor.set(L ? 0xaab4c2 : 0x2a3442); hemi.intensity = L ? 1.25 : 1.0; key.intensity = L ? 2.0 : 2.2; rim.intensity = L ? 0.4 : 0.6
    beamMat.color.set(L ? 0xb4bdca : 0x2f3b4b); cabMat.color.set(L ? 0xd3d9e2 : 0x1c2531)
    pipeMats[0].color.set(L ? 0x2468b8 : 0x3c8dde); pipeMats[1].color.set(L ? 0x6a55c9 : 0x8f7bde); pipeMats[2].color.set(L ? 0x8996a8 : 0xc5ceda)
    frameMat.color.set(L ? 0x1f6feb : 0x4da3ff)
    if (floorMat.map) { floorMat.map.dispose(); wallMat.map?.dispose() }
    const r = floorMat.userData.repeat ?? [19, 12]
    floorMat.map = floorTex(L ? '#F4F6F9' : '#10161E', L ? '#C8D0DB' : '#222D3A', L ? '#DDE3EA' : '#1B2531', r); floorMat.color.set(L ? 0xffffff : 0x6a6f78); floorMat.needsUpdate = true
    wallMat.map = wallTex(L ? '#E6EAF0' : '#0E141B', L ? '#CBD3DE' : '#1B2531'); wallMat.color.set(L ? 0xffffff : 0x7a7f88); wallMat.needsUpdate = true
    for (const m of machines.values()) m.shadow.material.opacity = L ? 0.2 : 0.5
  }

  // ---- camera ----
  const place = () => {
    const az = (orb.az * Math.PI) / 180, e = (orb.el * Math.PI) / 180, d = orb.dist * Math.max(1, 1.5 / cam.aspect)
    cam.position.set(target.x + Math.sin(az) * Math.cos(e) * d, target.y + Math.sin(e) * d, target.z + Math.cos(az) * Math.cos(e) * d)
    cam.lookAt(target)
  }
  const resize = () => {
    const w = el.clientWidth, h = el.clientHeight
    if (!w || !h) return
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); place()
  }
  const ro = new ResizeObserver(resize); ro.observe(el)

  // ---- models ----
  const loader = new GLTFLoader(), cache = new Map()
  const loadModel = (k) => {
    if (!cache.has(k)) cache.set(k, new Promise((res) => loader.load(`/models-detailed/${k}.glb`, res, undefined, () => res(null))))
    return cache.get(k)
  }

  // ---- machines and room ----
  const machines = new Map()   // id -> { group, mats, mixer, top, w, d, ox, oz, shadow, btn, status, hasModel }
  let sig = '', token = 0, state = { machines: [], selected: null }

  const clearBuilt = () => {
    for (const m of machines.values()) { m.btn?.remove(); m.mixer?.stopAllAction() }
    machines.clear()
    for (const g of [things, room, pipes]) { while (g.children.length) g.remove(g.children[0]) }
    trash.splice(0).forEach((o) => o.dispose?.())
  }
  const addMesh = (parent, geo, mat, x, y, z) => { trash.push(geo); const m = new THREE.Mesh(geo, mat); m.position.set(x, y, z); parent.add(m); return m }

  const buildRoom = (b) => {
    const w = b.maxX - b.minX, d = b.maxZ - b.minZ, cx = (b.minX + b.maxX) / 2, cz = (b.minZ + b.maxZ) / 2
    floorMat.userData.repeat = [w, d]
    const floor = addMesh(room, new THREE.PlaneGeometry(w, d), floorMat, cx, 0, cz); floor.rotation.x = -Math.PI / 2
    addMesh(room, new THREE.PlaneGeometry(w, 6), wallMat, cx, 3, b.minZ)
    for (let bx = Math.ceil(b.minX / 4) * 4; bx <= b.maxX; bx += 4) addMesh(room, new THREE.BoxGeometry(0.24, 0.34, d - 0.8), beamMat, bx, 4.6, cz)
    addMesh(room, new THREE.BoxGeometry(w, 0.34, 0.24), beamMat, cx, 4.6, b.minZ + 0.2)
    for (let i = 0; i < 3; i++) addMesh(room, new THREE.BoxGeometry(1.15, 2.6, 0.55), cabMat, b.minX + 0.9 + i * 1.3, 1.3, b.minZ + 0.35)
    addMesh(room, new THREE.CylinderGeometry(0.9, 0.9, 2.0, 32), cabMat, b.maxX - 0.9, 1.0, b.minZ + 1.0)    // storage tank prop (not monitored)
    addMesh(room, new THREE.SphereGeometry(0.9, 32, 12, 0, Math.PI * 2, 0, Math.PI / 2), cabMat, b.maxX - 0.9, 2.0, b.minZ + 1.0)
    applyTheme(themeName)
  }

  const pipeSeg = (a, b2, r, mat) => {
    const A = new THREE.Vector3(...a), B = new THREE.Vector3(...b2), len = A.distanceTo(B)
    if (len < 0.01) return
    const m = addMesh(pipes, new THREE.CylinderGeometry(r, r, len, 20), mat, 0, 0, 0)
    m.position.copy(A).add(B).multiplyScalar(0.5)
    m.quaternion.setFromUnitVectors(new THREE.Vector3(0, 1, 0), B.clone().sub(A).normalize())
  }
  const buildPipes = (placed) => {
    const routes = pipeRoutes(placed)
    if (!routes.length) return
    const H = 3.9, hd = routes[0]
    pipeSeg([hd.x1, H, hd.z1], [hd.x2, H, hd.z2], 0.24, pipeMats[0])
    routes.slice(1).forEach((r, i) => {
      const mat = pipeMats[i % 3], rad = [0.16, 0.13, 0.11][i % 3], top = machines.get(placed[i].id)?.top ?? 1.5
      pipeSeg([r.x1, H, r.z1], [r.x2, H, r.z2], rad, mat)
      pipeSeg([r.x2, H, r.z2], [r.x2, top + 0.05, r.z2], rad, mat)
      addMesh(pipes, new THREE.SphereGeometry(rad * 1.02, 18, 14), mat, r.x2, H, r.z2)
    })
  }

  const buildMachine = (m, gl) => {
    const g = new THREE.Group(); g.position.set(m.x, 0, m.z); g.rotation.y = ((m.rot ?? 0) * Math.PI) / 180; g.userData.id = m.id
    const k = modelKeyFor(m.assetType), mats = []
    let mixer = null
    if (gl) {
      const o = cloneSkinned(gl.scene); o.scale.setScalar(SCALE[k] ?? 1); if (FLIP[k]) o.rotation.y = Math.PI
      o.traverse((n) => { if (n.isMesh) { n.material = n.material.clone(); mats.push(n.material) } })
      g.add(o)
      mixer = new THREE.AnimationMixer(o); gl.animations.forEach((a) => mixer.clipAction(a).play())
    } else {   // no detailed model for this type: a plain crate on a base, tagged "no 3D model"
      const mat = new THREE.MeshStandardMaterial({ color: 0x7c8794, roughness: 0.7, metalness: 0.2 }); mats.push(mat)
      addMesh(g, new THREE.BoxGeometry(2.2, 1.3, 1.5), mat, 0, 0.75, 0)
      addMesh(g, new THREE.BoxGeometry(2.6, 0.1, 1.9), mat, 0, 0.05, 0)
    }
    const bb = new THREE.Box3().setFromObject(g), w = bb.max.x - bb.min.x, d = bb.max.z - bb.min.z
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(w * 1.25, d * 1.45), new THREE.MeshBasicMaterial({ map: shadowTex, transparent: true, depthWrite: false, color: 0x000000, opacity: themeName === 'light' ? 0.2 : 0.5 }))
    sh.rotation.x = -Math.PI / 2; sh.position.y = 0.008; sh.position.x = (bb.max.x + bb.min.x) / 2 - m.x; sh.position.z = (bb.max.z + bb.min.z) / 2 - m.z
    trash.push(sh.geometry, sh.material); g.add(sh); things.add(g)
    const e = { group: g, mats, mixer, top: bb.max.y, w, d, ox: (bb.max.x + bb.min.x) / 2 - m.x, oz: (bb.max.z + bb.min.z) / 2 - m.z, shadow: sh, btn: null, hasModel: !!gl }
    machines.set(m.id, e); return e
  }

  const makeTag = (m) => {
    const b = document.createElement('button'); b.type = 'button'
    b.addEventListener('click', (ev) => { ev.stopPropagation(); onPick(m.id) })
    tagsEl.appendChild(b); return b
  }
  const paintTags = () => {
    for (const m of state.machines) {
      const e = machines.get(m.id); if (!e) continue
      if (!e.btn) e.btn = makeTag(m)
      e.status = m.status
      const sel = state.selected === m.id
      e.btn.className = `ptag ptag--${m.status}${sel ? ' is-sel' : ''}`
      e.btn.style.zIndex = String(sel ? 6 : Z[m.status] ?? 1)
      e.btn.setAttribute('aria-label', `${m.tag.id}, ${m.tag.word}${m.tag.detail ? `, ${m.tag.detail}` : ''}${e.hasModel ? '' : ', no 3D model'}`)
      e.btn.replaceChildren()
      const head = document.createElement('span'); head.className = 'ptag-h'
      const id = document.createElement('b'); id.textContent = m.tag.id
      const word = document.createElement('span'); word.className = 'ptag-w'; word.textContent = m.tag.word
      head.append(id, word); e.btn.append(head)
      const extra = [m.tag.detail, e.hasModel ? null : 'no 3D model'].filter(Boolean).join(' · ')
      if (extra) { const d = document.createElement('span'); d.className = 'ptag-d'; d.textContent = extra; e.btn.append(d) }
    }
    const f = state.selected ? machines.get(state.selected) : null
    frame.visible = !!f
    if (f) { frame.position.set(f.group.position.x + f.ox, 0.012, f.group.position.z + f.oz); frame.scale.set(f.w * 1.05, 1, f.d * 1.05) }
  }

  const rebuild = async (next) => {
    const mine = ++token
    clearBuilt()
    if (!next.machines.length) { onStatus('ready'); return }
    onStatus('loading')
    const keys = [...new Set(next.machines.map((m) => modelKeyFor(m.assetType)).filter(Boolean))]
    const loaded = Object.fromEntries(await Promise.all(keys.map(async (k) => [k, await loadModel(k)])))
    if (disposed || mine !== token) return
    const placed = next.machines.map((m) => ({ id: m.id, x: m.x, z: m.z, rot: m.rot }))
    next.machines.forEach((m) => buildMachine(m, loaded[modelKeyFor(m.assetType)] ?? null))
    const b = hallBounds(placed)
    buildRoom(b); buildPipes(placed)
    const w = b.maxX - b.minX, d = b.maxZ - b.minZ
    dist0 = Math.max(w, d * 1.5) * 1.1; orb.dist = dist0
    target.set((b.minX + b.maxX) / 2 + w * 0.08, 0.7, (b.minZ + b.maxZ) / 2)
    resize(); paintTags()
    const missing = keys.some((k) => !loaded[k])
    if (missing) onStatus('error', 'Some 3D models could not be loaded.'); else onStatus('ready')
  }

  // ---- orbit and pick ----
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2()
  let drag = null
  const pick = (e) => {
    const r = cv.getBoundingClientRect()
    ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
    ray.setFromCamera(ptr, cam)
    const hit = ray.intersectObjects(things.children, true)[0]
    if (!hit) return null
    let o = hit.object
    while (o && !o.userData.id) o = o.parent
    return o?.userData.id ?? null
  }
  const down = (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; cv.setPointerCapture(e.pointerId); cv.style.cursor = 'grabbing' }
  const move = (e) => {
    if (!drag) return
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y
    drag.moved += Math.abs(dx) + Math.abs(dy); drag.x = e.clientX; drag.y = e.clientY
    orb.az -= dx * 0.3; orb.el = Math.max(8, Math.min(75, orb.el + dy * 0.25)); place()
  }
  const up = (e) => { const click = drag && drag.moved < 5; drag = null; cv.style.cursor = 'grab'; if (click) onPick(pick(e)) }
  const wheel = (e) => { e.preventDefault(); orb.dist = Math.max(dist0 * 0.4, Math.min(dist0 * 1.6, orb.dist * (1 + Math.sign(e.deltaY) * 0.08))); place() }
  cv.addEventListener('pointerdown', down); cv.addEventListener('pointermove', move); cv.addEventListener('pointerup', up)
  cv.addEventListener('wheel', wheel, { passive: false })

  // ---- loop ----
  const v = new THREE.Vector3(), clock = new THREE.Clock()
  const frameLoop = () => {
    raf = requestAnimationFrame(frameLoop)
    const dt = clock.getDelta(), now = performance.now() / 1000, still = reduced()
    const w = el.clientWidth, h = el.clientHeight
    for (const e of machines.values()) {
      if (e.mixer) { e.mixer.timeScale = e.status && e.status !== 'no_signal' && !still ? 0.5 : 0; e.mixer.update(dt) }
      const glow = GLOW[e.status]
      for (const m of e.mats) {
        if (glow) { m.emissive.copy(glow); m.emissiveIntensity = e.status === 'danger' && !still ? 0.22 + 0.22 * (0.5 + 0.5 * Math.sin(now * 5)) : 0.35 }
        else m.emissiveIntensity = 0
      }
      if (e.btn) {
        v.set(e.group.position.x + e.ox, e.top + 0.2, e.group.position.z + e.oz).project(cam)
        if (v.z > 1) e.btn.style.display = 'none'
        else { e.btn.style.display = ''; e.btn.style.transform = `translate(${((v.x * 0.5 + 0.5) * w).toFixed(1)}px,${((-v.y * 0.5 + 0.5) * h).toFixed(1)}px) translate(-50%,-100%)` }
      }
    }
    renderer.render(scene, cam)
  }
  applyTheme(theme); place(); frameLoop()

  return {
    set(next) {
      const nsig = JSON.stringify(next.machines.map((m) => [m.id, m.assetType, m.x, m.z, m.rot]))
      state = next
      if (nsig !== sig) { sig = nsig; rebuild(next) } else paintTags()
    },
    setTheme: applyTheme,
    dispose() {
      disposed = true; token++; cancelAnimationFrame(raf); ro.disconnect()
      cv.removeEventListener('pointerdown', down); cv.removeEventListener('pointermove', move); cv.removeEventListener('pointerup', up); cv.removeEventListener('wheel', wheel)
      clearBuilt()
      ;[floorMat, wallMat].forEach((m) => { m.map?.dispose(); m.dispose() })
      ;[beamMat, cabMat, frameMat, ...pipeMats].forEach((m) => m.dispose())
      frame.geometry.dispose(); shadowTex.dispose(); renderer.dispose(); cv.remove()
    },
  }
}
