// SPDX-License-Identifier: AGPL-3.0-or-later
// The 3D scenes. FRAME(t) draws the picture of second t; everything is a function of the time,
// so any frame can be drawn on its own and comes out the same every time.
// window.MOVIE is set by shoot3d.mjs: {title, voice, sources, lines: [{caption, scene, note, start, end}], end, total}
'use strict';
const $ = id => document.getElementById(id), V = (x, y, z) => new THREE.Vector3(x, y, z);
const clamp = (v, a = 0, b = 1) => Math.min(b, Math.max(a, v)), mix = (a, b, k) => a + (b - a) * k;
const smooth = (a, b, v) => { const k = clamp((v - a) / (b - a)); return k * k * (3 - 2 * k); };
const colour = h => new THREE.Color(h).convertSRGBToLinear();
const mat = (h, o = {}) => new THREE.MeshStandardMaterial({ color: colour(h), roughness: .8, ...o });
let seed = 11; const rnd = () => (seed = seed * 16807 % 2147483647) / 2147483647;

const renderer = new THREE.WebGLRenderer({ canvas: $('c'), antialias: true });
renderer.outputEncoding = THREE.sRGBEncoding; renderer.shadowMap.enabled = true; renderer.shadowMap.type = THREE.PCFSoftShadowMap;
renderer.setClearColor(colour('#dfe7ee'));
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(36, 1280 / 608, .01, 100);
scene.add(new THREE.HemisphereLight(0xffffff, 0xb9c4cf, .75));
const sun = new THREE.DirectionalLight(0xfff4e4, .75); sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
Object.assign(sun.shadow.camera, { left: -9, right: 9, top: 9, bottom: -9, near: 1, far: 40 }); sun.shadow.bias = -.0006; sun.shadow.normalBias = .02;
scene.add(sun, sun.target);

function put(parent, geometry, material, x = 0, y = 0, z = 0) {
  const m = new THREE.Mesh(geometry, material); m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; parent.add(m); return m;
}
const box = (p, m, w, h, d, x, y, z) => put(p, new THREE.BoxGeometry(w, h, d), m, x, y, z);
const ball = (p, m, r, x, y, z) => put(p, new THREE.SphereGeometry(r, 32, 24), m, x, y, z);
function rod(p, m, a, b, r) { // a round bar from a to b
  const d = b.clone().sub(a), g = put(p, new THREE.CylinderGeometry(r, r, d.length(), 16), m);
  g.position.copy(a).addScaledVector(d, .5); g.quaternion.setFromUnitVectors(V(0, 1, 0), d.normalize()); ball(p, m, r, a.x, a.y, a.z); ball(p, m, r, b.x, b.y, b.z); return g;
}
function picture(w, h, draw) {
  const c = document.createElement('canvas'); c.width = w; c.height = h; draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c); t.encoding = THREE.sRGBEncoding; t.anisotropy = 8; return t;
}
const FONT = '"BIZ UDPGothic"';
const wood = mat('#c99f6c'), steel = mat('#8d99a5', { metalness: .4, roughness: .45 }), dark = mat('#26323d'), white = mat('#f7f8f9'), skin = mat('#f0c7a4'), red = mat('#d2452f');
const bud = mat('#ff5a3c', { emissive: colour('#ff3a1c'), emissiveIntensity: .9 });

// A person; seated by default, looking towards +z. The head is a group, so it can turn.
function person(o = {}) {
  const g = new THREE.Group(), shirt = mat(o.shirt || '#5b7fa6'), trousers = mat(o.trousers || '#38475a'), hair = mat(o.hair || '#2b2320'), sk = o.skin || skin;
  const up = o.standing ? .42 : 0;
  const profile = [[0, .5], [.17, .5], [.185, .62], [.18, .8], [.205, 1.0], [.19, 1.1], [.12, 1.17], [.055, 1.2], [0, 1.2]].map(([x, y]) => new THREE.Vector2(x, y + up));
  put(g, new THREE.LatheGeometry(profile, 32), shirt).scale.z = .72;
  rod(g, sk, V(0, 1.15 + up, 0), V(0, 1.27 + up, .01), .05);
  const head = new THREE.Group(); head.position.set(0, 1.27 + up, .01); g.add(head);
  const face = ball(head, sk, .13, 0, .13, .01); face.scale.set(.94, 1.14, 1);
  const cap = put(head, new THREE.SphereGeometry(.139, 40, 28, 0, Math.PI * 2, 0, Math.PI * .5), hair, 0, .145, 0); cap.scale.set(.97, 1.12, 1.03); cap.rotation.x = -.42;
  for (const s of [-1, 1]) {
    const ear = put(head, new THREE.TorusGeometry(.021, .0085, 14, 28), sk, s * .124, .125, 0); ear.rotation.y = Math.PI / 2; ear.scale.set(.85, 1.25, 1);
    const inner = ball(head, mat('#c98f6c'), .016, s * .12, .122, .001); inner.scale.set(.35, 1.2, .9);
    ball(head, dark, .0115, s * .046, .145, .131);
  }
  const mouth = put(head, new THREE.TorusGeometry(.024, .0035, 8, 20, Math.PI), mat('#a4553f'), 0, .088, .131); mouth.rotation.z = Math.PI; mouth.scale.y = .22;
  if (o.standing) {
    for (const s of [-1, 1]) { const leg = new THREE.Group(); leg.position.set(s * .085, .94, 0); g.add(leg); (g.legs = g.legs || []).push(leg); rod(leg, trousers, V(0, 0, 0), V(s * .01, -.84, 0), .07); box(leg, dark, .1, .07, .24, s * .01, -.905, .04); }
    for (const s of [-1, 1]) if (!o.arms) { rod(g, shirt, V(s * .2, 1.48, 0), V(s * .25, 1.2, .02), .045); rod(g, sk, V(s * .25, 1.2, .02), V(s * .24, .98, .1), .035); }
  } else {
    for (const s of [-1, 1]) { rod(g, trousers, V(s * .09, .52, .02), V(s * .1, .5, .4), .075); rod(g, trousers, V(s * .1, .5, .4), V(s * .1, .08, .4), .06); box(g, dark, .1, .07, .22, s * .1, .035, .45); }
    for (const s of [-1, 1]) { rod(g, shirt, V(s * .19, 1.06, 0), V(s * .25, .84, .2), .045); rod(g, sk, V(s * .25, .84, .2), V(s * .1, .8, .42), .034); }
    box(g, wood, .42, .035, .4, 0, .44, -.02); box(g, wood, .42, .38, .03, 0, .85, -.24); for (const x of [-.19, .19]) for (const z of [-.2, .16]) rod(g, steel, V(x, .43, z), V(x, .01, z), .012);
  }
  if (o.glasses) {
    const gl = new THREE.Group(); gl.position.set(0, .148, .152); head.add(gl);
    for (const s of [-1, 1]) { const r = put(gl, new THREE.TorusGeometry(.034, .0045, 10, 36), dark, s * .046, 0, 0); r.scale.y = .8; rod(gl, dark, V(s * .08, .004, 0), V(s * .13, .004, -.15), .0045); }
    rod(gl, dark, V(-.012, .004, 0), V(.012, .004, 0), .0045); g.glasses = gl;
  }
  g.head = head; return g;
}
const sheet = picture(420, 594, (c, w, h) => {
  c.fillStyle = '#fff'; c.fillRect(0, 0, w, h); c.fillStyle = '#26323d'; c.font = `700 30px ${FONT}`; c.fillText('問題', 34, 56);
  for (let q = 0; q < 4; q++) { const y = 100 + q * 120; c.fillStyle = '#9aa7b3'; c.fillRect(34, y, 350, 9); c.fillRect(34, y + 20, 280, 9); ['ア', 'イ', 'ウ', 'エ'].forEach((a, i) => { c.strokeStyle = '#26323d'; c.lineWidth = 3; c.beginPath(); c.arc(60 + i * 86, y + 66, 20, 0, 7); c.stroke(); c.fillStyle = '#26323d'; c.font = `24px ${FONT}`; c.textAlign = 'center'; c.fillText(a, 60 + i * 86, y + 75); c.textAlign = 'left'; }); }
});
const paperMat = new THREE.MeshStandardMaterial({ map: sheet, roughness: .9 });
function desk(p, x, z) {
  const g = new THREE.Group(); g.position.set(x, 0, z); p.add(g); box(g, wood, .72, .035, .46, 0, .75, .5);
  for (const a of [-.32, .32]) for (const b of [.31, .69]) rod(g, steel, V(a, .73, b), V(a, .01, b), .014);
  const s = put(g, new THREE.PlaneGeometry(.21, .297), paperMat, -.05, .7705, .5); s.rotation.set(-Math.PI / 2, 0, Math.PI); s.castShadow = false; return g;
}
const rooms = []; // only the one the camera is in is drawn
function room(x, w, d, wall = '#e9eef2') {
  const g = new THREE.Group(); g.position.x = x; scene.add(g); rooms.push(g);
  const f = put(g, new THREE.PlaneGeometry(w, d), mat('#cdb693')); f.rotation.x = -Math.PI / 2;
  if (wall) { box(g, mat(wall), w, 3.4, .1, 0, 1.7, d / 2); box(g, mat(wall), .1, 3.4, d, -w / 2, 1.7, 0); }
  return g;
}

// ---- the examination hall: people look towards +z, where the clock is ----
const hall = room(0, 9, 11), people = [];
const shirts = ['#5b7fa6', '#b9665a', '#6d9a72', '#d0a552', '#7d6a9c', '#4f8f95', '#c9d1d8', '#9a6b4c'], hairs = ['#2b2320', '#1d1a19', '#5a3d2a', '#3b2c25'];
for (let r = 0; r < 4; r++) for (let c = 0; c < 5; c++) {
  const x = (c - 2) * 1.45, z = 1.8 - r * 1.55, hero = r === 1 && c === 2, wears = r === 1 && c === 3;
  const p = person({ shirt: hero ? '#e08a3c' : shirts[Math.floor(rnd() * 8)], hair: hairs[Math.floor(rnd() * 4)], glasses: wears || rnd() < .2 });
  p.position.set(x, 0, z); p.phase = rnd() * 7; p.hero = hero; p.wears = wears; hall.add(p); desk(hall, x, z); people.push(p);
}
const hero = people.find(p => p.hero), wearer = people.find(p => p.wears);
box(hall, mat('#2f5d4a'), 4.6, 1.3, .05, 0, 1.75, 5.42); box(hall, wood, 4.8, .06, .09, 0, 1.07, 5.4);
const words = put(hall, new THREE.PlaneGeometry(4.4, 1.1), new THREE.MeshBasicMaterial({ transparent: true, map: picture(880, 220, (c, w, h) => { c.fillStyle = '#f2f6f2'; c.font = `700 92px ${FONT}`; c.textAlign = 'center'; c.fillText('試験中', w / 2, 140); }) }), 0, 1.75, 5.38); words.rotation.y = Math.PI; words.castShadow = false;
const clock = new THREE.Group(); clock.position.set(0, 2.75, 5.4); hall.add(clock); const dial = put(clock, new THREE.CylinderGeometry(.27, .27, .05, 48), white); dial.rotation.x = Math.PI / 2;
rod(clock, dark, V(0, 0, -.04), V(-.1, .08, -.04), .012); const minute = new THREE.Group(); clock.add(minute); rod(minute, dark, V(0, 0, -.045), V(0, .2, -.045), .008);
const invigilator = person({ standing: true, shirt: '#37485b', trousers: '#27323f', hair: '#6b6b6b' }); hall.add(invigilator);
const cams = []; // the watching cameras; more of them come later
function watcher(parent, x, y, z, aim) {
  const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); const b = new THREE.Group(); g.add(b); box(b, white, .16, .15, .3, 0, 0, 0); const l = put(b, new THREE.CylinderGeometry(.055, .055, .08, 24), dark, 0, 0, .18); l.rotation.x = Math.PI / 2; ball(b, bud, .012, .05, .05, .152);
  const cone = put(b, new THREE.ConeGeometry(.95, 3.4, 40, 1, true), new THREE.MeshBasicMaterial({ color: colour('#ff6a4a'), transparent: true, opacity: .13, side: THREE.DoubleSide, depthWrite: false }), 0, 0, 1.9); cone.rotation.x = -Math.PI / 2; cone.castShadow = cone.receiveShadow = false;
  b.lookAt(aim); g.body = b; cams.push(g); return g;
}
watcher(hall, -3.6, 2.7, 4.6, V(-.4, .8, -1)); watcher(hall, 3.6, 2.7, 4.6, V(.4, .8, -1));
for (const [x, z] of [[-1.8, 5], [1.8, 5], [-4.1, 1.5], [-4.1, -1.5], [4.1, 1.5], [4.1, -1.5], [-2, -4.6], [2, -4.6], [0, 5]]) watcher(hall, x, 2.75, z, V(x * .25, .9, z * .1));

// the earphone in the hero's right ear (-x side), and the sound that reaches it
const inEar = put(hero.head, new THREE.SphereGeometry(.0085, 24, 18), bud, -.128, .122, .002); inEar.scale.set(1.3, .8, .8);
const waves = [0, 1, 2, 3].map(() => { const w = put(hero.head, new THREE.TorusGeometry(1, .02, 10, 48), new THREE.MeshBasicMaterial({ color: colour('#ff6a4a'), transparent: true }), -.15, .122, .002); w.rotation.y = Math.PI / 2; w.castShadow = w.receiveShadow = false; return w; });
// what the lens shows, seen from behind the glasses
const lens = [-1, 1].map(s => { const m = put(wearer.glasses, new THREE.CircleGeometry(.0325, 36), new THREE.MeshBasicMaterial({ transparent: true, map: picture(256, 256, (c) => { c.fillStyle = 'rgba(40,170,255,.55)'; c.fillRect(0, 0, 256, 256); c.fillStyle = '#fff'; c.textAlign = 'center'; c.font = `700 62px ${FONT}`; c.fillText(s < 0 ? '問1' : '答え', 128, 100); c.font = `700 92px ${FONT}`; c.fillText(s < 0 ? '？' : 'ウ', 128, 200); }) }), s * .046, 0, .001); m.scale.y = .8; m.castShadow = false; return m; });

// ---- the entrance: glasses are handed in, the face is checked ----
const gate = room(30, 9, 7); const guard = person({ standing: true, shirt: '#37485b', trousers: '#27323f', hair: '#4a4a4a' }); guard.position.set(1.5, 0, .7); guard.rotation.y = -Math.PI / 2; gate.add(guard);
box(gate, wood, 1.5, .05, .6, .3, .85, .75); for (const x of [-.4, 1]) for (const z of [.5, 1]) rod(gate, steel, V(x, .83, z), V(x, .02, z), .02);
box(gate, mat('#4f86b8'), .62, .03, .4, .3, .89, .75); for (const [x, z, w, d] of [[.3, .55, .62, .02], [.3, .95, .62, .02], [0, .75, .02, .4], [.6, .75, .02, .4]]) box(gate, mat('#4f86b8'), w, .07, d, x, .92, z);
const visitor = person({ standing: true, shirt: '#e08a3c', hair: '#2b2320' }); visitor.rotation.y = Math.PI / 2; gate.add(visitor);
function spectacles(parent, scale = 1) { const g = new THREE.Group(); parent.add(g); g.scale.setScalar(scale); for (const s of [-1, 1]) { const r = put(g, new THREE.TorusGeometry(.034, .0045, 10, 36), dark, s * .046, 0, 0); r.scale.y = .8; rod(g, dark, V(s * .08, .004, 0), V(s * .085, .004, -.13), .0045); } rod(g, dark, V(-.012, .004, 0), V(.012, .004, 0), .0045); return g; }
for (let i = 0; i < 3; i++) { const s = spectacles(gate, 1.25); s.position.set(.12 + i * .17, .945, .82 - (i % 2) * .1); s.rotation.y = .4 * i - .3; }
const handed = spectacles(gate, 1.25);
const post = new THREE.Group(); post.position.set(-.25, 0, -.35); post.rotation.y = -.95; gate.add(post); rod(post, steel, V(0, 0, 0), V(0, 1.45, 0), .03); box(post, dark, .06, .42, .3, 0, 1.68, 0); const scr = put(post, new THREE.PlaneGeometry(.26, .37), new THREE.MeshBasicMaterial({ map: picture(260, 370, c => { c.fillStyle = '#0d3d2c'; c.fillRect(0, 0, 260, 370); c.strokeStyle = '#5df0a5'; c.lineWidth = 7; c.beginPath(); c.ellipse(130, 160, 62, 80, 0, 0, 7); c.stroke(); c.fillStyle = '#5df0a5'; c.font = `700 40px ${FONT}`; c.textAlign = 'center'; c.fillText('確認', 130, 320); }) }), -.035, 1.68, 0); scr.rotation.y = -Math.PI / 2; scr.castShadow = false;
const scan = put(gate, new THREE.PlaneGeometry(.3, .016), new THREE.MeshBasicMaterial({ color: colour('#39e08e'), side: THREE.DoubleSide, transparent: true, opacity: .9 })); scan.rotation.y = Math.PI / 2; scan.castShadow = false;

// ---- smaller and smaller: earphones beside a grain of rice ----
const bench = room(60, 8, 6, '#dbe4ec'); put(bench, new THREE.CylinderGeometry(.9, .95, .9, 64), mat('#5d7488'), 0, .45, 0);
const sizes = [.17, .105, .06, .03].map((r, i) => { const g = new THREE.Group(); g.position.set(-.5 + [0, .42, .7, .9][i], .9, .12); bench.add(g); const b = ball(g, bud, r * .62, 0, r * .5, 0); b.scale.set(1.35, .8, .8); const tip = put(g, new THREE.CylinderGeometry(r * .26, r * .3, r * .5, 24), white, r * .85, r * .5, 0); tip.rotation.z = Math.PI / 2; return g; });
const rice = ball(bench, mat('#fff8dc', { emissive: colour('#fff8dc'), emissiveIntensity: .25 }), .026, .6, .922, .12); rice.scale.set(1.5, .75, .75);

// ---- inside the head ----
const inside = room(90, 8, 6, '#dbe4ec'); const patient = person({ standing: true, shirt: '#7f93a8', hair: '#2b2320' }); inside.add(patient);
patient.head.traverse(m => { if (m.isMesh) { m.material = m.material.clone(); m.material.transparent = true; m.material.opacity = .32; m.material.depthWrite = false; m.castShadow = false; } });
for (const m of patient.children) if (m.isMesh && m.material === skin && m.position.y > 1.5) { m.material = skin.clone(); Object.assign(m.material, { transparent: true, opacity: .32, depthWrite: false }); m.castShadow = false; }
const hidden = put(patient.head, new THREE.SphereGeometry(.013, 24, 18), bud.clone(), -.085, .122, .002); hidden.castShadow = false;
const pulse = put(patient.head, new THREE.SphereGeometry(1, 32, 20), new THREE.MeshBasicMaterial({ color: colour('#ff6a4a'), transparent: true, depthWrite: false }), -.085, .122, .002); pulse.castShadow = pulse.receiveShadow = false;

// ---- the staircase of the two sides ----
const stairs = room(120, 16, 10, null), blocks = [];
for (let i = 0; i < 9; i++) blocks.push(box(stairs, mat(i % 2 ? '#d2703a' : '#3c6fa3'), 1.1, 1, 1.3, -4.4 + i * 1.1, 0, 0));
const finder = person({ standing: true, shirt: '#3c6fa3', trousers: '#27323f', hair: '#6b6b6b' }), hider = person({ standing: true, shirt: '#e08a3c' }); for (const p of [finder, hider]) { p.rotation.y = Math.PI / 2; stairs.add(p); }

// ---- the paper itself ----
const table = room(150, 8, 6, '#dbe4ec'); box(table, wood, 2.6, .06, 1.7, 0, .75, 0); for (const x of [-1.2, 1.2]) for (const z of [-.7, .7]) rod(table, steel, V(x, .72, z), V(x, .02, z), .03);
const big = put(table, new THREE.PlaneGeometry(.78, 1.103), paperMat, 0, .783, 0); big.rotation.x = -Math.PI / 2; big.castShadow = false;
const marks = [0, 1, 2, 3].map(q => { const i = [2, 0, 3, 1][q], m = put(table, new THREE.TorusGeometry(.047, .009, 12, 40), red, (60 + i * 86) / 420 * .78 - .39, .79, (166 + q * 120) / 594 * 1.103 - .5515); m.rotation.x = -Math.PI / 2; return m; });
const pencil = new THREE.Group(); table.add(pencil); rod(pencil, mat('#e8b23a'), V(0, .06, 0), V(.24, .3, .2), .014); const point = put(pencil, new THREE.ConeGeometry(.014, .06, 16), dark, 0, .03, 0); point.rotation.set(Math.PI, 0, .3);
const sound = [0, 1, 2].map(() => { const w = put(table, new THREE.TorusGeometry(1, .02, 10, 48), new THREE.MeshBasicMaterial({ color: colour('#ff6a4a'), transparent: true }), -.95, 1, 0); w.castShadow = w.receiveShadow = false; w.rotation.y = Math.PI / 2; return w; });
const speaker = ball(table, bud, .05, -1, 1, 0); speaker.scale.set(1.35, .8, .8);

// ---- two doors: watch harder, or change the examination ----
const turn = room(180, 12, 8, '#e3eaf0');
function door(x, face, text) { const g = new THREE.Group(); g.position.set(x, 0, 2.2); turn.add(g); box(g, dark, 1.36, 2.36, .06, 0, 1.18, .05); const d = box(g, mat(face), 1.2, 2.2, .06, 0, 1.12, 0); ball(g, steel, .045, -.45, 1.05, -.07);
  const s = put(g, new THREE.PlaneGeometry(1.1, .5), new THREE.MeshBasicMaterial({ transparent: true, map: picture(660, 300, c => { c.fillStyle = '#fff'; c.textAlign = 'center'; c.font = `700 88px ${FONT}`; text.forEach((l, i) => c.fillText(l, 330, 120 + i * 105)); }) }), 0, 1.65, -.04); s.rotation.y = Math.PI; s.castShadow = false; return g; }
const doorA = door(1.3, '#7d8a96', ['見張り方を', '変える']), doorB = door(-1.3, '#2f8f6b', ['試験を', '変える']);
const thinker = person({ standing: true, shirt: '#e08a3c' }); turn.add(thinker);

// Where the camera is: [from, look at] at the beginning and at the end of a scene (a scene may last several lines)
const world = (o, x, y, z) => { scene.updateMatrixWorld(true); return o.localToWorld(V(x, y, z)); };
const earAt = world(hero.head, -.125, .122, 0), lensAt = world(wearer.head, 0, .148, .15), hiddenAt = world(patient.head, -.03, .12, 0);
const near = (c, x, y, z) => c.clone().add(V(x, y, z));
const SHOTS = {
  hall: [V(3.9, 2.7, 4.3), V(0, .75, -.6), V(2.9, 2.35, 4.0), V(0, .8, -.5)],
  hero: [V(-1.9, 1.75, 2.0), V(0, 1.05, .2), V(-1.35, 1.55, 1.25), V(0, 1.15, .2)],
  ear: [near(earAt, -.85, .16, .28), near(earAt, 0, .02, 0), near(earAt, -.4, .05, .11), near(earAt, 0, .0, 0)],
  hall2: [V(-3.9, 2.5, -4.9), V(.3, .9, .8), V(-3.3, 2.3, -4.5), V(.4, 1, 1)],
  glasses: [near(lensAt, .62, .22, .7), near(lensAt, 0, -.03, 0), near(lensAt, .1, .035, .33), near(lensAt, 0, -.005, 0)],
  gate: [V(30.2, 2.0, -3.4), V(30.1, 1.1, .4), V(29.9, 1.75, -2.6), V(30.1, 1.2, .4)],
  watch: [V(3.7, 3.1, -4.4), V(-.8, 1.3, 2.5), V(2.6, 2.9, -4.2), V(-.8, 1.4, 2.5)],
  small: [V(59.75, 1.75, 2.3), V(59.95, .95, .1), V(60.1, 1.3, 1.6), V(60.02, .98, .15)],
  implant: [V(88.9, 1.95, 1.5), V(90, 1.72, 0), near(hiddenAt, -.42, .06, .5), near(hiddenAt, .03, 0, 0)],
  stairs: [V(118, 2.3, 8.6), V(118.3, 1.2, 0), V(121, 3.4, 8.8), V(120.8, 2.1, 0)],
  many: [V(0, 1.9, -5.0), V(0, 1.5, 2), V(0, 2.4, -5.1), V(0, 1.5, 2)],
  paper: [V(149.5, 2.5, 1.45), V(149.7, .8, 0), V(149.85, 2.3, .95), V(149.85, .8, .06)],
  turn: [V(180.4, 1.9, -4.6), V(180, 1.2, 1.5), V(179.7, 1.75, -3.4), V(179.7, 1.25, 1.8)],
};

const ACTS = {}; // what moves in the scenes of scenes23.js: name -> function({t, s, len, k, at, since})
let GROUPS; // the runs of lines that share a scene
function plan() {
  GROUPS = []; MOVIE.lines.forEach((l, i) => { const g = GROUPS[GROUPS.length - 1]; if (g && g.scene === l.scene) { g.end = l.end; g.lines.push(i); } else GROUPS.push({ scene: l.scene, start: l.start, end: l.end, lines: [i] }); });
  GROUPS[0].start = 0; GROUPS.forEach((g, i) => { if (!SHOTS[g.scene]) throw new Error('no scene ' + g.scene); if (GROUPS[i + 1]) g.end = GROUPS[i + 1].start; });
  $('title').textContent = MOVIE.title;
}
function ring(list, t, max, axisX, from) { list.forEach((w, i) => { const k = (t * .55 + i / list.length) % 1; w.scale.setScalar(mix(max, max * .08, k)); w.position.x = from + axisX * mix(1, .1, k); w.material.opacity = Math.sin(k * Math.PI) * .8; }); }

window.FRAME = t => {
  if (!GROUPS) plan();
  const over = t >= MOVIE.end; $('end').hidden = !over;
  if (over) { $('end').replaceChildren(...[MOVIE.title, ...MOVIE.sources, 'aiai  https://aiai.aiseed.dev/', '声 ' + MOVIE.voice].map((x, i) => { const e = document.createElement(i ? 'span' : 'b'); e.textContent = x; return e; })); return; }
  const line = MOVIE.lines.filter(l => l.start <= t).pop(), g = GROUPS.filter(g => g.start <= t).pop();
  $('caption').textContent = line ? line.caption : ''; $('note').hidden = !(line && line.note);
  if (line && line.note) $('note').replaceChildren(...line.note.map(x => { const d = document.createElement('div'); d.textContent = x; return d; }));
  const s = t - g.start, len = g.end - g.start, k = smooth(0, 1, s / len), at = n => t - MOVIE.lines[g.lines[Math.min(n, g.lines.length - 1)]].start, scn = g.scene;
  $('fade').style.opacity = Math.max(1 - s / .3, t > g.end - .2 ? (t - g.end + .2) / .2 : 0, 0) * .9;

  const [p0, a0, p1, a1] = SHOTS[scn]; camera.position.lerpVectors(p0, p1, k); camera.lookAt(a0.clone().lerp(a1, k));
  camera.near = scn === 'ear' || scn === 'glasses' || scn === 'implant' ? .01 : .1; camera.updateProjectionMatrix();
  const cx = camera.position.x > 15 ? Math.round(camera.position.x / 30) * 30 : 0; sun.position.set(cx - 5, 9, -6); sun.target.position.set(cx, 0, 0); rooms.forEach(r => { r.visible = r.position.x === cx; });

  for (const p of people) { const w = Math.sin(t * .7 + p.phase); p.head.rotation.set(.42 + .05 * w, .1 * Math.sin(t * .43 + p.phase * 2), 0); }
  if (scn === 'hero' || scn === 'ear') hero.head.rotation.set(scn === 'ear' ? 0 : .3, scn === 'ear' ? 0 : -.05, 0);
  if (scn === 'glasses') wearer.head.rotation.set(0, 0, 0);
  minute.rotation.z = -t * .02; words.visible = !(line && line.note); invigilator.position.set(4.05 - .0 * t, 0, mix(3.6, -4, (t * .05) % 1)); invigilator.rotation.y = Math.PI; invigilator.visible = scn !== 'watch';
  inEar.visible = scn === 'ear' || scn === 'hero' || scn === 'hall2'; waves.forEach(w => { w.visible = scn === 'ear' && s > MOVIE.lines[g.lines[1] ?? g.lines[0]].start - g.start - .1; }); ring(waves, t, .075, -.2, -.135);
  if (scn === 'hall2') { const n = smooth(.5, 1.6, s); invigilator.position.set(-.72, 0, mix(-.9, .1, n)); invigilator.rotation.y = Math.PI * .22; invigilator.head.rotation.x = .35 * n; } else invigilator.head.rotation.x = 0;
  lens.forEach(m => { m.visible = scn === 'glasses'; m.material.opacity = scn === 'glasses' ? smooth(.4, 1.4, at(1)) : 0; m.material.side = THREE.DoubleSide; });
  cams.forEach((c, i) => { c.visible = scn === 'many' || (scn === 'watch' && i < 2); const show = scn === 'many' && i > 1 ? smooth(0, .4, s - (i - 1) * .22) : 1; c.scale.setScalar(Math.max(show, .001)); c.body.rotation.z = 0; });
  if (scn === 'watch') cams.slice(0, 2).forEach((c, i) => { c.body.lookAt(world(hall, Math.sin(t * .9 + i * 2) * 2.2, .9, -.6)); });

  if (scn === 'gate') {
    const walk = smooth(.1, 1.6, s), give = smooth(1.5, 2.6, s), check = at(1); visitor.position.set(mix(-3.1, -1.05, walk), 0, mix(.2, -.1, walk)); visitor.rotation.y = Math.PI / 2; visitor.head.rotation.y = .32 * smooth(1.2, 1.8, check);
    const from = V(visitor.position.x + .17, 1.84, visitor.position.z), to = V(.46, .95, .64); handed.position.lerpVectors(from, to, give); handed.position.y += Math.sin(give * Math.PI) * .25; handed.rotation.y = mix(Math.PI / 2, .5, give);
    scan.visible = check > 1.2 && check < 2.6; scr.visible = check > 2.5; scan.position.set(visitor.position.x + .17, 1.81 + .12 * Math.sin(check * 5), visitor.position.z);
  }
  if (scn === 'small') sizes.forEach((m, i) => m.scale.setScalar(Math.max(.001, smooth(0, .5, s - i * .75))));
  if (scn === 'implant') { patient.rotation.y = -.25; const b = (t * .8) % 1; pulse.scale.setScalar(mix(.014, .06, b)); pulse.material.opacity = .45 * (1 - b); }
  if (scn === 'stairs') {
    const step = clamp(s / len * 1.12) * 7.2, h = i => .3 + i * .33;
    blocks.forEach((b, i) => { const r = smooth(i - 1.6, i - .9, step); b.scale.y = Math.max(.02, h(i) * r); b.position.y = b.scale.y / 2; });
    const place = (p, base) => { const n = Math.max(0, (step - base) / 2), i = Math.floor(n), f = smooth(.45, 1, n - i), a = base + i * 2, b = a + 2; const y = mix(h(a), h(Math.min(b, 8)), f) + Math.sin(f * Math.PI) * .35; p.position.set(-4.4 + mix(a, Math.min(b, 8), f) * 1.1, y, 0); };
    place(finder, 0); place(hider, 1);
  }
  if (scn === 'paper') {
    const heard = at(2), n = clamp((heard - .2) / 3.2) * 4; marks.forEach((m, i) => { const z = smooth(i + .55, i + .9, n); m.visible = z > 0; m.scale.setScalar(Math.max(z, .001)); });
    const i = Math.min(3, Math.floor(n)), a = marks[Math.max(0, i - 1)].position, b = marks[i].position, f = smooth(0, .5, n - i); pencil.position.set(mix(a.x, b.x, i ? f : 1), .8 + (heard < 0 || n >= 4 ? .1 : Math.sin(f * Math.PI) * .1), mix(a.z, b.z, i ? f : 1));
    const on = at(1) > .2; speaker.visible = on; sound.forEach((w, j) => { const q = (t * .6 + j / 3) % 1; w.visible = on; w.position.x = mix(-.9, -.42, q); w.scale.setScalar(mix(.05, .2, q)); w.material.opacity = Math.sin(q * Math.PI) * .8; });
  }
  if (scn === 'turn') {
    const a = at(0), b = at(1); thinker.position.set(0, 0, -.4); thinker.rotation.y = .5 * smooth(0, .8, a) - 1.05 * smooth(0, .9, b);
    doorB.children[1].rotation.y = 0; const open = smooth(.4, 2.4, at(2)); doorB.children[1].position.x = open * .62; doorB.children[1].scale.x = 1 - .85 * open; doorB.children[3].material.opacity = clamp(1 - open * 4); doorB.children[0].material = open > .02 ? LIGHT : dark; doorB.children[2].visible = open < .05;
    if (open > 0) thinker.position.z = mix(-.4, .9, open), thinker.position.x = mix(0, -1.0, open);
  }
  if (ACTS[scn]) ACTS[scn]({ t, s, len, k, at, since: (name, other = -1) => { const i = g.lines.find(i => MOVIE.lines[i].step === name); return i === undefined ? other : t - MOVIE.lines[i].start; } });
  renderer.render(scene, camera);
};
const LIGHT = new THREE.MeshBasicMaterial({ color: colour('#fff3cf') });
