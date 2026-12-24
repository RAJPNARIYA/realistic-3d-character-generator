#!/usr/bin/env python3
"""Render still sheets of a generated character with headless Chrome (optional; needs the playwright package and a Chrome/Chromium).
preview.py <character folder> [--mode turnaround|gestures|expressions] [--gestures a,b] [--out file.jpg]"""
import argparse, functools, http.server, json, math, os, pathlib, shutil, sys, threading
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rcg import source
PAGE = '''<!DOCTYPE html><body style="margin:0;background:#000"><script type="importmap">{"imports":{"three":"/three/build/three.module.js","three/addons/":"/three/examples/jsm/"}}</script><script type="module">
import * as THREE from 'three';import {GLTFLoader} from 'three/addons/loaders/GLTFLoader.js';import {RoomEnvironment} from 'three/addons/environments/RoomEnvironment.js';Object.assign(window,{THREE,GLTFLoader,RoomEnvironment});window.ok=1</script>'''
JS = '''async o=>{const {w:W,h:H,cols:c}=o,g=await new GLTFLoader().loadAsync('/c/viewer/character.glb?'+Math.random()),m=g.scene,r=new THREE.WebGLRenderer({antialias:true,preserveDrawingBuffer:true}),R=Math.ceil(o.v.length/c);r.setSize(W*c,H*R);document.body.replaceChildren(r.domElement);r.setScissorTest(true);r.toneMapping=THREE.ACESFilmicToneMapping;r.toneMappingExposure=1.05;r.shadowMap.enabled=true;r.shadowMap.type=THREE.PCFSoftShadowMap;
const s=new THREE.Scene();s.background=new THREE.Color(0xa89f96);s.environment=new THREE.PMREMGenerator(r).fromScene(new RoomEnvironment(),.04).texture;s.environmentIntensity=.55;const l=new THREE.DirectionalLight(0xfff0de,2.5);l.position.set(1.7,3.3,2.7);l.castShadow=true;l.shadow.mapSize.set(2048,2048);Object.assign(l.shadow.camera,{left:-1.3,right:1.3,top:1.6,bottom:-1.3,near:.5,far:8});l.shadow.normalBias=.012;l.target.position.y=.9;const k=new THREE.DirectionalLight(0xdbe8ff,1);k.position.set(-2.4,2.6,-2.8);s.add(l,l.target,k,m);const f=new THREE.Mesh(new THREE.PlaneGeometry(9,9).rotateX(-Math.PI/2),new THREE.MeshStandardMaterial({color:0x968d84,roughness:.95}));f.receiveShadow=true;s.add(f);
let hd,hb;m.traverse(x=>{if(x.isMesh){x.frustumCulled=false;x.castShadow=x.receiveShadow=true;if(x.morphTargetDictionary)hd=x;if(x.name==='Hair')x.castShadow=x.receiveShadow=false}if(x.name==='Bip01_Head')hb=x;if(x.isBone)x.userData.r=[x.position.clone(),x.quaternion.clone()]});const mx=new THREE.AnimationMixer(m),q=new THREE.Vector3();
o.v.forEach((v,i)=>{mx.stopAllAction();m.traverse(b=>{if(b.isBone){b.position.copy(b.userData.r[0]);b.quaternion.copy(b.userData.r[1])}});hd.morphTargetInfluences.fill(0);if(v.clip){const a=g.animations.find(a=>a.name===v.clip);mx.clipAction(a).play();mx.setTime(Math.min(v.t<0?-v.t*a.duration:v.t,a.duration-1e-3))}
for(const n in v.m||{})for(const z of n in hd.morphTargetDictionary?[n]:[n+'Left',n+'Right'])hd.morphTargetInfluences[hd.morphTargetDictionary[z]]=v.m[n];m.updateMatrixWorld(true);const cam=new THREE.PerspectiveCamera(v.fov||26,W/H,.05,50);let T=v.l;if(v.head){hb.getWorldPosition(q);T=[q.x,q.y+.045,q.z+.02]}cam.position.set(v.head?T[0]+v.c[0]:v.c[0],v.head?T[1]+v.c[1]:v.c[1],v.head?T[2]+v.c[2]:v.c[2]);cam.lookAt(...T);const X=(i%c)*W,Y=(R-1-Math.floor(i/c))*H;r.setViewport(X,Y,W,H);r.setScissor(X,Y,W,H);r.render(s,cam)});return r.domElement.toDataURL('image/jpeg',.9)}'''
class Handler(http.server.SimpleHTTPRequestHandler):
    root = {}
    def log_message(self, *a): pass
    def translate_path(self, path):
        path = path.split('?')[0]
        for k, v in self.root.items():
            if path.startswith(k): return str(v / path[len(k):])
        return '/nonexistent'
    def do_GET(self):
        if self.path == '/': b = PAGE.encode(); self.send_response(200); self.send_header('content-type', 'text/html'); self.send_header('content-length', str(len(b))); self.end_headers(); self.wfile.write(b)
        else: super().do_GET()
def chrome():
    for c in ('google-chrome', 'google-chrome-stable', 'chromium', 'chromium-browser'):
        if shutil.which(c): return shutil.which(c)
    return None
def render(folder, views, cols, out, w=300, h=400):
    import base64
    try: from playwright.sync_api import sync_playwright
    except ImportError: sys.exit('Preview stills need the playwright package. The interactive viewer in the viewer/ folder works without it.')
    source.setup(False); H = type('H', (Handler,), dict(root={'/three/': source.CACHE / 'node_modules/three', '/c/': pathlib.Path(folder)})); srv = http.server.ThreadingHTTPServer(('127.0.0.1', 0), H); threading.Thread(target=srv.serve_forever, daemon=True).start()
    with sync_playwright() as p:
        b = p.chromium.launch(executable_path=chrome(), args=['--use-angle=swiftshader', '--enable-unsafe-swiftshader', '--ignore-gpu-blocklist', '--no-sandbox']); g = b.new_page(viewport={'width': 400, 'height': 400}); g.set_default_timeout(280000); g.on('pageerror', lambda e: print('page error:', e)); g.goto(f'http://127.0.0.1:{srv.server_port}/'); g.wait_for_function('window.ok'); d = g.evaluate(JS, dict(v=views, cols=cols, w=w, h=h)); b.close()
    srv.shutdown(); pathlib.Path(out).write_bytes(base64.b64decode(d.split(',')[1])); return out
def turnaround(): F = [0, .9, 0]; return [dict(c=[1.3, 1.15, 4.5], l=F, clip='idle', t=1), dict(c=[4.6, 1.15, .3], l=F, clip='idle', t=1), dict(c=[-1.3, 1.25, -4.5], l=F, clip='idle', t=1), dict(head=1, c=[.25, .03, .98], clip='idle', t=1), dict(head=1, c=[.95, .02, .30], clip='idle', t=1)]
def main():
    a = argparse.ArgumentParser(description=__doc__); a.add_argument('folder'); a.add_argument('--mode', default='turnaround', choices=['turnaround', 'gestures', 'expressions']); a.add_argument('--gestures'); a.add_argument('--out'); a.add_argument('--frames', type=int, default=8); a = a.parse_args(); f = pathlib.Path(a.folder); man = json.load(open(f / 'viewer/manifest.json')); (f / 'previews').mkdir(exist_ok=True); out = a.out or f / f'previews/{a.mode}.jpg'
    if a.mode == 'turnaround': render(f, turnaround(), 5, out, 380, 520)
    elif a.mode == 'gestures':
        ids = a.gestures.split(',') if a.gestures else [c['id'] for c in man['clips']]; n = a.frames; render(f, [dict(clip=i, t=-(k + .5) / n, c=[1.2, 1.2, 4.7], l=[0, .93, 0]) for i in ids for k in range(n)], n, out, 170, 220); print('rows:', ', '.join(ids))
    else: e = [k for k in man['expressions']]; render(f, [dict(head=1, c=[.2, .02, .95], m=man['expressions'][k]) for k in e], 6, out, 300, 340); print('order:', ', '.join(e))
    print(out)
if __name__ == '__main__': main()
