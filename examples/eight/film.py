"""The director: who stands where, what they do, and what the camera sees.

    film.py list                          the shots and their times
    film.py photos                        the photographs on Broemmel's board
    film.py stills OUT SCENE [SHOT ...]   one picture of every shot
    film.py part OUT SCENE FIRST LAST     film frames for the renderer
"""

import os
import subprocess
import sys

from PIL import Image

import act1
import act2
import act3
from photos import photos_
from play import *

SCENES = dict(street=act1.street_, room=act1.room_, wall=act1.wall_, spyhole=act1.spyhole_, address=act1.address_,
              sneak=act2.sneak_, ruth=act2.ruth_, dark=act2.dark_,
              door=act3.door_, lights=act3.lights_, surprise=act3.surprise_, party=act3.party_, eighth=act3.eighth_, cards=act3.cards_)


# ------------------------------------------------------------------- main
def write(scene, path, pictures):
    n = 0
    with open(path, "wb") as f:
        for shot, k, pose, t, hold in pictures:
            scene.draw(shot, pose, t).write(f, hold)
            n += 1
    STUFF.save(path.replace(".bin", ".maps"))
    return n


def main(what, *a):
    if what == "list":
        for name, make in SCENES.items():
            s = make()
            print(f"{name}: {s.start:.1f} .. {s.end:.1f}")
            shots = sorted(s.shots, key=lambda q: q["t"])
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                print(f"   {q['name']:12} {q['t']:7.2f}  {r['t'] - q['t']:5.2f} s  {q['place']}")
    elif what == "stills":
        out, name, *rest = a
        s = SCENES[name]()
        shots = sorted(s.shots, key=lambda q: q["t"])
        rows, info = [], []
        if rest and ":" in rest[0]:
            # first:last:step in seconds
            t0, t1, d = map(float, rest[0].split(":"))
            t = t0
            while t < t1:
                shot = ([q for q in shots if q["t"] <= t + 1e-6] or shots[:1])[-1]
                rows.append((shot, 0, snap(t), t, 1))
                info.append(f"{shot['name']} {t:.2f}")
                t += d
        else:
            for q, r in zip(shots, shots[1:] + [dict(t=s.end)]):
                if not rest or q["name"] in rest:
                    t = (q["t"] + r["t"]) / 2
                    rows.append((q, 0, snap(t), t, 1))
                    info.append(f"{q['name']} {t:.2f}")
        write(s, out, rows)
        open(out.replace(".bin", ".txt"), "w").write("\n".join(info))
        print(len(rows), "pictures")
    elif what == "photos":
        s = photos_()
        os.makedirs(f"{WORK}/photos", exist_ok=True)
        out = f"{WORK}/photos/all"
        write(s, out + ".bin", [(q, 0, q["t"] + 0.5, q["t"] + 0.5, 1) for q in s.shots[:5]])
        here = os.path.dirname(os.path.abspath(__file__))
        subprocess.run([os.environ.get("EIGHT", here + "/target/quick/eight"), "still", out + ".bin", out + ".png", "--size=400x400", "--spp=24"], check=True)
        for i in range(5):
            os.replace(out + (f"-{i}" if i else "") + ".png", f"{WORK}/photos/{i}.png")
    elif what == "part":
        out, name, first, last = a[:4]
        s = SCENES[name]()
        print(write(s, out, s.pictures(int(first), int(last), int(a[4]) if len(a) > 4 else 1)), "pictures")


if __name__ == "__main__":
    main(*sys.argv[1:])
