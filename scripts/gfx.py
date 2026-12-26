"""Shared drawing helpers for the procedural cartoon renderer (Pillow only)."""
import math
import os

from PIL import Image, ImageDraw, ImageFont

SS = 2                       # supersampling factor
W, H = 1080, 1920
SW, SH = W * SS, H * SS
FPS = 24
SCENE_SECONDS = 10.0
FRAMES_PER_SCENE = int(round(FPS * SCENE_SECONDS))

RES = getattr(Image, "Resampling", Image)

FONT_DIRS = [
    "assets/fonts",
    "/usr/share/fonts/truetype/dejavu",
    "/usr/share/fonts/truetype/liberation",
]
FONT_FALLBACKS = {
    "title": ["Anton-Regular.ttf", "Poppins-ExtraBold.ttf", "DejaVuSans-Bold.ttf"],
    "bold": ["Poppins-ExtraBold.ttf", "DejaVuSans-Bold.ttf"],
}
_font_cache = {}


def font(kind, size):
    key = (kind, int(size))
    if key in _font_cache:
        return _font_cache[key]
    path = None
    for name in FONT_FALLBACKS.get(kind, FONT_FALLBACKS["bold"]):
        for d in FONT_DIRS:
            p = os.path.join(d, name)
            if os.path.exists(p):
                path = p
                break
        if path:
            break
    f = ImageFont.truetype(path, int(size)) if path else ImageFont.load_default()
    _font_cache[key] = f
    return f


def clamp(v, lo=0.0, hi=1.0):
    return lo if v < lo else hi if v > hi else v


def lerp(a, b, t):
    return a + (b - a) * t


def smoothstep(t):
    t = clamp(t)
    return t * t * (3.0 - 2.0 * t)


def ease_out(t):
    t = clamp(t)
    return 1.0 - (1.0 - t) ** 3


def ease_in(t):
    t = clamp(t)
    return t ** 3


def seg(t, a, b):
    """Normalised progress of t inside [a, b]."""
    if b <= a:
        return 1.0 if t >= b else 0.0
    return clamp((t - a) / (b - a))


def bump(t, a, b, fade_in=0.12, fade_out=0.12):
    """1 inside [a, b] with soft edges; 0 outside."""
    if t <= a or t >= b:
        return 0.0
    v = 1.0
    if fade_in > 0:
        v = min(v, clamp((t - a) / fade_in))
    if fade_out > 0:
        v = min(v, clamp((b - t) / fade_out))
    return v


def rgba(c, a=255):
    return (c[0], c[1], c[2], a)


def mix(c1, c2, t):
    t = clamp(t)
    return tuple(int(round(lerp(c1[i], c2[i], t))) for i in range(3))


def bez(p0, p1, p2, n=8):
    out = []
    for i in range(n + 1):
        t = i / n
        a = (1 - t) ** 2
        b = 2 * (1 - t) * t
        c = t * t
        out.append((a * p0[0] + b * p1[0] + c * p2[0], a * p0[1] + b * p1[1] + c * p2[1]))
    return out


def vgrad(size, stops):
    """Vertical gradient. stops = [(pos, (r,g,b)), ...] ascending, first pos 0."""
    w, h = size
    col = Image.new("RGB", (1, h))
    px = col.load()
    for y in range(h):
        u = y / max(1, h - 1)
        c = stops[0][1]
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= u <= p1:
                f = 0.0 if p1 == p0 else clamp((u - p0) / (p1 - p0))
                c = mix(c0, c1, f)
                break
            if u > p1:
                c = c1
        px[0, y] = c
    return col.resize((w, h), RES.BILINEAR)


def canvas(stops):
    """Supersampled RGB canvas painted with a vertical gradient.
    Drawing onto it with ImageDraw.Draw(img, 'RGBA') alpha-blends (glows, beams, shadows)."""
    return vgrad((SW, SH), stops)


def glow(d, cx, cy, r, color, strength=110, steps=5):
    """Cheap soft glow: stacked translucent circles, largest first."""
    for i in range(steps, 0, -1):
        rr = r * (i / steps)
        a = int(strength * 0.45 * (1.0 - (i - 1) / steps))
        if a < 3:
            continue
        d.ellipse([cx - rr, cy - rr, cx + rr, cy + rr], fill=rgba(color, a))


def checker_poly(base, pts, cell, c1, c2):
    """Fill a polygon with a two-colour checker pattern, pasted in place (RGB or RGBA base)."""
    xs = [p[0] for p in pts]
    ys = [p[1] for p in pts]
    x0 = int(max(0, math.floor(min(xs))))
    y0 = int(max(0, math.floor(min(ys))))
    x1 = int(min(base.width, math.ceil(max(xs))))
    y1 = int(min(base.height, math.ceil(max(ys))))
    w = x1 - x0
    h = y1 - y0
    if w <= 1 or h <= 1:
        return
    patch = Image.new("RGB", (w, h), c2)
    pd = ImageDraw.Draw(patch)
    cell = max(2, int(cell))
    for gy in range(0, h + cell, cell):
        for gx in range(0, w + cell, cell):
            if ((gx // cell) + (gy // cell)) % 2 == 0:
                pd.rectangle([gx, gy, gx + cell, gy + cell], fill=c1)
    mask = Image.new("L", (w, h), 0)
    md = ImageDraw.Draw(mask)
    md.polygon([(p[0] - x0, p[1] - y0) for p in pts], fill=255)
    base.paste(patch, (x0, y0), mask)


def apply_camera(img, zoom=1.0, fx=None, fy=None):
    """Post-process optical push-in on a finished 1080x1920 frame."""
    if zoom <= 1.0005:
        return img
    w, h = img.size
    if fx is None:
        fx = w / 2.0
    if fy is None:
        fy = h / 2.0
    cw = w / zoom
    ch = h / zoom
    x0 = min(max(0.0, fx - cw * (fx / w)), w - cw)
    y0 = min(max(0.0, fy - ch * (fy / h)), h - ch)
    box = (int(round(x0)), int(round(y0)), int(round(x0 + cw)), int(round(y0 + ch)))
    return img.crop(box).resize((w, h), RES.BILINEAR)


_VIG = None


def vignette():
    """Full-resolution dark corner vignette (RGBA) applied in finish()."""
    global _VIG
    if _VIG is None:
        small = Image.new("L", (54, 96), 0)
        px = small.load()
        for yy in range(96):
            for xx in range(54):
                nx = (xx / 53.0 - 0.5) * 2
                ny = (yy / 95.0 - 0.5) * 2
                r = math.sqrt(nx * nx * 0.85 + ny * ny)
                v = clamp((r - 0.62) / 0.55) ** 1.6
                px[xx, yy] = int(125 * v)
        mask = small.resize((W, H), Image.BILINEAR)
        vig = Image.new("RGBA", (W, H), (6, 7, 12, 0))
        vig.putalpha(mask)
        _VIG = vig
    return _VIG


def finish(frame, zoom=1.0, fx=None, fy=None):
    """Downsample a supersampled frame to the final 1080x1920 RGB frame, add
    the optical push-in and the vignette."""
    img = frame.resize((W, H), RES.LANCZOS).convert("RGB")
    if zoom > 1.0005:
        img = apply_camera(img, zoom, fx, fy)
    img = Image.alpha_composite(img.convert("RGBA"), vignette()).convert("RGB")
    return img


def shake(x, y, t, amp, freq=38.0):
    """Deterministic camera shake offset."""
    return (x + amp * math.sin(t * freq), y + amp * math.cos(t * freq * 1.31 + 1.1))
