"""Fetches and loads the Microsoft Rocketbox source assets (MIT licence). Everything is cached, so it is downloaded once per workspace."""
import json, os, pathlib, shutil, subprocess
import numpy as np

SKILL = pathlib.Path(__file__).resolve().parents[2]
CACHE = pathlib.Path(os.environ.get('RCG_CACHE', pathlib.Path.home() / '.cache' / 'rcg'))
REPO = 'https://github.com/microsoft/Microsoft-Rocketbox.git'
R = np.array([[1, 0, 0], [0, 0, 1], [0, -1, 0.]])      # Rocketbox is Z-up in centimetres; we work Y-up in metres, facing +Z

def run(cmd, **k):
    r = subprocess.run([str(c) for c in cmd], capture_output=True, text=True, **k)
    if r.returncode: raise RuntimeError(f"{' '.join(map(str, cmd[:4]))} failed:\n{r.stderr[-1500:] or r.stdout[-1500:]}")
    return r.stdout

def setup(verbose=True):
    """Clone the asset repository without its contents, and install three.js for the FBX reader."""
    CACHE.mkdir(parents=True, exist_ok=True); repo = CACHE / 'rocketbox'
    if not (repo / '.git').exists():
        shutil.rmtree(repo, ignore_errors=True); run(['git', 'clone', '--depth', '1', '--filter=blob:none', '--no-checkout', REPO, repo])
        run(['git', 'sparse-checkout', 'init', '--no-cone'], cwd=repo); (repo / '.git/info/sparse-checkout').write_text('/LICENSE.md\n'); run(['git', 'checkout'], cwd=repo)
    if not (CACHE / 'node_modules/three').exists():
        (CACHE / 'package.json').write_text('{"private":true}'); run(['npm', 'i', '--no-audit', '--no-fund', 'three@0.170.0'], cwd=CACHE)
    if verbose: print('setup ok:', CACHE)

def fetch(patterns):
    repo = CACHE / 'rocketbox'; setup(False); f = repo / '.git/info/sparse-checkout'; have = f.read_text().splitlines(); new = [p for p in patterns if p not in have]
    if new: f.write_text('\n'.join(have + new) + '\n'); run(['git', 'checkout'], cwd=repo)
    return repo / 'Assets'

def dump(kind, pairs):
    """kind 'mesh' or 'anim'; pairs = [(fbx, prefix)]"""
    todo = [(a, b) for a, b in pairs if not pathlib.Path(str(b) + '.json').exists()]
    if todo: run(['node', SKILL / 'scripts/fbx_dump.mjs', kind, *[x for p in todo for x in p]], env={**os.environ, 'RCG_NODE_MODULES': str(CACHE / 'node_modules')})

def read(prefix):
    m = json.load(open(str(prefix) + '.json')); a = np.memmap(str(prefix) + '.bin', '<f4', 'r'); return m, lambda k: np.asarray(a[m['arrays'][k][0]:sum(m['arrays'][k])], 'f8')

def folder(name): return ('Adults' if '_Adult_' in name or name.startswith('Female_Party') else 'Professions')

def avatar(name):
    """Load one avatar as triangle soup in metres. Returns a dict: p n uv si sw mat mp bones rig prefix tex."""
    root = fetch([f'/Assets/Avatars/{folder(name)}/{name}/Export/*', f'/Assets/Avatars/{folder(name)}/{name}/Textures/*_color.tga', f'/Assets/Avatars/{folder(name)}/{name}/Textures/*_normal.tga']) / 'Avatars' / folder(name) / name
    if not root.exists(): raise ValueError(f'No Rocketbox avatar called {name}')
    d = CACHE / 'dump'; d.mkdir(exist_ok=True); dump('mesh', [(root / 'Export' / f'{name}_facial.fbx', d / name)]); m, g = read(d / name)
    o = dict(name=name, p=g('p').reshape(-1, 3) @ R.T * .01, n=g('n').reshape(-1, 3) @ R.T, uv=g('uv').reshape(-1, 2), si=g('si').reshape(-1, 4).astype(int), sw=g('sw').reshape(-1, 4), rig=m['bones'])
    names = [b['name'] for b in m['bones']]; ix = np.array([names.index(b) for b in m['skinBones']]); o['si'] = ix[np.minimum(o['si'], len(ix) - 1)] * (o['sw'] > 0)
    o['mp'] = {k.split('.')[-1]: g(f'm{i}').reshape(-1, 3) @ R.T * .01 for i, k in enumerate(m['morphs'])}
    mat = np.zeros(len(o['p']), int)
    for x in m['groups'] or [dict(start=0, count=len(mat), materialIndex=0)]: mat[x['start']:x['start'] + x['count']] = x['materialIndex']
    o['prefix'] = m['mats'][0].rsplit('_', 1)[0]; o['mats'] = m['mats']; o['mat'] = np.array([x.rsplit('_', 1)[-1] for x in m['mats']])[mat]; o['texdir'] = root / 'Textures'
    return o

def texture(o, part, kind='color'):
    """2048 px BGR(A) image, or None"""
    import cv2
    from PIL import Image
    f = o['texdir'] / f"{o['prefix']}_{part}_{kind}.tga"
    if not f.exists():
        c = [x for x in o['texdir'].glob(f'*_{part}_{kind}.tga')]
        if not c: return None
        f = c[0]
    i = np.array(Image.open(f)); i = i[..., [2, 1, 0] + ([3] if i.shape[2] == 4 else [])].copy()
    return cv2.resize(i, (2048, 2048), interpolation=cv2.INTER_AREA) if part != 'opacity' and i.shape[:2] != (2048, 2048) else i

def subset(o, mask):
    r = {k: v for k, v in o.items()}
    for k in ('p', 'n', 'uv', 'si', 'sw', 'mat'): r[k] = o[k][mask]
    r['mp'] = {k: v[mask] for k, v in o['mp'].items()}; return r

def match_rig(o, rig_bones, tolerance=.012):
    """Re-index skin weights to another avatar's bone order (order differs between some avatars) and report rest-pose differences."""
    a = {b['name']: b for b in o['rig']}; names = [b['name'] for b in rig_bones]; par = {b['name']: b['parent'] for b in o['rig']}; lut = []
    for b in o['rig']:
        n = b['name']
        while n not in names: n = par.get(n, names[0]) if n in par else names[0]
        lut.append(names.index(n))
    o = dict(o); o['si'] = np.array(lut)[o['si']] * (o['sw'] > 0); pos = lambda b: np.array(b['world'])[12:15] * .01
    o['shift'] = max(np.linalg.norm(pos(a[b['name']]) - pos(b)) for b in rig_bones if b['name'] in a and 'Finger' not in b['name'] and 'Eye' not in b['name']); return o
