"""The transistor of Messrs Ebers and Moll, in a common emitter stage.

Everything in this film that has to do with the transistor comes from these
few lines: the curves on the blackboard, the needle on the amplifier, and the
distortion of the guitar, which is nothing else than the base-collector
voltage changing its sign some hundred times a second.

    U0 ---[ RC ]---+--- UCE
                   |
    u ---[ RB ]---| >   npn
                   |
    0 -------------+
"""

import numpy as np

UT = 0.02585                                            # V, at room temperature
IS = 1.0e-14                                            # A
B, BR = 100.0, 4.0                                      # current gain forward, and the wrong way round
UA = 90.0                                               # V, Early
U0, RC, RB = 5.0, 1.0e3, 30.0e3                         # V, ohm, ohm


def currents(ube, ubc):
    """(collector, base) current for the voltages over both diodes."""
    f, r = np.exp(np.minimum(ube, 1.2) / UT), np.exp(np.minimum(ubc, 1.2) / UT)
    early = 1 - np.minimum(ubc, 0) / UA
    return IS * ((f - r) * early - (r - 1) / BR), IS * ((f - 1) / B + (r - 1) / BR)


def collector(uce, ib):
    """One curve of the output characteristics: the collector current over
    the voltage, for a base current; and the voltage of the base."""
    y = (ib / IS + 1 / B + 1 / BR) / (1 / B + np.exp(-uce / UT) / BR)
    ube = UT * np.log(y)
    return currents(ube, ube - uce)[0], ube


def solve(f, a, b, n=60):
    """Where the falling function `f` is zero."""
    a, b = np.broadcast_arrays(np.asarray(a, float), b)
    a, b = a.copy(), b.copy()
    for _ in range(n):
        m = (a + b) / 2
        up = f(m) > 0
        a, b = np.where(up, m, a), np.where(up, b, m)
    return (a + b) / 2


def loaded(ib):
    """The transistor at its resistor: (UCE, IC, UBE, UBC) for a base current."""
    ib = np.asarray(ib, float)
    uce = solve(lambda u: (U0 - u) / RC - collector(u, ib)[0], np.zeros_like(ib), U0)
    ic, ube = collector(uce, ib)
    return uce, ic, ube, ube - uce


def stage(u):
    """(UCE, UBE, UBC) for a voltage in front of the base resistor."""
    u = np.asarray(u, float)

    def out(ube):
        return solve(lambda v: (U0 - v) / RC - currents(ube, ube - v)[0], np.zeros_like(ube), U0, 46)
    ube = solve(lambda v: (u - v) / RB - currents(v, v - out(v))[1], np.full_like(u, -12.0), 1.1, 46)
    uce = out(ube)
    return uce, ube, ube - uce


BIAS = 1.48                                             # V, puts UCE in the middle
_u = np.linspace(-9, 9, 6001)
TABLE = stage(_u)


def amplify(x, gain=1.0, bias=BIAS):
    """A signal through the stage: (UCE, UBC). Linear as long as it is small."""
    u = np.clip(x * gain + bias, _u[0], _u[-1])
    return np.interp(u, _u, TABLE[0]), np.interp(u, _u, TABLE[2])


if __name__ == "__main__":
    print("IB/uA    UCE     IC/mA    UBE     UBC")
    for i in (0, 5, 10, 20, 30, 40, 43, 45, 50, 60, 100, 200):
        uce, ic, ube, ubc = loaded(i * 1e-6)
        print(f"{i:5d} {uce:7.3f} {ic * 1e3:8.3f} {ube:7.3f} {ubc:+8.3f}  {'aktiv normal' if ubc < 0 else 'SÄTTIGUNG'}")
    for u in (-1, 0.5, 1.0, BIAS, 2.0, 2.5, 4, 8):
        uce, ube, ubc = (float(v) for v in stage(u))
        print(f"u {u:5.2f} V: UCE {uce:.3f}  UBE {ube:.3f}  UBC {ubc:+.3f}")
    d = 1e-3
    print(f"gain at rest {(float(stage(BIAS + d)[0]) - float(stage(BIAS - d)[0])) / (2 * d):.2f}, saturated {(float(stage(4 + d)[0]) - float(stage(4 - d)[0])) / (2 * d):.4f}")
