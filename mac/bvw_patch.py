#!/usr/bin/env python3
"""Make Brain vs Wallet engine folders run on the Mac.

The engines were written in the cloud sandbox, so they point at
/mnt/project-files/brain-vs-wallet and /home/claude/fonts and always encode with libx264.
This rewrites, in place and idempotently, every .py/.sh file in the folders given:

  /mnt/project-files/brain-vs-wallet  ->  the folder above the engine folder (~/Videos/brain-vs-wallet)
  /home/claude/fonts/                 ->  that folder + /fonts/
  "-c:v", "libx264" [, "-preset", X] [, "-crf", N]  ->  *__import__("venc").args(N)
  Pool(4)                             ->  Pool(__import__("venc").workers())
  multiprocessing Pool                ->  fork-based Pool (macOS defaults to spawn)

and drops venc.py beside them. Use it on any engine folder a cloud thread sends later:

    python3 bvw_patch.py ~/Videos/brain-vs-wallet/ep5-engine
"""
import os
import re
import shutil
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = Path(os.environ.get("BVW_ROOT", Path.home() / "Videos" / "brain-vs-wallet")).expanduser()

ROOTX = 'str(__import__("pathlib").Path(__file__).resolve().parent.parent)'
ENC = re.compile(r'"-c:v",\s*"libx264"(?:,\s*"-preset",\s*"(\w+)")?(?:,\s*"-crf",\s*"(\d+)")?')


def enc_sub(m):
    crf = m.group(2) or "18"
    return f'*__import__("venc").args({crf})'


def patch_text(s):
    # Paths become relative to the file itself (<root>/<engine>/x.py -> <root>), so the patched code is the
    # same on every machine and can live in git: "/mnt/.../brain-vs-wallet/ep4-voices" -> ROOTX + "/ep4-voices"
    s = s.replace('"/mnt/project-files/brain-vs-wallet', ROOTX + ' + "')
    s = s.replace('"/home/claude/fonts/', ROOTX + ' + "/fonts/')
    # anything left in another quoting style: absolute path to this Mac's root
    s = s.replace("/mnt/project-files/brain-vs-wallet", str(ROOT))
    s = s.replace("/home/claude/fonts/", str(ROOT / "fonts") + "/")
    s = ENC.sub(enc_sub, s)
    s = re.sub(r"\bPool\(4\)", 'Pool(__import__("venc").workers())', s)
    # macOS (and Python 3.14+) start workers with "spawn", which loses globals such as OUT that
    # the engines set under __main__. Use fork, the way the engines ran in the cloud.
    s = s.replace("from multiprocessing import Pool\n",
                  'from multiprocessing import get_context\nPool = get_context("fork").Pool\n')
    return s


def patch_dir(d):
    d = Path(d).expanduser().resolve()
    n = 0
    for p in sorted(list(d.glob("*.py")) + list(d.glob("*.sh"))):
        if p.name in ("venc.py", "bvw_patch.py"):
            continue
        s = p.read_text(encoding="utf-8")
        s2 = patch_text(s)
        if s2 != s:
            p.write_text(s2, encoding="utf-8")
            n += 1
    venc = HERE / "venc.py"
    if venc.exists() and venc.resolve() != (d / "venc.py").resolve():
        shutil.copyfile(venc, d / "venc.py")
    left = [p.name for p in d.glob("*.py") if "/mnt/project-files" in p.read_text(encoding="utf-8")
            or "/home/claude" in p.read_text(encoding="utf-8")]
    print(f"  {d.name}: patched {n} files" + (f"  (still has cloud paths: {left})" if left else ""))


if __name__ == "__main__":
    if len(sys.argv) < 2:
        print(__doc__)
        sys.exit(1)
    for a in sys.argv[1:]:
        patch_dir(a)
