import * as THREE from 'three';
import { RoomEnvironment } from 'three/addons/environments/RoomEnvironment.js';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import * as build from './scenes.js';

const [evidence, ci] = await Promise.all(['evidence.json', 'ci.json'].map(f => fetch(f).then(r => r.json())));
await Promise.all(['500 40px "JetBrains Mono"', '300 40px Fraunces', 'italic 300 40px Fraunces', '400 16px "Instrument Sans"'].map(f => document.fonts.load(f)));
const $ = s => document.querySelector(s), esc = s => s.replaceAll('&', '&amp;').replaceAll('<', '&lt;');
const { ease } = build, runs = (ci.tests * ci.environments.length).toLocaleString('en');
const pair = (a, la, b, lb) => `<div class="pair"><div><b class="lost">${a}</b><span>${la}</span></div><div><b class="gold">${b}</b><span>${lb}</span></div></div>`;
const revenue = evidence.rules[0], num = s => parseFloat(s.replaceAll(',', '')), share = Math.round(100 * (1 - num(revenue.silent) / num(revenue.explicit)));

const report = evidence.output.sales;
function typed(u) {
  const code = 'import unsilent.auto\n\n$ python sales.py\n', all = code + '\n' + report, n = Math.floor(ease(u, 0, 0.12) * code.length + ease(u, 0.16, 0.72) * (all.length - code.length));
  return esc(all.slice(0, n)).replace(/^(  \S+:\d+  )(\w+)/gm, '$1<span class="lost">$2</span>').replace(/Fix:/g, '<span class="gold">Fix:</span>').replace(/^(import unsilent.auto|\$ python sales.py)/gm, '<span class="gold">$1</span>') + '<span class="caret">_</span>' + `<span style="visibility:hidden">${esc(all.slice(n))}</span>`;
}

const CHAPTERS = [
  { id: 'groupby', seconds: 8, html: () => `<h2>A groupby that <em>mislaid</em> ${share}% of revenue</h2><p>${evidence.cities.missing} orders had no city. pandas excluded them, returned an immaculate table, and never mentioned it.</p>${pair(revenue.silent, 'what the table adds up to', revenue.explicit, 'what was actually sold')}` },
  { id: 'errors', seconds: 7, html: () => `<h2>pandas blames one value. <em>Three</em> are broken.</h2><p>unsilent finishes the inspection: every offending row, what each one will become, and a fix it has already run against your column.</p>` },
  { id: 'memory', seconds: 8, html: () => `<h2>The merge that would have <em>killed</em> your kernel</h2><p>One placeholder key, 300,000 rows on either side: 90 billion rows out. unsilent counts the keys first and declines to start.</p>` },
  { id: 'sixteen', seconds: 16, html(u, s) { const r = evidence.rules[s.at(u).i]; return `<h2>Sixteen defaults worth <em>arguing</em> about</h2><p><code>${r.rule}</code><br>${esc(r.unit)}</p>${pair(r.silent, 'by default', r.explicit, 'made explicit')}`; } },
  { id: 'exact', seconds: 7, html: () => `<h2>${evidence.exact} of ${evidence.merges.length} merges sized <em>to the row</em></h2><p>Random keys, random sizes, four join types. Each prediction was made before the merge ran, then checked against what pandas returned. A single miss would sit off the diagonal.</p><ul class="envs row">${[['inner', '#5d8bff'], ['left', '#f0bd5c'], ['right', '#eae6f2'], ['outer', '#ff6478']].map(([k, c]) => `<li><i style="background:${c}"></i>${k}</li>`).join('')}</ul>` },
  { id: 'proof', seconds: 7, html: () => `<h2>${runs} test runs, <em>not one</em> failure</h2><p>${ci.tests} tests in ${ci.environments.length} environments. One bead for every test that passed.</p><ul class="envs">${ci.environments.map(e => `<li><i style="background:${e.startsWith('Win') ? '#b492ff' : e.startsWith('mac') ? '#f2ead8' : '#5d8bff'}"></i>${e}</li>`).join('')}</ul>` },
  { id: 'report', seconds: 9, wide: true, html: u => `<div class="sheet"><pre>${typed(u)}</pre></div>` },
];

const capture = location.search.includes('capture');
const renderer = new THREE.WebGLRenderer({ canvas: $('#gl'), antialias: true, preserveDrawingBuffer: capture, powerPreference: 'high-performance' });
renderer.toneMapping = THREE.ACESFilmicToneMapping; renderer.toneMappingExposure = 1.08;
const scene = new THREE.Scene(), camera = new THREE.PerspectiveCamera(32, 1, 0.1, 300);
scene.environment = new THREE.PMREMGenerator(renderer).fromScene(new RoomEnvironment(), 0.04).texture; scene.environmentIntensity = 0.62;
const sky = new THREE.Mesh(new THREE.SphereGeometry(120, 48, 32), new THREE.ShaderMaterial({
  side: THREE.BackSide, depthWrite: false, uniforms: { shift: { value: 0 }, u: { value: 0 } },
  vertexShader: 'varying vec3 p; void main(){ p = normalize(position); gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }',
  fragmentShader: `uniform float shift, u; varying vec3 p;
    float n(vec2 q){ return fract(sin(dot(q, vec2(12.9898, 78.233))) * 43758.5453); }
    void main(){ vec2 q = p.xy / max(0.2, -p.z) - vec2(shift, 0.02); float r = length(q * vec2(1.0, 1.25));
      float silk = 0.5 + 0.5 * sin(q.x * 9.0 + 2.2 * sin(q.y * 6.0 + u * 6.28318));
      vec3 c = vec3(0.0030, 0.0042, 0.0125) + vec3(0.014, 0.030, 0.125) * exp(-r * r * 9.0) * (0.75 + 0.35 * silk) + vec3(0.075, 0.046, 0.030) * exp(-r * r * 34.0);
      gl_FragColor = vec4(c + (n(gl_FragCoord.xy) - 0.5) * 0.004, 1.0); }` }));
const key = new THREE.DirectionalLight(0xffe6bd, 2.6), rim = new THREE.DirectionalLight(0x4d7dff, 2.6), low = new THREE.PointLight(0xe6a84a, 60, 40);
key.position.set(5, 8, 9); rim.position.set(-9, 3, -7); low.position.set(0, -5, 3); scene.add(sky, key, rim, low);

const dial = new THREE.Group(), stage = new THREE.Group(); scene.add(dial, stage); dial.position.z = -4.5;
for (const [r, w, o] of [[5.05, 0.012, 0.75], [5.32, 0.005, 0.4], [4.2, 0.004, 0.3]]) dial.add(new THREE.Mesh(new THREE.TorusGeometry(r, w, 8, 260), new THREE.MeshBasicMaterial({ color: 0xc9a25a, transparent: true, opacity: o })));
const ticks = new THREE.InstancedMesh(new THREE.BoxGeometry(0.014, 0.17, 0.01), new THREE.MeshBasicMaterial({ color: 0x9c8147, transparent: true, opacity: 0.7 }), 180), o3 = new THREE.Object3D();
for (let i = 0; i < 180; i++) { const a = i / 90 * Math.PI; o3.position.set(Math.cos(a) * 5.5, Math.sin(a) * 5.5, 0); o3.rotation.z = a - Math.PI / 2; o3.scale.y = i % 15 ? 1 : 2; o3.updateMatrix(); ticks.setMatrixAt(i, o3.matrix); }
dial.add(ticks);
const dust = new Float32Array(700 * 3).map((_, i) => ((Math.sin(i * 91.7 + 3) * 43758.5) % 1) * [15, 8, 8][i % 3]), motes = new THREE.Points(new THREE.BufferGeometry().setAttribute('position', new THREE.BufferAttribute(dust, 3)), new THREE.PointsMaterial({ color: 0xffd994, size: 0.035, transparent: true, opacity: 0.75, depthWrite: false, blending: THREE.AdditiveBlending })); scene.add(motes);

const composer = new EffectComposer(renderer, new THREE.WebGLRenderTarget(4, 4, { type: THREE.HalfFloatType, samples: 4 })), bloom = new UnrealBloomPass(new THREE.Vector2(1, 1), 0.42, 0.55, 0.86);
composer.addPass(new RenderPass(scene, camera)); composer.addPass(bloom); composer.addPass(new OutputPass());
const small = () => innerWidth <= 820;
function size() { const r = Math.min(devicePixelRatio, 2); renderer.setPixelRatio(r); composer.setPixelRatio(r); renderer.setSize(innerWidth, innerHeight, false); composer.setSize(innerWidth, innerHeight); }
addEventListener('resize', size); size();

const sets = {}, data = { evidence, ci };
function get(id, arg) {
  const name = arg ? id + arg.rule : id;
  if (!sets[name]) { sets[name] = build[id]({ ...data, rule: arg }); stage.add(sets[name].group); sets[name].group.visible = false; }
  return sets[name];
}
function fade(set, o) {
  set.group.traverse(({ material: m }) => {
    if (!m) return;
    m.userData.base ??= { o: m.opacity, t: m.transparent };
    if (o < 0.999) { m.transparent = true; m.opacity = Math.min(m.opacity, m.userData.base.o) * o; } else if (m.transparent !== m.userData.base.t) { m.transparent = m.userData.base.t; m.opacity = m.userData.base.o; m.needsUpdate = true; } else if (!m.transparent) m.opacity = 1;
  });
}
const box = $('#tags'), v = new THREE.Vector3();
let owner = null;
function tags(set, u, alpha) {
  if (owner !== set) { box.innerHTML = ''; owner = set; set.nodes = set.tags.map(t => { const d = document.createElement('div'); d.textContent = t.text; d.className = 't ' + (t.cls || ''); return box.appendChild(d); }); }
  const root = set.group; root.updateWorldMatrix(true, false);
  set.tags.forEach((t, i) => { v.copy(t.at).applyMatrix4(root.matrixWorld).project(camera); set.nodes[i].style.opacity = t.show(u) * alpha; set.nodes[i].style.transform = `translate(${((v.x + 1) / 2 * innerWidth).toFixed(1)}px, ${((1 - v.y) / 2 * innerHeight).toFixed(1)}px) translate(-50%, -50%)`; });
}

// Draws one scene at time u. `shift` moves it away from the text, `zoom` is used between chapters.
function draw(set, u, { shift = 0, zoom = 1, alpha = 1 } = {}) {
  Object.values(sets).forEach(s => { s.group.visible = s === set; });
  if (small()) shift = 0;
  const [x, y, z] = set.look, w = innerWidth, h = innerHeight, far = small() ? 1.95 : Math.max(1, 1.9 / (w / h));
  camera.aspect = w / h; camera.position.set(x + Math.sin(u * 6.2832) * 0.25, y + 0.15, z * far * 1.09); camera.lookAt(x, y, 0);
  camera.setViewOffset(w, h, -shift * w, small() ? h * 0.17 : 0, w, h); camera.updateProjectionMatrix();
  set.update(u); set.group.scale.setScalar(zoom); fade(set, alpha);
  sky.material.uniforms.u.value = u; sky.material.uniforms.shift.value = 0;
  dial.rotation.z = u * Math.PI / 6; dial.position.x = x; motes.rotation.set(Math.sin(u * 6.2832) * 0.05, Math.sin(u * 6.2832) * 0.09, 0);
  tags(set, u, alpha > 0.98 ? 1 : 0); composer.render();
}
const panel = $('#panel');
let shown = '';
function write(html, cls, opacity = 1) { if (html !== shown) { panel.innerHTML = html; shown = html; } panel.className = cls; panel.style.opacity = opacity; }
function chapter(i, u, extra = {}) {
  const c = CHAPTERS[i], set = get(c.id), side = c.wide ? 'wide' : i % 2 ? 'right' : 'left';
  document.body.className = side;
  draw(set, u, { shift: { left: 0.205, right: -0.205, wide: 0.3 }[side], ...extra });
  write(c.html(u, set), side, extra.alpha ?? 1);
}
// s runs from 0 to the number of chapters; around each whole number one scene opens out of the last.
function travel(s, u) {
  const i = Math.min(CHAPTERS.length - 1, Math.max(0, Math.floor(s))), d = s - i, enter = i ? ease(d, 0, 0.2) : 1, leave = i < CHAPTERS.length - 1 ? ease(d, 0.8, 1) : 0;
  chapter(i, u(CHAPTERS[i], i), { zoom: (0.12 + 0.88 * enter) * (1 + leave * 1.6), alpha: enter * (1 - leave) });
}

window.shot = {
  chapters: CHAPTERS.map(c => ({ id: c.id, seconds: c.seconds })), rules: evidence.rules.map(r => r.rule),
  clip(id, u) { chapter(CHAPTERS.findIndex(c => c.id === id), u); },
  journey(t) { const each = CHAPTERS.length - 1; travel(t * each * 0.99999, (c, i) => 0.1 + 0.82 * (t * each - i)); },
  banner(u) { document.body.className = 'banner'; draw(get('banner'), u); write('<h1>un<em>silent</em></h1><p>Your data libraries make decisions without telling you. This one tells you.</p>', ''); },
  still(k) { document.body.className = 'still'; const r = evidence.rules[k]; draw(get('pair', r), 0.1, { shift: 0.24 }); write(`<h2>${r.rule}</h2><p><code style="color:#f7f2e8">${esc(r.code)}</code></p><p>${esc(r.message)}</p><p style="color:#a8afc4">${esc(r.unit)}: <span class="lost">${r.silent}</span> by default, <span class="gold">${r.explicit}</span> made explicit</p>`, 'left'); },
};
CHAPTERS.forEach(c => get(c.id));

if (!capture) {
  $('#scroll').style.height = CHAPTERS.length * 170 + 'vh';
  const still = matchMedia('(prefers-reduced-motion: reduce)').matches;
  let at = 0;
  const tick = now => {
    const target = scrollY / Math.max(1, document.documentElement.scrollHeight - innerHeight) * (CHAPTERS.length - 0.21);
    at += (target - at) * (still ? 1 : 0.09);
    travel(at, c => still ? 0.8 : now / 1000 / c.seconds % 1); requestAnimationFrame(tick);
  };
  requestAnimationFrame(tick);
}
window.ready = true;
