# What If Batman Became a Village Guy in India? — 30s vertical short

Automated 9:16 (1080×1920) video build for GitHub Actions. ffmpeg on the runner does
all encoding, voiceover (edge-tts), synthesized score, captions and the final mix.

## What it produces

- `output/desi_batman_short.mp4` — 30 s, 24 fps, H.264 + AAC stereo
  - Scene 1 (0–10 s) — Bat-Bhains & Samosa Patrol
  - Scene 2 (10–20 s) — Nighttime Village Justice
  - Scene 3 (20–30 s) — Bat-Signal, power cut at the 23 s mark, Sheru pulls the breaker, dark rooftop payoff
- `output/cover.png` — thumbnail (scene 1 mid-frame with caption)
- `build/voice.json` — word timings from edge-tts (drives kinetic captions)

## Files

| Path | Purpose |
|---|---|
| `scripts/gfx.py` | gradient/canvas/glow/camera helpers, supersampling |
| `scripts/chars.py` | rigs: Desi Batman, Bhola, Kaalu, Sheru, samosa, wrench |
| `scripts/render.py` | 3 scenes, captions burn-in, ffmpeg pipe, concat + mux |
| `scripts/captions.py` | Hinglish caption cues, keyword colors, Pillow text layout |
| `scripts/voice.py` | edge-tts Hinglish VO, per-scene fit, word timings, audio mix |
| `scripts/make_music.py` | numpy-synthesized score/SFX with hard cut at 23.0 s |
| `scripts/build_scenes.py` | orchestrator (scenes → captions → concat → mux) |
| `.github/workflows/build.yml` | the runner workflow (push to `main` or manual dispatch) |

## Run on GitHub Actions

1. Push this repo to GitHub with `main` as the default branch.
2. Workflow **Build Desi Batman short** triggers on push (paths `scripts/**`, `assets/**`,
   workflow file) or via **Actions → Run workflow**.
3. Inputs: `scenes` (`1,2,3` or e.g. `2` to render only scene 2) and
   `use_ai_clips` (`true/false`).
4. Download the artifact **desi-batman-short** (30-day retention).

Local run of the same pipeline (needs `ffmpeg`, `python -m pip install -r requirements.txt`):

```bash
mkdir -p build/vo build/scenes output
python scripts/make_music.py
python scripts/voice.py || ffmpeg -y -i build/score.wav -ar 48000 -ac 2 build/audio.wav
python scripts/build_scenes.py
```

## Optional: drop in AI-generated clips

The three 10 s AI video prompts in the brief can be generated on any video model.
Save them as:

```
assets/clips/scene1.mp4
assets/clips/scene2.mp4
assets/clips/scene3.mp4
```

On the next run each clip is scaled/cropped to 1080×1920, looped/trimmed to 10 s at 24 fps,
the same Hinglish captions are burned in, and it is concatenated with the score, VO and
hard-cut audio. Scenes without a clip fall back to the procedural cartoon renderer.
Set `use_ai_clips=false` to force procedural for all scenes.

## Hard cut & sound design (as per brief)

- Score: low brass/saw pad D minor, dholak in scene 1, action percussion in scene 2.
- 22.86–23.0 s: 50 Hz BZZZT; at exactly 23.0 s the entire bed is gated to zero (12 ms
  anti-click fade) with a relay "thunk".
- After 23.0 s: only mosquito buzz, a tired Bhola sigh, faint rooftop air and the VO.

## Publish pack

- **Title:** What If Batman Moved to an Indian Village?
- **Caption:** Gotham mein Joker tha, gaon mein Bijli Vibhag hai. Batman + Bhola vs. Sheru —
  kaun jeetega? Part 2 chahiye toh comment karo!
- **Hashtags:** #DesiBatman #WhatIfIndia #AIAnimation #IndianMemes #BijliVibhag #3DShorts
  #DesiComedy #BholaTheBuffalo #Sheru

## Notes / limits

- Voice: `en-IN-PrabhatNeural` via edge-tts (`VOICE` and `VOICE_RATE` env vars override).
  If TTS is blocked on the runner, the workflow falls back to the score-only bed and
  captions use evenly spaced timings.
- The procedural renderer is a stylized 2D motion-comic look (Pillow shapes at 2× supersampling),
  not a neural 3D model; use `assets/clips/*.mp4` for the Pixar-style 3D prompts.
