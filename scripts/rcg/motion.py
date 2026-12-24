"""Motion library: mocap access, retargeting between rigs, looping, layering, two-bone IK and baked face tracks (30 fps)."""
import json, zipfile
import numpy as np
from scipy.interpolate import PchipInterpolator
from scipy.spatial.transform import Rotation as Ro
from . import source
FPS = 30.; PACK = source.SKILL / 'animations/mocap.npz'; ROOT = 'Bip01'
FACE_PART = ('MJaw', 'MBottomLip', 'MTongue', 'MUpperLip', 'MMiddleEyebrow', 'MNose', 'Mouth', 'Masseter', 'Caninus', 'EyeBlink', 'Upperlip', 'Cheek', 'Eyebrow')
is_body = lambda b: not any(z in b for z in FACE_PART)
POS = [ROOT, 'Bip01_Spine', 'Bip01_L_Clavicle', 'Bip01_R_Clavicle', 'Bip01_L_Thigh', 'Bip01_R_Thigh']
SIDED = ('mouthSmileWide', 'mouthSmile', 'eyeBlink', 'eyeWide', 'eyeSquint', 'cheekSquint', 'browDown', 'browOuterUp', 'mouthDimple', 'mouthStretch', 'mouthFrown', 'mouthPress', 'mouthLowerDown', 'mouthUpperUp', 'noseSneer', 'eyeLookUp', 'eyeLookDown', 'eyeLookIn', 'eyeLookOut')

class Rig:
    """Rest skeleton of one avatar, in metres."""
    def __init__(s, bones):
        s.names = [b['name'] for b in bones]; s.parent = {b['name']: b['parent'] for b in bones}; s.t = {b['name']: np.array(b['t'], float) * .01 for b in bones}; s.q = {b['name']: np.array(b['q'], float) / np.linalg.norm(b['q']) for b in bones}
        s.body = [n for n in s.names if is_body(n)]; s.J = {b['name']: np.array(b['world']).reshape(4, 4).T[:3, 3] * .01 for b in bones}
    def kids(s): k = {}; [k.setdefault(s.parent[b], b) for b in s.names if s.parent[b] in s.t and 'Finger' not in b and 'Eye' not in b and is_body(b)]; return k

def pack_write(names, prefixes, rests):
    out = {'_rests': np.frombuffer(json.dumps(rests).encode(), 'u1')}
    for n, p in zip(names, prefixes):
        m, g = source.read(p); T = max(m['tracks'].values()); B = [b['name'] for b in m['bones'] if is_body(b['name']) and b['name'] + '.quaternion' in m['tracks'] and b['name'] in rests['m_bones']]
        q = np.stack([np.repeat(a, T, 0) if len(a) != T else a for a in (g(b + '.quaternion').reshape(-1, 4) for b in B)], 1); q /= np.linalg.norm(q, axis=2, keepdims=True); st = np.abs(q - q[:1]).max((0, 2)) < 2e-4
        out[n + '|b'] = np.array(B); out[n + '|s'] = st; out[n + '|q0'] = np.round(q[0, st] * 32767).astype('i2'); out[n + '|q'] = np.round(q[:, ~st] * 32767).astype('i2')
        out[n + '|p'] = np.stack([np.repeat(a, T, 0) if len(a) != T else a for a in (g(b + '.position').reshape(-1, 3) for b in POS)], 1).astype('f4') * .01
    np.savez_compressed(PACK, **out)
_z = None
def pack():
    global _z
    if _z is None: _z = np.load(PACK, allow_pickle=False)
    return _z
def available(): return sorted({k.split('|')[0] for k in pack().files if '|' in k})
def rest_of(g): return Rig(json.loads(bytes(pack()['_rests']))[g])

def mocap(name, rig):
    """Load a clip and retarget it to rig (same joint rotations, limb lengths of the target)."""
    if name + '|b' not in pack().files: return remote(name, rig)
    z = pack(); B = [str(b) for b in z[name + '|b']]; st = z[name + '|s']; p = z[name + '|p'].astype(float); T = len(p); q = np.zeros((T, len(B), 4)); q[:, st] = z[name + '|q0'][None] / 32767.; q[:, ~st] = z[name + '|q'] / 32767.
    return assemble(name, B, q, p, rig)
def remote(name, rig):
    """Any other Rocketbox clip, for example 'm_dancing_cool': fetched on demand."""
    root = source.fetch([f'/Assets/Animations/*/{name}.max.fbx']) / 'Animations'; f = list(root.glob(f'*/{name}.max.fbx'))
    if not f: raise ValueError(f'No motion-capture clip called {name}')
    d = source.CACHE / 'dump' / name; d.parent.mkdir(exist_ok=True); source.dump('anim', [(f[0], d)]); m, g = source.read(d); T = max(m['tracks'].values()); fit = lambda a: np.repeat(a, T, 0) if len(a) != T else a; B = [b for b in rig.body if b + '.quaternion' in m['tracks']]
    return assemble(name, B, np.stack([fit(g(b + '.quaternion').reshape(-1, 4)) for b in B], 1), np.stack([fit(g(b + '.position').reshape(-1, 3)) for b in POS], 1) * .01, rig)
def assemble(name, B, q, p, rig):
    own = rest_of('f' if name.startswith('f_') else 'm'); k = rig.t[ROOT][1] / own.t[ROOT][1]; q = q / np.linalg.norm(q, axis=2, keepdims=True); c = dict(name=name, rot={}, pos={}, morph={}, t=np.arange(len(p)) / FPS, rig=rig)
    for i, b in enumerate(B):
        if b in rig.t: c['rot'][b] = cont(q[:, i])
    for b in rig.body:
        if b not in c['rot']: c['rot'][b] = np.repeat(rig.q[b][None], len(p), 0)
    for i, b in enumerate(POS): c['pos'][b] = p[:, i] * k if b == ROOT else rig.t[b] + (p[:, i] - own.t[b]) * k
    return c
def cont(q): q = q.copy(); s = np.sign((q[1:] * q[:-1]).sum(1)); s[s == 0] = 1; q[1:] *= np.cumprod(s)[:, None]; return q
def mixq(a, b, w): b = np.where((a * b).sum(1, keepdims=True) < 0, -b, b); q = a * (1 - w[:, None]) + b * w[:, None]; return q / np.linalg.norm(q, axis=1, keepdims=True)
def sample(c, ix):
    ix = np.asarray(ix, float); n = len(c['t']); a = np.clip(np.floor(ix).astype(int), 0, n - 1); b = np.minimum(a + 1, n - 1); f = np.clip(ix - a, 0, 1)
    return dict(name=c['name'], rig=c['rig'], morph={}, t=np.arange(len(ix)) / FPS, rot={k: cont(mixq(q[a], q[b], f)) for k, q in c['rot'].items()}, pos={k: p[a] * (1 - f[:, None]) + p[b] * f[:, None] for k, p in c['pos'].items()})
def join(a, b, k=10):
    """Play a, then b, cross-fading over k frames."""
    n = len(a['t']); r = sample(a, np.arange(n + len(b['t']) - k)); w = np.clip((np.arange(len(r['t'])) - (n - k)) / k, 0, 1); w = w * w * (3 - 2 * w); s = sample(b, np.clip(np.arange(len(r['t'])) - (n - k), 0, None))
    for x in r['rot']: r['rot'][x] = cont(mixq(r['rot'][x], s['rot'][x], w))
    for x in r['pos']: r['pos'][x] = r['pos'][x] * (1 - w[:, None]) + s['pos'][x] * w[:, None]
    return r
def looped(c, a, b, k=20):
    n = b - a; k = min(k, n // 3); m = sample(c, np.arange(a, b)); pre = sample(c, np.arange(a - k, a) if a >= k else np.full(k, a)); w = np.zeros(n); x = np.arange(1, k + 1) / k; w[-k:] = x * x * (3 - 2 * x); lead = lambda q: np.vstack([np.repeat(q[:1], n - k, 0), q])
    for z in m['rot']: m['rot'][z] = cont(mixq(m['rot'][z], lead(pre['rot'][z]), w))
    for z in m['pos']: m['pos'][z] = m['pos'][z] * (1 - w[:, None]) + lead(pre['pos'][z]) * w[:, None]
    r = sample(m, np.r_[np.arange(n), n - 1])
    for d in (r['rot'], r['pos']):
        for z in d: d[z][-1] = d[z][0]
    for z in r['rot']: r['rot'][z] = cont(r['rot'][z])
    return r
def curve(t, keys): k = np.array(keys, float); return PchipInterpolator(k[:, 0], k[:, 1])(np.clip(t, k[0, 0], k[-1, 0]))
def ease(a, b, t): x = np.clip((t - a) / (b - a), 0, 1); return x * x * (3 - 2 * x)
def turn(axis, a): a = np.atleast_1d(a); v = np.zeros((len(a), 3)); v[:, 'xyz'.index(axis)] = a; return Ro.from_rotvec(v)
def unit(v): return v / (np.linalg.norm(v, axis=-1, keepdims=True) + 1e-12)
def frame(x, y): x = unit(x); z = unit(np.cross(x, y)); return np.stack([x, np.cross(z, x), z], 2)
def tremble(t, f, seed): r = np.random.default_rng(seed); return sum(np.sin(2 * np.pi * f * k * t + r.uniform(0, 6.28)) * a for k, a in ((.61, .5), (1, .6), (1.47, .45), (2.13, .25)))
def fk(c):
    R, P, rig = {}, {}, c['rig']; n = len(c['t'])
    for b in rig.body:
        q = Ro.from_quat(c['rot'][b]); p = c['pos'].get(b); p = np.repeat(rig.t[b][None], n, 0) if p is None else p; a = rig.parent[b]
        if a in R: R[b] = R[a] * q; P[b] = P[a] + R[a].apply(p)
        else: R[b], P[b] = q, p
    return R, P
def add(c, b, R): c['rot'][b] = cont((Ro.from_quat(c['rot'][b]) * R).as_quat())
def root_turn(c, R): c['rot'][ROOT] = cont((R * Ro.from_quat(c['rot'][ROOT])).as_quat())
def limb(c, up, lo, end, target, pole, w):
    """Two-bone IK. The elbow and knee are pure hinges in this rig, which keeps joints anatomically valid."""
    R, P = fk(c); rig = c['rig']; L1, L2 = np.linalg.norm(rig.t[lo]), np.linalg.norm(rig.t[end]); d = target - P[up]; D = np.clip(np.linalg.norm(d, axis=1), .12, (L1 + L2) * .9985); a = unit(d); th = np.arccos(np.clip((D ** 2 - L1 ** 2 - L2 ** 2) / (2 * L1 * L2), -1, 1))
    al = unit(np.stack([L1 + L2 * np.cos(th), -L2 * np.sin(th), 0 * th], 1)); z = np.tile([0, 0, 1.], (len(D), 1)); bl = np.cross(z, al); b = unit(pole - (pole * a).sum(1, keepdims=True) * a); M = np.stack([a, b, np.cross(a, b)], 2) @ np.transpose(np.stack([al, bl, z], 2), (0, 2, 1))
    c['rot'][up] = cont(mixq(c['rot'][up], (R[rig.parent[up]].inv() * Ro.from_matrix(M)).as_quat(), w)); c['rot'][lo] = cont(mixq(c['rot'][lo], turn('z', -th).as_quat(), w))
def aim(c, bone, M, w): R, _ = fk(c); c['rot'][bone] = cont(mixq(c['rot'][bone], (R[c['rig'].parent[bone]].inv() * Ro.from_matrix(M)).as_quat(), w))
def arm(c, s, target, pole, w, fingers_dir=None, palm=None):
    n = len(c['t']); f = lambda v: np.tile(np.asarray(v, float), (n, 1)) if np.ndim(v) == 1 else v; limb(c, f'Bip01_{s}_UpperArm', f'Bip01_{s}_Forearm', f'Bip01_{s}_Hand', f(target), f(pole), w)
    if fingers_dir is not None: aim(c, f'Bip01_{s}_Hand', frame(f(fingers_dir), f(palm)), w)
def plant_feet(c, ref, dL=None, dR=None, pitch=None):
    R0, P0 = fk(ref); n = len(c['t']); w = np.ones(n)
    for s, d in (('L', dL), ('R', dR)):
        limb(c, f'Bip01_{s}_Thigh', f'Bip01_{s}_Calf', f'Bip01_{s}_Foot', P0[f'Bip01_{s}_Foot'] + (0 if d is None else d), np.tile([.1 if s == 'L' else -.1, 0, 1.], (n, 1)), w); F = R0[f'Bip01_{s}_Foot']; aim(c, f'Bip01_{s}_Foot', ((turn('x', pitch) * F) if pitch is not None else F).as_matrix(), w)
def hand_pose(c, s, shape, w):
    """shape: open | fist | point"""
    rig = c['rig']; op = mocap('m_wave_01', rig); fi = mocap('m_run_neutral', rig); n = len(w)
    for b in rig.body:
        if not b.startswith(f'Bip01_{s}_Finger'): continue
        src = fi if shape == 'fist' or (shape == 'point' and 'Finger1' not in b) else op; q = src['rot'][b.replace('_L_', '_R_')][42 if src is op else 6] * (np.array([-1, -1, 1, 1]) if s == 'L' else 1)
        if src is fi:                             # the captured run only half-closes the hand: extrapolate the curl to a real fist
            flip = np.array([-1, -1, 1, 1]) if s == 'L' else 1; o = Ro.from_quat(op['rot'][b.replace('_L_', '_R_')][42] * flip); q = (o * Ro.from_rotvec((o.inv() * Ro.from_quat(q)).as_rotvec() * (1.25 if 'Finger0' in b else 1.75 if shape == 'point' else 1.35))).as_quat()
        c['rot'][b] = cont(mixq(c['rot'][b], np.repeat(q[None], n, 0), w))
# ---------- face tracks
def morph(c, **k):
    for n, v in k.items():
        for m in ([n + 'Left', n + 'Right'] if n in SIDED else [n]): c['morph'][m] = np.clip(c['morph'].get(m, 0) + np.asarray(v) * np.ones(len(c['t'])), 0, 1)
def expression(c, name, w=1.): morph(c, **{k: v * w for k, v in EXPR[name].items()})
def blinks(c, times, depth=1.):
    t = c['t']; v = sum((np.interp(t, [x - .07, x, x + .04, x + .17], [0, 1, 1, 0], 0, 0) for x in times), 0 * t)
    for m in ('eyeBlinkLeft', 'eyeBlinkRight'): c['morph'][m] = np.maximum(c['morph'].get(m, 0), np.clip(v, 0, 1) * depth)
def blink_times(T, seed):
    r = np.random.default_rng(seed); x, o = r.uniform(.5, 1.5), []
    while x < T - .3:
        o.append(x)
        if r.random() < .15: o.append(x + .3)
        x += r.uniform(2.2, 4.6)
    return o
VIS = ['aa', 'E', 'I', 'O', 'U', 'nn', 'SS', 'DD', 'PP', 'RR', 'FF', 'KK', 'CH', 'TH']; VP = np.array([.17, .13, .12, .09, .05, .1, .08, .08, .06, .05, .03, .04, .03, .02])
def babble(c, rate=1., seed=5):
    """Speech-like mouth movement for shots without a recorded line."""
    t = c['t']; T = t[-1]; r = np.random.default_rng(seed); x, V, left, brow = .25, {}, 0, 0 * t
    while x < T - .5:
        if left <= 0: left = r.integers(7, 15); x += r.uniform(.28, .55) if x > .3 else 0; brow = brow + np.exp(-((t - x - .3) / .22) ** 2) * r.uniform(.15, .45); continue
        v = r.choice(VIS, p=VP / VP.sum()); d = r.uniform(.085, .15) * (1.25 if v in ('aa', 'O', 'E') else 1) / rate; a = r.uniform(.5, .9) * (.75 if v in ('aa', 'O') else .9); V[v] = np.maximum(V.get(v, 0 * t), a * np.exp(-((t - x) / (d * .62)) ** 2)); x += d; left -= 1
    for v, k in V.items(): morph(c, **{'viseme_' + v: k * .82})
    morph(c, jawOpen=np.clip(sum(V.values()), 0, 1) * .07, browInnerUp=brow * .7, browOuterUp=brow * .6)
def viseme_chart(c):
    t = c['t']; d = (t[-1] - .4) / len(VIS)
    for i, v in enumerate(VIS): morph(c, **{'viseme_' + v: ease(.2 + i * d, .2 + i * d + .1, t) * (1 - ease(.1 + (i + 1) * d, .22 + (i + 1) * d, t)) * .95})
LETTER = {'a': 'aa', 'e': 'E', 'i': 'I', 'y': 'I', 'o': 'O', 'u': 'U', 'w': 'U', 'm': 'PP', 'b': 'PP', 'p': 'PP', 'f': 'FF', 'v': 'FF', 't': 'DD', 'd': 'DD', 'n': 'nn', 'l': 'nn', 'k': 'KK', 'g': 'KK', 'c': 'KK', 'q': 'KK', 's': 'SS', 'z': 'SS', 'x': 'SS', 'r': 'RR', 'j': 'CH', 'h': None}
def speak(c, words, offset=0., strength=.85):
    """Drive the mouth from word timings [[text, start, end], ...] (seconds), e.g. from a TTS or transcription service."""
    t = c['t']; V = {}
    for w, a, b in words:
        w = w.lower()
        if w.startswith('[') or w.endswith(']'): continue
        w = w.replace('sh', 'j').replace('ch', 'j').replace('th', 't').replace('aa', 'a').replace('ee', 'i').replace('oo', 'u'); s = [LETTER[x] for x in w if LETTER.get(x)]
        s = [x for i, x in enumerate(s) if i == 0 or x != s[i - 1]]
        if not s: continue
        W = np.array([1.7 if x in ('aa', 'E', 'I', 'O', 'U') else .8 for x in s]); e = np.r_[0, np.cumsum(W)] / W.sum() * (b - a) + a + offset
        for x, p, q in zip(s, e[:-1], e[1:]): m, h = (p + q) / 2, max((q - p) * .62, .045); V[x] = np.maximum(V.get(x, 0 * t), np.exp(-((t - m) / h) ** 2) * strength * (.8 if x in ('aa', 'O') else .95))
    for x, k in V.items(): morph(c, **{'viseme_' + x: k})
    if V: morph(c, jawOpen=np.clip(sum(V.values()), 0, 1) * .06)
def posture(c, slump=0, head=0, w=1.):
    for b, k in (('Bip01_Spine1', .5), ('Bip01_Spine2', .5)): add(c, b, turn('z', np.radians(slump * k) * w * np.ones(len(c['t']))))
    for b, k in (('Bip01_Neck', .5), ('Bip01_Head', .5)): add(c, b, turn('z', np.radians(head * k) * w * np.ones(len(c['t']))))
EXPR = {k: v for k, v in json.load(open(source.SKILL / 'animations/expressions.json')).items() if not k.startswith('_')}
