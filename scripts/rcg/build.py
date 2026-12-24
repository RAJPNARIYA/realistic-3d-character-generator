"""Turns a resolved configuration into a rigged, animated GLB plus a preview folder."""
import json, os, pathlib, shutil, tempfile
import numpy as np
from . import source, geometry as geo, paint, accessories as acc, motion as mo, recipes, config
from .glb import GLB
NOTICE = 'Derived from Microsoft Rocketbox (MIT License, Copyright (c) 2020 Microsoft)'

def landmarks(o):
    """Eye and mouth heights measured from this head's own face shapes."""
    far = lambda k: o['p'][np.linalg.norm(o['mp'][k], axis=1).argmax()]; J = mo.Rig(o['rig']).J; m = o['mat'] == 'head'; p = o['p'][m]
    return dict(eye_y=J['Bip01_LEye'][1], mouth_y=far('AK_38_MouthPucker')[1], face_z=p[(abs(p[:, 0]) < .03) & (p[:, 1] < J['Bip01_LEye'][1])][:, 2].max())

def gesture_clip(name, d, rig, cfg, seed):
    g = 'm' if cfg['gender'] == 'male' else 'f'; per = config.OPT['personalities'][cfg['personality']]
    if d['kind'] == 'authored': c = getattr(recipes, d['recipe'])(rig); c['name'] = name; return c
    src = mo.mocap(d['source'].replace('{g}', g), rig); n = len(src['t']); a = int(d.get('start', 0) * mo.FPS); b = min(n, int(d.get('end', 1e9) * mo.FPS)); speed = None
    if d.get('cycle'):                                   # locomotion: take the travel out, keep the bob, and store ground speed
        z = src['pos'][mo.ROOT][:, 2]; T = src['t'][-1]; speed = float((z[-1] - z[0]) / T)
        for k in src['pos']: src['pos'][k] = src['pos'][k] - (src['pos'][k][-1] - src['pos'][k][0]) * (src['t'] / T)[:, None]
    if d.get('repeat'): c = mo.sample(src, np.r_[np.tile(np.arange(n - 1), d['repeat']), n - 1])
    elif d.get('loop') and (a > 0 or b < n): c = mo.looped(src, a, b)
    else: c = mo.sample(src, np.arange(a, b))
    if not d.get('loop') and (a > 0 or b < n):           # one-shot slices start and end in the standing pose
        idle = mo.sample(mo.mocap(f'{g}_idle_neutral_01', rig), np.zeros(len(c['t']))); w = mo.ease(0, .5, c['t']) * (1 - mo.ease(c['t'][-1] - .7, c['t'][-1], c['t']))
        for k in c['rot']: c['rot'][k] = mo.cont(mo.mixq(idle['rot'][k], c['rot'][k], w))
        for k in c['pos']: c['pos'][k] = idle['pos'][k] * (1 - w[:, None]) + c['pos'][k] * w[:, None]
    t = c['t']; T = t[-1]; stand = mo.mocap(f'{g}_idle_neutral_01', rig)['pos'][mo.ROOT][0]; P = c['pos'][mo.ROOT]
    if d.get('align') == 'sit': end = mo.mocap(f'{g}_sit_down_chair_01', rig)['pos'][mo.ROOT][-1]; P += end - P[0]
    if d.get('align') == 'stand_up': end = mo.mocap(f'{g}_sit_down_chair_01', rig)['pos'][mo.ROOT][-1]; P += (end - P[0]) * (1 - mo.ease(.5, 1.7, t))[:, None]; P += (stand * [1, 0, 1] - P[-1] * [1, 0, 1]) * mo.ease(.5, 1.7, t)[:, None]
    if d.get('yaw'): P -= ((P[-1] - P[0]) * [1, 0, 1]) * mo.ease(0, T, t)[:, None]
    for s, shape in d.get('fingers', {}).items(): mo.hand_pose(c, s, shape, mo.ease(.3, .8, t) * (1 - mo.ease(T - 1, T - .4, t)))
    if d.get('posture'): mo.posture(c, d['posture'].get('slump', 0), d['posture'].get('head', 0))
    calm = d.get('face') in ('relaxed', 'neutral')
    if calm and name not in ('sit', 'stand_up', 'lip_sync'): mo.posture(c, per['slump'], per['head'])
    w = 1.
    if d.get('face_in'): x, y = d['face_in']; w = mo.ease(x, x + .35, t) * (1 - mo.ease(y, y + .4, t)); mo.expression(c, 'relaxed', 1 - w)
    if calm and per['face']: [mo.expression(c, k, v) for k, v in per['face'].items()]
    elif d.get('face'): mo.expression(c, d['face'], w)
    if d.get('laugh'):
        e = .55 + .45 * np.sin(2 * np.pi * 3 * t / T - 1.2); ha = np.clip(np.sin(2 * np.pi * round(4.4 * T) * t / T), -.3, 1) * e
        for k, v in (('Bip01_Spine1', 1.3), ('Bip01_Spine2', 1.6), ('Bip01_Head', -2.6)): mo.add(c, k, mo.turn('z', np.radians(v * ha)))
        mo.morph(c, jawOpen=.2 * e * ha - .12, eyeBlink=.2 * e)
    if d.get('speech') == 'chart': mo.viseme_chart(c)
    elif d.get('speech'): mo.babble(c, d['speech'], seed)
    mo.blinks(c, d['blink_at'] if 'blink_at' in d else mo.blink_times(T, seed)); c['name'] = name
    if d.get('loop'):
        for k in c['morph']: c['morph'][k][-1] = c['morph'][k][0]
    if speed: c['speed'] = speed
    return c

def dialogue_clip(line, rig, cfg, seed):
    """line = {id, words: [[text, start, end]], base: gesture, expression, duration?}"""
    d = dict(config.GES['gestures'][line.get('base', 'talk')]); d.pop('speech', None); d['loop'] = False; d.pop('repeat', None); T = line.get('duration') or max(w[2] for w in line['words']) + .5; d['start'] = d.get('start', 0); d['end'] = d['start'] + T
    g = 'm' if cfg['gender'] == 'male' else 'f'; src = mo.mocap(d['source'].replace('{g}', g), rig); a = int(d['start'] * mo.FPS); n = int(round(T * mo.FPS)) + 1; c = mo.sample(src, a + np.arange(n) % max(1, len(src['t']) - a)); mo.expression(c, line.get('expression', 'neutral'), line.get('intensity', .8)); mo.speak(c, line['words']); mo.blinks(c, mo.blink_times(T, seed)); c['name'] = line['id']; return c

def write_glb(path, cfg, rig, parts, clips):
    names = rig.names; BI = {n: i for i, n in enumerate(names)}; allp = np.vstack([o['p'] for n, o, _ in parts if n not in ('Lens', 'Glasses')]); y0 = allp[:, 1].min(); SC = cfg['height_cm'] / 100 / (allp[:, 1].max() - y0); g = GLB(NOTICE); J = g.j; nm = cfg['name']; off = np.array([0, y0, 0])
    for b in names: J['nodes'].append(dict(name=b, translation=((rig.t[b] - (off if b == mo.ROOT else 0)) * SC).tolist(), rotation=rig.q[b].tolist()))
    M = [None] * len(names)
    for i, b in enumerate(names):
        p = rig.parent[b]
        if p in BI: J['nodes'][BI[p]].setdefault('children', []).append(i)
        m = np.eye(4); m[:3, :3] = mo.Ro.from_quat(rig.q[b]).as_matrix(); m[:3, 3] = J['nodes'][i]['translation']; M[i] = (M[BI[p]] if p in BI else np.eye(4)) @ m
    J['skins'].append(dict(name='Skeleton', joints=list(range(len(names))), inverseBindMatrices=g.acc(np.array([np.linalg.inv(m).T for m in M]).reshape(-1, 16), 'MAT4'), skeleton=0)); cache = {}
    def tx(f):
        if f not in cache: cache[f] = g.tex(f)
        return dict(index=cache[f])
    kids, shapes, headnode = [], [], None
    for n, o, mt in parts:
        p = (o['p'] - off) * SC; nv = len(p); w = np.round(o['sw'] * 255).astype(int); w[np.arange(nv), w.argmax(1)] += 255 - w.sum(1); pb = dict(metallicFactor=mt.get('metal', 0), roughnessFactor=mt.get('rough', 1)); md = dict(name=n, doubleSided=bool(mt.get('ds')), pbrMetallicRoughness=pb)
        if 'c' in mt: pb['baseColorTexture'] = tx(mt['c'])
        if 'col' in mt: pb['baseColorFactor'] = mt['col']
        if 'n' in mt: md['normalTexture'] = tx(mt['n'])
        if 'r' in mt: pb['metallicRoughnessTexture'] = tx(mt['r'])
        if mt.get('ao'): md['occlusionTexture'] = tx(mt['r'])
        if mt.get('mask'): md.update(alphaMode='MASK', alphaCutoff=.45)
        if mt.get('blend'): md['alphaMode'] = 'BLEND'
        J['materials'].append(md); at = dict(POSITION=g.acc(p, 'VEC3', mm=True, target=34962), NORMAL=g.acc(o['n'], 'VEC3', target=34962), TEXCOORD_0=g.acc(np.c_[o['uv'][:, 0], 1 - o['uv'][:, 1]], 'VEC2', target=34962), JOINTS_0=g.acc(o['si'], 'VEC4', 5121, target=34962), WEIGHTS_0=g.acc(w, 'VEC4', 5121, norm=True, target=34962))
        pr = dict(attributes=at, indices=g.acc(o['t'].reshape(-1), 'SCALAR', 5123 if nv < 65536 else 5125, target=34963), material=len(J['materials']) - 1); me = dict(name=n, primitives=[pr])
        if o['mp']: ks = list(o['mp']); shapes = [geo.public_name(k) for k in ks]; pr['targets'] = [dict(POSITION=g.sparse(o['mp'][k] * SC, nv)) for k in ks]; me['extras'] = dict(targetNames=shapes); me['weights'] = [0] * len(ks)
        J['meshes'].append(me); J['nodes'].append(dict(name=n, mesh=len(J['meshes']) - 1, skin=0)); kids.append(len(J['nodes']) - 1)
        if o['mp']: headnode = kids[-1]
    J['nodes'].append(dict(name=nm, children=[0] + kids, extras=dict(characterId=cfg['id'], heightMetres=cfg['height_cm'] / 100, source=NOTICE))); J['scenes'][0]['nodes'] = [len(J['nodes']) - 1]
    for c in clips:
        an = dict(name=c['name'], samplers=[], channels=[]); T = g.acc(c['t'], 'SCALAR', mm=True); T2 = g.acc(np.array([0., c['t'][-1]]), 'SCALAR', mm=True)
        def ch(node, path_, val, typ, ct=5126, norm=False, tt=T): an['samplers'].append(dict(input=tt, output=g.acc(val, typ, ct, norm=norm), interpolation='LINEAR')); an['channels'].append(dict(sampler=len(an['samplers']) - 1, target=dict(node=node, path=path_)))
        for b, q in c['rot'].items(): s = np.abs(q - q[0]).max() < 2e-4; ch(BI[b], 'rotation', np.round((q[[0, 0]] if s else q) * 32767), 'VEC4', 5122, True, T2 if s else T)
        for b, p in c['pos'].items(): ch(BI[b], 'translation', (p - (off if b == mo.ROOT else 0)) * SC, 'VEC3')
        X = np.zeros((len(c['t']), len(shapes)))
        for k, v in c['morph'].items():
            if k in shapes: X[:, shapes.index(k)] = v
        ch(headnode, 'weights', np.round(np.clip(X, 0, 1) * 255).reshape(-1), 'SCALAR', 5121, True); J['animations'].append(an)
    g.save(path); return SC, shapes, sum(len(o['t']) for _, o, _ in parts)

def build(cfg, out, log=print, clips_only=None):
    """cfg must come from config.resolve(). Returns the output folder."""
    out = pathlib.Path(out) / cfg['id']; tmp = pathlib.Path(tempfile.mkdtemp(prefix='rcg_')); (out / 'viewer').mkdir(parents=True, exist_ok=True); H = source.avatar(cfg['face']['base']); items = {k: cfg['outfit'][k]['item'] for k in ('top', 'bottom', 'shoes')}; log(f"base models: face {cfg['face']['base']}, top {items['top']}, bottom {items['bottom']}, shoes {items['shoes']}")
    rig = mo.Rig(H['rig']); BI = {n: i for i, n in enumerate(rig.names)}; nb = len(rig.names); look = config.OPT['looks'].get(cfg['look'], {}) if isinstance(cfg['look'], str) else cfg['look'] or {}; skin = paint.skin_target(cfg['skin_tone']); style = cfg['visual_style']; makeup = dict(look.get('makeup', {}))
    if style != 'photorealistic': makeup['smoothing'] = .5 if style == 'semi_realistic' else .9
    hs = skin + np.array([10, -7, -9]) * makeup.get('pallor', 0); fc = {k: v for k, v in cfg['face'].items() if k not in ('base', 'beard')}
    for k, v in {**look.get('face', {})}.items(): fc[k] = np.clip(fc.get(k, 0) + v, -1, 1)
    age = cfg['age']; youth = np.interp(age, [18, 28, 40, 55], [.55, .35, .05, 0]); eye = config.OPT['eye_colors'].get(look.get('eyes'), cfg['eyes']) if look.get('eyes') else cfg['eyes']; bodies = {}; parts = []
    for z, it in items.items(): bodies.setdefault(it, []).append(z)
    ZM = {'top': ('top', 'arm', 'hand', 'extra'), 'bottom': ('bottom',), 'shoes': ('shoe',)}; torso = None; neck_mesh = None
    for i, (it, zs) in enumerate(bodies.items()):
        A = source.avatar(it); tr = config.CAT['bodies'].get(it, []); sub = paint.zones(A, tr, mo.Rig(A['rig']).J); ot = cfg['outfit']; m = paint.body(sub, A, str(tmp / f'body{i}'), hs, *[ot[z]['color'] if z in zs else None for z in ('top', 'bottom', 'shoes')], traits=tr, plain_top=ot['top']['plain'], prints=config.CAT['prints'].get(it, []))
        keep = np.isin(sub['zone'], [q for z in zs for q in ZM[z]]); s2 = source.match_rig(source.subset(sub, np.repeat(keep, 3)), H['rig'])
        if s2['shift'] > .02: log(f"note: {it} was made on a skeleton that differs by {s2['shift'] * 100:.1f} cm; check the joints in the stills")
        w = geo.weld(s2); z2 = sub['zone'][keep]; ex = np.zeros(len(w['p']), bool)
        if 'top' in zs:
            pid = {tuple(x) for x in np.round(s2['p'][np.repeat(z2 == 'top', 3)] * 1e5).astype(int)}; w['torso'] = np.array([tuple(x) in pid for x in np.round(w['p'] * 1e5).astype(int)]); xid = {tuple(x) for x in np.round(s2['p'][np.repeat(z2 == 'extra', 3)] * 1e5).astype(int)}; ex = np.array([tuple(x) in xid for x in np.round(w['p'] * 1e5).astype(int)]); torso = w
        if 'top' not in zs: geo.tuck(w, rig.J['Bip01_L_Thigh'][1])       # waistband stays under a top from another model
        geo.build(w, rig.J, rig.names, rig.kids(), cfg['body_type']); parts.append(['Clothes' if i == 0 else f'Clothes{i + 1}', w, m, ex])
    extra_mats = [m for m in H['mats'] if m.rsplit('_', 1)[-1] not in ('body', 'head', 'opacity')]
    head = geo.weld(source.subset(H, H['mat'] == 'head'), True); lm = landmarks(H); bf = geo.FACE_BY_BODY.get(cfg['body_type'], {}); sl = {k: fc.get(k, 0) * s for k, s in dict(jaw=.09, cheeks=.10, nose=.16, chin=1, lips=1, brow_ridge=1).items()}; sl['jaw'] += bf.get('jaw', 0); sl['cheeks'] += bf.get('cheeks', 0); geo.face(head, lm, **sl)
    if cfg['face']['base'] != items['top']:
        d = geo.fit_neck(head, torso, rig.J['Bip01_Neck']); log('neck fit: ' + ('no matching collar found, kept as is' if d is None else f'{d * 100:.1f} cm'))
    beard = config.CAT['heads'][cfg['face']['base']].get('beard', 'none') != 'none'; hm = paint.head(H, str(tmp / 'head'), skin, cfg['hair']['color'], eye, youth, shave=.85 if beard and cfg['face']['beard'] == 'none' else 0, makeup=makeup); plist = [(n, geo.tessellate(o, nb, x), m) for n, o, m, x in parts] + [('Head', geo.tessellate(head, nb), hm)]
    if (H['mat'] == 'opacity').any():
        hc = geo.weld(source.subset(H, H['mat'] == 'opacity')); geo.face(hc, lm, **sl); plist.append(('Hair', hc, paint.hair_cards(H, str(tmp / 'hair'), cfg['hair']['color'])))
    for a in cfg['accessories']:
        if a == 'backpack': plist += acc.backpack(torso, rig.J, BI, str(tmp / 'pack'))
        else: plist += acc.glasses(rig.J, BI, head, {'round_glasses': 'round', 'glasses': 'rect', 'sunglasses': 'sunglasses'}[a])
    lib = {**config.GES['gestures'], **cfg['custom_gestures']}; todo = cfg['gestures'] + [k for k in cfg['custom_gestures'] if k not in cfg['gestures']]; seed = int(cfg['identity'][:6], 16) % 10000; clips = [gesture_clip(k, lib[k], rig, cfg, seed + i) for i, k in enumerate(todo)] + [dialogue_clip(l, rig, cfg, seed + 500 + i) for i, l in enumerate(cfg['dialogue'])]
    f = out / f"{cfg['id']}.glb"; sc, shapes, tris = write_glb(f, cfg, rig, plist, clips); shutil.rmtree(tmp, ignore_errors=True); per = config.OPT['personalities'][cfg['personality']]
    ent = [dict(id=c['name'], label=lib.get(c['name'], {}).get('label', c['name']), about=lib.get(c['name'], {}).get('about', 'Dialogue line'), category=lib.get(c['name'], {}).get('category', 'Dialogue'), duration=round(float(c['t'][-1]), 3), loop=bool(lib.get(c['name'], {}).get('loop')), speed=round(c['speed'] * sc, 3) if c.get('speed') else 0, **{k: lib[c['name']][k] for k in ('yaw', 'then', 'state', 'from', 'helper') if c['name'] in lib and k in lib[c['name']]}) for c in clips]
    man = dict(id=cfg['id'], name=cfg['name'], subtitle=f"{cfg['age']}, {cfg['role'].replace('_', ' ')}, {cfg['height_cm']:.0f} cm", file='character.glb', bytes=f.stat().st_size, triangles=tris, bones=nb, shapes=len(shapes), clips=ent, expressions={k: v for k, v in mo.EXPR.items()}, notice=NOTICE, scale=sc, height=cfg['height_cm'] / 100)
    json.dump(cfg, open(out / 'character.json', 'w'), indent=1); json.dump(man, open(out / 'viewer/manifest.json', 'w'), indent=1); shutil.copy(f, out / 'viewer/character.glb')
    for x in (source.SKILL / 'templates/viewer').iterdir():
        t = x.read_text()
        if x.name == 'index.html':
            import html; t = t.replace('{{NAME}}', html.escape(cfg['name'])).replace('{{SUBTITLE}}', html.escape(man['subtitle']))
        (out / 'viewer' / x.name).write_text(t)
    log(f"built {f.name}: {f.stat().st_size / 1e6:.1f} MB, {tris:,} triangles, {len(clips)} animations, {len(shapes)} face shapes"); return out
