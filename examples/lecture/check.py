"""Looks at every pose of the film, with the rules of ../eight/check.py: knees
bend forwards, feet stand still, hands arrive, also those on the guitar.

    check.py                     all of it, on all cores
    check.py FROM TO             seconds of the film
"""

import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path[0] = HERE
sys.path.append(os.path.join(HERE, "..", "eight"))

import importlib.util

import numpy as np

import film
import song
from kit import Picture

spec = importlib.util.spec_from_file_location("eight_check", os.path.join(HERE, "..", "eight", "check.py"))
check = importlib.util.module_from_spec(spec)
spec.loader.exec_module(check)


def bones(actor, t):
    """The joints alone: nobody has to get dressed for that."""
    p, q = actor.pose(t), actor.puppet
    q.dress = q.face = lambda: None
    q.build(Picture(), p)
    b = dict(root=np.array(p.at), yaw=p.yaw, head=q.head.t.copy(), size=np.array(q.body.head), waist=q.waist.t.copy(), neck=q.neck.t.copy(),
             hands=[arm[3].copy() for arm in q.arms], elbows=[arm[2].copy() for arm in q.arms], wish=[None if h is None else q.root.at(*h) for h in (q.pose.left, q.pose.right)],
             shoulders=[arm[1].copy() for arm in q.arms], tips=[arm[4].at(0, 0.085 * q.body.hand, 0) for arm in q.arms],
             hips=[leg[1].copy() for leg in q.legs], knees=[leg[2].copy() for leg in q.legs], feet=[leg[3].copy() for leg in q.legs],
             ankle=q.body.foot, thick=q.body.thick, turned=q.head.r.copy())
    return b


check.bones = bones


def part(a, b):
    s = film.hall_()
    s.start, s.end = a, b
    rows = {}

    def say(who, what, t, much, shot):
        r = rows.setdefault((shot["name"], who, what), [t, t, 0, 0.0, 0.0])
        r[1], r[2] = t, r[2] + 1
        if much > r[3]:
            r[3], r[4] = much, t
    check.look("hall", s, say)
    for (shot, who, what), (t0, t1, n, much, at) in rows.items():
        print(f"{shot:12}{who:10}{what:28}{t0:7.2f} .. {t1:7.2f}  {n:3} poses, most {much:.3f} at {at:.2f}", flush=True)


def main(*a):
    if a:
        return part(*map(float, a))
    n = os.cpu_count() or 4
    cuts = np.round(np.linspace(0, song.LENGTH, 2 * n + 1) * 12) / 12
    jobs = [subprocess.Popen([sys.executable, __file__, str(x), str(y)], stdout=subprocess.PIPE, text=True, env={**os.environ, "OPENBLAS_NUM_THREADS": "1"}) for x, y in zip(cuts, cuts[1:])]
    rows = [r for j in jobs for r in j.communicate()[0].splitlines()]
    print("\n".join(rows + [f"{len(rows)} findings"]))
    return any(j.returncode for j in jobs)


if __name__ == "__main__":
    sys.exit(main(*sys.argv[1:]))
