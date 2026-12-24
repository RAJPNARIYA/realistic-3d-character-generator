"""Minimal, dependency-free GLB writer (positions, skins, sparse morph targets, quantised animation)."""
import json, struct
import numpy as np

class GLB:
    def __init__(self, copyright=None):
        self.bin = bytearray()
        asset = dict(version='2.0', generator='realistic-3d-character-generator')
        if copyright: asset['copyright'] = copyright
        self.j = dict(asset=asset, scene=0, scenes=[dict(nodes=[])], nodes=[], meshes=[], accessors=[], bufferViews=[], buffers=[], materials=[], textures=[], images=[],
                      samplers=[dict(magFilter=9729, minFilter=9987, wrapS=10497, wrapT=10497)], skins=[], animations=[])
    def view(self, b, target=None):
        while len(self.bin) % 4: self.bin.append(0)
        v = dict(buffer=0, byteOffset=len(self.bin), byteLength=len(b))
        if target: v['target'] = target
        self.bin += b; self.j['bufferViews'].append(v); return len(self.j['bufferViews']) - 1
    def acc(self, a, typ, ct=5126, mm=False, target=None, norm=False):
        dt = {5126: '<f4', 5121: 'u1', 5123: '<u2', 5125: '<u4', 5122: '<i2', 5120: 'i1'}[ct]; a = np.asarray(a).astype(dt)
        d = dict(bufferView=self.view(a.tobytes(), target), componentType=ct, count=len(a), type=typ)
        if norm: d['normalized'] = True
        if mm: b = a.reshape(len(a), -1); d['min'] = [float(x) for x in b.min(0)]; d['max'] = [float(x) for x in b.max(0)]
        self.j['accessors'].append(d); return len(self.j['accessors']) - 1
    def sparse(self, delta, count):
        nz = np.where(np.abs(delta).max(1) > 2e-5)[0]
        if not len(nz): nz = np.array([0])
        v = delta[nz].astype('<f4'); full = np.vstack([v, np.zeros((1, 3), 'f4')])
        self.j['accessors'].append(dict(componentType=5126, count=count, type='VEC3', min=[float(x) for x in full.min(0)], max=[float(x) for x in full.max(0)],
            sparse=dict(count=len(nz), indices=dict(bufferView=self.view(nz.astype('<u2').tobytes()), componentType=5123), values=dict(bufferView=self.view(v.tobytes())))))
        return len(self.j['accessors']) - 1
    def tex(self, path):
        b = open(path, 'rb').read(); self.j['images'].append(dict(bufferView=self.view(b), mimeType='image/png' if str(path).endswith('png') else 'image/jpeg'))
        self.j['textures'].append(dict(sampler=0, source=len(self.j['images']) - 1)); return len(self.j['textures']) - 1
    def save(self, path):
        self.j['buffers'] = [dict(byteLength=len(self.bin))]; j = {k: v for k, v in self.j.items() if v != []}
        js = json.dumps(j, separators=(',', ':')).encode(); js += b' ' * (-len(js) % 4); b = bytes(self.bin) + b'\0' * (-len(self.bin) % 4)
        with open(path, 'wb') as f: f.write(struct.pack('<4sII', b'glTF', 2, 28 + len(js) + len(b)) + struct.pack('<I4s', len(js), b'JSON') + js + struct.pack('<I4s', len(b), b'BIN\0') + b)
