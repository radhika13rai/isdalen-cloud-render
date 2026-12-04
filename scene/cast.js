// The cast: realistic MakeHuman (MPFB, CC0) bodies + system clothes, rigged (game_engine skeleton), with the series look:
// smooth faceless emerald-green mannequin heads and green hands/skin. Posing = aiming bones at directions in the character's own
// space (+Z forward, +Y up, +X to the character's left), so the same pose code works for every body size.
import * as THREE from 'three';
import { GLTFLoader } from 'three/addons/loaders/GLTFLoader.js';
import * as SkeletonUtils from 'three/addons/utils/SkeletonUtils.js';

export const GREEN = new THREE.MeshPhysicalMaterial({ color: 0x3a7a55, roughness: 0.42, clearcoat: 0.35, clearcoatRoughness: 0.5, envMapIntensity: 1.1 });
const KNITC = { father: 0x7d7468, girl1: 0x9a8d80, girl2: 0x8b4a3c };
const CAST = {      // file, clothing tint, hat
  father: { file: 'father', tint: [0x2f3238, 0x2f3238], hat: 'knit', top: 'anorak', topC: 0x4b5a46, legsC: 0x3a3630 },
  girl1:  { file: 'girl1', tint: [0x343a48, 0x343a48], hat: 'knit', top: 'anorak', topC: 0x7a4f34, legsC: 0x2f3442 },
  girl2:  { file: 'girl2', tint: [0x343a48, 0x343a48], hat: 'knit', top: 'anorak', topC: 0x5f6440, legsC: 0x3b3a44 },
  cop0:   { file: 'cop_a', tint: [0x1f2634, 0x1b1f28], hat: 'cap', top: 'coat', topC: 0x1c2230, legsC: 0x171a22 },
  cop1:   { file: 'cop_b', tint: [0x1d2330, 0x1a1d24], hat: 'cap', top: 'coat', topC: 0x1e2433, legsC: 0x171a22 },
  cop2:   { file: 'cop_a', tint: [0x222a38, 0x1b1f28], hat: 'cap', top: 'coat', topC: 0x202636, legsC: 0x171a22 },
  cop3:   { file: 'cop_b', tint: [0x1f2532, 0x1a1d24], hat: 'cap', top: 'coat', topC: 0x1d2331, legsC: 0x171a22 },
};
const loader = new GLTFLoader(), cache = {};
// wool texture (tileable noise → normal map) for the tailored garments
const woolN = (() => { const N = 256, h = new Float32Array(N * N), r = (() => { let a = 99; return () => (a = (a * 16807) % 2147483647) / 2147483647; })(); const g = Array.from({ length: 64 * 64 }, r);
  for (let y = 0; y < N; y++) for (let x = 0; x < N; x++) { const gx = x / 4, gy = y / 4, x0 = Math.floor(gx) % 64, y0 = Math.floor(gy) % 64, fx = gx % 1, fy = gy % 1, A = (i, j) => g[(j % 64) * 64 + (i % 64)];
    h[y * N + x] = (A(x0, y0) * (1 - fx) + A(x0 + 1, y0) * fx) * (1 - fy) + (A(x0, y0 + 1) * (1 - fx) + A(x0 + 1, y0 + 1) * fx) * fy + Math.sin(y * 0.9) * 0.15; }
  const c = document.createElement('canvas'); c.width = c.height = N; const x = c.getContext('2d'), d = x.createImageData(N, N);
  for (let j = 0; j < N; j++) for (let i = 0; i < N; i++) { const a = (u, v) => h[((v + N) % N) * N + ((u + N) % N)]; let nx = (a(i - 1, j) - a(i + 1, j)) * 3, ny = (a(i, j - 1) - a(i, j + 1)) * 3; const l = Math.hypot(nx, ny, 1), q = (j * N + i) * 4;
    d.data[q] = (nx / l * 0.5 + 0.5) * 255; d.data[q + 1] = (ny / l * 0.5 + 0.5) * 255; d.data[q + 2] = (1 / l * 0.5 + 0.5) * 255; d.data[q + 3] = 255; }
  x.putImageData(d, 0, 0); const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(14, 14); return t; })();
const cloth = c => new THREE.MeshStandardMaterial({ color: c, roughness: 0.96, normalMap: woolN, normalScale: new THREE.Vector2(0.6, 0.6), side: THREE.DoubleSide });
// garment grown from the body: keep triangles whose vertices are driven by `keep(boneName, pos)`, push them out along the normal by `off(boneName, pos)`,
// and skin the result to the same skeleton, so it follows every pose
function shell(body, keep, off, mat, iters = 14) {
  const g = body.geometry, P = g.attributes.position, N = g.attributes.normal, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, UV = g.attributes.uv, idx = g.index.array, bones = body.skeleton.bones;
  const dom = i => { let b = 0, w = -1; for (let k = 0; k < 4; k++) { const ww = SW.getComponent(i, k); if (ww > w) { w = ww; b = SI.getComponent(i, k); } } return bones[b].name; };
  const map = new Map(), pos = [], nor = [], si = [], sw = [], uv = [], ind = [], v = new THREE.Vector3();
  const offs = [];
  const use = i => { if (map.has(i)) return map.get(i); const bn = dom(i); v.fromBufferAttribute(P, i); offs.push(off(bn, v)); const n = new THREE.Vector3().fromBufferAttribute(N, i);
    pos.push(v.x, v.y, v.z); nor.push(n.x, n.y, n.z); for (let k = 0; k < 4; k++) { si.push(SI.getComponent(i, k)); sw.push(SW.getComponent(i, k)); } if (UV) uv.push(UV.getX(i), UV.getY(i));
    map.set(i, pos.length / 3 - 1); return map.get(i); };
  for (let t = 0; t < idx.length; t += 3) { const a = idx[t], b = idx[t + 1], c = idx[t + 2]; let ok = true; for (const i of [a, b, c]) { v.fromBufferAttribute(P, i); if (!keep(dom(i), v)) { ok = false; break; } } if (ok) ind.push(use(a), use(b), use(c)); }
  // fabric over the outline (no anatomy shows through): torso vertices go onto a smooth superellipse fitted per height slice;
  // limb vertices onto a round tube around the bone whose radius is the slice maximum. Then a light smoothing pass.
  const nv = pos.length / 3, vb = []; for (const [i, j] of map) vb[j] = dom(i);
  const inv = body.bindMatrix.clone().invert(), bpos = name => { const k = bones.findIndex(q => q.name === name); return new THREE.Vector3().setFromMatrixPosition(body.skeleton.boneInverses[k].clone().invert()).applyMatrix4(inv); };
  const isTorso = n => /pelvis|spine|clavicle|neck/.test(n);
  const SL = 0.02, slices = new Map();
  for (let i = 0; i < P.count; i++) { const bn = dom(i); if (!isTorso(bn) || /clavicle/.test(bn)) continue; const y = P.getY(i), k = Math.round(y / SL); const e = slices.get(k) || { x0: 1e9, x1: -1e9, z0: 1e9, z1: -1e9 }; const x = P.getX(i), z = P.getZ(i);
    e.x0 = Math.min(e.x0, x); e.x1 = Math.max(e.x1, x); e.z0 = Math.min(e.z0, z); e.z1 = Math.max(e.z1, z); slices.set(k, e); }
  const sliceAt = y => { const k = Math.round(y / SL); let acc = { x0: 0, x1: 0, z0: 0, z1: 0 }, n = 0; for (let d = -3; d <= 3; d++) { const e = slices.get(k + d); if (!e) continue; acc.x0 += e.x0; acc.x1 += e.x1; acc.z0 += e.z0; acc.z1 += e.z1; n++; } if (!n) return null; for (const q in acc) acc[q] /= n; return acc; };
  const LIMB = { upperarm_l: 'lowerarm_l', lowerarm_l: 'hand_l', upperarm_r: 'lowerarm_r', lowerarm_r: 'hand_r', thigh_l: 'calf_l', calf_l: 'foot_l', thigh_r: 'calf_r', calf_r: 'foot_r' }, seg = {};
  for (const [b0, b1] of Object.entries(LIMB)) { const A = bpos(b0), B = bpos(b1); seg[b0] = { A, B, r: new Float32Array(12) }; }
  const proj = (s, p) => { const ab = s.B.clone().sub(s.A), u = THREE.MathUtils.clamp(p.clone().sub(s.A).dot(ab) / ab.lengthSq(), 0, 1); return { u, c: s.A.clone().addScaledVector(ab, u) }; };
  for (let i = 0; i < P.count; i++) { const bn = dom(i), sg = seg[bn]; if (!sg) continue; v.fromBufferAttribute(P, i); const { u, c } = proj(sg, v); const k = Math.min(11, Math.floor(u * 12)); sg.r[k] = Math.max(sg.r[k], v.distanceTo(c)); }
  for (const [bn0, sg] of Object.entries(seg)) { if (/upperarm/.test(bn0)) { const ref = sg.r[6] || sg.r[5]; for (let k = 0; k < 4; k++) sg.r[k] = Math.min(sg.r[k], ref * (1.12 - k * 0.03)); } }
  for (const sg of Object.values(seg)) { const r = Array.from(sg.r); for (let k = 0; k < 12; k++) { let m = 0, n = 0; for (let d = -2; d <= 2; d++) { const q = r[k + d]; if (q) { m += q; n++; } } sg.r[k] = n ? m / n : 0; } }
  const tmp = new THREE.Vector3();
  for (let i = 0; i < nv; i++) { tmp.set(pos[i*3], pos[i*3+1], pos[i*3+2]); const bn = vb[i], o = offs[i];
    if (isTorso(bn) && !/neck/.test(bn)) { const e = sliceAt(tmp.y); if (!e) continue; const cx = (e.x0 + e.x1) / 2, cz = (e.z0 + e.z1) / 2, wx = (e.x1 - e.x0) / 2 + o, wz = (e.z1 - e.z0) / 2 + o, a = Math.atan2((tmp.z - cz) / wz, (tmp.x - cx) / wx), ex = 2.6;
      const ca = Math.cos(a), sa = Math.sin(a); tmp.x = cx + Math.sign(ca) * Math.pow(Math.abs(ca), 2 / ex) * wx; tmp.z = cz + Math.sign(sa) * Math.pow(Math.abs(sa), 2 / ex) * wz; }
    else if (seg[bn]) { const sg = seg[bn], { u, c } = proj(sg, tmp), k = Math.min(11, Math.floor(u * 12)), dir = tmp.clone().sub(c); const l = dir.length() || 1; tmp.copy(c).addScaledVector(dir, (sg.r[k] + o) / l); }
    else { const n = new THREE.Vector3(nor[i*3], nor[i*3+1], nor[i*3+2]); tmp.addScaledVector(n, o); }
    pos[i*3] = tmp.x; pos[i*3+1] = tmp.y; pos[i*3+2] = tmp.z; }
  { const key = i => `${Math.round(pos[i*3]*400)},${Math.round(pos[i*3+1]*400)},${Math.round(pos[i*3+2]*400)}`, adj = Array.from({ length: nv }, () => new Set());
    for (let t = 0; t < ind.length; t += 3) for (let e = 0; e < 3; e++) { const a = ind[t + e], b = ind[t + (e + 1) % 3]; adj[a].add(b); adj[b].add(a); }
    for (let it = 0; it < Math.min(iters, 4); it++) { const Q = pos.slice(); for (let i = 0; i < nv; i++) { if (adj[i].size < 3) continue; let x = 0, y = 0, z = 0; for (const j of adj[i]) { x += Q[j*3]; y += Q[j*3+1]; z += Q[j*3+2]; } const n = adj[i].size;
      pos[i*3] = Q[i*3] * 0.5 + x / n * 0.5; pos[i*3+1] = Q[i*3+1] * 0.5 + y / n * 0.5; pos[i*3+2] = Q[i*3+2] * 0.5 + z / n * 0.5; } } }
  const ng = new THREE.BufferGeometry(); ng.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); ng.setAttribute('normal', new THREE.Float32BufferAttribute(nor, 3));
  ng.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4)); ng.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4)); if (uv.length) ng.setAttribute('uv', new THREE.Float32BufferAttribute(uv, 2)); ng.setIndex(ind); ng.computeVertexNormals();
  const m = new THREE.SkinnedMesh(ng, mat); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; body.parent.add(m); m.bind(body.skeleton, body.bindMatrix); return m;
}
// a skinned coat skirt (hips to knees), split weights between the thighs so it swings with the legs
function skirt(body, top, bot, wHip, wHem, depth, mat, opt = {}) {
  const bones = body.skeleton.bones, bi = n => bones.findIndex(b => b.name === n), P = bi('pelvis'), L = bi('thigh_l'), R = bi('thigh_r');
  const seg = 40, rows = opt.rows ?? 10, pos = [], si = [], sw = [], ind = [], inv = body.bindMatrix.clone().invert(); const cz = opt.cz ?? 0;
  for (let r = 0; r <= rows; r++) { const k = r / rows, y = top + (bot - top) * k, w = wHip + (wHem - wHip) * k, dd = depth + (depth * 1.15 - depth) * k;
    for (let s = 0; s <= seg; s++) { const a = s / seg * Math.PI * 2, x = Math.sin(a) * w, z = Math.cos(a) * dd + (Math.cos(a * 7) * 0.006) * k; const p = new THREE.Vector3(x, y, z + cz).applyMatrix4(inv); pos.push(p.x, p.y, p.z);
      if (opt.bone != null) { si.push(bi(opt.bone), 0, 0, 0); sw.push(1, 0, 0, 0); continue; } const side = x > 0 ? L : R, sideW = Math.min(1, Math.abs(Math.sin(a)) * 1.6) * Math.min(1, k * 1.8) * (opt.legs ?? 1); si.push(P, side, 0, 0); sw.push(1 - sideW * 0.85, sideW * 0.85, 0, 0); } }
  for (let r = 0; r < rows; r++) for (let s = 0; s < seg; s++) { const a = r * (seg + 1) + s, b = a + seg + 1; ind.push(a, b, a + 1, b, b + 1, a + 1); }
  const g = new THREE.BufferGeometry(); g.setAttribute('position', new THREE.Float32BufferAttribute(pos, 3)); g.setAttribute('skinIndex', new THREE.Uint16BufferAttribute(si, 4)); g.setAttribute('skinWeight', new THREE.Float32BufferAttribute(sw, 4)); g.setIndex(ind); g.computeVertexNormals();
  const m = new THREE.SkinnedMesh(g, mat); m.castShadow = m.receiveShadow = true; m.frustumCulled = false; body.parent.add(m); m.bind(body.skeleton, body.bindMatrix); return m;
}
const V = (x, y, z) => new THREE.Vector3(x, y, z);
const at = (m, x, y, z) => { m.position.set(x, y, z); return m; };

function headGear(kind, c, s) {
  const g = new THREE.Group(), M = (col, r = 0.92) => new THREE.MeshStandardMaterial({ color: col, roughness: r });
  // smooth faceless head: skull + jaw, slightly egg-shaped (sized to the body; s = head scale)
  const skull = new THREE.Mesh(new THREE.SphereGeometry(0.105, 48, 32), GREEN); skull.scale.set(0.9, 1.12, 1.0); skull.position.set(0, 0.11, 0.008);
  const jaw = new THREE.Mesh(new THREE.SphereGeometry(0.08, 32, 24), GREEN); jaw.scale.set(0.86, 0.78, 0.98); jaw.position.set(0, 0.05, 0.025);
  g.add(skull, jaw);
  if (kind === 'knit') { const m = M(c); g.add(at(new THREE.Mesh(new THREE.SphereGeometry(0.11, 40, 20, 0, Math.PI * 2, 0, 1.62), m), 0, 0.125, 0.006));
    const rim = new THREE.Mesh(new THREE.TorusGeometry(0.1, 0.017, 12, 40), m); rim.rotation.x = Math.PI / 2; rim.position.set(0, 0.13, 0.006); g.add(rim);
    g.add(at(new THREE.Mesh(new THREE.SphereGeometry(0.03, 16, 12), m), 0, 0.235, 0.006)); }
  if (kind === 'cap') { const m = M(0x151a22, 0.75);
    const crown = new THREE.Mesh(new THREE.LatheGeometry([[0, 0], [0.11, 0], [0.122, 0.045], [0.135, 0.075], [0, 0.08]].map(([a, b]) => new THREE.Vector2(a, b)), 40), m); crown.position.set(0, 0.17, 0.0); g.add(crown);
    const band = new THREE.Mesh(new THREE.CylinderGeometry(0.112, 0.112, 0.03, 40, 1, true), M(0x0c0d10, 0.5)); band.position.set(0, 0.185, 0); g.add(band);
    const brim = new THREE.Mesh(new THREE.CylinderGeometry(0.125, 0.125, 0.008, 40, 1, false, -1.25, 2.5), M(0x08090b, 0.25)); brim.position.set(0, 0.172, 0.03); brim.rotation.x = 0.12; g.add(brim);
    const badge = new THREE.Mesh(new THREE.CircleGeometry(0.012, 16), new THREE.MeshStandardMaterial({ color: 0xb8a878, metalness: 0.8, roughness: 0.3 })); badge.position.set(0, 0.195, 0.114); g.add(badge); }
  g.scale.setScalar(s); g.traverse(m => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } });
  return g;
}

export async function loadCast(base, names = Object.keys(CAST)) {
  const out = {};
  for (const n of names) {
    const spec = CAST[n];
    cache[spec.file] ??= await loader.loadAsync(`${base}/${spec.file}.glb`);
    const root = SkeletonUtils.clone(cache[spec.file].scene);
    let ci = 0; const bones = {};
    root.traverse(o => {
      if (o.isBone) bones[o.name] = o;
      if (!o.isMesh) return; o.castShadow = true; o.receiveShadow = true; o.frustumCulled = false;
      const isBody = /body/i.test(o.name) || /skin|body/i.test(o.material?.name || '');
      if (isBody) { o.material = GREEN; return; }
      const m = o.material.clone(); const isShoe = /shoe/i.test(o.name + m.name);
      m.color = new THREE.Color(isShoe ? 0x1a1816 : spec.tint[Math.min(ci++, spec.tint.length - 1)]);
      m.roughness = isShoe ? 0.45 : 0.95; m.metalness = 0; if (m.map) m.map.colorSpace = THREE.SRGBColorSpace; o.material = m;
    });
    const rig = { name: n, root, bones, bind: {} };
    for (const [k, b] of Object.entries(bones)) rig.bind[k] = b.quaternion.clone();
    root.updateMatrixWorld(true);
    const wp = k => bones[k].getWorldPosition(new THREE.Vector3());
    rig.H = wp('head').y; rig.thigh = wp('thigh_l').distanceTo(wp('calf_l')); rig.calf = wp('calf_l').distanceTo(wp('foot_l')); rig.hipY = wp('thigh_l').y;
    const hs = THREE.MathUtils.clamp((rig.H + 0.2) / 1.78, 0.82, 1.08);      // children get slightly smaller heads in absolute size
    // find the body, collapse its head (real face) inside, and fit the mannequin head to the original head's size and centre
    let body = null; root.traverse(o => { if (o.isSkinnedMesh && o.material === GREEN) body = o; });
    const g = body.geometry, Pp = g.attributes.position, SI = g.attributes.skinIndex, SW = g.attributes.skinWeight, hb = body.skeleton.bones.findIndex(b => b.name === 'head');
    const box = new THREE.Box3(), v = new THREE.Vector3(), hv = [];
    for (let i = 0; i < Pp.count; i++) { let w = 0; for (let k = 0; k < 4; k++) if (SI.getComponent(i, k) === hb) w += SW.getComponent(i, k); if (w > 0.35) { v.fromBufferAttribute(Pp, i); box.expandByPoint(v); hv.push([i, w]); } }
    const ctr = box.getCenter(new THREE.Vector3()), size = box.getSize(new THREE.Vector3());
    if (!g.userData.faceless) { for (const [i, w] of hv) { v.fromBufferAttribute(Pp, i); v.lerp(ctr, Math.min(1, w * 1.2) * 0.32); Pp.setXYZ(i, v.x, v.y, v.z); } Pp.needsUpdate = true; g.computeVertexNormals(); g.userData.faceless = true; }
    rig.headGear = headGear(spec.hat, KNITC[n], 1); bones.head.add(rig.headGear);
    const wc = ctr.clone().applyMatrix4(body.bindMatrix).applyMatrix4(body.matrixWorld); bones.head.updateMatrixWorld(true);
    const local = bones.head.worldToLocal(wc.clone()); const sc = size.y / 0.235;
    rig.headGear.scale.setScalar(sc); rig.headGear.position.copy(local).add(new THREE.Vector3(0, -0.11 * sc, 0).applyQuaternion(bones.head.getWorldQuaternion(new THREE.Quaternion()).invert().multiply(root.getWorldQuaternion(new THREE.Quaternion()))));
    // tailored 1970 clothes grown from the body
    const TORSO = /pelvis|spine|clavicle|upperarm|lowerarm|neck/, kneeY = wp('calf_l').y, ankleY = wp('foot_l').y, wristOK = (b) => !/hand|thumb|index|middle|ring|pinky/.test(b);
    const hipY = rig.hipY;
    const bodyBones = body.skeleton.bones, domB = i => { let b = 0, w = -1; for (let k = 0; k < 4; k++) { const ww = SW.getComponent(i, k); if (ww > w) { w = ww; b = SI.getComponent(i, k); } } return bodyBones[b].name; };
    const ring = y => { const bx = new THREE.Box3(); for (let i = 0; i < Pp.count; i++) { if (!/pelvis|spine|thigh|neck|clavicle/.test(domB(i))) continue; v.fromBufferAttribute(Pp, i).applyMatrix4(body.bindMatrix); if (Math.abs(v.y - y) < 0.02) bx.expandByPoint(v); } return { w: bx.getSize(new THREE.Vector3()), c: bx.getCenter(new THREE.Vector3()) }; };
    const neckY = wp('neck_01').y, nk = ring(neckY + 0.02), sc2 = (rig.H + 0.2) / 1.78;
    if (spec.top === 'anorak') { const m = cloth(spec.topC); shell(body, (b, p) => TORSO.test(b) && wristOK(b) && !/neck/.test(b) && p.y > hipY + 0.03, (b, p) => /arm/.test(b) ? 0.026 : 0.04, m);
      { const hm = ring(hipY + 0.06); skirt(body, hipY + 0.09, hipY - 0.12 * sc2, hm.w.x / 2 + 0.03, hm.w.x / 2 + 0.045, hm.w.z / 2 + 0.035, m, { rows: 5, legs: 0.45, cz: hm.c.z }); }
      skirt(body, neckY + 0.05 * sc2, neckY - 0.06, nk.w.x / 2 + 0.02, nk.w.x / 2 + 0.085, nk.w.z / 2 + 0.03, m, { rows: 4, bone: 'spine_03', cz: nk.c.z }); }
    if (spec.top === 'coat') { shell(body, (b, p) => TORSO.test(b) && wristOK(b) && !/neck/.test(b) && p.y > hipY + 0.02, (b) => /arm/.test(b) ? 0.03 : 0.05, cloth(spec.topC));
      const bx = new THREE.Box3(); for (let i = 0; i < Pp.count; i += 3) { v.fromBufferAttribute(Pp, i).applyMatrix4(body.bindMatrix); if (Math.abs(v.y - (hipY + 0.07)) < 0.03 && Math.abs(v.x) < 0.3) bx.expandByPoint(v); }
      const hw = bx.getSize(new THREE.Vector3()), hc = bx.getCenter(new THREE.Vector3()); skirt(body, hipY + 0.12, kneeY - 0.04, hw.x / 2 + 0.048, hw.x / 2 + 0.16, hw.z / 2 + 0.052, cloth(spec.topC), { cz: hc.z, legs: 1.25 });
      skirt(body, neckY + 0.065, neckY - 0.07, nk.w.x / 2 + 0.024, nk.w.x / 2 + 0.095, nk.w.z / 2 + 0.034, cloth(spec.topC), { rows: 4, bone: 'spine_03', cz: nk.c.z }); }
    shell(body, (b, p) => /thigh|calf/.test(b) && p.y > ankleY + 0.04, (b) => /thigh/.test(b) ? 0.03 : 0.026, cloth(spec.legsC), 8);
    out[n] = rig;
  }
  return out;
}

// ---------- posing ----------
const _q = new THREE.Quaternion(), _pq = new THREE.Quaternion(), _a = new THREE.Vector3(), _b = new THREE.Vector3(), _d = new THREE.Vector3(), _rq = new THREE.Quaternion();
const CHILD = { upperarm_l: 'lowerarm_l', lowerarm_l: 'hand_l', upperarm_r: 'lowerarm_r', lowerarm_r: 'hand_r', thigh_l: 'calf_l', calf_l: 'foot_l', thigh_r: 'calf_r', calf_r: 'foot_r',
  spine_01: 'spine_02', spine_02: 'spine_03', spine_03: 'neck_01', neck_01: 'head', foot_l: 'ball_l', foot_r: 'ball_r', clavicle_l: 'upperarm_l', clavicle_r: 'upperarm_r' };
export function resetPose(rig) { for (const [k, q] of Object.entries(rig.bind)) rig.bones[k].quaternion.copy(q); rig.root.updateMatrixWorld(true); }
// aim `bone` so that its child lies along dir (character space); keeps the rest of the chain attached
export function aim(rig, bone, dir, amt = 1) {
  const b = rig.bones[bone], c = rig.bones[CHILD[bone]]; if (!b || !c || amt <= 0) return;
  rig.root.updateMatrixWorld(true); rig.root.getWorldQuaternion(_rq);
  b.getWorldPosition(_a); c.getWorldPosition(_b); const cur = _b.sub(_a).normalize();
  const want = _d.copy(dir).normalize().applyQuaternion(_rq);
  _q.setFromUnitVectors(cur, want); if (amt < 1) _q.slerp(new THREE.Quaternion(), 1 - amt);
  const bw = b.getWorldQuaternion(new THREE.Quaternion()); b.parent.getWorldQuaternion(_pq);
  b.quaternion.copy(_pq.invert().multiply(_q.multiply(bw))); b.updateMatrixWorld(true);
}
// rotate a bone about an axis given in character space (for spine bends, head turns)
export function turn(rig, bone, axis, ang) {
  const b = rig.bones[bone]; if (!b || !ang) return; rig.root.updateMatrixWorld(true); rig.root.getWorldQuaternion(_rq);
  const ax = axis.clone().normalize().applyQuaternion(_rq); _q.setFromAxisAngle(ax, ang);
  const bw = b.getWorldQuaternion(new THREE.Quaternion()); b.parent.getWorldQuaternion(_pq);
  b.quaternion.copy(_pq.invert().multiply(_q.multiply(bw))); b.updateMatrixWorld(true);
}
const S = Math.sin, C = Math.cos, X = V(1, 0, 0), Y = V(0, 1, 0), Z = V(0, 0, 1);
export function stand(r, t = 0, seed = 0) {
  resetPose(r);
  aim(r, 'upperarm_l', V(0.16, -1, 0.04)); aim(r, 'lowerarm_l', V(0.08, -1, 0.16)); aim(r, 'upperarm_r', V(-0.16, -1, 0.04)); aim(r, 'lowerarm_r', V(-0.08, -1, 0.16));
  aim(r, 'thigh_l', V(0.06, -1, 0.0)); aim(r, 'calf_l', V(0.04, -1, -0.02)); aim(r, 'thigh_r', V(-0.06, -1, 0.0)); aim(r, 'calf_r', V(-0.04, -1, -0.02));
  aim(r, 'foot_l', V(0.05, -0.25, 1)); aim(r, 'foot_r', V(-0.05, -0.25, 1));
  turn(r, 'spine_02', X, S(t * 1.6 + seed) * 0.012); turn(r, 'head', Y, S(t * 0.4 + seed * 3) * 0.06);
}
export function walk(r, ph, amt = 1) {      // ph: gait phase (radians)
  const s = S(ph), c = C(ph), sw = 0.42 * amt;
  aim(r, 'thigh_l', V(0.05, -C(s * sw), S(s * sw))); aim(r, 'thigh_r', V(-0.05, -C(-s * sw), S(-s * sw)));
  const kl = Math.max(0, c) * 0.9 * amt, kr = Math.max(0, -c) * 0.9 * amt;
  aim(r, 'calf_l', V(0.03, -C(s * sw - kl), S(s * sw - kl))); aim(r, 'calf_r', V(-0.03, -C(-s * sw - kr), S(-s * sw - kr)));
  aim(r, 'foot_l', V(0.05, -0.25 + kl * 0.4, 1)); aim(r, 'foot_r', V(-0.05, -0.25 + kr * 0.4, 1));
  aim(r, 'upperarm_l', V(0.14, -1, -s * 0.38 * amt)); aim(r, 'upperarm_r', V(-0.14, -1, s * 0.38 * amt));
  aim(r, 'lowerarm_l', V(0.08, -1, 0.3 - s * 0.3 * amt)); aim(r, 'lowerarm_r', V(-0.08, -1, 0.3 + s * 0.3 * amt));
  turn(r, 'spine_01', X, 0.05 * amt); turn(r, 'spine_02', Y, s * 0.06 * amt); turn(r, 'pelvis', Y, -s * 0.05 * amt);
  return -Math.abs(c) * 0.022 * amt;      // vertical bob for the root
}
export function point(r, a) {            // father: right arm out toward the find
  aim(r, 'upperarm_r', V(-0.95, 0.05, 0.55), a); aim(r, 'lowerarm_r', V(-0.9, 0.12, 0.6), a); turn(r, 'head', Y, -0.2 * a);
}
export function kneel(r, t) {           // right knee down, left foot planted, leaning to the ground
  resetPose(r);
  aim(r, 'thigh_l', V(0.12, -0.15, 1)); aim(r, 'calf_l', V(0.06, -1, -0.05)); aim(r, 'foot_l', V(0.05, -0.2, 1));
  aim(r, 'thigh_r', V(-0.1, -1, 0.15)); aim(r, 'calf_r', V(-0.04, -0.12, -1)); aim(r, 'foot_r', V(0, -0.9, -0.4));
  turn(r, 'spine_01', X, 0.35); turn(r, 'spine_02', X, 0.2 + S(t * 0.7) * 0.03); turn(r, 'neck_01', X, 0.25);
  aim(r, 'upperarm_r', V(-0.15, -0.75, 0.65)); aim(r, 'lowerarm_r', V(-0.05, -0.85, 0.5 + S(t * 0.9) * 0.1));
  aim(r, 'upperarm_l', V(0.2, -0.85, 0.35)); aim(r, 'lowerarm_l', V(-0.4, -0.1, 0.9));
  return -(r.hipY - r.thigh * 0.95 - 0.06);      // drop so the right knee touches the ground
}
export function write(r, t) {
  stand(r, t, 2);
  aim(r, 'upperarm_l', V(0.2, -0.9, 0.35)); aim(r, 'lowerarm_l', V(-0.35, 0.15, 0.92));
  aim(r, 'upperarm_r', V(-0.22, -0.9, 0.32)); aim(r, 'lowerarm_r', V(0.4, 0.05 + S(t * 9) * 0.03, 0.9));
  turn(r, 'spine_02', X, 0.1); turn(r, 'neck_01', X, 0.35); turn(r, 'head', X, 0.15);
}
export function photograph(r, t, up) {
  stand(r, t, 3);
  aim(r, 'upperarm_l', V(0.35, -0.35, 0.85), up); aim(r, 'lowerarm_l', V(-0.55, 0.75, 0.35), up);
  aim(r, 'upperarm_r', V(-0.35, -0.35, 0.85), up); aim(r, 'lowerarm_r', V(0.55, 0.75, 0.35), up);
  turn(r, 'spine_02', X, 0.12 * up); turn(r, 'neck_01', X, 0.12 * up);
}
export function lookAround(r, t) {
  stand(r, t, 4);
  aim(r, 'upperarm_l', V(0.3, -0.9, -0.3)); aim(r, 'lowerarm_l', V(-0.6, -0.3, -0.5)); aim(r, 'upperarm_r', V(-0.3, -0.9, -0.3)); aim(r, 'lowerarm_r', V(0.6, -0.3, -0.5));
  turn(r, 'neck_01', Y, S(t * 0.35) * 0.45); turn(r, 'head', Y, S(t * 0.35) * 0.25);
}
