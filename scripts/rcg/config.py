"""Character configuration: options, defaults, validation, base-model selection and the persistent character ID."""
import copy, hashlib, json, re
from . import source
A = source.SKILL / 'assets'
OPT = json.load(open(A / 'options.json')); CAT = json.load(open(A / 'catalog.json')); GES = json.load(open(source.SKILL / 'animations/gestures.json'))
class ConfigError(ValueError): pass
HEX = re.compile(r'^#[0-9a-fA-F]{6}$')
def slug(s): return re.sub(r'[^a-z0-9]+', '-', s.lower()).strip('-') or 'character'
def key(s): return re.sub(r'[^a-z0-9]+', '_', str(s).lower()).strip('_')
def colour(v, table, what):
    if v is None or v == 'original': return None
    if HEX.match(str(v)): return v.lower()
    k = key(v)
    if k in OPT[table]: return OPT[table][k]
    raise ConfigError(f"Unknown {what} '{v}'. Use '#rrggbb' or one of: {', '.join(OPT[table])}")
def choose(v, table, what):
    k = key(v)
    if k not in OPT[table]: raise ConfigError(f"Unknown {what} '{v}'. Options: {', '.join(OPT[table])}")
    return k
def age_of(v):
    if isinstance(v, (int, float)): return int(v)
    n = [int(x) for x in re.findall(r'\d+', str(v))]
    if not n: raise ConfigError(f"Age '{v}' is not a number or range")
    return round(sum(n[:2]) / len(n[:2]))
def height_of(v):
    if isinstance(v, (int, float)): return float(v) if v > 3 else v * 100
    s = str(v); m = re.match(r"^\s*(\d)\s*(?:'|ft|feet)\s*(\d{1,2})?", s)
    if m: return (int(m[1]) * 12 + int(m[2] or 0)) * 2.54
    n = float(re.findall(r'[\d.]+', s)[0]); return n if n > 3 else n * 100
def pick_head(c):
    want = c['hair'].get('style'); pool = {k: v for k, v in CAT['heads'].items() if v['gender'] == c['gender']}; w = key(want) if want else None; age = c['age']
    if w and not any(w in v['hair'] for v in pool.values()): raise ConfigError(f"No {c['gender']} base has hairstyle '{want}'. Available: {', '.join(sorted({h for v in pool.values() for h in v['hair']}))}")
    sc = lambda v: (0 if not w or w in v['hair'] else 100) + (0 if v['age'][0] <= age <= v['age'][1] else min(abs(age - v['age'][0]), abs(age - v['age'][1]))) + (0 if v.get('beard', 'none') == 'none' or c['face'].get('beard') not in (None, 'none') else 3) + v.get('rank', 0)
    return min(pool, key=lambda k: (sc(pool[k]), k))
def resolve(raw):
    """Fill defaults, pick base models, validate. Returns a complete config that rebuilds the identical character."""
    c = copy.deepcopy(raw); c.setdefault('version', 1); warn = []
    if not c.get('name'): raise ConfigError('A character needs a name')
    g = key(c.get('gender', '')); c['gender'] = {'m': 'male', 'man': 'male', 'f': 'female', 'woman': 'female'}.get(g, g)
    if c['gender'] not in ('male', 'female'): raise ConfigError("gender must be 'male' or 'female' (the source library has these two body rigs)")
    c['age'] = age_of(c.get('age', 24))
    if c['age'] < 18: raise ConfigError('This generator only builds adults (18+); the adult rigs and motion do not fit child proportions')
    c['role'] = key(c.get('role', 'student')); role = OPT['roles'].get(c['role']); 
    if not role: warn.append(f"No preset for role '{c['role']}', using casual clothes"); role = OPT['roles']['student']
    c['height_cm'] = round(height_of(c.get('height_cm', 175 if c['gender'] == 'male' else 163)), 1)
    if not 140 <= c['height_cm'] <= 215: raise ConfigError('height must be between 140 and 215 cm')
    c['body_type'] = choose(c.get('body_type', 'average'), 'body_types', 'body type'); c['visual_style'] = choose(c.get('visual_style', 'photorealistic'), 'visual_styles', 'visual style'); c['personality'] = choose(c.get('personality', 'friendly'), 'personalities', 'personality')
    c['skin_tone'] = colour(c.get('skin_tone', 'medium_brown'), 'skin_tones', 'skin tone'); c['face'] = dict(c.get('face') or {}); c['hair'] = dict(c.get('hair') or {}); c['hair']['color'] = colour(c['hair'].get('color', 'black' if c['age'] < 58 else 'grey'), 'hair_colors', 'hair colour'); c['eyes'] = colour(c.get('eyes', 'dark_brown'), 'eye_colors', 'eye colour')
    for k in list(c['face']):
        if k in ('base', 'beard'): continue
        if k not in OPT['face_sliders']: raise ConfigError(f"Unknown facial feature '{k}'. Sliders: {', '.join(OPT['face_sliders'])}")
        v = c['face'][k]; v = OPT['face_words'].get(key(v), v) if isinstance(v, str) else v
        if not isinstance(v, (int, float)) or abs(v) > 1: raise ConfigError(f"face.{k} must be between -1 and 1"); 
        c['face'][k] = v
    c['face'].setdefault('beard', 'none'); c['face'].setdefault('base', None); c['face']['base'] = c['face']['base'] or pick_head(c); H = CAT['heads'].get(c['face']['base'])
    if not H: raise ConfigError(f"Unknown face base '{c['face']['base']}'. Run: character.py catalog")
    if H['gender'] != c['gender']: raise ConfigError(f"Face base {c['face']['base']} is {H['gender']}")
    c['hair'].setdefault('style', H['hair'][0]); out = dict(role.get(c['gender'], role.get('any', {}))); out.update(c.get('outfit') or {}); r = {}
    for part in ('top', 'bottom', 'shoes'):
        v = out.get(part); v = dict(v) if isinstance(v, dict) else {'item': v} if v else {}; it = v.get('item'); table = CAT[part + 's' if part != 'shoes' else 'shoes']; pool = {k: x for k, x in table.items() if x['gender'] == c['gender']}
        if it and it in table: k = it
        elif it:
            m = [k for k, x in pool.items() if key(it) in x['types']]
            if not m: raise ConfigError(f"No {c['gender']} {part} like '{it}'. Available: {', '.join(sorted({y for x in pool.values() for y in x['types']}))}")
            k = m[0]
        else: k = r['top']['item'] if part != 'top' and r['top']['item'] in table else next(iter(pool))
        if table[k]['gender'] != c['gender']: raise ConfigError(f'{k} is made for the {table[k]["gender"]} rig')
        r[part] = {'item': k, 'color': colour(v.get('color'), 'cloth_colors', f'{part} colour'), 'plain': bool(v.get('plain', True))}
    c['outfit'] = r; c['accessories'] = [key(a) for a in c.get('accessories', role.get('accessories', []))]
    for a in c['accessories']:
        if a not in OPT['accessories']: raise ConfigError(f"Unknown accessory '{a}'. Options: {', '.join(OPT['accessories'])}")
    c['look'] = c.get('look') or None
    if isinstance(c['look'], str): c['look'] = choose(c['look'], 'looks', 'look')
    c['gestures'] = gestures(c.get('gestures', 'standard')); c.setdefault('custom_gestures', {}); c.setdefault('dialogue', [])
    ident = {k: c[k] for k in ('name', 'gender', 'skin_tone', 'eyes', 'body_type', 'height_cm')} | {'face': c['face'], 'hair': c['hair']}; c['identity'] = hashlib.sha1(json.dumps(ident, sort_keys=True).encode()).hexdigest()[:8]; c.setdefault('id', f"{slug(c['name'])}-{c['identity'][:6]}")
    return c, warn
def gestures(v):
    """'standard' | ['idle', ...] | {'package':..., 'add':[...], 'remove':[...]} -> ordered list with helpers included"""
    allg = GES['gestures']; pub = [k for k, x in allg.items() if not x.get('helper')]
    if isinstance(v, str): v = {'package': v}
    if isinstance(v, dict):
        p = key(v.get('package', 'custom')); base = [] if p == 'custom' else GES['packages'][p]['gestures'] if p in GES['packages'] else None
        if base is None: raise ConfigError(f"Unknown package '{p}'. Options: {', '.join(GES['packages'])}, custom")
        v = [x for x in (pub if base == '*' else base) + [key(a) for a in v.get('add', [])] if x not in {key(a) for a in v.get('remove', [])}]
    v = [key(x) for x in v]; bad = [x for x in v if x not in allg]
    if bad: raise ConfigError(f"Unknown gesture(s): {', '.join(bad)}. Run: character.py gestures")
    if 'idle' not in v: v = ['idle'] + v
    o = []
    for x in v:
        for y in allg[x].get('needs', []) + [x] + ([allg[x]['then']] if allg[x].get('then') else []):
            if y not in o: o.append(y)
    return o
