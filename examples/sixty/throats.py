"""Voices for this song, made as in ../lecture/singers.py (see there), only
with other words:

    throats.py record|letters|sing|judge FOLDER [TAKE ...]

The professor is the same man: FOLDER/voice holds the three recordings that
were chosen for the first lecture."""

import sys

import lecture                                          # noqa: F401  puts the first lecture on the path
import singers

if __name__ == "__main__":
    what, *a = sys.argv[1:]
    dict(record=singers.record, letters=singers.letters, sing=singers.sing_all, judge=singers.judge)[what](*a)
