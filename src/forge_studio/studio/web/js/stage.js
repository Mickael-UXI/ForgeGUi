// The stage: shows the GLB copy of the scene that the server renews after every change, plays its
// clips, and lets the user move objects and pose bones by hand. Blender's axes go up along z, those
// of glTF along y; `degrees` and `fromDegrees` go between them.

import * as THREE from "../vendor/three/three.module.js";
import { OrbitControls } from "../vendor/three/OrbitControls.js";
import { GLTFLoader } from "../vendor/three/GLTFLoader.js";
import { RoomEnvironment } from "../vendor/three/RoomEnvironment.js";
import { TransformControls } from "../vendor/three/TransformControls.js";
import { still } from "./sprites.js";
import { ink } from "./themes.js";

const [GROWS_MS, GOES_MS] = [420, 380]; // a new object, and one that has another place
const BUILDS_MS = 520; // until the last one of many new objects begins

const CLAY = { color: 0xd8d6d0, roughness: 0.72, metalness: 0 };

// The dots of the app go on as the floor, in a pool of light that also shows the shadows.
const GRID = {
  transparent: true,
  depthWrite: false,
  vertexShader: `varying vec2 at; void main() { at = position.xy; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `varying vec2 at; uniform float step; uniform float reach; uniform vec2 centre; uniform vec3 ink; uniform vec3 air;
    float dots(float size, float radius) { vec2 p = at / size; vec2 w = max(fwidth(p), vec2(1e-6));
      float far = max(w.x, w.y); float d = length((fract(p - 0.5) - 0.5) / w);
      return (1.0 - smoothstep(radius - 0.6, radius + 0.6, d)) * (1.0 - smoothstep(0.12, 0.3, far)); }
    void main() { float away = length(at - centre) / reach; float fade = 1.0 - smoothstep(0.2, 1.0, away);
      float pool = 0.105 * exp(-away * away * 9.0);
      float d = max(dots(step, 1.0) * 0.26, dots(step * 5.0, 1.7) * 0.6) * fade;
      gl_FragColor = vec4(mix(air, ink, d), pool + d * 0.8); }`,
};

export class StageView {
  /** `on.pick(name | null)`: an object is clicked. `on.move()`: the view changed. `on.time(seconds)`:
   *  the clip went on. `on.moved(name, place)` and `on.posed(bone, pose)`: a handle was let go. */
  constructor(canvas, on) {
    this.canvas = canvas;
    this.on = on;
    this.names = new Set();
    this.selected = null;
    this.wire = false;
    this.version = 0;
    this.travels = []; // objects on the way from what they were to what they are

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
    this.controls.enableDamping = !still();
    this.controls.autoRotateSpeed = 1.6;
    this.controls.maxPolarAngle = Math.PI * 0.62;
    this.controls.target.set(0, 0.5, 0);

    this.key = new THREE.DirectionalLight(0xffffff, 2.1);
    this.key.castShadow = true;
    this.key.shadow.mapSize.set(1024, 1024);
    this.key.shadow.radius = 14;
    this.key.shadow.blurSamples = 20;
    this.key.shadow.bias = -0.0002;
    this.floor = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShadowMaterial({ opacity: 0.62, depthWrite: false }));
    this.floor.renderOrder = 2; // after the grid
    this.floor.rotation.x = -Math.PI / 2;
    this.floor.receiveShadow = true;
    this.grid = new THREE.Mesh(new THREE.PlaneGeometry(1, 1), new THREE.ShaderMaterial({
      ...GRID, uniforms: { step: { value: 1 }, reach: { value: 10 }, centre: { value: new THREE.Vector2() }, ink: { value: new THREE.Color() }, air: { value: new THREE.Color() } },
    }));
    this.grid.rotation.x = -Math.PI / 2;
    this.marks = new THREE.LineSegments(new THREE.BufferGeometry(), new THREE.LineBasicMaterial({ color: ink("chalk") }));
    this.marks.visible = false;
    this.scene.add(this.key, this.key.target, this.floor, this.grid, this.marks);
    this.model = null;
    this.wear();
    this.themed = () => { this.wear(); this.controls.enableDamping = !still(); this.resize(); this.draw(); };
    addEventListener("theme", this.themed);
    this.setFloor(new THREE.Box3(new THREE.Vector3(-1, 0, -1), new THREE.Vector3(1, 1, 1)));

    this.controls.addEventListener("change", () => this.draw());
    this.handles = new TransformControls(this.camera, canvas);
    this.handles.setSize(0.8);
    this.handles.addEventListener("change", () => this.draw());
    this.handles.addEventListener("dragging-changed", ({ value }) => { this.travel(Infinity); this.controls.enabled = !value; this.dragged = true; });
    this.handles.addEventListener("mouseUp", () => this.letGo());
    this.scene.add(this.handles.getHelper());
    this.clock = null; // {action, clip, playing}
    this.sized = new ResizeObserver(() => this.resize());
    this.sized.observe(canvas.parentElement);
    this.watchClicks();
    this.resize();
  }

  /** For a view that is shown for a moment only. */
  close() {
    this.version++; // a model on its way is thrown away
    this.pending ||= -1;
    if (this.pending > 0) cancelAnimationFrame(this.pending);
    removeEventListener("theme", this.themed);
    this.sized.disconnect();
    this.controls.dispose();
    this.handles.dispose();
    if (this.model) free(this.model);
    this.renderer.dispose();
    this.renderer.forceContextLoss(); // a browser has only a few of them
  }

  /** So that the biggest of their models fits: the views show the same place. */
  static together(views) {
    const all = views.reduce((box, { bounds }) => (bounds ? box.union(bounds) : box), new THREE.Box3());
    if (all.isEmpty()) return;
    for (const view of views) {
      view.bounds = all.clone();
      view.frame();
    }
  }

  standLike({ camera, controls }) {
    if (this.camera.position.equals(camera.position) && this.controls.target.equals(controls.target)) return;
    this.flight = null;
    this.camera.position.copy(camera.position);
    this.controls.target.copy(controls.target);
    this.controls.update();
    this.draw();
  }

  // --- drawing: only when something changed ---

  draw() {
    if (this.pending) return;
    this.pending = requestAnimationFrame((now) => {
      this.pending = 0;
      if (this.flight) this.fly(now);
      const moving = this.controls.update();
      const playing = this.advance(now);
      const travelling = this.travel(now);
      this.renderer.render(this.scene, this.camera);
      this.on.move();
      if (moving || playing || travelling || this.flight || this.controls.autoRotate) this.draw();
    });
  }

  resize() {
    const { clientWidth: w, clientHeight: hgt } = this.canvas.parentElement;
    if (!w || !hgt) return;
    const lean = document.documentElement.hasAttribute("data-lean");
    this.renderer.setPixelRatio(lean ? Math.min(devicePixelRatio, 1) : Math.min(devicePixelRatio, 2));
    this.key.castShadow = !lean;
    this.renderer.setSize(w, hgt, false);
    this.camera.aspect = w / hgt;
    this.camera.updateProjectionMatrix();
    this.draw();
  }

  // --- the model ---

  async show({ version, has_model: hasModel, objects, project, rigs, clips, bounds, from = "/api/stage.glb" }) {
    const names = new Set([...objects.map((o) => o.name), ...rigs.flatMap((r) => r.meshes)]);
    const turn = ++this.version;
    let model = null;
    let moves = [];
    if (hasModel) {
      const gltf = await new GLTFLoader().loadAsync(`${from}?v=${version}`);
      if (turn !== this.version) return free(gltf.scene); // a newer one is on its way
      model = gltf.scene;
      moves = gltf.animations;
      this.dress(model);
    }
    this.handles.detach();
    this.halt();
    this.moves = moves;
    const were = this.stood ? this.places() : null;
    this.stood = true;
    Object.assign(this, { names, rigs, clips });
    if (this.model) {
      this.mixer.uncacheRoot(this.model);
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
      this.mixer = new THREE.AnimationMixer(model);
      model.updateMatrixWorld(true);
      this.rest = new Map(); // bone -> its rest pose here and in the world
      model.traverse((part) => {
        if (part.isBone) this.rest.set(part, { place: part.position.clone(), turn: part.quaternion.clone(), scale: part.scale.clone(), world: part.getWorldQuaternion(new THREE.Quaternion()) });
      });
      // Blender knows what the scene is about: the sea around an island is not. Its z goes up.
      this.bounds = bounds
        ? new THREE.Box3().setFromPoints([bounds.min, bounds.max].map(([x, y, z]) => new THREE.Vector3(x, z, -y)))
        : new THREE.Box3().setFromObject(model);
      this.setFloor(this.bounds);
      const grew = before && size(this.bounds) / size(before);
      if (other || !before || grew > 1.4 || grew < 0.5) this.frame();
    }
    const chosen = this.selected && this.names.has(this.selected) ? this.selected : null;
    this.select(chosen);
    this.travels = [];
    if (were && model && !still() && !document.hidden) this.setOut(were);
    this.draw();
    return undefined;
  }

  // --- what an agent changed can be seen: new things grow, moved ones go to their new place ---

  /** Where everything stands at this moment, in the way it is shown. */
  places() {
    const all = new Map();
    this.model?.traverse((part) => {
      const name = nameOf(part);
      if (this.names.has(name) && !all.has(name)) all.set(name, { place: part.position.clone(), turn: part.quaternion.clone(), scale: part.scale.clone() });
    });
    return all;
  }

  setOut(were) {
    const now = performance.now();
    const parts = new Map();
    this.model.traverse((part) => { if (this.names.has(nameOf(part)) && !part.isBone && !parts.has(nameOf(part))) parts.set(nameOf(part), part); });
    const fresh = new Set([...parts].filter(([name]) => !were.has(name)).map(([, part]) => part));
    const inside = (part) => { for (let up = part.parent; up; up = up.parent) if (fresh.has(up)) return true; return false; };
    let number = 0;
    for (const [name, part] of parts) {
      const to = { place: part.position.clone(), turn: part.quaternion.clone(), scale: part.scale.clone() };
      const was = were.get(name);
      if (was) {
        const same = was.place.distanceTo(to.place) < 1e-4 && was.scale.distanceTo(to.scale) < 1e-4 && was.turn.angleTo(to.turn) < 1e-3;
        if (!same) this.travels.push({ part, from: was, to, start: now, ms: GOES_MS, eased: (t) => 1 - (1 - t) ** 3 });
      } else if (!inside(part)) { // its parts come with it
        const wait = Math.min(number++ * 40, (number / fresh.size) * BUILDS_MS);
        this.travels.push({ part, from: { ...to, scale: to.scale.clone().multiplyScalar(0.01) }, to, start: now + wait, ms: GROWS_MS, eased: (t) => 1 + 2.5 * (t - 1) ** 3 + 1.5 * (t - 1) ** 2 });
      }
    }
    this.travel(now);
  }

  /** One step of the way. Infinity: all are where they belong. */
  travel(now) {
    if (!this.travels.length) return false;
    this.travels = this.travels.filter(({ part, from, to, start, ms, eased }) => {
      const t = Math.min(Math.max((now - start) / ms, 0), 1);
      const e = eased(t);
      part.position.lerpVectors(from.place, to.place, t === 1 ? 1 : e);
      part.quaternion.slerpQuaternions(from.turn, to.turn, t === 1 ? 1 : Math.min(e, 1));
      part.scale.lerpVectors(from.scale, to.scale, t === 1 ? 1 : e);
      return t < 1;
    });
    return this.travels.length > 0;
  }

  /** Lines and dots in the colours of the theme. */
  wear() {
    const { ink: dots, air } = this.grid.material.uniforms;
    // The shader writes to the screen as it is, so its colours stay as the style sheet has them.
    dots.value.setStyle(ink("chalk"), THREE.LinearSRGBColorSpace);
    air.value.setStyle(ink("ash"), THREE.LinearSRGBColorSpace);
    this.marks.material.color.set(ink("chalk"));
    this.model?.traverse((part) => part.userData.wire && part.material.color.set(ink("chalk")));
  }

  dress(model) {
    const clay = new THREE.MeshStandardMaterial(CLAY);
    const lines = new THREE.LineBasicMaterial({ color: ink("chalk"), transparent: true, opacity: 0.38 });
    const meshes = [];
    model.traverse((part) => part.isMesh && meshes.push(part));
    for (const mesh of meshes) {
      mesh.castShadow = mesh.receiveShadow = true;
      const m = mesh.material;
      if (!m.name && m.metalness === 1 && m.roughness === 1 && !m.map) mesh.material = clay; // glTF's default
      let wire = new THREE.LineSegments(undefined, lines);
      if (mesh.isSkinnedMesh) { // lines that bend with the skeleton
        mesh.frustumCulled = false;
        wire = new THREE.SkinnedMesh(mesh.geometry, new THREE.MeshBasicMaterial({ color: ink("chalk"), transparent: true, opacity: 0.3, wireframe: true }));
        wire.bind(mesh.skeleton, mesh.bindMatrix);
        wire.frustumCulled = false;
      }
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
      if (on && part.isLineSegments && !part.geometry.attributes.position) part.geometry = new THREE.WireframeGeometry(part.parent.geometry);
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
    const { step, reach: far, centre: middle } = this.grid.material.uniforms;
    const ten = 10 ** Math.floor(Math.log10(reach * 0.4));
    step.value = reach * 0.4 > ten * 5 ? ten * 2 : reach * 0.4 > ten * 2 ? ten : ten * 0.5;
    far.value = reach * 5 + centre.length();
    middle.value.set(centre.x, -centre.z);
    this.key.position.copy(centre).add(new THREE.Vector3(-0.7, 2.3, 0.8).multiplyScalar(reach * 1.4));
    this.key.target.position.copy(centre);
    const shadow = this.key.shadow.camera;
    Object.assign(shadow, { left: -reach, right: reach, top: reach, bottom: -reach, near: reach * 0.1, far: reach * 6 });
    shadow.updateProjectionMatrix();
  }

  // --- the camera ---

  frame(name = null, direction = null) {
    if (name) this.travel(Infinity);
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
    const t = still() ? 1 : Math.min((now - start) / 450, 1);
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
    this.canvas.addEventListener("pointerdown", (e) => { down = this.handles.dragging ? null : [e.clientX, e.clientY]; this.flight = null; });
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
    const hit = ray.intersectObject(this.model, true).find((found) => found.object.isMesh && !found.object.userData.wire);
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
    this.grip();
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

  // --- moving things by hand ---

  /** `how`: null, translate, rotate or scale. With a bone the handles turn that bone. */
  hold(how, bone = null) {
    this.how = how;
    this.bone = bone;
    this.grip();
    this.draw();
  }

  /** The skeleton when a character is chosen: moving only its skin would tear it. */
  ownerOf(name) {
    return this.rigs?.find((r) => r.meshes.includes(name))?.name ?? name;
  }

  grip() {
    const part = this.how && (this.bone ? this.find(this.bone) : this.selected && this.find(this.ownerOf(this.selected)));
    this.marks.visible = this.marks.visible && !part;
    if (!part) return void this.handles.detach();
    this.handles.setMode(this.bone && this.how === "scale" ? "rotate" : this.how);
    this.handles.setSpace(this.how === "translate" ? "world" : "local");
    this.handles.attach(part);
  }

  letGo() {
    const part = this.handles.object;
    if (!part) return;
    if (this.bone) this.on.posed(this.bone, this.poseOf(part));
    else this.on.moved(this.ownerOf(this.selected), this.placeOf(this.ownerOf(this.selected)));
  }

  /** Where an object is, in Blender's axes. */
  placeOf(name) {
    const place = new THREE.Vector3();
    const turn = new THREE.Quaternion();
    const scale = new THREE.Vector3();
    this.find(name).matrixWorld.decompose(place, turn, scale);
    return { location: [place.x, -place.z, place.y], rotation_deg: degrees(turn), scale: [scale.x, scale.z, scale.y] };
  }

  /** How far a bone is from its rest pose, along the axes of Blender's world. */
  poseOf(bone) {
    const { place, turn, world } = this.rest.get(bone);
    const basis = turn.clone().invert().multiply(bone.quaternion);
    const inWorld = world.clone().multiply(basis).multiply(world.clone().invert());
    const parent = world.clone().multiply(turn.clone().invert());
    const move = bone.position.clone().sub(place).applyQuaternion(parent);
    return { rotation_deg: degrees(inWorld), location: [move.x, -move.z, move.y] };
  }

  // --- clips ---

  /** Show a clip of the scene. */
  load(name) {
    const found = this.moves?.find((m) => m.name === name) ?? this.moves?.[this.clips.findIndex((c) => c.name === name)];
    return this.use(found);
  }

  use(clip) {
    this.halt();
    this.travel(Infinity);
    if (!clip || !this.model) return 0;
    const action = this.mixer.clipAction(clip);
    action.setLoop(THREE.LoopRepeat).play();
    this.clock = { action, clip, playing: false };
    this.seek(0);
    return clip.duration;
  }

  /** Show keyframes that are not saved yet, in the form of forge_set_keyframes. */
  preview(target, keys, way) {
    const tracks = [];
    const smooth = { smooth: THREE.InterpolateSmooth, linear: THREE.InterpolateLinear, steps: THREE.InterpolateDiscrete }[way];
    for (const bone of new Set(keys.map((k) => k.bone ?? null))) {
      const part = this.find(bone ?? this.ownerOf(target));
      if (!part) continue;
      const own = keys.filter((k) => (k.bone ?? null) === bone).sort((a, b) => a.time - b.time);
      const track = (field, Kind, property, read) => {
        const with_ = own.filter((k) => k[field]);
        if (with_.length) tracks.push(new Kind(`${part.uuid}.${property}`, with_.map((k) => k.time), with_.flatMap((k) => read(k[field]).toArray()), way === "smooth" && property === "quaternion" ? THREE.InterpolateLinear : smooth));
      };
      const rest = bone && this.rest.get(part);
      track("location", THREE.VectorKeyframeTrack, "position", ([x, y, z]) => {
        const move = new THREE.Vector3(x, z, -y);
        return rest ? rest.place.clone().add(move.applyQuaternion(rest.turn.clone().multiply(rest.world.clone().invert()))) : move;
      });
      track("rotation_deg", THREE.QuaternionKeyframeTrack, "quaternion", (angles) => {
        const turn = fromDegrees(angles);
        return rest ? rest.turn.clone().multiply(rest.world.clone().invert()).multiply(turn).multiply(rest.world) : turn;
      });
      track("scale", THREE.VectorKeyframeTrack, "scale", ([x, y, z]) => (rest ? new THREE.Vector3(x, y, z).multiply(rest.scale) : new THREE.Vector3(x, z, y)));
    }
    if (tracks.length) this.use(new THREE.AnimationClip("preview", Math.max(...keys.map((k) => k.time), 0.01), tracks));
    else this.halt();
  }

  play(on) {
    if (!this.clock) return;
    this.clock.playing = on;
    this.last = performance.now();
    this.draw();
  }

  seek(time) {
    if (!this.clock) return;
    this.clock.action.time = Math.min(Math.max(time, 0), this.clock.clip.duration - 1e-4);
    this.mixer.update(0);
    this.draw();
  }

  halt() {
    this.mixer?.stopAllAction();
    this.clock = null;
    this.draw();
  }

  advance(now) {
    if (!this.clock?.playing) return false;
    this.mixer.update(Math.min((now - this.last) / 1000, 0.1));
    this.last = now;
    this.on.time(this.clock.action.time);
    return true;
  }

  /** Where the joints of a skeleton are, in pixels. */
  joints(rig) {
    const { clientWidth: w, clientHeight: hgt } = this.canvas.parentElement;
    return (this.rigs?.find((r) => r.name === rig)?.bones ?? []).map((name) => {
      const part = this.find(name);
      if (!part) return null;
      const p = part.getWorldPosition(new THREE.Vector3()).project(this.camera);
      return { name, x: ((p.x + 1) / 2) * w, y: ((1 - p.y) / 2) * hgt };
    }).filter(Boolean);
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

const degrees = (turn) => { // Blender turns around x first: that is ZYX here
  const e = new THREE.Euler().setFromQuaternion(new THREE.Quaternion(turn.x, -turn.z, turn.y, turn.w), "ZYX");
  return [e.x, e.y, e.z].map(THREE.MathUtils.radToDeg);
};
const fromDegrees = ([x, y, z]) => {
  const q = new THREE.Quaternion().setFromEuler(new THREE.Euler(...[x, y, z].map(THREE.MathUtils.degToRad), "ZYX"));
  return new THREE.Quaternion(q.x, q.z, -q.y, q.w);
};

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
