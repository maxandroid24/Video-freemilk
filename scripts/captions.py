"""Kinetic Hinglish captions: builds cues from the VO text + edge-tts word timings,
and draws them onto the supersampled frame with Pillow (burned-in, no libass needed)."""
import json
import os
import re

from gfx import SS, W, H, font, rgba

VO_LINES = {
    1: "Kya hoga agar Batman Gotham chhod kar India ke ek gaon mein shift ho jaaye? "
       "Batmobile gayi bhaad mein— ab patrol chalta hai Bhola bhains aur garam samose ke saath.",
    2: "Raat hote hi gaon ke choron ki haalat kharab! Kaalu jaise shaane chor ko bhi "
       "Batman aur Bhola ne do second mein set kar diya. Gaon bilkul safe tha...",
    3: "...par Batman ka sabse bada dushman Joker nahi, gaon ka Bijli Vibhag nikla! "
       "Bat-Signal kya, ab toh pankha bhi nahi chalega.",
}
SCENE_WINDOWS = {1: (0.35, 9.92), 2: (10.15, 19.92), 3: (20.25, 29.9)}

RED = (255, 84, 70)
YELLOW = (255, 222, 60)
WHITE = (250, 250, 250)

HOT = {
    "batman": RED, "bhola": RED, "bhains": RED, "kaalu": RED, "sheru": RED,
    "bijli": YELLOW, "vibhag": YELLOW, "bat-signal": YELLOW, "batmobile": YELLOW,
    "samose": YELLOW, "gotham": YELLOW, "joker": YELLOW, "pankha": YELLOW,
    "shif t": YELLOW, "safe": WHITE, "chor": RED, "choron": RED,
}


def _clean(word):
    return re.sub(r"[^\w\-]", "", word).lower()


def _chunk_words(words, max_words=5):
    """Group words into caption chunks, preferring punctuation breaks."""
    chunks = []
    cur = []
    for w in words:
        cur.append(w)
        end_punct = bool(re.search(r"[?!.,;…]$", w)) or w.endswith("—") or w.endswith("...")
        if len(cur) >= max_words or (end_punct and len(cur) >= 2):
            chunks.append(cur)
            cur = []
    if cur:
        if chunks and len(cur) <= 2:
            chunks[-1].extend(cur)
        else:
            chunks.append(cur)
    return chunks


def build_cues():
    timings = {}
    if os.path.exists("build/voice.json"):
        try:
            with open("build/voice.json") as f:
                data = json.load(f)
            for line in data.get("lines", []):
                sc = int(line["scene"])
                agg = timings.setdefault(sc, {"start": line["start"], "end": line["end"], "words": []})
                agg["start"] = min(agg["start"], line["start"])
                agg["end"] = max(agg["end"], line["end"])
                agg["words"].extend(line.get("words", []))
            for agg in timings.values():
                agg["words"].sort(key=lambda w: w["t"])
        except Exception:  # noqa: BLE001
            timings = {}
    cues = []
    for scene in (1, 2, 3):
        text = VO_LINES[scene]
        words = text.split()
        chunks = _chunk_words(words)
        s_start, s_end = SCENE_WINDOWS[scene]
        line = timings.get(scene)
        total = len(words)
        bounds = line.get("words", []) if line else []
        if line:
            s_start = max(s_start, line["start"] - 0.15)
            s_end = min(s_end, line["end"] + 0.25)
        idx = 0
        n_chunks = len(chunks)
        for ci, ch in enumerate(chunks):
            a, b = idx, idx + len(ch)
            idx = b
            if bounds:
                n = len(bounds)
                ia = int(round(a * n / total))
                ib = int(round(b * n / total))
                ia = min(ia, n - 1)
                ib = min(max(ib, ia + 1), n)
                start = bounds[ia]["t"]
                end = bounds[ib - 1]["t"] + bounds[ib - 1]["d"] + 0.10
            else:
                span = (s_end - s_start)
                start = s_start + span * ci / n_chunks
                end = s_start + span * (ci + 1) / n_chunks
            if ci > 0:
                start = max(start, cues[-1][1] - 0.02)
            if ci < n_chunks - 1:
                end = max(start + 0.3, min(end, s_start + (s_end - s_start) * (ci + 1.18) / n_chunks))
            else:
                end = min(end, SCENE_WINDOWS[scene][1] + 0.2)
            if scene == 3:
                # never let captions cross the power-cut at 23.0s into the payoff shot
                if start < 23.0:
                    end = min(end, 22.95)
                elif start < 23.05:
                    start = 23.05
            cues.append((max(start, 0.1), max(end, start + 0.28), ch, scene))
    return cues


def _layout(words, fnt, max_w):
    """Wrap words into lines that fit max_w. Each word keeps its colour."""
    lines = []
    cur = []
    cur_w = 0.0
    space = fnt.getlength(" ")
    for w in words:
        cw = fnt.getlength(w)
        if cur and cur_w + space + cw > max_w:
            lines.append(cur)
            cur = []
            cur_w = 0.0
        cur_w += (space if cur else 0) + cw
        cur.append(w)
    if cur:
        lines.append(cur)
    return lines


def draw_caption(img, d, t, cues):
    """Draw the active caption cue onto the final 1080x1920 RGB frame."""
    active = None
    for c in cues:
        if c[0] <= t < c[1]:
            active = c
            break
    if not active:
        return
    start, end, words, _scene = active
    size = 60
    fnt = font("bold", size)
    max_w = 960

    # pop-in animation for the first 120 ms
    age = t - start
    pop = 1.0 + 0.10 * max(0.0, 1.0 - age / 0.14)
    if pop > 1.02:
        fnt = font("bold", int(size * pop))

    lines = _layout(words, fnt, max_w)
    if len(lines) > 3:
        lines = lines[:3]
    line_h = int(size * 1.14)
    total_h = line_h * len(lines)
    base_y = int(H * 0.752) - total_h // 2
    space = fnt.getlength(" ")

    for li, line in enumerate(lines):
        widths = [fnt.getlength(w) for w in line]
        line_w = sum(widths) + space * (len(line) - 1)
        x = (W - line_w) / 2.0
        y = base_y + li * line_h
        for w, ww in zip(line, widths):
            col = HOT.get(_clean(w), WHITE)
            d.text((x, y), w, font=fnt, fill=rgba(col), stroke_width=5,
                   stroke_fill=rgba((12, 10, 14)), anchor="la")
            x += ww + space
