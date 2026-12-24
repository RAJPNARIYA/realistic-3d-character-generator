"""Skin, hair, eye and garment painting. The photographed detail of the source texture is kept; only its colour statistics move."""
import cv2, numpy as np
from .imaging import *
from . import source
RNG = np.random.default_rng(5)

def skin_target(tone):
    """'#hex' -> Lab working colour. Stored a little darker than the swatch because studio light and tone mapping lift it."""
    t = hex_lab(tone).astype(float); b = np.clip(t[2] * .74, 15.5 if t[0] > 60 else 0, 22); return np.array([t[0] * .74 + 5.2, np.clip(t[1] * .95, 12 if t[0] > 60 else 0, min(15, b * .72)), b])
def grain(sigma=1.3): g = blur(RNG.standard_normal((S, S)), sigma); return np.minimum(g / g.std(), .6)
def save(path, img, size=None, q=93):
    if size: img = cv2.resize(img.astype('f4'), (size, size), interpolation=cv2.INTER_AREA)
    cv2.imwrite(str(path), np.clip(img, 0, 255).astype('u1'), [cv2.IMWRITE_JPEG_QUALITY, q]); return str(path)

def islands(o):
    """Per-triangle UV island id."""
    t = np.unique(np.round(o['uv'] * 1e5).astype(int), axis=0, return_inverse=True)[1].reshape(-1, 3); par = np.arange(t.max() + 1)
    def find(a):
        while par[a] != a: par[a] = par[par[a]]; a = par[a]
        return a
    for a, b, c in t: ra, rb, rc = find(a), find(b), find(c); par[rb] = ra; par[rc] = ra
    return np.unique([find(a) for a in t[:, 0]], return_inverse=True)[1]

def zones(o, traits, joints):
    """Classify every body triangle as top / arm / hand / bottom / shoe / extra from the bones that drive it, not from a per-avatar UV map."""
    names = [b['name'] for b in o['rig']]; m = o['mat'] == 'body'; sub = source.subset(o, m); isl = islands(sub); P = sub['p'].reshape(-1, 3, 3)
    area = np.linalg.norm(np.cross(P[:, 1] - P[:, 0], P[:, 2] - P[:, 0]), axis=1) / 2 + 1e-9
    grp = np.array([('foot' if ('Foot' in n or 'Toe' in n) else 'hand' if ('Hand' in n or 'Finger' in n) else 'arm' if ('UpperArm' in n or 'Forearm' in n) else 'leg' if ('Thigh' in n or 'Calf' in n) else 'hip' if ('Pelvis' in n or n == 'Bip01_Spine') else 'trunk') for n in names])
    W = {g: ((grp[sub['si']] == g) * sub['sw']).sum(1).reshape(-1, 3).mean(1) for g in ('foot', 'hand', 'arm', 'leg', 'hip', 'trunk')}
    y = P[:, :, 1].mean(1); hip = joints['Bip01_L_Thigh'][1]; ankle = joints['Bip01_L_Foot'][1]; out = np.empty(len(isl), 'U6')
    for i in range(isl.max() + 1):
        k = isl == i; a = area[k]; f = {g: (W[g][k] * a).sum() / a.sum() for g in W}; ym = (y[k] * a).sum() / a.sum(); big = a.sum()
        if f['foot'] > .5 and y[k].max() < ankle + .12: z = 'shoe'
        elif f['leg'] + f['foot'] > .5 or (f['leg'] + f['hip'] + f['foot'] > .72 and ym < hip + .02): z = 'bottom'
        elif f['hand'] > .62: z = 'hand'
        elif f['arm'] + f['hand'] > .5: z = 'arm' if big > .012 else 'extra'
        else: z = 'top'
        out[k] = z
    # boots share an island with trousers on some avatars: split by height
    if not (out == 'shoe').any(): out[(out == 'bottom') & (W['foot'] > .6) & (y < ankle + .02)] = 'shoe'
    sub['zone'] = out; sub['island'] = isl; return sub

def zone_mask(sub, *z, dilate=3): k = np.repeat(np.isin(sub['zone'], z), 3); return uvmask(sub['uv'][k], dilate) if k.any() else np.zeros((S, S), 'f4')

def body(sub, src, out, skin, top=None, bottom=None, shoes=None, traits=(), plain_top=False, prints=()):
    """Paint one avatar body. Colours are '#hex' or None to keep the original garment. Returns material file names."""
    L = lab(source.texture(src, 'body')); hand = zone_mask(sub, 'hand', 'arm'); names = [b['name'] for b in src['rig']]
    hw = np.isin(sub['si'], [i for i, n in enumerate(names) if 'Finger' in n or 'Hand' in n]) * sub['sw']; hk = np.repeat(hw.sum(1).reshape(-1, 3).min(1) > .9, 3)
    hm = uvmask(sub['uv'][hk], 1) if hk.any() else hand; good = (hm > .5) & (L[..., 0] > 20); mu = np.array([np.median(L[..., k][good]) for k in range(3)]); sd = np.array([max(6., L[..., k][good].std()) for k in range(3)])
    close = 1 - smooth(1.6, 2.8, np.sqrt((((blur(L, 1.5) - mu) / (sd * [1.5, 1., 1.])) ** 2).sum(2)))          # distance to this person's own hand skin
    sk = close * uvmask(sub['uv'][hk], 9) if hk.any() else 0 * close; sk = np.maximum(sk, np.where(hm > .5, smooth(12, 24, L[..., 0]), 0) * (close > .15))
    if 'short_sleeves' in traits or 'sleeveless' in traits: sk = np.maximum(sk, close * zone_mask(sub, 'arm', 'top' if 'sleeveless' in traits else 'arm', dilate=5))
    if 'bare_legs' in traits: sk = np.maximum(sk, close * zone_mask(sub, 'bottom', 'shoe', dilate=5))
    if 'open_neck' in traits: sk = np.maximum(sk, close * zone_mask(sub, 'top', dilate=3))
    low = np.isin(sub['si'], [i for i, n in enumerate(names) if 'Forearm' in n or 'Hand' in n or 'Finger' in n]) * sub['sw']; low = np.repeat(low.sum(1).reshape(-1, 3).mean(1) > .7, 3); jewel = uvmask(sub['uv'][low], 3) if low.any() and ('short_sleeves' in traits or 'sleeveless' in traits) else 0 * hand      # bracelets on bare forearms keep their own colour
    sk = np.clip(blur(sk, 1.2), 0, 1); T = zone_mask(sub, 'top', 'arm', 'hand') * (1 - sk) * (1 - jewel); Bm = zone_mask(sub, 'bottom') * (1 - sk) * (1 - T); Sh = zone_mask(sub, 'shoe') * (1 - sk); O = L.copy(); rough = np.full((S, S), .8, 'f4')
    def paint(mask, colour, k, clip, plain, r):
        nonlocal O, rough
        m = mask > .5
        if m.sum() < 500: return
        rough = rough * (1 - mask) + r * mask
        if not colour: return
        med = np.array([np.median(L[..., c][m & (L[..., 0] > 2)]) for c in range(3)]); loc = blur(L[..., 0] * m, 24) / (blur(m, 24) + 1e-3); odd = (np.hypot(L[..., 1] - med[1], L[..., 2] - med[2]) > 11) | (np.abs(blur(L[..., 0], 2) - loc) > (9 if plain else 22))
        for x0, y0, x1, y1 in (prints if plain else ()): odd |= (xx > x0) & (xx < x1) & (yy > y0) & (yy < y1)
        kill = np.clip(blur((odd & m), 6 if plain else 4) * (4 if plain else 3), 0, 1); t = hex_lab(colour); contrast = k * (1.35 if med[0] < 28 and t[0] > 40 else .8 if t[0] < 25 else 1.)
        tgt = np.array([t[0] * .87 if t[0] < 75 else min(t[0], 92) - 2, t[1] * .95, t[2] * .92]); O = O * (1 - mask[..., None]) + tone(L, tgt, contrast, clip, mask, kill) * mask[..., None]
    paint(T, top, 1.1, 13, plain_top, .92); paint(Bm, bottom, 1.0, 13, False, .88)
    if shoes:
        m = Sh > .5
        if m.sum() > 500: med = np.median(L[..., 0][m]); sole = smooth(med + 18, med + 34, L[..., 0]) if med < 60 else 0 * Sh; t = hex_lab(shoes); up = tone(L, np.array([t[0] * .9 if t[0] < 75 else min(t[0], 86), t[1] * .95, t[2] * .95]), .9, 12, Sh, sole); sl = np.dstack([np.clip(L[..., 0] * .85 + 8, 0, 90), 0 * Sh, 0 * Sh + 2]); O = O * (1 - Sh[..., None]) + (up * (1 - sole[..., None]) + sl * sole[..., None]) * Sh[..., None]
    rough = rough * (1 - Sh) + .55 * Sh; chest = sk * zone_mask(sub, 'top')
    if (chest > .6).sum() > 400: mu = mu + (np.array([np.median(L[..., k][chest > .6]) for k in range(3)]) - mu) * chest[..., None]
    mu = [mu[..., k] if np.ndim(mu) > 1 else mu[k] for k in range(3)]; G = np.dstack([(L[..., 0] - mu[0]) * .86 + skin[0] - 1, (L[..., 1] - mu[1]) * .65 + skin[1], (L[..., 2] - mu[2]) * .65 + skin[2]]); O = O * (1 - sk[..., None]) + G * sk[..., None]; rough = rough * (1 - sk) + .6 * sk
    n = source.texture(src, 'body', 'normal'); y, x = np.mgrid[0:S, 0:S].astype('f4'); n = add_normal(n, np.sin(x * 2 * np.pi / 6) * np.abs(np.sin(y * np.pi / 6)), .010, T + Bm * .7); n = add_normal(n, grain(), .010, sk)
    save(f'{out}_c.jpg', pad(bgr(O), uvmask(sub['uv'], 1))); save(f'{out}_n.jpg', n); save(f'{out}_r.jpg', np.dstack([0 * rough, rough * 255, 0 * rough + 255]), 1024)
    return dict(c=f'{out}_c.jpg', n=f'{out}_n.jpg', r=f'{out}_r.jpg', ds=True)

FACE = ellipse(400, 262, 112, 122, .10)
BROW = np.clip(poly([(300, 214), (325, 190), (385, 198), (383, 218), (330, 212)], 7) + poly([(500, 214), (475, 190), (415, 198), (417, 218), (470, 212)], 7), 0, 1)
ORBIT = np.clip(poly([(318, 232), (340, 216), (372, 220), (376, 236), (345, 246)], 9) + poly([(482, 232), (460, 216), (428, 220), (424, 236), (455, 246)], 9), 0, 1)
LIPS = np.clip(poly([(362, 322), (385, 311), (400, 314), (415, 311), (438, 322), (420, 336), (400, 340), (380, 336)], 7), 0, 1)
BEARD = poly([(330, 300), (470, 300), (485, 345), (470, 425), (330, 425), (315, 345)], 16) * (1 - poly([(355, 318), (445, 318), (438, 344), (400, 350), (362, 344)], 7))

def hair_lab(L, colour, ref):
    t = hex_lab(colour); d = np.clip(L[..., 0] - ref, -14, 26); k = .62 if t[0] < 20 else .9
    return np.dstack([np.clip(t[0] * .75 + d * k, 1, 92), t[1] * .8 + (L[..., 1] - blur(L[..., 1], 20)) * .2, t[2] * .8 + (L[..., 2] - blur(L[..., 2], 20)) * .2])
def head(o, out, skin, hair='#14100e', eyes='#3b2416', youth=.35, shave=0., makeup=None):
    """youth 0..1 evens out creases; shave 0..1 fades an existing beard; makeup = {orbit, pallor, lips '#hex', smoothing}"""
    mk = makeup or {}; src = source.texture(o, 'head').astype('f4'); L = lab(src); hm = o['mat'] == 'head'; uv = uvmask(o['uv'][hm], 3)
    smp = lambda y0, y1, x0, x1: np.median(L[int(y0 * 2.56):int(y1 * 2.56), int(x0 * 2.56):int(x1 * 2.56)].reshape(-1, 3), 0); mu = smp(235, 262, 385, 415) * .5 + smp(285, 312, 318, 350) * .25 + smp(285, 312, 450, 482) * .25
    skin = np.array(skin, float); pal = mk.get('pallor', 0); skin = skin + np.array([10, -7, -9]) * pal
    sk = np.dstack([(L[..., 0] - mu[0]) * .9 + skin[0], (L[..., 1] - mu[1]) * .7 + skin[1], (L[..., 2] - mu[2]) * .7 + skin[2]])
    # hair = anything far from this face's own skin, outside the face oval (works for blond, brown, grey and black sources)
    Lb = blur(L, 1.5); dist = np.sqrt((((Lb - mu) / [13, 9, 11]) ** 2).sum(2)); crown = smp(40, 110, 150, 260); has_hair = abs(crown[0] - mu[0]) > 6 or abs(crown[2] - mu[2]) > 8; dh = np.sqrt((((Lb - crown) / [15, 9, 11]) ** 2).sum(2))
    far = np.maximum(smooth(1.5, 2.6, dist), smooth(.48, .62, dist / (dist + dh + 1e-3))) if has_hair else 0 * dist; scalp = 1 - smooth(300, 350, yy); neck = smooth(392, 425, yy); lock = (yy > 520) & (xx > 290)      # ponytails and buns sit in the lower right of the head texture
    w = np.where(lock, smooth(.30, .45, dist / (dist + dh + 1e-3)), np.maximum(far, scalp * smooth(.36, .5, dist / (dist + dh + 1e-3))) * (1 - FACE) * (1 - neck)) if has_hair else 0 * far
    w = np.maximum(w, far * (1 - smooth(172, 200, yy)) * (w.max() > 0))      # locks of hair that fall over the forehead
    w = np.clip(np.maximum(w, BROW * (1 - smooth(mu[0] * .62, mu[0] * .88, L[..., 0]))), 0, 1)[..., None]
    H = sk * (1 - w) + hair_lab(L, hair, crown[0]) * w; nw = 1 - w[..., 0]
    H[..., 0] -= (ORBIT * 2.5 + np.clip(blur(ORBIT, 9) * 1.5, 0, 1) * 30 * mk.get('orbit', 0)) * nw; H[..., 1] += np.clip(blur(ORBIT, 9) * 1.5, 0, 1) * 6 * mk.get('orbit', 0) * nw
    lo = blur(H[..., 0], 14) - blur(H[..., 0], 70); H[..., 0] -= lo * youth * FACE * (1 - np.clip(ORBIT + BROW + LIPS, 0, 1)) * nw
    if shave: base = np.maximum(H[..., 0], skin[0] - 3.5 + (H[..., 0] - blur(H[..., 0], 20)) * .4); H[..., 0] += (base - H[..., 0]) * BEARD * shave * nw; H[..., 1] += (skin[1] - H[..., 1]) * BEARD * shave * .6; H[..., 2] += (skin[2] - H[..., 2]) * BEARD * shave * .6
    if mk.get('lips'): t = hex_lab(mk['lips']); H = H * (1 - .55 * LIPS[..., None]) + np.dstack([(H[..., 0] - blur(H[..., 0], 20)) + t[0] * .7, 0 * LIPS + t[1] * .8, 0 * LIPS + t[2] * .8]) * .55 * LIPS[..., None]
    low = smooth(330, 430, yy) * nw; H[..., 0] += low * np.clip(skin[0] - 1.5 - blur(H[..., 0], 60), -9, 9) * .75
    if mk.get('smoothing'): u = np.clip(bgr(H), 0, 255).astype('u1'); H = H * (1 - mk['smoothing']) + lab(cv2.bilateralFilter(u, 11, 28, 9)) * mk['smoothing']
    c = bgr(H); T = o['uv'][hm].reshape(-1, 3, 2).mean(1); U, V = T[:, 0] * 800, (1 - T[:, 1]) * 800; q = o['p'][hm].reshape(-1, 3, 3).mean(1); eye_t = np.hypot(U - 211, V - 745) < 78; top = q[:, 1].max()
    mouth_t = (U < 175) & (V > 470) & ~eye_t & (q[:, 1] > top - .34) & (q[:, 2] > 0) & (abs(q[:, 0]) < .045); em = uvmask(o['uv'][hm][np.repeat(eye_t, 3)], 5); mm = uvmask(o['uv'][hm][np.repeat(mouth_t, 3)], 3) * (1 - em) if mouth_t.any() else 0 * em
    r = np.hypot(xx - 210.5, yy - 746); ir = 1 - smooth(13, 15, r); t = hex_lab(eyes); li = blur(L[..., 0], .8); ref = np.median(L[..., 0][(r > 7) & (r < 12)]); lum = np.clip((li / max(ref, 8)), 0, 1.7) * max(t[0], 7) * smooth(4.2, 6.5, r) + 1
    E = np.dstack([L[..., 0] * (1 - ir) + lum * ir, L[..., 1] * (1 - ir) * (1 - .35 * (r < 44)) + t[1] * ir, L[..., 2] * (1 - ir) + t[2] * ir]); c = np.where((em > .5)[..., None], bgr(E), c); te = smooth(38, 60, blur(L[..., 0], 3)); c = np.where((mm > .5)[..., None], src[..., :3] * (.6 + .4 * te[..., None]), c)
    save(f'{out}_c.jpg', pad(c, uv)); ro = np.clip(.60 - ellipse(400, 240, 60, 110, .5) * .08, .4, .7) * nw + .8 * w[..., 0]; ro = np.where(mm > .5, .85 - .4 * te, ro); ro = np.where(em > .5, np.where(r < 44, .06, .4), ro); ao = np.where(mm > .5, .2 + .25 * te, np.where(em > .5, .75, 1 - .3 * w[..., 0] * (1 - BROW)))
    save(f'{out}_r.jpg', np.dstack([0 * ro, ro * 255, ao * 255]), 1024); n = source.texture(o, 'head', 'normal'); save(f'{out}_n.jpg', add_normal(n, grain(), .007, nw * (em < .5) * (mm < .5) * (1 - mk.get('smoothing', 0))))
    return dict(c=f'{out}_c.jpg', n=f'{out}_n.jpg', r=f'{out}_r.jpg', ao=True, ds=True)

def hair_cards(o, out, colour):
    t = source.texture(o, 'opacity')
    if t is None: return None
    if t.shape[2] < 4: t = np.dstack([t, np.where(t.max(2) > 6, 255, 0)]).astype('u1')
    h, w = t.shape[:2]; k = 1024 / max(h, w); t = cv2.resize(t, (int(w * k), int(h * k)), interpolation=cv2.INTER_AREA) if k < 1 else t; L = lab(t); a = t[..., 3].astype('f4'); solid = a > 200; ref = np.median(L[..., 0][solid]) if solid.any() else 20
    c = bgr(hair_lab(L, colour, ref)); m = cv2.erode((a > 215).astype('u1'), np.ones((3, 3))).astype('f4'); cc = c.copy()
    for s in (2, 6, 20): b = blur(m, s) + 1e-4; cc = np.where((m > 0)[..., None], cc, blur(c * m[..., None], s) / b[..., None])
    cv2.imwrite(f'{out}.png', np.clip(np.dstack([cc, np.clip(a * 1.15, 0, 255)]), 0, 255).astype('u1')); return dict(c=f'{out}.png', mask=True, ds=True, rough=.92)
