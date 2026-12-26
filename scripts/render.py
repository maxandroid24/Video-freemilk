"""Procedural 3D-cartoon-style renderer for the Desi Batman short.

Each scene is drawn frame by frame with Pillow at 2x supersampling and piped raw
into ffmpeg (libx264). No AI video model needed; optional AI clips dropped into
assets/clips/sceneN.mp4 take priority over the procedural scene (see build.sh).
"""
import math
import os
import random
import subprocess
import time

from PIL import Image, ImageDraw

from gfx import (SS, W, H, SW, SH, FPS, FRAMES_PER_SCENE as FRAMES, clamp, lerp, smoothstep, ease_out,
                 ease_in, seg, bump, rgba, mix, glow, finish, canvas, vgrad, font, bez)
from chars import Pen, batman_body, bhola, kaalu, sheru, wrench, samosa
from captions import build_cues, draw_caption


def S(v):
    return int(round(v * SS))


# ==========================================================================
# SHARED BACKDROP PIECES
# ==========================================================================
def sun(frame, d, x, y, r, core=(255, 236, 176), halo=(255, 190, 90)):
    glow(d, S(x), S(y), S(r * 4.2), halo, 150, 6)
    glow(d, S(x), S(y), S(r * 2.2), core, 130, 5)
    d.ellipse([S(x - r), S(y - r), S(x + r), S(y + r)], fill=rgba(core))


def stars(d, t, rng_seed=11, count=90, y_max=1000):
    rnd = random.Random(rng_seed)
    for i in range(count):
        x = rnd.uniform(0, 1080)
        y = rnd.uniform(0, y_max)
        r = rnd.uniform(1.2, 3.4)
        ph = rnd.uniform(0, 6.28)
        tw = 0.55 + 0.45 * math.sin(t * 2.2 + ph)
        a = int(170 * tw + 50)
        d.ellipse([S(x - r), S(y - r), S(x + r), S(y + r)], fill=rgba((230, 236, 255), a))


def moon(d, x, y, r):
    glow(d, S(x), S(y), S(r * 3.4), (170, 196, 255), 90, 5)
    d.ellipse([S(x - r), S(y - r), S(x + r), S(y + r)], fill=rgba((232, 238, 250)))
    d.ellipse([S(x - r * 0.3), S(y - r * 0.4), S(x + r * 0.6), S(y + r * 0.5)], fill=rgba((214, 224, 242), 120))
    d.ellipse([S(x - r * 0.75), S(y - r * 0.1), S(x - r * 0.3), S(y + r * 0.3)], fill=rgba((208, 218, 238), 110))


def clouds(d, t, y, color, alpha=90, n=4):
    for k in range(n):
        cw = 300 + k * 60
        cx = ((k * 340 + t * (10 + k * 5)) % (1080 + cw)) - cw / 2
        cy = y + 40 * math.sin(k * 1.7)
        for j in range(4):
            d.ellipse([S(cx - cw * 0.5 + j * cw * 0.22), S(cy - 34 + (j % 2) * 14),
                       S(cx + cw * 0.1 + j * cw * 0.22), S(cy + 30)], fill=rgba(color, alpha))


def hut(d, x, base_y, w, h, wall, roof, lit=False, t=0.0):
    """Mud house with a thatched roof. x = centre."""
    d.rectangle([S(x - w / 2), S(base_y - h), S(x + w / 2), S(base_y)], fill=rgba(wall))
    d.polygon([(S(x - w * 0.62), S(base_y - h)), (S(x), S(base_y - h - w * 0.42)),
               (S(x + w * 0.62), S(base_y - h))], fill=rgba(roof))
    # door
    dh = h * 0.62
    d.rounded_rectangle([S(x - w * 0.14), S(base_y - dh), S(x + w * 0.14), S(base_y)],
                        radius=S(6), fill=rgba((36, 26, 22)))
    if lit:
        flick = 0.8 + 0.2 * math.sin(t * 7.0 + x)
        d.rectangle([S(x + w * 0.2), S(base_y - h * 0.72), S(x + w * 0.4), S(base_y - h * 0.5)],
                    fill=rgba(mix((40, 30, 24), (255, 196, 92), flick)))


def dust_puff(d, x, y, r, alpha, col=(226, 190, 146)):
    for k in range(3):
        rr = r * (1 - k * 0.22)
        d.ellipse([S(x - rr), S(y - rr * 0.62), S(x + rr), S(y + rr * 0.62)],
                  fill=rgba(col, int(alpha * (0.6 + 0.4 * k))))


# ==========================================================================
# SCENE 1 — Hook & Setup: The Bat-Bhains & Samosa Patrol (0-10s)
# ==========================================================================
STALL = dict(x=905, y=1275)


def scene1_world(t, stopped=False):
    frame = canvas([
        (0.00, (44, 46, 104)),
        (0.22, (118, 74, 122)),
        (0.40, (214, 110, 98)),
        (0.52, (250, 158, 88)),
        (0.60, (255, 206, 132)),
        (0.66, (240, 180, 108)),
        (0.74, (196, 136, 78)),
        (1.00, (128, 86, 50)),
    ])
    d = ImageDraw.Draw(frame, "RGBA")
    hz = 1180  # horizon

    sun(frame, d, 700, 1030, 62)
    clouds(d, t, 420, (255, 210, 160), 70, 4)
    clouds(d, t * 0.6, 640, (255, 186, 130), 55, 3)

    # distant ridge + mustard fields
    d.polygon([(0, S(hz)), (0, S(hz - 90)), (S(220), S(hz - 130)), (S(430), S(hz - 88)),
               (S(700), S(hz - 122)), (S(1080), S(hz - 84)), (S(1080), S(hz))], fill=rgba((150, 92, 96), 150))
    d.polygon([(0, S(hz)), (0, S(hz - 40)), (S(320), S(hz - 62)), (S(640), S(hz - 40)),
               (S(1080), S(hz - 58)), (S(1080), S(hz))], fill=rgba((236, 190, 62)))
    for k in range(70):
        fx = k * 16 + 4
        fy = hz - 56 + (k * 37 % 44)
        d.line([(S(fx), S(fy)), (S(fx + 3), S(fy - 22))], fill=rgba((170, 140, 34)), width=S(2.4))

    # village houses
    hut(d, 120, hz + 6, 190, 120, (150, 104, 76), (96, 66, 52), lit=True, t=t)
    hut(d, 300, hz + 2, 130, 84, (162, 114, 84), (86, 60, 48))
    hut(d, 470, hz + 4, 150, 96, (144, 100, 74), (92, 64, 52), lit=True, t=t)
    # overhead wires between poles
    for k, px in enumerate((60, 420, 800)):
        d.line([(S(px), S(hz + 4)), (S(px + 14), S(hz - 300))], fill=rgba((70, 52, 44)), width=S(7))
    for k in range(3):
        d.arc([S(-80), S(hz - 380 + k * 26), S(540), S(hz - 240 + k * 26)], 190, 350,
              fill=rgba((70, 52, 44), 200), width=S(2.4))
        d.arc([S(480), S(hz - 380 + k * 26), S(1120), S(hz - 240 + k * 26)], 190, 350,
              fill=rgba((70, 52, 44), 200), width=S(2.4))

    # dirt road
    d.polygon([(0, S(hz)), (S(1080), S(hz)), (S(1080), S(SH)), (0, S(SH))], fill=rgba((176, 124, 76)))
    d.polygon([(0, S(hz + 60)), (S(1080), S(hz + 60)), (S(1080), S(hz + 200)), (0, S(hz + 200))],
              fill=rgba((190, 136, 86)))
    for k in range(11):
        yy = hz + 80 + k * 70
        d.line([(S(60 + k * 30), S(yy)), (S(700 - k * 20), S(yy + 14))], fill=rgba((150, 100, 62), 150), width=S(5))
    for k in range(8):
        rx = 80 + k * 130
        d.ellipse([S(rx), S(hz + 150 + (k % 3) * 90), S(rx + 46), S(hz + 168 + (k % 3) * 90)],
                  fill=rgba((140, 96, 60), 130))

    # halwai stall (right foreground)
    sx, sy = STALL["x"], STALL["y"]
    # back pole + umbrella canopy
    d.line([(S(sx + 40), S(sy + 150)), (S(sx + 40), S(sy - 330))], fill=rgba((90, 62, 40)), width=S(12))
    for k, col in enumerate(((214, 92, 60), (250, 226, 180), (214, 92, 60), (250, 226, 180))):
        d.pieslice([S(sx - 250), S(sy - 470), S(sx + 290), S(sy - 90)], 190 + k * 22, 212 + k * 22,
                   fill=rgba(col))
    d.pieslice([S(sx - 250), S(sy - 470), S(sx + 290), S(sy - 90)], 180, 205, fill=rgba((214, 92, 60)))
    d.pieslice([S(sx - 250), S(sy - 470), S(sx + 290), S(sy - 90)], 288, 360, fill=rgba((250, 226, 180)))
    # counter / cart
    d.rounded_rectangle([S(sx - 180), S(sy - 30), S(sx + 200), S(sy + 190)], radius=S(12), fill=rgba((122, 82, 46)))
    d.rectangle([S(sx - 180), S(sy - 30), S(sx + 200), S(sy + 6)], fill=rgba((156, 110, 64)))
    d.polygon([(S(sx - 180), S(sy + 40)), (S(sx + 200), S(sy + 40)), (S(sx + 200), S(sy + 190)),
               (S(sx - 180), S(sy + 190))], fill=rgba((168, 56, 44), 230))
    for k in range(5):
        d.rectangle([S(sx - 170 + k * 78), S(sy + 56), S(sx - 138 + k * 78), S(sy + 170)],
                    fill=rgba((230, 190, 120), 200))
    # wheel
    d.ellipse([S(sx + 120), S(sy + 150), S(sx + 250), S(sy + 280)], fill=rgba((70, 48, 32)))
    d.ellipse([S(sx + 150), S(sy + 180), S(sx + 220), S(sy + 250)], fill=rgba((150, 108, 64)))

    # stove + kadhai of oil with sizzling samosas
    d.ellipse([S(sx - 110), S(sy - 96), S(sx + 40), S(sy - 30)], fill=rgba((34, 32, 36)))
    d.ellipse([S(sx - 116), S(sy - 110), S(sx + 46), S(sy - 54)], fill=rgba((60, 58, 64)))
    d.ellipse([S(sx - 98), S(sy - 104), S(sx + 28), S(sy - 66)], fill=rgba((196, 136, 40)))
    glow(d, S(sx - 36), S(sy - 88), S(90), (255, 190, 80), 80, 4)
    # flame
    for k in range(3):
        fx = sx - 92 + k * 30
        fl = 8 * math.sin(t * 22 + k * 2.1)
        d.polygon([(S(fx - 12), S(sy - 46)), (S(fx + fl), S(sy - 80)), (S(fx + 12), S(sy - 46))],
                  fill=rgba((255, 150, 40), 220))
    # steady oil bubbles + samosas frying
    for k in range(5):
        bx = sx - 88 + k * 24
        rr = 3 + 3 * abs(math.sin(t * 7 + k))
        d.ellipse([S(bx - rr), S(sy - 92 - rr), S(bx + rr), S(sy - 92 + rr)], fill=rgba((255, 214, 120), 210))
    # samosa pile on the counter
    pen = Pen(d, S(sx + 96), S(sy - 34), 0.9 * SS)
    samosa(pen, -22, -26, 24, 0.1)
    samosa(pen, 22, -26, 22, -0.15)
    samosa(pen, 0, -52, 24, 0.0)
    samosa(pen, -6, -96, 21, 0.12)
    # bowl of green chutney
    d.ellipse([S(sx + 96), S(sy - 60), S(sx + 148), S(sy - 34)], fill=rgba((170, 174, 180)))
    d.ellipse([S(sx + 102), S(sy - 58), S(sx + 142), S(sy - 40)], fill=rgba((96, 140, 52)))
    # steam from the kadhai
    for k in range(4):
        age = (t * 0.5 + k * 0.25) % 1.0
        wx = sx - 40 + 20 * math.sin(age * 6 + k * 2)
        wy = sy - 110 - age * 130
        rr = 16 + age * 34
        d.ellipse([S(wx - rr), S(wy - rr), S(wx + rr), S(wy + rr)], fill=rgba((255, 240, 214), int(64 * (1 - age))))
    # hanging bulb
    d.line([(S(sx - 160), S(sy - 360)), (S(sx - 160), S(sy - 250))], fill=rgba((50, 40, 30)), width=S(3))
    glow(d, S(sx - 160), S(sy - 240), S(66), (255, 220, 140), 130, 4)
    d.ellipse([S(sx - 172), S(sy - 254), S(sx - 148), S(sy - 230)], fill=rgba((255, 240, 186)))

    # ---- Bhola + Desi Batman ----
    bs = 1.02
    bx = 610 if stopped else 310 + 46 * t
    by = 1570
    lp = t * 2.6  # lazy plod
    # dust trail
    for k in range(5):
        age = (t * 0.9 + k * 0.2) % 1.0
        dx = bx - 150 * bs - age * 190
        dust_puff(d, dx, by - 14 - age * 26, 30 + age * 46, int(150 * (1 - age)))
    # Bhola
    bpen = Pen(d, S(bx), S(by), bs * SS)
    bhola(bpen, t, mood="lazy", charge=0.0, led_on=1.0, leg_phase=lp)
    # Batman riding on Bhola's hump
    bat_s = 0.60
    bat_x = bx - 30 * bs
    bat_y = by - 286 * bs + 6 * math.sin(lp)
    bat_pen = Pen(d, S(bat_x), S(bat_y), bat_s * SS)
    batman_body(bat_pen, frame, t, arm="down", mood="serious")

    # foreground mustard stalks + pebbles
    for k in range(9):
        px = 40 + k * 36
        sway = 8 * math.sin(t * 1.8 + k)
        d.line([(S(px), S(1880)), (S(px + sway), S(1640))], fill=rgba((120, 140, 44)), width=S(5))
        d.ellipse([S(px + sway - 12), S(1630), S(px + sway + 12), S(1654)], fill=rgba((240, 204, 60)))
    for k in range(6):
        rx = 200 + k * 160
        d.ellipse([S(rx), S(1830 + (k % 2) * 30), S(rx + 44), S(1852 + (k % 2) * 30)], fill=rgba((120, 84, 52), 190))

    # warm sun beam overlay
    d.polygon([(S(700), S(1000)), (0, S(300)), (0, S(760)), (S(420), S(1920))],
              fill=rgba((255, 200, 130), 26))
    return frame


def samosa_bowl(pen, t, dip, cy=-70.0):
    """Steel bowl of green chutney + plate of samosas resting on Bhola's back."""
    pen.ell(186, cy, 94, 32, (164, 168, 178))
    pen.ell(186, cy - 6, 86, 27, (92, 138, 52))
    pen.ell(186, cy - 9, 68, 18, (118, 164, 68))
    pen.ell(170, cy - 13, 11, 4.5, (170, 206, 110))
    # steel plate with samosas
    pen.ell(242, cy + 54, 76, 22, (188, 192, 200))
    pen.ell(242, cy + 51, 64, 15, (208, 212, 218))
    for i, (ox, rot) in enumerate(((-38, 0.12), (2, -0.2), (40, 0.3))):
        samosa(pen, 242 + ox, cy + 36, 21, rot)
    # chutney ripple when the samosa dips in
    if dip > 0.05:
        for k in range(2):
            rr = 14 + k * 22
            pen.ell(190, cy - 8, rr + 12 * dip, rr * 0.34 + 4 * dip, (150, 190, 96))


def scene1_closeup(tb, t):
    """Close-up of Desi Batman dead-seriously dipping and biting a samosa."""
    frame = scene1_world(6.6, stopped=True)
    d = ImageDraw.Draw(frame, "RGBA")

    bx, by = 610, 1570
    bs = 1.02
    bat_s = 0.60
    bat_x = bx - 30 * bs
    bat_y = by - 286 * bs
    pen = Pen(d, S(bat_x), S(bat_y), bat_s * SS)

    # timeline (tb from 0 at cut)
    dip = bump(tb, 0.05, 0.95, 0.15, 0.15)
    hand_lift = seg(tb, 0.95, 1.55)
    bite = seg(tb, 1.55, 1.72)
    chew = tb > 1.72

    # rest pose of the hand (local units, pen space): near chest
    hx, hy = 92.0, -352.0
    # bowl position (rests on Bhola's back)
    bx_l, by_l = 182.0, -112.0
    # mouth position
    mx_l, my_l = 18.0, -418.0

    if tb < 0.95:
        k = smoothstep(dip)
        hx = lerp(92, bx_l - 4, k)
        hy = lerp(-352, by_l + 6, k)
    elif tb < 1.55:
        k = smoothstep(hand_lift)
        hx = lerp(bx_l - 4, mx_l, k)
        hy = lerp(by_l + 6, my_l, k)
    elif tb < 2.15:
        hx, hy = mx_l, my_l
        # pull the hand back edge at an angle
        kk = ease_out(seg(tb, 1.66, 2.1))
        hx = lerp(mx_l, mx_l + 40, kk)
        hy = lerp(my_l, my_l + 26, kk)
    else:
        k = smoothstep(seg(tb, 2.15, 2.9))
        hx = lerp(mx_l + 40, 84, k)
        hy = lerp(my_l + 26, -300, k)

    # ----- draw the arm, hand and the animated samosa -----
    # shoulder at local (56, -388) -> elbow -> hand
    ex = (56 + hx) * 0.5 + 26
    ey = (-388 + hy) * 0.5 + 14
    pen.taper((56, -388), (ex, ey), 22, 18, (26, 28, 36))
    pen.taper((ex, ey), (hx, hy), 18, 14, (26, 28, 36))
    pen.ell(hx, hy, 20, 20, (46, 48, 62))

    # samosa size: shrinks after the bite
    sr = 62
    if bite > 0:
        sr = lerp(62, 30, smoothstep(bite)) if chew else 62
    srot = lerp(0.0, -0.35, smoothstep(dip)) if tb < 1.5 else -0.2
    # hold the samosa just above the fingers
    sx_l = hx + (6 if tb < 1.5 else 2)
    sy_l = hy - sr * 0.55
    samosa(pen, sx_l, sy_l, sr, srot)
    # bite chunk: half-circle notch taken out of the top-right corner
    if chew:
        pen.ell(sx_l + sr * 0.52, sy_l - sr * 0.42, sr * 0.46, sr * 0.46, (176, 124, 76))
        # crumbs flying
        for k in range(4):
            age = seg(tb, 1.72 + k * 0.02, 2.2)
            crx = sx_l + sr * 0.6 + age * (50 + k * 20)
            cry = sy_l - sr * 0.3 + age * age * 130 - 20 * k
            pen.ell(crx, cry, 4.5, 4.5, (236, 186, 90))

    # chutney bowl / plate foreground
    samosa_bowl(pen, t, dip)

    # mouth open/close while biting (drawn over the head)
    mouth_open = 0.0
    if tb > 1.25:
        mouth_open = max(0.0, 1 - abs(tb - 1.5) / 0.22)
    if mouth_open > 0.05:
        pen.ell(0, -442, 26, 22 * mouth_open, (70, 24, 22))
        pen.ell(0, -434, 16, 10 * mouth_open, (150, 66, 66))
    if chew:
        ch = abs(math.sin((tb - 1.72) * 13)) * 6
        pen.ell(0, -440, 18 + ch, 5 + ch * 0.6, (70, 24, 22))

    # chutney on the lip
    if chew:
        pen.ell(-8, -424, 9, 6, (104, 150, 58))

    zoom = lerp(2.05, 2.35, smoothstep(seg(tb, 0, 3.4)))
    return finish(frame, zoom, 640, 1030)


# ==========================================================================
# SCENE 1 DISPATCH
# ==========================================================================
def scene1(t):
    if t < 6.55:
        frame = scene1_world(t, stopped=False)
        zoom = lerp(1.0, 1.16, smoothstep(seg(t, 0.0, 6.4)))
        return finish(frame, zoom, 590, 1230)
    return scene1_closeup(t - 6.55, t)



# ==========================================================================
# SCENE 2 — Escalation: Nighttime Village Justice (10-20s)
# ==========================================================================
def batarang(d, cx, cy, r, rot, col=(40, 44, 58)):
    base = [(-1.0, -0.15), (-0.45, -0.42), (-0.25, -0.72), (0.0, -0.30), (0.25, -0.72),
            (0.45, -0.42), (1.0, -0.15), (0.42, 0.12), (0.2, 0.5), (0.0, 0.22),
            (-0.2, 0.5), (-0.42, 0.12)]
    ca, sa = math.cos(rot), math.sin(rot)
    pts = [(S(cx + (x * ca - y * sa) * r), S(cy + (x * sa + y * ca) * r)) for x, y in base]
    d.polygon(pts, fill=rgba(col))
    d.line(pts + [pts[0]], fill=rgba((150, 160, 186)), width=S(2.4), joint="curve")


def spark(d, cx, cy, r, t):
    glow(d, S(cx), S(cy), S(r * 2.2), (255, 226, 140), 170, 4)
    for k in range(9):
        a = t * 30 + k * math.pi * 2 / 9
        L = r * (0.55 + 0.45 * abs(math.sin(t * 41 + k * 1.7)))
        d.line([(S(cx), S(cy)), (S(cx + math.cos(a) * L), S(cy + math.sin(a) * L))],
               fill=rgba((255, 244, 190)), width=S(4))
    d.ellipse([S(cx - r * 0.28), S(cy - r * 0.28), S(cx + r * 0.28), S(cy + r * 0.28)], fill=rgba((255, 255, 235)))


def haystack(d, cx, base_y, t):
    w, h = 165, 190
    d.ellipse([S(cx - w), S(base_y - h), S(cx + w), S(base_y + 20)], fill=rgba((170, 136, 62)))
    d.ellipse([S(cx - w * 0.7), S(base_y - h * 1.15), S(cx + w * 0.7), S(base_y - h * 0.1)], fill=rgba((190, 156, 76)))
    for k in range(14):
        lx = cx - w + 24 + (k * 23) % (2 * w - 40)
        d.line([(S(lx), S(base_y - h * 0.95 + (k * 31) % 110)), (S(lx + 14), S(base_y - 12))],
               fill=rgba((212, 178, 92), 170), width=S(3))
    # straws sticking out
    for k in range(8):
        ang = -math.pi * (0.15 + 0.7 * k / 7)
        d.line([(S(cx + math.cos(ang) * w * 0.85), S(base_y - 30 + math.sin(ang) * h * 0.8)),
                (S(cx + math.cos(ang) * w * 1.12), S(base_y - 30 + math.sin(ang) * h * 1.0))],
               fill=rgba((206, 170, 84)), width=S(4))


def tractor(d, t):
    body = (196, 70, 48)
    body_d = (140, 48, 34)
    # rear wheel + front wheel
    for (wx, wy, r) in ((872, 1196, 104), (980, 1244, 64)):
        d.ellipse([S(wx - r), S(wy - r), S(wx + r), S(wy + r)], fill=rgba((24, 26, 34)))
        d.ellipse([S(wx - r * 0.62), S(wy - r * 0.62), S(wx + r * 0.62), S(wy + r * 0.62)], fill=rgba((84, 88, 102)))
        d.ellipse([S(wx - r * 0.24), S(wy - r * 0.24), S(wx + r * 0.24), S(wy + r * 0.24)], fill=rgba((160, 162, 174)))
        for k in range(10):
            a = k * math.pi / 5 + t * 1.5
            d.line([(S(wx + math.cos(a) * r * 0.7), S(wy + math.sin(a) * r * 0.7)),
                    (S(wx + math.cos(a) * r * 0.98), S(wy + math.sin(a) * r * 0.98))],
                   fill=rgba((14, 15, 20)), width=S(6))
    # chassis / bonnet / seat
    d.rounded_rectangle([S(744), S(1112), S(946), S(1180)], radius=S(10), fill=rgba(body))
    d.rounded_rectangle([S(724), S(1040), S(800), S(1130)], radius=S(12), fill=rgba(body))
    d.rectangle([S(724), S(1130), S(946), S(1160)], fill=rgba(body_d))
    d.rectangle([S(896), S(1034), S(956), S(1072)], fill=rgba((42, 44, 54)))
    d.line([(S(926), S(1072)), (S(924), S(1112))], fill=rgba(body_d), width=S(12))
    # steering
    d.line([(S(866), S(1112)), (S(846), S(1054))], fill=rgba((36, 38, 48)), width=S(8))
    d.line([(S(828), S(1052)), (S(862), S(1048))], fill=rgba((36, 38, 48)), width=S(10))
    # exhaust pipe
    d.line([(S(742), S(1040)), (S(730), S(966)), (S(740), S(944))], fill=rgba((70, 74, 86)), width=S(14))
    # headlight
    d.ellipse([S(716), S(1060), S(766), S(1102)], fill=rgba((224, 220, 190)))
    d.ellipse([S(722), S(1066), S(760), S(1096)], fill=rgba((150, 150, 140)))
    # battery box (target of the theft)
    d.rounded_rectangle([S(644), S(1128), S(716), S(1196)], radius=S(6), fill=rgba((38, 42, 56)))
    d.rectangle([S(644), S(1152), S(716), S(1162)], fill=rgba((120, 60, 44)))
    d.ellipse([S(660), S(1120), S(678), S(1138)], fill=rgba((190, 72, 56)))
    d.ellipse([S(688), S(1120), S(706), S(1138)], fill=rgba((70, 74, 86)))
    d.line([(S(668), S(1120)), (S(660), S(1160)), (S(700), S(1158))], fill=rgba((200, 160, 70)), width=S(5))
    # slight engine shudder
    sh = 1.6 * math.sin(t * 31)
    d.line([(S(732 + sh), S(944)), (S(744 + sh), S(910))], fill=rgba((150, 150, 160), 70), width=S(8))


def villager(d, x, y, s, t, ph=0.0):
    bob = s * 0.05 * math.sin(t * 8 + ph)
    col = (16, 20, 38)
    col_hi = (54, 60, 96)
    # legs
    d.line([(S(x - s * 0.09), S(y - s * 0.42)), (S(x - s * 0.12), S(y))], fill=rgba(col), width=S(s * 0.1))
    d.line([(S(x + s * 0.09), S(y - s * 0.42)), (S(x + s * 0.12), S(y))], fill=rgba(col), width=S(s * 0.1))
    # torso
    d.polygon([(S(x - s * 0.15), S(y - s * 0.42 + bob)), (S(x - s * 0.13), S(y - s * 0.74 + bob)),
               (S(x + s * 0.13), S(y - s * 0.74 + bob)), (S(x + s * 0.15), S(y - s * 0.42 + bob))],
              fill=rgba(col_hi))
    # raised cheering arms
    for sx, off in ((-1, 0.0), (1, 0.6)):
        wave = 0.07 * math.sin(t * 9 + ph + off)
        d.line([(S(x + sx * s * 0.12), S(y - s * 0.7 + bob)),
                (S(x + sx * s * 0.26), S(y - s * 0.95 + bob)),
                (S(x + sx * (s * 0.24 + wave * s)), S(y - s * 1.16 + bob))],
               fill=rgba(col_hi), width=S(s * 0.075), joint="curve")
        d.ellipse([S(x + sx * (s * 0.24 + wave * s) - s * 0.045), S(y - s * 1.2 + bob),
                   S(x + sx * (s * 0.24 + wave * s) + s * 0.045), S(y - s * 1.11 + bob)], fill=rgba(col))
    # head
    d.ellipse([S(x - s * 0.1), S(y - s * 0.98 + bob), S(x + s * 0.1), S(y - s * 0.78 + bob)], fill=rgba(col))
    # chhota lantern
    if off > 0.1:
        lx, ly = x + s * 0.26, y - s * 1.22 + bob
        glow(d, S(lx), S(ly), S(s * 0.3), (255, 196, 90), 110, 4)
        d.ellipse([S(lx - s * 0.05), S(ly - s * 0.07), S(lx + s * 0.05), S(ly + s * 0.07)], fill=rgba((255, 214, 120)))


def scene2(t):
    frame = canvas([
        (0.00, (6, 9, 28)),
        (0.28, (10, 15, 44)),
        (0.48, (17, 25, 60)),
        (0.58, (24, 34, 74)),
        (0.66, (30, 42, 82)),
        (0.80, (22, 30, 62)),
        (1.00, (12, 16, 36)),
    ])
    d = ImageDraw.Draw(frame, "RGBA")
    hz = 1250

    stars(d, t, 23, 110, 980)
    moon(d, 862, 300, 62)
    clouds(d, t * 0.5, 340, (50, 62, 110), 70, 3)
    clouds(d, t * 0.28, 620, (44, 56, 100), 50, 3)

    # ridge + huts
    d.polygon([(0, S(hz + 30)), (0, S(hz - 60)), (S(220), S(hz - 118)), (S(430), S(hz - 64)),
               (S(700), S(hz - 100)), (S(1080), S(hz - 52)), (S(1080), S(hz + 30))],
              fill=rgba((16, 22, 46)))
    hut(d, 150, hz + 22, 210, 132, (44, 46, 76), (28, 30, 56), lit=True, t=t)
    hut(d, 400, hz + 16, 140, 92, (40, 44, 72), (26, 28, 54), lit=True, t=t)
    hut(d, 650, hz + 20, 160, 104, (42, 46, 74), (26, 30, 54))
    hut(d, 880, hz + 14, 150, 110, (44, 48, 76), (26, 30, 54), lit=True, t=t)

    # courtyard ground
    gy = hz + 44
    d.polygon([(0, S(gy)), (S(1080), S(gy)), (S(1080), S(SH)), (0, S(SH))], fill=rgba((42, 50, 80)))
    d.polygon([(S(0), S(gy)), (S(1080), S(gy)), (S(1080), S(gy + 42)), (0, S(gy + 42))], fill=rgba((54, 64, 96), 180))
    rnd = random.Random(5)
    for k in range(26):
        px = rnd.uniform(40, 1040)
        py = rnd.uniform(gy + 70, 1900)
        rw = rnd.uniform(26, 90)
        rh = rnd.uniform(8, 22)
        d.ellipse([S(px - rw), S(py - rh), S(px + rw), S(py + rh)],
                  fill=rgba((54, 64, 98), 120) if k % 2 else rgba((32, 38, 64), 130))

    # ---- neem tree canopy, top-left ----
    d.line([(S(-30), S(70)), (S(260), S(150)), (S(540), S(156))], fill=rgba((28, 24, 26)), width=S(30), joint="curve")
    for k, (cx, cy, rx, ry) in enumerate(((80, 110, 120, 78), (200, 80, 110, 66), (330, 120, 118, 70),
                                          (450, 96, 100, 58), (540, 160, 70, 40))):
        d.ellipse([S(cx - rx), S(cy - ry), S(cx + rx), S(cy + ry)], fill=rgba((22, 46, 38)))
        d.ellipse([S(cx - rx * 0.8), S(cy - ry * 0.9), S(cx + rx * 0.5), S(cy + ry * 0.2)], fill=rgba((34, 66, 48)))
    for k in range(9):
        tx = 60 + k * 58
        sway = 8 * math.sin(t * 1.4 + k)
        d.line([(S(tx), S(170)), (S(tx + sway), S(170 + 40 + (k * 13) % 40))],
               fill=rgba((30, 56, 42)), width=S(5))

    # ---- streetlamp, right ----
    lx, ly = 930, 700
    d.line([(S(1016), S(1300)), (S(1010), S(760)), (S(lx), S(742))], fill=rgba((48, 54, 78)), width=S(13), joint="curve")
    d.rounded_rectangle([S(lx - 34), S(ly + 24), S(lx + 34), S(ly + 52)], radius=S(10), fill=rgba((70, 78, 104)))
    flick = max(0.0, 0.72 + 0.28 * math.sin(t * 17) * math.sin(t * 5.3 + 1.0))
    flick = clamp(flick, 0.25, 1.0)
    glow(d, S(lx), S(ly + 52), S(250), (255, 208, 120), int(150 * flick), 6)
    d.polygon([(S(lx - 20), S(ly + 52)), (S(lx + 20), S(ly + 52)), (S(lx + 250), S(1340)), (S(lx - 330), S(1340))],
              fill=rgba((255, 206, 120), int(26 * flick)))
    d.ellipse([S(lx - 22), S(ly + 34), S(lx + 22), S(ly + 60)], fill=rgba((255, 236, 176)))

    # ---- tractor + haystack ----
    tractor(d, t)
    haystack(d, 978, 1452, t)
    # moon rim on haystack
    d.arc([S(978 - 165), S(1452 - 190), S(978 + 165), S(1472)], 200, 330, fill=rgba((235, 214, 140), 120), width=S(7))

    # ---- state timeline ----
    tt = t
    # Kaalu wrenching 0..2.62, recoil 2.62, flee 3.0..4.3
    fear = smoothstep(seg(tt, 2.62, 2.78))
    kx = 540.0
    ky = 1400.0
    if 2.62 <= tt < 3.0:
        kx = lerp(540, 556, ease_out(seg(tt, 2.62, 2.9)))
    elif tt >= 3.0:
        kx = lerp(556, 878, smoothstep(seg(tt, 3.0, 4.35)))
        ky -= 14 * abs(math.sin(tt * 13)) * (1.0 if tt < 4.35 else 0.0)

    # ---- Batman drop (1.55..1.95) ----
    b_land = tt >= 1.95
    if tt >= 1.55:
        if not b_land:
            bat_y = lerp(-460, 1428, ease_in(seg(tt, 1.55, 1.95)))
            bat_arm = "hero"
            bat_mood = "serious"
        else:
            bat_y = 1428
            bat_arm = "hero" if tt < 2.25 else "point"
            bat_mood = "serious"
        sq = 1.0 - 0.16 * bump(tt, 1.95, 2.28, 0.0, 0.18)
        # batarang flies 2.25..2.62 from his hand to the wrench
        if 2.2 <= tt < 2.7:
            p = seg(tt, 2.25, 2.62)
            brx = lerp(420, 626, p)
            bry = lerp(1080, 1160, p) - 96 * math.sin(math.pi * p)
            batarang(d, brx, bry, 34, tt * 22.0)
        # landing dust
        if 1.95 <= tt < 3.0:
            age = (tt - 1.95)
            for k in range(7):
                ang = k * math.pi * 2 / 7
                rr = 60 + age * 200
                dust_puff(d, 285 + math.cos(ang) * rr, 1420 + math.sin(ang) * rr * 0.28,
                          26 + age * 22, int(max(0.0, 140 - age * 150)))
        bpen = Pen(d, S(285), S(bat_y), 0.74 * sq * SS)
        batman_body(bpen, frame, tt, arm=bat_arm, mood=bat_mood)

    # ---- Kaalu ----
    if tt < 2.62:
        wrench(pen0(d), 626, 1198, 0.5 + 0.55 * math.sin(tt * 6.5), 1.0)
    elif tt >= 2.62:
        # wrench knocked away, spinning off to the right
        age = tt - 2.62
        wx = 626 + age * 640
        wy = 1198 - age * 520 + age * age * 470
        if wy < 1700:
            wrench(pen0(d), wx, wy, age * 14.0, 1.0)
        # batarang ricochets back past Batman and off-screen
        if 2.66 <= tt < 3.1:
            p2 = seg(tt, 2.66, 3.05)
            bxr = lerp(626, 150, p2)
            byr = lerp(1160, 1040, p2) - 70 * math.sin(math.pi * p2)
            batarang(d, bxr, byr, 32, tt * 26.0)
    kpen = Pen(d, S(kx), S(ky), 0.86 * SS)
    kaalu(kpen, tt, fear=fear, crouch=8 * fear, rub=1.0 if tt < 2.62 else 0.0)
    if 2.6 <= tt < 2.95:
        spark(d, 640, 1150, 54, tt)

    # ---- Bhola charge 3.15..5.4, then pull up next to Kaalu ----
    if tt >= 3.05:
        p = smoothstep(seg(tt, 3.15, 5.35))
        bhx = lerp(-420, 628, p)
        bhy = 1480
        charging = 1.0 if tt < 5.5 else lerp(1.0, 0.15, smoothstep(seg(tt, 5.5, 6.0)))
        bh_pen = Pen(d, S(bhx), S(bhy), 1.06 * SS)
        # dust kicked up behind the charge
        if tt < 5.6:
            for k in range(4):
                age = (tt * 1.7 + k * 0.22) % 1.0
                dust_puff(d, bhx - 170 - age * 220, bhy - 8 - age * 26, 34 + age * 46,
                          int(130 * (1 - age) * charging))
        bhola(bh_pen, tt, mood="shock" if charging > 0.6 else "lazy",
              charge=charging, led_on=1.0, leg_phase=tt * (11.0 if charging > 0.5 else 3.2))
        # headlight cone sweep
        if charging > 0.5:
            glow(d, S(bhx + 230), S(bhy - 232), S(150), (255, 232, 150), 110, 5)

    # ---- villagers cheer from 4.4 ----
    ch = smoothstep(seg(tt, 4.4, 4.9))
    if ch > 0.02:
        for i, (vx, vy, vs, ph) in enumerate(((70, 1320, 150, 0.0), (232, 1300, 132, 1.2),
                                              (1012, 1318, 140, 2.3))):
            villager(d, vx, vy, vs * ch, tt, ph)

    # ---- camera ----
    zoom = lerp(1.0, 1.07, smoothstep(seg(tt, 0.0, 10.0)))
    if 1.95 <= tt < 2.4:
        amp = 16 * math.exp(-9 * (tt - 1.95))
    else:
        amp = 0.0
    fx = 585 + amp * math.sin(tt * 60)
    fy = 1150
    return finish(frame, zoom, fx, fy)


def pen0(d):
    return Pen(d, 0, 0, SS)



# ==========================================================================
# SCENE 3 — Transformation & Payoff: The Ultimate Enemy (20-30s)
# ==========================================================================
def bat_signal(d, cx, cy, r, t, on=1.0, beam=True):
    """Makeshift wedding halogen spotlight with a cardboard bat cutout."""
    if on > 0.02:
        glow(d, S(cx), S(cy), S(r * 3.4), (255, 240, 180), int(140 * on), 6)
        if beam:
            d.polygon([(S(cx - r * 0.72), S(cy - 6)), (S(cx + r * 0.72), S(cy - 6)),
                       (S(cx + r * 4.4), S(-60)), (S(cx - r * 4.4), S(-60))],
                      fill=rgba((255, 244, 200), int(70 * on)))
            # the bat silhouette thrown into the sky
            bs = r * 3.0
            bx, by = cx, 150
            pts = [(-1.0, 0.05), (-0.62, -0.20), (-0.52, -0.52), (-0.28, -0.34), (-0.16, -0.62),
                   (0.0, -0.34), (0.16, -0.62), (0.28, -0.34), (0.52, -0.52), (0.62, -0.20),
                   (1.0, 0.05), (0.52, 0.22), (0.34, 0.56), (0.14, 0.30), (0.0, 0.62),
                   (-0.14, 0.30), (-0.34, 0.56), (-0.52, 0.22)]
            d.polygon([(S(bx + x * bs), S(by + y * bs)) for x, y in pts], fill=rgba((18, 22, 40), int(235 * on)))
            glow(d, S(bx), S(by + 20), S(bs * 1.1), (255, 246, 210), int(50 * on), 4)
    # the physical lamp: canister + cardboard cutout + stand
    d.rounded_rectangle([S(cx - r * 0.8), S(cy - r * 0.7), S(cx + r * 0.8), S(cy + r * 0.72)],
                        radius=S(14), fill=rgba((64, 68, 80)))
    d.ellipse([S(cx - r * 0.8), S(cy - r * 0.8), S(cx + r * 0.8), S(cy + r * 0.8)], fill=rgba((88, 92, 106)))
    d.ellipse([S(cx - r * 0.66), S(cy - r * 0.66), S(cx + r * 0.66), S(cy + r * 0.66)],
              fill=rgba(mix((70, 74, 88), (255, 248, 206), on)))
    if on > 0.05:
        d.ellipse([S(cx - r * 0.42), S(cy - r * 0.42), S(cx + r * 0.42), S(cy + r * 0.42)],
                  fill=rgba((255, 255, 240)))
    # cardboard bat cutout clipped in front of the lamp
    cut = [(-0.95, 0.10), (-0.58, -0.12), (-0.48, -0.46), (-0.26, -0.30), (-0.14, -0.54),
           (0.0, -0.28), (0.14, -0.54), (0.26, -0.30), (0.48, -0.46), (0.58, -0.12),
           (0.95, 0.10), (0.48, 0.28), (0.30, 0.56), (0.12, 0.32), (0.0, 0.58),
           (-0.12, 0.32), (-0.30, 0.56), (-0.48, 0.28)]
    d.polygon([(S(cx + x * r * 1.24), S(cy + 20 + y * r * 1.24)) for x, y in cut],
              fill=rgba((30, 24, 20)))
    # masking tape
    d.rectangle([S(cx - r * 1.0), S(cy - r * 0.1), S(cx - r * 0.62), S(cy + r * 0.06)], fill=rgba((214, 198, 150)))
    d.rectangle([S(cx + r * 0.62), S(cy - r * 0.1), S(cx + r * 1.0), S(cy + r * 0.06)], fill=rgba((214, 198, 150)))
    # tripod
    d.line([(S(cx - 30), S(cy + r * 0.8)), (S(cx - 70), S(cy + r * 0.8 + 150))], fill=rgba((70, 74, 90)), width=S(12))
    d.line([(S(cx + 30), S(cy + r * 0.8)), (S(cx + 70), S(cy + r * 0.8 + 150))], fill=rgba((70, 74, 90)), width=S(12))
    d.line([(S(cx), S(cy + r * 0.8)), (S(cx), S(cy + r * 0.8 + 160))], fill=rgba((92, 96, 112)), width=S(14))
    # dangling wire
    d.arc([S(cx + 40), S(cy + r * 0.6), S(cx + 300), S(cy + r * 0.8 + 260)], 200, 20, fill=rgba((40, 40, 50)), width=S(6))


def transformer_pole(d, t, lever_down=0.0, spark_on=0.0):
    """Rusty village pole (x=620) with transformer drum and main breaker lever.
    Returns the lever knob position in scene pixels."""
    px = 620
    # concrete pole
    d.rectangle([S(px - 27), S(340), S(px + 27), S(1740)], fill=rgba((80, 72, 66)))
    d.rectangle([S(px - 27), S(340), S(px - 9), S(1740)], fill=rgba((104, 94, 84)))
    d.rectangle([S(px + 9), S(340), S(px + 27), S(1740)], fill=rgba((58, 52, 48)))
    # cross arm + insulators
    d.rectangle([S(px - 126), S(476), S(px + 126), S(502)], fill=rgba((64, 56, 50)))
    for ix in (px - 92, px + 92):
        d.rounded_rectangle([S(ix - 16), S(432), S(ix + 16), S(478)], radius=S(6), fill=rgba((120, 128, 140)))
        d.rounded_rectangle([S(ix - 22), S(440), S(ix + 22), S(456)], radius=S(4), fill=rgba((206, 210, 216)))
    # sagging wires
    for k in range(3):
        y0 = 448 + k * 10
        d.arc([S(-300), S(y0 - 30 + k * 6), S(px + 80), S(y0 + 210)], 190, 354, fill=rgba((28, 28, 40)), width=S(4))
        d.arc([S(px - 80), S(y0 - 50 + k * 6), S(1300), S(y0 + 260)], 186, 350, fill=rgba((28, 28, 40)), width=S(4))

    # transformer drum
    tx, ty, tr = px, 790, 118
    d.ellipse([S(tx - tr), S(ty - tr * 1.05), S(tx + tr), S(ty + tr * 1.05)], fill=rgba((66, 74, 86)))
    d.ellipse([S(tx - tr * 0.82), S(ty - tr * 0.9), S(tx + tr * 0.5), S(ty + tr * 0.2)], fill=rgba((92, 102, 118)))
    for k in range(7):
        ry = ty - tr + 26 + k * 32
        d.arc([S(tx - tr), S(ry - 40), S(tx + tr), S(ry + 120)], 200, 340, fill=rgba((48, 54, 66)), width=S(8))
    rnd = random.Random(3)
    for k in range(9):
        rx = tx - tr + 10 + rnd.uniform(0, tr * 1.8)
        d.line([(S(rx), S(ty - 20 + rnd.uniform(0, 40))),
                (S(rx + rnd.uniform(-6, 6)), S(ty + 30 + rnd.uniform(0, 70)))],
               fill=rgba((132, 82, 46), 170), width=S(rnd.uniform(4, 9)))
    # hazard sticker
    d.polygon([(S(tx + 46), S(ty + 20)), (S(tx + 94), S(ty + 20)), (S(tx + 70), S(ty + 66))],
              fill=rgba((228, 190, 50)))
    d.line([(S(tx + 62), S(ty + 34)), (S(tx + 70), S(ty + 48)), (S(tx + 78), S(ty + 34))],
           fill=rgba((30, 28, 26)), width=S(6))

    # nailed name plate
    d.rectangle([S(px - 84), S(1236), S(px + 84), S(1290)], fill=rgba((44, 40, 36)))
    d.rectangle([S(px - 80), S(1240), S(px + 80), S(1286)], fill=rgba((72, 64, 52)))
    d.text((S(px), S(1263)), "BIJLI VIBHAG", font=font("bold", S(19)), fill=rgba((238, 226, 190)), anchor="mm")

    # breaker box + lever (pivot 640,1400; knob follows Sheru's paw)
    d.rounded_rectangle([S(px - 66), S(1318), S(px + 72), S(1476)], radius=S(12), fill=rgba((72, 76, 88)))
    d.rounded_rectangle([S(px - 48), S(1340), S(px + 54), S(1420)], radius=S(8), fill=rgba((40, 42, 52)))
    pvx, pvy = px + 20, 1400
    knx = 697.0
    kny = 1376.7 + 73.5 * clamp(lever_down)
    d.line([(S(pvx), S(pvy)), (S(knx), S(kny))], fill=rgba((184, 188, 198)), width=S(16))
    d.line([(S(pvx), S(pvy)), (S(knx), S(kny))], fill=rgba((126, 130, 142)), width=S(6))
    d.ellipse([S(pvx - 18), S(pvy - 18), S(pvx + 18), S(pvy + 18)], fill=rgba((96, 100, 114)))
    d.rounded_rectangle([S(knx - 26), S(kny - 20), S(knx + 26), S(kny + 20)], radius=S(9), fill=rgba((198, 62, 48)))
    d.rounded_rectangle([S(knx - 15), S(kny - 11), S(knx + 15), S(kny + 1)], radius=S(5), fill=rgba((236, 116, 92)))

    if spark_on > 0.02:
        spark(d, px, 700, 70, t)
    return knx, kny


def scene3(t):
    cut = 3.0  # global 23.0s: the breaker drops, the soundtrack dies

    # ---- A: rooftop with the Bat-Signal (0 .. 3.0) ----
    if t < cut:
        frame, d = _rooftop_bg(t, lit=1.0)
        # power flicker just before the kill
        flick = 1.0
        if t > 2.55:
            flick = 0.25 + 0.6 * abs(math.sin((t - 2.55) * 34.0))
        on = 0.0
        if t >= 1.15:
            on = flick
        bat_signal(d, 250, 1171, 86, t, on=on)

        arm = "signal" if (1.0 <= t < 2.3 or 2.55 <= t < cut) else "down"
        bb = Pen(d, S(750), S(1404), 0.82 * SS)
        batman_body(bb, frame, t, arm=arm, mood="serious", sweat=0.0, fan=8 * math.sin(t * 9))
        bh = Pen(d, S(470), S(1436), 0.9 * SS)
        bhola(bh, t, mood="shock" if 2.55 <= t < cut else "lazy", led_on=flick)

        if t < 1.15:
            zoom = lerp(1.1, 1.0, smoothstep(seg(t, 0, 1.15)))
            fx, fy = 560, 1180
        elif t < 2.3:
            zoom = lerp(1.0, 1.06, smoothstep(seg(t, 1.15, 2.3)))
            fx, fy = 400, 1120
        else:
            zoom = lerp(1.06, 1.0, smoothstep(seg(t, 2.3, 2.9)))
            fx, fy = 400, 1120
        amp = 6.0 * seg(t, 2.55, cut)
        return finish(frame, zoom, fx + amp * math.sin(t * 70), fy)

    # ---- B: transformer pole cutaway (3.0 .. 4.6): the Desi Boss pulls the breaker ----
    if t < 4.6:
        lt = t - cut  # 0 .. 1.6
        frame = canvas([
            (0.00, (5, 8, 24)),
            (0.45, (10, 16, 40)),
            (0.58, (20, 26, 56)),
            (0.66, (34, 38, 66)),
            (1.00, (18, 20, 40)),
        ])
        d = ImageDraw.Draw(frame, "RGBA")
        stars(d, t, 41, 70, 860)
        moon(d, 880, 250, 54)
        # far roofs, then the row of village lights (they die when the breaker drops)
        d.polygon([(0, S(1500)), (0, S(1400)), (S(260), S(1340)), (S(520), S(1392)),
                   (S(820), S(1348)), (S(1080), S(1400)), (S(1080), S(1500))], fill=rgba((18, 22, 48)))
        hut(d, 160, 1520, 210, 126, (30, 34, 62), (18, 20, 44))
        hut(d, 930, 1520, 200, 130, (30, 34, 62), (18, 20, 44))
        lever_down = smoothstep(seg(lt, 0.02, 0.38))
        lights_on = lever_down < 0.98
        rndw = random.Random(13)
        for k in range(12):
            lx = 50 + k * 88 + rndw.uniform(-14, 14)
            ly = 1548 + rndw.uniform(-8, 12)
            if lights_on:
                glow(d, S(lx), S(ly), S(46), (255, 190, 90), 90, 3)
                d.ellipse([S(lx - 6), S(ly - 6), S(lx + 6), S(ly + 6)], fill=rgba((255, 200, 96), 235))
            else:
                d.ellipse([S(lx - 5), S(ly - 5), S(lx + 5), S(ly + 5)], fill=rgba((44, 40, 44)))
        d.rectangle([0, S(1560), S(1080), S(SH)], fill=rgba((28, 32, 56)))
        d.line([(0, S(1560)), (S(1080), S(1560))], fill=rgba((44, 50, 80)), width=S(4))

        spark_on = 1.0 if (0.02 <= lt < 0.50) else 0.0
        kn = transformer_pole(d, t, lever_down=lever_down, spark_on=spark_on)
        # Sheru the Desi Boss, paw glued to the breaker handle
        sbase, ssc = 1635.0, 1.05
        spen = Pen(d, S(800), S(sbase), ssc * SS)
        sheru(spen, t, smirk=1.0, lever_down=lever_down)
        spaw = (800 - 98 * ssc, sbase - (246 - 70 * lever_down) * ssc)
        d.line([(S(spaw[0]), S(spaw[1])), (S(kn[0]), S(kn[1]))], fill=rgba((150, 150, 160)), width=S(12))
        d.ellipse([S(kn[0] - 16), S(kn[1] - 16), S(kn[0] + 16), S(kn[1] + 16)], fill=rgba((150, 116, 74)))
        if 0.02 <= lt < 0.50:
            spark(d, kn[0], kn[1], 34, t)
        # aviator glint as the lights die
        if lt >= 0.36:
            gr = seg(lt, 0.36, 0.85)
            gx = 740 + 90 * gr
            gy = 1120 + (gr - 0.5) * 20
            d.line([(S(gx - 26), S(gy + 16)), (S(gx + 26), S(gy - 16))],
                   fill=rgba((230, 240, 255), int(210 * (1 - gr))), width=S(7))
        # 0.2 s black flash at the cut, then normal moonlight
        zoom = lerp(1.04, 1.0, smoothstep(seg(lt, 0.0, 1.2)))
        img = finish(frame, zoom, 650, 1080)
        fl = 0.0
        if lt < 0.18:
            fl = 0.85 * (1.0 - lt / 0.18)
        if fl > 0.01:
            dk = Image.new("RGB", (W, H), (0, 0, 0))
            img = Image.blend(img, dk, max(0.0, min(1.0, fl)))
        return img

    # ---- C: dark rooftop payoff (4.6 .. 10): the real enemy wins ----
    frame, d = _rooftop_bg(t, lit=0.0, dead=True)
    bat_signal(d, 430, 1171, 86, t, on=0.0)
    # Batman hopelessly smacks the dead spotlight, then gives up and fans himself
    smack = 0.0
    if t < 5.75:
        smack = abs(math.sin((t - 4.6) * 11.0))
    bb = Pen(d, S(630), S(1404), 0.85 * SS)
    batman_body(bb, frame, t, arm="fan" if t >= 5.75 else "down",
                mood="wince" if t < 7.2 else "serious", sweat=1.0, fan=10 * math.sin(t * 9))
    if t < 5.75:
        # arm stretched over to thump the dead lamp housing
        hp = bb
        hp.taper((-56, -388), (-128, -352 - 46 * smack), 22, 18, (26, 28, 36))
        hp.taper((-128, -352 - 46 * smack), (-176, -318 - 62 * smack), 18, 14, (26, 28, 36))
        hp.ell(-184, -310 - 64 * smack, 19, 19, (46, 48, 62))
        if smack > 0.82:
            spark(d, 474, 1141, 30, t)
    bh = Pen(d, S(300), S(1446), 0.92 * SS)
    bhola(bh, t, mood="sigh" if t > 6.4 else "lazy", led_on=0.22)
    # mosquitoes drifting in the moonlight
    for k in range(3):
        mx = 620 + 90 * math.sin(t * 0.9 + k * 2.1) + k * 40
        my = 760 + 50 * math.cos(t * 1.3 + k * 1.3)
        d.ellipse([S(mx - 3), S(my - 3), S(mx + 3), S(my + 3)], fill=rgba((200, 200, 210), 180))
        d.line([(S(mx - 8), S(my - 2)), (S(mx + 8), S(my + 2))], fill=rgba((200, 200, 210), 90), width=S(2))
    zoom = lerp(1.0, 1.08, smoothstep(seg(t, 4.6, 10.0)))
    return finish(frame, zoom, 520, 1150)


def _rooftop_bg(t, lit=1.0, dead=False):
    """Night rooftop: sky, moon, skyline of village roofs, parapet, water tank."""
    frame = canvas([
        (0.00, (5, 8, 26)),
        (0.30, (10, 16, 46)),
        (0.52, (18, 28, 66)),
        (0.64, (28, 40, 82)),
        (0.72, (22, 28, 58)),
        (1.00, (8, 12, 30)),
    ])
    d = ImageDraw.Draw(frame, "RGBA")
    stars(d, t, 77, 120, 1050)
    moon(d, 838, 286, 66)
    clouds(d, t * 0.4, 380, (48, 60, 108), 64, 3)
    clouds(d, t * 0.22, 700, (40, 52, 96), 44, 3)

    # distant village skyline
    rnd = random.Random(9)
    for k in range(16):
        bx = k * 74 - 20
        bh = 120 + (k * 53 % 150)
        bw = 96 + (k * 37 % 70)
        d.rectangle([S(bx), S(1400 - bh), S(bx + bw), S(1400)], fill=rgba((14, 20, 44)))
        d.polygon([(S(bx - 12), S(1400 - bh)), (S(bx + bw / 2), S(1400 - bh - bw * 0.34)),
                   (S(bx + bw + 12), S(1400 - bh))], fill=rgba((10, 16, 38)))
        if lit > 0.5 and k % 3 == 0:
            d.rectangle([S(bx + 22), S(1400 - bh + 30), S(bx + 42), S(1400 - bh + 56)],
                        fill=rgba((255, 206, 110), 220))
        if k % 5 == 1:
            d.line([(S(bx + bw + 20), S(1400)), (S(bx + bw + 24), S(1180))], fill=rgba((12, 16, 34)), width=S(6))
            d.line([(S(bx + bw + 4), S(1200)), (S(bx + bw + 44), S(1200))], fill=rgba((12, 16, 34)), width=S(6))

    # terrace floor + parapet
    d.rectangle([S(0), S(1400), S(1080), S(SH)], fill=rgba((44, 48, 66)))
    d.rectangle([S(0), S(1400), S(1080), S(1436)], fill=rgba((64, 68, 88)))
    for k in range(5):
        d.line([(S(40 + k * 230), S(1436)), (S(40 + k * 230 + (k % 2) * 30), S(SH))],
               fill=rgba((34, 38, 56), 170), width=S(6))
    # water tank on the left + clothesline
    d.rounded_rectangle([S(40), S(1120), S(210), S(1300)], radius=S(16), fill=rgba((28, 32, 48)))
    d.ellipse([S(40), S(1096), S(210), S(1160)], fill=rgba((40, 44, 62)))
    d.rectangle([S(60), S(1300), S(76), S(1400)], fill=rgba((24, 28, 44)))
    d.rectangle([S(176), S(1300), S(192), S(1400)], fill=rgba((24, 28, 44)))
    d.line([(S(20), S(1080)), (S(340), S(1180))], fill=rgba((20, 24, 40)), width=S(4))
    for k, (cx, col) in enumerate(((110, (150, 60, 60)), (200, (60, 110, 150)), (290, (180, 150, 60)))):
        d.polygon([(S(cx - 22), S(1108 + k * 14)), (S(cx + 24), S(1114 + k * 14)),
                   (S(cx + 22), S(1108 + k * 14 + 92)), (S(cx - 26), S(1104 + k * 14 + 92))],
                  fill=rgba(col if lit > 0.5 else mix(col, (20, 24, 40), 0.75), 220))
    return frame, d



# ==========================================================================
# ASSEMBLY / CLI
# ==========================================================================
def draw_scene(scene, tl, cues):
    """tl = local time in [0, 10). Returns the final 1080x1920 RGB frame with captions."""
    if scene == 1:
        img = scene1(tl)
    elif scene == 2:
        img = scene2(tl)
    else:
        img = scene3(tl)
    d = ImageDraw.Draw(img, "RGBA")
    draw_caption(img, d, (scene - 1) * 10.0 + tl, cues)
    return img


def apply_overlays(img, scene, tl, cues, thumb=False):
    """Captions + end-card drawn on an arbitrary base frame (also used for AI clips)."""
    if not thumb:
        d = ImageDraw.Draw(img, "RGBA")
        draw_caption(img, d, (scene - 1) * 10.0 + tl, cues)
    return img


def encode_scene(scene, out_wav=None):
    """Render one 10 s scene straight into ffmpeg. Returns the mp4 path."""
    import subprocess
    import sys
    from captions import build_cues
    cues = build_cues()
    os.makedirs("build/scenes", exist_ok=True)
    out = f"build/scenes/scene{scene}.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-map", "0:v:0",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-g", "48", "-movflags", "+faststart",
        "-t", "10", out,
    ]
    proc = subprocess.Popen(cmd, stdin=subprocess.PIPE)
    t0 = time.time()
    for i in range(FRAMES):
        tl = i / FPS
        img = draw_scene(scene, tl, cues)
        proc.stdin.write(img.tobytes())
        if i % 24 == 0:
            el = time.time() - t0
            print(f"  scene{scene} frame {i}/{FRAMES}  ({el:.1f}s, {i / max(el, 1e-3):.1f} fps)", flush=True)
    proc.stdin.close()
    rc = proc.wait()
    if rc != 0:
        raise RuntimeError(f"ffmpeg failed for scene {scene} rc={rc}")
    print(f"  scene{scene} done in {time.time() - t0:.1f}s", flush=True)
    return out


def encode_scene_ai(scene, clip, cues=None):
    """Use an AI-generated clip for a scene: resize/crop to 1080x1920, 24 fps, 10 s,
    and burn in the same Hinglish captions so the edit stays consistent.
    Decodes the clip frame-by-frame and pipes captioned frames into ffmpeg."""
    import subprocess
    from captions import build_cues
    if cues is None:
        cues = build_cues()
    os.makedirs("build/scenes", exist_ok=True)
    out = f"build/scenes/scene{scene}.mp4"
    dec_cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-stream_loop", "-1", "-i", clip,
        "-vf", f"scale={W}:{H}:force_original_aspect_ratio=increase,crop={W}:{H},fps={FPS}",
        "-t", "10", "-f", "rawvideo", "-pix_fmt", "rgb24", "-",
    ]
    enc_cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "rawvideo", "-vcodec", "rawvideo", "-pix_fmt", "rgb24",
        "-s", f"{W}x{H}", "-r", str(FPS), "-i", "-",
        "-c:v", "libx264", "-preset", "medium", "-crf", "18",
        "-pix_fmt", "yuv420p", "-profile:v", "high", "-level", "4.1",
        "-g", "48", "-movflags", "+faststart", "-t", "10", out,
    ]
    dec = subprocess.Popen(dec_cmd, stdout=subprocess.PIPE)
    enc = subprocess.Popen(enc_cmd, stdin=subprocess.PIPE)
    nbytes = W * H * 3
    for i in range(FRAMES):
        raw = dec.stdout.read(nbytes)
        if len(raw) < nbytes:
            raw = raw + b"\x00" * (nbytes - len(raw))
        img = Image.frombytes("RGB", (W, H), raw)
        apply_overlays(img, scene, i / FPS, cues)
        enc.stdin.write(img.tobytes())
    enc.stdin.close()
    dec.kill()
    if enc.wait() != 0:
        raise RuntimeError(f"ffmpeg failed for AI scene {scene}")
    print(f"  scene{scene} (AI clip) -> {out}", flush=True)
    return out


def render_all_parallel():
    """Render the three scenes in three processes (the runner has 4 cores)."""
    import multiprocessing as mp
    procs = []
    for sc in (1, 2, 3):
        p = mp.Process(target=encode_scene, args=(sc,))
        p.start()
        procs.append(p)
    for p in procs:
        p.join()
        if p.exitcode != 0:
            raise SystemExit(f"scene render failed rc={p.exitcode}")


def assemble(scenes):
    """Concatenate the three 10 s scenes and mux the final audio."""
    os.makedirs("build/scenes", exist_ok=True)
    with open("build/concat.txt", "w") as f:
        for s in scenes:
            f.write(f"file '{os.path.abspath(s)}'\n")
    os.makedirs("output", exist_ok=True)
    out = "output/desi_batman_short.mp4"
    cmd = [
        "ffmpeg", "-y", "-hide_banner", "-loglevel", "error",
        "-f", "concat", "-safe", "0", "-i", "build/concat.txt",
        "-i", "build/audio.wav",
        "-map", "0:v:0", "-map", "1:a:0",
        "-c:v", "copy", "-c:a", "aac", "-b:a", "192k", "-ar", "48000",
        "-movflags", "+faststart", "-shortest", out,
    ]
    subprocess.run(cmd, check=True)
    # cover image from scene 1 mid-frame
    print("output:", out)
    return out


def thumb(scene, tl, path):
    from captions import build_cues
    img = draw_scene(scene, tl, build_cues())
    img.save(path)


def main():
    import argparse
    ap = argparse.ArgumentParser()
    ap.add_argument("--mode", default="all", choices=["all", "scene", "assemble", "thumb"])
    ap.add_argument("--scene", type=int, default=1)
    ap.add_argument("--t", type=float, default=1.0)
    ap.add_argument("--out", default="build/thumb.png")
    args = ap.parse_args()
    if args.mode == "all":
        render_all_parallel()
        assemble([f"build/scenes/scene{i}.mp4" for i in (1, 2, 3)])
    elif args.mode == "scene":
        encode_scene(args.scene)
    elif args.mode == "assemble":
        assemble([f"build/scenes/scene{i}.mp4" for i in (1, 2, 3)])
    elif args.mode == "thumb":
        os.makedirs(os.path.dirname(args.out) or ".", exist_ok=True)
        thumb(args.scene, args.t, args.out)


if __name__ == "__main__":
    main()
