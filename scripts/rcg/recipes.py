"""Authored moves: inverse kinematics layered over motion-captured stances. Each recipe takes a Rig and returns a clip."""
import numpy as np
from .motion import *
PALM = {'L': 1., 'R': 1.}                      # the hand bone's local +Y is the palm normal on both sides
def stance(rig, n, start=60, rate=.6): c = sample(mocap('m_idle_neutral_01', rig), start + np.arange(n) * rate); return c, sample(c, np.arange(n))
def scale(rig): return rig.t[ROOT][1] / .895

def jump(rig):
    N = 66; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 0, 60 / 65); to, ta = .60, 1.10; h = .5 * 9.81 * ((ta - to) / 2) ** 2; air = (t >= to) & (t <= ta); u = t - to
    y = curve(t, [(0, 0), (.12, -.01), (.42, -.27), (.50, -.24), (to, .045)]); y = np.where(air, .045 + 4 * h * u * (ta - to - u) / (ta - to) ** 2, y); y = np.where(t > ta, curve(t, [(ta, .045), (ta + .05, -.05), (ta + .20, -.21), (ta + .34, -.18), (ta + .66, -.02), (ta + .85, 0), (2.3, 0)]), y)
    lean = curve(t, [(0, 0), (.42, 30), (.62, -2), (.85, 3), (1.10, 8), (1.31, 25), (1.60, 9), (1.95, 0)]); c['pos'][ROOT][:, 1] += y * k; c['pos'][ROOT][:, 2] += curve(t, [(0, 0), (.42, -.07), (.62, 0), (1.1, 0), (1.30, -.055), (1.8, 0)]) * k; root_turn(c, turn('x', np.radians(lean * .55)))
    for b, q in (('Bip01_Spine1', .25), ('Bip01_Spine2', .2), ('Bip01_Neck', -.35), ('Bip01_Head', -.35)): add(c, b, turn('z', np.radians(lean * q)))
    fy = np.where(air, 4 * h * u * (ta - to - u) / (ta - to) ** 2, 0); tuck = np.where(air, np.sin(np.pi * np.clip(u / (ta - to), 0, 1)) ** 2 * .075, 0); heel = np.radians(curve(t, [(0, 0), (.46, 0), (.58, 28), (.70, 42), (.92, 24), (1.08, 12), (1.15, 0), (2.2, 0)]))
    d = np.stack([0 * t, fy + tuck + np.sin(heel) * .105, -tuck * .9 + (1 - np.cos(heel)) * .05], 1) * k; plant_feet(c, ref, d, d * [1, 1, 1.12], pitch=heel)
    for s, g in (('L', 1), ('R', -1)):
        sw = np.radians(curve(t, [(0, -4), (.16, 2), (.36, 56), (.48, 32), (.67, -68), (.84, -102), (1.0, -75), (1.2, -28), (1.42, 14), (1.75, -2), (2.1, -4)])); e = np.radians(curve(t, [(0, 18), (.40, 34), (.60, 48), (.82, 52), (1.1, 46), (1.35, 30), (1.8, 22), (2.1, 18)])); _, P = fk(c); S = P[f'Bip01_{s}_UpperArm']; ab = curve(t, [(0, .10), (.4, .20), (.8, .26), (1.2, .30), (1.9, .10)])
        dr = unit(np.stack([g * ab, -np.cos(sw), -np.sin(sw)], 1)); L1, L2 = np.linalg.norm(rig.t[f'Bip01_{s}_Forearm']), np.linalg.norm(rig.t[f'Bip01_{s}_Hand']); D = np.sqrt(L1 ** 2 + L2 ** 2 + 2 * L1 * L2 * np.cos(e)); pole = np.stack([g * (.35 + 0 * t), -.2 + .5 * (np.cos(sw) < 0), -np.cos(sw) - .15], 1)
        arm(c, s, S + dr * D[:, None], pole, curve(t, [(0, 0), (.16, 1), (1.6, 1), (2.1, 0)])); hand_pose(c, s, 'fist', curve(t, [(0, 0), (.4, .6), (1.2, .45), (1.9, 0)]))
    morph(c, browDown=curve(t, [(0, 0), (.45, .5), (.8, 0), (2.1, 0)]), jawOpen=curve(t, [(0, 0), (.5, .05), (.75, .28), (1.15, .12), (1.6, 0)]), mouthSmile=curve(t, [(0, .2), (1.3, .1), (1.8, .35), (2.1, .24)])); blinks(c, [1.2]); return c

def scared(rig):
    N = 105; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N); A = curve(t, [(0, 0), (.10, .02), (.34, 1), (2.55, 1), (3.15, 0), (3.5, 0)]); tr = A * curve(t, [(0, 0), (.35, .4), (.7, 1), (2.5, .8), (3, 0)]); J = lambda f, s, a: tremble(t, f, s) * tr * a
    c['pos'][ROOT] += np.stack([J(5, 1, .0012) - .02 * A, -.085 * A + J(7, 2, .0015), -.115 * A], 1) * k; root_turn(c, Ro.from_rotvec(np.stack([np.radians(6 * A), np.radians(-13 * A), 0 * t], 1))); st = ease(.14, .48, t) - ease(2.62, 3.02, t); lf = np.exp(-((t - .31) / .09) ** 2) * .055 + np.exp(-((t - 2.82) / .10) ** 2) * .045; plant_feet(c, ref, None, np.stack([-.035 * st, lf, -.27 * st], 1) * k)
    for b, q in (('Bip01_Spine1', -10), ('Bip01_Spine2', 7), ('Bip01_Neck', 5), ('Bip01_Head', -3)): add(c, b, turn('z', np.radians(q * A + J(8, 3 + len(b), .5))))
    add(c, 'Bip01_Head', turn('x', np.radians(13 * A + J(6, 8, .7) + 6 * np.sin(2 * np.pi * (t - .6) / 1.5) * A * (t > .6))))
    for s, g in (('L', 1), ('R', -1)):
        r = s == 'R'; add(c, f'Bip01_{s}_Clavicle', turn('y', -np.radians(15 * A) * g)); _, P = fk(c); tg = P['Bip01_Spine2'] + np.stack([g * (.155 + J(9, 20 + g, .0035)), .085 + .06 * r + J(9, 30 + g, .0045), .345 - .05 * r + J(8, 40 + g, .003)], 1) * k
        arm(c, s, tg, [g * .75, -1, -.15], curve(t, [(0, 0), (.08, 0), (.40 if r else .45, 1), (2.5, 1), (3.1, 0), (3.5, 0)]), unit(np.stack([-g * .30 + J(7, 50 + g, .02), 1 + 0 * t, .28 + J(8, 60 + g, .03)], 1)), np.array([-g * .25, -.1, 1.]) * PALM[s]); hand_pose(c, s, 'open', A * .95)
    expression(c, 'scared', A); morph(c, jawOpen=curve(t, [(0, 0), (.3, .22), (.8, 0), (3.5, 0)]), mouthSmile=.2 * (1 - A)); blinks(c, [.12, 1.75, 2.75]); return c

def surprised(rig):
    N = 90; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 100); A = curve(t, [(0, 0), (.08, -.06), (.32, 1.06), (.45, 1), (1.75, .92), (2.45, 0), (3, 0)]); c['pos'][ROOT] += np.stack([0 * t, curve(t, [(0, 0), (.10, -.035), (.32, 0), (.6, -.012), (2.5, 0), (3, 0)]), -.05 * A], 1) * k; root_turn(c, turn('x', np.radians(-4 * A))); plant_feet(c, ref)
    for b, q in (('Bip01_Spine1', -4), ('Bip01_Spine2', -3), ('Bip01_Neck', 2), ('Bip01_Head', 2)): add(c, b, turn('z', np.radians(q * A)))
    for s, g in (('L', 1), ('R', -1)):
        add(c, f'Bip01_{s}_Clavicle', turn('y', -np.radians(11 * A) * g)); _, P = fk(c); tg = P['Bip01_Spine2'] + np.stack([g * (.315 + 0 * t), -.045 + (.02 if s == 'R' else -.03) + .012 * np.sin(3 * t), .265 + .01 * np.sin(2.3 * t)], 1) * k
        arm(c, s, tg, [g * .55, -1, -.35], curve(t, [(0, 0), (.06, 0), (.36, 1), (1.75, 1), (2.4, 0), (3, 0)]), [g * .30, 1, .42], np.array([-g * .55, -.15, 1.]) * PALM[s]); hand_pose(c, s, 'open', np.clip(A, 0, 1))
    B = np.clip(A, 0, 1); expression(c, 'surprised', B); morph(c, mouthSmile=curve(t, [(0, .2), (.3, 0), (1.6, .05), (2.3, .35), (3, .24)])); blinks(c, [1.25, 2.3]); return c

def shocked(rig):
    N = 105; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 40); A = curve(t, [(0, 0), (.08, -.03), (.42, 1), (2.5, 1), (3.15, 0), (3.5, 0)]); c['pos'][ROOT] += np.stack([0 * t, -.03 * A, -.10 * A], 1) * k; root_turn(c, turn('x', np.radians(-3 * A))); st = ease(.10, .45, t) - ease(2.6, 3.0, t); lf = np.exp(-((t - .28) / .09) ** 2) * .05 + np.exp(-((t - 2.8) / .1) ** 2) * .045; plant_feet(c, ref, np.stack([.02 * st, lf, -.20 * st], 1) * k, None)
    for b, q in (('Bip01_Spine1', -3), ('Bip01_Spine2', -3), ('Bip01_Neck', 4), ('Bip01_Head', 3)): add(c, b, turn('z', np.radians(q * A)))
    for s, g in (('L', 1), ('R', -1)):
        add(c, f'Bip01_{s}_Clavicle', turn('y', -np.radians(16 * A) * g)); R, P = fk(c); H = P['Bip01_Head']; up = R['Bip01_Head'].apply([1., 0, 0]); tg = H + up * .085 * k + np.stack([g * (.158 + .002 * np.sin(5 * t)), 0 * t, .015 + 0 * t], 1) * k
        arm(c, s, tg, [g * 1., -.35, .25], curve(t, [(0, 0), (.05, 0), (.48, 1), (2.45, 1), (3.1, 0), (3.5, 0)]), [-g * .42, 1, -.12], np.array([-g * 1., -.35, .1]) * PALM[s]); hand_pose(c, s, 'open', np.clip(A, 0, 1) * .55)
    expression(c, 'shocked', np.clip(A, 0, 1)); blinks(c, [1.9, 2.9]); morph(c, mouthSmile=.2 * (1 - np.clip(A, 0, 1))); return c

def crying(rig):
    N = 180; t = np.arange(N) / FPS; T = t[-1]; k = scale(rig); c, ref = stance(rig, N, 30, .5); A = curve(t, [(0, 0), (.9, 1), (5.0, 1), (5.9, 0), (6, 0)]); sob = np.clip(np.sin(2 * np.pi * 2.6 * t) + .5 * np.sin(2 * np.pi * 4.1 * t + 1), -.6, 1.2) * A * (.55 + .45 * np.sin(2 * np.pi * t / 2.1)); c['pos'][ROOT][:, 1] -= (.03 * A + .004 * sob) * k; plant_feet(c, ref); posture(c, 20, 26, A)
    for b, q in (('Bip01_Spine1', 1.0), ('Bip01_Spine2', 1.4), ('Bip01_Head', 1.2)): add(c, b, turn('z', np.radians(q * sob)))
    for s, g in (('L', 1), ('R', -1)):
        add(c, f'Bip01_{s}_Clavicle', turn('y', -np.radians(8 * A + 2.2 * sob) * g)); R, P = fk(c); H = P['Bip01_Head']; f = R['Bip01_Head'].apply([0, 1., 0]); up = R['Bip01_Head'].apply([1., 0, 0]); f = f * np.sign(f[:, 2:3]); x = np.tile([g * 1., 0, 0], (N, 1)); tg = H + (up * -.030 + f * .158 + x * .052) * k
        arm(c, s, tg, [g * .75, -1, .1], curve(t, [(0, 0), (.1, 0), (.95, 1), (4.9, 1), (5.8, 0), (6, 0)]), up * 1. + x * -.42 + f * -.10, (-f + x * -.15) * PALM[s]); hand_pose(c, s, 'open', A * .45)
    expression(c, 'crying', np.clip(.35 + .65 * A, 0, 1)); morph(c, jawOpen=np.clip(sob, 0, 1) * .14); blinks(c, [.5, 5.6]); return c

def bend(rig):
    N = 105; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 20); A = curve(t, [(0, 0), (.15, .01), (1.15, 1), (1.95, 1), (3.1, 0), (3.5, 0)]); c['pos'][ROOT] += np.stack([0 * t, -.065 * A, -.13 * A], 1) * k; root_turn(c, turn('x', np.radians(46 * A))); plant_feet(c, ref)
    for b, q in (('Bip01_Spine1', 13), ('Bip01_Spine2', 11), ('Bip01_Neck', 2), ('Bip01_Head', -8)): add(c, b, turn('z', np.radians(q * A)))
    for s, g in (('L', 1), ('R', -1)): _, P = fk(c); arm(c, s, P[f'Bip01_{s}_UpperArm'] + np.array([g * .03, -.50, .06]) * k, [g * .5, .1, -1.], ease(.25, 1.1, t) - ease(2.0, 3.0, t), [0, -1, .15], np.array([-g, 0, .1]) * PALM[s])
    expression(c, 'neutral'); blinks(c, [.4, 2.3]); return c

def pick_up(rig):
    a = sample(mocap('m_crouch_in', rig), np.arange(0, 62) * 1.35); b = mocap('m_crouch_out', rig); idle = mocap('m_crouch_idle', rig); base = a['pos'][ROOT][-1]
    def align(x): x['pos'][ROOT] = x['pos'][ROOT] - x['pos'][ROOT][0] * [1, 0, 1] + base * [1, 0, 1]; return x
    c = join(join(a, align(sample(idle, np.arange(48))), 8), align(sample(b, np.arange(10, len(b['t']), 1.3))), 10); n = len(c['t']); t = c['t']; end = ref = mocap('m_idle_neutral_01', rig); w = ease(t[-1] - 1.9, t[-1] - .5, t)[:, None]; c['pos'][ROOT] += (end['pos'][ROOT][0] - c['pos'][ROOT][-1]) * w; k = scale(rig); m = 62 / FPS - .15; R, P = fk(c); f = P['Bip01_R_Foot'] * .4 + P['Bip01_L_Foot'] * .6; i = int(m * FPS) + 12
    grab = np.tile([f[i, 0] - .10 * k, .075 * k, f[i, 2] + .34 * k], (n, 1)); w = ease(m - .35, m + .30, t) - ease(m + .75, m + 1.45, t); add(c, 'Bip01_Spine1', turn('z', np.radians(9 * w))); add(c, 'Bip01_Spine2', turn('z', np.radians(8 * w))); arm(c, 'R', grab, [-.6, .2, -1], w, [.1, -.75, .8], np.array([.55, -.6, -.2]) * PALM['R']); add(c, 'Bip01_Head', turn('z', np.radians(10 * w))); hand_pose(c, 'R', 'fist', (ease(m + .42, m + .62, t) * (1 - ease(t[-1] - 1.0, t[-1] - .3, t))) * .75)
    expression(c, 'neutral'); blinks(c, [1.0, 3.4]); return c

def cross_arms(rig):
    N = 150; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 80, .8); A = curve(t, [(0, 0), (.1, 0), (.95, 1), (4.05, 1), (4.85, 0), (5, 0)])
    for b, q in (('Bip01_Spine1', -2), ('Bip01_Head', 2)): add(c, b, turn('z', np.radians(q * A)))
    out = np.exp(-((t - .5) / .2) ** 2) + np.exp(-((t - 4.45) / .2) ** 2); _, P = fk(c); C = P['Bip01_Spine2']; sh = np.linalg.norm(rig.J['Bip01_L_UpperArm'] - rig.J['Bip01_R_UpperArm']) / 2
    for s, g, dy, dz, fd in (('R', -1, -.030, .185, (.80, .20, -.60)), ('L', 1, -.125, .262, (-.62, .30, -.72))):      # right forearm lies underneath, left on top
        tg = C + np.stack([-g * sh * .50 + 0 * t, dy * k + 0 * t, (dz + .13 * out) * k], 1); arm(c, s, tg, [g * .9, -1, .25], A, fd, np.array([-.25 * g, .10, -1.]) * PALM[s]); hand_pose(c, s, 'open', A * .3)
    expression(c, 'neutral'); morph(c, browDown=.2 * A, mouthPress=.25 * A); blinks(c, [1.4, 3.6]); return c

def confused(rig):
    N = 105; t = np.arange(N) / FPS; k = scale(rig); c, ref = stance(rig, N, 150); A = curve(t, [(0, 0), (.35, .1), (.85, 1), (2.1, .95), (2.9, 0), (3.5, 0)]); H = curve(t, [(0, 0), (.5, 1), (3.0, .8), (3.5, 0)]); plant_feet(c, ref); add(c, 'Bip01_Head', turn('y', np.radians(11 * H))); add(c, 'Bip01_Head', turn('z', np.radians(3 * H)))
    for s, g in (('L', 1), ('R', -1)):
        add(c, f'Bip01_{s}_Clavicle', turn('y', -np.radians(17 * A) * g)); _, P = fk(c); tg = P['Bip01_Spine2'] + np.stack([g * (.36 + 0 * t), -.215 + 0 * t, .235 + 0 * t], 1) * k; arm(c, s, tg, [g * .35, -1, -.7], np.clip(A, 0, 1), [g * .85, .12, .75], np.array([-g * .05, 1., .1]) * PALM[s]); hand_pose(c, s, 'open', np.clip(A, 0, 1) * .7)
    expression(c, 'confused', np.clip(H, 0, 1)); blinks(c, [1.0, 2.6]); return c
