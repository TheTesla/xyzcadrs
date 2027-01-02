"""Professor and class, who cannot sing. None of them exists: Qwen3-TTS invents
a voice from a description and speaks the words. Singing is made from that
afterwards: a recognizer finds every letter in the recording, each vowel is
moved to its note and held as long as the note, the consonants stay as they
are, and the vocoder WORLD puts the melody in the place of the speech melody.

    singers.py cast FOLDER              voices from descriptions (QWEN)
    singers.py record FOLDER            every line, several times (QWEN)
    singers.py letters FOLDER           where the letters are (CTC)
    singers.py sing FOLDER              every take on its melody
    singers.py judge FOLDER             which of them can be understood (CTC)
"""

import os
import sys
from glob import glob

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.append(os.path.join(HERE, "..", "eight"))

import numpy as np
from scipy.io import wavfile

import song
import voices

GERMAN = voices.GERMAN
PROF = "A fifty-five-year-old German man with a warm, powerful, slightly raspy baritone voice, a charismatic, humorous university professor." + GERMAN
LOUD = " Chanting and singing loudly with a crowd of friends, every vowel stretched long, happy, every syllable clear, like the chorus of a rock anthem."
HOOK = "Zwischen aktiv normal und Sättigung kehrt sich die Basis-Kollektor-Spannung um!"
MORNING = "Guten Morgen, meine Damen und Herren! Heute geht es um den Transistor, und ich verspreche Ihnen: Danach vergessen Sie ihn nie wieder."
TRICK = ("Ein kleiner Strom macht einen großen Strom, und das ist schon der ganze Trick! Dreh ihn auf und dreh ihn zu, "
         "und gleich versteht ihn jeder hier, auch du!")
CAST = {
    "prof_talk": (MORNING, PROF + " Lively, clear, passionate, like a great lecturer."),
    "prof_rap": (TRICK, PROF + " Speaking rhythmically on the beat, like a cool, energetic rap in a rock song, every word clear."),
    "prof_sing": (HOOK, PROF + " Chanting and singing loudly on stage, every vowel stretched long, high pitch, happy, every syllable clear, like the chorus of a rock anthem."),
}
CLASS = {"f1": "A lively twenty-two-year-old German woman with a bright, clear voice.", "f2": "A twenty-year-old German woman with a warm, full voice.",
         "f3": "A cheeky nineteen-year-old German woman with a slightly husky voice.", "m1": "A twenty-two-year-old German man with a friendly tenor voice.",
         "m2": "A twenty-four-year-old German man with a deep, relaxed voice.", "m3": "A shy nineteen-year-old German man with a thin, high voice."}
# How voices that are invented anew for every line say it: shouts of many, one
# who asks, a choir, and the professor when he whispers.
ANEW = {"crowd": (2, " Shouting loudly and happily together with a crowd in a stadium, every syllable clear."),
        "student": (2, " Asking a curious, slightly cheeky question across a lecture hall, clear, loud enough."),
        "choir": (3, LOUD), "hush": (6, " Whispering very quietly and mysteriously, without any voice, only breath, every word clear.")}
MOODS = {"no": " Shouting in disbelief, loud, outraged, funny.", "oh": " Amazed, disappointed and impressed at once, a long drawn out sound.", **getattr(song, "MOODS", {})}


def cast(folder):
    torch, m = voices.model("VoiceDesign")
    torch.manual_seed(11)
    os.makedirs(f"{folder}/cast", exist_ok=True)
    jobs = [(f"{folder}/cast/{n}_{k:02d}.wav", text, how) for n, (text, how) in CAST.items() for k in range(10)]
    jobs += [(f"{folder}/cast/{n}_{k:02d}.wav", HOOK, who + GERMAN + LOUD) for n, who in CLASS.items() for k in range(4)]
    design(m, jobs)


def design(m, jobs):
    voices.batches(jobs, lambda p, n: m.generate_voice_design(text=[j[1] for j in p], language=["German"] * len(p), instruct=[j[2] for j in p], max_new_tokens=n), 3600)


def record(folder, *what):
    """The professor keeps the voice of the three recordings in FOLDER/voice,
    the class is invented anew for every shout: nobody knows all its names."""
    os.makedirs(f"{folder}/takes", exist_ok=True)
    jobs = []
    for i, (how, text) in song.TAKES.items():
        if how in ("sing", "rap", "talk") and (not what or i in what):
            n = {"sing": 7, "rap": 4, "talk": 4}[how]
            jobs += [(f"{folder}/takes/{i}_{how}{k}.wav", text, how) for k in range(n)]
            jobs += [(f"{folder}/takes/{i}_talk{k}.wav", text, "talk") for k in range(n) if how == "rap"]
    if any(not os.path.exists(j[0]) for j in jobs):
        torch, m = voices.model("Base")
        torch.manual_seed(5)
        made = {}
        for how in ("sing", "rap", "talk"):
            x, sr = voices.load(f"{folder}/voice/{how}.wav")
            made[how] = m.create_voice_clone_prompt(ref_audio=(voices.trimmed(x, sr).astype(np.float32), sr), ref_text=CAST["prof_" + how][0])[0]

        def work(part, most):
            prompts = [made[j[2]] for j in part]
            m.before = [len(p.ref_code) for p in prompts]
            return m.generate_voice_clone(text=[j[1] for j in part], language=["German"] * len(part), voice_clone_prompt=prompts, max_new_tokens=most)
        voices.batches(jobs, work)
        del m
    jobs = []
    for i, (how, text) in song.TAKES.items():
        if how in ANEW and (not what or i in what):
            takes, mood = ANEW[how]
            jobs += [(f"{folder}/takes/{i}_{n}{k}.wav", text, who + GERMAN * (how != "hush") + MOODS.get(i, mood))
                     for n, who in ({"hush": PROF} if how == "hush" else CLASS).items() for k in range(takes)]
    if any(not os.path.exists(j[0]) for j in jobs):
        torch, m = voices.model("VoiceDesign")
        torch.manual_seed(5)
        design(m, jobs)


# ---------------------------------------------------------------- letters
LETTERS = {c: i + 1 for i, c in enumerate("abcdefghijklmnopqrstuvwxyz")}
LETTERS.update({"ß": 27, "ä": 28, "ö": 29, "ü": 30, "|": 0})
BLANK, VOWELS, STEP = 32, "aeiouäöüy", 0.005


def take_of(path):
    """What is spoken in a recording: its name ends with who and how often."""
    return os.path.basename(path).rsplit("_", 1)[0]


def letters(folder, part=0, parts=1):
    """How likely every letter is, 200 times a second, next to each take. The
    recognizer (wav2vec2 with letters for German, MIT) looks every 20 ms; four
    copies of the sound, each a little later, make it 5."""
    import logging
    import warnings
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    import torch
    import torchaudio
    from transformers import Wav2Vec2ForCTC
    torch.set_num_threads(int(os.environ.get("THREADS", 4)))
    m = Wav2Vec2ForCTC.from_pretrained(os.environ["CTC"]).eval()
    n = 0
    with torch.inference_mode():
        for p in sorted(glob(f"{folder}/takes/*.wav"))[int(part)::int(parts)]:
            q = p[:-4] + ".npy"
            if os.path.exists(q) or song.TAKES[take_of(p)][0] in ("talk", "student", "hush"):
                continue
            x, sr = voices.load(p)
            x = torchaudio.functional.resample(torch.tensor(x, dtype=torch.float32), sr, 16000)
            x = torch.cat([torch.zeros(1600), x, torch.zeros(1600)])
            k = (len(x) - 640) // 320 + 1
            b = torch.stack([x[i * 80:i * 80 + 400 + 320 * (k - 1)] for i in range(4)])
            b = (b - b.mean(1, keepdim=True)) / (b.std(1, keepdim=True) + 1e-7)
            e = m(b).logits.log_softmax(-1)
            e = e.permute(1, 0, 2).reshape(-1, e.shape[-1])
            np.save(q, e.numpy().astype(np.float32))        # row i: what is heard at i * 5 ms - 87.5 ms
            n += 1
    print(f"{n} takes read")


def path(lp, tok):
    """The most likely way through the letters of a text (Viterbi, CTC)."""
    n, m = len(lp), 2 * len(tok) + 1
    d = np.full(m, -np.inf)
    d[0], d[1] = lp[0, BLANK], lp[0, tok[0]]
    back = np.zeros((n, m), np.int8)
    emit = np.full(m, BLANK)
    emit[1::2] = tok
    skip = np.zeros(m, bool)
    skip[3::2] = np.array(tok[1:]) != np.array(tok[:-1])
    for i in range(1, n):
        ways = np.stack([d, np.r_[-np.inf, d[:-1]], np.where(skip, np.r_[-np.inf, -np.inf, d[:-2]], -np.inf)])
        back[i] = ways.argmax(0)
        d = ways.max(0) + lp[i, emit]
    s = m - 1 if d[m - 1] > d[m - 2] else m - 2
    score, out = d[s] / n, np.zeros(n, int)
    for i in range(n - 1, -1, -1):
        out[i] = s
        s -= int(back[i, s])
    return out, score


def change(x, sr):
    """How quickly the sound changes, and how loud it is, every 5 ms."""
    hop, size = round(STEP * sr), round(0.020 * sr)
    y = np.pad(x, (size // 2, size))
    n = len(x) // hop
    f = np.abs(np.fft.rfft(np.stack([y[i * hop:i * hop + size] for i in range(n)]) * np.hanning(size), 1024, axis=1)) ** 2
    mel = 2595 * np.log10(1 + np.fft.rfftfreq(1024, 1 / sr) / 700)
    e = np.linspace(mel[2], mel[-1], 34)
    bank = np.stack([np.clip(np.minimum((mel - a) / (b - a), (c - mel) / (c - b)), 0, None) for a, b, c in zip(e, e[1:], e[2:])], 1)
    m = np.log10(f @ bank + 1e-6)
    d = np.zeros(n)
    d[3:-3] = np.linalg.norm(m[6:] - m[:-6], axis=1)
    return d, m.mean(1)


def syllables(x, sr, probable, notes):
    """(start, vowel, end of the vowel, end) of every syllable in seconds, and
    how sure the recognizer is. Letters are found by the recognizer, the exact
    border between two of them is where the sound changes most."""
    words = [[]]
    for n in notes:
        words[-1].append(n.sound)
        if not n.text.endswith("-"):
            words.append([])
    words = [w for w in words if w]
    text = "|".join("".join(w) for w in words)
    way, score = path(probable.astype(float), [LETTERS[c] for c in text])
    where = [np.flatnonzero(way == 2 * k + 1)[[0, -1]] * STEP - 0.0875 for k, c in enumerate(text) if c != "|"]
    d, loud = change(x, sr)
    cut = []
    for (_, a), (b, _) in zip(where, where[1:]):
        a = int(np.clip(a / STEP, 0, len(d) - 3))
        b = int(np.clip(max(b / STEP, a + 2), a + 2, len(d) - 1))
        cut.append((a + int(np.argmax(d[a:b + 1]))) * STEP)
    quiet = loud.max() - 2.6
    i = j = int(np.clip(where[0].mean() / STEP, 1, len(loud) - 1))
    while i > 0 and loud[i] > quiet and j - i < 50:
        i -= 1
    k = int(np.clip(where[-1].mean() / STEP, 1, len(loud) - 1))
    while k < len(loud) - 1 and loud[k] > quiet:
        k += 1
    cut = [i * STEP] + cut + [k * STEP]
    out, k = [], 0
    for s in (s for w in words for s in w):
        a = b = next(j for j, c in enumerate(s) if c in VOWELS)
        # "eh", "ie", and an r at the end, which is a vowel in German.
        while b + 1 < len(s) and (s[b + 1] in VOWELS or s[b + 1] == "h" or s[b + 1] == "r"):
            b += 1
        out.append((cut[k], cut[k + a], cut[k + b + 1], cut[k + len(s)]))
        k += len(s)
    return np.array(out), score


# ---------------------------------------------------------------- singing
class Take:
    """A recording, taken apart by WORLD."""

    def __init__(self, file, notes):
        import pyworld
        x, self.sr = voices.load(file)
        x = x + np.random.default_rng(1).normal(0, 2e-5, len(x))    # digital silence has no logarithm
        self.x, self.name = x, os.path.basename(file)[:-4]
        self.parts, self.score = syllables(x, self.sr, np.load(file[:-4] + ".npy"), notes)
        self.loud = change(x, self.sr)[1]
        f, t = pyworld.harvest(x, self.sr, f0_floor=65, f0_ceil=900, frame_period=STEP * 1000)
        self.f = pyworld.stonemask(x, f, t, self.sr)
        self.sp = np.log(np.maximum(pyworld.cheaptrick(x, self.f, t, self.sr), 1e-14))
        self.ap = pyworld.d4c(x, self.f, t, self.sr)
        on = np.flatnonzero(self.f > 0)
        # WORLD calls a frame noise by making it all breath.
        self.voiced = (self.f > 0) & (self.ap[:, 1:len(self.ap[0]) // 12].min(1) < 0.995)
        self.tune = np.interp(np.arange(len(f)), on, 69 + 12 * np.log2(self.f[on] / 440))
        k = np.exp(-0.5 * (np.arange(-40, 41) * STEP / 0.05) ** 2)
        smooth = np.convolve(np.pad(self.tune, 40, mode="edge"), k / k.sum(), "valid")
        self.small, self.slow = np.clip(self.tune - smooth, -1, 1), smooth - np.median(self.tune[on])
        self.middle = float(np.median(self.tune[on]))


def strict(S, notes, T):
    """Every vowel starts on its note and is held as long as the note is."""
    N = len(notes)
    spans, src, dst, begin = [], [], [], []
    for i, n in enumerate(notes):
        o, a, b, c = S[i]
        end, goes_on = T[i] + n.len * song.EIGHTH, i + 1 < N and notes[i + 1].at - n.at - n.len < 1e-6
        coda = min(c - b, 0.15 if goes_on else 0.20)
        if goes_on:
            onset = min(S[i + 1][1] - S[i + 1][0], 0.17)
            k = min(1.0, (end - T[i] - max(0.05, 0.27 * (end - T[i]))) / max(onset + coda, 1e-6))
            spans.append((T[i], end - k * (onset + coda), end - k * onset))
        else:
            spans.append((T[i], max(end - coda, T[i] + 0.06), max(end, T[i] + 0.06 + coda)))
    for i in range(N):
        o, a, b, c = S[i]
        t, e, z = spans[i]
        onset = min(a - o, 0.17)
        begin.append(t - onset if i == 0 else max(spans[i - 1][2], t - onset))
        src += [a - onset, a]
        dst += [begin[-1], t]
        # The mouth moves as quickly as ever; only the middle of a vowel waits.
        w, v = b - a, e - t
        if v > 1.15 * w and any(q in notes[i].sound for q in ("ei", "ai", "au", "eu", "äu")):
            # The first half of "ei" is held, the way to the second one is not.
            src += [a + 0.28 * w, a + 0.46 * w]
            dst += [t + 0.28 * w, e - 0.54 * w]
        elif v > 1.15 * w:
            m = min(0.38 * w, 0.05)
            src += [a + m, b - m]
            dst += [t + m, e - m]
        src += [b, min(c, b + 0.20)]
        dst += [e, z]
    return T, spans, src, dst, begin


def flowing(take, S, notes, T, near=0.035, even=0.16):
    """Words flow as they were spoken; only as a whole they are quicker or
    slower, and the vowels come as near to their notes as that allows. Where
    there is time left after a word, there is a rest."""
    N = len(notes)
    # Time without the long pauses.
    still, k = take.loud < take.loud.max() - 2.6, 0
    keep = np.ones(len(still))
    while k < len(still):
        j = k
        while j < len(still) and still[j]:
            j += 1
        if (j - k) * STEP > 0.13:
            keep[k + 7:j - 7] = 0
        k = max(j, k + 1)
    at, run = np.arange(len(still) + 1) * STEP, np.r_[0, np.cumsum(keep)] * STEP
    U = lambda t: np.interp(t, at, run)
    V = lambda u: np.interp(u, run + np.arange(len(run)) * 1e-9, at)
    a, T = U(S[:, 1]), np.array(T)
    d, free = np.maximum(np.diff(a), 0.03), np.zeros(N - 1, bool)
    for _ in range(4):
        use = ~free
        s = float(np.clip(np.diff(T)[use].sum() / d[use].sum(), 0.72, 1.12)) if use.any() else 1.0
        rows, want = [np.eye(N) / near], [T / near]
        for i in np.flatnonzero(use):
            r = np.zeros(N)
            r[i], r[i + 1] = -1 / (even * s * d[i]), 1 / (even * s * d[i])
            rows.append(r[None])
            want.append([1 / even])
        t = np.linalg.lstsq(np.concatenate(rows), np.concatenate(want), rcond=None)[0]
        free = free | np.array([not notes[i].text.endswith("-") and t[i + 1] - t[i] > 1.18 * s * d[i] for i in range(N - 1)], bool)
    spans, u, dst, begin = [], [], [], []
    for i in range(N):
        o, _, b, c = U(S[i])
        before = s if i == 0 else min((t[i] - t[i - 1]) / d[i - 1], 1.1)
        after = s if i + 1 == N else min((t[i + 1] - t[i]) / d[i], 1.1)
        o, c = max(o, a[i] - 0.25), min(c + 0.03, a[i] + 0.6) if i + 1 == N else c
        begin.append(t[i] - before * (a[i] - o))
        spans.append((t[i], t[i] + after * (b - a[i]), t[i] + after * (c - a[i])))
        u += [o, a[i], c]
        dst += [begin[-1], t[i], spans[-1][2]]
    u, dst = np.maximum.accumulate(u), np.maximum.accumulate(dst) + np.arange(len(dst)) * 1e-6
    fine = np.arange(dst[0], dst[-1], STEP / 2)
    return list(t), spans, list(V(np.interp(fine, dst, u))), list(fine), begin


def sing(take, notes, up=0, lead=0.3, talk=0.0, tremble=0.28, formant=0.12, late=0.0, off=0.0, skip=0, dark_u=0.20, close=0.0, own=False, flow=False):
    """`take` on the melody of `notes`; returns sound that begins `lead`
    seconds before the first note. `talk`: how much of the speech melody
    stays. Vowels start on the beat, consonants come before it. `skip`: the
    first syllables of the take are not needed. `flow`: spoken rather than
    sung. `own`: a shout that keeps its own tune."""
    import pyworld
    S, N = take.parts[skip:], len(notes)
    first = notes[0].at
    T = [lead + (n.at - first) * song.EIGHTH + late for n in notes]
    T, spans, src, dst, begin = flowing(take, S, notes, T) if flow else strict(S, notes, T)
    src, dst = np.array(src), np.array(dst)
    for i in range(1, len(dst)):
        dst[i], src[i] = max(dst[i], dst[i - 1] + 1e-4), max(src[i], src[i - 1] + 1e-5)
    total = dst[-1] + 0.3
    now = np.arange(int(total / STEP) + 1) * STEP
    q = np.clip(np.interp(now, np.r_[dst, total], np.r_[src, src[-1] + 0.05]) / STEP, 0, len(take.f) - 1.001)
    i0, near = q.astype(int), np.round(q).astype(int)
    w = (q - i0)[:, None]
    sp, ap = take.sp[i0] * (1 - w) + take.sp[i0 + 1] * w, take.ap[i0] * (1 - w) + take.ap[i0 + 1] * w
    # The melody: it slides from note to note within 60 ms and is there when
    # the vowel starts; long notes tremble after a while.
    st = np.full(len(now), float(notes[0].pitch))
    for t, n in zip(T, notes):
        st[now >= t - 0.030] = n.pitch
    k = np.exp(-0.5 * (np.arange(-12, 13) * STEP / 0.016) ** 2)
    st = np.convolve(np.pad(st, 12, mode="edge"), k / k.sum(), "valid") + up
    for (t, e, z) in spans:
        if z - t > 0.38:
            u = now - t
            st += tremble * np.clip((u - 0.2) / 0.25, 0, 1) * (u < z - t) * np.sin(2 * np.pi * 5.6 * (u - 0.2))
    st += 0.35 * take.small[near] + talk * np.clip(take.slow[near], -5, 5) + off
    if own:
        st = take.tune[near] + up
    f = np.where(take.f[near] > 0, 440 * 2 ** ((st - 69) / 12), 0.0)
    # The throat follows a high note a little.
    shift = up if own else float(np.mean([n.pitch for n in notes])) + up - take.middle
    b = np.arange(sp.shape[1]) / 2 ** (formant * shift / 12)
    j = np.clip(b.astype(int), 0, sp.shape[1] - 2)
    v = np.clip(b - j, 0, 1)
    sp = sp[:, j] * (1 - v) + sp[:, j + 1] * v
    # High notes open the vowels that are closed: an U is heard as an O, and
    # "Millivolt" as "Melliwalt". So their lowest formants go down a little.
    hz = np.arange(sp.shape[1]) * take.sr / 2 / (sp.shape[1] - 1)
    for v, much, shortest, old, new in (("u", dark_u, 0.22, (1500, 2600), lambda k: (1500 * k, 2600 - 1100 * (1 - k) * 0.35)), ("o", close, 0.10, (1100, 2200), lambda k: (1100 * k, 2200)), ("i", close, 0.10, (700, 1600), lambda k: (700 * k, 1600))):
        dark = np.zeros(len(now))
        for n, (t, e, z) in zip(notes, spans):
            if n.sound.strip("bcdfghjklmnpqrstvwxz")[:1] == v:
                dark += np.clip((now - t + 0.03) / 0.04, 0, 1) * np.clip((e + 0.02 - now) / 0.04, 0, 1) * min(1, (e - t) / shortest)
        for i in np.flatnonzero(dark * much > 0.004):
            sp[i] = np.interp(hz, np.interp(hz, [0, *old, hz[-1]], [0, *new(1 - much * min(dark[i], 1)), hz[-1]]), sp[i])
    y = pyworld.synthesize(f, np.ascontiguousarray(np.exp(sp)), np.ascontiguousarray(np.clip(ap, 0, 1)), take.sr, STEP * 1000)
    # Consonants without a voice are not made again, but taken from the
    # recording in pieces of 20 ms: a T stays a T.
    hop = round(STEP * take.sr)
    breath = ~take.voiced[near]
    for t, e, z in spans:
        breath &= ~((now > t + 0.02) & (now < e - 0.02))
    x = np.pad(take.x, 3 * hop)
    win, part = np.hanning(4 * hop + 1)[:-1] / 2, np.zeros((len(now) + 4) * hop)
    for i in np.flatnonzero(np.convolve(breath, np.ones(5), "same") > 0):
        c = round(q[i] * hop)
        v = x[c + hop:c + 5 * hop]
        part[i * hop:i * hop + len(v)] += win[:len(v)] * v
    m = np.interp(np.arange(len(y)) / take.sr, now, breath.astype(float))
    y = y * (1 - m) + np.pad(part, (0, len(y)))[2 * hop:2 * hop + len(y)] * m
    # Every note as loud as the others, and steady as long as it is held.
    e = 0.5 * np.log((np.exp(sp) * np.linspace(0, 1, sp.shape[1]) ** 0.3).mean(1))
    e = np.convolve(np.pad(e, 4, mode="edge"), np.ones(9) / 9, "valid")
    inside = [(now >= t) & (now < max(z, t + 0.03)) for t, z, _ in spans]
    want = np.median([e[m].max() for m in inside])
    points, gains = [], []
    for m, (t, z, _) in zip(inside, spans):
        k = np.flatnonzero(m)[::4]
        points += list(now[k])
        gains += list(np.full(len(k), np.clip(0.6 * (want - e[k].max()), -0.7, 0.9)) if flow else np.clip(0.8 * (want - e[k].max()) + 0.7 * (e[k].max() - e[k]), -1.0, 1.6))
    g = np.exp(np.interp(now, points, gains))
    for i in range(N):                                  # nothing in the rests
        end = total if i + 1 == N else T[i + 1]
        if end - spans[i][2] > (0.05 if flow else 0.2):
            until = end if i + 1 == N else begin[i + 1]
            g *= 1 - np.clip((now - spans[i][2]) / 0.04, 0, 1) * np.clip((until - now) / 0.01 + 1, 0, 1)
    return y * np.interp(np.arange(len(y)) / take.sr, now, g), dict(shift=shift, held=[(e - t) / max(b - a, 1e-3) for (t, e, _), (_, a, b, _) in zip(spans, S)], T=T, up=up)


def measure(y, sr, notes, info):
    """How many cents every note is off."""
    import pyworld
    f, t = pyworld.harvest(y, sr, f0_floor=65, f0_ceil=900, frame_period=5)
    out = []
    for a, n in zip(info["T"], notes):
        v = f[(t > a + 0.04) & (t < a + 0.14)]
        out.append(1200 * np.log2(np.median(v[v > 0]) / (440 * 2 ** ((n.pitch + info["up"] - 69) / 12))) if (v > 0).any() else np.nan)
    return np.array(out)


# ---------------------------------------------------------------- choice
def first_line(take):
    return next(x for x in song.LINES if x.take == take and x.notes)


def octave(take, notes):
    """The class sings where its voices are; the professor as it is written."""
    if "sing" in take.name or "talk" in take.name or "rap" in take.name or "hook" in take.name:
        return 0
    return min((-12, 0), key=lambda o: abs(np.mean([n.pitch for n in notes]) + o - take.middle))


# Lines whose words come through better when they flow, as the letters say.
FLOWING = getattr(song, "FLOWING", ("ask1", "count", "plus", "v1", "v2", "w2", "w3"))
# How much lower the lowest formants of I and O get, if that helps.
CLOSE = getattr(song, "CLOSE", {})


def manner(take):
    """Half sung, half spoken is what the verses are."""
    how = dict(rap=dict(talk=0.45, tremble=0.12), crowd=dict(flow=True, own=True)).get(song.TAKES[take][0], {})
    if take in FLOWING:
        how = {**dict(talk=0.3, tremble=0.15), **how, "flow": True}
    return {**how, "close": CLOSE.get(take, CLOSE.get("", 0.0))}


def _try(job):
    """Sing a take; returns what can be measured."""
    file, take, out = job
    x = first_line(take)
    name = os.path.basename(file)[:-4]
    try:
        t = Take(file, x.notes)
        how = manner(take)
        y, info = sing(t, x.notes, up=0 if "own" in how else octave(t, x.notes), **how)
    except Exception as e:
        print(name, type(e).__name__, e)
        return None
    off = np.abs(measure(y, t.sr, x.notes, info))
    wavfile.write(f"{out}/{take}.{name}.wav", t.sr, (y / max(np.abs(y).max(), 1e-9) * 30000).astype(np.int16))
    return dict(take=take, file=file, name=name, up=info["up"], off=float(np.nanmedian(off)) if np.isfinite(off).any() else 99.0, lost=int(np.isnan(off).sum()), shift=info["shift"], held=max(info["held"]),
                sure=float(t.score))


def sing_all(folder, *what):
    """Every take on its melody, into FOLDER/sung."""
    import json
    from concurrent.futures import ProcessPoolExecutor
    out = f"{folder}/sung"
    os.makedirs(out, exist_ok=True)
    jobs = []
    for i, (how, text) in song.TAKES.items():
        if how in ("sing", "rap", "crowd", "choir") and (not what or i in what) and any(x.take == i and x.notes for x in song.LINES):
            jobs += [(p, i, out) for p in sorted(glob(f"{folder}/takes/{i}_*.wav")) if os.path.exists(p[:-4] + ".npy")]
    if not what or "hook" in what:
        jobs += [(p, "hook", out) for p in sorted(glob(f"{folder}/cast/s_*.wav"))]
    with ProcessPoolExecutor(int(os.environ.get("THREADS", 4))) as pool:
        rows = [r for r in pool.map(_try, jobs, chunksize=2) if r]
    path = f"{folder}/sung.json"
    old = json.load(open(path)) if os.path.exists(path) else []
    new = {(r["take"], r["name"]) for r in rows}
    json.dump([r for r in old if (r["take"], r["name"]) not in new] + rows, open(path, "w"), indent=1)
    print(len(rows), "takes sung")


def spelled(m, torch, x, sr):
    """(letters that are heard, log probabilities): no idea of words."""
    import torchaudio
    x = torchaudio.functional.resample(torch.tensor(x, dtype=torch.float32), sr, 16000)
    x = torch.cat([torch.zeros(3200), x, torch.zeros(3200)])
    e = m(((x - x.mean()) / (x.std() + 1e-7))[None]).logits[0].log_softmax(-1).numpy()
    k = e.argmax(-1)
    names = {v: c for c, v in LETTERS.items()}
    return "".join(names.get(int(a), "") for a, b in zip(k, np.r_[-1, k]) if a != b).replace("|", " ").strip(), e


def judge(folder, *what):
    """What is left of the words when they are sung? The recognizer for letters
    decides, together with pitch and stretch; the order goes to choice.json."""
    import difflib
    import json
    import logging
    import warnings
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    import torch
    from transformers import Wav2Vec2ForCTC
    torch.set_num_threads(int(os.environ.get("THREADS", 4)))
    m = Wav2Vec2ForCTC.from_pretrained(os.environ["CTC"]).eval()
    path_ = f"{folder}/choice.json"
    out = json.load(open(path_)) if os.path.exists(path_) else {}
    rows = [r for r in json.load(open(f"{folder}/sung.json")) if not what or r["take"] in what]
    with torch.inference_mode():
        for r in rows:
            sr, x = wavfile.read(f"{folder}/sung/{r['take']}.{r['name']}.wav")
            want = "".join(n.sound for n in first_line(r["take"]).notes)
            r["text"], e = spelled(m, torch, x / 32768, sr)
            r["like"] = difflib.SequenceMatcher(None, want, r["text"].replace(" ", ""), False).ratio()
            r["clear"] = path(e.astype(float), [LETTERS[c] for c in want])[1]
            r["points"] = 3 * r["like"] + 1.2 * r["clear"] - 0.006 * r["off"] * dict(rap=0.4, crowd=0.0).get(song.TAKES[r["take"]][0], 1) - 0.03 * abs(r["shift"]) - 0.02 * max(r["held"] - 6, 0) - 0.05 * r["lost"]
    for i in dict.fromkeys(r["take"] for r in rows):
        mine = sorted((r for r in rows if r["take"] == i), key=lambda r: -r["points"])
        out[i] = [dict(file=r["file"], up=r["up"], points=r["points"]) for r in mine]
        print(f"{i}: {''.join(n.sound + ('' if n.text.endswith('-') else ' ') for n in first_line(i).notes)}")
        for r in mine:
            print(f"   {r['points']:+.2f} {r['name']:16} like {r['like']:.2f} clear {r['clear']:+.2f} off {r['off']:3.0f} ct, shift {r['shift']:+5.1f}{'  low' if r['up'] else ''}, held {r['held']:4.1f}  {r['text']}")
    json.dump(out, open(path_, "w"), indent=1)


if __name__ == "__main__":
    dict(cast=cast, record=record, letters=letters, sing=sing_all, judge=judge)[sys.argv[1]](*sys.argv[2:])
