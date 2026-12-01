#!/usr/bin/env python3
"""Make one Seedance image-to-video clip on BytePlus (ModelArk), from a still drawn by our engine.

    python3 seedance_clip.py <first_frame.png> "<what moves>" <out.mp4> [--model 2.0|2.5|mini] [--res 720p|1080p]
                            [--dur 5] [--last last_frame.png] [--yes]

The API key is read from BYTEPLUS_API_KEY or ARK_API_KEY, else from ~/Videos/brain-vs-wallet/ark_key.txt
(copy ark_key.txt.example to ark_key.txt and paste the key; that file never goes into git).

It prints the cost first and asks before spending, and always refuses above $3 unless --yes is given
(Marzook's rule: OK first for anything over $3). The anti-drift GUARD text is always appended.
"""
import argparse
import base64
import os
import subprocess
import sys
import time
from pathlib import Path

import requests

BASE = "https://ark.ap-southeast.bytepluses.com/api/v3"
MODELS = {"2.5": "dreamina-seedance-2-5-260628", "2.0": "dreamina-seedance-2-0-260128",
          "mini": "dreamina-seedance-2-0-mini-260615", "1.5": "seedance-1-5-pro-251215"}
# USD per million tokens, image-to-video without video input (price list of 11 Nov 2026)
PRICE = {"2.5": 10.7, "2.0": 7.0, "mini": 7.0, "1.5": 7.0}
TOKENS_5S = {"720p": 108_900, "1080p": 245_025, "480p": 48_400}
GUARD = ("Each person stays in exactly the same spot and the same size the whole time; nobody walks toward the camera. "
         "Locked static camera, no zoom, no pan. Only the movements described happen. Do NOT add, remove, duplicate or "
         "morph any person, hand or object. Keep the flat 2D cartoon sticker style with the white outline, colours, faces "
         "and background exactly as the image. No text appears.")


def key():
    for k in ("BYTEPLUS_API_KEY", "ARK_API_KEY"):
        if os.environ.get(k):
            return os.environ[k].strip()
    f = Path(os.environ.get("BVW_ROOT", Path.home() / "Videos" / "brain-vs-wallet")).expanduser() / "ark_key.txt"
    if f.exists():
        for line in f.read_text().splitlines():
            line = line.strip()
            if line and not line.startswith("#"):
                v = line.split("=", 1)[-1].strip()
                if v and "PUT-YOUR-KEY" not in v:
                    return v
    sys.exit(f"No API key. Put it in {f} (see ark_key.txt.example) or export BYTEPLUS_API_KEY.")


def b64(p):
    return "data:image/png;base64," + base64.b64encode(Path(p).read_bytes()).decode()


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("image")
    ap.add_argument("prompt")
    ap.add_argument("out")
    ap.add_argument("--model", default="2.0", choices=MODELS)
    ap.add_argument("--res", default="720p", choices=TOKENS_5S)
    ap.add_argument("--dur", type=int, default=5)
    ap.add_argument("--last", help="optional last frame (works on 2.0)")
    ap.add_argument("--yes", action="store_true", help="skip the cost question")
    a = ap.parse_args()

    cost = TOKENS_5S[a.res] * a.dur / 5 * PRICE[a.model] / 1e6
    print(f"Seedance {a.model} {a.res} {a.dur}s: about ${cost:.2f}")
    if cost > 3 and not a.yes:
        sys.exit("Over $3: get Marzook's OK first, then re-run with --yes.")
    if not a.yes and input("Spend it? [y/N] ").strip().lower() != "y":
        sys.exit("cancelled, nothing spent")

    H = {"Authorization": f"Bearer {key()}", "Content-Type": "application/json"}
    content = [{"type": "text", "text": f"{a.prompt} {GUARD} --resolution {a.res} --duration {a.dur}"},
               {"type": "image_url", "image_url": {"url": b64(a.image)}}]
    if a.last:
        content[1]["role"] = "first_frame"
        content.append({"type": "image_url", "image_url": {"url": b64(a.last)}, "role": "last_frame"})
    r = requests.post(f"{BASE}/contents/generations/tasks", headers=H,
                      json={"model": MODELS[a.model], "content": content}, timeout=120)
    if not r.ok:
        sys.exit(f"{r.status_code} {r.text[:400]}")
    tid = r.json()["id"]
    print("task", tid)
    t0 = time.time()
    while time.time() - t0 < 1500:
        time.sleep(10)
        j = requests.get(f"{BASE}/contents/generations/tasks/{tid}", headers=H, timeout=60).json()
        st = j.get("status")
        if st == "succeeded":
            Path(a.out).parent.mkdir(parents=True, exist_ok=True)
            subprocess.run(["curl", "-sSL", "--retry", "3", "-o", a.out, j["content"]["video_url"]], check=True)
            print("saved", a.out, "usage", j.get("usage"))
            print("Engine frames: ffmpeg -i", a.out, "-vf fps=30 -q:v 2 <engine>/clips/<name>/%04d.jpg")
            return
        if st in ("failed", "cancelled", "expired"):
            sys.exit(f"{st}: {j.get('error')}")
        print(" ", st, int(time.time() - t0), "s")
    sys.exit("timed out; check the task later in the BytePlus console")


if __name__ == "__main__":
    main()
