"""Synthesises the score and SFX bed for the 30 s short with numpy only.

Timeline (global seconds):
  0.0 - 10.0  Scene 1: epic low brass pad + dholak, samosa sizzle & crunch
  10.0 - 20.0 Scene 2: percussion-driven action, batarang clang, hooves, shriek
  20.0 - 23.0 Scene 3: Bat-Signal hum, rising swell
  23.0        HARD CUT: power breaker. Everything stops dead silent.
  23.0 - 30.0 Only a mosquito buzz and Bhola's sigh (placed by voice.py cues).
"""
import math
import wave

import numpy as np

SR = 48000
DUR = 30.0
N = int(SR * DUR)
T = np.arange(N) / SR
CUT = 23.0
rng = np.random.default_rng(7)


def env(t, a, d, s, r, start, sus_end, peak=1.0):
    """ADSR envelope active between start and sus_end + r."""
    e = np.zeros_like(t)
    m = (t >= start) & (t < sus_end + r)
    tt = t[m] - start
    length = sus_end + r - start
    att = np.clip(tt / max(a, 1e-4), 0, 1)
    dec = np.clip(1 - 0.35 * (tt - a) / max(d, 1e-4), 0.65, 1.0)
    rel = np.clip((length - tt) / max(r, 1e-4), 0, 1)
    e[m] = peak * att * dec * rel
    return e


def saw(freq, t, detune=0.0, n_harm=6):
    out = np.zeros_like(t)
    for k in range(1, n_harm + 1):
        out += np.sin(2 * np.pi * freq * k * (1 + detune) * t) / k
    return out * (2 / np.pi)


def lowpass(x, cutoff):
    a = math.exp(-2 * math.pi * cutoff / SR)
    y = np.empty_like(x)
    acc = 0.0
    for i in range(len(x)):
        acc = (1 - a) * x[i] + a * acc
        y[i] = acc
    return y


def add(buf, start, x, gain=1.0):
    i0 = int(start * SR)
    if i0 >= len(buf):
        return
    i1 = min(len(buf), i0 + len(x))
    buf[i0:i1] += x[: i1 - i0] * gain


def boing(f0, f1, dur, curve=6.0):
    n = int(SR * dur)
    tt = np.arange(n) / SR
    f = f1 + (f0 - f1) * np.exp(-curve * tt)
    return np.sin(2 * np.pi * np.cumsum(f) / SR) * np.exp(-2.2 * tt) * np.clip(tt / 0.004, 0, 1)


def noise_burst(dur, cutoff, decay):
    n = int(SR * dur)
    x = rng.standard_normal(n)
    x = lowpass(x, cutoff)
    return x * np.exp(-decay * np.arange(n) / SR)


def clang(dur=1.2):
    n = int(SR * dur)
    tt = np.arange(n) / SR
    out = np.zeros(n)
    for f, a in ((540, 1.0), (811, 0.7), (1230, 0.5), (1721, 0.35), (2389, 0.22)):
        out += a * np.sin(2 * np.pi * f * tt) * np.exp(-(3.0 + f / 900) * tt)
    return out * 0.5


def build_score():
    left = np.zeros(N, dtype=np.float64)
    right = np.zeros(N, dtype=np.float64)

    # ---------- EPIC PAD (D minor, brass-like saw stack) ----------
    pad = np.zeros(N)
    chords = [
        (0.0, 10.0, [73.42, 110.0, 146.83, 174.61]),          # Dm
        (10.0, 15.0, [58.27, 87.31, 116.54, 146.83]),          # Bb
        (15.0, 20.0, [65.41, 98.0, 130.81, 164.81]),           # C
        (20.0, 23.0, [73.42, 110.0, 146.83, 220.0, 293.66]),   # Dm huge
    ]
    for (s0, s1, freqs) in chords:
        m = (T >= s0) & (T < s1)
        seg_t = T[m] - s0
        amp = 0.10 / max(1, len(freqs)) ** 0.5
        if s0 == 10.0 or s0 == 15.0:
            amp *= 1.35
        if s0 == 20.0:
            amp *= 1.6
        for k, f in enumerate(freqs):
            pad[m] += amp * (saw(f, seg_t, 0.002) + saw(f, seg_t, -0.003, 4)) * 0.5
            pad[m] += amp * 0.6 * np.sin(2 * np.pi * f * 0.5 * seg_t) * (1 if k == 0 else 0.3)
        # soft swell into each chord
        pad[m] *= np.clip(seg_t / 0.5, 0, 1) ** 0.6
        # release at chord end (unless the hard cut handles it)
        rel = np.clip((s1 - T[m]) / 0.35, 0, 1)
        if s0 != 20.0:
            pad[m] *= rel

    # Duck pad slightly under later percussive sections
    pad[: int(20 * SR)] *= 0.9
    # Hard swell 20 -> 23 then stop
    m20 = T >= 20.0
    pad[m20] *= np.clip((T[m20] - 20.0) / 1.5, 0.35, 1.0) * (1.0 + 0.35 * (T[m20] - 20.0) / 3.0)
    pad = lowpass(pad, 1800)

    # ---------- DHOLAK (scene 1, rustic) ----------
    dhol = np.zeros(N)
    beat = 0.25
    t0 = 0.6
    while t0 < 10.0:
        dhol_hi = boing(240, 150, 0.14, 30) * 0.5
        dhol_lo = boing(120, 70, 0.26, 18) * 0.7
        add(dhol, t0, dhol_hi, 0.35)
        add(dhol, t0 + beat * 0.5, dhol_lo, 0.45)
        add(dhol, t0 + beat, dhol_hi, 0.25)
        add(dhol, t0 + beat * 1.5, dhol_lo, 0.30)
        t0 += beat * 2

    # ---------- PERCUSSION (scene 2, action drums) ----------
    drums = np.zeros(N)
    t0 = 10.0
    step = 0.125
    i = 0
    while t0 < 20.0:
        acc = 1.0 if i % 4 == 0 else (0.65 if i % 2 == 0 else 0.35)
        if i % 8 in (3, 6):
            drums_x = noise_burst(0.12, 2400, 26) + 0.4 * boing(300, 180, 0.12, 26)
            add(drums, t0, drums_x, 0.42 * acc)
        else:
            add(drums, t0, noise_burst(0.10, 900, 30) * 1.1, 0.42 * acc)
            add(drums, t0, 0.5 * boing(150, 60, 0.22, 14), 0.42 * acc)
        t0 += step
        i += 1
    # taiko roll building into 20s
    t0 = 19.0
    while t0 < 20.0:
        add(drums, t0, boing(190, 80, 0.16, 16), 0.28 + (t0 - 19.0) * 0.25)
        t0 += 0.0625

    # ---------- TRANSITIONS: short low horn hit at 10, 20 ----------
    horn = np.zeros(N)
    for at in (10.0, 20.0):
        add(horn, at, boing(95, 60, 1.1, 2.0) * 0.9, 0.55)
        add(horn, at, noise_burst(0.35, 500, 9), 0.35)
    # scene 1 opening "superhero horn"
    add(horn, 0.0, boing(70, 110, 1.6, 1.2), 0.5)

    # ---------- BAT-SIGNAL HUM (20 -> 22.0) ----------
    hum = np.zeros(N)
    m = (T >= 20.0) & (T < 22.05)
    tt = T[m] - 20.0
    hum[m] = (0.35 * np.sin(2 * np.pi * 110 * tt) + 0.15 * np.sin(2 * np.pi * 330 * tt)) * np.clip(tt / 0.4, 0, 1) * np.clip((2.0 - tt) / 0.15, 0, 1)

    # ---------- SFX ----------
    sfx = np.zeros(N)
    # samosa sizzle 4.5 - 9.5 (gentle)
    sizz = noise_burst(5.2, 6500, 0.0)
    sizz *= 0.11 * (0.6 + 0.4 * np.sin(2 * np.pi * 0.7 * np.arange(len(sizz)) / SR) ** 2)
    add(sfx, 4.4, sizz, 1.0)
    # buffalo snort at 2.6
    add(sfx, 2.6, noise_burst(0.45, 450, 7) * 1.0, 0.55)
    add(sfx, 2.6, boing(70, 52, 0.5, 5), 0.35)
    # crispy CRUNCH at 8.2
    for k in range(3):
        add(sfx, 8.2 + k * 0.07, noise_burst(0.09, 3200, 45), 0.8)
        add(sfx, 8.2 + k * 0.07, noise_burst(0.06, 5200, 60), 0.5)
    # night crickets 10 - 20 (quiet chirps)
    crk = np.zeros(N)
    for start in np.arange(10.2, 19.8, 0.34):
        add(crk, start, boing(4200, 4100, 0.05, 60), 0.10)
        add(crk, start + 0.06, boing(4300, 4200, 0.05, 60), 0.08)
    # batarang clang at 12.6, wrench drop at 12.95
    add(sfx, 12.6, clang(1.0), 0.8)
    add(sfx, 12.95, clang(0.42), 0.45)
    add(sfx, 12.6, noise_burst(0.05, 6000, 80), 1.0)
    # hooves 13.4 -> 15.4 (fast)
    t0 = 13.4
    while t0 < 15.5:
        add(sfx, t0, boing(110, 55, 0.12, 22) + noise_burst(0.08, 700, 40), 0.55)
        t0 += 0.16
    # buffalo turbo snort at 14.0
    add(sfx, 14.0, noise_burst(0.6, 380, 5), 0.8)
    add(sfx, 14.0, boing(58, 120, 0.7, 2.0), 0.4)
    # Kaalu comedic shriek 15.6
    shriek = boing(1400, 700, 0.75, 5.5) * 0.6
    add(sfx, 15.6, shriek, 0.55)
    add(sfx, 15.6, boing(2100, 1000, 0.5, 7.0), 0.25)
    # villager cheer 16.4 - 18.6 (soft chord, low-passed noise)
    cheer = noise_burst(2.0, 900, 0.6)
    add(sfx, 16.4, cheer, 0.35)
    for f in (392.0, 523.25, 659.25):
        add(sfx, 16.4, (np.sin(2 * np.pi * f * np.arange(int(SR * 1.8)) / SR) * np.clip(np.arange(int(SR * 1.8)) / (0.3 * SR), 0, 1) * np.clip((1.8 - np.arange(int(SR * 1.8)) / SR) / 0.5, 0, 1)), 0.06)

    # ---------- SCENE 3 PRE-CUT DRAMA: spotlight hum + rising swell (20 -> 22.86) ----------
    # (the pad already swells; horn stabs at 20.0 land the cut from scene 2)
    # bat-signal power-up whine at 21.15
    add(sfx, 21.15, boing(180, 900, 0.5, 4.0), 0.18)
    add(sfx, 21.15, noise_burst(0.25, 3000, 18), 0.20)
    # power flicker crackle 22.55 -> 22.86
    for k in range(4):
        add(sfx, 22.56 + k * 0.075, noise_burst(0.05, 5200, 70), 0.55)

    # ---------- POWER CUT at 23.0 ----------
    # electrical BZZZT right before and at the cut (starts at 22.90)
    bzzt_start = 22.86
    nb = int(SR * 0.14)
    tbb = np.arange(nb) / SR
    bzzt = np.sign(np.sin(2 * np.pi * 50 * tbb)) * 0.5 + noise_burst(0.14, 5000, 10) * 0.8
    add(sfx, bzzt_start, bzzt, 0.9)
    # thunk relay click
    add(sfx, 23.0, boing(260, 90, 0.18, 30) + noise_burst(0.08, 2600, 60), 0.7)

    # ---------- AFTER THE CUT: mosquito + sigh ----------
    post = np.zeros(N)
    m = (T >= 23.25) & (T < 29.5)
    tt = T[m] - 23.25
    base_f = 560 + 55 * np.sin(2 * np.pi * 0.45 * tt) + 18 * np.sin(2 * np.pi * 3.1 * tt)
    mos = np.sin(2 * np.pi * np.cumsum(base_f) / SR)
    mos *= (0.55 + 0.45 * np.sin(2 * np.pi * 0.7 * tt) ** 2)
    gain_env = np.clip(tt / 0.5, 0, 1) * np.clip((6.25 - tt) / 0.6, 0, 1)
    post[m] = mos * 0.10 * gain_env
    # Bhola tired sigh 27.6
    sigh = noise_burst(1.5, 420, 2.2)
    sigh *= np.clip(np.arange(len(sigh)) / (0.25 * SR), 0, 1) * np.clip((1.5 - np.arange(len(sigh)) / SR) / 0.7, 0, 1)
    add(post, 27.4, sigh, 0.5)
    add(post, 27.4, boing(105, 62, 1.2, 2.0), 0.22)
    # faint dead-rooftop wind under final shot
    wind = noise_burst(6.0, 180, 0.0)
    wind *= 0.20 + 0.12 * np.sin(2 * np.pi * 0.2 * np.arange(len(wind)) / SR)
    add(post, 23.6, wind, 0.4)

    # ---------- MIX ----------
    full = pad * 1.0 + dhol * 0.9 + drums * 1.0 + horn * 1.0 + hum + sfx + crk
    # slight stereo width: pad/drums are mono here, so delay only the dhol on the left ear
    d = int(0.011 * SR)
    right = full.copy()
    left = full.copy()
    left[d:] += dhol[:-d] * 0.12 if d else 0.0

    # HARD CUT: everything ends at CUT (23.0 s), with a 12 ms anti-click fade before it
    ic = int(CUT * SR)
    fade = int(0.012 * SR)
    curve = np.linspace(1.0, 0.0, fade)
    left[ic - fade:ic] *= curve
    right[ic - fade:ic] *= curve
    left[ic:] = 0.0
    right[ic:] = 0.0

    # post-cut layer: mosquito, sigh, dead-rooftop air
    left[ic:] += post[ic:]
    right[ic:] += post[ic:]

    mix = np.stack([left, right], axis=1)
    peak = np.max(np.abs(mix))
    if peak > 0:
        mix = mix / peak * 0.92
    # gentle master fade at very end
    end_fade = int(0.4 * SR)
    mix[-end_fade:] *= np.linspace(1.0, 0.0, end_fade)[:, None]
    return mix


def main():
    mix = build_score()
    pcm = (np.clip(mix, -1, 1) * 32767).astype(np.int16)
    with wave.open("build/score.wav", "wb") as w:
        w.setnchannels(2)
        w.setsampwidth(2)
        w.setframerate(SR)
        w.writeframes(pcm.tobytes())
    print("score.wav written", pcm.shape)


if __name__ == "__main__":
    main()
