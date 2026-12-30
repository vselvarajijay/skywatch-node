// Run from the Pages root with three@0.180.0 and esbuild installed locally.
// npx esbuild tools/model-source.js --bundle --minify --format=esm --target=es2020 --outfile=vendor/model.js
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import { OrbitControls } from 'three/addons/controls/OrbitControls.js';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';

const modelURL = new URL(globalThis.SKYWATCH_MODEL || '../media/trial-populated.glb', import.meta.url);
const vec = (x, y, z) => new THREE.Vector3(x, y, z);

// Fit both PCB and projecting hardware at the current angle and viewport aspect.
// Model coordinates are in metres, with front facing +Y and antenna jacks toward −Z.
function fit(corners, direction, aspect, fov) {
  const right = vec(0, 1, 0).cross(direction).normalize();
  const up = direction.clone().cross(right);
  const slope = Math.tan(THREE.MathUtils.degToRad(fov) / 2);
  return Math.max(...corners.map(point => point.dot(direction) + 1.12 / slope *
    Math.max(Math.abs(point.dot(right)) / aspect, Math.abs(point.dot(up)))));
}

export async function mount(stage) {
  const canvas = document.createElement('canvas');
  canvas.style.cssText = 'display:block;width:100%;height:100%;cursor:grab;outline-offset:-3px';
  canvas.tabIndex = 0;
  canvas.setAttribute('aria-label', 'Skywatch board. Drag to orbit, scroll to zoom, or use the arrow keys to rotate.');
  const context = canvas.getContext('webgl2', { alpha: true, antialias: true });
  if (!context) throw new Error('WebGL 2 is unavailable.');
  const renderer = new THREE.WebGLRenderer({ canvas, context, alpha: true, antialias: true });
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(26, 1, .003, 2);
  const controls = new OrbitControls(camera, canvas);
  const key = new THREE.DirectionalLight(0xfff7ec, 2);
  let environment, observer, frame = 0, closed = false;

  function draw() {
    if (closed || frame) return;
    frame = requestAnimationFrame(() => {
      frame = 0;
      // Tight depth range keeps copper and mask separated while inspecting details.
      const distance = camera.position.distanceTo(controls.target);
      camera.near = Math.max(.00025, distance - .14);
      camera.far = distance + .14;
      camera.updateProjectionMatrix();
      renderer.render(scene, camera);
    });
  }

  function destroy() {
    if (closed) return;
    closed = true;
    cancelAnimationFrame(frame);
    observer?.disconnect();
    controls.removeEventListener('change', draw);
    controls.dispose();
    canvas.removeEventListener('keydown', onKey);
    const resources = new Set();
    scene.traverse(obj => {
      if (!obj.isMesh) return;
      resources.add(obj.geometry);
      for (const material of [].concat(obj.material)) resources.add(material);
    });
    for (const item of resources) item.dispose();
    key.shadow.dispose();
    environment?.dispose();
    renderer.dispose();
    renderer.forceContextLoss();
    canvas.remove();
  }

  function onKey(event) {
    if (event.altKey || event.ctrlKey || event.metaKey) return;
    const step = Math.PI / 18;
    const offset = camera.position.clone().sub(controls.target);
    const spherical = new THREE.Spherical().setFromVector3(offset);
    switch (event.key) {
      case 'ArrowLeft': spherical.theta -= step; break;
      case 'ArrowRight': spherical.theta += step; break;
      case 'ArrowUp': spherical.phi -= step; break;
      case 'ArrowDown': spherical.phi += step; break;
      default: return;
    }
    event.preventDefault();
    camera.position.copy(controls.target).add(offset.setFromSpherical(spherical.makeSafe()));
    controls.update();
  }

  try {
    const { scene: model } = await new GLTFLoader().loadAsync(modelURL.href);
    scene.add(model);
    const bounds = new THREE.Box3().setFromObject(model);
    const center = bounds.getCenter(new THREE.Vector3());
    const half = bounds.getSize(new THREE.Vector3()).multiplyScalar(.5);
    const corners = [];
    for (const x of [-1, 1]) for (const y of [-1, 1]) for (const z of [-1, 1])
      corners.push(half.clone().multiply(vec(x, y, z)));

    renderer.toneMapping = THREE.ACESFilmicToneMapping;
    renderer.toneMappingExposure = .92;
    renderer.shadowMap.enabled = true;
    renderer.shadowMap.type = THREE.PCFSoftShadowMap;
    renderer.shadowMap.autoUpdate = false;  // Only the camera moves.
    renderer.shadowMap.needsUpdate = true;
    key.position.set(-.08, .18, .11);
    key.castShadow = true;
    key.shadow.mapSize.set(2048, 2048);
    Object.assign(key.shadow.camera, {
      left: -.073, right: .073, top: .073, bottom: -.073, near: .10, far: .34
    });
    key.shadow.camera.updateProjectionMatrix();
    key.shadow.bias = -.00009;
    key.shadow.normalBias = .000018;
    const fill = new THREE.DirectionalLight(0xecf5ff, 1.45);
    fill.position.set(.11, -.14, -.08);
    scene.add(key, fill);
    model.traverse(object => {
      if (object.isMesh) object.castShadow = object.receiveShadow = true;
    });
    const room = new RoomEnvironment();
    const generator = new THREE.PMREMGenerator(renderer);
    try {
      environment = generator.fromScene(room, .04);
    } finally {
      generator.dispose();
      room.dispose();
    }
    scene.environment = environment.texture;
    scene.environmentIntensity = .80;

    controls.rotateSpeed = .72;
    controls.zoomSpeed = .95;
    controls.panSpeed = .85;
    controls.minDistance = .012;
    controls.maxDistance = 1;
    controls.cursor.copy(center);
    controls.maxTargetRadius = .067;
    controls.addEventListener('change', draw);
    controls.addEventListener('start', () => { canvas.style.cursor = 'grabbing'; });
    controls.addEventListener('end', () => { canvas.style.cursor = 'grab'; });
    canvas.addEventListener('keydown', onKey);

    function viewpoint(direction) {
      if (closed) return;
      direction.normalize();
      controls.target.copy(center);
      camera.position.copy(center).addScaledVector(direction, fit(corners, direction, camera.aspect, camera.fov));
      controls.update();
      draw();
    }

    function zoom(factor) {
      if (closed || !Number.isFinite(factor) || factor <= 0) return;
      const delta = camera.position.clone().sub(controls.target);
      camera.position.copy(controls.target).addScaledVector(delta, 1 / factor);
      controls.update();
      draw();
    }

    // Preserve zoom and pan across changes in phone orientation or dialog size.
    function resize() {
      if (closed) return;
      const w = stage.clientWidth, h = stage.clientHeight;
      if (!w || !h) return;
      const dir = camera.position.clone().sub(controls.target).normalize();
      const old = fit(corners, dir, camera.aspect, camera.fov);
      camera.aspect = w / h;
      camera.updateProjectionMatrix();
      renderer.setPixelRatio(Math.min(Math.max(window.devicePixelRatio || 1, 1.35), 2));
      renderer.setSize(w, h, false);
      zoom(old / fit(corners, dir, camera.aspect, camera.fov));
      draw();
    }

    const reset = () => {
      const wide = stage.clientWidth >= 1.15 * stage.clientHeight;
      viewpoint(wide ? vec(-.74, 1.33, -.24) : vec(.38, 1.84, 1));
    };
    const top = () => viewpoint(vec(0, 1, .000001));
    const bottom = () => viewpoint(vec(0, -1, -.000001));
    stage.appendChild(canvas);
    camera.position.set(0, .24, .13);
    resize();
    reset();
    observer = new ResizeObserver(resize);
    observer.observe(stage);
    return { destroy, reset, top, bottom, zoom };
  } catch (error) {
    destroy();
    throw error;
  }
}
