// Every scene is a pure function of u in [0, 1), so each one loops and can be recorded frame by frame.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';

const TAU = Math.PI * 2;
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const clamp = x => Math.min(1, Math.max(0, x));
export const ease = (u, a, b) => { const x = clamp((u - a) / (b - a)); return x * x * x * (x * (6 * x - 15) + 10); };
const mix = THREE.MathUtils.lerp;
const hash = (i, k = 0) => { const x = Math.sin(i * 127.1 + k * 311.7) * 43758.5453; return x - Math.floor(x); };
const IVORY = new THREE.Color(0xf1e6cd), GOLD = new THREE.Color(0xf0bd66), LOST = new THREE.Color(0xf0123c), MINT = new THREE.Color(0x2456e8), DEEP = new THREE.Color(0x0e1f66);
const GEMS = [0x2456e8, 0xe9b65a, 0xe6e3f0];

const gold = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xe6b45e, metalness: 1, roughness: 0.2, clearcoat: 1, ...o });
const gem = (o = {}) => new THREE.MeshPhysicalMaterial({ metalness: 0.25, roughness: 0.16, clearcoat: 1, clearcoatRoughness: 0.08, iridescence: 0.7, iridescenceIOR: 1.6, ...o });
const cut = c => new THREE.MeshPhysicalMaterial({ color: c, emissive: c, emissiveIntensity: 0.1, metalness: 0.5, roughness: 0.44, flatShading: true, iridescence: 0.5, iridescenceIOR: 1.5 });
const glass = (o = {}) => new THREE.MeshPhysicalMaterial({ color: 0xb9ccff, transparent: true, opacity: 0.13, roughness: 0.05, clearcoat: 1, side: THREE.DoubleSide, depthWrite: false, ...o });
const mesh = (g, m, at) => { const x = new THREE.Mesh(g, m); if (at) x.position.copy(at); return x; };
const ring = (r, w, m = gold()) => mesh(new THREE.TorusGeometry(r, w, 20, 200), m);

function beads(count, geometry, material) {
  const it = new THREE.InstancedMesh(geometry, material, count), o = new THREE.Object3D();
  it.frustumCulled = false;
  for (let i = 0; i < count; i++) it.setColorAt(i, IVORY);
  it.put = (i, p, s, c, r) => { o.position.copy(p); o.scale.setScalar(Math.max(s, 1e-4)); o.rotation.set(r?.x || 0, r?.y || 0, r?.z || 0); o.updateMatrix(); it.setMatrixAt(i, o.matrix); if (c) it.setColorAt(i, c); };
  it.done = () => { it.instanceMatrix.needsUpdate = true; it.instanceColor.needsUpdate = true; };
  return it;
}

function word(text, color, size = 150, font = '"JetBrains Mono"') {
  const c = Object.assign(document.createElement('canvas'), { width: 1024, height: 256 }), x = c.getContext('2d');
  x.font = `500 ${size}px ${font}`; x.fillStyle = color; x.textAlign = 'center'; x.textBaseline = 'middle'; x.fillText(text, 512, 134);
  const t = new THREE.CanvasTexture(c); t.anisotropy = 8; t.colorSpace = THREE.SRGBColorSpace;
  return new THREE.MeshBasicMaterial({ map: t, transparent: true, depthWrite: false, toneMapped: false });
}

// ------------------------------------------------------------------ 1,000 orders fall through a groupby
export function groupby({ evidence }) {
  const g = new THREE.Group(), tags = [], names = ['Bandung', 'Jakarta', 'Medan'];
  const counts = names.map(k => evidence.cities[k]), kept = counts.reduce((a, b) => a + b), lost = evidence.cities.missing;
  const it = beads(kept + lost, new THREE.SphereGeometry(0.088, 20, 14), gem());
  const gate = ring(1.5, 0.05), inner = ring(1.32, 0.012); gate.rotation.x = inner.rotation.x = Math.PI / 2; gate.position.y = inner.position.y = 2.0;
  g.add(it, gate, inner);
  const floor = ring(3.15, 0.018); floor.rotation.x = Math.PI / 2; floor.position.y = -2.62; g.add(floor);
  const at = k => V(Math.sin((k - 1) * 1.25) * 1.75, 0, Math.cos((k - 1) * 1.25) * 1.1 - 0.35);
  names.forEach((name, k) => {
    const tube = mesh(new THREE.CylinderGeometry(0.5, 0.5, 4.0, 48, 1, true), glass(), at(k).setY(-0.6)); g.add(tube);
    for (const y of [-2.6, 1.4]) { const r = ring(0.5, 0.014); r.rotation.x = Math.PI / 2; r.position.copy(at(k)).setY(y); g.add(r); }
    tags.push({ text: `${name} ${counts[k]}`, at: at(k).setY(1.72), show: u => ease(u, 0.5, 0.56) * (1 - ease(u, 0.93, 0.97)) });
  });
  tags.push({ text: 'groupby("city")', cls: 'mono', at: V(-2.35, 2.72, 0), show: u => ease(u, 0.02, 0.08) * (1 - ease(u, 0.93, 0.98)) });
  tags.push({ text: `${lost} rows, no city`, cls: 'big lost', at: V(2.0, 2.75, 1), show: u => ease(u, 0.3, 0.38) * (1 - ease(u, 0.6, 0.66)) });
  tags.push({ text: `found: ${lost} of ${(kept + lost).toLocaleString('en')}`, cls: 'big gold', at: V(0, -3.35, 1.5), show: u => ease(u, 0.72, 0.78) * (1 - ease(u, 0.93, 0.97)) });
  const slots = [];
  counts.forEach((n, k) => { for (let j = 0; j < n; j++) { const layer = Math.floor(j / 13), q = j % 13, a = q < 9 ? q / 9 * TAU + layer * 0.35 : (q - 9) / 4 * TAU + layer; const r = q < 9 ? 0.36 : 0.15; slots.push({ p: at(k).add(V(Math.cos(a) * r, -2.5 + layer * 0.152, Math.sin(a) * r)), c: new THREE.Color(GEMS[k]), key: hash(j, k) * 0.55 + layer / 24 * 0.45 }); } });
  const p = V(), c = new THREE.Color();
  return { group: g, tags, look: [0, -0.35, 13.2], update(u) {
    g.rotation.y = Math.sin(u * TAU) * 0.22;
    const out = 1 - ease(u, 0.94, 0.995);
    for (let i = 0; i < kept + lost; i++) {
      const gone = i >= kept, s = slots[i], j = i - kept, d = gone ? hash(i, 5) : s.key, t = clamp((u - 0.02 - d * 0.36) / 0.17);
      const a = hash(i, 1) * TAU, r0 = Math.sqrt(hash(i, 2)) * 2.1, top = V(Math.cos(a) * r0, 3.7 + hash(i, 3) * 1.5, Math.sin(a) * r0);
      if (!gone) {
        const m = V(Math.cos(a) * r0 * 0.5, 2, Math.sin(a) * r0 * 0.5);
        if (t < 0.45) p.lerpVectors(top, m, (t / 0.45) ** 1.6); else p.lerpVectors(m, s.p, ease(t, 0.45, 1));
        c.copy(IVORY).lerp(s.c, ease(t, 0.4, 0.75));
      } else {
        const edge = V(Math.cos(a) * 1.95, 2, Math.sin(a) * 1.95), fall = V(Math.cos(a) * (2.3 + hash(i, 6)), -2.2 + hash(i, 7) * 2.6, Math.sin(a) * (2.3 + hash(i, 6)));
        if (t < 0.45) p.lerpVectors(top, edge, (t / 0.45) ** 1.6); else p.lerpVectors(edge, fall, 1 - (1 - (t - 0.45) / 0.55) ** 2);
        const b = j / lost * TAU + u * 0.8, f = ease(u, 0.58 + hash(i, 8) * 0.08, 0.74 + hash(i, 8) * 0.05);
        p.y += Math.sin(u * TAU * 2 + i) * 0.06 * (1 - f);
        p.lerp(V(Math.cos(b) * 3.15, -2.45, Math.sin(b) * 3.15), f);
        c.copy(IVORY).lerp(LOST, ease(t, 0.35, 0.6)).lerp(GOLD, f);
      }
      it.put(i, p, ease(u, 0, 0.05) * out * (gone ? 1.2 : 1), c);
    }
    it.done();
    gate.material.emissive.set(0xe6a23c); gate.material.emissiveIntensity = 0.25 + 0.35 * ease(u, 0.02, 0.2) * (1 - ease(u, 0.5, 0.6));
  } };
}

// ------------------------------------------------------------------ four values, three of them bad
export function errors() {
  const g = new THREE.Group(), raw = ["'10'", "'1,200'", "'n/a'", "'$15'"], fixed = ['10.0', '1200.0', 'NaN', '15.0'], bad = [0, 1, 1, 1];
  const slabs = raw.map((t, i) => {
    const s = new THREE.Group(), body = mesh(new RoundedBoxGeometry(4.5, 1.08, 0.3, 6, 0.12), gem({ color: 0x101c4a, metalness: 0.35, roughness: 0.2, emissive: 0x000000 }));
    const f = mesh(new THREE.PlaneGeometry(4.0, 1.0), word(t, '#f5eedf'), V(0, 0, 0.17)), b = mesh(new THREE.PlaneGeometry(4.0, 1.0), word(fixed[i], '#f0c878'), V(0, 0, -0.17));
    b.rotation.x = Math.PI; s.add(body, f, b); s.position.y = 2.05 - i * 1.37; s.userData.body = body; g.add(s); return s;
  });
  const beam = mesh(new THREE.BoxGeometry(5.6, 0.02, 0.45), new THREE.MeshBasicMaterial({ color: 0xffd684, transparent: true, opacity: 0.95 })); g.add(beam);
  const frame = [-1, 1].map(k => { const r = mesh(new THREE.CylinderGeometry(0.022, 0.022, 6.2, 16), gold(), V(k * 2.8, 0, 0)); g.add(r); return r; });
  const end = u => 1 - ease(u, 0.9, 0.96);
  const tags = [
    { text: "pandas stops at '1,200'", cls: 'lost', at: V(0, 3.05, 0), show: u => ease(u, 0.17, 0.21) * (1 - ease(u, 0.36, 0.4)) },
    ...[1, 2, 3].map(i => ({ text: `row ${i}`, cls: 'mono', at: V(-3.25, 2.05 - i * 1.37, 0.3), show: u => ease(u, 0.38 + i * 0.05, 0.42 + i * 0.05) * end(u) })),
  ];
  return { group: g, tags, look: [0, 0, 12.4], update(u) {
    g.rotation.y = -0.34 + Math.sin(u * TAU) * 0.12; g.rotation.x = 0.05;
    const y = mix(mix(3.1, 0.68, ease(u, 0.04, 0.17)), -3.0, ease(u, 0.38, 0.6)); beam.position.y = y;
    beam.material.opacity = ease(u, 0.02, 0.06) * (1 - ease(u, 0.6, 0.66)); beam.material.color.set(u > 0.16 && u < 0.38 ? 0xff2e50 : 0xffd684);
    slabs.forEach((s, i) => {
      const flip = ease(u, 0.62 + i * 0.03, 0.72 + i * 0.03) - ease(u, 0.88 + i * 0.015, 0.95 + i * 0.015);
      s.rotation.x = flip * Math.PI; s.position.z = Math.sin(flip * Math.PI) * 0.9;
      const red = i === 1 ? ease(u, 0.15, 0.19) * (1 - ease(u, 0.38, 0.43)) : 0, lit = bad[i] * ease(u, 0.38 + i * 0.05, 0.42 + i * 0.05) * end(u);
      s.userData.body.material.emissive.setRGB(0.55 * red + 0.17 * lit, 0.015 * red + 0.095 * lit, 0.05 * red);
      s.position.x = 0.18 * lit;
    });
  } };
}

// ------------------------------------------------------------------ 2.6 TB drawn to scale: one gold cell is the memory that is free
export function memory({ evidence, reach = 4.5 }) {
  const [, tb, gb] = evidence.output.memory.match(/about ([\d.]+) TB, and (\d+) GB/), N = Math.round(Math.cbrt(tb * 1024 / gb)), step = 3.5 / N, mid = (N - 1) / 2, side = step * 0.9;
  const g = new THREE.Group(), cells = [];
  for (let x = 0; x < N; x++) for (let y = 0; y < N; y++) for (let z = 0; z < N; z++) cells.push({ p: V((x - mid) * step, (y - mid) * step, (mid - z) * step), d: Math.hypot(x, y, z) / Math.hypot(N - 1, N - 1, N - 1), first: !x && !y && !z });
  const solid = beads(1, new RoundedBoxGeometry(side, side, side, 5, 0.07), gold({ emissive: 0xc07d1c, emissiveIntensity: 0.55 }));
  const ghost = beads(cells.length, new RoundedBoxGeometry(side * 0.97, side * 0.97, side * 0.97, 3, 0.06), gem({ transparent: true, opacity: 0.34, depthWrite: false, color: 0xffffff, metalness: 0.3, roughness: 0.08 }));
  const stream = beads(520, new THREE.SphereGeometry(0.05, 12, 10), gem());
  const shield = [0, 1, 2].map(k => { const r = ring(3.12 + k * 0.08, 0.022, gold({ transparent: true })); g.add(r); return r; });
  g.add(ghost, solid, stream);
  const grow = u => ease(u, 0.12, 0.5), back = u => ease(u, 0.76, 0.93), c = new THREE.Color(), p = V();
  const tags = [
    { text: `${gb} GB free`, cls: 'big gold', at: V(-1.75, -2.45, 1.9), show: u => 1 },
    { text: `${tb} TB needed`, cls: 'big lost', at: V(0, 3.2, 0), show: u => ease(u, 0.42, 0.5) * (1 - ease(u, 0.76, 0.82)) },
    { text: 'stopped before it ran', cls: 'big gold', at: V(0, 3.2, 0), show: u => ease(u, 0.82, 0.86) * (1 - ease(u, 0.95, 0.99)) },
  ];
  return { group: g, tags, look: [0, 0, 13.6], update(u) {
    g.rotation.y = 0.55 + Math.sin(u * TAU) * 0.2; g.rotation.x = 0.24;
    cells.forEach((q, i) => {
      const s = q.first ? 0 : ease(grow(u) * 1.25 - q.d, 0, 0.22) * (1 - ease(back(u) * 1.25 - (1 - q.d), 0, 0.22));
      c.copy(MINT).lerp(LOST, clamp(grow(u) * 1.3 - 0.3)); ghost.put(i, q.p, s, c);
      if (q.first) solid.put(0, q.p, 1 + 0.05 * Math.sin(u * TAU * 3), IVORY);
    });
    const flow = ease(u, 0.04, 0.1) * (1 - ease(u, 0.56, 0.64));
    for (let i = 0; i < 520; i++) {
      const k = i % 2 ? 1 : -1, t = (hash(i, 1) + u * 4) % 1, a = hash(i, 2) * TAU, w = 0.55 * (1 - t) + 0.05;
      p.set(k * mix(reach, 0.2, t), Math.sin(t * 3 + k) * 0.7 * (1 - t) + Math.cos(a) * w, Math.sin(a) * w + 1.2 * (1 - t)); stream.put(i, p, flow * Math.sin(t * Math.PI), k > 0 ? GOLD : MINT);
    }
    ghost.done(); solid.done(); stream.done();
    const on = ease(u, 0.54, 0.68) * (1 - ease(u, 0.93, 0.99));
    shield.forEach((r, k) => { r.scale.setScalar(mix(1.7, 1, on)); r.rotation.set(k * 1.05 + (1 - on) * 2, k * 0.9 + u * TAU / 2 * 0, 0); r.material.opacity = on; });
  } };
}

// ------------------------------------------------------------------ one bead per passing test
export function proof({ ci }) {
  const g = new THREE.Group(), R = ci.environments.length, T = ci.tests, it = beads(R * T, new THREE.SphereGeometry(0.036, 14, 10), gem()), tilt = new THREE.Group();
  tilt.add(it); g.add(tilt);
  const os = e => e.startsWith('Windows') ? new THREE.Color(0x9b6cf5) : e.startsWith('macOS') ? new THREE.Color(0xf2ead8) : new THREE.Color(0x2b60f0);
  const y = r => (R / 2 - 0.5 - r) * 0.6, radius = r => 2.55 + 0.42 * Math.cos((r - 3.5) / 3.5 * 1.2);
  const core = mesh(new THREE.IcosahedronGeometry(0.95, 0), cut(0xe6b45e)); tilt.add(core);
  for (const s of [1, -1]) { const r = ring(2.9, 0.012); r.rotation.x = Math.PI / 2; r.position.y = s * 2.65; tilt.add(r); }
  const c = new THREE.Color(), p = V(), hot = new THREE.Color(0xffd47e);
  return { group: g, tags: [], look: [0, 0, 13.4], update(u) {
    tilt.rotation.x = 0.27; tilt.rotation.z = 0.05 * Math.sin(u * TAU); core.rotation.set(u * TAU, u * TAU, 0);
    for (let r = 0; r < R; r++) for (let j = 0; j < T; j++) {
      const a = (j + u * 24 * (r % 2 ? 1 : -1)) / T * TAU, w = Math.max(0, Math.cos(a * 1 - u * TAU + r * 0.42)) ** 14;
      p.set(Math.cos(a) * radius(r), y(r) + Math.sin(a * 3 + u * TAU) * 0.03, Math.sin(a) * radius(r)); c.copy(os(ci.environments[r])).lerp(hot, w); it.put(r * T + j, p, 1 + w * 0.9, c);
    }
    it.done();
  } };
}

// ------------------------------------------------------------------ predicted rows against real rows
export function exact({ evidence }) {
  const g = new THREE.Group(), kinds = ['inner', 'left', 'right', 'outer'], it = beads(evidence.merges.length, new THREE.SphereGeometry(0.075, 18, 14), gem());
  const colors = [0x2f66ff, 0xf0bd5c, 0xeae6f2, 0xf03a5c].map(x => new THREE.Color(x)), top = Math.log10(Math.max(...evidence.merges.map(m => m[2])) + 1), scale = n => Math.log10(n + 1) / top * 5.2 - 2.6;
  g.add(it);
  const wall = mesh(new THREE.PlaneGeometry(7.36, 3.3), glass({ opacity: 0.09, color: 0xe6bf74 })); wall.rotation.set(-Math.PI / 2, 0, 0); const hold = new THREE.Group(); hold.add(wall); hold.rotation.z = Math.PI / 4; g.add(hold);
  kinds.forEach((k, i) => { const z = (i - 1.5) * 0.95, r = mesh(new THREE.CylinderGeometry(0.008, 0.008, 7.36, 8), gold(), V(0, 0, z)); r.rotation.z = -Math.PI / 4; g.add(r); });
  for (let k = 0; k <= 5; k++) { const v = scale(10 ** k - 1); if (v > 2.7) continue; for (const [a, b] of [[V(v, -2.6, -1.8), V(v, -2.6, 1.8)], [V(-2.6, v, -1.8), V(2.6, v, -1.8)], [V(v, -2.6, -1.8), V(v, 2.6, -1.8)]]) g.add(new THREE.Line(new THREE.BufferGeometry().setFromPoints([a, b]), new THREE.LineBasicMaterial({ color: 0x8f7c55, transparent: true, opacity: 0.45 }))); }
  const tags = [{ text: 'rows predicted', at: V(0.2, -2.95, 1.9), show: () => 1 }, { text: 'rows returned', at: V(-2.6, 2.95, -1.8), show: () => 1 }];
  const p = V();
  return { group: g, tags, look: [0, 0.1, 14.6], update(u) {
    g.rotation.y = -0.62 + Math.sin(u * TAU) * 0.2; g.rotation.x = 0.14;
    evidence.merges.forEach(([how, pred, real], i) => { const k = kinds.indexOf(how), x = scale(pred), w = Math.max(0, Math.cos((x / 5.2 + 0.5) * Math.PI * 1.2 - u * TAU)) ** 10; p.set(x, scale(real), (k - 1.5) * 0.95 + (hash(i, 3) - 0.5) * 0.4); it.put(i, p, 1 + w * 0.8, colors[k]); });
    it.done();
  } };
}

// ------------------------------------------------------------------ sixteen rules on one orbit
const CUTS = [new THREE.OctahedronGeometry(0.42), new THREE.IcosahedronGeometry(0.42), new THREE.DodecahedronGeometry(0.4), new THREE.TetrahedronGeometry(0.52)];
export function sixteen({ evidence }) {
  const g = new THREE.Group(), tilt = new THREE.Group(), n = evidence.rules.length; tilt.rotation.x = 0.3; g.add(tilt);
  const gems = evidence.rules.map((r, i) => { const m = mesh(CUTS[i % 4], cut([0x2456e8, 0xe0aa50, 0xdedbe8, 0xcf1f42][i % 4])); m.add(new THREE.LineSegments(new THREE.EdgesGeometry(CUTS[i % 4]), new THREE.LineBasicMaterial({ color: 0xffdf9e, transparent: true, opacity: 0.9 }))); tilt.add(m); return m; });
  for (const [r, w] of [[3.1, 0.016], [3.42, 0.006], [2.7, 0.006]]) { const x = ring(r, w); x.rotation.x = Math.PI / 2; tilt.add(x); }
  const core = mesh(new THREE.IcosahedronGeometry(1.15, 1), cut(0x1a3cae)), cage = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.42, 1)), new THREE.LineBasicMaterial({ color: 0xe6bf74, transparent: true, opacity: 0.7 }));
  tilt.add(core, cage);
  const at = u => { const x = u * n, i = Math.floor(x) % n; return { i, turn: Math.floor(x) - 1 + ease(x % 1, 0, 0.42) }; };
  return { group: g, tags: [], at, look: [0, 0, 12.4], update(u) {
    const { i, turn } = at(u); core.rotation.y = u * TAU; cage.rotation.set(0, -u * TAU, 0);
    gems.forEach((m, k) => { const a = (k - turn) / n * TAU + Math.PI / 2, near = Math.max(0, 1 - Math.abs(((k - turn + n * 1.5) % n) - n / 2)); m.position.set(Math.cos(a) * 3.1, near * 0.15, Math.sin(a) * 3.1 + near * 0.6); m.scale.setScalar(1 + near * 0.9); m.rotation.set(u * TAU + k, u * TAU * 2 + k, 0); m.material.emissiveIntensity = 0.1 + 0.16 * near; });
  } };
}

// ------------------------------------------------------------------ one rule: two glass columns, filled in proportion to the two answers
export function pair({ rule }) {
  const g = new THREE.Group(), num = s => ({ '04 Mar': 64, '03 Apr': 94 })[s] ?? (s === 'error' ? 500 : s === 'nan' ? 0 : parseFloat(s.replaceAll(',', '')));
  const v = [num(rule.silent), num(rule.explicit)], most = Math.max(...v) || 1, tags = [];
  v.forEach((x, k) => {
    const px = k ? 1.15 : -1.15, h = 4.1 * x / most;
    g.add(mesh(new THREE.CylinderGeometry(0.72, 0.72, 4.3, 64, 1, true), glass({ opacity: 0.12 }), V(px, 0, 0)));
    for (const y of [-2.15, 2.15]) { const r = ring(0.72, 0.022); r.rotation.x = Math.PI / 2; r.position.set(px, y, 0); g.add(r); }
    const n = Math.round(h / 4.1 * 46) * 14, it = beads(Math.max(n, 1), new THREE.SphereGeometry(0.098, 18, 12), gem()), c = k ? GOLD : LOST;
    for (let j = 0; j < Math.max(n, 1); j++) { const l = Math.floor(j / 14), q = j % 14, a = (q < 10 ? q / 10 : (q - 10) / 4) * TAU + l * 0.3, r = q < 10 ? 0.56 : 0.27; it.put(j, V(px + Math.cos(a) * r, -2.03 + l * 0.0885, Math.sin(a) * r), n ? 1 : 0, c); }
    it.done(); g.add(it);
    tags.push({ text: k ? rule.explicit : rule.silent, cls: 'big ' + (k ? 'gold' : 'lost'), at: V(px, -2.62, 0.8), show: () => 1 });
  });
  return { group: g, tags, look: [0, -0.1, 12.6], update() { g.rotation.y = -0.38; g.rotation.x = 0.13; } };
}

// ------------------------------------------------------------------ the banner: three scenes side by side
export function banner(data) {
  const g = new THREE.Group(), parts = [[groupby, -5.85, 0.84], [sixteen, 0, 0.78], [memory, 5.85, 0.8]].map(([make, x, s]) => { const it = make({ ...data, reach: 3.7 }), h = new THREE.Group(); h.position.set(x, 0.7, 0); h.scale.setScalar(s); h.add(it.group); g.add(h); if (x) for (const [r, w] of [[2.75, 0.008], [2.95, 0.004]]) { const o = ring(r, w); o.position.set(x, 0.6, -2); g.add(o); } return it; });
  return { group: g, tags: [], look: [0, 0, 11.6], update(u) { parts.forEach(p => p.update(u)); } };
}

// ------------------------------------------------------------------ a thousand quiet beads; four of them are findings
export function report() {
  const g = new THREE.Group(), n = 1000, it = beads(n, new THREE.SphereGeometry(0.05, 16, 12), gem()), core = mesh(new THREE.IcosahedronGeometry(1.2, 1), cut(0x1a3cae)), c = new THREE.Color(), p = V();
  const cage = new THREE.LineSegments(new THREE.EdgesGeometry(new THREE.IcosahedronGeometry(1.48, 1)), new THREE.LineBasicMaterial({ color: 0xe6bf74, transparent: true, opacity: 0.8 })), found = [310, 452, 566, 705];
  g.add(it, core, cage); for (const k of [0, 1]) { const r = ring(2.85 + k * 0.12, 0.014); r.rotation.set(1.25, k * 0.25, 0); g.add(r); }
  return { group: g, tags: [], look: [0, 0, 14.5], update(u) {
    core.rotation.y = u * TAU; cage.rotation.y = -u * TAU; g.rotation.y = Math.sin(u * TAU) * 0.3;
    for (let i = 0; i < n; i++) {
      const y = 1 - 2 * (i + 0.5) / n, a = i * 2.399963, r = Math.sqrt(1 - y * y), k = found.indexOf(i), t = 0.24 + k * 0.13, hit = k < 0 ? 0 : ease(u, t, t + 0.05) * (1 - ease(u, 0.93, 0.99));
      if (k < 0) p.set(Math.cos(a) * r, y, Math.sin(a) * r).multiplyScalar(2.35 + 0.05 * Math.sin(u * TAU * 2 + y * 6)); else p.set(-0.95 + (k % 2) * 1.6, 1.25 - k * 0.8, 1.9).normalize().multiplyScalar(2.4 + hit * 0.35);
      it.put(i, p, 1 + hit * 4.2, c.copy(DEEP).lerp(MINT, 0.5 + 0.5 * Math.sin(y * 9 - u * TAU)).lerp(LOST, hit).lerp(GOLD, k < 0 ? 0 : ease(u, t + 0.1, t + 0.18) * hit));
    }
    it.done();
  } };
}
