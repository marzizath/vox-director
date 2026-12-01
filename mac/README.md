# Running the video workflows on the MacBook (Apple Silicon)

Everything runs locally on the Mac: drawing frames, the hardware video encoder (`h264_videotoolbox`),
voice tools and Seedance calls. Nothing renders in the cloud sandbox any more.

## 1. One-time setup (about 15 minutes, mostly downloads)

1. **Download the episode files.** In the Claude project Library, open the `mac-setup` folder and download all
   19 parts, `bvw-files-01.zip` to `bvw-files-19.zip`, into your **Downloads** folder (about 10 MB each, 148 MB in all).
   Leave them as they are. If Safari unzips some of them into folders, that's fine too.
2. **Open Terminal** (press Cmd + Space, type `Terminal`, press Return) and paste this one line:

   ```bash
   /bin/bash -c "$(curl -fsSL https://raw.githubusercontent.com/marzizath/vox-director/main/mac/setup_mac.sh)"
   ```

   It asks for your Mac password once, for Homebrew. Then it installs ffmpeg, Python 3.12 with all packages,
   git, the fonts (Poppins, Bangers, Noto Sans Tamil), the local voice (Kokoro) and speech (Whisper) models,
   vox-director in `~/Code/vox-director`, and unpacks the episode files into `~/Videos/brain-vs-wallet`.
   If a part is missing or damaged, it names the part to download again. Fix that and paste the same line again.
   Running it again is always safe.

3. **Open a new Terminal window** so the `bvw` shortcut loads.

## 2. Smoke test: render 30 seconds of Ep4

```bash
bvw
cd ep4-engine
python3 smoke_test_ep4.py ../smoke
open ../smoke/smoke.mp4
```

It renders the opening of "The EMI Trap" with the dialogue, then prints the encoder it used
(`h264_videotoolbox` is the hardware encoder), how many frames per second the Mac drew, and an estimate
for the whole episode. To test a Seedance clip shot as well: `python3 smoke_test_ep4.py ../smoke2 --shots s07_call`.

## 3. Everyday commands

| What | Command (after `bvw`) |
|---|---|
| Stills to check before rendering | `cd ep4-engine && python3 ep4.py stills --stills` |
| Full render (video only) | `python3 ep4.py out` |
| Music + voices + loudness, final file | `python3 mix4.py out` → `out/final.mp4` |
| Re-render a few shots | `python3 ep4.py out --assemble s07_call s07_bill` then `python3 mix4.py out` |
| Shorts (cut from `out/final.mp4`) | `python3 short4.py` → `../launch-ep4/shorts/` |
| Seedance clip (asks before spending, refuses over $3 without `--yes`) | `python3 ../seedance/seedance_clip.py still.png "what moves" ../ep5-clips/c1.mp4 --model 2.0 --res 720p` |
| Make a new engine folder from a cloud thread Mac-ready | `python3 ~/Code/vox-director/mac/bvw_patch.py ep5-engine` |

**Seedance key:** copy `~/Videos/brain-vs-wallet/ark_key.txt.example` to `ark_key.txt` in the same folder and
paste your BytePlus key after `ARK_API_KEY=`. Never put that file in git or in the Library.

**Encoder:** the hardware encoder is picked automatically. To force the slower CPU encoder for a final YouTube
master, put `BVW_ENCODER=x264` in front of the command, for example `BVW_ENCODER=x264 python3 ep4.py ../out`.
Most render time goes into drawing frames in Python on the CPU. The engines now draw up to 10 shots at once
(`BVW_WORKERS=6` to change that).

## 4. Claude on the Mac

The skills from before (vox-director, vox-hybrid-explainer, cartoon-explainer-scenes, assemble-explainer-video,
finalize-video-edit) live in your Claude account, so they follow you. Install:

- **Claude desktop app:** https://claude.ai/download
- **Claude Code** (in Terminal): `curl -fsSL https://claude.ai/install.sh | bash`

With the desktop app on the Mac, a project thread can run renders on the Mac itself through Remote Control
once you approve the device.

## What is where

```
~/Videos/brain-vs-wallet/
  ep4-engine/        Ep4 engine + shared kit (ep1_full, render, kit_base), chars/ (art + mouth sets), clips/ (Seedance frames)
  ep3-engine/        Ep3 engine code (Ep3 art not included; ask for it if you want to re-render Ep3)
  ep4-voices/lines/  your ElevenLabs takes, cut per line (WAV)
  ep4-clips/, ep3-clips/   Seedance source clips
  seedance/          seedance_clip.py
  fonts/             on-screen fonts
  docs/              series bible, Ep3/Ep4 scripts
  mac-setup/         copies of these scripts
~/Code/vox-director  this repo (scripts/venc.py picks the encoder)
~/Models/            kokoro/, whisper/
~/.venvs/video       Python environment (the `bvw` shortcut turns it on)
```
