// SPDX-License-Identifier: AGPL-3.0-or-later
// The scenes of the second and third video. Every scene stands in its own place, 30 m from the next (see place()).
// The cameras look towards +z, so +x is on the left of the picture. ACTS[scene] moves what moves in it.
'use strict';
const place = (n, w = 8, d = 6, wall = '#e3eaf0') => room(30 * n, w, d, wall);
const shot = (n, ...p) => p.map(([x, y, z]) => V(30 * n + x, y, z));
const show = (o, time, len = .35) => { const k = smooth(0, len, time); o.visible = k > 0; o.scale.setScalar(Math.max(k, .001)); };
const blue = '#1f5f99', green = '#2f8f6b', grey = '#6f7c88';

// A sign that always faces the camera. o: bg, fg, size (metres for one line), tail (-1 left, 0 middle, 1 right), cross
function sign(parent, lines, x, y, z, o = {}) {
  const F = 60, pad = 34, H = lines.length * F * 1.3 + pad * 1.4, probe = document.createElement('canvas').getContext('2d'); probe.font = `700 ${F}px ${FONT}`;
  const W = Math.ceil(Math.max(...lines.map(l => probe.measureText(l).width)) + pad * 2) + (o.cross ? 80 : 0), text = (W - (o.cross ? 80 : 0)) / 2, tail = o.tail === undefined ? 0 : 34;
  const map = picture(W, Math.ceil(H + tail), c => {
    c.fillStyle = o.bg || '#fff'; c.beginPath(); c.moveTo(26, 0); c.arcTo(W, 0, W, H, 26); c.arcTo(W, H, 0, H, 26); c.arcTo(0, H, 0, 0, 26); c.arcTo(0, 0, W, 0, 26); c.fill();
    if (tail) { const m = W / 2 + o.tail * W * .32; c.beginPath(); c.moveTo(m - 24, H - 2); c.lineTo(m + 24, H - 2); c.lineTo(m + o.tail * 26, H + tail); c.fill(); }
    c.fillStyle = o.fg || (o.bg ? '#fff' : '#14202b'); c.font = `700 ${F}px ${FONT}`; c.textAlign = 'center'; lines.forEach((l, i) => c.fillText(l, text, pad * .7 + F * (1.02 + i * 1.3)));
    if (o.cross) { c.fillStyle = '#d2452f'; c.beginPath(); c.arc(W - 62, H / 2, 38, 0, 7); c.fill(); c.strokeStyle = '#fff'; c.lineWidth = 11; c.lineCap = 'round'; c.beginPath(); for (const d of [-1, 1]) { c.moveTo(W - 77, H / 2 - 15 * d); c.lineTo(W - 47, H / 2 + 15 * d); } c.stroke(); }
  });
  const g = new THREE.Group(), m = new THREE.Sprite(new THREE.SpriteMaterial({ map, transparent: true, depthTest: false, depthWrite: false })), size = (o.size || .13) / (F * 1.3);
  g.position.set(x, y, z); parent.add(g); g.add(m); m.center.set(.5 + (o.tail || 0) * .3, 0); m.scale.set(W * size, (H + tail) * size, 1); m.renderOrder = 9; return g;
}
function plate(parent, w, h, x, y, z, draw, px = 500) { // a flat picture facing the camera
  const m = put(parent, new THREE.PlaneGeometry(w, h), new THREE.MeshBasicMaterial({ transparent: true, map: picture(px, Math.round(px * h / w), draw) }), x, y, z); m.rotation.y = Math.PI; m.castShadow = m.receiveShadow = false; return m;
}
function table4(parent, w, d, x = 0, z = 0) {
  box(parent, wood, w, .05, d, x, .745, z); for (const a of [-1, 1]) for (const b of [-1, 1]) rod(parent, steel, V(x + a * (w / 2 - .06), .72, z + b * (d / 2 - .06)), V(x + a * (w / 2 - .06), .02, z + b * (d / 2 - .06)), .02);
}
// The thing that was made: a flower pot with a small device that tells when the soil is dry
function flowerpot(parent, x, y, z, scale = 1.5) {
  const g = new THREE.Group(); g.position.set(x, y, z); g.scale.setScalar(scale); parent.add(g);
  put(g, new THREE.CylinderGeometry(.12, .085, .17, 40), mat('#c2694a'), 0, .085, 0); put(g, new THREE.CylinderGeometry(.128, .128, .03, 40), mat('#b45d40'), 0, .165, 0); put(g, new THREE.CylinderGeometry(.112, .112, .01, 40), mat('#5b4334'), 0, .178, 0);
  const leafMat = mat('#4d9a4a'), stem = new THREE.Group(); stem.position.set(0, .18, .02); g.add(stem); rod(stem, mat('#5d8f45'), V(0, 0, 0), V(0, .21, 0), .008);
  const leaves = [0, 1, 2, 3, 4, 5, 6].map(i => { const a = new THREE.Group(); a.position.y = .06 + i * .024; a.rotation.y = i * 2.4; stem.add(a); const b = new THREE.Group(); a.add(b); const l = ball(b, leafMat, 1, 0, 0, .085); l.scale.set(.034, .007, .085); return b; });
  const device = new THREE.Group(); device.position.set(.045, .17, -.075); g.add(device); rod(device, steel, V(0, -.03, 0), V(0, .09, 0), .006); box(device, white, .115, .08, .03, 0, .13, 0);
  const face = plate(device, .098, .062, 0, .13, -.0165, (c, w, h) => { c.fillStyle = '#123a2c'; c.fillRect(0, 0, w, h); c.fillStyle = '#7df0b4'; c.font = `700 ${h * .5}px ${FONT}`; c.textAlign = 'center'; c.fillText('水やり', w / 2, h * .68); }, 260);
  ball(device, bud, .009, .045, .178, 0);
  g.set = (dry, made) => { leaves.forEach((b, i) => { b.rotation.x = mix(-.55, .95, dry) + (i % 3) * .08; }); leafMat.color.copy(colour('#4d9a4a')).lerp(colour('#a8974c'), dry); show(device, made === true ? 9 : made); }; g.set(0, true); g.face = face; return g;
}
function laptop(parent, x, y, z, ry, text = 'AI') { // ry 0: the screen looks at the camera (-z)
  const g = new THREE.Group(); g.position.set(x, y, z); g.rotation.y = ry; parent.add(g); box(g, steel, .36, .015, .25, 0, .008, -.02);
  const lid = new THREE.Group(); lid.position.set(0, .015, .1); lid.rotation.x = .3; g.add(lid); box(lid, steel, .36, .24, .012, 0, .12, 0);
  plate(lid, .335, .21, 0, .122, -.0075, (c, w, h) => { c.fillStyle = '#0d3557'; c.fillRect(0, 0, w, h); c.fillStyle = '#fff'; c.font = `700 ${h * .5}px ${FONT}`; c.textAlign = 'center'; c.fillText(text, w / 2, h * .67); }, 340); return g;
}
function book(parent, x, y, z, hex, title, w = .3) { const g = new THREE.Group(); g.position.set(x, y, z); parent.add(g); box(g, mat(hex), w, .055, .2, 0, .0275, 0); box(g, white, w - .01, .04, .01, 0, .0275, .098); plate(g, w * .6, .045, 0, .0275, -.1015, (c, W, H) => { c.fillStyle = '#fff'; c.font = `700 ${H * .85}px ${FONT}`; c.textAlign = 'center'; c.fillText(title, W / 2, H * .82); }, 300); return g; }
function reach(p, hex, s, elbow, hand, up = .42) { const m = mat(hex); rod(p, m, V(s * .19, 1.06 + up, 0), V(...elbow), .045); rod(p, skin, V(...elbow), V(...hand), .034); }
const left = -Math.PI / 2, right = Math.PI / 2; // which way a person has to turn to look along -x or +x
const seated = (g, x, z, turn, o) => { const p = person(o); p.position.set(x, 0, z); p.rotation.y = turn; g.add(p); return p; };
const standing = (g, x, z, turn, o) => seated(g, x, z, turn, { standing: true, ...o });
const student = { shirt: '#e08a3c' }, teacher = { shirt: '#37485b', trousers: '#27323f', hair: '#6b6b6b' };
const breathe = (p, t, n = 0, down = .1) => { p.head.rotation.x = down + .05 * Math.sin(t * 1.3 + n); p.head.rotation.y = .08 * Math.sin(t * .6 + n * 2); };
const nod = (p, t, on) => { p.head.rotation.x = .08 + on * .16 * Math.max(0, Math.sin(t * 5)); };
function walk(p, t, on = 1) { p.legs.forEach((l, i) => { l.rotation.x = (i ? -1 : 1) * .42 * Math.sin(t * 6) * on; }); }

// ---- 2: the paper again, answered at once ----
SHOTS.paper2 = [V(149.35, 2.6, 1.55), V(149.95, .8, .05), V(149.4, 2.35, 1.2), V(150.12, .8, .1)];
ACTS.paper2 = ({ t, s }) => {
  const n = clamp((s - .8) / 2.6) * 4; marks.forEach((m, i) => show(m, n - i - .5, .4)); speaker.visible = true;
  const i = Math.min(3, Math.floor(n)), a = marks[Math.max(0, i - 1)].position, b = marks[i].position, f = i ? smooth(0, .5, n - i) : 1; pencil.position.set(mix(a.x, b.x, f), .8 + (n >= 4 ? .1 : Math.sin(f * Math.PI) * .1), mix(a.z, b.z, f));
  sound.forEach((w, j) => { const q = (t * .6 + j / 3) % 1; w.visible = true; w.position.x = mix(-.9, -.42, q); w.scale.setScalar(mix(.05, .2, q)); w.material.opacity = Math.sin(q * Math.PI) * .8; });
};

// ---- making something ----
const shop7 = place(7); table4(shop7, 1.75, .85); const maker = seated(shop7, 1.1, 0, left, student), pot7 = flowerpot(shop7, -.42, .77, -.05, 1.7), pc7 = laptop(shop7, .27, .77, -.12, -.4);
const books7 = [['#3c6fa3', '植物'], ['#b9665a', '電子工作'], ['#6d9a72', '図鑑']].map(([c, n], i) => book(shop7, .04 + i * .012, .77 + i * .056, .28, c, n, .32));
const trouble7 = sign(shop7, ['水やりを、忘れる'], -.42, 1.62, 0, { bg: blue, tail: 0 }), done7 = sign(shop7, ['乾いたら、知らせる'], -.42, 1.62, 0, { bg: green, tail: 0 });
SHOTS.workshop = shot(7, [.35, 1.95, -3.5], [.15, .98, 0], [0, 1.65, -2.7], [.05, 1.12, 0]);
ACTS.workshop = ({ t, since }) => {
  const make = since('make'), b = since('books', 9), tr = since('trouble', 0); books7.forEach((x, i) => show(x, b - .2 - i * .25)); show(pc7, b - .1);
  show(trouble7, make > .2 ? 0 : tr - .3); show(done7, make - 1.9); pot7.set(1 - smooth(1.7, 3.2, make), make - .9); breathe(maker, t, 0, .22);
};

// ---- what is handed in: the thing, and how it came about ----
const log8 = place(8); table4(log8, 3.3, .9); const pot8 = flowerpot(log8, -1.15, .77, 0, 1.9);
const cards8 = [['頼んだこと', '乾いたら、知らせて', blue], ['困ったこと', '一日中、鳴る', '#b5532f'], ['直したこと', '朝だけ、知らせる', green]].map(([a, b, c], i) => {
  const g = new THREE.Group(); g.position.set(1.15 - i * .75, .77, .05); log8.add(g); box(g, white, .68, .46, .02, 0, .24, .012);
  plate(g, .66, .44, 0, .24, -.001, (x, w, h) => { x.fillStyle = '#fff'; x.fillRect(0, 0, w, h); x.fillStyle = c; x.fillRect(0, 0, w, h * .4); x.fillStyle = '#fff'; x.textAlign = 'center'; x.font = `700 74px ${FONT}`; x.fillText(`${i + 1} ${a}`, w / 2, h * .28); x.fillStyle = '#14202b'; x.font = `700 62px ${FONT}`; x.fillText(b, w / 2, h * .77); }, 640); return g;
});
SHOTS.log = shot(8, [-.75, 1.6, -2.6], [-.8, 1.02, 0], [0, 1.6, -3.3], [0, .98, 0]);
ACTS.log = ({ since }) => { cards8.forEach((c, i) => show(c, since('cards') - .1 - i * .8)); };

// ---- explaining it to the teacher; three pairs with three different things ----
const talk9 = place(9, 14, 9), pairs = [0, 3.4, -3.4].map((x, i) => { const g = new THREE.Group(); g.position.set(x, 0, i ? .9 : 0); talk9.add(g); table4(g, 1.5, .8); return { g, a: seated(g, .98, 0, left, { shirt: ['#e08a3c', '#6d9a72', '#7d6a9c'][i], hair: ['#2b2320', '#5a3d2a', '#1d1a19'][i] }), b: seated(g, -.98, 0, right, { ...teacher, hair: ['#6b6b6b', '#8a8a8a', '#3b2c25'][i] }) }; });
flowerpot(pairs[0].g, 0, .77, 0, 1.6);
{ const g = pairs[1].g, w = mat('#e2c08c'), r = mat('#a4553f'); box(g, w, .26, .24, .24, 0, .89, 0); for (const s of [-1, 1]) { const x = box(g, r, .23, .02, .32, s * .085, 1.07, 0); x.rotation.z = -s * .7; } const h = put(g, new THREE.CylinderGeometry(.045, .045, .02, 28), dark, 0, .91, -.121); h.rotation.x = Math.PI / 2; rod(g, wood, V(0, .84, -.12), V(0, .84, -.19), .008); }
{ const g = pairs[2].g, c = mat('#4f86b8'); box(g, c, .4, .05, .24, 0, .88, 0); box(g, c, .02, .14, .24, .2, .95, 0); box(g, c, .02, .14, .24, -.2, .95, 0); box(g, c, .4, .14, .02, 0, .95, .12); for (const a of [-.13, .13]) for (const b of [-.13, .13]) { const w = put(g, new THREE.CylinderGeometry(.055, .055, .03, 28), dark, a, .825, b); w.rotation.x = Math.PI / 2; } rod(g, steel, V(.2, .95, 0), V(.38, 1.2, 0), .01); }
const why9 = sign(pairs[0].g, ['なぜ、この形に？'], -.85, 1.66, 0, { bg: blue, tail: 1 }), change9 = sign(pairs[0].g, ['ここを、変えたら？'], -.85, 1.66, 0, { bg: blue, tail: 1 });
const answer9 = sign(pairs[0].g, ['土が見えるように、', '細くしました'], .85, 1.66, 0, { bg: green, tail: -1 });
const kinds9 = [['水やり'], ['鳥の巣箱'], ['荷物運び']].map((l, i) => sign(pairs[i].g, l, 0, 1.55, 0, { bg: green, tail: 0, size: .2 }));
const ring9 = put(pairs[0].g, new THREE.TorusGeometry(.13, .009, 12, 48), red, .07, 1.25, -.14);
SHOTS.talk = shot(9, [.25, 1.8, -3.6], [0, 1.2, 0], [0, 1.6, -3.0], [0, 1.28, 0]); SHOTS.talks = shot(9, [0, 2.0, -5.2], [0, 1.1, .4], [0, 2.5, -6.6], [0, 1.1, .4]);
ACTS.talk = ({ t, since }) => {
  const w = since('why'), c = since('change'), a = since('answer'); kinds9.forEach(x => { x.visible = false; }); show(why9, c > 0 ? 0 : w - .1); show(change9, a > 0 && c > 0 ? 0 : c - .1); show(answer9, a - .3); ring9.visible = c > .4 && a < 0;
  pairs.forEach((p, i) => { breathe(p.a, t, i); breathe(p.b, t, i + 3); }); if (a > .5) nod(pairs[0].b, t, 1);
};
ACTS.talks = ({ t, s }) => { for (const x of [why9, change9, answer9, ring9]) x.visible = false; kinds9.forEach((x, i) => show(x, s - .5 - i * .5)); pairs.forEach((p, i) => { breathe(p.a, t, i); nod(p.b, t + i, .6); }); };

// ---- it takes time ----
const queue10 = place(10, 14, 7); table4(queue10, 1.5, .8, -2, 0); seated(queue10, -1.02, 0, left, { shirt: '#6d9a72' }); const ask10 = seated(queue10, -2.98, 0, right, teacher); flowerpot(queue10, -2, .77, 0, 1.4);
const line10 = [0, 1, 2, 3, 4, 5].map(i => standing(queue10, .1 + i * .68, 0, left, { shirt: shirts[(i * 3 + 1) % 8], hair: hairs[i % 4], glasses: i === 2 }));
const clock10 = new THREE.Group(); clock10.position.set(-.8, 2.6, 3.4); queue10.add(clock10); put(clock10, new THREE.CylinderGeometry(.52, .52, .05, 64), dark).rotation.x = Math.PI / 2; put(clock10, new THREE.CylinderGeometry(.47, .47, .06, 64), white).rotation.x = Math.PI / 2;
for (let i = 0; i < 12; i++) { const a = i * Math.PI / 6; ball(clock10, dark, .018, Math.sin(a) * .4, Math.cos(a) * .4, -.03); } const hands10 = [[.24, .02], [.37, .013]].map(([l, r]) => { const g = new THREE.Group(); clock10.add(g); rod(g, dark, V(0, 0, -.045), V(0, l, -.045), r); return g; });
SHOTS.queue = shot(10, [-.6, 1.8, -5.0], [-.8, 1.25, 0], [.35, 2.0, -6.2], [.15, 1.3, 0]);
ACTS.queue = ({ t, s }) => { hands10[1].rotation.z = s * 2.6; hands10[0].rotation.z = -1 + s * 2.6 / 12; breathe(ask10, t); line10.forEach((p, i) => { p.head.rotation.set(.05, .5 * Math.sin(t * .8 + i * 1.7), .06 * Math.sin(t + i)); }); };

// ---- two teachers, two marks ----
const score11 = place(11); table4(score11, 2.6, .8, 0, .1); const judges = [.75, -.75].map((x, i) => seated(score11, x, 1.02, Math.PI, { ...teacher, shirt: ['#37485b', '#6b5a7a'][i], hair: ['#6b6b6b', '#3b2c25'][i], glasses: !i })); flowerpot(score11, 0, .77, 0, 1.6);
const marks11 = [['8点', blue], ['6点', '#b5532f']].map(([a, c], i) => sign(score11, [a], judges[i].position.x, 1.66, 1, { bg: c, tail: 0, size: .24 }));
SHOTS.score = shot(11, [.5, 1.75, -3.4], [0, 1.3, .5], [0, 1.6, -3.0], [0, 1.32, .5]);
ACTS.score = ({ t, s }) => { marks11.forEach((m, i) => show(m, s - .8 - i * .9)); judges.forEach((p, i) => { breathe(p, t, i, .2); p.head.rotation.y = (i ? 1 : -1) * .3; }); };

// ---- the two kinds of examination ----
const lanes12 = place(12, 16, 12, null), sets12 = [1.45, -1.45].map((x, i) => { const g = new THREE.Group(); g.position.set(x, 0, .4); g.rotation.y = Math.PI; lanes12.add(g); box(lanes12, mat(['#a9c4de', '#a9d3bf'][i]), 2.5, .02, 9, x, .01, 0); const p = person(i ? student : { shirt: '#e08a3c' }); g.add(p); desk(g, 0, 0); g.p = p; return g; });
const guard12 = standing(lanes12, 2.95, .9, Math.PI * .85, teacher); laptop(sets12[1], .2, .77, .56, Math.PI + .35); flowerpot(lanes12, -1.75, .77, -.1, 1.15).rotation.y = 0;
const signs12 = [['AIなし', '本人の力を確かめる'], ['AIも使う', '作る力を見る']].map((l, i) => sign(lanes12, l, [1.45, -1.45][i], 1.7, .4, { bg: [blue, green][i], size: .19 })), see12 = sign(lanes12, ['本人の力が、見える'], 0, .28, -1.3, { bg: '#d2703a', size: .22 });
SHOTS.lanes = shot(12, [.5, 2.1, -5.4], [0, 1.25, 0], [0, 1.9, -4.6], [0, 1.15, 0]);
ACTS.lanes = ({ t, since }) => { show(signs12[0], since('without') - .1); show(signs12[1], since('with') - .1); show(see12, since('see') - .3); sets12.forEach((g, i) => breathe(g.p, t, i, .25)); breathe(guard12, t, 2, .15); };

// ---- on the way to work ----
const road13 = place(13, 26, 40, null); road13.children[0].material = mat('#a9c48d'); box(road13, mat('#c9ced3'), 2.4, .02, 40, 0, .01, 0);
const front = picture(600, 800, (c, w, h) => { c.fillStyle = '#e8edf2'; c.fillRect(0, 0, w, h); for (let y = 0; y < 5; y++) for (let x = 0; x < 4; x++) { c.fillStyle = (x * 7 + y * 3) % 5 ? '#6fa3cc' : '#ffe39a'; c.fillRect(50 + x * 130, 160 + y * 100, 90, 66); } c.fillStyle = '#0a2645'; c.fillRect(170, 30, 260, 96); c.fillStyle = '#fff'; c.font = `700 74px ${FONT}`; c.textAlign = 'center'; c.fillText('会社', 300, 104); c.fillStyle = '#38475a'; c.fillRect(240, 680, 120, 120); });
box(road13, mat('#d5dde5'), 5, 5.2, 3, 0, 2.6, 12); const wall13 = put(road13, new THREE.PlaneGeometry(5, 5.2), new THREE.MeshStandardMaterial({ map: front, roughness: .9 }), 0, 2.6, 10.49); wall13.rotation.y = Math.PI;
for (const [x, z, r] of [[-3, 2, .9], [3.1, 4, 1], [-3.6, 7, 1.1], [4.4, 8.5, 1.2], [-5.6, 10, 1.3], [6.5, 11, 1.3]]) { rod(road13, mat('#8a6444'), V(x, 0, z), V(x, 1.1 * r, z), .09); ball(road13, mat('#5d9a5a'), .75 * r, x, 1.7 * r, z); }
const goer = standing(road13, 0, 0, 0, { ...student, arms: true }), pot13 = flowerpot(goer, 0, 1.02, .36, .9); for (const s of [-1, 1]) reach(goer, '#e08a3c', s, [s * .27, 1.2, .12], [s * .1, 1.08, .34]);
SHOTS.road = shot(13, [1.7, 1.9, -5.4], [.1, 1.5, 1], [1.2, 2.0, -2.6], [0, 1.9, 5]);
ACTS.road = ({ t, s, len }) => { goer.position.set(-.1, Math.abs(Math.sin(t * 6)) * .02, mix(-1.6, 3.4, s / len)); walk(goer, t); };

// ---- 3: the office ----
const office14 = place(14, 12, 9), workers = []; for (let r = 0; r < 2; r++) for (let c = 0; c < 4; c++) { const g = new THREE.Group(); g.position.set([3.1, 1.45, -1.45, -3.1][c], 0, .5 + r * 1.9); g.rotation.y = Math.PI; office14.add(g); const p = person({ shirt: ['#5b7fa6', '#c9d1d8', '#6d9a72', '#7d6a9c'][(r + c) % 4], hair: hairs[(r * 3 + c) % 4], glasses: (r + c) % 3 === 1 }); g.add(p); desk(g, 0, 0); const pile = box(g, white, .22, 1, .3, .23, .77, .52); workers.push({ g, p, pile, n: r * 4 + c }); }
const ai14 = new THREE.Group(); ai14.position.set(0, 0, .3); office14.add(ai14); box(ai14, mat('#123f66'), .8, 1.5, .5, 0, .75, 0); plate(ai14, .66, .5, 0, 1.12, -.26, (c, w, h) => { c.fillStyle = '#0a2645'; c.fillRect(0, 0, w, h); c.fillStyle = '#6fd0ff'; c.font = `700 250px ${FONT}`; c.textAlign = 'center'; c.fillText('AI', w / 2, h * .72); });
const heaps = [.62, -.62].map(x => box(ai14, white, .26, 1, .34, x, 0, -.1)), flying = [...Array(12).keys()].map(() => { const m = put(ai14, new THREE.PlaneGeometry(.21, .297), new THREE.MeshStandardMaterial({ color: 0xffffff, side: THREE.DoubleSide })); return m; });
const ask14 = [1, 2, 4, 7].map(i => sign(office14, ['？'], workers[i].g.position.x, 1.58, workers[i].g.position.z, { bg: '#d2703a', size: .22 }));
SHOTS.office = shot(14, [1.6, 2.3, -4.6], [.3, .95, .8], [-.6, 1.95, -3.9], [-.1, 1.0, .8]); SHOTS.office_ai = shot(14, [-.7, 1.9, -3.6], [0, 1.0, .5], [0, 2.1, -4.7], [0, 1.1, .5]);
const piles = (height) => workers.forEach(w => { const h = height(w.n); w.pile.scale.y = h; w.pile.position.y = .77 + h / 2; });
ACTS.office = ({ t, since }) => { ai14.visible = false; ask14.forEach(a => { a.visible = false; }); const w = Math.max(0, since('work')); piles(n => .02 + .022 * w * (.7 + (n % 3) * .2)); workers.forEach(({ p, n }) => breathe(p, t, n, .3)); };
ACTS.office_ai = ({ t, s, since }) => {
  ai14.visible = true; piles(() => .16); const h = .03 + 1.5 * smooth(0, 6, s); heaps.forEach(b => { b.scale.y = h; b.position.y = h / 2; });
  flying.forEach((m, i) => { const q = (t * 1.5 + i / 12) % 1, x = i % 2 ? .62 : -.62; m.position.set(x * q, mix(1.5, h, q) + Math.sin(q * Math.PI) * .55, -.1); m.rotation.set(-Math.PI / 2 + Math.sin(q * 9) * .4 * (1 - q), 0, q * 3 * (1 - q)); });
  const a = since('ask'); ask14.forEach((x, i) => show(x, a - .2 - i * .15)); workers.forEach(({ g, p, n }) => { const to = Math.atan2(g.position.x, g.position.z - .3); p.head.rotation.set(.05, clamp(to, -1, 1) * smooth(.2, 1, s) , .03 * Math.sin(t + n)); });
};

// ---- choosing what to make ----
const decide15 = place(15); box(decide15, dark, 3.7, 1.5, .05, 0, 1.7, 2.9); box(decide15, white, 3.6, 1.4, .06, 0, 1.7, 2.88);
const cards15 = [[['はやって', 'いる物'], grey], [['AIが', '勧める物'], grey], [['困っている人が', 'いる物'], green]].map(([l, c], i) => plate(decide15, 1.0, .72, 1.12 - i * 1.12, 1.72, 2.8, (x, w, h) => { x.fillStyle = c; x.fillRect(0, 0, w, h); x.fillStyle = '#fff'; x.textAlign = 'center'; x.font = `700 ${i === 2 ? 66 : 78}px ${FONT}`; l.forEach((a, j) => x.fillText(a, w / 2, h * (.44 + j * .28))); }));
const chooser = standing(decide15, -1.3, .9, 0, { ...student, arms: true }); reach(chooser, '#e08a3c', -1, [-.27, 1.2, .02], [-.25, .98, .1]); const pointing = new THREE.Group(); chooser.add(pointing); reach(pointing, '#e08a3c', 1, [.27, 1.42, .22], [.24, 1.56, .46]);
const lower = new THREE.Group(); chooser.add(lower); reach(lower, '#e08a3c', 1, [.27, 1.2, .02], [.25, .98, .1]);
SHOTS.decide = shot(15, [.9, 1.75, -2.6], [.05, 1.5, 2], [.5, 1.75, -2.3], [-.15, 1.55, 2]);
ACTS.decide = ({ s }) => { const p = smooth(2, 2.7, s); cards15.forEach((c, i) => { c.scale.setScalar(i === 2 ? 1 + .16 * p : 1 - .1 * p); c.position.z = i === 2 ? 2.8 - .1 * p : 2.8; c.material.opacity = i === 2 ? 1 : 1 - .55 * p; }); pointing.visible = p > .3; lower.visible = !pointing.visible; chooser.head.rotation.y = mix(.3 + .3 * Math.sin(s * 1.6), .1, p); };

// ---- the baker knows ----
const shop16 = place(16); box(shop16, mat('#d9b98a'), 2.7, .92, .6, -.2, .46, 0); box(shop16, wood, 2.8, .04, .7, -.2, .94, 0); box(shop16, wood, 2.6, .05, .35, -.2, 1.75, 2.8); box(shop16, wood, 2.6, .05, .35, -.2, 1.25, 2.8);
const loaf = (g, x, y, z, s = 1) => { const b = ball(g, mat('#c98a45'), .085 * s, x, y + .05 * s, z); b.scale.set(1.45, .75, 1); return b; };
for (let i = 0; i < 7; i++) { loaf(shop16, .9 - i * .32, .96, -.1); loaf(shop16, .9 - i * .32, .96, .15); if (i < 6) { loaf(shop16, .75 - i * .36, 1.78, 2.75); loaf(shop16, .75 - i * .36, 1.28, 2.75); } }
const baker = standing(shop16, -.55, .75, Math.PI, { shirt: '#f3f4f5', hair: '#5a3d2a' }); box(baker, mat('#b9665a'), .3, .62, .02, 0, 1.12, .15); put(baker.head, new THREE.CylinderGeometry(.135, .12, .15, 32), white, 0, .3, -.02); const hat = ball(baker.head, white, .15, 0, .38, -.02); hat.scale.y = .55;
const helper = standing(shop16, 1.55, .1, left, { ...student, arms: true }); for (const s of [-1, 1]) reach(helper, '#e08a3c', s, [s * .26, 1.22, .08], [s * .08, 1.22, .32]); box(helper, white, .2, .02, .26, 0, 1.26, .36).rotation.x = -.5;
const says16 = sign(shop16, ['夕方に、いつも余ります'], -.55, 2.18, .7, { bg: '#b5532f', tail: 0 }), plan16 = sign(shop16, ['取り置きを、', '作りましょう'], 1.5, 2.02, .1, { bg: green, tail: 0 });
SHOTS.shop = shot(16, [.9, 1.9, -4.5], [.3, 1.4, .3], [.6, 1.8, -4.1], [.3, 1.5, .3]);
ACTS.shop = ({ t, s }) => { show(says16, s - .5); show(plan16, s - 2.6); nod(baker, t, s < 2.4 ? 1 : 0); breathe(helper, t, 1, s < 2.4 ? .05 : .15); };

// ---- the field: what the screen says, and what the soil says ----
const field17 = place(17, 29, 40, null); field17.children[0].material = mat('#9a7350'); const leaf = mat('#5a9c4c'), soil = mat('#84603f');
for (let r = -5; r <= 5; r++) { if (!r) { /* the row that is looked at is drawn with the others */ } const m = put(field17, new THREE.CylinderGeometry(.32, .32, 14, 28), soil, r * 1.15, -.1, 4); m.rotation.x = Math.PI / 2; m.scale.x = 1.1; for (let i = 0; i < 11; i++) { if (!r && i === 0) continue; const x = r * 1.15, z = -1.6 + i * 1.0; for (let l = 0; l < 6; l++) { const h = new THREE.Group(); h.position.set(x, .2, z); h.rotation.y = l * 1.05 + r; field17.add(h); const b = ball(h, leaf, 1, 0, .1, .13); b.scale.set(.075, .015, .16); b.rotation.x = -.65; } } }
const farmer = standing(field17, -1.05 + .47, -1.55, right + .15, { shirt: '#5b7fa6', trousers: '#4a5a44', arms: true }); for (const s of [-1, 1]) reach(farmer, '#5b7fa6', s, [s * .27, 1.2, .08], [s * .13, 1.24, .32]); const tablet = box(farmer, dark, .34, .24, .02, 0, 1.33, .36); tablet.rotation.x = -.35;
const brim = put(farmer.head, new THREE.CylinderGeometry(.25, .27, .015, 40), mat('#e3c584'), 0, .235, 0), crown = put(farmer.head, new THREE.CylinderGeometry(.12, .15, .1, 40), mat('#e3c584'), 0, .28, 0); brim.rotation.x = crown.rotation.x = -.06;
const spade = new THREE.Group(); field17.add(spade); rod(spade, wood, V(0, .25, 0), V(0, 1.05, 0), .017); rod(spade, wood, V(-.07, 1.05, 0), V(.07, 1.05, 0), .015); box(spade, steel, .17, .27, .014, 0, .13, 0);
const crumbs = [...Array(26).keys()].map(i => { const a = rnd() * 6.3, d = Math.sqrt(rnd()) * .24, b = put(field17, new THREE.DodecahedronGeometry(.02 + rnd() * .032), mat(['#d8bd94', '#caa97a', '#e2cba6'][i % 3]), .42 + Math.cos(a) * d, .2 + (.24 - d) * .4, -1.75 + Math.sin(a) * d); b.rotation.set(rnd() * 3, rnd() * 3, 0); return b; });
const ai17 = sign(field17, ['AI「水は、足りています」'], -.12, 1.6, -1.5, { bg: blue, tail: 1 }), dry17 = sign(field17, ['掘ると、乾いている'], .62, .62, -1.75, { bg: '#b5532f', tail: 0 });
SHOTS.field = shot(17, [.6, 1.9, -5.4], [.15, 1.15, -1], [.55, 1.5, -4.9], [.15, 1.1, -1.5]);
ACTS.field = ({ t, s }) => { show(ai17, s - .9); const d = smooth(2.4, 3.1, s); spade.position.set(.2, mix(.42, .1, d), -1.75); spade.rotation.z = -.12 * d; crumbs.forEach((c, i) => show(c, s - 3 - (i % 8) * .06)); show(dry17, s - 3.7); farmer.head.rotation.set(mix(.25, .42, d), .1 * Math.sin(t), 0); };

// ---- explaining at work ----
const meet18 = place(18, 9, 7); table4(meet18, 2.4, .95, -.2, 0); const sitters = [[.4, 1, Math.PI, '#5b7fa6'], [-.7, 1, Math.PI, '#6d9a72'], [-1.72, 0, right, '#7d6a9c']].map(([x, z, r, c], i) => seated(meet18, x, z, r, { shirt: c, hair: hairs[i], glasses: i === 1 })); flowerpot(meet18, .15, .77, -.1, 1.6);
const speaker18 = standing(meet18, 1.55, -.05, left, { ...student, arms: true }); reach(speaker18, '#e08a3c', 1, [.27, 1.2, .02], [.25, .98, .1]); reach(speaker18, '#e08a3c', -1, [-.26, 1.25, .2], [-.16, 1.3, .46]);
const bad18 = sign(meet18, ['AIが、そう言ったので'], 1.45, 1.98, 0, { bg: grey, tail: -1, cross: true }), good18 = sign(meet18, ['自分で確かめて、', 'こう決めました'], 1.45, 1.98, 0, { bg: green, tail: -1 });
SHOTS.explain = shot(18, [.7, 2.0, -4.3], [.05, 1.25, .2], [.3, 1.85, -4.3], [.05, 1.46, .2]);
ACTS.explain = ({ t, since }) => { const b = since('bad'), g = since('good'); show(bad18, g > 0 ? 0 : b - .2); show(good18, g - .2); breathe(speaker18, t, 0, .05); sitters.forEach((p, i) => { const base = i === 2 ? 0 : [-.5, -.75][i]; p.head.rotation.set(.02, base, 0); if (b > 1 && g < 0) p.head.rotation.y += .22 * Math.sin(t * 6 + i); if (g > .8) p.head.rotation.x = .04 + .15 * Math.max(0, Math.sin(t * 5 + i)); }); };

// ---- what one has to know ----
const learn19 = place(19); table4(learn19, 1.75, .85); const learner = seated(learn19, 1.1, 0, left, student), pc19 = laptop(learn19, -.4, .77, 0, -.3);
const books19 = [['#3c6fa3', '理科'], ['#b9665a', '歴史'], ['#6d9a72', '国語'], ['#d0a552', '数学']].map(([c, n], i) => book(learn19, .24 - (i % 2) * .02, .77 + i * .056, .1, c, n, .32));
const wrong19 = sign(learn19, ['AI「クジラは、魚です」'], -.4, 1.2, 0, { bg: blue, tail: 0 }), right19 = sign(learn19, ['ほ乳類の、はず'], .95, 1.66, 0, { bg: green, tail: 0 });
SHOTS.learn = shot(19, [.5, 1.95, -3.6], [.15, 1.05, 0], [.1, 1.65, -2.9], [.15, 1.2, 0]);
ACTS.learn = ({ t, since }) => { const w = since('wrong'); books19.forEach((b, i) => show(b, since('facts') - .2 - i * .35)); show(wrong19, w - .2); show(right19, w - 1.9); breathe(learner, t, 0, w > 1.7 ? .02 : .2); };

// ---- your turn ----
const you20 = place(20); table4(you20, 2.6, .9); const things = [[.9, g => flowerpot(g, 0, 0, 0, 1.4)], [.32, g => { for (const [x, z, y] of [[-.1, 0, 0], [.1, 0, 0], [0, .02, .1]]) loaf(g, x, y, z, 1); }], [-.95, g => { box(g, mat('#e2c08c'), .3, .22, .26, 0, .11, 0); for (const s of [-1, 1]) box(g, mat('#a4553f'), .24, .02, .34, s * .09, .27, 0).rotation.z = -s * .62; box(g, dark, .07, .12, .01, 0, .06, -.131); }]].map(([x, f]) => { const g = new THREE.Group(); g.position.set(x, .77, .05); you20.add(g); f(g); return g; });
const dish = put(you20, new THREE.CylinderGeometry(.2, .16, .02, 48), white, -.32, .78, 0), light20 = put(you20, new THREE.CylinderGeometry(.06, .24, 1.9, 48, 1, true), new THREE.MeshBasicMaterial({ color: colour('#ffd97a'), transparent: true, opacity: .3, side: THREE.DoubleSide, depthWrite: false }), -.32, 1.72, 0); light20.castShadow = light20.receiveShadow = false;
const yours = sign(you20, ['あなたが、作る物'], -.32, 1.12, 0, { bg: '#d2703a', tail: 0, size: .15 });
SHOTS.you = shot(20, [.3, 1.75, -3.3], [0, 1.0, 0], [-.25, 1.45, -2.1], [-.25, 1.02, 0]);
ACTS.you = ({ s }) => { things.forEach((g, i) => show(g, s - .2 - i * .3)); light20.material.opacity = .3 * smooth(1.2, 2, s); show(yours, s - 1.7); };

const READY = true;
