"""Generates Hinglish voiceover with edge-tts, fits each line to its window,
records word timings for kinetic captions, and mixes voice + score into audio.wav.

The brief's "hard cut" sits at 23.0 s: the third scene's VO is split so the first
half lands before the breaker drops and the punchline rides the dead-silent tail.
"""
import asyncio
import json
import os
import subprocess
import sys

VOICE = os.environ.get("VOICE", "en-IN-PrabhatNeural")
FALLBACK_VOICES = ["en-IN-PrabhatNeural", "hi-IN-MadhurNeural", "en-IN-NeerjaNeural"]
RATE = os.environ.get("VOICE_RATE", "+18%")

LINES = [
    dict(id="1", scene=1, start=0.35, limit=9.92,
         text="Kya hoga agar Batman Gotham chhod kar India ke ek gaon mein shift ho jaaye? "
              "Batmobile gayi bhaad mein— ab patrol chalta hai Bhola bhains aur garam samose ke saath."),
    dict(id="2", scene=2, start=10.15, limit=19.92,
         text="Raat hote hi gaon ke choron ki haalat kharab! Kaalu jaise shaane chor ko bhi "
              "Batman aur Bhola ne do second mein set kar diya. Gaon bilkul safe tha..."),
    dict(id="3a", scene=3, start=20.20, limit=22.88,
         text="...par Batman ka sabse bada dushman Joker nahi, gaon ka Bijli Vibhag nikla!"),
    dict(id="3b", scene=3, start=23.30, limit=29.90,
         text="Bat-Signal kya, ab toh pankha bhi nahi chalega."),
]


def run(cmd, **kw):
    return subprocess.run(cmd, check=True, capture_output=True, **kw)


async def synth(text, out_mp3, voice, rate):
    import edge_tts
    comm = edge_tts.Communicate(text, voice, rate=rate)
    words = []
    with open(out_mp3, "wb") as f:
        async for ch in comm.stream():
            if ch["type"] == "audio":
                f.write(ch["data"])
            elif ch["type"] == "WordBoundary":
                words.append({
                    "t": ch["offset"] / 1e7,
                    "d": ch["duration"] / 1e7,
                    "w": ch["text"],
                })
    return words


def tts_with_retry(text, out_mp3):
    voices = [VOICE] + [v for v in FALLBACK_VOICES if v != VOICE]
    last_err = None
    for voice in voices:
        for attempt in range(3):
            try:
                words = asyncio.run(synth(text, out_mp3, voice, RATE))
                if os.path.exists(out_mp3) and os.path.getsize(out_mp3) > 2000:
                    print(f"  ok: {voice} attempt={attempt} words={len(words)}")
                    return words
            except Exception as e:  # noqa: BLE001
                last_err = e
                print(f"  tts retry {voice} #{attempt}: {e}")
    raise RuntimeError(f"all TTS attempts failed: {last_err}")


def duration(path):
    out = run(["ffprobe", "-v", "error", "-show_entries", "format=duration",
               "-of", "default=nw=1:nk=1", path]).stdout.decode().strip()
    return float(out)


def main():
    os.makedirs("build/vo", exist_ok=True)
    manifest = {"lines": []}
    wavs = []
    for ln in LINES:
        key = ln["id"]
        text = ln["text"]
        mp3 = f"build/vo/vo{key}.mp3"
        wav = f"build/vo/vo{key}.wav"
        print(f"TTS line {key}")
        words = tts_with_retry(text, mp3)
        run(["ffmpeg", "-y", "-i", mp3, "-ar", "48000", "-ac", "1", wav])
        dur = duration(wav)
        start = ln["start"]
        max_dur = ln["limit"] - start
        factor = 1.0
        if dur > max_dur and max_dur > 0.6:
            factor = dur / max_dur
            factor = min(factor, 2.1)  # atempo sanity
            run(["ffmpeg", "-y", "-i", wav, "-filter:a", f"atempo={factor:.4f}", "-ar", "48000", "-ac", "1", wav])
            dur = duration(wav)
            print(f"  sped line {key} up x{factor:.2f} -> {dur:.2f}s (limit {max_dur:.2f}s)")
        scaled = []
        for w in words:
            scaled.append({"t": start + w["t"] / factor, "d": w["d"] / factor, "w": w["w"]})
        manifest["lines"].append({
            "id": key,
            "scene": ln["scene"],
            "start": start,
            "end": min(ln["limit"], start + dur),
            "dur": dur,
            "factor": factor,
            "words": scaled,
        })
        wavs.append((key, wav, start))

    with open("build/voice.json", "w") as f:
        json.dump(manifest, f, indent=1)

    # ---- mix score (stereo) + voice (delayed stereo-converted inputs) ----
    cmd = ["ffmpeg", "-y", "-i", "build/score.wav"]
    for _key, wav, _start in wavs:
        cmd += ["-i", wav]
    fc = []
    for i, (_key, _wav, start) in enumerate(wavs):
        delay_ms = int(start * 1000)
        fc.append(f"[{i + 1}:a]aformat=channel_layouts=stereo,adelay=delays={delay_ms}:all=1,volume=1.35[v{i}]")
    fc.append("[0:a]volume=0.55[m]")
    labels = "".join(f"[v{i}]" for i in range(len(wavs)))
    fc.append(f"[m]{labels}amix=inputs={len(wavs) + 1}:normalize=0,alimiter=limit=0.95[a]")
    cmd += ["-filter_complex", ";".join(fc), "-map", "[a]", "-ar", "48000", "-ac", "2", "build/audio.wav"]
    run(cmd)
    print("audio.wav written")


if __name__ == "__main__":
    try:
        main()
    except Exception as exc:  # noqa: BLE001
        print("VOICE FAILED - falling back to score only:", exc)
        sys.exit(2)
