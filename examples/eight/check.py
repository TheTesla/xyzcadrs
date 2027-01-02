"""Looks at every pose of the film: do knees bend forwards, do feet stand
still while they carry somebody, do hands reach what they hold, does nobody
jump, is nobody inside somebody else, and does nobody stand in the way of
the camera?

    check.py [SCENE ...]
"""

import sys

import numpy as np

import film
from kit import Picture, turn
from stage import CLOCK, Actor, E, S


def seen(shot, actor, t):
    return actor.visible(t) and (shot["only"] is None or actor.name in shot["only"]) and actor.name not in shot["without"] and \
        (actor.place is None or shot["place"] in actor.place)


def bones(actor, t):
    """Joints of a puppet, and where its hands wanted to be."""
    p = actor.pose(t)
    q = actor.puppet.build(Picture(), p)
    return dict(root=np.array(p.at), yaw=p.yaw, head=q.head.t.copy(), size=np.array(q.body.head), waist=q.waist.t.copy(), neck=q.neck.t.copy(),
                hands=[arm[3].copy() for arm in q.arms], elbows=[arm[2].copy() for arm in q.arms], wish=[None if h is None else q.root.at(*h) for h in (p.left, p.right)],
                shoulders=[arm[1].copy() for arm in q.arms], tips=[arm[4].at(0, 0.085 * q.body.hand, 0) for arm in q.arms],
                hips=[leg[1].copy() for leg in q.legs], knees=[leg[2].copy() for leg in q.legs], feet=[leg[3].copy() for leg in q.legs],
                ankle=q.body.foot, thick=q.body.thick, turned=q.head.r.copy())


def gap(p, q, a, b):
    """Distance between the lines p..q and a..b."""
    u, v, w = q - p, b - a, p - a
    s = np.linspace(0, 1, 41)[:, None]
    x = w + s * u
    k = np.clip(x @ v / max(v @ v, 1e-9), 0, 1)[:, None]
    return np.linalg.norm(x - k * v, axis=1).min()


def inside(b, p):
    """How deep a point is in the head."""
    q = b["turned"].T @ (p - b["head"])
    u = q / b["size"]
    n = np.linalg.norm(u)
    return float(n * (1 - n) / max(np.linalg.norm(u / b["size"]), 1e-9))


def buried(b, i):
    """The same for the middle of a sleeve, and for the fingers."""
    a, e, c = b["shoulders"][i], b["elbows"][i], b["hands"][i]
    arm = [a + (e - a) * u for u in np.linspace(0.3, 1, 8)] + [e + (c - e) * u for u in np.linspace(0.1, 1, 10)]
    return max(inside(b, p) for p in arm), max(inside(b, c + (b["tips"][i] - c) * u) for u in (0.5, 1.0))


def in_the_way(b, p, q):
    """How near a puppet comes to the line p..q; below zero it is hit."""
    trunk = 0.15 * b["thick"]
    return min([gap(p, q, b["head"], b["head"]) - float(b["size"].mean()),
                gap(p, q, b["waist"], b["neck"]) - trunk] +
               [gap(p, q, b["elbows"][i], b["hands"][i]) - 0.05 for i in (0, 1)] +
               [gap(p, q, b["hips"][i], b["knees"][i]) - 0.08 for i in (0, 1)])


def camera(scene, shot, now, t, say):
    """Nobody is to stand in front of the lens, or between it and whoever speaks."""
    if shot["camera"].fish:
        return
    eye = np.array(shot["camera"].eye.at(t), float)
    for n, b in now.items():
        d = in_the_way(b, eye, eye)
        if d < 0.10:
            say(n, "in front of the lens", t, 0.10 - d, shot)
    for line in CLOCK.lines:
        who = line.get("who")
        if who not in now or not S(line["id"]) <= t <= E(line["id"]):
            continue
        for n, b in now.items():
            if n != who:
                d = in_the_way(b, eye, now[who]["head"])
                if d < -0.03:
                    say(n, f"hides {who}, who speaks", t, -d, shot)


def look(name, scene, say):
    shots = sorted(scene.shots, key=lambda q: q["t"])
    actors = [a for a in scene.actors if isinstance(a, Actor)]
    before = {}
    for k in range(round(scene.start * 12), round(scene.end * 12)):
        t = k / 12
        shot = [q for q in shots if q["t"] <= t + 1e-6][-1]
        now = {}
        for a in actors:
            if not seen(shot, a, t):
                continue
            b = now[a.name] = bones(a, t)
            front = turn(b["yaw"]) @ np.array([0, 0, 1.0])
            side = ("left", "right")
            for i in (0, 1):
                bow = (b["knees"][i] - (b["hips"][i] + b["feet"][i]) / 2) @ front
                if bow < -0.02:
                    say(a.name, f"{side[i]} knee bends backwards", t, -bow, shot)
                if b["wish"][i] is not None:
                    miss = np.linalg.norm(b["wish"][i] - b["hands"][i])
                    if miss > 0.045:
                        say(a.name, f"{side[i]} hand does not reach", t, miss, shot)
                low = min(b["hips"][i][1] - 0.05, b["knees"][i][1], b["hands"][i][1]) - b["root"][1]
                if low < 0:
                    say(a.name, f"{side[i]} side in the floor", t, -low, shot)
                # A hand in the head?
                d = b["turned"].T @ (b["hands"][i] - b["head"]) / (b["size"] + 0.012)
                if np.linalg.norm(d) < 0.92:
                    say(a.name, f"{side[i]} hand in the head", t, 1 - np.linalg.norm(d), shot)
                arm, tips = buried(b, i)
                if arm > -0.008:
                    say(a.name, f"{side[i]} arm through the head", t, arm, shot)
                if tips > 0.004:
                    say(a.name, f"{side[i]} fingers in the head", t, tips, shot)
                # Or in the chest?
                v = b["neck"] - b["waist"]
                u = np.clip((b["hands"][i] - b["waist"]) @ v / (v @ v), 0, 0.9)
                d = np.linalg.norm(b["hands"][i] - b["waist"] - u * v)
                if d < 0.09 * b["thick"]:
                    say(a.name, f"{side[i]} hand in the chest", t, 0.09 * b["thick"] - d, shot)
            old = before.get(a.name)
            if old and old[1] is shot:
                o = old[0]
                for i in (0, 1):
                    move = np.linalg.norm(b["hands"][i] - o["hands"][i])
                    if move > 0.42:
                        say(a.name, f"{side[i]} hand very fast", t, move, shot)
                    f, g = b["feet"][i], o["feet"][i]
                    if f[1] - b["ankle"] < 0.006 and g[1] - b["ankle"] < 0.006:
                        slip = np.hypot(f[0] - g[0], f[2] - g[2])
                        if slip > 0.012:
                            say(a.name, f"{side[i]} foot slides", t, slip, shot)
                move = np.linalg.norm(b["head"] - o["head"])
                if move > 0.15:
                    say(a.name, "head very fast", t, move, shot)
                angle = np.degrees(np.arccos(np.clip((np.trace(b["turned"].T @ o["turned"]) - 1) / 2, -1, 1)))
                if angle > 48:
                    say(a.name, "head spins", t, angle, shot)
            if not a.tracks.get("left_foot") and min(f[1] - b["ankle"] for f in b["feet"]) > b["root"][1] + 0.05:
                say(a.name, "floats", t, min(f[1] - b["ankle"] for f in b["feet"]), shot)
        camera(scene, shot, now, t, say)
        names = list(now)
        for i, m in enumerate(names):
            for n in names[i + 1:]:
                d = np.linalg.norm((now[m]["neck"] - now[n]["neck"])[[0, 2]])
                if d < 0.24 and abs(now[m]["neck"][1] - now[n]["neck"][1]) < 0.5:
                    say(m, f"inside {n}", t, 0.24 - d, shot)
        before = {n: (b, shot) for n, b in now.items()}


def main(*names):
    bad = 0
    for name, make in film.SCENES.items():
        if names and name not in names:
            continue
        rows = {}

        def say(who, what, t, much, shot):
            r = rows.setdefault((who, what, shot["name"]), [t, t, 0, 0.0, 0.0])
            r[1], r[2] = t, r[2] + 1
            if much > r[3]:
                r[3], r[4] = much, t
        look(name, make(), say)
        for (who, what, shot), (a, b, n, much, at) in rows.items():
            print(f"{name:9}{shot:12}{who:10}{what:28}{a:7.2f} .. {b:7.2f}  {n:3} poses, most {much:.3f} at {at:.2f}", flush=True)
        bad += len(rows)
    print("nothing wrong" if not bad else f"{bad} findings")
    return bad


if __name__ == "__main__":
    sys.exit(1 if main(*sys.argv[1:]) else 0)
