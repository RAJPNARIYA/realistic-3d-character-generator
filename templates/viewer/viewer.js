import * as THREE from 'three';
import {OrbitControls} from 'three/addons/controls/OrbitControls.js';
import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';
import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';
import {RoundedBoxGeometry} from 'three/addons/geometries/RoundedBoxGeometry.js';
import {clone as cloneRig} from 'three/addons/utils/SkeletonUtils.js';

const $ = id => document.getElementById(id), stage = $('stage'), V3 = THREE.Vector3, Q = THREE.Quaternion;
const TEST = location.hash === '#manual';           // stepped by hand in automated checks
const UP = new V3(0, 1, 0);
const MAN = await (await fetch('manifest.json')).json();

// id -> clip. once: always plays one time. yaw: degrees turned at the end. speed: ground speed in m/s. state 'sit': seated.
const CLIPS = {}; for (const c of MAN.clips) CLIPS[c.id] = {...c, once: c.yaw || c.then || c.from ? 1 : 0, hidden: c.helper};
const hasSit = !!CLIPS.sit, KEYVIEW = {Emotion: 'Upper', Conversation: 'Upper', Dialogue: 'Upper'}, FACEVIEW = ['happy', 'blinking', 'lip_sync'], SIDEVIEW = ['run', 'jump', 'bend', 'pick_up'];
const SEQ = MAN.clips.filter(c => !c.helper).map(c => [c.id, Math.min(c.loop ? 4 : c.duration + (c.then ? 1.5 : .2), 7), FACEVIEW.includes(c.id) ? 'Face' : SIDEVIEW.includes(c.id) ? 'Side' : KEYVIEW[c.category] || 'Full body']);

// ---------- renderer, light, ground
const renderer = new THREE.WebGLRenderer({antialias: true, powerPreference: 'high-performance', preserveDrawingBuffer: TEST});
let ratio = Math.min(devicePixelRatio || 1, 2);
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.05;
renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.domElement.tabIndex = 0; renderer.domElement.setAttribute('aria-label', MAN.name + ', drag to rotate, scroll to zoom');
stage.prepend(renderer.domElement);
const scene = new THREE.Scene(), pm = new THREE.PMREMGenerator(renderer);
scene.environment = pm.fromScene(new RoomEnvironment(), .04).texture; scene.environmentIntensity = .55; pm.dispose();
scene.background = (() => { const c = document.createElement('canvas'); c.width = c.height = 512; const x = c.getContext('2d'), g = x.createRadialGradient(256, 195, 0, 256, 195, 400); g.addColorStop(0, '#c9c1b8'); g.addColorStop(.5, '#aba299'); g.addColorStop(1, '#827971'); x.fillStyle = g; x.fillRect(0, 0, 512, 512); const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; return t; })();
const key = new THREE.DirectionalLight(0xfff0de, 2.5); key.position.set(1.7, 3.3, 2.7); key.target.position.set(0, .9, 0); key.castShadow = true;
key.shadow.mapSize.set(2048, 2048); Object.assign(key.shadow.camera, {left: -1.5, right: 1.5, top: 1.7, bottom: -1.5, near: .5, far: 9}); key.shadow.normalBias = .012; key.shadow.bias = -.0002; key.shadow.radius = 5;
const rim = new THREE.DirectionalLight(0xdbe8ff, 1.1); rim.position.set(-2.4, 2.6, -2.8);
const fill = new THREE.DirectionalLight(0xffffff, .45); fill.position.set(-2.5, 1.5, 2.5);
const lamps = new THREE.Group(); lamps.add(key, key.target, rim, rim.target, fill, fill.target); scene.add(lamps); // the light rig follows the way he faces
const ground = new THREE.Mesh(new THREE.CircleGeometry(6, 64).rotateX(-Math.PI / 2), new THREE.ShadowMaterial({opacity: .34, color: 0x1a120c})); ground.receiveShadow = true;
const grid = new THREE.Mesh(new THREE.CircleGeometry(4.5, 64).rotateX(-Math.PI / 2), new THREE.ShaderMaterial({transparent: true, depthWrite: false, uniforms: {o: {value: new THREE.Vector2()}},
  vertexShader: 'varying vec2 p;void main(){p=position.xz;gl_Position=projectionMatrix*modelViewMatrix*vec4(position,1.);}',
  fragmentShader: 'varying vec2 p;uniform vec2 o;void main(){vec2 q=(p+o)*2.;vec2 g=abs(fract(q-.5)-.5)/fwidth(q);float l=1.-min(min(g.x,g.y),1.);gl_FragColor=vec4(.12,.09,.07,l*.20*smoothstep(4.2,.6,length(p)));}'}));
grid.position.y = -.002; scene.add(grid, ground);
const blobTex = (() => { const c = document.createElement('canvas'); c.width = c.height = 64; const x = c.getContext('2d'), g = x.createRadialGradient(32, 32, 0, 32, 32, 32); g.addColorStop(0, 'rgba(20,12,8,.62)'); g.addColorStop(1, 'rgba(20,12,8,0)'); x.fillStyle = g; x.fillRect(0, 0, 64, 64); return new THREE.CanvasTexture(c); })();
const blobs = [0, 1].map(() => { const m = new THREE.Mesh(new THREE.PlaneGeometry(.24, .42).rotateX(-Math.PI / 2), new THREE.MeshBasicMaterial({map: blobTex, transparent: true, depthWrite: false})); m.position.y = .002; scene.add(m); return m; });

const camera = new THREE.PerspectiveCamera(26, 1, .05, 60), orbit = new OrbitControls(camera, renderer.domElement);
Object.assign(orbit, {enableDamping: true, dampingFactor: .08, minDistance: .55, maxDistance: 9, maxPolarAngle: 1.62, enablePan: true, autoRotateSpeed: 2.2});

// ---------- character state
const hero = new THREE.Group(); scene.add(hero);
let pairs = [], headA, headB, mixer, actions = {}, B = {}, glbData = null, ready = false;
let cur = 'idle', t = 0, speed = 1, playing = true, loop = true, sitting = false, queued = null, testing = null;
const snap = {pose: null, face: null, a: 1, dur: .3}, REST = new Q(-.5, -.5, -.5, .5), REST_I = REST.clone().invert();
const seat = new THREE.Mesh(new RoundedBoxGeometry(.472, .467, .43, 5, .03), new THREE.MeshStandardMaterial({color: 0x8d8378, roughness: .85, transparent: true, opacity: 0})); seat.scale.setScalar(MAN.scale); seat.position.set(0, .2335 * MAN.scale, -.487 * MAN.scale); seat.castShadow = seat.receiveShadow = true; seat.visible = false; hero.add(seat);
let faceSet = null, faceGoal = false, faceW = 0, blinkIx = [], speech = []; let ground_v = 0, breath = 0, eyeT = 0, eye = [0, 0], eyeGoal = [0, 0];
const clipOf = n => n, durOf = n => actions[clipOf(n)].getClip().duration;

// Every change of clip starts from the pose on screen, so any move can follow any other without a pop.
function transition(name, dur = .3) {
  const h = heading(); // a finished or interrupted turn becomes the character's real facing direction
  const done = CLIPS[cur].yaw && t >= durOf(cur) - .02, yaw = CLIPS[cur].yaw ? (done ? THREE.MathUtils.degToRad(CLIPS[cur].yaw) : h) : 0;
  snap.pose = pairs.map(([, v]) => [v.position.clone(), v.quaternion.clone()]); snap.face = headB.morphTargetInfluences.slice(); snap.a = 0; snap.dur = dur;
  if (yaw) { hero.rotation.y += yaw; const q = new Q().setFromAxisAngle(UP, -yaw), i = pairs.findIndex(([, v]) => v === B.Bip01); snap.pose[i][0].applyQuaternion(q); snap.pose[i][1].premultiply(q); }
  actions[clipOf(cur)].stop(); cur = name; t = 0; actions[clipOf(cur)].reset().play();
  sitting = CLIPS[name].state === 'sit';
  paint();
}
function heading() { const d = pairs.find(([, v]) => v === B.Bip01)[0].quaternion.clone().multiply(REST_I), f = new V3(0, 0, 1).applyQuaternion(d); return Math.atan2(f.x, f.z); }
function request(name) {
  setPlaying(true); queued = null;
  if (sitting && CLIPS[name].state !== 'sit') { if (CLIPS.stand_up) { transition('stand_up', .25); if (name !== 'stand_up' && name !== 'idle') queued = name; return; } return transition(name, .6); }
  if (sitting && name === 'sit') return;
  if (name === 'stand_up' && !sitting) { transition('sit', .3); queued = 'stand_up'; return; }
  if (cur === 'stand_up' && t < durOf(cur) - .3 && name !== 'stand_up') { queued = name; return; }
  transition(name, CLIPS[name].speed ? .4 : .3);
}
function ended() {
  const c = CLIPS[cur]; if (queued) { const q = queued; queued = null; return transition(q, .3); }
  if (c.then) return transition(c.then, .35); if (testing) return c.loop ? (t = 0) : transition('idle', .3);
  if (loop && !c.once) { if (c.loop) { t = 0; return; } return transition(cur, .25); }
  transition(c.state === 'sit' && CLIPS.sit_idle ? 'sit_idle' : 'idle', .4);
}
const qa = new Q(), qb = new Q(), ax = new V3();
function pose(dt) {
  const a = actions[clipOf(cur)]; a.time = Math.min(t, durOf(cur) - 1e-4); mixer.update(0);
  if (snap.a < 1) snap.a = Math.min(1, snap.a + dt / snap.dur);
  const w = snap.a * snap.a * (3 - 2 * snap.a), mix = snap.a < 1 && snap.pose;
  for (let i = 0; i < pairs.length; i++) { const [s, d] = pairs[i];
    if (mix) { d.position.lerpVectors(snap.pose[i][0], s.position, w); d.quaternion.slerpQuaternions(snap.pose[i][1], s.quaternion, w); } else { d.position.copy(s.position); d.quaternion.copy(s.quaternion); } }
  const fa = headA.morphTargetInfluences, fb = headB.morphTargetInfluences; for (let i = 0; i < fb.length; i++) fb[i] = mix ? snap.face[i] * (1 - w) + fa[i] * w : fa[i];
  if (faceGoal) { faceW += (1 - faceW) * Math.min(1, dt * 7); } else faceW += (0 - faceW) * Math.min(1, dt * 7);
  if (faceSet && faceW > .01) { const d = headB.morphTargetDictionary; for (let i = 0; i < fb.length; i++) if (!speech[i]) fb[i] *= 1 - faceW * (blinkIx.includes(i) ? 0 : 1); for (const k in faceSet) for (const n of k in d ? [k] : [k + 'Left', k + 'Right']) if (n in d) fb[d[n]] = Math.min(1, fb[d[n]] + faceSet[k] * faceW); }
  // living layer: ribcage breathing and small eye movements on top of whatever is playing
  breath += dt * ((CLIPS[cur].speed > 2) ? 4.2 : 1.55); const br = Math.sin(breath) * ((CLIPS[cur].speed > 2) ? .012 : .009);
  B.Bip01_Spine2.quaternion.multiply(qa.setFromAxisAngle(ax.set(0, 0, 1), -br)); B.Bip01_Neck.quaternion.multiply(qa.setFromAxisAngle(ax, br * .8));
  eyeT -= dt; if (eyeT < 0) { eyeT = .5 + Math.random() * 1.9; eyeGoal = Math.random() < .5 ? [0, 0] : [(Math.random() - .5) * .16, (Math.random() - .5) * .07]; }
  for (const i of [0, 1]) eye[i] += (eyeGoal[i] - eye[i]) * Math.min(1, dt * 28);
  qb.setFromEuler(new THREE.Euler(0, eye[0], eye[1])); for (const e of ['Bip01_LEye', 'Bip01_REye']) B[e].quaternion.multiply(qb);
}
function step(dt) {
  if (!ready) return;
  const d = playing ? dt * speed : 0; t += d;
  if (testing && playing) { testing.t += d; const s = SEQ[testing.i]; bars[testing.i].style.width = Math.min(100, testing.t / s[1] * 100) + '%'; if (testing.t >= s[1]) nextStep(); }
  if (t >= durOf(cur)) ended();
  pose(d);
  const v = CLIPS[cur].speed || 0; ground_v += (v - ground_v) * Math.min(1, d * 7); const m = ground_v * d;
  grid.material.uniforms.o.value.x += Math.sin(hero.rotation.y) * m; grid.material.uniforms.o.value.y += Math.cos(hero.rotation.y) * m;
  const so = seat.material, goal = CLIPS[cur].state === 'sit' || (cur === 'stand_up' && t < 1.5) ? 1 : 0; so.opacity += (goal - so.opacity) * Math.min(1, dt * 6); seat.visible = so.opacity > .02; so.transparent = so.opacity < .98; seat.castShadow = so.opacity > .5;
  hero.updateMatrixWorld(true);
  ['L', 'R'].forEach((s, i) => { const f = B[`Bip01_${s}_Toe0`].getWorldPosition(tmp), a = B[`Bip01_${s}_Foot`].getWorldPosition(tmp2); blobs[i].position.x = (f.x + a.x) / 2; blobs[i].position.z = (f.z + a.z) / 2; blobs[i].rotation.y = Math.atan2(f.x - a.x, f.z - a.z); blobs[i].material.opacity = Math.max(0, 1 - Math.max(0, f.y - .01) * 9); });
  const turn = hero.rotation.y + (CLIPS[cur].yaw ? heading() : 0) - lamps.rotation.y; lamps.rotation.y += Math.atan2(Math.sin(turn), Math.cos(turn)) * Math.min(1, dt * 3);
  if (skel.visible) drawBones();
}
const tmp = new V3(), tmp2 = new V3(), tmp3 = new V3();

// ---------- camera views, always relative to where he faces
const VIEWS = {'Full body': [.42, 1.14, 4.9, .96], Front: [0, 1.04, 4.9, .96], Side: [Math.PI / 2, 1.04, 4.9, .96], Back: [Math.PI, 1.12, 4.9, .96], Face: [.16, 1.62, .98, 1.575], Upper: [.22, 1.5, 1.95, 1.36]};
let view = 'Full body', fly = null, follow = false; const lastHead = new V3();
function goView(n, ms = 900) {
  const K = MAN.height / 1.78, [ang, h0, dist, ty0] = VIEWS[n], h = h0 * K, ty = ty0 * K, fit = n === 'Face' || n === 'Upper' ? 1 : Math.max(1, .62 / camera.aspect), a = hero.rotation.y + (CLIPS[cur].yaw && ready ? heading() : 0) + ang;
  view = n; follow = n === 'Face' || n === 'Upper'; let tx = 0, tz = 0, dy = 0; if (follow && ready) { B.Bip01_Head.getWorldPosition(tmp); lastHead.copy(tmp); tx = tmp.x; tz = tmp.z; dy = tmp.y - 1.545 * K; }
  const to = new V3(tx, ty + dy, tz), d = dist * fit, p = new V3(tx + Math.sin(a) * d, h + dy, tz + Math.cos(a) * d);
  if (!ms) { camera.position.copy(p); orbit.target.copy(to); orbit.update(); fly = null; } else { const s0 = new THREE.Spherical().setFromVector3(tmp.copy(camera.position).sub(orbit.target)), s1 = new THREE.Spherical().setFromVector3(tmp.copy(p).sub(to)); s1.theta = s0.theta + Math.atan2(Math.sin(s1.theta - s0.theta), Math.cos(s1.theta - s0.theta)); fly = {s0, s1, a: orbit.target.clone(), b: to, k: 0, ms}; }
  paint();
}
function moveCamera(dt) {
  if (follow && ready) { B.Bip01_Head.getWorldPosition(tmp3); const k = 1 - Math.exp(-dt * 7), dx = tmp.subVectors(tmp3, lastHead).multiplyScalar(k); if (dx.length() < 1) { lastHead.add(dx); if (fly) fly.b.add(dx); else { orbit.target.add(dx); camera.position.add(dx); } } }
  if (fly) { fly.k = Math.min(1, fly.k + dt * 1000 / fly.ms); const e = fly.k, w = e * e * e * (e * (e * 6 - 15) + 10), s = new THREE.Spherical(...['radius', 'phi', 'theta'].map(k => fly.s0[k] + (fly.s1[k] - fly.s0[k]) * w)); orbit.target.lerpVectors(fly.a, fly.b, w); camera.position.setFromSpherical(s).add(orbit.target); camera.lookAt(orbit.target); if (e >= 1) fly = null; } else orbit.update(dt);
}
orbit.addEventListener('start', () => { fly = null; if (testing) testing.cam = false; view = ''; paint(); });
function zoom(k) { fly = null; const d = tmp.copy(camera.position).sub(orbit.target); d.setLength(THREE.MathUtils.clamp(d.length() * k, orbit.minDistance, orbit.maxDistance)); const s = new THREE.Spherical().setFromVector3(tmp2.copy(camera.position).sub(orbit.target)), e = s.clone(); e.radius = d.length(); fly = {s0: s, s1: e, a: orbit.target.clone(), b: orbit.target.clone(), k: 0, ms: 280}; }

// ---------- skeleton overlay
const skel = new THREE.Group(); skel.visible = false; scene.add(skel); let links = [], sl, sp;
function buildBones() {
  const skip = /Eye|Jaw|Lip|lip|Tongue|Mouth|Masseter|Caninus|Cheek|Nose/; for (const n in B) if (!skip.test(n) && B[n].parent && B[B[n].parent.name]) links.push([B[n].parent, B[n]]);
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.BufferAttribute(new Float32Array(links.length * 6), 3));
  sl = new THREE.LineSegments(g, new THREE.LineBasicMaterial({color: 0x7fd0ff, depthTest: false, transparent: true})); sp = new THREE.Points(g, new THREE.PointsMaterial({color: 0xffffff, size: 5, sizeAttenuation: false, depthTest: false, transparent: true}));
  for (const o of [sl, sp]) { o.renderOrder = 9; o.frustumCulled = false; skel.add(o); }
}
function drawBones() { const a = sl.geometry.attributes.position; links.forEach(([p, c], i) => { p.getWorldPosition(tmp); c.getWorldPosition(tmp2); a.setXYZ(i * 2, tmp.x, tmp.y, tmp.z); a.setXYZ(i * 2 + 1, tmp2.x, tmp2.y, tmp2.z); }); a.needsUpdate = true; }

// ---------- movement test
let bars = [];
function startTest() {
  if (testing) return stopTest('Stopped.'); queued = null; setPlaying(true); testing = {i: -1, t: 0, cam: true}; bars.forEach(b => b.style.width = 0);
  if (sitting) { sitting = false; } nextStep();
}
function nextStep() {
  testing.i++; const s = SEQ[testing.i]; if (!s) { transition('idle', .4); goView('Full body'); return stopTest(`All ${SEQ.length} gestures played.`); }
  testing.t = 0; transition(s[0], s[0] === 'stand_up' && !sitting ? .01 : .35); $('now').textContent = `${testing.i + 1} of ${SEQ.length}: ${CLIPS[s[0]].label}`;
  if (testing.cam) { goView(s[2], 1100); }
}
function stopTest(msg) { testing = null; $('now').textContent = msg; paint(); }

// ---------- interface
const abtn = {}, vbtn = {};
for (const cat of [...new Set(MAN.clips.filter(c => !c.helper).map(c => c.category))]) { const d = document.createElement('div'), h = document.createElement('h2'), g = document.createElement('div'); h.textContent = cat; g.className = 'grid'; d.append(h, g); $('anims').append(d);
  for (const c of MAN.clips.filter(c => c.category === cat && !c.helper)) { const b = document.createElement('button'); b.textContent = c.label; b.title = c.about || ''; b.onclick = () => { if (testing) stopTest('Stopped.'); if (ready) request(c.id); }; g.append(b); abtn[c.id] = b; } }
const fbtn = {}; for (const n of ['as animated', ...Object.keys(MAN.expressions)]) { const b = document.createElement('button'); b.textContent = n[0].toUpperCase() + n.slice(1); b.onclick = () => { const s = MAN.expressions[n]; if (s) { faceSet = s; faceGoal = true; } else faceGoal = false; for (const k in fbtn) fbtn[k].setAttribute('aria-pressed', k === n); }; $('faces').append(b); fbtn[n] = b; } fbtn['as animated'].setAttribute('aria-pressed', true);
$('cid').textContent = MAN.id; $('tech').textContent = `${MAN.bones} bones, ${MAN.shapes} face shapes, ${MAN.clips.length} animations`; $('now').textContent = `${SEQ.length} gestures, with the camera following the action.`;
for (const n of ['Full body', 'Front', 'Side', 'Back', 'Face']) { const b = document.createElement('button'); b.textContent = n; b.onclick = () => { if (testing) testing.cam = false; goView(n); }; $('views').append(b); vbtn[n] = b; }
bars = SEQ.map(s => { const li = document.createElement('li'), i = document.createElement('i'); li.style.flex = s[1]; li.append(i); $('steps').append(li); return i; });
function paint() {
  const shown = cur === 'sit_idle' ? 'sit' : cur; for (const n in abtn) abtn[n].setAttribute('aria-pressed', n === (queued || shown)); for (const n in vbtn) vbtn[n].setAttribute('aria-pressed', n === view);
  $('cn').textContent = CLIPS[cur].label; $('test').textContent = testing ? 'Stop' : 'Play every gesture';
}
function setPlaying(p) { playing = p; $('play').textContent = p ? 'Pause' : 'Play'; }
const toggle = (id, f) => $(id).onclick = () => { const v = $(id).getAttribute('aria-pressed') !== 'true'; $(id).setAttribute('aria-pressed', v); f(v); };
$('play').onclick = () => setPlaying(!playing); $('again').onclick = () => { if (!ready) return; if (testing) stopTest('Stopped.'); setPlaying(true); transition(cur, .15); }; toggle('loop', v => loop = v); toggle('spin', v => { orbit.autoRotate = v; }); toggle('bones', v => { skel.visible = v; });
$('speed').oninput = e => { speed = +e.target.value; $('sv').textContent = speed.toFixed(2) + '×'; };
$('scrub').oninput = e => { if (!ready) return; if (testing) stopTest('Stopped.'); setPlaying(false); snap.a = 1; t = +e.target.value * (durOf(cur) - .001); };
$('reset').onclick = () => { if (!ready) return; if (testing) stopTest('Stopped.'); queued = null; sitting = false; transition('idle', .001); fbtn['as animated'].click(); hero.rotation.y = 0; seat.material.opacity = 0; ground_v = 0; grid.material.uniforms.o.value.set(0, 0); setPlaying(true); orbit.autoRotate = false; $('spin').setAttribute('aria-pressed', false); $('speed').value = speed = 1; $('sv').textContent = '1.00×'; goView('Full body'); };
$('test').onclick = () => ready && startTest(); $('zin').onclick = () => zoom(.72); $('zout').onclick = () => zoom(1.38);
$('full').onclick = async () => { const app = $('app'); if (document.fullscreenElement) return document.exitFullscreen(); if (app.classList.contains('fill')) return fillMode(false); try { await stage.requestFullscreen(); } catch { fillMode(true); } };
function fillMode(v) { $('app').classList.toggle('fill', v); $('full').textContent = v ? 'Exit' : 'Fullscreen'; }
document.addEventListener('fullscreenchange', () => $('full').textContent = document.fullscreenElement ? 'Exit' : 'Fullscreen');
addEventListener('keydown', e => { if (e.code === 'Space' && !/BUTTON|INPUT|SUMMARY/.test(e.target.tagName)) { e.preventDefault(); setPlaying(!playing); } if (e.key === 'Escape') fillMode(false); });
(async () => { const dl = await window.claude?.use?.('downloads'); if (!dl) return; const b = $('export'); b.hidden = false; b.onclick = async () => { if (!glbData) return; b.disabled = true; try { await dl.save({filename: MAN.id + '.glb', data: new Blob([glbData], {type: 'model/gltf-binary'})}); $('now').textContent = MAN.id + '.glb saved, with all animations.'; } catch (e) { $('now').textContent = 'The file was not saved. ' + (e?.message || ''); } b.disabled = false; }; })();

// ---------- load
async function load() {
  const r = await fetch(MAN.file); if (!r.ok) throw Error('HTTP ' + r.status); const rd = r.body.getReader(), parts = []; let n = 0;
  for (;;) { const {done, value} = await rd.read(); if (done) break; parts.push(value); n += value.length; $('lb').style.width = Math.min(96, n / MAN.bytes * 96) + '%'; $('lt').textContent = `Loading ${MAN.name}, ${(n / 1e6).toFixed(1)} MB`; }
  glbData = await new Blob(parts).arrayBuffer(); $('lt').textContent = 'Preparing skin, cloth and rig';
  const keep = window.createImageBitmap; window.createImageBitmap = undefined; let g; try { g = await new GLTFLoader().parseAsync(glbData, ''); } finally { window.createImageBitmap = keep; } // plain <img> decoding is the route a sandboxed page allows
  const model = g.scene, driver = cloneRig(model); hero.add(model);
  const cap = renderer.capabilities.getMaxAnisotropy();
  model.traverse(o => { if (o.isBone) B[o.name] = o; if (o.isMesh) { o.castShadow = o.receiveShadow = true; o.frustumCulled = false; for (const k of ['map', 'normalMap', 'roughnessMap']) if (o.material[k]) o.material[k].anisotropy = Math.min(8, cap); if (o.name === 'Head') headB = o; if (o.name === 'Hair') { o.material.alphaTest = .45; o.castShadow = o.receiveShadow = false; } } });
  driver.traverse(o => { if (o.isBone && B[o.name]) pairs.push([o, B[o.name]]); if (o.name === 'Head') headA = o; });
  mixer = new THREE.AnimationMixer(driver); for (const c of g.animations) { const a = mixer.clipAction(c); a.setLoop(THREE.LoopRepeat); actions[c.name] = a; }
  buildBones(); actions.idle.play(); { const d = headB.morphTargetDictionary; blinkIx = [d.eyeBlinkLeft, d.eyeBlinkRight]; for (const k in d) if (k.startsWith('viseme_')) speech[d[k]] = true; }; ready = true; step(0); goView('Full body', 0); $('lb').style.width = '100%'; await renderer.compileAsync(scene, camera); $('load').remove(); paint();
}
function size() { const w = stage.clientWidth, h = stage.clientHeight; renderer.setPixelRatio(ratio); renderer.setSize(w, h, false); const a = camera.aspect; camera.aspect = w / h; camera.updateProjectionMatrix(); if (Math.abs(a - camera.aspect) > .05 && view) goView(view, 0); }
new ResizeObserver(size).observe(stage); size();
let last = performance.now(), acc = 0, fr = 0, uiT = 0;
function frame(dt) { step(dt); moveCamera(dt); renderer.render(scene, camera); }
if (!TEST) renderer.setAnimationLoop(now => {
  const raw = (now - last) / 1000, dt = Math.min(.05, raw); last = now; frame(dt); if (!ready) return;
  uiT += raw; if (uiT > .1) { uiT = 0; if (playing) $('scrub').value = t / durOf(cur); $('ct').textContent = `${t.toFixed(1)} of ${durOf(cur).toFixed(1)} s`; }
  if (raw < .5) { acc += raw; fr++; } if (acc > 2) { const fps = fr / acc; $('say').textContent = Math.round(fps) + ' fps'; if (fps < 48 && ratio > .8) { ratio = Math.max(.8, ratio * .82); size(); } acc = fr = 0; }
});
load().catch(e => { console.error(e); $('lt').textContent = MAN.name + ' could not load. Reload the page to try again.'; });
window.character = {scene, frame, step, request, goView, startTest, state: () => ({cur, t, ready, yaw: hero.rotation.y, sitting, testing: testing && testing.i, step: testing && testing.t, view}), pos: n => B[n].getWorldPosition(new V3()).toArray(), info: () => renderer.info.render};
