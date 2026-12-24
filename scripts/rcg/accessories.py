"""Procedural accessories that are skinned to the same skeleton: backpack, glasses."""
import cv2, numpy as np
from scipy.spatial import cKDTree
def cloth_textures(out, colour='#33363c'):
    n = 512; y, x = np.mgrid[0:n, 0:n].astype('f4'); c = 8; u = (x // c + y // c) % 2; h = np.where(u > 0, np.sin((x % c) / c * np.pi), np.sin((y % c) / c * np.pi))
    v = np.dstack([np.full_like(h, 1), cv2.Sobel(h, cv2.CV_32F, 0, 1) * .12, -cv2.Sobel(h, cv2.CV_32F, 1, 0) * .12]); v /= np.linalg.norm(v, axis=2, keepdims=True); cv2.imwrite(f'{out}_weave_n.png', ((v + 1) * 127.5).astype('u1'))
    b = np.array([int(colour[i:i + 2], 16) for i in (5, 3, 1)], 'f4'); r = np.random.default_rng(1).standard_normal((n, n)).astype('f4'); r = cv2.GaussianBlur(np.tile(r, (3, 3)), (0, 0), 1)[n:2 * n, n:2 * n]; cv2.imwrite(f'{out}_weave_c.png', np.clip(b * (.86 + .2 * h + .14 * r)[..., None], 0, 255).astype('u1')); return f'{out}_weave_c.png', f'{out}_weave_n.png'
def normals(p, t):
    i = np.unique(np.round(p * 1e5).astype(int), axis=0, return_inverse=True)[1].reshape(-1); f = np.cross(p[t[:, 1]] - p[t[:, 0]], p[t[:, 2]] - p[t[:, 0]]); n = np.zeros((i.max() + 1, 3)); [np.add.at(n, i[t[:, k]], f) for k in range(3)]; n /= np.linalg.norm(n, axis=1, keepdims=True) + 1e-12; return n[i]
def rbox(c, h, r, shape=None, n=14):
    P, T, U = [], [], []
    for ax in range(3):
        for s in (-1, 1):
            g = np.linspace(-1, 1, n + 1); g = np.sign(g) * (1 - (1 - abs(g)) ** 1.35); u, v = np.meshgrid(g, g, indexing='ij'); q = np.zeros((n + 1, n + 1, 3)); a, b = [(1, 2), (2, 0), (0, 1)][ax]; q[..., ax] = s; q[..., a] = u; q[..., b] = v; q = q * h; inn = np.clip(q, -(h - r), h - r); d = q - inn; d /= np.linalg.norm(d, axis=2, keepdims=True) + 1e-9; q = inn + d * r
            o = len(P) * (n + 1) ** 2; P.append(q.reshape(-1, 3)); U.append(np.stack([q[..., a], q[..., b]], 2).reshape(-1, 2) * 14); i = (np.arange(n)[:, None] * (n + 1) + np.arange(n)[None]).reshape(-1) + o; f = np.vstack([np.c_[i, i + n + 1, i + n + 2], np.c_[i, i + n + 2, i + 1]]); T.append(f if s > 0 else f[:, ::-1])
    p, t = np.vstack(P), np.vstack(T); p = (shape(p) if shape else p) + c; return dict(p=p, t=t, uv=np.vstack(U), n=normals(p, t))
def tube(pts, rad, k=8, rad2=None, up=None):
    pts = np.asarray(pts, float); m = len(pts); tg = np.gradient(pts, axis=0); tg /= np.linalg.norm(tg, axis=1, keepdims=True); up = np.tile([0, 1., .013], (m, 1)) if up is None else up; nn = up - (up * tg).sum(1, keepdims=True) * tg; nn /= np.linalg.norm(nn, axis=1, keepdims=True); bn = np.cross(tg, nn)
    rad = np.broadcast_to(np.asarray(rad, float), (m,)); r2 = rad if rad2 is None else np.broadcast_to(np.asarray(rad2, float), (m,)); a = np.linspace(0, 2 * np.pi, k + 1); ca, sa = np.cos(a), np.sin(a)
    if rad2 is not None: ca = np.sign(ca) * abs(ca) ** .35; sa = np.sign(sa) * abs(sa) ** .6
    p = pts[:, None] + bn[:, None] * (ca[None] * rad[:, None])[..., None] + nn[:, None] * (sa[None] * r2[:, None])[..., None]; L = np.r_[0, np.cumsum(np.linalg.norm(np.diff(pts, axis=0), axis=1))]; uv = np.stack([np.broadcast_to(ca[None] * rad[:, None], p.shape[:2]), np.broadcast_to(L[:, None], p.shape[:2])], 2) * 14
    i = (np.arange(m - 1)[:, None] * (k + 1) + np.arange(k)[None]).reshape(-1); t = np.vstack([np.c_[i, i + 1, i + k + 2], np.c_[i, i + k + 2, i + k + 1]]); p = p.reshape(-1, 3); n = normals(p, t)
    if ((p - np.repeat(pts, k + 1, 0)) * n).sum() < 0: t = t[:, ::-1]; n = -n
    return dict(p=p, t=t, uv=uv.reshape(-1, 2), n=n)
def join(L):
    o = 0; r = {k: [] for k in ('p', 'n', 'uv', 't', 'si', 'sw')}
    for x in L: [r[k].append(x[k] + (o if k == 't' else 0)) for k in r]; o += len(x['p'])
    r = {k: np.vstack(v) for k, v in r.items()}; r['mp'] = {}; return r
def rigid(x, bone): x['si'] = np.tile([bone, 0, 0, 0], (len(x['p']), 1)); x['sw'] = np.tile([1., 0, 0, 0], (len(x['p']), 1)); return x

def glasses(J, BI, head_mesh, style='round'):
    """Frames placed from this head's own eye joints and brow surface."""
    el, er = J['Bip01_LEye'], J['Bip01_REye']; hp = head_mesh['p']; zf = hp[(abs(hp[:, 1] - el[1]) < .012) & (abs(hp[:, 0] - el[0]) < .02)][:, 2].max() + .0085; side = hp[(abs(hp[:, 1] - el[1]) < .02) & (abs(hp[:, 2] - (el[2] - .055)) < .02)][:, 0]; ear = min(np.percentile(np.abs(side), 85) + .003, abs(el[0]) + .0465); F, G = [], []; r = .0235
    for e, sg in ((el, 1), (er, -1)):
        a = np.linspace(0, 2 * np.pi, 49); cx, cy = e[0] + sg * .001, e[1] - .004
        px, py = (r * np.cos(a), r * np.sin(a)) if style == 'round' else (.0265 * np.sign(np.cos(a)) * abs(np.cos(a)) ** .45, .0185 * np.sign(np.sin(a)) * abs(np.sin(a)) ** .5); F.append(tube(np.c_[cx + px, cy + py, zf - abs(px) * .06], .0017, 8, up=np.tile([0, 0, 1.], (49, 1)))); w = px.max()
        t = np.linspace(0, 1, 14); x0 = cx + sg * w; F.append(tube(np.c_[x0 + (sg * ear - x0) * np.minimum(1, t * 3.2) ** .7, cy + .006 - .004 * t, zf - .002 - .112 * t], .0015, 8)); n = len(a) - 1
        G.append(dict(p=np.vstack([[cx, cy, zf], np.c_[cx + px, cy + py, 0 * px + zf - .0005]]), t=np.c_[np.zeros(n, int), np.arange(1, n + 1), np.arange(2, n + 2)], n=np.tile([0, 0, 1.], (n + 2, 1)), uv=np.zeros((n + 2, 2)))); half = w
    t = np.linspace(-1, 1, 9); F.append(tube(np.c_[t * (abs(el[0]) + .001 - half), el[1] + .001 + .004 * (1 - t ** 2), zf + .001 + 0 * t], .0015, 8)); b = BI['Bip01_Head']; dark = style == 'sunglasses'
    return [('Glasses', join([rigid(x, b) for x in F]), dict(col=[.012, .012, .014, 1], rough=.25)), ('Lens', join([rigid(x, b) for x in G]), dict(col=[.01, .011, .014, .86] if dark else [.03, .035, .05, .16], rough=.05, blend=True, ds=True))]

def backpack(body, J, BI, out, colour='#33363c'):
    """Bag plus two padded straps wrapped on this body's own chest, so it fits any build. body = welded mesh with 'torso' vertex mask."""
    wc, wn = cloth_textures(out, colour); P, T, tor = body['p'], body['t'], body['torso']; k = J['Bip01_Neck'][1] / 1.4335; ft = T[tor[T].all(1)]; v0 = P[ft[:, 0]]; e1 = P[ft[:, 1]] - v0; e2 = P[ft[:, 2]] - v0; fn = np.cross(e1, e2); fn /= np.linalg.norm(fn, axis=1, keepdims=True) + 1e-12
    def ray(o, d):
        h = np.cross(d, e2); a = (e1 * h).sum(1); a = np.where(abs(a) < 1e-12, 1e-12, a); s = o - v0; u = (s * h).sum(1) / a; q = np.cross(s, e1); v = (q @ d) / a; t = (e2 * q).sum(1) / a; ok = (u >= -1e-4) & (v >= -1e-4) & (u + v <= 1.0001) & (t > 0) & (t < .35)
        if not ok.any(): return None
        i = np.where(ok)[0][np.argmax(t[ok])]; return o + d * t[i], fn[i]
    ys = np.linspace(1.02, 1.40, 9) * k; bk = []
    for y in ys: r = [ray(np.array([x, y, 0.]), np.array([0, 0, -1.])) for x in (-.08, -.04, 0, .04, .08)]; r = [q[0][2] for q in r if q]; bk.append(min(r) if r else np.nan)
    bk = np.array(bk); bk = np.interp(ys, ys[~np.isnan(bk)], bk[~np.isnan(bk)]); back = lambda y: np.interp(y, ys, bk); cy = 1.215 * k; hh = .225 * k; zb = back(1.30 * k) - .004; hd = .068
    def shp(p):
        q = p.copy(); v = q[:, 1] / hh; d = (hd - q[:, 2]) / (2 * hd); q[:, 0] *= 1 - .16 * np.clip(v, 0, 1) ** 2.2 - .03 * np.clip(-v, 0, 1) ** 2; q[:, 2] = hd - d * 2 * hd * (1.02 - .30 * np.clip(v, -1, 1) - .18 * np.clip(v, 0, 1) ** 3); q[:, 2] -= .012 * d * (1 - (q[:, 0] / .15) ** 2) * (1 - v ** 2); q[:, 2] += (back(cy + q[:, 1]) - .004 - zb) * (1 - d) * .8; return q
    c = np.array([0, cy, zb - hd]); main = rbox(c, np.array([.148 * k, hh, hd]), .045, shp, 22)
    def surf(m, z0):
        q = m['p'][m['p'][:, 2] < z0]; tr = cKDTree(q[:, :2])
        def f(x, y): d, i = tr.query([x, y], k=4); w = 1 / (d ** 2 + 1e-6); return (q[i, 2] * w).sum() / w.sum()
        return f
    outer = surf(main, c[2] + .01); pc = np.array([0, cy - .085 * k, outer(0, cy - .085 * k) - .012])
    def psh(p): q = p.copy(); hy = .105 * k; q[:, 0] *= 1 - .05 * np.clip(q[:, 1] / hy, 0, 1); q[:, 2] *= 1 - .18 * (q[:, 1] / hy); return q
    pocket = rbox(pc, np.array([.115 * k, .105 * k, .030]), .026, psh, 14); fab, trim = [main, pocket], []; a = np.linspace(-.30, np.pi + .30, 40); zx = .132 * k * np.cos(a); sn = np.sin(a); zy = np.where(sn > 0, .062 + .140 * abs(sn) ** .8, .062 + .30 * sn) * k; zp = np.c_[zx, cy + zy, [outer(x, cy + y) - .001 for x, y in zip(zx, zy)]]
    for j in range(3): zp[2:-2, j] = np.convolve(zp[:, j], np.ones(5) / 5, 'valid')
    trim.append(tube(zp, .0042, 8, .0022, np.tile([0, 0, -1.], (40, 1)))); po = surf(pocket, pc[2]); px = np.linspace(-.098, .098, 24) * k; py = pc[1] + (.058 - .02 * (px / (.098 * k)) ** 6) * k; trim.append(tube(np.c_[px, py, [po(x, y) for x, y in zip(px, py)]], .004, 8, .002, np.tile([0, 0, -1.], (24, 1))))
    s = np.linspace(0, np.pi, 18); trim.append(tube(np.c_[.035 * np.cos(s), cy + hh - .012 + .04 * np.sin(s), np.full(18, zb - .02)], .011, 8, .003, np.c_[np.cos(s), np.sin(s), 0 * s + .01]))
    for sg in (-1, 1):
        pts, ns = [], []
        for t in np.linspace(0, 1, 34):
            r = np.radians(np.interp(t, [0, .12, .42, .7, 1], [-62, -45, 8, 62, 112])); h = ray(np.array([sg * k * np.interp(t, [0, .35, .7, 1], [.070, .088, .092, .108]), 1.30 * k, 0.]), np.array([0, np.cos(r), np.sin(r)]))
            if h: pts.append(h[0]); ns.append(h[1])
        n1 = len(pts)
        for t in np.linspace(.12, 1, 22):
            r = np.radians(np.interp(t, [0, .45, 1], [42, 88, 150])); y = np.interp(t, [0, .5, 1], [pts[n1 - 1][1], pts[n1 - 1][1] - .055, 1.075 * k]); h = ray(np.array([0, y, 0.]), np.array([sg * np.sin(r), 0, np.cos(r)]))
            if h: pts.append(h[0]); ns.append(h[1])
        pts, ns = np.array(pts), np.array(ns); K = np.exp(-np.linspace(-1.6, 1.6, 7) ** 2); K /= K.sum()
        for _ in range(2): e = np.vstack([pts[:1]] * 3 + [pts] + [pts[-1:]] * 3); f = np.vstack([ns[:1]] * 3 + [ns] + [ns[-1:]] * 3); pts = np.stack([np.convolve(e[:, j], K, 'valid') for j in range(3)], 1); ns = np.stack([np.convolve(f[:, j], K, 'valid') for j in range(3)], 1)
        ns /= np.linalg.norm(ns, axis=1, keepdims=True); a = np.vstack([[sg * .066 * k, cy + hh - .055, zb + .004], pts[:n1] + ns[:n1] * .0125]); na = np.vstack([[0, .6, -.8], ns[:n1]]); wd = np.full(len(a), .029); wd[-4:] = [.029, .027, .023, .017]; th = np.full(len(a), .0062); th[-3:] = [.0058, .005, .004]; fab.append(tube(a, wd, 14, th, na))
        b = np.vstack([pts[n1 - 3:] + ns[n1 - 3:] * .0085, [sg * .128 * k, 1.055 * k, zb - .02]]); trim.append(tube(b, .0125, 8, .0022, np.vstack([ns[n1 - 3:], [sg, 0, 0]]))); trim.append(rbox(a[-1] + na[-1] * .003, np.array([.017, .009, .004]), .0035, None, 4))
    tree = cKDTree(P[tor]); si, sw = body['si'][tor], body['sw'][tor]; nb = len(BI)
    for x in fab + trim:
        n = len(x['p']); D = np.zeros((n, nb)); d, i = tree.query(x['p'], k=8); w = 1 / (d - d[:, :1] * .92 + .0015) ** 2; w /= w.sum(1, keepdims=True); I = np.arange(n)
        for u in range(8):
            for v in range(4): np.add.at(D, (I, si[i[:, u], v]), w[:, u] * sw[i[:, u], v])
        Rb = np.zeros(nb); Rb[BI['Bip01_Spine2']], Rb[BI['Bip01_Spine1']] = .75, .25; f = np.ones(n) if x['p'][:, 2].max() < zb + .03 else np.clip((zb + .045 - x['p'][:, 2]) / .05, 0, 1); D = D * (1 - f[:, None]) + Rb * f[:, None]; s = np.argsort(-D, 1)[:, :4]; q = np.take_along_axis(D, s, 1); q /= q.sum(1, keepdims=True); x['si'], x['sw'] = s * (q > 0), q
    return [('BackpackFabric', join(fab), dict(c=wc, n=wn, rough=.88, ds=True)), ('BackpackTrim', join(trim), dict(col=[.012, .013, .016, 1], n=wn, rough=.6, ds=True))]
