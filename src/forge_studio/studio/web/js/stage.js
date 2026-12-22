// The lit stage: shows the GLB copy of the scene that the server renews after every change.

import * as THREE from "../vendor/three/three.module.js";
import { OrbitControls } from "../vendor/three/OrbitControls.js";
import { GLTFLoader } from "../vendor/three/GLTFLoader.js";
import { RoomEnvironment } from "../vendor/three/RoomEnvironment.js";

const CLAY = { color: 0xd8d6d0, roughness: 0.72, metalness: 0 };
const INK = 0x1f2427;
const CALM = matchMedia("(prefers-reduced-motion: reduce)");

const GRID = {
  transparent: true,
  depthWrite: false,
  vertexShader: `varying vec2 at; void main() { at = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `varying vec2 at; uniform float step; uniform float reach;
    float line(float size, float width) { vec2 p = at / size; vec2 g = abs(fract(p - 0.5) - 0.5) / fwidth(p); return 1.0 - min(min(g.x, g.y) / width, 1.0); }
    void main() { float fade = 1.0 - smoothstep(reach * 0.25, reach, length(at));
      float a = max(line(step, 1.0) * 0.13, line(step * 10.0, 1.4) * 0.3) * fade;
      gl_FragColor = vec4(0.12, 0.14, 0.15, a); }`,
};

export class StageView {
  /** `on.pick(name | null)` when an object is clicked; `on.move()` after the view changed. */
  constructor(canvas, on) {
    this.canvas = canvas;
    this.on = on;
    this.names = new Set();
    this.selected = null;
    this.wire = false;
    this.version = 0;

    this.renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
    this.renderer.toneMapping = THREE.NeutralToneMapping;
    this.renderer.toneMappingExposure = 0.95;
    this.renderer.shadowMap.enabled = true;
    this.renderer.shadowMap.type = THREE.VSMShadowMap; // soft edges, like a large studio lamp
    this.scene = new THREE.Scene();
    const pmrem = new THREE.PMREMGenerator(this.renderer);
    this.scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
    this.scene.environmentIntensity = 0.75;
    pmrem.dispose();

    this.camera = new THREE.PerspectiveCamera(32, 1, 0.01, 1000);
    this.camera.position.set(5, 3.4, 6.5);
    this.controls = new OrbitControls(this.camera, canvas);
    this.controls.enableDamping = !CALM.matches;
    this.controls.autoRotateSpeed = 1.6;
    this.controls.maxPolarAngle = Math.PI * 0.62;
    this.controls.target.set(0, 0.5, 0);

    this.key = new THREE.DirectionalLight(0xffffff, 2.1);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(1024, 1024);
    this.key.shadow.radius = 14;
    this.key.shadow.blurSamples = 20;
    this.key.shadow.bias = -0.0002;
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.22, depthWrite: false }));
    this.floor.renderOrder = 2; // after the grid
    this.floor.rotation.x = -Math.PI / 2;
    this.floor.receiveShadow = true;
    this.grid = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      ...GRID, uniforms: { step: { value: 1 }, reach: { value: 10 } },
    }));
    this.grid.rotation.x = -Math.PI / 2;
    this.marks = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: INK }));
    this.marks.visible = false;
    this.scene.add(this.key, this.key.target, this.floor, this.grid, this.marks);
    this.model = null;
    this.setFloor(new THREE.Box3(new THREE.Vector3(-1, 0, -1), new THREE.Vector3(1, 1, 1)));

    this.controls.addEventListener("change", () => this.draw());
    new ResizeObserver(() => this.resize()).observe(canvas.parentElement);
    this.watchClicks();
    this.resize();
  }

  // --- drawing: only when something changed ---

  draw() {
    if (this.pending) return;
    this.pending = requestAnimationFrame((now) => {
      this.pending = 0;
      if (this.flight) this.fly(now);
      const moving = this.controls.update();
      this.renderer.render(this.scene, this.camera);
      this.on.move();
      if (moving || this.flight || this.controls.autoRotate) this.draw();
    });
  }

  resize() {
    const { clientWidth: w, clientHeight: hgt } = this.canvas.parentElement;
    if (!w || !hgt) return;
    this.renderer.setPixelRatio(Math.min(devicePixelRatio, 2));
    this.renderer.setSize(w, hgt, false);
    this.camera.aspect = w / hgt;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  // --- the model ---

  async show({ version, has_model: hasModel, objects, project }) {
    this.names = new Set(objects.map((o) => o.name));
    const turn = ++this.version;
    let model = null;
    if (hasModel) {
      const gltf = await new GLTFLoader().loadAsync(`/api/stage.glb?v=${version}`);
      if (turn !== this.version) return free(gltf.scene); // a newer one is on its way
      model = gltf.scene;
      this.dress(model);
    }
    if (this.model) {
      this.scene.remove(this.model);
      free(this.model);
    }
    const before = this.bounds;
    const other = this.project !== project?.slug;
    this.project = project?.slug;
    this.model = model;
    this.bounds = null;
    if (model) {
      this.scene.add(model);
      this.bounds = new THREE.Box3().setFromObject(model);
      this.setFloor(this.bounds);
      const grew = before && size(this.bounds) / size(before);
      if (other || !before || grew > 1.4 || grew < 0.5) this.frame();
    }
    this.select(this.selected && this.names.has(this.selected) ? this.selected : null);
    this.draw();
  }

  dress(model) {
    const clay = new THREE.MeshStandardMaterial(CLAY);
    const lines = new THREE.LineBasicMaterial({ color: INK, transparent: true, opacity: 0.5 });
    const meshes = [];
    model.traverse((part) => part.isMesh && meshes.push(part));
    for (const mesh of meshes) {
      mesh.castShadow = mesh.receiveShadow = true;
      const m = mesh.material;
      if (!m.name && m.metalness === 1 && m.roughness === 1 && !m.map) mesh.material = clay; // glTF's default
      const wire = new THREE.LineSegments(undefined, lines);
      wire.userData.wire = true;
      wire.visible = false;
      mesh.add(wire);
    }
    this.setWire(this.wire, model);
  }

  setWire(on, model = this.model) {
    this.wire = on;
    model?.traverse((part) => {
      if (!part.userData.wire) return;
      if (on && !part.geometry.attributes.position) part.geometry = new THREE.WireframeGeometry(part.parent.geometry);
      part.visible = on;
    });
    this.draw();
  }

  setFloor(box) {
    const reach = Math.max(size(box), 0.05);
    const centre = box.getCenter(new THREE.Vector3());
    const level = box.min.y < -0.001 ? box.min.y : 0;
    this.floor.position.set(centre.x, level - reach * 0.0005, centre.z);
    this.floor.scale.setScalar(reach * 12);
    this.grid.position.set(0, level - reach * 0.001, 0);
    this.grid.geometry.dispose();
    const wide = reach * 14 + centre.length() * 2;
    this.grid.geometry = new THREE.PlaneGeometry(wide, wide);
    this.grid.material.uniforms.step.value = 10 ** Math.floor(Math.log10(reach * 0.8));
    this.grid.material.uniforms.reach.value = reach * 5 + centre.length();
    this.key.position.copy(centre).add(new THREE.Vector3(-0.7, 2.3, 0.8).multiplyScalar(reach * 1.4));
    this.key.target.position.copy(centre);
    const shadow = this.key.shadow.camera;
    Object.assign(shadow, { left: -reach, right: reach, top: reach, bottom: -reach, near: reach * 0.1, far: reach * 6 });
    shadow.updateProjectionMatrix();
  }

  // --- the camera ---

  frame(name = null, direction = null) {
    const part = name && this.find(name);
    const box = part ? new THREE.Box3().setFromObject(part) : this.bounds;
    if (!box || box.isEmpty()) return;
    const ball = box.getBoundingSphere(new THREE.Sphere());
    const half = THREE.MathUtils.degToRad(this.camera.fov / 2);
    const narrow = Math.min(half, Math.atan(Math.tan(half) * this.camera.aspect));
    const distance = Math.max(ball.radius, 0.005) / Math.sin(narrow) * 1.12;
    const way = direction ?? this.camera.position.clone().sub(this.controls.target).normalize();
    this.camera.near = distance / 200;
    this.camera.far = distance * 60;
    this.camera.updateProjectionMatrix();
    this.flight = {
      start: performance.now(),
      from: [this.camera.position.clone(), this.controls.target.clone()],
      to: [ball.center.clone().addScaledVector(way, distance), ball.center.clone()],
    };
    this.draw();
  }

  fly(now) {
    const { start, from, to } = this.flight;
    const t = CALM.matches ? 1 : Math.min((now - start) / 450, 1);
    const eased = 1 - (1 - t) ** 3;
    this.camera.position.lerpVectors(from[0], to[0], eased);
    this.controls.target.lerpVectors(from[1], to[1], eased);
    if (t === 1) this.flight = null;
  }

  turn(on) {
    this.controls.autoRotate = on;
    this.draw();
  }

  // --- picking ---

  watchClicks() {
    let down = null;
    this.canvas.addEventListener("pointerdown", (e) => { down = [e.clientX, e.clientY]; this.flight = null; });
    this.canvas.addEventListener("pointerup", (e) => {
      if (down && Math.hypot(e.clientX - down[0], e.clientY - down[1]) < 5) this.on.pick(this.at(e));
      down = null;
    });
  }

  at(event) {
    if (!this.model) return null;
    const box = this.canvas.getBoundingClientRect();
    const point = new THREE.Vector2(
      ((event.clientX - box.left) / box.width) * 2 - 1, 1 - ((event.clientY - box.top) / box.height) * 2);
    const ray = new THREE.Raycaster();
    ray.setFromCamera(point, this.camera);
    const hit = ray.intersectObject(this.model, true).find((found) => found.object.isMesh);
    for (let part = hit?.object; part; part = part.parent) {
      if (this.names.has(nameOf(part))) return nameOf(part);
    }
    return null;
  }

  find(name) {
    let found = null;
    this.model?.traverse((part) => { if (!found && nameOf(part) === name) found = part; });
    return found;
  }

  select(name) {
    this.selected = name;
    const part = name && this.find(name);
    this.marks.visible = Boolean(part);
    this.top = null;
    if (part) {
      const box = new THREE.Box3().setFromObject(part);
      box.expandByScalar(size(box) * 0.025);
      this.marks.geometry.dispose();
      this.marks.geometry = corners(box);
      this.top = new THREE.Vector3((box.min.x + box.max.x) / 2, box.max.y, (box.min.z + box.max.z) / 2);
    }
    this.draw();
  }

  /** Where the name of the selected object goes, in pixels; null when it is out of view. */
  anchor() {
    if (!this.top) return null;
    const p = this.top.clone().project(this.camera);
    if (p.z > 1 || Math.abs(p.x) > 1 || Math.abs(p.y) > 1.1) return null;
    const { clientWidth: w, clientHeight: hgt } = this.canvas.parentElement;
    return [((p.x + 1) / 2) * w, ((1 - p.y) / 2) * hgt];
  }
}

export const WAYS = {
  corner: new THREE.Vector3(0.6, 0.42, 0.78).normalize(),
  front: new THREE.Vector3(0, 0.0001, 1),
  side: new THREE.Vector3(1, 0.0001, 0),
  top: new THREE.Vector3(0, 1, 0.0001),
};

const nameOf = (part) => part.userData.name ?? part.name;
const size = (box) => box.getSize(new THREE.Vector3()).length();

function corners(box) {
  const { min, max } = box;
  const arm = Math.min(...box.getSize(new THREE.Vector3()).toArray().map((v) => v || Infinity), size(box) * 0.3) * 0.28;
  const points = [];
  for (const x of [min.x, max.x]) for (const y of [min.y, max.y]) for (const z of [min.z, max.z]) {
    const into = [x === min.x ? arm : -arm, y === min.y ? arm : -arm, z === min.z ? arm : -arm];
    points.push(x, y, z, x + into[0], y, z, x, y, z, x, y + into[1], z, x, y, z, x, y, z + into[2]);
  }
  return new THREE.BufferGeometry().setAttribute("position", new THREE.Float32BufferAttribute(points, 3));
}

function free(model) {
  model.traverse((part) => {
    part.geometry?.dispose();
    for (const material of [part.material ?? []].flat()) {
      for (const value of Object.values(material)) if (value?.isTexture) { value.source.data?.close?.(); value.dispose(); }
      material.dispose();
    }
  });
}
