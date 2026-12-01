"""Pick the H.264 encoder for ffmpeg: the Mac's hardware encoder when it works, else libx264.

    import venc
    cmd = ["ffmpeg", ..., *venc.args(crf=18), "-pix_fmt", "yuv420p", out]

On Apple Silicon this returns h264_videotoolbox (the media engine, frees the CPU for
drawing frames). Everywhere else, or when the hardware encoder fails a quick probe,
it returns libx264 with the same CRF the script asked for.

Override with the environment variable BVW_ENCODER:
    BVW_ENCODER=x264   always use libx264 (e.g. for a final YouTube master)
    BVW_ENCODER=vt     always use h264_videotoolbox (skip the probe)
"""
import os
import subprocess
import sys

_CHOICE = []


def _x264(crf, preset):
    return ["-c:v", "libx264", "-preset", preset, "-crf", str(crf)]


def _vt_variants(crf):
    # -q:v is VideoToolbox's constant-quality mode (Apple Silicon). Map CRF 18-20 to ~70-64.
    q = max(40, min(85, int(round(70 - (crf - 18) * 3))))
    return [["-c:v", "h264_videotoolbox", "-q:v", str(q), "-profile:v", "high"],
            ["-c:v", "h264_videotoolbox", "-b:v", "20M", "-maxrate", "30M", "-profile:v", "high"]]


def _probe(a):
    try:
        r = subprocess.run(["ffmpeg", "-v", "error", "-f", "lavfi", "-i", "color=c=red:s=256x256:d=0.2",
                            *a, "-pix_fmt", "yuv420p", "-f", "null", "-"], capture_output=True, timeout=30)
        return r.returncode == 0
    except Exception:
        return False


def encoder_name(crf=23):
    return args(crf)[1]


def args(crf=23, preset="medium"):
    """ffmpeg video-codec arguments (without -pix_fmt)."""
    want = os.environ.get("BVW_ENCODER", "auto").lower()
    if want in ("x264", "libx264", "cpu"):
        return _x264(crf, preset)
    if not _CHOICE:
        pick = None
        if want in ("vt", "videotoolbox", "gpu"):
            pick = _vt_variants(18)[0]
        elif sys.platform == "darwin":
            for v in _vt_variants(18):
                if _probe(v):
                    pick = v
                    break
        _CHOICE.append(pick)
    if _CHOICE[0] is None:
        return _x264(crf, preset)
    if "-q:v" in _CHOICE[0]:
        return _vt_variants(crf)[0]
    return list(_CHOICE[0])


def workers(default=4):
    """How many shots to draw in parallel: leave 2 cores free, cap at 10 (RAM)."""
    env = os.environ.get("BVW_WORKERS")
    if env:
        return max(1, int(env))
    n = os.cpu_count() or default
    return max(default, min(10, n - 2))


if __name__ == "__main__":
    print("encoder args:", " ".join(args(18)))
    print("parallel workers:", workers())
