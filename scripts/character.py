#!/usr/bin/env python3
"""Realistic 3D Character Generator, command line. Run with -h, or: character.py <command> -h"""
import argparse, json, pathlib, sys
sys.path.insert(0, str(pathlib.Path(__file__).resolve().parent))
from rcg import config, source

def load(p): p = pathlib.Path(p); return json.load(open(p / 'character.json' if p.is_dir() else p))
def summary(c):
    o = c['outfit']; f = ', '.join(f'{k} {v:+.1f}' for k, v in c['face'].items() if k not in ('base', 'beard') and v) or 'as base model'; col = lambda v: v['color'] or 'original colours'; name = lambda part: '/'.join(config.CAT[part + ('' if part == 'shoes' else 's')].get(o[part]['item'], {'types': ['?']})['types'][:1]).replace('_', ' ')
    L = [('Character ID', c['id']), ('Name', c['name']), ('Gender / age', f"{c['gender']}, {c['age']}"), ('Role', c['role'].replace('_', ' ')), ('Body / height', f"{c['body_type']}, {c['height_cm']:.0f} cm"), ('Skin / eyes', f"{c['skin_tone']} / {c['eyes']}"), ('Face', f"{f} ({c['face']['base']}, beard: {c['face']['beard']})"), ('Hair', f"{c['hair']['style'].replace('_', ' ')}, {c['hair']['color']}"),
         ('Top', f"{name('top')}, {col(o['top'])}"), ('Bottom', f"{name('bottom')}, {col(o['bottom'])}"), ('Shoes', f"{name('shoes')}, {col(o['shoes'])}"), ('Accessories', ', '.join(c['accessories']).replace('_', ' ') or 'none'), ('Personality', c['personality']), ('Visual style', c['visual_style'].replace('_', ' ')), ('Look', c['look'] if isinstance(c['look'], str) else 'custom' if c['look'] else 'natural'),
         ('Animations', f"{len(c['gestures']) + len(c['custom_gestures'])}: " + ', '.join(config.GES['gestures'][g]['label'] for g in c['gestures']) + (', ' + ', '.join(x.get('label', k) for k, x in c['custom_gestures'].items()) if c['custom_gestures'] else ''))]
    return '\n'.join(f'{k:14} {v}' for k, v in L)
def merge(a, b):
    for k, v in b.items():
        if isinstance(v, dict) and isinstance(a.get(k), dict): merge(a[k], v)
        else: a[k] = v
    return a
def finish(raw, a):
    c, warn = config.resolve(raw); print(summary(c)); [print('note:', w) for w in warn]
    if getattr(a, 'dry_run', False): return
    from rcg import build
    out = build.build(c, a.out); print('output:', out)
    if not a.no_check:
        import subprocess; r = subprocess.run([sys.executable, pathlib.Path(__file__).parent / 'validate.py', out], text=True, capture_output=True); print(r.stdout.strip() or r.stderr[-800:])
        if r.returncode: sys.exit(1)
def main():
    p = argparse.ArgumentParser(description=__doc__); s = p.add_subparsers(dest='cmd', required=True)
    s.add_parser('setup', help='download the source library index and three.js (once per workspace)'); s.add_parser('options', help='every predefined option'); s.add_parser('gestures', help='list gestures and packages'); s.add_parser('catalog', help='list base faces and garments'); s.add_parser('clips', help='motion-capture clips bundled for custom gestures')
    def common(q): q.add_argument('--out', default='characters', help='output folder'); q.add_argument('--no-check', action='store_true')
    q = s.add_parser('summary', help='fill defaults and show the configuration, build nothing'); q.add_argument('config'); q.add_argument('--save')
    q = s.add_parser('build', help='generate a character from a configuration'); q.add_argument('config'); common(q)
    q = s.add_parser('add-gestures', help='add gestures to an existing character'); q.add_argument('character'); q.add_argument('gestures', nargs='+'); common(q)
    q = s.add_parser('modify', help='change an existing character; identity and ID are kept'); q.add_argument('character'); q.add_argument('--set', required=True, help="JSON patch, e.g. '{\"outfit\":{\"top\":{\"item\":\"hoodie\",\"color\":\"teal\"}}}'"); q.add_argument('--new-id', action='store_true', help='treat the result as a different character'); common(q)
    q = s.add_parser('dialogue', help='bake a lip-synced line from word timings'); q.add_argument('character'); q.add_argument('line', help='JSON file: {id, words:[[text,start,end]], expression, base}'); common(q)
    a = p.parse_args()
    try:
        if a.cmd == 'setup': source.setup()
        elif a.cmd == 'options':
            for k, v in config.OPT.items(): print(f'\n{k}:'); [print(f'  {n:20}', (x if isinstance(x, str) else x.get('about', '') if isinstance(x, dict) else x)) for n, x in v.items()]
        elif a.cmd == 'gestures':
            for cat in ('Basic', 'Body', 'Conversation', 'Emotion'): print(f'\n{cat}'); [print(f"  {k:13} {v['label']:32} {v['about']}") for k, v in config.GES['gestures'].items() if v['category'] == cat and not v.get('helper')]
            print('\nPackages'); [print(f"  {k:10} {v['label']}: " + ('everything above' if v['gestures'] == '*' else ', '.join(v['gestures']))) for k, v in config.GES['packages'].items()]
        elif a.cmd == 'catalog':
            for t in ('heads', 'tops', 'bottoms', 'shoes'): print(f'\n{t}'); [print(f"  {v['gender']:7}{k:20} " + ', '.join(v.get('hair') or v['types']) + (f"  (looks {v['age'][0]}-{v['age'][1]})" if 'age' in v else '')) for k, v in config.CAT[t].items()]
        elif a.cmd == 'clips': from rcg import motion; print('\n'.join(motion.available()))
        elif a.cmd == 'summary':
            c, w = config.resolve(load(a.config)); print(summary(c)); [print('note:', x) for x in w]
            if a.save: json.dump(c, open(a.save, 'w'), indent=1); print('saved', a.save)
        elif a.cmd == 'build': finish(load(a.config), a)
        elif a.cmd == 'add-gestures': c = load(a.character); c['gestures'] = {'package': 'custom', 'add': c['gestures'] + a.gestures}; finish(c, a)
        elif a.cmd == 'modify':
            c = load(a.character); patch = json.loads(a.set); old = c['identity']
            if 'hair' in patch and 'style' in patch['hair']: c['face']['base'] = None
            c = merge(c, patch); a.new_id and c.pop('id'); r, _ = config.resolve(c)
            if r['identity'] != old and not a.new_id: print(f"note: this changes the face, hair, skin, eyes, height or build; the ID stays {r['id']}. Use --new-id to make a separate character.")
            finish(c, a)
        elif a.cmd == 'dialogue': c = load(a.character); l = json.load(open(a.line)); c['dialogue'] = [x for x in c['dialogue'] if x['id'] != l['id']] + [l]; finish(c, a)
    except (config.ConfigError, RuntimeError, ValueError) as e: sys.exit(f'error: {e}')
if __name__ == '__main__': main()
