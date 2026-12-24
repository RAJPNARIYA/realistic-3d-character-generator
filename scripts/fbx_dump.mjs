// Reads Rocketbox FBX files in plain Node (no browser) and writes compact binary dumps.
// usage: node fbx_dump.mjs mesh in.fbx out_prefix   |   node fbx_dump.mjs anim in.fbx out_prefix
import fs from 'node:fs'; import path from 'node:path'; import {createRequire} from 'node:module'; import {pathToFileURL} from 'node:url';
const nm = process.env.RCG_NODE_MODULES; const base = pathToFileURL(path.join(nm, 'three') + '/').href;
const fake = () => ({addEventListener() {}, removeEventListener() {}, set src(v) {}, style: {}, getContext: () => null});
globalThis.window ??= globalThis; globalThis.document ??= {createElementNS: fake, createElement: fake}; globalThis.self ??= globalThis;
const warn = console.warn; console.warn = (...a) => /TGA loader|polygons with more|unsupported|Vertex has more/i.test(String(a[0])) ? 0 : warn(...a);
const {FBXLoader} = await import(base + 'examples/jsm/loaders/FBXLoader.js');
const [mode, ...rest] = process.argv.slice(2);
for (let i = 0; i + 1 < rest.length; i += 2) {
  const buf = fs.readFileSync(rest[i]), o = new FBXLoader().parse(buf.buffer.slice(buf.byteOffset, buf.byteOffset + buf.byteLength), ''); o.updateMatrixWorld(true);
  const chunks = [], meta = {bones: [], arrays: {}}; let off = 0;
  const put = (k, a) => { const f = a instanceof Float32Array ? a : Float32Array.from(a); chunks.push(Buffer.from(f.buffer, f.byteOffset, f.byteLength)); meta.arrays[k] = [off, f.length]; off += f.length; };
  o.traverse(b => { if (b.isBone) meta.bones.push({name: b.name, parent: b.parent.name, world: b.matrixWorld.toArray(), t: b.position.toArray(), q: b.quaternion.toArray()}); });
  if (mode === 'mesh') {
    let m; o.traverse(x => { if (x.isSkinnedMesh && (!m || x.geometry.attributes.position.count > m.geometry.attributes.position.count)) m = x; });
    const g = m.geometry, A = g.attributes; Object.assign(meta, {mats: [].concat(m.material).map(x => x.name), groups: g.groups, skinBones: m.skeleton.bones.map(b => b.name), morphs: Object.keys(m.morphTargetDictionary || {})});
    put('p', A.position.array); put('n', A.normal.array); put('uv', A.uv.array); put('si', A.skinIndex.array); put('sw', A.skinWeight.array);
    (g.morphAttributes.position || []).forEach((x, k) => put('m' + k, x.array));
  } else {
    const c = o.animations[0]; meta.dur = c.duration; meta.tracks = {};
    for (const t of c.tracks) if (!/scale$/.test(t.name)) { put(t.name, t.values); meta.tracks[t.name] = t.times.length; }
  }
  fs.writeFileSync(rest[i + 1] + '.bin', Buffer.concat(chunks)); fs.writeFileSync(rest[i + 1] + '.json', JSON.stringify(meta));
  console.log('ok', path.basename(rest[i]));
}
