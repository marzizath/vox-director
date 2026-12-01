#!/usr/bin/env python3
"""Smoke test: render the first ~20 seconds of Brain vs Wallet Ep4 with dialogue, on this machine.

    cd ~/Videos/brain-vs-wallet/ep4-engine
    python3 smoke_test_ep4.py ~/Videos/brain-vs-wallet/smoke [--seconds 20] [--shots name ...]

Checks in one go: Python packages, fonts, character art, mouth sets, voice lines, Seedance clip
frames (pass --shots with a clip shot to include one), the encoder and parallel drawing.
Writes smoke.mp4 and prints how long it took plus a rough estimate for the full episode.
"""
import argparse
import subprocess
import sys
import time
from multiprocessing import get_context
from pathlib import Path

import numpy as np
import soundfile as sf

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
import venc  # noqa: E402
import ep4  # noqa: E402
import ep4_core as C  # noqa: E402


def _render(i):
    return ep4.render_shot(i)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--seconds", type=float, default=20.0)
    ap.add_argument("--shots", nargs="*", help="shot function names to render instead of the opening")
    a = ap.parse_args()
    out = Path(a.out).expanduser().resolve()
    out.mkdir(parents=True, exist_ok=True)
    ep4.OUT = out

    S = ep4.S
    if a.shots:
        idx = [i for i, s in enumerate(S) if any(s[2].__name__.startswith(n) for n in a.shots)]
    else:
        idx = []
        for i, s in enumerate(S):
            idx.append(i)
            if s[1] >= a.seconds:
                break
    if not idx:
        sys.exit("no shots matched")
    frames = sum(round(S[i][1] * C.FPS) - round(S[i][0] * C.FPS) for i in idx)
    print(f"encoder : {' '.join(venc.args(19))}")
    print(f"workers : {venc.workers()}   shots: {len(idx)}   frames: {frames}")

    t0 = time.time()
    with get_context("fork").Pool(min(venc.workers(), len(idx))) as p:
        parts = p.map(_render, idx)
    dt = time.time() - t0
    with open(out / "smoke_concat.txt", "w") as f:
        for pth in parts:
            f.write(f"file '{pth}'\n")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-f", "concat", "-safe", "0", "-i", str(out / "smoke_concat.txt"),
                    "-c", "copy", str(out / "smoke_video.mp4")], check=True)

    # dialogue only (music/SFX need the whole timeline): drop each line at its spot
    SR = 48000
    segs = [(S[i][0], S[i][1]) for i in idx]
    total = sum(b - a_ for a_, b in segs)
    mix = np.zeros(int(SR * total) + SR, dtype=np.float32)
    off = 0.0
    for a_, b in segs:
        for name, t in C.DIALOG:
            if a_ <= t < b:
                w, sr = sf.read(str(C.LDIR / f"{name}.wav"), dtype="float32", always_2d=True)
                w = w.mean(axis=1)
                if sr != SR:
                    w = np.interp(np.arange(int(len(w) * SR / sr)) * sr / SR, np.arange(len(w)), w).astype(np.float32)
                k = int((off + t - a_) * SR)
                mix[k:k + len(w)] += w[: len(mix) - k]
        off += b - a_
    sf.write(str(out / "smoke_dialog.wav"), mix, SR)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", str(out / "smoke_video.mp4"), "-i", str(out / "smoke_dialog.wav"),
                    "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-shortest", str(out / "smoke.mp4")], check=True)

    fps = frames / dt
    full = round(C.TOTAL * C.FPS)
    print(f"\nOK  {out / 'smoke.mp4'}  ({total:.1f} s of video)")
    print(f"drew {frames} frames in {dt:.1f} s = {fps:.1f} frames/s")
    print(f"full Ep4 ({C.TOTAL / 60:.1f} min, {full} frames) would take about {full / fps / 60:.0f} min at this speed")


if __name__ == "__main__":
    main()
