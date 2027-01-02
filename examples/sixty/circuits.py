"""Three places where the number is 60, and why. Everything in this film that
has to do with electronics comes from these lines.

1. The device. Below the threshold the current of a transistor is carried by
   the few electrons that have enough energy, and Boltzmann says how many: a
   tenth for every kT/q ln 10 = 59.5 mV that are missing at the gate.

2. The circuit. A differential pair with a current mirror as its load, and a
   second stage: 30 dB and 30 dB are 60 dB, a thousandfold.

3. The system. With feedback the phase matters. Without the capacitor of
   Mr. Miller there is none to spare where the gain is one: it howls. With it
   60 degrees are left.

        UDD --------+---------------+
                   (I0)            (I7)
               +----+----+          |
        in- ---M1       M2--- in+   |
               |         |    +-CC--+---- out
               +----+    +----+     |
               |    |    |    |     |
               M3 --+-- M4    +-----M6 (second stage)
               |         |          |
        0 -----+---------+----------+
"""

import functools

import numpy as np

K, Q = 1.380649e-23, 1.602176634e-19                    # Boltzmann, and one electron
T = 300.0                                               # kelvin
UT = K * T / Q                                          # V

# ------------------------------------------------------------- the device
N = 1.0                                                 # 1 + CD/Cox: the best there is
DECADE = N * UT * np.log(10)                            # V at the gate for a tenth of the current
UTH, I0 = 0.45, 1.0e-6                                  # V, and A at the threshold


def drain(ugs, n=N):
    """Drain current: exponential below the threshold, a parabola above it,
    and one formula for both (Enz, Krummenacher and Vittoz)."""
    return I0 / np.log(2) ** 2 * np.log1p(np.exp((np.asarray(ugs, float) - UTH) / (2 * n * UT))) ** 2


def pair(u):
    """Two twins share one current: how much more than half of it the one on
    the left gets, from -1 to 1. Once it has all, there is no more to get, and
    that is how the guitar in this film is distorted."""
    return np.tanh(np.asarray(u, float) / (2 * N * UT))


def second(u):
    """One transistor against a current source: it can pull more than the
    source can push, so a wave that is too big comes out lopsided."""
    i = (np.log1p(np.exp(2 * np.asarray(u, float) + 1)) / np.log1p(np.exp(1.0))) ** 2 - 1
    return np.where(i > 0, 1.6 * np.tanh(i / 1.6), i)


# ------------------------------------------------------------ the circuit
GM1, GM6 = 0.2e-3, 2.0e-3                               # A/V
R1, R2 = 158e3, 15.8e3                                  # ohm: two output resistances side by side, each time
C1, CL = 0.20e-12, 5.0e-12                              # F: at the output of the first stage and of the second
MIRROR = 2 * np.pi * 300e6                              # rad/s: the mirror takes its time, too
A1, A2 = GM1 * R1, GM6 * R2


def db(x):
    return 20 * np.log10(np.abs(x))


def gain(f, cc):
    """Complex gain of both stages at the frequency `f`, with `cc` across the
    second one."""
    s = 2j * np.pi * np.asarray(f, float)
    y1, y2 = 1 / R1 + s * (C1 + cc), 1 / R2 + s * (CL + cc)
    # Kirchhoff at both outputs: [y1 -s cc; gm6 - s cc  y2] (v1 v2) = (-gm1 0)
    return GM1 * (GM6 - s * cc) / (y1 * y2 + s * cc * (GM6 - s * cc)) / (1 + s / MIRROR)


FREQ = np.logspace(2, 10, 1601)


@functools.lru_cache(4096)
def crossing(cc):
    """(frequency where the gain is one, degrees that are left until 180)."""
    g = gain(FREQ, cc)
    i = int(np.flatnonzero(np.abs(g) >= 1)[-1])
    k = np.log(np.abs(g[i])) / np.log(np.abs(g[i]) / np.abs(g[i + 1]))
    f = FREQ[i] * (FREQ[i + 1] / FREQ[i]) ** k
    phase = np.degrees(np.unwrap(np.angle(gain(np.r_[FREQ[:i + 1], f], cc))))[-1]
    return float(f), float(180 + phase)


def poles(cc):
    """The poles of both stages and the zero, in hertz. Poles are to the left."""
    a = C1 * CL + cc * (C1 + CL)
    b = (C1 + cc) / R2 + (CL + cc) / R1 + cc * GM6
    p = np.roots([a, b, 1 / (R1 * R2)]) / (2 * np.pi)
    return sorted(np.abs(p.real)), GM6 / cc / (2 * np.pi) if cc > 0 else np.inf


def _enough(goal=60.0):
    """The capacitor that leaves 60 degrees."""
    a, b = 0.1e-12, 20e-12
    for _ in range(60):
        m = (a * b) ** 0.5
        a, b = (m, b) if crossing(m)[1] < goal else (a, m)
    return b


CC = _enough()


@functools.lru_cache(4096)
def step(cc, seconds=120e-9, n=6000):
    """What comes out of the follower when the input jumps by a hundredth:
    (time, voltage), with stages that can only deliver so much current."""
    t = np.linspace(0, seconds, n)
    return t, follow(np.full(n, 0.01), t[1], cc)


def follow(x, dt, cc, scale=1.0, noise=0.0):
    """The amplifier as a follower, its output tied to its inverting input,
    solved in the time domain. `cc` may be an array over time."""
    x = np.asarray(x, float)
    return _follow(x, dt / scale, np.broadcast_to(np.asarray(cc, float), x.shape).copy(), GM1, GM6, 1 / R1, 1 / R2, C1, CL, MIRROR, noise)


try:
    import numba
    fast = numba.njit(cache=True)
except ImportError:
    def fast(f):
        return f


@fast
def _follow(x, dt, cc, gm1, gm6, g1, g2, c1, cl, mirror, noise):
    """Trapezoidal rule, which takes no energy out of an oscillation: whether
    it howls or not must not depend on the arithmetic. Currents that saturate
    are improved twice."""
    y = np.empty(len(x))
    i1 = v1 = v2 = j0 = k0 = 0.0
    most1, most6 = gm1 * 0.05, gm6 * 0.30               # where the stages give up
    a = 1 - np.exp(-mirror * dt)
    seed = 1
    for i in range(len(x)):
        seed = (seed * 16807) % 2147483647
        e = x[i] + noise * (seed / 1073741824.0 - 1.0)
        # (c1 + c) v1' - c v2' = -i1 - g1 v1,   (cl + c) v2' - c v1' = -k - g2 v2
        c = cc[i]
        a11, a12, a22 = (c1 + c) / dt + g1 / 2, -c / dt, (cl + c) / dt + g2 / 2
        det = a11 * a22 - a12 * a12
        b1 = ((c1 + c) * v1 - c * v2) / dt - (g1 * v1 + i1) / 2
        b2 = ((cl + c) * v2 - c * v1) / dt - (g2 * v2 + k0) / 2
        u1, u2 = v1, v2
        for _ in range(3):
            j = most1 * np.tanh(gm1 * (e - u2) / most1)
            k = most6 * np.tanh(gm6 * u1 / most6)
            i2 = i1 + a * ((j0 + j) / 2 - i1)
            r1, r2 = b1 - i2 / 2, b2 - k / 2
            u1, u2 = (r1 * a22 - a12 * r2) / det, (a11 * r2 - a12 * r1) / det
        i1, v1, v2, j0, k0 = i2, u1, u2, j, k
        y[i] = v2
    return y


if __name__ == "__main__":
    print(f"kT/q = {UT * 1e3:.2f} mV, times ln 10 = {DECADE * 1e3:.1f} mV per decade at {T:.0f} K")
    for k in range(4):
        print(f"   {-60 * k:5d} mV: {drain(UTH - 0.15 - 0.060 * k) / drain(UTH - 0.15):.4f} of the current")
    print(f"A1 = {A1:.1f} = {db(A1):.1f} dB, A2 = {A2:.1f} = {db(A2):.1f} dB, both {A1 * A2:.0f} = {db(A1 * A2):.1f} dB")
    for cc in (0.0, 0.1e-12, 0.3e-12, 0.6e-12, CC, 2.5e-12):
        (p1, p2), z = poles(cc)
        f, left = crossing(cc)
        t, y = step(cc)
        e = y[len(y) * 3 // 4:]
        print(f"CC = {cc * 1e12:4.2f} pF: poles {p1 / 1e6:7.3f} and {p2 / 1e6:6.1f} MHz, zero {z / 1e6:6.0f} MHz, gain one at {f / 1e6:5.1f} MHz, {left:5.1f} degrees left, "
              f"overshoot {(y.max() / y[-1] - 1) * 100 if left > 20 else float('nan'):5.1f} %, still moves by {np.ptp(e) * 1e3:7.3f} mV")
    print(f"Miller: {CC * 1e12:.2f} pF look like {CC * (1 + A2) * 1e12:.0f} pF; p2/GBW = {poles(CC)[0][1] / crossing(CC)[0]:.2f}, CC/CL = {CC / CL:.2f}")
