"""From scenes to a film.

    cut.py draw   FOLDER [SCENE ...] [--size=1280x720] [--spp=4] [--denoise=4] [--every=1]
    cut.py finish FOLDER SOUND.wav FILM.mp4 [--crf=18]

`draw` leaves pieces of a few seconds and goes on where it was stopped;
`--every=6` draws only four pictures a second, for a first look. `finish`
writes the titles over them and adds sound, subtitles and chapters.
"""

import os
import struct
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from stage import CLOCK, FPS, script

HERE = os.path.dirname(os.path.abspath(__file__))
FILM = os.path.join(next(p for p in sys.path if os.path.exists(os.path.join(p, "film.py"))), "film.py")
EIGHT = os.environ.get("EIGHT", HERE + "/target/quick/eight")
PIECE = 8 * FPS                                         # frames
CHAPTERS = getattr(script, "CHAPTERS", None) or dict(street="Kastanienweg 8", room="Der Verdacht", wall="Die Wand", spyhole="Der Spion", address="Die Adresse", sneak="Die Beweise",
                ruth="Der Leuchter", dark="Um acht", door="Die Haustür", lights="Die Lichter", surprise="Überraschung", party="Das Fest",
                eighth="Das achte Licht", cards="Billings")
CHAPTERS = CHAPTERS if isinstance(CHAPTERS, list) else [(CHAPTERS[name], a, b) for name, (a, b) in CLOCK.scenes.items()]


def option(name, otherwise):
    return next((a.split("=", 1)[1] for a in sys.argv if a.startswith(f"--{name}=")), otherwise)


def pieces(scenes=None):
    """(scene, first frame, frame after the last)."""
    for name, (t0, t1) in CLOCK.scenes.items():
        a, b = round(t0 * FPS), round(t1 * FPS)
        while a < b:
            e = b if b - a < 1.5 * PIECE else a + PIECE
            if not scenes or name in scenes:
                yield name, a, e
            a = e


def draw(folder, *scenes):
    os.makedirs(folder, exist_ok=True)
    todo = [(f"{folder}/{a:06d}", name, a, b) for name, a, b in pieces(scenes)]
    todo = [x for x in todo if not os.path.exists(x[0] + ".mkv")]

    def describe(x):
        path, name, a, b = x
        r = subprocess.run([sys.executable, FILM, "part", path + ".bin", name, str(a), str(b), option("every", "1")], capture_output=True, text=True)
        assert r.returncode == 0, r.stderr
        return x
    with ThreadPoolExecutor(1) as next_:
        # While one piece is drawn, the next one is described.
        ahead = [next_.submit(describe, x) for x in todo[:1]]
        for i, (path, name, a, b) in enumerate(todo):
            ahead.pop(0).result()
            if i + 1 < len(todo):
                ahead.append(next_.submit(describe, todo[i + 1]))
            subprocess.run([EIGHT, "reel", path + ".bin", path + ".mkv", f"--fps={FPS}", "--size=" + option("size", "1280x720"), "--spp=" + option("spp", "4"),
                            "--denoise=" + option("denoise", "4")], check=True)
            os.remove(path + ".bin")
            os.remove(path + ".maps")
            sys.stdout.flush()


def frames(path, w, h):
    p = subprocess.Popen(["ffmpeg", "-v", "error", "-i", path, "-vf", "scale=in_color_matrix=bt709", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], stdout=subprocess.PIPE)
    while True:
        x = p.stdout.read(w * h * 3)
        if len(x) < w * h * 3:
            break
        yield np.frombuffer(x, np.uint8).reshape(h, w, 3)
    assert p.wait() == 0, path


def subtitles_off(path):
    """An MP4 by ffmpeg always has its first subtitle track switched on. Here
    they are for whoever asks for them."""
    with open(path, "r+b") as f:
        def boxes(a, b):
            while a < b:
                f.seek(a)
                n, kind = struct.unpack(">I4s", f.read(8))
                head = 8
                if n == 1:
                    n, head = struct.unpack(">Q", f.read(8))[0], 16
                yield kind, a + head, a + n
                a += n
        inside = lambda box, kind: [b[1:] for b in boxes(*box) if b[0] == kind]
        for moov in inside((0, os.path.getsize(path)), b"moov"):
            for trak in inside(moov, b"trak"):
                (head, _), = inside(trak, b"tkhd")
                hdlr, _ = inside(inside(trak, b"mdia")[0], b"hdlr")[0]
                f.seek(hdlr + 8)
                if f.read(4) == b"sbtl":
                    f.seek(head + 3)
                    flags = f.read(1)[0]
                    f.seek(head + 3)
                    f.write(bytes([flags & ~1]))


def finish(folder, sound, out):
    import film
    import titles
    for name in getattr(titles, "NEEDS", ()):
        film.SCENES[name]()
    parts = list(pieces())
    missing = [f"{a:06d}" for _, a, _ in parts if not os.path.exists(f"{folder}/{a:06d}.mkv")]
    assert not missing, f"not drawn yet: {' '.join(missing)}"
    size = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "v", "-show_entries", "stream=width,height", "-of", "csv=p=0:s=x", f"{folder}/{parts[0][1]:06d}.mkv"],
                          capture_output=True, text=True, check=True).stdout.strip()
    w, h = map(int, size.split("x"))
    base = out.rsplit(".", 1)[0]
    for lang in ("de", "en"):
        titles.srt(f"{base}.{lang}.srt", lang)
    with open(base + ".chapters", "w", encoding="utf8") as f:
        f.write(f";FFMETADATA1\ntitle={script.TITLE}\n")
        for name, a, b in CHAPTERS:
            f.write(f"[CHAPTER]\nTIMEBASE=1/1000\nSTART={round(a * 1000)}\nEND={round(b * 1000)}\ntitle={name}\n")
    p = subprocess.Popen(
        ["ffmpeg", "-v", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", size, "-r", str(FPS), "-i", "-", "-i", sound, "-i", base + ".de.srt", "-i", base + ".en.srt",
         "-i", base + ".chapters", "-map", "0:v", "-map", "1:a", "-map", "2", "-map", "3", "-map_metadata", "4", "-map_chapters", "4",
         "-vf", "scale=out_color_matrix=bt709", "-c:v", "libx264", "-preset", "slow", "-tune", "animation", "-crf", option("crf", "18"), "-pix_fmt", "yuv420p",
         "-refs", "5",                                  # more would be too much for older phones
         "-colorspace", "bt709", "-color_primaries", "bt709", "-color_trc", "bt709", "-c:a", "aac", "-b:a", "192k", "-c:s", "mov_text",
         "-metadata:s:a:0", "language=deu", "-metadata:s:s:0", "language=deu", "-metadata:s:s:0", "title=Deutsch", "-metadata:s:s:1", "language=eng", "-metadata:s:s:1", "title=English",
         "-disposition:s:0", "0", "-disposition:s:1", "0", "-movflags", "+faststart", "-t", f"{parts[-1][2] / FPS:.3f}", out], stdin=subprocess.PIPE)
    k = 0
    for name, a, b in parts:
        n = 0
        for x in frames(f"{folder}/{a:06d}.mkv", w, h):
            if n < b - a:
                p.stdin.write(titles.over(x, (a + n) / FPS).tobytes())
            n += 1
        assert n == b - a, f"{a:06d}: {n} frames instead of {b - a}"
        k += n
    p.stdin.close()
    assert p.wait() == 0
    os.remove(base + ".chapters")
    subtitles_off(out)
    print(f"{out}: {k} frames, {os.path.getsize(out) / 1e6:.0f} MB")


if __name__ == "__main__":
    what, *a = [a for a in sys.argv[1:] if not a.startswith("--")]
    dict(draw=draw, finish=finish)[what](*a)
