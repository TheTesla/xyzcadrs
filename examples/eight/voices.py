"""The voices of the puppets. None of them belongs to a person: Qwen3-TTS
(Apache-2.0) invents a voice from a description and then speaks with it.

    voices.py cast FOLDER [NAME ...]    every voice in every mood, many times
    voices.py judge FOLDER [NAME ...]   which of them sound like one person
    voices.py speak FOLDER [LINE ...]   every line of the script, several times
    voices.py listen FOLDER [LINE ...]  what is to be heard in them (optional)
    voices.py choose FOLDER [LINE ...]  keeps the best, with its length and lips

`cast` and `speak` need qwen-tts with its models VoiceDesign and Base in $QWEN,
all others sherpa-onnx with Canary or Whisper and a speaker model in $EARS, and Praat.
What `judge` prints helps to copy one recording of each name from FOLDER/cast
to FOLDER/voice; the results of `choose` go to $WORK/voices.
"""

import copy
import difflib
import json
import math
import os
import re
import sys
import time
from glob import glob

import numpy as np
from scipy.io import wavfile

import script

QWEN, EARS = os.environ.get("QWEN", "qwen"), os.environ.get("EARS", "ears")
OUT = os.environ.get("WORK", "work") + "/voices"

# ---------------------------------------------------------------- the cast
GERMAN = " Speaks standard German."
B = "A sixty-year-old German man with a deep, slightly hoarse, grumpy voice, a retired railway man, a bit pompous." + GERMAN
R = "An eighty-one-year-old German woman with a low, smoky, raspy, warm old voice." + GERMAN
T = "A forty-year-old German man, big and strong, with a warm, deep, friendly voice." + GERMAN
E = "A thirty-five-year-old German man, a teacher, with a clear, friendly tenor voice, medium pitch." + GERMAN
M = "A six-year-old German girl with a high, bright, cheeky child's voice." + GERMAN
A = "A forty-five-year-old German man with a rough, gravelly, deep voice." + GERMAN

# A voice is called after who speaks; a mood of it has a second name.
CAST = {
    "broemmel": (B + " Slowly, clearly, full of expression.",
                 "Guten Abend. Mein Name ist Herbert Brömmel, und ich sage Ihnen: Hier stimmt etwas nicht. Fünfunddreißig Jahre war ich bei der Bahn, mir macht keiner etwas vor!"),
    "broemmel_narrator": (B + " Quiet, mysterious, slow, close to the microphone, dry and self-important, like the narrator of an old black-and-white detective film.",
                          "Es war eine dieser Nächte, in denen der Schnee alle Spuren verwischt. Alle, bis auf eine. Und ich wusste: Irgendetwas stimmt hier nicht."),
    "broemmel_whisper": (B + " Whispering, horrified, breathless, conspiratorial.",
                         "Psst. Hören Sie das? Die reden schon wieder. Das ist kein Zufall, das ist ein Plan, und ich bin der Einzige, der es gemerkt hat."),
    "broemmel_typing": (B + " Reads aloud while typing with two fingers, very slowly, word by word, with pauses, concentrated.",
                        "Sehr ... geehrte ... Damen ... und ... Herren. Ich ... habe ... etwas ... Wichtiges ... zu ... melden. Punkt."),
    "broemmel_ashamed": (B + " Ashamed, broken, very quiet, slow, close to tears.",
                         "Das habe ich nicht gewollt. Ich habe einfach nicht nachgedacht. Es tut mir so leid, ich weiß gar nicht, was ich sagen soll."),
    "broemmel_firm": (B + " Afraid, but firm, serious, determined.",
                      "Nein. Sie gehen hier keinen Schritt weiter. Ich habe lange genug geschwiegen, und damit ist jetzt Schluss."),
    "broemmel_warm": (B + " Warm, calm, at peace, smiling, quiet.",
                      "Wissen Sie, manchmal muss man nur das Licht anmachen. Dann sieht man, dass man gar nicht alleine ist. Eigentlich ganz einfach."),
    "broemmel_puzzled": (B + " Quiet, puzzled, surprised, talking to himself.",
                         "Hm. Das ist ja komisch. Das sieht ja ganz anders aus, als ich gedacht habe. Was ist denn das hier?"),
    "ruth": (R + " Dry, ironic humour, calm, unhurried, sharp-witted, full of expression.",
             "Ach, wissen Sie, ich bin einundachtzig. Ich habe drei Motorräder überlebt und zwei Ehemänner. Da erschreckt einen so schnell nichts mehr."),
    "ruth_serious": (R + " Quiet, serious, slow, remembering something sad, calm, without tears.",
                     "Ich war noch gar nicht auf der Welt. Aber meine Mutter hat es mir erzählt, immer wieder, bis ich es auswendig konnte."),
    "ruth_firm": (R + " Firm, clear, dignified, strict, not loud.",
                  "Hören Sie mir jetzt gut zu, ich sage das nur ein einziges Mal. Ich muss mich vor niemandem rechtfertigen, und vor Ihnen schon gar nicht."),
    "ruth_alarmed": (R + " Very quiet, alarmed, frightened, holding her breath.",
                     "Nein. Nein, das ist nicht wahr. Wann war das? Und mit wem haben Sie gesprochen? Sagen Sie es mir."),
    "tom": (T + " Relaxed, amused, full of expression.",
            "Na klar, das kriegen wir hin. Gib mir mal die Leiter rüber, und dann hängen wir das Ding auf. Du wirst sehen, das wird richtig schön heute Abend!"),
    "tom_serious": (T + " Quiet, serious, slow, suppressed anger.",
                    "Damals haben wir gedacht, das geht vorbei. Ist es aber nicht. Ich war die ganze Nacht wach und habe auf jedes Geräusch gehört."),
    "emil": (E + " Lively, precise, full of expression.",
             "So, der Kuchen ist im Ofen, die Getränke stehen kalt, und wo sind jetzt bitte die Servietten? Nein, nicht die mit den Dinosauriern!"),
    "emil_tense": (E + " Tense, controlled, quiet, determined, a little afraid.",
                   "Ganz ruhig bleiben. Geht weg vom Fenster, alle. Ich habe das Telefon schon in der Hand, die sind gleich da."),
    "mia": (M + " Excited and happy, full of expression.",
            "Guck mal, ich habe ein Bild gemalt! Das ist der Mann von unten, und das ist seine Katze, und das da oben ist ein Regenbogen. Darf ich das gleich aufhängen? Bitte, bitte!"),
    "mia_sad": (M + " Sad, quiet, worried, close to tears.",
                "Ich will nicht wieder umziehen. Hier habe ich doch mein Zimmer, und meine Freunde sind auch alle hier."),
    "mia_quiet": (M + " Quiet, curious, telling a secret, smiling.",
                  "Ich verrate dir was. Aber du darfst es keinem sagen. Ich habe den ganzen Zuckerguss alleine gemacht."),
    "mia_roar": (M + " Roaring like a dinosaur, playful, loud, having great fun.",
                 "Raaaah! Ich bin ein Dinosaurier! Raaaah! Ich fresse euch alle auf! Raaaah!"),
    "adler": (A + " Impatient, trying to sound tough, full of expression.",
              "Pass mal auf, Freundchen. Wir sind jetzt zwei Stunden gefahren, und mir ist kalt. Also sag mir einfach, wo das ist, dann sind wir hier ganz schnell fertig."),
    "adler_angry": (A + " Angry, loud, threatening, impatient.",
                    "Das ist doch wohl nicht dein Ernst! Wir stehen hier im Schnee, und du erzählst mir so einen Blödsinn? Mach sofort die Tür auf!"),
    "adler_defeated": (A + " Sullen, defeated, quiet, tired.",
                       "Ist ja gut. Das bringt hier nichts mehr. Steigt ein, wir fahren nach Hause."),
    "ritter": ("A fifty-year-old German man with a thin, nasal, whiny, high-pitched voice." + GERMAN + " Quiet, intimidated, impressed, small.",
               "Oh. Das habe ich nicht gewusst. Das sind ja viel mehr, als ich gedacht habe. Ich glaube, mir ist kalt."),
    "fahrer": ("An eighteen-year-old German boy with a soft, shy, uncertain young voice, polite, a little embarrassed." + GERMAN + " Full of expression.",
               "Entschuldigung, ich wollte nur kurz fragen: Muss ich hier eigentlich einen Parkschein ziehen? Ich bin nämlich heute nur gefahren, das ist das Auto von meiner Mutter."),
    "computer": ("A synthetic female computer voice, like a railway station announcement, calm, monotone, precise, without any emotion." + GERMAN,
                 "Achtung. Sie haben eine neue Nachricht. Ihr Posteingang ist zu achtzig Prozent gefüllt. Zum Fortfahren drücken Sie bitte die Eingabetaste."),
}

# Everybody at once.
SHOUTS = ("shouting for joy, loud, laughing, at a surprise party", "calling out happily, loud, excited")
CROWD = ("A cheerful seventy-year-old German man", "A lively thirty-year-old German woman with a bright voice", "A friendly fifty-year-old German woman with a warm, full voice",
         "A jolly forty-five-year-old man with a deep, booming voice", "An energetic old German lady with a shaky voice", "A happy twenty-five-year-old German man with a tenor voice")

MOODS = {
    "broemmel_narrator": "n1 n2 n3 n4 n5 n6 n7 n8 n9 n10 n11 n12", "broemmel_whisper": "b2 b3 b4 b5 b6 b9 b10 b13 b14 b15",
    "broemmel_typing": "b1 b11 b49 b50", "broemmel_puzzled": "b12 b17 b18 b19 b20 b21 b25 b43 b45",
    "broemmel_ashamed": "b22 b23 b24 b27 b28 b29 b31 b36 b37 b41 b42 n13", "broemmel_firm": "b30 b32 b33 b38 b39 b40", "broemmel_warm": "b48 n14 n15",
    "ruth_serious": "r7 r8 r11 r14 r15 r16 r17", "ruth_firm": "r9 r19 r20 r23", "ruth_alarmed": "r18",
    "tom_serious": "t4", "emil_tense": "e3 e4", "mia_sad": "m5", "mia_quiet": "m9", "mia_roar": "m3",
    "adler_angry": "a4 a5", "adler_defeated": "a6",
}
MOOD = {line: mood for mood, lines in MOODS.items() for line in lines.split()}
LINES = {x["id"]: x for _, items in script.SCENES for x in items if "who" in x}


def parts():
    """What has to be spoken: name of the file, voice, mood, text."""
    out = []
    for i, x in LINES.items():
        who = {"off": "broemmel"}.get(x["who"], x["who"])
        if i == "te":
            out += [(f"{i}-{w}", w, w, x["read"]) for w in ("tom", "emil")]
        elif who == "all":
            out += [(f"{i}-{w}", w, w, x["read"]) for w in ("mia", "tom", "emil", "ruth")]
        else:
            out.append((i, who, MOOD.get(i, who), x["read"]))
    return out


# --------------------------------------------------------------- speaking
def model(name):
    import logging
    import warnings

    import torch
    warnings.filterwarnings("ignore")
    logging.disable(logging.WARNING)
    from qwen_tts import Qwen3TTSModel
    torch.set_num_threads(int(os.environ.get("THREADS", 4)))
    m = Qwen3TTSModel.from_pretrained(f"{QWEN}/{name}", device_map="cpu", dtype=torch.bfloat16, attn_implementation="sdpa")
    whole = m.model.speech_tokenizer.decode

    def decode(codes):
        """From codes to sound, one take after the other: all at once they need
        more than ten gigabytes. Of the recording that goes before only the
        last seconds are made, the rest stays silent; it is cut off anyway."""
        waves, t = [], time.time()
        for i, c in enumerate(codes):
            c = c["audio_codes"]
            skip = max(0, m.before[i] - 30) if m.before else 0
            (x,), sr = whole([{"audio_codes": c[skip:]}])
            waves.append(np.concatenate([np.zeros(skip * len(x) // (len(c) - skip), x.dtype), x]))
        print(f"   sound: {time.time() - t:.0f} s", flush=True)
        return waves, sr
    m.before = None
    m.model.speech_tokenizer.decode = decode
    return torch, m


def batches(jobs, work, room=4200):
    """`jobs`: (path, text, ...); the longest ones first, alike ones together.
    `room`: how many steps of speech the memory holds at once."""
    jobs = sorted((j for j in jobs if not os.path.exists(j[0])), key=lambda j: -len(j[1]))
    done = 0
    while done < len(jobs):
        t = time.time()
        # Twelve and a half steps make a second: nobody needs more than these.
        most = 40 + int(2.6 * len(jobs[done][1]))
        part = jobs[done:done + max(1, min(24, room // most))]
        waves, sr = work(part, most)
        for j, x in zip(part, waves):
            wavfile.write(j[0], sr, (np.clip(x, -1, 1) * 32767).astype(np.int16))
        done += len(part)
        print(f"{done} of {len(jobs)}: {sum(map(len, waves)) / sr:.0f} s of speech in {time.time() - t:.0f} s", flush=True)


def cast(folder, names, takes=10):
    torch, m = model("VoiceDesign")
    torch.manual_seed(8)
    os.makedirs(f"{folder}/cast", exist_ok=True)
    jobs = [(f"{folder}/cast/{n}_{k:02d}.wav", CAST[n][1], CAST[n][0]) for n in (names or CAST) if n in CAST for k in range(takes)]
    if not names or "crowd" in names:
        for i, who in enumerate(CROWD):
            jobs += [(f"{folder}/cast/crowd_{i}{k}.wav", text, f"{who}, {SHOUTS[k % 2]}.") for k, text in enumerate(("Überraschung!", "Überraschung!", "Jaaa! Hurra!", "Bravo!"))]
        jobs += [(f"{folder}/cast/giggle_{k}.wav", "Hihihi! Hahaha!", M + " Giggling, laughing out loud, very amused.") for k in range(6)]
    batches(jobs, lambda p, n: m.generate_voice_design(text=[j[1] for j in p], language=["German"] * len(p), instruct=[j[2] for j in p], max_new_tokens=n), 3600)


# A single word is over before it has begun. So another sentence follows it
# when it is spoken, and is cut off afterwards.
AFTER = {"b9": "Es sind Echsen.", "b13": "Immer die Banken.", "b14": "Sie meinen Bänke.", "b30": "Lassen Sie ihn stehen, Frau Blum. Bitte.",
         "b32": "Einer muss ja anfangen.", "b38": "Hier wohnt Ruth Blum.", "b42": "Ja, das stimmt.", "b43": "Was meinst du damit?", "a3": "Was soll das heißen?",
         "te-tom": "Er macht das immer.", "te-emil": "Er macht das immer.", "m1": "Haben wir genug Chips für alle?"}
# Moods that still sound like somebody else: these lines are spoken both ways.
TURNED = {"broemmel_firm", "broemmel_typing", "emil_tense", "mia_sad", "tom_serious"}


def speak(folder, names, takes=3):
    torch, m = model("Base")
    torch.manual_seed(8)
    os.makedirs(f"{folder}/takes", exist_ok=True)
    made = {}

    def prompt(voice, mood, turned):
        """First the person as usual, then in this mood: from the mood alone
        it would become somebody else. Turned round it is more the person and
        less the mood."""
        if (voice, mood, turned) not in made:
            # The narrator's own recording is a person apart. Talking quietly
            # to himself, he is both the narrator and Broemmel.
            names = [voice] if mood == voice else [voice, {"broemmel_narrator": "broemmel_puzzled"}.get(mood, mood)]
            names = names[::-1] if turned else names
            sr = load(f"{folder}/voice/{voice}.wav")[1]
            x = np.concatenate([np.r_[trimmed(*load(f"{folder}/voice/{n}.wav")), np.zeros(int(0.35 * sr))] for n in names])
            p, q = (m.create_voice_clone_prompt(ref_audio=(y.astype(np.float32), sr), ref_text=text)[0]
                    for y, text in ((x, " ".join(CAST[n][1] for n in names)), (load(f"{folder}/voice/{voice}.wav")[0], CAST[voice][1])))
            p = copy.copy(p)
            p.ref_spk_embedding = q.ref_spk_embedding
            made[voice, mood, turned] = p
        return made[voice, mood, turned]
    jobs = []
    for i, voice, mood, text in parts():
        if names and i.split("-")[0] not in names:
            continue
        both = mood in TURNED
        if i in AFTER:
            ways = [(30 + k, both and k >= takes) for k in range(2 * takes)]
        else:
            ways = [(k, False) for k in range(takes + 2 * (len(text) < 16))] + [(20 + k, True) for k in range(takes * both)]
        jobs += [(f"{folder}/takes/{i}_{k}.wav", f"{text} {AFTER.get(i, '')}".strip(), voice, mood, turned) for k, turned in ways]

    def work(part, most):
        prompts = [prompt(*j[2:]) for j in part]
        m.before = [len(p.ref_code) for p in prompts]
        waves, sr = m.generate_voice_clone(text=[j[1] for j in part], language=["German"] * len(part), voice_clone_prompt=prompts, max_new_tokens=most)
        return [first(x, sr) if os.path.basename(j[0]).split("_")[0] in AFTER else x for j, x in zip(part, waves)], sr
    batches(jobs, work)


# --------------------------------------------------------------- listening
_ears = {}


def load(path):
    sr, x = wavfile.read(path)
    return x.astype(np.float64) / 32768 if x.dtype == np.int16 else x.astype(np.float64), sr


def hear(x, sr):
    """What a speech recogniser understands."""
    import sherpa_onnx as so
    if "words" not in _ears:
        # Canary understands German as well as Whisper does, and is much faster.
        d, n = glob(f"{EARS}/**/*canary*/encoder.int8.onnx", recursive=True), int(os.environ.get("THREADS", 2))
        if d:
            d = os.path.dirname(d[0])
            _ears["words"] = so.OfflineRecognizer.from_nemo_canary(encoder=d + "/encoder.int8.onnx", decoder=d + "/decoder.int8.onnx", tokens=d + "/tokens.txt", src_lang="de", tgt_lang="de", num_threads=n)
        else:
            d = glob(f"{EARS}/**/*encoder.int8.onnx", recursive=True)[0].replace("encoder.int8.onnx", "")
            _ears["words"] = so.OfflineRecognizer.from_whisper(encoder=d + "encoder.int8.onnx", decoder=d + "decoder.int8.onnx", tokens=d + "tokens.txt", language="de", task="transcribe", num_threads=n)
    s = _ears["words"].create_stream()
    s.accept_waveform(sr, np.pad(x, sr // 4).astype(np.float32))
    _ears["words"].decode_stream(s)
    return s.result.text.strip()


def who(x, sr):
    """Who is speaking: a vector; the same person gives nearly the same one."""
    import sherpa_onnx as so
    if "who" not in _ears:
        _ears["who"] = so.SpeakerEmbeddingExtractor(so.SpeakerEmbeddingExtractorConfig(model=glob(f"{EARS}/**/wespeaker*resnet34*.onnx", recursive=True)[0], num_threads=2))
    s = _ears["who"].create_stream()
    s.accept_waveform(sr, x.astype(np.float32))
    s.input_finished()
    v = np.array(_ears["who"].compute(s))
    return v / np.linalg.norm(v)


def level(x, sr, step=0.01):
    """Loudness every hundredth of a second, in dB."""
    n = int(step * sr)
    y = np.pad(x, (0, -len(x) % n)).reshape(-1, n)
    return 10 * np.log10((y ** 2).mean(1) + 1e-9)


def trimmed(x, sr, before=0.03, after=0.12):
    """Without the silence at both ends."""
    l = level(x, sr)
    on = np.flatnonzero(l > np.percentile(l, 95) - 34)
    a, b = max(0, int((on[0] * 0.01 - before) * sr)), min(len(x), int(((on[-1] + 1) * 0.01 + after) * sr))
    x = x[a:b].copy()
    n = int(0.01 * sr)
    x[:n] *= np.linspace(0, 1, n)
    x[-4 * n:] *= np.linspace(1, 0, 4 * n)
    return x


def tune(x, sr):
    """Pitch in the middle, and how far it goes down and up, in Hz."""
    import parselmouth
    f = parselmouth.Sound(x, sr).to_pitch(0.01, 60, 600).selected_array["frequency"]
    f = f[f > 0]
    return tuple(np.percentile(f, (50, 10, 90))) if len(f) > 5 else (0.0, 0.0, 0.0)


def same(a, b):
    """How much of a text was understood."""
    a, b = (re.sub(r"[^a-z0-9äöüß]", "", s.lower()) for s in (a, b))
    return difflib.SequenceMatcher(None, a, b).ratio()


def first(x, sr):
    """What is said before the first pause."""
    l, n = level(x, sr), int(0.01 * sr)
    quiet, still = l < l.max() - 30, 0
    for i in range(int(np.argmin(quiet)) + 20, len(l)):
        still = still + 1 if quiet[i] else 0
        if still == 13:
            return x[:i * n]
    return x


def spoken(x, sr, pause=0.3):
    """The pieces between the pauses."""
    l, n, out, a, still = level(x, sr), int(0.01 * sr), [], 0, 0
    for i, q in enumerate(l < l.max() - 32):
        still = still + 1 if q else 0
        if still == int(pause * 100) and i * n - a > 0.5 * sr:
            out.append(x[a:(i - still // 2) * n])
            a = (i - still // 2) * n
    return out + [x[a:]]


def measure(path, text, voice):
    """Listening takes time, so what was heard is kept next to the take."""
    x = trimmed(*load(path))
    sr = load(path)[1]
    kept = path[:-4] + ".json"
    if not os.path.exists(kept) or os.path.getmtime(kept) < os.path.getmtime(path):
        l = level(x, sr)
        quiet = l < l.max() - 32
        gap = max((len(q) for q in "".join("01"[int(v)] for v in quiet).split("0")), default=0) * 0.01
        heard = hear(x, sr)
        if same(text, heard) < 0.95:
            # It likes to stop listening after a pause: once more, piece by piece.
            again = " ".join(hear(y, sr) for y in spoken(x, sr))
            heard = max(heard, again, key=lambda h: same(text, h))
        found = dict(heard=heard, who=[round(float(v), 5) for v in who(x, sr)], tune=tune(x, sr), gap=gap)
        json.dump(found, open(kept + ".part", "w"))
        os.replace(kept + ".part", kept)
    r = json.load(open(kept))
    return dict(path=path, x=x, sr=sr, length=len(x) / sr, words=same(text, r["heard"]), heard=r["heard"], like=float(np.sum(np.array(r["who"]) * voice)), tune=r["tune"], gap=r["gap"])


def listen(folder, names):
    """Listen to the takes there are so far; `choose` then need not do it."""
    n = 0
    for i, voice, mood, text in parts():
        for p in sorted(glob(f"{folder}/takes/{i}_*.wav")) if not names or i.split("-")[0] in names else ():
            if not os.path.exists(p[:-4] + ".json"):
                measure(p, text, 0.0)
                n += 1
    print(n, "takes")


def judge(folder, names):
    for n in names or CAST:
        main = f"{folder}/voice/{n.split('_')[0]}.wav"
        voice = who(*load(main)) if os.path.exists(main) else None
        for path in sorted(glob(f"{folder}/cast/{n}_[0-9]*.wav")):
            r = measure(path, CAST[n][1], voice if voice is not None else who(*load(path)))
            print(f"{os.path.basename(path)[:-4]:22}{r['length']:5.1f} s  like {r['like']:.2f}  pitch {r['tune'][0]:3.0f} ({r['tune'][1]:.0f}-{r['tune'][2]:.0f})  words {r['words']:.2f}"
                  + (f"  {r['heard'][:90]}" if r["words"] < 0.95 else ""), flush=True)


# ---------------------------------------------------------------- the lips
def lips(x, sr, size=1.0):
    """(open, wide, loud) twelve times a second, from the resonances of the
    mouth: the first one rises as it opens, the second one as it gets wide.
    `size`: 1 for a man, more for a smaller head."""
    import parselmouth
    s = parselmouth.Sound(x, sr)
    f = s.to_formant_burg(0.01, 5, 5000 * size, 0.03)
    l = level(x, sr)
    top, rows = np.percentile(l, 92), []
    for i in range(math.ceil(len(x) / sr * 12)):
        q = np.arange(int(i * 100 / 12), max(int((i + 1) * 100 / 12), int(i * 100 / 12) + 1))
        q = q[q < len(l)]
        if not len(q):
            break
        loud = np.clip((l[q].max() - top + 28) / 28, 0, 1)
        k = q[np.argsort(l[q])[-4:]] * 0.01 + 0.005
        f1, f2 = (np.nan_to_num(np.nanmedian([f.get_value_at_time(n, t) for t in k]), nan=d) / size for n, d in ((1, 450), (2, 1500)))
        shut = 0.55 if l[q].min() < top - 26 else 1.0       # lips that meet: m, b, p
        rows.append([round(float(v), 3) for v in (loud * shut * np.clip(0.22 + (f1 - 300) / 520, 0.1, 1), np.clip((f2 - 850) / 1250, 0, 1), loud)])
    return rows


SIZE = {"ruth": 1.1, "emil": 1.04, "mia": 1.3, "computer": 1.1, "fahrer": 1.05}

# Letters a second. The voices like to hurry; who remembers, regrets or tells
# a story takes time.
PACE = {"broemmel_narrator": 14.0, "broemmel_ashamed": 13.0, "broemmel_warm": 13.0, "broemmel_typing": 12.0, "broemmel_firm": 14.5, "broemmel_puzzled": 14.0,
        "ruth_serious": 13.5, "ruth_firm": 15.0, "ruth_alarmed": 14.0, "tom_serious": 14.5, "mia_sad": 13.5, "adler_defeated": 14.0, "ruth": 15.5, "computer": 15.0}


def slower(x, sr, k):
    """The same voice with more time."""
    import parselmouth
    return parselmouth.praat.call(parselmouth.Sound(x, sr), "Lengthen (overlap-add)", 60, 600, k).values[0]


def along(x, lead, sr):
    """`x` spoken in the time of `lead`: the same sounds at the same moments
    (dynamic time warping), put together from pieces that fit each other."""
    hop, size = sr // 100, sr // 25

    def heard(x):
        x = np.pad(x, (size // 2, size))
        f = np.abs(np.fft.rfft(np.stack([x[i:i + size] * np.hanning(size) for i in range(0, len(x) - size, hop)])))
        edge = np.linspace(0, 2595 * np.log10(1 + 7000 / 700), 24)
        at = np.searchsorted(np.fft.rfftfreq(size, 1 / sr), 700 * (10 ** (edge / 2595) - 1))
        f = np.log(np.stack([f[:, a:max(b, a + 1)].mean(1) for a, b in zip(at, at[1:])], 1) + 1e-3 * f.max())
        return (f - f.mean(0)) / f.std()
    a, b = heard(lead), heard(x)
    far = np.linalg.norm(a[:, None] - b[None], axis=2)
    cost = np.full((len(a) + 1, len(b) + 1), np.inf)
    cost[0, 0] = 0
    for i in range(len(a)):
        for j in range(len(b)):
            cost[i + 1, j + 1] = far[i, j] + min(cost[i, j], cost[i, j + 1] + 1, cost[i + 1, j] + 1)
    i, j, when = len(a), len(b), {}
    while i and j:
        when.setdefault(i - 1, []).append(j - 1)
        i, j = min(((i - 1, j - 1), (i - 1, j), (i, j - 1)), key=lambda q: cost[q])
    when = np.array([np.mean(when[i]) for i in range(len(a))])
    when = np.convolve(np.pad(when, 4, "edge"), np.hanning(11)[1:-1] / np.hanning(11).sum(), "valid") * hop
    out, near = np.zeros(len(a) * hop + 2 * size), sr // 100
    y = np.pad(x, (size + near, 2 * size + near))
    w, last = np.hanning(size + 1)[:size], None
    for k in range(0, len(a) * hop, size // 2):
        at = int(np.interp(k, np.arange(len(a)) * hop, when)) + size + near
        if last is not None:
            # Where does it go on best from the piece before?
            r = range(-near, near, 4)
            at += max(r, key=lambda d: float(y[at + d:at + d + size] @ last))
        out[k:k + size] += y[at:at + size] * w
        last = y[at + size // 2:at + size // 2 + size]
    return out[size // 2:len(a) * hop]


def together(xs, sr, length):
    """Many voices shout one word, syllable on syllable; the first one leads."""
    out = np.zeros(int((length + 0.3) * sr))
    lead = None
    for k, (x, gain) in enumerate(xs):
        if lead is None:
            lead = x = slower(x, sr, length / (len(x) / sr))
        else:
            x = along(x, lead, sr)
        at = int(0.025 * ((k * 0.618) % 1) * sr)
        n = min(len(x), len(out) - at)
        out[at:at + n] += x[:n] / np.sqrt((x ** 2).mean()) * 10 ** (gain / 20)
    return out


def choose(folder, names):
    """The take with the right words, in the right voice, neither hasty nor slow."""
    os.makedirs(OUT, exist_ok=True)
    files = {k: f"{OUT}/{k}.json" for k in ("lengths", "lips")}
    found = {k: json.load(open(p)) if os.path.exists(p) else {} for k, p in files.items()}
    pick = json.load(open(f"{folder}/pick.json")) if os.path.exists(f"{folder}/pick.json") else {}
    best, likes = {}, {}
    for i, voice, mood, text in parts():
        if names and i.split("-")[0] not in names:
            continue
        if voice not in likes:
            likes[voice] = who(*load(f"{folder}/voice/{voice}.wav"))
        takes = [measure(p, text, likes[voice]) for p in sorted(glob(f"{folder}/takes/{i}_*.wav"))]
        if not takes:
            continue
        # Neither hasty nor slow: as the mood wants it, or as most of them are.
        usual = np.median([r["length"] for r in takes])
        usual = max(usual, min(1.3 * usual, len(text) / PACE.get(mood, 17.0)))
        for r in takes:
            r["good"] = 3 * r["words"] + 1.5 * r["like"] - 1.2 * abs(math.log(r["length"] / usual)) - 0.5 * max(0, r["gap"] - 0.9)
            r["slower"] = min(1.13, max(1.0, usual / r["length"]))
        k = max(range(len(takes)), key=lambda k: takes[k]["good"])
        k = pick.get(i, k)
        best[i] = takes[k]
        print(f"{i:10}{text[:60]}")
        for j, r in enumerate(takes):
            print(f"   {'*' if j == k else ' '}{j} {r['length']:5.2f} s *{r['slower']:.2f} {len(text) / r['length']:4.1f}/s  words {r['words']:.2f}  like {r['like']:.2f}  pitch {r['tune'][0]:3.0f} ({r['tune'][1]:3.0f}-{r['tune'][2]:3.0f})  gap {r['gap']:.2f}"
                  + (f"  {r['heard'][:70]}" if r["words"] < 0.97 else ""), flush=True)
    for i, r in best.items():
        if r["slower"] > 1.02 and not i.startswith("all"):      # a chorus has one time
            r["x"] = slower(r["x"], r["sr"], r["slower"])
    rate = 24000
    lines = {}
    for i, r in best.items():
        lines.setdefault(i.split("-")[0], []).append(r)
    for i, rs in lines.items():
        voice = {"off": "broemmel", "all": "mia"}.get(LINES[i]["who"], LINES[i]["who"])
        xs = [r["x"] / np.sqrt((r["x"] ** 2).mean()) for r in rs]
        if i == "all1":                         # the neighbors, too
            crowd = [x for x in (trimmed(*load(p)) for p in sorted(glob(f"{folder}/cast/crowd_[0-9][01].wav"))) if 0.8 < len(x) / rate < 1.5]
            x = together([(x, 0.0 if k == 0 else -2.0) for k, x in enumerate(xs)] + [(x, -5.0) for x in crowd[:4]], rate, 1.1)
        elif len(xs) > 1:
            late = [0.0] + [0.02 + 0.13 * ((k * 0.618) % 1) for k in range(1, len(xs))]
            x = np.zeros(max(len(x) + int(d * rate) for x, d in zip(xs, late)))
            for y, d in zip(xs, late):
                x[int(d * rate):int(d * rate) + len(y)] += y
        else:
            x = xs[0]
        x *= 0.5 / np.abs(x).max()
        wavfile.write(f"{OUT}/{i}.wav", rate, (x * 32767).astype(np.int16))
        found["lengths"][i] = round(len(x) / rate, 3)
        found["lips"][i] = lips(xs[0] if len(xs) > 1 else x, rate, SIZE.get(voice, 1.0))
    for k, p in files.items():
        json.dump(found[k], open(p, "w"))
    for kind, pattern in (("cheer", "crowd_[0-9][23]"), ("giggle", "giggle_*")):
        for k, p in enumerate(sorted(glob(f"{folder}/cast/{pattern}.wav"))):
            x = trimmed(*load(p))
            if len(x) < 3 * rate:
                wavfile.write(f"{OUT}/{kind}{k}.wav", rate, (x / np.abs(x).max() * 16000).astype(np.int16))
    print(f"{len(found['lengths'])} of {len(LINES)} lines, {sum(found['lengths'].values()):.0f} s of speech")


if __name__ == "__main__":
    dict(cast=cast, judge=judge, speak=speak, listen=listen, choose=choose)[sys.argv[1]](sys.argv[2], sys.argv[3:])
