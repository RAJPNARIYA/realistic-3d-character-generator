#!/usr/bin/env python3
"""Checks a generated character: file structure, skin weights, height, face shapes, and every animation frame for unnatural motion.
validate.py <character folder or .glb>   exit code 1 if anything fails. Warnings mark things to look at, not errors."""
import json, pathlib, struct, sys
import numpy as np
from scipy.spatial.transform import Rotation as Ro
CT = {5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4', 5122: '<i2', 5120: 'i1'}; NC = {'SCALAR': 1, 'VEC2': 2, 'VEC3': 3, 'VEC4': 4, 'MAT4': 16}
class File:
    def __init__(s, p):
        b = open(p, 'rb').read(); assert b[:4] == b'glTF' and struct.unpack('<I', b[8:12])[0] == len(b), 'not a complete GLB'; n = struct.unpack('<I', b[12:16])[0]; s.j = json.loads(b[20:20 + n]); s.b = b[28 + n:]
    def get(s, i):
        a = s.j['accessors'][i]; n = NC[a['type']]; r = np.zeros((a['count'], n)) if 'bufferView' not in a else s.raw(a['bufferView'], a['componentType'], a['count'] * n, a.get('byteOffset', 0)).reshape(-1, n).astype(float)
        if a.get('normalized'): r = np.maximum(r / np.iinfo(np.dtype(CT[a['componentType']])).max, -1)
        if 'sparse' in a: q = a['sparse']; ix = s.raw(q['indices']['bufferView'], q['indices']['componentType'], q['count']); r[ix] = s.raw(q['values']['bufferView'], 5126, q['count'] * n).reshape(-1, n)
        return r
    def raw(s, v, ct, n, o=0): v = s.j['bufferViews'][v]; return np.frombuffer(s.b, CT[ct], n, v.get('byteOffset', 0) + o)
def check(path):
    path = pathlib.Path(path); f = next(path.glob('*.glb')) if path.is_dir() else path; man = json.load(open(path / 'viewer/manifest.json')) if path.is_dir() and (path / 'viewer/manifest.json').exists() else {}; cl = {c['id']: c for c in man.get('clips', [])}; G = File(f); j = G.j; err, warn = [], []
    N = j['nodes']; J = j['skins'][0]['joints']; names = [N[i]['name'] for i in J]; par = {}; [par.update({c: i}) for i, n in enumerate(N) for c in n.get('children', [])]; ib = G.get(j['skins'][0]['inverseBindMatrices']).reshape(-1, 4, 4).transpose(0, 2, 1); bind = np.linalg.inv(ib); lo, hi, tris = 9, -9, 0
    for m in j['meshes']:
        for p in m['primitives']:
            P = G.get(p['attributes']['POSITION']); W = G.get(p['attributes']['WEIGHTS_0']); I = G.get(p['indices']); tris += len(I) // 3
            if not np.isfinite(P).all(): err.append(f"{m['name']}: broken vertex positions")
            if abs(W.sum(1) - 1).max() > .02: err.append(f"{m['name']}: skin weights do not add up to 1")
            if I.max() >= len(P): err.append(f"{m['name']}: index out of range")
            if m['name'] not in ('Lens', 'Glasses'): lo = min(lo, P[:, 1].min()); hi = max(hi, P[:, 1].max())
            if 'targets' in p and len(p['targets']) != len(m['extras']['targetNames']): err.append('face shape names do not match')
    H = hi - lo
    if man and abs(H - man['height']) > .004: err.append(f"height is {H * 100:.1f} cm, configuration says {man['height'] * 100:.1f}")
    if tris > 90000: warn.append(f'{tris:,} triangles may be slow on phones')
    k = H / 1.78; B = {n: i for i, n in enumerate(names)}; hinge = [n for n in names if n.endswith('_Calf') or n.endswith('_Forearm')]; rows = []; chestw = np.linalg.norm(bind[B['Bip01_L_UpperArm']][:3, 3] - bind[B['Bip01_R_UpperArm']][:3, 3]) / 2
    # body cross-section for the clipping test: how far the front of the shirt is from the spine
    for a in j['animations']:
        ch = {(N[c['target']['node']]['name'], c['target']['path']): (G.get(a['samplers'][c['sampler']]['input'])[:, 0], G.get(a['samplers'][c['sampler']]['output'])) for c in a['channels']}; T = max(t[-1] for t, _ in ch.values()); t = np.linspace(0, T, int(round(T * 30)) + 1); R, P, loc = {}, {}, {}; e0 = len(err)
        def at(n, path_, d):
            if (n, path_) not in ch: return np.repeat(np.array(d, float)[None], len(t), 0)
            x, v = ch[(n, path_)]; o = np.stack([np.interp(t, x, v[:, i]) for i in range(v.shape[1])], 1); return o / np.linalg.norm(o, axis=1, keepdims=True) if path_ == 'rotation' else o
        for i in J:
            n = N[i]['name']; q = Ro.from_quat(at(n, 'rotation', N[i]['rotation'])); p = at(n, 'translation', N[i]['translation']); loc[n] = q; u = par.get(i); u = N[u]['name'] if u in J else None
            if u: R[n] = R[u] * q; P[n] = P[u] + R[u].apply(p)
            else: R[n], P[n] = q, p
        meta = cl.get(a['name'], {}); note = []
        for n in hinge:
            v = loc[n].as_rotvec(degrees=True)
            if np.abs(v[:, :2]).max() > 6 or v[:, 2].max() > 6 or v[:, 2].min() < -158: err.append(f"{a['name']}: {n.replace('Bip01_', '')} bends outside its natural range")
        ft = np.stack([P[f'Bip01_{s}_Toe0'][:, 1] for s in 'LR'], 1)
        if ft.min() < -.035 * k: err.append(f"{a['name']}: a foot goes {-ft.min() * 100:.1f} cm through the floor")
        if a['name'] != 'jump' and ft.min(1).max() > .14 * k and not meta.get('speed'): warn.append(f"{a['name']}: both feet leave the floor by {ft.min(1).max() * 100:.0f} cm")
        sp = max((np.linalg.norm(np.diff(P[n], axis=0), axis=1).max() * 30, n) for n in ('Bip01_Head', 'Bip01_L_Hand', 'Bip01_R_Hand', 'Bip01_L_Foot', 'Bip01_R_Foot'))
        if sp[0] > 11.5 * k: err.append(f"{a['name']}: {sp[1].replace('Bip01_', '')} moves {sp[0]:.1f} m/s, faster than a person can")
        if meta.get('loop'):
            d = max(np.linalg.norm(P[n][-1] - P[n][0]) for n in ('Bip01_Head', 'Bip01_L_Hand', 'Bip01_R_Hand', 'Bip01_L_Foot', 'Bip01_R_Foot'))
            if d > .01: err.append(f"{a['name']}: loop does not close ({d * 100:.1f} cm jump)")
        C = R['Bip01_Spine2'].inv(); worst = 0
        for s in 'LR':
            h = C.apply((P[f'Bip01_{s}_Hand'] * .45 + P[f'Bip01_{s}_Finger2'] * .55) - P['Bip01_Spine2']) / k; up, fr, sd = h[:, 0], h[:, 1] * np.sign(C.apply([[0, 0, 1.]] * len(t))[:, 1].mean() or 1), h[:, 2]   # chest frame: up, front, side
            body = 1 - ((sd / (chestw / k * .80)) ** 2 + ((fr - .02) / .115) ** 2); worst = max(worst, np.where((up > -.30) & (up < .10), body, -1).max())
        if worst > .30: warn.append(f"{a['name']}: a hand comes very close to or inside the torso, check it visually")
        rows.append((a['name'], T, len(ch), sp[0], ft.min() * 100, 'FAIL' if len(err) > e0 else 'ok'))
    return dict(file=str(f), size=f.stat().st_size, height=H, tris=tris, joints=len(J), shapes=len(j['meshes'][[('targets' in m['primitives'][0]) for m in j['meshes']].index(True)]['extras']['targetNames']), rows=rows, errors=err, warnings=warn)
if __name__ == '__main__':
    if len(sys.argv) < 2: sys.exit(__doc__)
    r = check(sys.argv[1]); print(f"validation: {r['size'] / 1e6:.1f} MB, {r['height'] * 100:.1f} cm, {r['tris']:,} triangles, {r['joints']} joints, {r['shapes']} face shapes, {len(r['rows'])} animations")
    if '-v' in sys.argv: [print(f"  {n:14}{T:6.1f} s  top speed {s:4.1f} m/s  lowest toe {y:5.1f} cm  {k}") for n, T, _, s, y, k in r['rows']]
    [print('  warning:', w) for w in r['warnings']]; [print('  ERROR:', e) for e in r['errors']]; print('  result:', 'FAILED' if r['errors'] else 'passed'); sys.exit(bool(r['errors']))
