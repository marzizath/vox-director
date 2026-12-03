#!/bin/bash
# Gather the Brain vs Wallet episode files into ~/Videos/brain-vs-wallet and make them Mac-ready.
#
#   bash get_bvw_files.sh                  # use the bvw-files-*.zip parts in ~/Downloads
#   bash get_bvw_files.sh /path/to/folder  # parts are somewhere else
#   bash get_bvw_files.sh https://github.com/marzizath/brain-vs-wallet.git   # clone/update from the private repo
#
# Safe to run again: it only adds or refreshes files, then re-checks everything.
set -euo pipefail

BVW="${BVW_ROOT:-$HOME/Videos/brain-vs-wallet}"
SRC="${1:-$HOME/Downloads}"
HERE="$(cd "$(dirname "${BASH_SOURCE[0]}")" && pwd)"
PY="${BVW_VENV:-$HOME/.venvs/video}/bin/python3"
[ -x "$PY" ] || PY="$(command -v python3)"
say() { printf "\n\033[1;34m==> %s\033[0m\n" "$*"; }
die() { printf "\n\033[1;31mERROR: %s\033[0m\n" "$*"; exit 1; }
command -v ffmpeg >/dev/null || die "ffmpeg not found. Run setup_mac.sh first."
mkdir -p "$BVW"

# ---------- 1. bring the files in ----------
if [[ "$SRC" == http* || "$SRC" == git@* || "$SRC" == *.git ]]; then
  say "Fetching episode files from git"
  if [ -d "$BVW/.git" ]; then git -C "$BVW" pull --ff-only || die "git pull failed (local changes?). See: git -C $BVW status"
  else
    if [ -n "$(ls -A "$BVW" 2>/dev/null)" ]; then
      git -C "$BVW" init -q && git -C "$BVW" remote add origin "$SRC" 2>/dev/null || true
      git -C "$BVW" fetch -q origin && git -C "$BVW" checkout -q -f -B main origin/main
    else git clone "$SRC" "$BVW"; fi
  fi
else
  say "Unpacking parts from $SRC"
  shopt -s nullglob
  zips=("$SRC"/bvw-files-*.zip)
  dirs=()
  for d in "$SRC"/bvw-files-*/; do dirs+=("$d"); done   # Safari may have auto-unzipped some parts
  [ ${#zips[@]} -gt 0 ] || [ ${#dirs[@]} -gt 0 ] || die "No bvw-files-*.zip found in $SRC. Download them from the project Library first."
  for z in "${zips[@]}"; do echo "  $(basename "$z")"; unzip -oq "$z" -d "$BVW"; done
  for d in "${dirs[@]}"; do echo "  $(basename "$d")/ (already unzipped)"; cp -R "$d". "$BVW"/; done
fi

# ---------- 2. check nothing is missing ----------
say "Checking files"
cd "$BVW"
if [ -d .git ] && [ ! -f MANIFEST.sha256 ]; then
  git cat-file -e HEAD 2>/dev/null || die "git copy has no files: delete $BVW and run again"
  # fsck is only advisory: it can complain about harmless things after a pull
  git fsck --no-dangling >/dev/null 2>&1 || echo "  (git fsck reported a warning; carrying on)"
  echo "  git copy OK ($(git ls-files | wc -l | tr -d ' ') files)"
else
[ -f MANIFEST.sha256 ] || die "MANIFEST.sha256 missing: part 01 was not unpacked."
bad=$(shasum -a 256 -c MANIFEST.sha256 2>/dev/null | grep -v ': OK$' | sed 's/: .*//' || true)
if [ -n "$bad" ]; then
  echo "These files are missing or damaged:"; echo "$bad" | head -20
  if [ -f PARTS.txt ]; then
    echo; echo "Download these parts again, then re-run this script:"
    echo "$bad" | while read -r f; do grep -F "	$f" PARTS.txt | cut -f1; done | sort -u | sed 's/^/  /'
  fi
  exit 1
fi
echo "  all $(wc -l < MANIFEST.sha256 | tr -d ' ') files OK"
fi

# ---------- 3. voices: FLAC (smaller download) -> WAV (what the engine reads) ----------
say "Voice lines"
n=0
for f in ep*-voices/lines/*.flac; do
  [ -e "$f" ] || continue
  w="${f%.flac}.wav"
  [ -f "$w" ] && [ "$w" -nt "$f" ] && continue
  ffmpeg -v error -y -i "$f" -c:a pcm_s16le "$w"; n=$((n+1))
done
echo "  $n converted"

# ---------- 4. Seedance clips -> frame folders the engine plays back ----------
say "Clip frames"
CLIPFPS="${BVW_CLIP_FPS:-30}"
for eng in ep*-engine; do
  ep="${eng%-engine}"; srcs=("$ep"-clips/*.mp4)
  [ "$ep" = ep4 ] && srcs+=(ep3-clips/*.mp4)     # Ep4 reuses Ep3's c6_accept
  mkdir -p "$eng/clips"
  for mp4 in "${srcs[@]}"; do
    [ -e "$mp4" ] || continue
    name="$(basename "$mp4" .mp4)"; dst="$eng/clips/$name"
    if [ -d "$dst" ] && [ -n "$(ls -A "$dst")" ]; then continue; fi
    mkdir -p "$dst"; ffmpeg -v error -y -i "$mp4" -vf "fps=$CLIPFPS" -q:v 2 "$dst/%04d.jpg"
    echo "  $name: $(ls "$dst" | wc -l | tr -d ' ') frames"
  done
done

# ---------- 5. point the code at this Mac ----------
say "Patching engine paths and encoder for this Mac"
BVW_ROOT="$BVW" "$PY" "$HERE/bvw_patch.py" ep*-engine ep*-voices
cp "$HERE/smoke_test_ep4.py" ep4-engine/
[ -e ep4-engine/src ] || ln -s . ep4-engine/src   # short4.py looks for src/chars (cloud layout)
mkdir -p seedance && cp "$HERE/seedance_clip.py" seedance/ && cp "$HERE/venc.py" seedance/
[ -f ark_key.txt.example ] || printf "# Paste your BytePlus ModelArk key after the = sign and save as ark_key.txt\nARK_API_KEY=PUT-YOUR-KEY-HERE\n" > ark_key.txt.example
[ -d fonts ] && [ -n "$(ls fonts/*.ttf 2>/dev/null)" ] || echo "  note: fonts/ is empty; run setup_mac.sh (it downloads the fonts)"

say "Done. Files are in $BVW"
echo "Smoke test:  cd \"$BVW/ep4-engine\" && \"$PY\" smoke_test_ep4.py \"$BVW/smoke\""
