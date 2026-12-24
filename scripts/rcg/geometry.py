"""Mesh operations: welding, curvature-following tessellation, neck fitting, body build and facial proportions."""
import numpy as np
from collections import Counter

def morph_names(mp):
    k = [x for x in mp if (x.startswith('AK_') and not any(z in x for z in ('JawLeft', 'JawRight', 'MouthLeft', 'MouthRight', 'TongueOut'))) or x.startswith('AA_VI')]
    return [x for x in k if x != 'AA_VI_00_Sil'] + ['AU_12_L_LipCornerPuller', 'AU_12_R_LipCornerPuller']
def public_name(k):
    if k.startswith('AA_'): return 'viseme_' + k.split('_')[-1]
    if k.startswith('AU_12'): return 'mouthSmileWide' + ('Left' if '_L_' in k else 'Right')
    x = k.split('_', 2)[-1]; return x[0].lower() + x[1:]
def pos_id(p): return np.unique(np.round(p * 1e5).astype(int), axis=0, return_inverse=True)[1].reshape(-1)
def weld(o, morphs=False):
    key = np.round(np.hstack([o['p'] * 1e5, o['n'] * 50, o['uv'] * 1e5]), 0).astype(int); _, f, inv = np.unique(key, axis=0, return_index=True, return_inverse=True); t = inv.reshape(-1, 3)
    r = {k: o[k][f] for k in ('p', 'n', 'uv', 'si', 'sw')}; r['mp'] = {k: o['mp'][k][f] for k in morph_names(o['mp'])} if morphs else {}
    r['t'] = t[(t[:, 0] != t[:, 1]) & (t[:, 1] != t[:, 2]) & (t[:, 0] != t[:, 2])]; return r
def boundary(o):
    i = pos_id(o['p']); E = Counter(tuple(sorted(e)) for x in i[o['t']] for e in ((x[0], x[1]), (x[1], x[2]), (x[2], x[0]))); return i, [e for e, n in E.items() if n == 1]
def loops(o):
    """Ordered open-edge loops as position arrays."""
    i, E = boundary(o); pos = {}; [pos.setdefault(k, p) for k, p in zip(i, o['p'])]; adj = {}
    for a, b in E: adj.setdefault(a, []).append(b); adj.setdefault(b, []).append(a)
    seen, out = set(), []
    for s in adj:
        if s in seen: continue
        st, comp = [s], []
        while st:
            v = st.pop()
            if v in seen: continue
            seen.add(v); comp.append(v); st += [x for x in adj[v] if x not in seen]
        out.append(np.array([pos[v] for v in comp]))
    return out
def fit_neck(head, body, neck, down=.012):
    """Glue the open lower edge of a head from one avatar to the collar of another avatar. neck = neck joint position."""
    span = lambda l: np.ptp(l[:, 0])
    near = [l for l in loops(body) if len(l) > 7 and .10 < span(l) < .30 and np.linalg.norm(l.mean(0) - neck) < .16]; hr = [l for l in loops(head) if len(l) > 7 and span(l) > .09 and abs(l[:, 0].mean()) < .02 and l[:, 1].mean() < neck[1] + .09]
    if not near or not hr: return None
    collar = min(near, key=lambda l: abs(span(l) - .16) + .5 * np.linalg.norm(l.mean(0) - neck)); an = max(hr, key=span); c = collar.mean(0)
    ang = lambda q: np.arctan2(q[:, 0], q[:, 2] - c[2]); s = np.argsort(ang(collar)); cr = collar[s]; a = ang(cr); a3 = np.r_[a - 2 * np.pi, a, a + 2 * np.pi]; c3 = np.vstack([cr] * 3)
    tg = np.stack([np.interp(ang(an), a3, c3[:, k]) for k in range(3)], 1); inw = np.stack([-tg[:, 0], 0 * tg[:, 0], -(tg[:, 2] - c[2])], 1); inw /= np.linalg.norm(inw, axis=1, keepdims=True) + 1e-9
    tg = tg + inw * .0015 - [0, down, 0]; d = np.linalg.norm(head['p'][:, None] - an[None], axis=2); w = np.exp(-(d / .022) ** 2); f = np.clip(1 - d.min(1) / .06, 0, 1); f = f * f * (3 - 2 * f)
    head['p'] = head['p'] + (w @ (tg - an)) / (w.sum(1, keepdims=True) + 1e-9) * f[:, None]; return float(np.linalg.norm(tg - an, axis=1).max())
def tessellate(o, nb, flat=None):
    """One PN-triangle step: 4x triangles that follow the surface curvature; weights, UVs and face shapes are interpolated."""
    pid = pos_id(o['p']); n = np.zeros((pid.max() + 1, 3)); np.add.at(n, pid, o['n']); n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; N = n[pid]; t = o['t']; P = o['p']
    u, inv = np.unique(np.sort(np.vstack([t[:, [0, 1]], t[:, [1, 2]], t[:, [2, 0]]]), 1), axis=0, return_inverse=True); a, b = u.T; d = P[b] - P[a]
    off = -((d * N[a]).sum(1, keepdims=True) * N[a] + (-d * N[b]).sum(1, keepdims=True) * N[b]) / 8; L = np.linalg.norm(d, axis=1, keepdims=True); ol = np.linalg.norm(off, axis=1, keepdims=True); off *= np.minimum(1, .16 * L / (ol + 1e-12))
    if flat is not None: off[flat[a] | flat[b]] = 0
    nn = o['n'][a] + o['n'][b]; nn /= np.linalg.norm(nn, axis=1, keepdims=True) + 1e-12; D = np.zeros((len(a), nb)); I = np.arange(len(a))
    for k in range(4): np.add.at(D, (I, o['si'][a, k]), o['sw'][a, k] / 2); np.add.at(D, (I, o['si'][b, k]), o['sw'][b, k] / 2)
    si = np.argsort(-D, 1)[:, :4]; sw = np.take_along_axis(D, si, 1); sw /= sw.sum(1, keepdims=True); m = len(P) + inv.reshape(3, -1).T
    return dict(p=np.vstack([P, (P[a] + P[b]) / 2 + off]), n=np.vstack([o['n'], nn]), uv=np.vstack([o['uv'], (o['uv'][a] + o['uv'][b]) / 2]), si=np.vstack([o['si'], si * (sw > 0)]), sw=np.vstack([o['sw'], sw]),
        mp={k: np.vstack([v, (v[a] + v[b]) / 2]) for k, v in o['mp'].items()}, t=np.vstack([np.c_[t[:, 0], m[:, 0], m[:, 2]], np.c_[m[:, 0], t[:, 1], m[:, 1]], np.c_[m[:, 2], m[:, 1], t[:, 2]], m]))

BODY = {'slim': dict(Spine2=.95, Spine1=.90, Spine=.93, Pelvis=.95, Thigh=.93, Calf=.95, UpperArm=.92, Forearm=.94), 'average': {},
        'athletic': dict(Spine2=1.05, Spine1=.97, Thigh=1.03, Calf=1.03, UpperArm=1.08, Forearm=1.04), 'muscular': dict(Spine2=1.12, Spine1=1.02, Spine=1.0, Thigh=1.10, Calf=1.08, UpperArm=1.22, Forearm=1.12),
        'stocky': dict(Spine2=1.10, Spine1=1.20, Spine=1.20, Pelvis=1.12, Thigh=1.13, Calf=1.10, UpperArm=1.13, Forearm=1.10), 'heavy': dict(Spine2=1.17, Spine1=1.34, Spine=1.34, Pelvis=1.22, Thigh=1.22, Calf=1.14, UpperArm=1.22, Forearm=1.14)}
FACE_BY_BODY = {'heavy': dict(jaw=.07, cheeks=.10), 'stocky': dict(jaw=.05, cheeks=.07), 'slim': dict(jaw=-.03, cheeks=-.02), 'muscular': dict(jaw=.05)}
def build(o, J, names, kids, body):
    """Thicken or slim limbs and trunk around the bones; the skeleton itself never moves, so every animation still fits."""
    disp = np.zeros_like(o['p']); sc = BODY[body] if isinstance(body, str) else body
    for i, b in enumerate(names):
        s = sc.get(b.replace('Bip01_', '').replace('L_', '').replace('R_', ''))
        if s is None: continue
        a = J[b]; ax = J[{'Bip01_Spine2': 'Bip01_Neck', 'Bip01_Spine': 'Bip01_Spine1', 'Bip01_Pelvis': 'Bip01_Spine1'}.get(b, kids.get(b, b))] - a; ax = ax / (np.linalg.norm(ax) + 1e-9)
        w = ((o['si'] == i) * o['sw']).sum(1); v = o['p'] - a; v = v - (v @ ax)[:, None] * ax; disp += w[:, None] * v * (s - 1)
    o['p'] = o['p'] + disp
def tuck(o, hip, depth=.011):
    r = o['p'] * [1, 0, 1]; k = np.clip((o['p'][:, 1] - (hip + .005)) / .05, 0, 1); o['p'] = o['p'] - r / (np.linalg.norm(r, axis=1, keepdims=True) + 1e-9) * (depth * k)[:, None]
def face(o, lm, **f):
    """Facial proportions, each about -1..1 scaled inside: jaw, cheeks, chin, nose, lips, brow_ridge. lm = landmarks from the avatar itself."""
    p = o['p']; x, y, z = p.T; e, m = lm['eye_y'], lm['mouth_y']; h = e - m; fz = lm['face_z']; g = lambda c, s: np.exp(-((y - c) / (s * h)) ** 2); front = np.clip((z + .02) / .04, 0, 1)
    dx = x * (g(m - .25 * h, .30) * f.get('jaw', 0) + g(m + .22 * h, .36) * f.get('cheeks', 0)) * front
    dx = dx + x * np.exp(-((y - (m + .38 * h)) / (.14 * h)) ** 2 - (x / .024) ** 2) * np.clip((z - fz + .035) / .02, 0, 1) * f.get('nose', 0)
    dy = -np.exp(-((y - (m - .50 * h)) / (.18 * h)) ** 2 - (x / .03) ** 2) * front * f.get('chin', 0) * .012
    dz = np.exp(-((y - m) / (.11 * h)) ** 2 - (x / .022) ** 2) * np.clip((z - fz + .045) / .015, 0, 1) * f.get('lips', 0) * .012 + np.exp(-((y - (e + .2 * h)) / (.12 * h)) ** 2) * np.clip((z - fz + .05) / .02, 0, 1) * f.get('brow_ridge', 0) * .008
    o['p'] = p + np.stack([dx, dy, dz], 1)
