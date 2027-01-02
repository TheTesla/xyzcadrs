"""From scenes to a film, with the tools of ../eight (see there):

    cut.py draw   FOLDER [--size=1280x720] [--spp=4] [--denoise=4] [--every=1]
    cut.py finish FOLDER SOUND.wav FILM.mp4 [--crf=18]
"""

import importlib.util
import os
import sys

EIGHT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "eight")
sys.path.append(EIGHT)
spec = importlib.util.spec_from_file_location("eight_cut", os.path.join(EIGHT, "cut.py"))
cut = importlib.util.module_from_spec(spec)
spec.loader.exec_module(cut)

if __name__ == "__main__":
    what, *a = [a for a in sys.argv[1:] if not a.startswith("--")]
    dict(draw=cut.draw, finish=cut.finish)[what](*a)
