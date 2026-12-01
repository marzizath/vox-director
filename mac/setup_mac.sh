#!/bin/bash
# One-command setup of the video workflows on a new Apple Silicon Mac.
#
#   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/marzizath/vox-director/main/mac/setup_mac.sh)"
#
# Options (put them after the command, e.g.  ... setup_mac.sh)" -- --skip-models):
#   --skip-models   don't download the local voice / speech models (~500 MB)
#   --skip-files    don't fetch the episode files (private repo marzizath/brain-vs-wallet, or Library zip parts in ~/Downloads)
#
# Installs: Homebrew, ffmpeg (with the Mac hardware encoder), Python 3.12 + a venv with every package the
# engines use, git + gh, the on-screen fonts (Poppins, Bangers, Noto Sans Tamil), Kokoro TTS + Whisper models,
# vox-director (~/Code/vox-director) and graphify. Then gathers the episode files into ~/Videos/brain-vs-wallet.
# Safe to run again; it skips what is already there.
set -euo pipefail

SKIP_MODELS=0; SKIP_FILES=0
for a in "$@"; do
  case "$a" in --skip-models) SKIP_MODELS=1 ;; --skip-files) SKIP_FILES=1 ;; esac
done

BVW="${BVW_ROOT:-$HOME/Videos/brain-vs-wallet}"
CODE="$HOME/Code"
VOX="$CODE/vox-director"
VOX_BRANCH="${VOX_BRANCH:-main}"
VENV="${BVW_VENV:-$HOME/.venvs/video}"
MODELS="$HOME/Models"
say() { printf "\n\033[1;34m==> %s\033[0m\n" "$*"; }
die() { printf "\n\033[1;31mERROR: %s\033[0m\n" "$*"; exit 1; }

[ "$(uname -s)" = "Darwin" ] || die "This script is for macOS."
[ "$(uname -m)" = "arm64" ] || echo "Warning: not an Apple Silicon Mac; the hardware encoder may not be available."

# ---------- Homebrew ----------
if ! command -v brew >/dev/null 2>&1 && [ ! -x /opt/homebrew/bin/brew ]; then
  say "Installing Homebrew (it will ask for your Mac password once)"
  /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/Homebrew/install/HEAD/install.sh)"
fi
eval "$(/opt/homebrew/bin/brew shellenv)"
grep -q 'brew shellenv' "$HOME/.zprofile" 2>/dev/null || echo 'eval "$(/opt/homebrew/bin/brew shellenv)"' >> "$HOME/.zprofile"

say "Installing ffmpeg, Python 3.12, git, gh"
brew install ffmpeg python@3.12 git gh
ffmpeg -hide_banner -encoders 2>/dev/null | grep -q h264_videotoolbox && echo "  ffmpeg has h264_videotoolbox (hardware encoder)"

# ---------- vox-director ----------
say "Getting vox-director into $VOX"
mkdir -p "$CODE"
if [ -d "$VOX/.git" ]; then
  git -C "$VOX" fetch -q origin "$VOX_BRANCH" && git -C "$VOX" checkout -q "$VOX_BRANCH" && git -C "$VOX" pull -q --ff-only origin "$VOX_BRANCH" || echo "  (kept your local copy as is)"
else
  git clone -q -b "$VOX_BRANCH" https://github.com/marzizath/vox-director.git "$VOX"
fi

# ---------- Python ----------
say "Python environment at $VENV"
PY312="$(brew --prefix python@3.12)/bin/python3.12"
[ -x "$VENV/bin/python3" ] || "$PY312" -m venv "$VENV"
"$VENV/bin/python3" -m pip install -q --upgrade pip
"$VENV/bin/python3" -m pip install -q -r "$VOX/mac/requirements-mac.txt"
"$VENV/bin/python3" -m pip install -q "git+https://github.com/marzizath/graphify.git" || echo "  graphify install failed (only needed for code-map videos); skipping"
"$VENV/bin/python3" -c "import numpy, PIL, scipy, cv2, soundfile, requests; print('  packages OK')"

# ---------- fonts ----------
say "Fonts (Poppins, Bangers, Noto Sans Tamil)"
mkdir -p "$BVW/fonts" "$HOME/Library/Fonts"
GF=https://raw.githubusercontent.com/google/fonts/main/ofl
NT=https://raw.githubusercontent.com/notofonts/notofonts.github.io/main/fonts/NotoSansTamil/hinted/ttf
fetch_font() {  # name url
  [ -s "$BVW/fonts/$1" ] || curl -fsSL --retry 3 -o "$BVW/fonts/$1" "$2"
  cp -f "$BVW/fonts/$1" "$HOME/Library/Fonts/$1"
}
for w in Regular Medium SemiBold Bold ExtraBold Black; do fetch_font "Poppins-$w.ttf" "$GF/poppins/Poppins-$w.ttf"; done
fetch_font "Bangers.ttf" "$GF/bangers/Bangers-Regular.ttf"
for w in Regular Medium Bold ExtraBold; do fetch_font "NotoSansTamil-$w.ttf" "$NT/NotoSansTamil-$w.ttf"; done
echo "  $(ls "$BVW/fonts" | wc -l | tr -d ' ') fonts in $BVW/fonts (also installed for the whole Mac)"

# ---------- local voice + speech models ----------
if [ "$SKIP_MODELS" = 0 ]; then
  say "Local voice (Kokoro) and speech recognition (Whisper) models into $MODELS"
  mkdir -p "$MODELS/kokoro" "$MODELS/whisper"
  KR=https://github.com/thewh1teagle/kokoro-onnx/releases/download/model-files-v1.0
  [ -s "$MODELS/kokoro/kokoro-v1.0.onnx" ] || curl -fL --retry 3 -o "$MODELS/kokoro/kokoro-v1.0.onnx" "$KR/kokoro-v1.0.onnx"
  [ -s "$MODELS/kokoro/voices-v1.0.bin" ]  || curl -fL --retry 3 -o "$MODELS/kokoro/voices-v1.0.bin" "$KR/voices-v1.0.bin"
  if [ ! -d "$MODELS/whisper/sherpa-onnx-whisper-base" ]; then
    curl -fL --retry 3 https://github.com/k2-fsa/sherpa-onnx/releases/download/asr-models/sherpa-onnx-whisper-base.tar.bz2 \
      | tar xj -C "$MODELS/whisper"
  fi
fi

# ---------- shell helper ----------
say "Adding the 'bvw' shortcut to ~/.zshrc"
if ! grep -q '>>> brain-vs-wallet >>>' "$HOME/.zshrc" 2>/dev/null; then
  cat >> "$HOME/.zshrc" <<EOF

# >>> brain-vs-wallet >>>
export BVW_ROOT="$BVW"
export BVW_VENV="$VENV"
export KOKORO_DIR="$MODELS/kokoro"
export WHISPER_DIR="$MODELS/whisper/sherpa-onnx-whisper-base"
export OBJC_DISABLE_INITIALIZE_FORK_SAFETY=YES   # lets the engines draw shots in parallel
alias bvw='source "\$BVW_VENV/bin/activate" && cd "\$BVW_ROOT"'
# <<< brain-vs-wallet <<<
EOF
fi
[ -f "$BVW/ark_key.txt.example" ] || printf "# Paste your BytePlus ModelArk key after the = sign and save as ark_key.txt\nARK_API_KEY=PUT-YOUR-KEY-HERE\n" > "$BVW/ark_key.txt.example"

# ---------- episode files ----------
FILES_GIT="${BVW_FILES_GIT:-https://github.com/marzizath/brain-vs-wallet.git}"
if [ "$SKIP_FILES" = 0 ]; then
  if ls "$HOME/Downloads"/bvw-files-*.zip >/dev/null 2>&1 && [ -z "${BVW_FILES_GIT:-}" ] && [ ! -d "$BVW/.git" ]; then
    BVW_VENV="$VENV" bash "$VOX/mac/get_bvw_files.sh" "$HOME/Downloads"
  else
    say "Signing in to GitHub (the episode files are in your private repo)"
    gh auth status >/dev/null 2>&1 || gh auth login -h github.com -p https -w
    gh auth setup-git
    BVW_VENV="$VENV" bash "$VOX/mac/get_bvw_files.sh" "$FILES_GIT"
  fi
fi

say "All set"
cat <<EOF
Open a NEW Terminal window (so the 'bvw' shortcut loads), then:
  bvw
  cd ep4-engine && python3 smoke_test_ep4.py ../smoke
Encoder check:  python3 "$VOX/scripts/venc.py"
EOF
