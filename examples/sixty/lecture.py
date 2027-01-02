"""The first lecture, `../lecture`, is where most of this one comes from: the
strings, the throats, the hall and who is in it. Its modules ask for `song`,
`score` and `script` and get those of this folder. Where both folders have a
module of the same name, `module` opens the one over there."""

import importlib.util
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# Compiled functions remember the name of their module, and over there it is another one.
os.environ.setdefault("NUMBA_CACHE_DIR", os.path.join(HERE, "__pycache__", "numba"))
for _p in ("lecture", "eight"):
    _p = os.path.join(HERE, "..", _p)
    if _p not in sys.path:
        sys.path.append(_p)


def module(name):
    full = "lecture_" + name
    if full not in sys.modules:
        spec = importlib.util.spec_from_file_location(full, os.path.join(HERE, "..", "lecture", name + ".py"))
        sys.modules[full] = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(sys.modules[full])
    return sys.modules[full]
