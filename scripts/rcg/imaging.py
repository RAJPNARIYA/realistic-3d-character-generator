"""Small Lab-space imaging toolkit shared by the skin, hair and cloth painters."""
import cv2, numpy as np
S = 2048
yy, xx = np.mgrid[0:S, 0:S].astype('f4') * 800 / S       # texture coordinates on an 800-unit grid, resolution independent
def lab(i): return cv2.cvtColor(i[..., :3].astype('f4') / 255, cv2.COLOR_BGR2LAB)
def bgr(l): return np.clip(cv2.cvtColor(l.astype('f4'), cv2.COLOR_LAB2BGR) * 255, 0, 255)
def blur(x, s): return cv2.GaussianBlur(x.astype('f4'), (0, 0), s)
def smooth(a, b, x): t = np.clip((x - a) / (b - a), 0, 1); return t * t * (3 - 2 * t)
def hex_lab(h):
    h = h.lstrip('#'); return lab(np.uint8([[[int(h[4:6], 16), int(h[2:4], 16), int(h[0:2], 16)]]]))[0, 0]
def poly(pts, b=8): m = np.zeros((S, S), 'f4'); cv2.fillPoly(m, [np.int32(np.array(pts) * S / 800)], 1.); return blur(m, b)
def ellipse(cx, cy, a, b, soft): return 1 - smooth(1 - soft, 1 + soft, np.hypot((xx - cx) / a, (yy - cy) / b))
def uvmask(uv, dilate=0):
    m = np.zeros((S, S), 'u1')
    for q in uv.reshape(-1, 3, 2) * [S, -S] + [0, S]: cv2.fillConvexPoly(m, np.round(q).astype(int), 255)
    return (cv2.dilate(m, np.ones((dilate, dilate))) if dilate else m).astype('f4') / 255
def pad(img, mask):
    """Fill texels outside the UV islands with nearby colour, so mipmaps never bleed a wrong colour across a seam."""
    img = img.astype('f4'); m = (mask > .5).astype('f4'); lv = [(img * m[..., None], m)]
    while lv[-1][0].shape[0] > 4: a, w = lv[-1]; lv.append(tuple(cv2.resize(v, None, fx=.5, fy=.5, interpolation=cv2.INTER_AREA) for v in (a, w)))
    cur = lv[-1][0] / (lv[-1][1][..., None] + 1e-6)
    for a, w in lv[-2::-1]: k = np.clip(w, 0, 1)[..., None]; cur = cv2.resize(cur, (a.shape[1], a.shape[0])) * (1 - k) + a / (w[..., None] + 1e-6) * k
    return np.where((m > 0)[..., None], img, cur)
def add_normal(n, height, k, mask):
    v = n[..., :3].astype('f4') / 127.5 - 1; v[..., 2] -= cv2.Sobel(height.astype('f4'), cv2.CV_32F, 1, 0) * k * mask; v[..., 1] += cv2.Sobel(height.astype('f4'), cv2.CV_32F, 0, 1) * k * mask
    v /= np.linalg.norm(v, axis=2, keepdims=True); return np.clip((v + 1) * 127.5, 0, 255).astype('u1')
def tone(L, target, k=1.1, clip=14, mask=None, kill=None):
    """Repaint a fabric in a new colour while keeping its photographed folds. kill = texels (logos, stripes) whose own detail is dropped."""
    l = L[..., 0].copy(); m = np.ones_like(l) if mask is None else (mask > .5).astype('f4')
    if kill is not None: g = m * (1 - np.clip(kill, 0, 1)); l = l * (1 - kill) + blur(pad(np.dstack([l] * 3), g)[..., 0], 6) * kill
    mu = (l * m).sum() / max(m.sum(), 1); d = np.clip((l - mu) * k, -clip, clip * .8)
    return np.dstack([np.clip(target[0] + d, 2, 96), np.full_like(l, target[1]), np.full_like(l, target[2])])
