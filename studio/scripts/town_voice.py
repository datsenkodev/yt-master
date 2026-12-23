#!/usr/bin/env python3
"""Voice-over and word timing for an "In this town" story.

    ../.venv-media/bin/python scripts/town_voice.py town1      (run from studio/)

Reads src/town/stories/<id>.json and writes public/town/<id>/voice.wav and timing.json.
Needs models/kokoro-v1.0.onnx and models/voices-v1.0.bin (see README). Runs on CPU.

Each sentence is spoken whole (a piece too short to say cleanly, like "Except...", is spoken together
with its neighbour and cut apart again at the pause), and the pauses between sentences (longer after "...") are set
here, because the voice barely pauses on its own. Kokoro picks its speaking style from how long
the input is, and short inputs get its flattest, most monotone style; that is why the first video
sounded flat. So every sentence is spoken with the style Kokoro uses for a long passage
(STYLE_ROW), which gives a livelier read with more rise and fall. Phrase starts inside a sentence
are found from the short pauses at commas, and words get time in proportion to their length.
Captions come from the story text itself, so they are always spelled right.

Story options that shape the read (all optional):
  "voice": a Kokoro voice, or two blended as "am_puck:0.7,am_michael:0.3"
  "speed": overall pace (default 1.0)
  per beat "say": the same words as "text" with different punctuation, to direct the delivery
         (for example "Except... the dog." for a comic pause; captions still show "text")
  per beat "speed": pace for this beat only, times the overall pace
  per beat "pause": extra silence in seconds before this beat
  "style": "reel" for the faster story-short look: shorter gaps between beats, and captions shown a
         whole phrase at a time (up to REEL_CHARS letters on one line) instead of word by word
  per beat "gold": words to show in gold in the captions (key words, numbers, a punchline)
Afterwards the voice gets a light polish (cleaner lows, a little presence, gentle compression and a
small room), which takes the dry, boxed-in edge off synthetic speech.
Every piece is cut to its words only: the voice tends to add a short inhale or a breathy "huh" after
a line, and those are cut out (see words_only).
Then scripts/check_audio.py listens for clipping, clicks, dropouts and breaths, and the step fails if it hears any.
"""
import json, os, re, subprocess, sys
import numpy as np
import soundfile as sf
from kokoro_onnx import Kokoro

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import check_audio  # noqa: E402  (same folder; shares the rule for what is a word and what is a breath)
STUDIO = os.path.dirname(HERE)
REPO = os.path.dirname(STUDIO)
MODELS = os.path.join(REPO, "models")
SR = 24000
FPS = 30
LEAD_IN = 0.25  # silence before the first word
BEAT_GAP = 0.75  # silence between beats (the cut happens here)
TAIL = 1.0  # hold the last shot after the last word
MAX_WORDS = 3  # words per caption line
SENTENCE_PAUSE = 0.4  # between sentences inside a beat
DOTS_PAUSE = 0.55  # after "..." (comic timing)
STYLE_ROW = 200  # Kokoro style for a ~200-token passage: more expressive than a short line's style
# Kokoro says a very short piece badly on its own: alone, "Except..." came out as "Except-uh" and
# "the dog." as "the dog-uh". So a piece with fewer sounds than this is never spoken alone: it is
# spoken together with the piece next to it, and the pause between them is put in afterwards (see
# groups_of). A beat too short to join anything fails the voice step.
MIN_PHONEMES = 10
FADE_IN, FADE_OUT = 0.02, 0.03  # every piece fades in and out, so no cut can click


REEL_CHARS = 30  # "reel" captions: one line of at most this many letters, a whole phrase at once
REEL_PACE = {"BEAT_GAP": 0.3, "SENTENCE_PAUSE": 0.28, "DOTS_PAUSE": 0.5, "TAIL": 1.4}


LEADS = {"and", "but", "so", "then", "is", "was", "that", "because", "or"}  # a good word to start a second line
SMALL = {"a", "an", "the", "to", "of", "and", "or", "my", "your", "is", "was", "i"}


def reel_lines(words):
    """Fewest lines of at most REEL_CHARS letters; among those, the most even split that doesn't
    leave a small word ("a", "the", "my") hanging at the end of a line."""
    n = len(words)
    if len(" ".join(words)) <= REEL_CHARS:
        return [words]
    best = None
    def splits(i, k):
        if k == 1:
            yield [words[i:]]
            return
        for j in range(i + 1, n - k + 2):
            for rest in splits(j, k - 1):
                yield [words[i:j]] + rest
    for k in range(2, n + 1):
        for lines in splits(0, k):
            lens = [len(" ".join(l)) for l in lines]
            if max(lens) > REEL_CHARS and min(len(l) for l in lines) > 1:
                continue
            cost = max(lens) + sum(12 for l in lines[:-1] if re.sub(r"[^a-z']", "", l[-1].lower()) in SMALL)
            cost -= sum(4 for l in lines[1:] if re.sub(r"[^a-z']", "", l[0].lower()) in LEADS)
            if best is None or cost < best[0]:
                best = (cost, lines)
        if best:
            return best[1]
    return [[w] for w in words]


def chunks(words, reel=False):
    """Caption lines. Default: balanced lines of at most MAX_WORDS words (lit word by word).
    "reel" style: a whole phrase at a time, on one line of at most REEL_CHARS letters (see reel_lines)."""
    if reel:
        return reel_lines(words)
    n = len(words)
    k = -(-n // MAX_WORDS)
    size = -(-n // k) if k else n
    return [words[i:i + size] for i in range(0, n, size)]


def tokens(text):
    return text.split()


def bare(word):
    return re.sub(r"[^a-z0-9']", "", word.lower())


def sentences(words):
    """Split a beat into sentences: after . ! ? or ... (a "..." mid-sentence also splits, for its pause)."""
    out, cur = [], []
    for w in words:
        cur.append(w)
        if re.search(r"([.!?]|\u2026)[\"')]*$", w):
            out.append(cur)
            cur = []
    if cur:
        out.append(cur)
    return out


def phrase_lengths(words):
    """Number of words in each phrase; a phrase ends at a word carrying , . ; : ! ? or ..."""
    out, n = [], 0
    for w in words:
        n += 1
        if re.search(r"[,.;:!?\u2026]$", w):
            out.append(n)
            n = 0
    if n:
        out.append(n)
    return out


# Kokoro holds the last sound of every sentence for half a second or more ("hook" got 0.6 s of k,
# "bakery" 0.65 s of y), and fills the time with a breathy "huh", a creak or an exhale: the gasps
# after "fishing" and "the bakery". So the voice runs on a copy of the model with one change, a cap
# on how long any single sound may last (MAX_SOUND frames of 25 ms), and every sentence is cut right
# after its last real sound, using the model's own sound lengths. The copy is made once, next to the
# original model (needs the `onnx` package).
MAX_SOUND = 6  # frames of 25 ms: no sound longer than 0.15 s. Inside a sentence no sound measured over 6; a sentence's last sound got 20 to 25
FRAME = 600  # samples per duration frame at 24 kHz
CAPPED = "kokoro-v1.0-capped.onnx"


def capped_model():
    path = os.path.join(MODELS, CAPPED)
    if os.path.exists(path):
        return path
    try:
        import onnx
        from onnx import helper, TensorProto
    except ImportError:
        sys.exit("The voice needs the onnx package once, to make its capped model: .venv-media/bin/pip install onnx")
    m = onnx.load(os.path.join(MODELS, "kokoro-v1.0.onnx"))
    g = m.graph
    dur = "/encoder/Clip_output_0"  # the model's sound lengths, after rounding
    idx = [i for i, n in enumerate(g.node) if dur in n.output]
    if not idx:
        sys.exit("Unexpected Kokoro model: no sound-length node to cap")
    for n in g.node:
        for i, x in enumerate(n.input):
            if x == dur:
                n.input[i] = "capped_dur"
    g.input.append(helper.make_tensor_value_info("max_dur", TensorProto.FLOAT, [1]))
    g.node.insert(idx[0] + 1, helper.make_node("Min", [dur, "max_dur"], ["capped_dur"], name="/encoder/CapDur"))
    g.output.append(helper.make_tensor_value_info("capped_dur", TensorProto.FLOAT, None))
    onnx.save(m, path)
    return path


class Voice:
    """Kokoro with capped sound lengths; speak() returns audio cut to the sentence's own sounds."""

    def __init__(self, tts):
        import onnxruntime as ort
        self.tts = tts
        self.sess = ort.InferenceSession(capped_model(), providers=["CPUExecutionProvider"])

    def speak(self, text, style, speed):
        phonemes = self.tts.tokenizer.phonemize(text, "en-us")
        tokens = self.tts.tokenizer.tokenize(phonemes)
        audio, dur = self.sess.run(None, {
            "tokens": np.array([[0, *tokens, 0]], dtype=np.int64),
            "style": np.asarray(style[0], dtype=np.float32).reshape(1, -1),
            "speed": np.array([speed], dtype=np.float32),
            "max_dur": np.array([MAX_SOUND], dtype=np.float32),
        })
        audio = np.asarray(audio, dtype=np.float32).ravel()
        dur = np.asarray(dur).ravel().astype(int)
        # tokens are [start, sounds..., end]; the last real sound is the last one that isn't a pause mark
        vocab = self.tts.tokenizer.vocab
        marks = set(" .,;:!?\u2026\u2014-\"'()")
        chars = [None] + [c for c in phonemes if c in vocab] + [None]  # one per token, like dur
        real = [i for i, c in enumerate(chars) if c is not None and c not in marks]
        last = real[-1] if real and len(chars) == len(dur) else len(dur) - 2
        first = 1
        a = max(0, dur[:first].sum() * FRAME - int(0.02 * SR))
        b = min(len(audio), dur[: last + 1].sum() * FRAME + int(0.04 * SR))
        return audio[a:b]


def voice_style(tts, spec):
    """'am_puck' or a blend like 'am_puck:0.7,am_michael:0.3', fixed to the STYLE_ROW style."""
    style, total = None, 0.0
    for part in spec.split(","):
        name, _, w = part.partition(":")
        w = float(w or 1)
        v = tts.get_voice_style(name.strip()) * w
        style = v if style is None else style + v
        total += w
    style = style / total
    return np.repeat(style[STYLE_ROW:STYLE_ROW + 1], len(style), axis=0).astype(np.float32)


def envelope(x, hop):
    n = len(x) // hop
    return np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1) + 1e-12)


def trim(x, thr=0.012):
    """Rough cut to the loud part, used before a group is split at its pauses."""
    loud = np.where(np.abs(x) > thr)[0]
    if len(loud) == 0:
        return x
    return x[max(0, loud[0] - int(0.02 * SR)): loud[-1] + int(0.06 * SR)]


def words_only(x):
    """Keep the words and nothing else. The voice often ends a line with a short inhale or a breathy
    "huh" (and sometimes breathes before one), which the polish makes easy to hear as a gasp after
    every phrase. check_audio.words_and_breaths finds the words by their vowels, with the consonants
    that belong to them; this cuts to them and silences any breath between them, with short fades."""
    words, breaths = check_audio.words_and_breaths(x)
    if not words:
        return x
    x = x.copy()
    ramp = int(0.01 * SR)
    for a, b in breaths:
        if words[0][0] < a and b < words[-1][1]:
            g = np.zeros(b - a, dtype=np.float32)
            r = min(ramp, (b - a) // 2)
            if r:
                g[:r] = np.linspace(1, 0, r)
                g[-r:] = np.linspace(0, 1, r)
            x[a:b] *= g
    return x[max(0, words[0][0] - int(0.02 * SR)): words[-1][1] + int(0.03 * SR)]


def fade(x, a=FADE_IN, b=FADE_OUT):
    x = x.copy()
    na, nb = min(int(a * SR), len(x) // 2), min(int(b * SR), len(x) // 2)
    if na:  # raised-cosine: starts very gently, so a word that begins on a loud vowel can't click
        x[:na] *= (0.5 - 0.5 * np.cos(np.linspace(0, np.pi, na))).astype(np.float32)
    if nb:
        x[-nb:] *= np.linspace(1, 0, nb, dtype=np.float32)
    return x


def phoneme_count(tts, text):
    sounds = tts.tokenizer.phonemize(text, "en-us")
    return max(1, len(re.sub(r"[\s\u02c8\u02cc\u02d0.,;:!?\u2026\u2014\-\"'()]", "", sounds)))


def groups_of(tts, segs):
    """Pieces of a beat to speak in one go: a piece too short to say cleanly joins its neighbour."""
    groups = [[seg] for seg in segs]
    i = 0
    while len(groups) > 1 and i < len(groups):
        if phoneme_count(tts, " ".join(w for seg in groups[i] for w in seg)) < MIN_PHONEMES:
            j = i + 1 if i + 1 < len(groups) else i - 1
            a, b = sorted((i, j))
            groups[a:b + 1] = [groups[a] + groups[b]]
            i = a
        else:
            i += 1
    return groups


def spoken_text(group):
    """What the voice is given for a group: a "..." between pieces becomes a comma (or is dropped after
    ? and !), because the long pause is added afterwards and the voice reads "..." as an ending."""
    words = []
    for i, seg in enumerate(group):
        seg = list(seg)
        if i < len(group) - 1:
            m = re.match(r"^(.*?)(\.\.\.|\u2026)([\"')]*)$", seg[-1])
            if m:
                core = m.group(1)
                seg[-1] = core + ("" if re.search(r"[.?!,]$", core) else ",") + m.group(3)
        words += seg
    return " ".join(words)


def split_group(audio, group):
    """Cut a group spoken in one go back into its pieces, at the pauses between them."""
    if len(group) == 1:
        return [audio]
    lengths = [len(seg) for seg in group]
    letters = [sum(len(bare(w)) + 1 for w in seg) for seg in group]
    spans = cut_points(audio, lengths, letters)
    env = envelope(audio, int(0.01 * SR))
    pieces, prev = [], 0
    for (_, end), (start, _) in zip(spans, spans[1:]):
        mid = (end + start) / 2
        if start - end < 0.05:  # no clear pause: cut at the quietest 10 ms nearby
            lo = max(1, int((mid - 0.12) / 0.01))
            hi = max(lo + 1, min(len(env) - 1, int((mid + 0.12) / 0.01)))
            mid = (lo + int(np.argmin(env[lo:hi])) + 0.5) * 0.01
        cut = int(mid * SR)
        pieces.append(audio[prev:cut])
        prev = cut
    pieces.append(audio[prev:])
    return pieces


def cut_points(x, lengths, weights=None):
    """Where each phrase starts and ends inside one spoken beat, from the pauses in the audio."""
    hop = int(0.01 * SR)
    env = envelope(x, hop)
    quiet = env < max(env.max() * 0.06, 1e-4)
    # silent runs of at least 50 ms: (start, end) in seconds
    runs, i = [], 0
    while i < len(quiet):
        if quiet[i]:
            j = i
            while j < len(quiet) and quiet[j]:
                j += 1
            if j - i >= 5 and i > 0 and j < len(quiet):
                runs.append((i * 0.01, j * 0.01))
            i = j
        else:
            i += 1
    dur = len(x) / SR
    weights = weights or lengths
    total = sum(weights)
    bounds, prev, acc = [], 0.0, 0
    for n in weights[:-1]:
        acc += n
        want = dur * acc / total
        cands = [r for r in runs if r[0] > prev + 0.1]
        if cands:
            r = min(cands, key=lambda r: abs((r[0] + r[1]) / 2 - want))
            if abs((r[0] + r[1]) / 2 - want) < dur * 0.25:
                bounds.append(r)
                prev = r[1]
                continue
        bounds.append((want, want))
        prev = want
    starts = [0.0] + [b[1] for b in bounds]
    ends = [b[0] for b in bounds] + [dur]
    return list(zip(starts, ends))


# ---- light polish: all in numpy, no extra installs ----

def biquad(x, kind, f, q=0.707, gain_db=0.0):
    a_ = 10 ** (gain_db / 40)
    w = 2 * np.pi * f / SR
    cw, sw = np.cos(w), np.sin(w)
    al = sw / (2 * q)
    if kind == "highpass":
        b = [(1 + cw) / 2, -(1 + cw), (1 + cw) / 2]
        a = [1 + al, -2 * cw, 1 - al]
    else:  # peak
        b = [1 + al * a_, -2 * cw, 1 - al * a_]
        a = [1 + al / a_, -2 * cw, 1 - al / a_]
    b = [v / a[0] for v in b]
    a = [v / a[0] for v in a]
    y = np.zeros_like(x)
    x1 = x2 = y1 = y2 = 0.0
    for n, xn in enumerate(x.tolist()):
        yn = b[0] * xn + b[1] * x1 + b[2] * x2 - a[1] * y1 - a[2] * y2
        x2, x1, y2, y1 = x1, xn, y1, yn
        y[n] = yn
    return y


def compress(x, thr_db=-22.0, ratio=2.5, attack=0.005, release=0.08):
    hop = int(0.005 * SR)
    env = envelope(x, hop)
    level = 20 * np.log10(env + 1e-9)
    over = np.maximum(0, level - thr_db)
    gain_db = -over * (1 - 1 / ratio)
    smooth = np.zeros_like(gain_db)
    g = 0.0
    ka, kr = np.exp(-hop / SR / attack), np.exp(-hop / SR / release)
    for i, t in enumerate(gain_db):
        k = ka if t < g else kr
        g = k * g + (1 - k) * t
        smooth[i] = g
    gains = np.repeat(10 ** (smooth / 20), hop)
    gains = np.concatenate([gains, np.full(len(x) - len(gains), gains[-1] if len(gains) else 1.0)])
    return x * gains


def room(x, size=0.28, wet=0.07):
    rng = np.random.default_rng(7)
    n = int(size * SR)
    t = np.arange(n) / SR
    ir = rng.standard_normal(n) * np.exp(-t / (size / 6.9))
    ir[: int(0.008 * SR)] = 0  # first reflection after 8 ms
    ir = np.convolve(ir, np.ones(6) / 6, mode="same")  # soften the tail
    ir /= np.sqrt((ir ** 2).sum())
    m = len(x) + n
    nfft = 1 << (m - 1).bit_length()
    tail = np.fft.irfft(np.fft.rfft(x, nfft) * np.fft.rfft(ir, nfft), nfft)[: len(x)]
    return x + wet * tail


def polish(x):
    x = biquad(x, "highpass", 75)
    x = biquad(x, "peak", 250, 1.0, -1.5)  # less boxiness
    x = biquad(x, "peak", 3500, 0.9, 2.0)  # presence: words cut through music and phone speakers
    x = compress(x)
    x = room(x)
    return x


def british_words(story):
    """British spellings in what viewers hear or read (src/town/us-english.json): the channel is for a US audience."""
    with open(os.path.join(STUDIO, "src", "town", "us-english.json"), encoding="utf-8") as fh:
        us = json.load(fh)["words"]
    texts = [story.get("title", "")] + [b.get(k, "") for b in story["beats"] for k in ("text", "say", "title")]
    return sorted({w for t in texts for w in re.findall(r"[A-Za-z]+", t or "") if w.lower() in us})


def main():
    sid = sys.argv[1]
    with open(os.path.join(STUDIO, "src", "town", "stories", f"{sid}.json"), encoding="utf-8") as fh:
        story = json.load(fh)
    uk = british_words(story)
    if uk:
        sys.exit(f"{sid}: British English ({', '.join(uk)}). The channel is for a US audience; run: npm run story -- fix {sid}")
    global BEAT_GAP, SENTENCE_PAUSE, DOTS_PAUSE, TAIL
    reel = story.get("style") == "reel"
    if reel:
        BEAT_GAP, SENTENCE_PAUSE, DOTS_PAUSE, TAIL = (REEL_PACE[k] for k in ("BEAT_GAP", "SENTENCE_PAUSE", "DOTS_PAUSE", "TAIL"))
    voice = story.get("voice", "am_puck")
    speed = float(story.get("speed", 1.0))
    out_dir = os.path.join(STUDIO, "public", "town", sid)
    os.makedirs(out_dir, exist_ok=True)

    tts = Kokoro(os.path.join(MODELS, "kokoro-v1.0.onnx"), os.path.join(MODELS, "voices-v1.0.bin"))
    voice_model = Voice(tts)
    style = voice_style(tts, voice)
    track = [np.zeros(int(LEAD_IN * SR), dtype=np.float32)]
    t = LEAD_IN
    beats, words, chunk_id, problems = [], [], 0, []
    for bi, beat in enumerate(story["beats"]):
        shown = tokens(beat["text"])
        # Gold words: each entry is a word or a few words in a row ("fishing hook"), marked where they appear together.
        gold_at = set()
        bw = [bare(w) for w in shown]
        for g in beat.get("gold", []):
            gw = [bare(w) for w in g.split()]
            hits = [i for i in range(len(bw) - len(gw) + 1) if bw[i:i + len(gw)] == gw]
            if not hits:
                sys.exit(f'beat {bi + 1}: gold "{g}" is not in the text')
            for i in hits:
                gold_at.update(range(i, i + len(gw)))
        said = tokens(beat.get("say", beat["text"]))
        if [bare(w) for w in shown] != [bare(w) for w in said]:
            sys.exit(f"beat {bi + 1}: \"say\" must have the same words as \"text\", only punctuation may differ")
        pause = float(beat.get("pause", 0))
        if pause:
            track.append(np.zeros(int(pause * SR), dtype=np.float32))
            t += pause
        start = 0.0 if bi == 0 else t - pause
        # Speak each sentence whole (keeps its natural rise and fall) and set the pauses between
        # sentences ourselves: the voice barely pauses on its own. "..." gets a longer, comic pause.
        pace = speed * float(beat.get("speed", 1.0))
        spoken = []
        for group in groups_of(tts, sentences(said)):
            text = spoken_text(group)
            audio = trim(voice_model.speak(text, style, pace))
            n = phoneme_count(tts, text)
            if n < MIN_PHONEMES:
                problems.append(f'beat {bi + 1}: "{text}" is too short for the voice to say cleanly ({n} sounds, '
                                f'at least {MIN_PHONEMES}). Give the line a few more words.')
            for seg, piece in zip(group, split_group(audio, group)):
                spoken.append((seg, fade(words_only(piece))))
        k = 0
        parts = []
        for seg, audio in spoken:
            sw = said[k:k + len(seg)]
            lengths = phrase_lengths(sw)
            letters, j = [], 0
            for n in lengths:
                letters.append(sum(len(bare(w)) + 1 for w in sw[j:j + n]))
                j += n
            seg_t = t + sum(len(p) for p in parts) / SR
            j = 0
            for (a, b), n in zip(cut_points(audio, lengths, letters), lengths):
                ph_shown = shown[k + j:k + j + n]
                weights = [len(bare(w)) + 1.5 for w in ph_shown]
                total = sum(weights)
                cursor = seg_t + a
                spans = []
                for w, wt in zip(ph_shown, weights):
                    wd = (b - a) * wt / total
                    spans.append((cursor, cursor + wd, w))
                    cursor += wd
                # Caption lines never cross a phrase boundary.
                i = 0
                for line in chunks(ph_shown, reel):
                    for _ in line:
                        s0, s1, w = spans[i]
                        entry = {"start": round(s0, 3), "end": round(s1, 3), "word": w, "chunk": chunk_id}
                        if k + j + i in gold_at:
                            entry["gold"] = True
                        words.append(entry)
                        i += 1
                    chunk_id += 1
                j += n
            parts.append(audio)
            k += len(seg)
            if k < len(said):
                gap = DOTS_PAUSE if re.search(r"(\.\.\.|\u2026)\W*$", seg[-1]) else SENTENCE_PAUSE
                parts.append(np.zeros(int(gap * SR), dtype=np.float32))
        audio = np.concatenate(parts)
        track.append(audio)
        t += len(audio) / SR
        track.append(np.zeros(int(BEAT_GAP * SR), dtype=np.float32))
        t += BEAT_GAP
        beats.append({"start": round(start, 3), "end": round(t, 3)})
    track.append(np.zeros(int(TAIL * SR), dtype=np.float32))
    t += TAIL
    beats[-1]["end"] = round(t, 3)

    if problems:
        sys.exit("\n".join(problems))
    audio = np.concatenate(track).astype(np.float64)
    audio = polish(audio)
    peak = float(np.max(np.abs(audio))) or 1.0
    audio = (audio * (0.89 / peak)).astype(np.float32)  # about -1 dBFS
    sf.write(os.path.join(out_dir, "voice.wav"), audio, SR)
    timing = {"fps": FPS, "duration": round(t, 3), "beats": beats, "words": words}
    with open(os.path.join(out_dir, "timing.json"), "w", encoding="utf-8") as fh:
        json.dump(timing, fh, indent=1, ensure_ascii=False)
    print(f"{sid}: {len(beats)} beats, {t:.1f}s, {len(words)} words, voice {voice}")
    # The polish's room and the voice itself leave a breathy tail on many phrase ends: cut every one.
    voice_path = os.path.join(out_dir, "voice.wav")
    if not os.environ.get("NO_CUT_TAILS"):
        subprocess.run([sys.executable, os.path.join(HERE, "cut_tails.py"), sid, voice_path], check=True)
    for script in ("check_audio.py", "cut_tails.py"):
        args = [voice_path] if script == "check_audio.py" else [sid, voice_path, "--check"]
        check = subprocess.run([sys.executable, os.path.join(HERE, script), *args])
        if check.returncode:
            sys.exit("SOUND: the voice track has a fault (see above); fix it before rendering.")
    if t > 59:
        print("WARNING: longer than 59 seconds, too long for a Short. Cut some beats.")


if __name__ == "__main__":
    main()
