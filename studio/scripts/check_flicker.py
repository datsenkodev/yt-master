#!/usr/bin/env python3
"""Find flicker in a rendered video: small areas that flash for one or two frames and come back.

    ../.venv-media/bin/python scripts/check_flicker.py out/town1.mp4

Smooth motion (walking, camera moves) changes pixels gradually, so a frame sits between its
neighbours. A flicker (z-fighting, shadow acne) makes a frame differ from both neighbours while
the neighbours match each other. Cuts between shots are skipped. Exits with code 1 if any
frame flickers, and saves a picture of the worst frames to out/flicker/ with the spots marked.
"""
import os, subprocess, sys
import numpy as np

W, H = 540, 960  # half size is enough to see a shoe flash
THRESH = 30  # brightness jump (0..255) that counts as a flash
MIN_PIXELS = 40  # flashing pixels (half size) before a frame is looked at closely
FLAG_PIXELS = 250  # flashing pixels (half size) that fail the check, about a 16x16 patch: above a
                   # hand or a dog's leg passing through a leg's shadow, which is normal shading
R = 10  # how far (pixels, half size) a part may move between frames; a foot near the camera moves fast
PATCH = 2  # compare 5x5 patches
MATCH = 10.0  # mean brightness difference for two patches to count as the same picture
SOLID = 5  # a flashing pixel counts only with this many flashing neighbours (of 8): a patch, not a thin edge
THICK = 5  # a flash must be at least this many pixels (half size) across, see thick()
CUT = 18.0  # mean frame change above this is a cut, not a flash


def frames(path):
    cmd = ["ffmpeg", "-loglevel", "error", "-i", path, "-vf", f"scale={W}:{H}", "-f", "rawvideo", "-pix_fmt", "rgb24", "-"]
    p = subprocess.Popen(cmd, stdout=subprocess.PIPE)
    size = W * H * 3
    while True:
        buf = p.stdout.read(size)
        if len(buf) < size:
            break
        yield np.frombuffer(buf, np.uint8).reshape(H, W, 3).astype(np.int16)
    p.wait()


def solid(mask):
    """Keep pixels inside flashing patches. A 1-pixel line along a moving edge is anti-aliasing, not flicker."""
    m = mask.astype(np.uint8)
    p = np.pad(m, 1)
    n = sum(p[1 + dy:1 + dy + m.shape[0], 1 + dx:1 + dx + m.shape[1]] for dy in (-1, 0, 1) for dx in (-1, 0, 1)) - m
    return mask & (n >= SOLID)


def shift_all(m, k, op):
    """Combine m with every shift of itself within k pixels (op=np.logical_and erodes, np.logical_or dilates)."""
    p = np.pad(m, k)
    out = m.copy()
    for dy in range(-k, k + 1):
        for dx in range(-k, k + 1):
            out = op(out, p[k + dy:k + dy + m.shape[0], k + dx:k + dx + m.shape[1]])
    return out


def thick(mask):
    """Keep only flashing areas at least THICK pixels across. A thin line that crawls as the camera
    moves (a paving joint, the edge under a sole) is anti-aliasing you can't see at full speed; a
    flash you can see covers an area."""
    k = THICK // 2
    core = shift_all(mask, k, np.logical_and)
    return mask & shift_all(core, k + 1, np.logical_or)


def gray(f):
    return (f[..., 0] * 0.299 + f[..., 1] * 0.587 + f[..., 2] * 0.114).astype(np.float32)


def moved(prev, cur, nxt, mask, limit=4000):
    """Drop flagged pixels that motion explains: the 5x5 patch around them in this frame is found,
    slightly shifted, in both the frame before and the frame after. A walking leg or a turning head
    passes this test; a z-fighting surface or a shadow that jumps does not."""
    ys, xs = np.nonzero(mask)
    if len(ys) == 0:
        return mask
    keep = np.zeros_like(mask)
    if len(ys) > limit:  # a big flash: a sample is enough to judge it
        pick = np.random.default_rng(0).choice(len(ys), limit, replace=False)
        ys, xs = ys[pick], xs[pick]
    pad = R + PATCH
    gp, gc, gn = (np.pad(gray(f), pad, mode="edge") for f in (prev, cur, nxt))
    offs = np.arange(-PATCH, PATCH + 1)
    py = ys[:, None, None] + pad + offs[None, :, None]
    px = xs[:, None, None] + pad + offs[None, None, :]
    here = gc[py, px]
    best_p = np.full(len(ys), np.inf, np.float32)
    best_n = np.full(len(ys), np.inf, np.float32)
    for dy in range(-R, R + 1):
        for dx in range(-R, R + 1):
            best_p = np.minimum(best_p, np.abs(gp[py + dy, px + dx] - here).mean(axis=(1, 2)))
            best_n = np.minimum(best_n, np.abs(gn[py + dy, px + dx] - here).mean(axis=(1, 2)))
    flick = (best_p > MATCH) | (best_n > MATCH)
    keep[ys[flick], xs[flick]] = True
    return keep


def main():
    path = sys.argv[1]
    fps = 30.0
    win = []  # last 4 frames
    bad = []
    for i, f in enumerate(frames(path)):
        win.append(f)
        if len(win) > 4:
            win.pop(0)
        if len(win) < 3:
            continue
        a, b, c = win[-3], win[-2], win[-1]
        dab = np.abs(b - a).max(axis=2)
        dbc = np.abs(c - b).max(axis=2)
        dac = np.abs(c - a).max(axis=2)
        if dab.mean() > CUT or dbc.mean() > CUT:
            continue  # a cut
        # One-frame flash: b differs from a and c, while a and c agree.
        flash = solid((np.minimum(dab, dbc) > THRESH) & (dac < THRESH / 2))
        if flash.sum() >= MIN_PIXELS:
            # Twice: thin slivers along moving edges (a shoe sole, a shadow line) drop out, patches stay.
            flash = solid(solid(moved(a, b, c, flash)))
        # Two-frame flash: a2 == d, b2 and c2 both differ from them (checked against a2 and d).
        if len(win) == 4:
            a2, b2, c2, d = win
            if np.abs(d - a2).max(axis=2).mean() < CUT and np.abs(b2 - a2).max(axis=2).mean() < CUT:
                d_ad = np.abs(d - a2).max(axis=2)
                m1 = np.minimum(np.abs(b2 - a2).max(axis=2), np.abs(c2 - d).max(axis=2))
                two = solid((m1 > THRESH) & (d_ad < THRESH / 2) & (np.abs(c2 - b2).max(axis=2) < THRESH))
                if two.sum() >= MIN_PIXELS:
                    flash |= solid(solid(moved(a2, b2, d, two)))
        flash = thick(flash)
        n = int(flash.sum())
        if n >= FLAG_PIXELS:
            bad.append((n, i - 1, b.astype(np.uint8), flash))
            if os.environ.get("FLICKER_DEBUG"): print(i - 1, n)
    if not bad:
        print(f"{path}: no flicker found")
        return 0
    bad.sort(key=lambda x: -x[0])
    out = os.path.join(os.path.dirname(os.path.abspath(path)), "flicker")
    os.makedirs(out, exist_ok=True)
    for n, fi, img, mask in bad[:6]:
        mark = img.copy()
        ys, xs = np.nonzero(mask)
        mark[ys, xs] = [255, 0, 255]
        p = subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-f", "rawvideo", "-pix_fmt", "rgb24", "-s", f"{W}x{H}", "-i", "-",
                            os.path.join(out, f"frame{fi:05d}.png")], input=mark.tobytes())
    frames_bad = sorted(fi for _, fi, _, _ in bad)
    secs = sorted({round(fi / fps, 1) for fi in frames_bad})
    print(f"{path}: flicker in {len(frames_bad)} frames, at seconds {secs[:40]}{' ...' if len(secs) > 40 else ''}")
    print(f"worst frames saved to {out} (flashing pixels in magenta)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
