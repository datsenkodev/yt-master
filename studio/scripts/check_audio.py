#!/usr/bin/env python3
"""Listen for sound faults in a voice track or a finished video.

    ../.venv-media/bin/python scripts/check_audio.py public/town/town1/voice.wav
    ../.venv-media/bin/python scripts/check_audio.py out/town1.mp4
    ../.venv-media/bin/python scripts/check_audio.py out/reel1.mp4 --music   (a video with a music bed)

Exits 1 when a video has no audio track, isn't AAC, or is too quiet to hear (QUIET_DB), and says
where (in seconds) when it finds any of these:
  - clipping: samples at full scale, which crackle;
  - hard starts or stops: sound jumping in or out of silence with no fade, which clicks;
  - dropouts: a few milliseconds of dead silence in the middle of speech;
  - breaths and gasps: sound in the pauses that is not part of a word. The synthetic voice often
    ends a line with a short inhale or a breathy "huh", and the compression and room in the polish
    make it easy to hear. Words are found by their vowels (loud, voiced sound); a consonant right
    after a word (the t of "stopped") or right before one (the s of "Street") belongs to the word;
    anything else louder than SOUND dB below the voice is a breath. town_voice.py cuts these out
    with the same rule (see words_and_breaths), so the check and the fix can't disagree.
town_voice.py runs it on every voice track it writes, and render.mjs on every video it renders.

There is no general spike detector: the synthetic voice has sharp edges of its own that would trip it.
Our own edits (cuts, joins, pauses) are where clicks come from, and those are the hard starts and stops.
An extra "uh" glued to the end of a word can't be told apart from the word by this check; the voice
step prevents that kind instead (see MIN_PHONEMES in town_voice.py).
"""
import subprocess, sys
import numpy as np

SR = 24000
SILENT = 0.0005  # RMS of a 10 ms window that counts as silence
LOUD = 0.03  # a sample this big right next to silence means a hard edge
EDGE = int(0.002 * SR)  # how quickly sound may appear or vanish around silence
DEAD = 1e-5  # digital silence


def load(path):
    if path.lower().endswith(".wav"):
        import soundfile as sf
        x, sr = sf.read(path, always_2d=True)
        x = x.mean(axis=1)
        if sr != SR:
            x = np.interp(np.arange(0, len(x), sr / SR), np.arange(len(x)), x)
        return x.astype(np.float64)
    # Average the channels. ffmpeg's own stereo-to-mono ("-ac 1") adds them at -3 dB each, which
    # lifts a stereo mix with music 3 dB and reads as clipping that isn't there.
    raw = subprocess.run(["ffmpeg", "-loglevel", "error", "-i", path, "-vn", "-af", "pan=mono|c0=0.5*c0+0.5*c1", "-ar", str(SR), "-f", "f32le", "-"],
                         capture_output=True, check=True).stdout
    return np.frombuffer(raw, dtype=np.float32).astype(np.float64)


def runs(mask):
    """(start, end) index pairs of the True runs in a boolean array."""
    d = np.diff(np.concatenate([[0], mask.astype(np.int8), [0]]))
    return list(zip(np.where(d == 1)[0], np.where(d == -1)[0]))


# Breaths: levels in dB below the voice's own level (the 95th percentile of 10 ms frames), times in 10 ms frames.
HOP = int(0.01 * SR)
SOUND = 34  # quieter than this is silence
VOWEL = 10  # a vowel is at least this loud, and voiced
VOICED_ZCR = 1500  # zero crossings per second; breath and hiss cross far more often
NEAR = 8  # a consonant within 80 ms of a word belongs to it...
RELEASE = 8  # ...for up to 80 ms after the word (the burst of a final t, d or k)
ONSET = 15  # ...or up to 150 ms before it (an s, th or f leading in)
PAUSE = 25  # words closer than 250 ms are one phrase; between phrases is a pause


def highpass(x, f=100.0):
    n = 1 << max(1, (len(x) - 1).bit_length())
    spec = np.fft.rfft(x, n)
    spec[np.fft.rfftfreq(n, 1 / SR) < f] = 0  # the voice drifts and hums below 100 Hz
    return np.fft.irfft(spec, n)[:len(x)]


def frame_levels(x):
    y = highpass(np.asarray(x, dtype=np.float64))
    n = len(y) // HOP
    fr = y[: n * HOP].reshape(n, HOP)
    db = 20 * np.log10(np.sqrt((fr ** 2).mean(axis=1)) + 1e-9)
    # The high-pass above is done in one FFT over the whole track, and it rings: a few hundred
    # milliseconds of digital silence after a word read as sound 30 dB down, and were reported as a
    # breath where there was nothing at all. A frame is never louder than it is before filtering.
    raw = np.asarray(x, dtype=np.float64)[: n * HOP].reshape(n, HOP)
    db = np.minimum(db, 20 * np.log10(np.sqrt((raw ** 2).mean(axis=1)) + 1e-9))
    zcr = (np.abs(np.diff(np.sign(fr), axis=1)) > 0).sum(axis=1) / HOP * SR / 2
    return db, zcr


CORE = 24  # the body of a word is at most this far below the voice; quieter sound after the last one is a tail
BURST_ZCR = 2000  # a final t, k or p releases as a short burst of noise (very many zero crossings)
TAIL_NOISE = 44  # check: hiss after a phrase (breath, "huh") louder than this below the voice is a gasp
TAIL_ZCR = 1000


def phrase_end(db, zcr, ref, s, e, release=RELEASE):
    """Frame where a phrase really ends. The sound blob of the last word often runs on into a breathy
    "huh", a creaky "uh" or an exhale that never drops far enough to split it off (the "fishing",
    "hook" and "bakery" gasps). So the word ends at its last loud frame (CORE dB below the voice), plus
    a final consonant burst (t, k, p) if one follows right away; whatever follows is not the word.
    `release` beyond RELEASE adds slack frames (the check allows for the room and codec smear)."""
    loud = np.where(db[s:e] >= ref - CORE)[0]
    end = s + (loud[-1] + 1 if len(loud) else e - s)
    k = end
    while k < min(len(db), end + NEAR) and db[k] < ref - CORE:
        k += 1
    if k < len(db) and k < end + NEAR and zcr[k] >= BURST_ZCR:
        j = k
        while j < min(len(db), k + 8) and db[j] >= ref - CORE:
            j += 1
        end = j
    return min(len(db), end + max(0, release - RELEASE) + 2)


def words_and_breaths(x, release=RELEASE, shortest=3):
    """Spans (start, end) in samples of the words in x, and of the breaths and gasps between and around them."""
    db, zcr = frame_levels(x)
    if not (db > -80).any():
        return [], []
    ref = np.percentile(db[db > -80], 95)
    sound = db > ref - SOUND
    blobs = runs(sound)
    vowels = [(a, b) for a, b in blobs if db[a:b].max() >= ref - VOWEL and np.median(zcr[a:b]) < VOICED_ZCR]
    if not vowels:
        return [(0, len(x))], []
    phrases = [list(vowels[0])]
    for a, b in vowels[1:]:
        if a - phrases[-1][1] < PAUSE:
            phrases[-1][1] = b
        else:
            phrases.append([a, b])
    keep = np.zeros(len(db), dtype=bool)
    words = []
    for s, e in phrases:
        s0 = s
        e = phrase_end(db, zcr, ref, s, e, release)
        for a, b in reversed(blobs):  # a consonant leading into it
            if b <= s0 and s - b <= NEAR and b > s0 - 2 * ONSET:
                s = max(a, min(s, b - ONSET))
        keep[s:e] = True
        words.append((s * HOP, e * HOP))
    hiss = (db > ref - TAIL_NOISE) & (zcr > TAIL_ZCR)
    breaths = [(a * HOP, b * HOP) for a, b in runs((sound | hiss) & ~keep) if b - a >= shortest]
    return words, breaths


def problems(x, music=False):
    found = []
    t = lambda i: round(float(i) / SR, 2)

    clipped = np.where(np.abs(x) >= 0.995)[0]
    if len(clipped):
        found.append(("clipping", sorted({t(i) for i in clipped})[:8]))

    hop = int(0.01 * SR)
    n = len(x) // hop
    rms = np.sqrt((x[: n * hop].reshape(n, hop) ** 2).mean(axis=1))
    quiet = rms < SILENT
    edges = []
    for k in range(1, n - 1):
        if quiet[k - 1] and not quiet[k]:  # sound starts
            i = k * hop
            # walk to the first sample above the noise, then the next 2 ms must rise gently
            nz = np.where(np.abs(x[i - hop:i + hop]) > SILENT * 4)[0]
            j = i - hop + (nz[0] if len(nz) else hop)
            if np.abs(x[j:j + EDGE]).max(initial=0) > LOUD:
                edges.append(t(j))
        if not quiet[k - 1] and quiet[k]:  # sound stops
            i = k * hop
            nz = np.where(np.abs(x[i - hop:i + hop]) > SILENT * 4)[0]
            j = i - hop + (nz[-1] if len(nz) else hop)
            if np.abs(x[max(0, j - EDGE):j + 1]).max(initial=0) > LOUD:
                edges.append(t(j))
    if edges:
        found.append(("hard start or stop (click)", edges[:8]))

    if music:
        # A video with a music bed: the voice track itself was checked for dropouts and breaths when it
        # was made (town_voice.py), and the music fills every pause, so only clipping and clicks apply here.
        return found

    dead = np.abs(x) < DEAD
    gaps = []
    for a, b in runs(dead):
        if int(0.003 * SR) <= b - a <= int(0.04 * SR):
            before = x[max(0, a - 2 * hop):a]
            after = x[b:b + 2 * hop]
            if len(before) and len(after) and np.sqrt((before ** 2).mean()) > 0.02 and np.sqrt((after ** 2).mean()) > 0.02:
                gaps.append(t(a))
    if gaps:
        found.append(("dropout inside speech", gaps[:8]))

    # A little more room than the voice step cuts to: the room, the compression and the video's audio
    # codec smear the end of a word (the long t of "Street") a few milliseconds further.
    _, breaths = words_and_breaths(x, release=RELEASE + 4, shortest=4)
    if breaths:
        found.append(("breath or gasp between phrases", [t(a) for a, _ in breaths][:8] + (["..."] if len(breaths) > 8 else [])))

    return found


QUIET_DB = -30.0  # a finished video whose sound is quieter than this on average is as good as silent


def has_audio_stream(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-select_streams", "a", "-show_entries", "stream=codec_name",
                          "-of", "csv=p=0", path], capture_output=True, text=True).stdout.split()
    return out


def main():
    path = next(a for a in sys.argv[1:] if not a.startswith("--"))
    if not path.lower().endswith(".wav"):
        codecs = has_audio_stream(path)
        if not codecs:
            print(f"{path}: NO SOUND: the video has no audio track")
            sys.exit(1)
        if codecs[0] != "aac":
            print(f"{path}: the audio is {codecs[0]}, not AAC; phones and YouTube expect AAC")
            sys.exit(1)
    x = load(path)
    level = 20 * np.log10(np.sqrt((x ** 2).mean()) + 1e-12) if len(x) else -120.0
    if level < QUIET_DB:
        print(f"{path}: NO SOUND: the audio averages {level:.1f} dBFS, too quiet to hear (needs at least {QUIET_DB})")
        sys.exit(1)
    found = problems(x, music="--music" in sys.argv)
    if not found:
        print(f"{path}: sound OK")
        return
    for kind, where in found:
        print(f"{path}: {kind} at seconds {where}")
    sys.exit(1)


if __name__ == "__main__":
    main()
