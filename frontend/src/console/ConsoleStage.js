// Console 3D stage: one detailed .glb, orbit, status tint, spin, and DOM pin labels.
// Own renderer per mount (the fleet stage in twin/stage.js is untouched). Transparent canvas: the CSS grid shows through.
import * as THREE from 'three'
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js'
import { PART_FOR, PIN_FOR } from './consoleModel'

const GLOW = { danger: new THREE.Color(0xff2a1a), check: new THREE.Color(0xffc400), pick: new THREE.Color(0x4da3ff) }
const reduced = () => matchMedia('(prefers-reduced-motion: reduce)').matches

/**
 * mountConsoleStage(el, { modelKey, theme, pinsEl, onPick, onStatus })
 *   set({ running, tint: {part: 'check'|'danger'}, selected: part|null, pins: {sensor: {label, band}} })
 *   setTheme('dark'|'light'), dispose()
 */
export function mountConsoleStage(el, { modelKey, theme, pinsEl, onPick, onStatus }) {
  const noop = { set() {}, setTheme() {}, dispose() {} }
  let renderer
  try {
    renderer = new THREE.WebGLRenderer({ alpha: true, antialias: true })
  } catch {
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
  const key = new THREE.DirectionalLight(0xffffff, 2.2); key.position.set(5, 11, 7)
  const rim = new THREE.DirectionalLight(0xffffff, 0.6); rim.position.set(-6, 5, -6)
  scene.add(hemi, key, rim)
  const cam = new THREE.PerspectiveCamera(36, 1, 0.05, 100)
  const orb = { az: 35, el: 24, dist: 6 }
  const target = new THREE.Vector3(0, 0.6, 0)
  const root = new THREE.Group(); scene.add(root)

  let state = { running: false, tint: {}, selected: null, pins: {} }
  let model = null, mixer = null, disposed = false, raf = 0
  const meshes = []               // { mesh, part }
  const pinObj = {}               // pin name -> Object3D
  const pinBtn = {}               // sensor -> <button>
  const shadowMat = new THREE.MeshBasicMaterial({ transparent: true, depthWrite: false, color: 0x000000, opacity: 0.5 })

  const setTheme = (t) => {
    const L = t === 'light'
    hemi.groundColor.set(L ? 0xaab4c2 : 0x2a3442); hemi.intensity = L ? 1.25 : 1.0
    key.intensity = L ? 2.0 : 2.2; rim.intensity = L ? 0.4 : 0.6
    shadowMat.opacity = L ? 0.2 : 0.5
  }
  setTheme(theme)

  const place = () => {
    const az = (orb.az * Math.PI) / 180, e = (orb.el * Math.PI) / 180
    cam.position.set(target.x + Math.sin(az) * Math.cos(e) * orb.dist, target.y + Math.sin(e) * orb.dist, target.z + Math.cos(az) * Math.cos(e) * orb.dist)
    cam.lookAt(target)
  }
  const resize = () => {
    const w = el.clientWidth, h = el.clientHeight
    if (!w || !h) return
    renderer.setSize(w, h, false); cam.aspect = w / h; cam.updateProjectionMatrix(); place()
  }
  const ro = new ResizeObserver(resize); ro.observe(el)

  // ---- model ----
  new GLTFLoader().load(`/models-detailed/${modelKey}.glb`, (gl) => {
    if (disposed) return
    model = gl.scene
    model.traverse((n) => {
      if (n.isMesh) { n.material = n.material.clone(); meshes.push({ mesh: n, part: n.name.replace(/^part_/, '') }) }
      if (n.name.startsWith('pin_')) pinObj[n.name.slice(4)] = n
    })
    root.add(model)
    const box = new THREE.Box3().setFromObject(model), size = box.getSize(new THREE.Vector3()), c = box.getCenter(new THREE.Vector3())
    target.set(c.x, size.y * 0.45, c.z)
    orb.dist = Math.max(size.x, size.y * 1.4, size.z) * 1.9
    const sh = new THREE.Mesh(new THREE.PlaneGeometry(size.x * 1.35, size.z * 1.6), shadowMat)
    const cvs = document.createElement('canvas'); cvs.width = cvs.height = 128
    const g = cvs.getContext('2d'), r = g.createRadialGradient(64, 64, 4, 64, 64, 64)
    r.addColorStop(0, 'rgba(0,0,0,1)'); r.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = r; g.fillRect(0, 0, 128, 128)
    shadowMat.map = new THREE.CanvasTexture(cvs); shadowMat.needsUpdate = true
    sh.rotation.x = -Math.PI / 2; sh.position.set(c.x, 0.004, c.z); root.add(sh)
    mixer = new THREE.AnimationMixer(model)
    gl.animations.forEach((a) => mixer.clipAction(a).play())
    resize(); onStatus('ready')
  }, undefined, () => { if (!disposed) onStatus('error', 'The 3D model could not be loaded.') })
  onStatus('loading')

  // ---- orbit and pick ----
  const ray = new THREE.Raycaster(), ptr = new THREE.Vector2()
  let drag = null
  const pickSensor = (e) => {
    const r = cv.getBoundingClientRect()
    ptr.set(((e.clientX - r.left) / r.width) * 2 - 1, -((e.clientY - r.top) / r.height) * 2 + 1)
    ray.setFromCamera(ptr, cam)
    const hit = ray.intersectObjects(meshes.map((m) => m.mesh), false)[0]
    if (!hit) return null
    const part = meshes.find((m) => m.mesh === hit.object)?.part
    return Object.entries(PART_FOR[modelKey] ?? {}).find(([, p]) => p === part)?.[0] ?? null
  }
  const down = (e) => { drag = { x: e.clientX, y: e.clientY, moved: 0 }; cv.setPointerCapture(e.pointerId); cv.style.cursor = 'grabbing' }
  const move = (e) => {
    if (!drag) return
    const dx = e.clientX - drag.x, dy = e.clientY - drag.y
    drag.moved += Math.abs(dx) + Math.abs(dy); drag.x = e.clientX; drag.y = e.clientY
    orb.az -= dx * 0.4; orb.el = Math.max(6, Math.min(78, orb.el + dy * 0.3)); place()
  }
  const up = (e) => { const click = drag && drag.moved < 5; drag = null; cv.style.cursor = 'grab'; if (click) onPick(pickSensor(e)) }
  const wheel = (e) => { e.preventDefault(); orb.dist = Math.max(1.5, Math.min(40, orb.dist * (1 + Math.sign(e.deltaY) * 0.08))); place() }
  cv.addEventListener('pointerdown', down); cv.addEventListener('pointermove', move); cv.addEventListener('pointerup', up)
  cv.addEventListener('wheel', wheel, { passive: false })

  // ---- pins ----
  const syncPinButtons = () => {
    for (const s of Object.keys(pinBtn)) if (!state.pins[s]) { pinBtn[s].remove(); delete pinBtn[s] }
    for (const [s, p] of Object.entries(state.pins)) {
      let b = pinBtn[s]
      if (!b) {
        b = document.createElement('button'); b.type = 'button'; b.setAttribute('data-sensor', s)
        b.addEventListener('click', (e) => { e.stopPropagation(); onPick(s) })
        pinsEl.appendChild(b); pinBtn[s] = b
      }
      b.className = `cpin cpin--${p.band}`
      if (b.textContent !== p.label) b.textContent = p.label
    }
  }

  const v = new THREE.Vector3(), clock = new THREE.Clock()
  const frame = () => {
    raf = requestAnimationFrame(frame)
    const dt = clock.getDelta(), now = performance.now() / 1000, still = reduced()
    if (mixer) { mixer.timeScale = state.running && !still ? 0.5 : 0; mixer.update(dt) }
    const anyDanger = Object.values(state.tint).includes('danger')
    root.position.x = anyDanger && !still ? (Math.random() - 0.5) * 0.01 : 0
    const selPart = state.selected
    for (const { mesh, part } of meshes) {
      const m = mesh.material, t = state.tint[part]
      if (t === 'danger') { m.emissive.copy(GLOW.danger); m.emissiveIntensity = still ? 0.45 : 0.28 + 0.28 * (0.5 + 0.5 * Math.sin(now * 5)) }
      else if (t === 'check') { m.emissive.copy(GLOW.check); m.emissiveIntensity = 0.4 }
      else if (part === selPart) { m.emissive.copy(GLOW.pick); m.emissiveIntensity = 0.3 }
      else m.emissiveIntensity = 0
    }
    const w = el.clientWidth, h = el.clientHeight
    for (const [s, b] of Object.entries(pinBtn)) {
      const o = pinObj[PIN_FOR[modelKey]?.[s]] ?? pinObj.housing
      if (!o) { b.style.display = 'none'; continue }
      o.getWorldPosition(v); v.project(cam)
      if (v.z > 1) { b.style.display = 'none'; continue }
      b.style.display = ''
      b.style.transform = `translate(${((v.x * 0.5 + 0.5) * w).toFixed(1)}px,${((-v.y * 0.5 + 0.5) * h).toFixed(1)}px) translate(-50%,-100%)`
    }
    renderer.render(scene, cam)
  }
  frame()

  return {
    set(next) { state = { ...state, ...next }; syncPinButtons() },
    setTheme,
    dispose() {
      disposed = true; cancelAnimationFrame(raf); ro.disconnect()
      cv.removeEventListener('pointerdown', down); cv.removeEventListener('pointermove', move); cv.removeEventListener('pointerup', up); cv.removeEventListener('wheel', wheel)
      Object.values(pinBtn).forEach((b) => b.remove())
      scene.traverse((n) => { if (n.isMesh) { n.geometry?.dispose(); n.material?.dispose?.() } })
      shadowMat.map?.dispose(); shadowMat.dispose(); mixer?.stopAllAction()
      renderer.dispose(); cv.remove()
    },
  }
}
