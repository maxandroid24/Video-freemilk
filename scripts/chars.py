"""Character rigs drawn with Pillow polygons (no sprites, no external assets)."""
import math

from gfx import SS, rgba, checker_poly, glow, clamp, lerp

# palette
SUIT = (26, 28, 36)
SUIT_HI = (44, 48, 60)
CAPE = (14, 15, 20)
CAPE_HI = (30, 32, 42)
SKIN = (196, 142, 96)
GAMCHA_R = (200, 44, 44)
GAMCHA_W = (238, 232, 220)
BHOLA = (34, 34, 40)
BHOLA_HI = (52, 52, 62)
HORN = (196, 184, 150)
KHADI = (148, 128, 82)
YELLOW = (232, 190, 40)


class Pen:
    """Local-coordinate drawing helper: everything is scaled by s and offset."""

    def __init__(self, d, ox, oy, s=1.0, flip=False):
        self.d = d
        self.ox = ox
        self.oy = oy
        self.s = s
        self.flip = flip
        self.base = None  # optional RGBA image used for checker fills

    def P(self, x, y):
        if self.flip:
            x = -x
        return (int(round(self.ox + x * self.s)), int(round(self.oy + y * self.s)))

    def pts(self, pts):
        return [self.P(*p) for p in pts]

    def poly(self, pts, fill, outline=None, width=0):
        self.d.polygon(self.pts(pts), fill=rgba(fill) if len(fill) == 3 else fill)
        if outline:
            pp = self.pts(pts) + [self.P(*pts[0])]
            self.d.line(pp, fill=rgba(outline), width=max(1, int(width * self.s)))

    def ell(self, cx, cy, rx, ry, fill, outline=None, width=0):
        p0 = self.P(cx - rx, cy - ry)
        p1 = self.P(cx + rx, cy + ry)
        self.d.ellipse([p0[0], p0[1], p1[0], p1[1]], fill=rgba(fill) if len(fill) == 3 else fill,
                       outline=rgba(outline) if outline else None,
                       width=max(1, int(width * self.s)) if outline else 0)

    def arc(self, cx, cy, rx, ry, a0, a1, fill, width=6):
        p0 = self.P(cx - rx, cy - ry)
        p1 = self.P(cx + rx, cy + ry)
        self.d.arc([p0[0], p0[1], p1[0], p1[1]], a0, a1, fill=rgba(fill), width=max(1, int(width * self.s)))

    def line(self, pts, fill, width=6):
        self.d.line(self.pts(pts), fill=rgba(fill) if len(fill) == 3 else fill,
                    width=max(1, int(width * self.s)), joint="curve")

    def taper(self, a, b, w0, w1, fill):
        """Tapered limb from a to b."""
        ax, ay = a
        bx, by = b
        dx, dy = bx - ax, by - ay
        L = math.hypot(dx, dy) or 1.0
        nx, ny = -dy / L, dx / L
        self.poly([(ax + nx * w0, ay + ny * w0), (bx + nx * w1, by + ny * w1),
                   (bx - nx * w1, by - ny * w1), (ax - nx * w0, ay - ny * w0)], fill)


# --------------------------------------------------------------------------
# DESI BATMAN
# --------------------------------------------------------------------------
def batman_cape(pen, t, flutter=True):
    """Billowing black cape drawn behind the body."""
    sway = math.sin(t * 2.6) * 16 if flutter else 0
    sway2 = math.sin(t * 2.6 + 1.2) * 12 if flutter else 0
    pen.poly([(-52, -430), (-96, -300), (-128 - sway, -120), (-150 + sway2, 40),
              (-70 - sway2, 60), (0, 20), (60, 55), (112 + sway, 40),
              (96, -140), (72 + sway2, -310), (52, -430)], CAPE)
    pen.poly([(-60, -400), (-88, -230), (-46, -200), (-30, -380)], CAPE_HI)


def batman_head(pen, t, mood="serious", sweat=0.0, look=0.0):
    """Cowl with pointed ears, white eye slits, exposed jaw."""
    # cowl
    pen.poly([(-30, -44), (-42, -8), (-16, 12), (16, 12), (42, -8), (30, -44),
              (22, -70), (10, -62), (0, -58), (-10, -62), (-22, -70)], SUIT)
    # ears
    pen.poly([(-30, -62), (-52, -122), (-24, -70)], SUIT)
    pen.poly([(30, -62), (52, -122), (24, -70)], SUIT)
    # jaw / face
    pen.poly([(-18, 2), (18, 2), (14, 30), (0, 40), (-14, 30)], SKIN)
    # mouth
    if mood == "smile":
        pen.arc(0, 24, 9, 7, 20, 160, (90, 44, 30), 2.6)
    elif mood == "wince":
        pen.line([(-8, 26), (0, 22), (8, 26)], (90, 44, 30), 2.6)
    else:
        pen.line([(-7, 25), (7, 25)], (90, 44, 30), 2.6)
    # eye slits (white, glowing slightly)
    lx = look * 3
    for sx in (-1, 1):
        pen.poly([(sx * 6 + lx, -26), (sx * 16 + lx, -20), (sx * 14 + lx, -14), (sx * 5 + lx, -18)], (246, 246, 240))
    # brow shadow
    pen.poly([(-20, -34), (0, -30), (-18, -26)], (18, 20, 26))
    pen.poly([(20, -34), (0, -30), (18, -26)], (18, 20, 26))
    if sweat > 0:
        for i, sx in enumerate((-24, 20, -8)):
            dy = (sweat * 60 + i * 17) % 54
            pen.ell(sx, -6 + dy, 3.6, 5.6, (150, 210, 240))


def gamcha(pen, base, t, flutter=True):
    """Red-and-white checkered gamcha wrapped around the neck."""
    sway = math.sin(t * 2.3 + 0.6) * 10 if flutter else 0
    pts = [(-30, -372), (34, -372), (44, -330), (30, -270 + sway * 0.2),
           (6, -210 + sway * 0.4), (-22, -222 + sway * 0.4),
           (-40, -282 + sway * 0.2), (-46, -336)]
    cell = int(11 * pen.s)
    if base is not None and pen.base is not None:
        checker_poly(pen.base, pen.pts(pts), cell, GAMCHA_R, GAMCHA_W)
        # redraw the drawn-so-far drawing onto the composite is unnecessary because
        # the caller's draw object writes into the same RGBA image in place
    else:
        pen.poly(pts, GAMCHA_R)
        pen.poly([(-20, -360), (10, -360), (4, -300), (-16, -300)], GAMCHA_W)
    # knot at the shoulder
    pen.ell(-26, -368, 12, 9, GAMCHA_R)
    pen.line([(-30, -372), (-40, -340)], GAMCHA_W, 2)


def batman_body(pen, base, t, arm="down", mood="serious", sweat=0.0, fan=0.0, lean=0.0):
    """Torso, belt, legs, chappals and one gesturing arm. Origin = between feet."""
    pen.base = base
    batman_cape(pen, t)

    # legs
    for sx, off in ((-1, 0.0), (1, 0.06)):
        sw = math.sin(t * 3.0 + off * 6) * 6
        pen.poly([(sx * 14, -250), (sx * 52, -244), (sx * 46 + sw, -104), (sx * 30 + sw, -30),
                  (sx * 4 + sw, -30), (sx * 6, -120)], SUIT)
        pen.poly([(sx * 44 + sw, -30), (sx * 6 + sw, -30), (sx * 10 + sw, -12), (sx * 46 + sw, -12)], SUIT_HI)
        # chappal (flip-flop)
        pen.poly([(sx * 52 + sw, -14), (sx * 2 + sw, -14), (sx * 0 + sw, 0), (sx * 56 + sw, 0)], (120, 78, 44))
        pen.line([(sx * 48 + sw, -14), (sx * 24 + sw, -24), (sx * 6 + sw, -14)], (150, 100, 58), 4)

    # torso (armored)
    pen.poly([(-58, -402), (58, -402), (66, -330), (54, -246), (-54, -246), (-66, -330)], SUIT)
    # chest plate highlight
    pen.poly([(-34, -388), (34, -388), (26, -330), (0, -306), (-26, -330)], SUIT_HI)
    # bat emblem
    pen.poly([(-20, -360), (-8, -354), (0, -360), (8, -354), (20, -360), (10, -344),
              (0, -338), (-10, -344)], (10, 11, 14))
    # belt
    pen.poly([(-56, -262), (56, -262), (54, -232), (-54, -232)], (40, 42, 52))
    pen.ell(0, -247, 13, 11, (224, 190, 60))
    pen.poly([(-44, -258), (-34, -258), (-34, -238), (-44, -238)], (120, 118, 110))

    # neck + gamcha + head (head coordinates are in the same feet-frame)
    pen.poly([(-18, -404), (18, -404), (16, -428), (-16, -428)], SKIN)
    gamcha(pen, base, t)
    batman_head(_Offset(pen, 0, -470), t, mood=mood, sweat=sweat)

    # arms
    if arm == "down":
        pen.taper((-56, -388), (-76, -300), 20, 15, SUIT)
        pen.taper((-76, -300), (-72, -236), 15, 12, SUIT)
        pen.ell(-70, -224, 15, 15, SUIT_HI)
        pen.taper((56, -388), (74, -306), 20, 15, SUIT)
        pen.taper((74, -306), (70, -240), 15, 12, SUIT)
        pen.ell(68, -228, 15, 15, SUIT_HI)
    elif arm == "chutney":
        # right arm forward holding a samosa
        pen.taper((-56, -388), (-80, -310), 20, 15, SUIT)
        pen.taper((-80, -310), (-76, -244), 15, 12, SUIT)
        pen.ell(-74, -232, 15, 15, SUIT_HI)
        pen.taper((56, -388), (100, -330), 20, 15, SUIT)
        pen.taper((100, -330), (140, -352), 15, 12, SUIT)
        pen.ell(150, -354, 16, 16, SUIT_HI)
        samosa(pen, 172, -352, 30, 0)
    elif arm == "point":
        pen.taper((-56, -388), (-82, -306), 20, 15, SUIT)
        pen.taper((-82, -306), (-70, -240), 15, 12, SUIT)
        pen.ell(-68, -228, 15, 15, SUIT_HI)
        pen.taper((56, -388), (104, -352), 20, 15, SUIT)
        pen.taper((104, -352), (166, -372), 15, 12, SUIT)
        pen.ell(176, -374, 16, 16, SUIT_HI)
    elif arm == "fan":
        # right arm waving the cape edge, left on hip
        wv = math.sin(t * 9.0) * 14
        pen.taper((-56, -388), (-92, -320), 20, 15, SUIT)
        pen.taper((-92, -320), (-84, -250), 15, 12, SUIT)
        pen.ell(-82, -238, 15, 15, SUIT_HI)
        pen.taper((56, -388), (100, -344), 20, 15, SUIT)
        pen.taper((100, -344), (150, -392 + wv), 15, 12, SUIT)
        pen.ell(158, -400 + wv, 16, 16, SUIT_HI)
        # cape corner flapping in the hand
        pen.poly([(150, -400 + wv), (206 + fan, -430 + wv), (196 + fan, -330 + wv * 0.4),
                  (150, -350 + wv * 0.3)], CAPE_HI)
    if arm in ("hero", "signal"):
        if arm == "signal":
            pen.taper((56, -388), (104, -352), 20, 15, SUIT)
            pen.taper((104, -352), (172, -398), 15, 12, SUIT)
            pen.ell(184, -404, 16, 16, SUIT_HI)
            pen.taper((-56, -388), (-84, -310), 20, 15, SUIT)
            pen.taper((-84, -310), (-72, -244), 15, 12, SUIT)
            pen.ell(-70, -232, 15, 15, SUIT_HI)
        else:
            # fists planted on hips, chest out
            for sx in (-1, 1):
                pen.taper((sx * 56, -388), (sx * 96, -322), 20, 15, SUIT)
                pen.taper((sx * 96, -322), (sx * 66, -256), 15, 12, SUIT)
                pen.ell(sx * 62, -244, 16, 16, SUIT_HI)

    if lean:
        pass


class _Offset:
    """Pen view shifted by (dx, dy) in local units (for heads etc.)."""

    def __init__(self, pen, dx, dy):
        self.s = pen.s
        self.flip = pen.flip
        self.ox = pen.P(dx, dy)[0]
        self.oy = pen.P(dx, dy)[1]
        self.d = pen.d
        self.base = pen.base

    def P(self, x, y):
        if self.flip:
            x = -x
        return (int(round(self.ox + x * self.s)), int(round(self.oy + y * self.s)))

    def pts(self, pts):
        return [self.P(*p) for p in pts]

    poly = Pen.poly
    ell = Pen.ell
    arc = Pen.arc
    line = Pen.line
    taper = Pen.taper


def samosa(pen, cx, cy, r, rot=0.0, golden=(226, 164, 54)):
    """Triangular samosa."""
    ca, sa = math.cos(rot), math.sin(rot)
    base = [(-r, r * 0.7), (r, r * 0.7), (0, -r * 1.1)]
    pts = [(cx + x * ca - y * sa, cy + x * sa + y * ca) for x, y in base]
    pen.poly(pts, golden, outline=(168, 110, 30), width=2.4)
    inner = [(cx + x * 0.55 * ca - y * 0.55 * sa, cy + x * 0.55 * sa + y * 0.55 * ca) for x, y in base]
    pen.poly(inner, (240, 190, 86))
    # crimped edge
    pen.line([pts[0], pts[2], pts[1]], (196, 132, 38), 3)


# --------------------------------------------------------------------------
# BHOLA THE BUFFALO
# --------------------------------------------------------------------------
def bhola(pen, t, mood="lazy", charge=0.0, led_on=1.0, leg_phase=None, head_tilt=0.0):
    """Chunky black buffalo. Origin at hoof ground line; faces right."""
    lp = leg_phase if leg_phase is not None else t * 3.2
    bob = math.sin(lp) * 6 if charge < 0.5 else math.sin(lp * 2.2) * 10

    # tail
    sw = math.sin(t * 3.4) * 18
    pen.taper((-176, -190 + bob), (-224, -140 + sw * 0.4), 7, 5, BHOLA)
    pen.ell(-226, -128 + sw * 0.5, 11, 16, (18, 18, 22))

    # far legs
    for lx, ph in ((96, 0.0), (-120, 0.5)):
        step = math.sin(lp + ph * 6.28) * (22 if charge > 0.5 else 12)
        pen.poly([(lx - 22, -108), (lx + 22, -108), (lx + 18 + step, -10), (lx + 6 + step, -4),
                  (lx - 10 + step, -4), (lx - 18 + step, -12)], (26, 26, 32))
        pen.poly([(lx - 12 + step, -8), (lx + 22 + step, -8), (lx + 20 + step, 0), (lx - 10 + step, 0)], (16, 16, 20))

    # body (huge barrel with hump)
    pen.ell(-20, -200 + bob, 190, 116, BHOLA)
    pen.ell(-70, -268 + bob, 118, 76, BHOLA)
    pen.ell(60, -214 + bob, 96, 74, BHOLA_HI)
    pen.ell(-30, -176 + bob, 120, 54, (44, 44, 52))
    # belly highlight
    pen.ell(-20, -128 + bob, 130, 26, (46, 46, 56))

    # near legs
    for lx, ph in ((38, 0.35), (-158, 0.85)):
        step = math.sin(lp + ph * 6.28) * (24 if charge > 0.5 else 13)
        pen.poly([(lx - 26, -112 + bob * 0.3), (lx + 26, -112 + bob * 0.3), (lx + 22 + step, -12),
                  (lx + 8 + step, -4), (lx - 12 + step, -4), (lx - 20 + step, -14)], (30, 30, 36))
        pen.poly([(lx - 14 + step, -8), (lx + 26 + step, -8), (lx + 24 + step, 0), (lx - 12 + step, 0)], (18, 18, 22))

    # neck + head group
    hx, hy = 150, -258 + bob + head_tilt
    pen.ell(122, -232 + bob, 54, 50, BHOLA)
    pen.ell(hx + 12, hy, 62, 52, BHOLA)
    # muzzle
    pen.ell(hx + 62, hy + 26, 42, 34, (44, 44, 54))
    pen.ell(hx + 84, hy + 20, 8, 6, (14, 14, 18))
    pen.ell(hx + 84, hy + 36, 8, 6, (14, 14, 18))
    # mouth: chewing animation
    if mood == "lazy":
        chew = math.sin(t * 5.0) * 5
        pen.ell(hx + 56, hy + 46 + chew * 0.5, 24, 9, (18, 18, 22))
        pen.ell(hx + 58, hy + 44 + chew * 0.5, 16, 5, (120, 60, 70))
        # grass tuft
        for gx in range(3):
            pen.line([(hx + 50 + gx * 9, hy + 44), (hx + 44 + gx * 11 + math.sin(t * 4 + gx) * 3, hy + 24)], (110, 150, 64), 4)
    elif mood == "shock":
        pen.ell(hx + 58, hy + 42, 20, 16, (22, 22, 26))
        pen.ell(hx + 58, hy + 42, 12, 9, (150, 70, 80))
    elif mood == "sigh":
        pen.arc(hx + 58, hy + 42, 20, 12, 10, 170, (22, 22, 26), 4)
        # breath puff
        for k in range(3):
            r = 16 + k * 9
            pen.ell(hx + 96 + k * 18, hy + 34 - k * 10, r, r * 0.8, (150, 160, 180))

    # eyes
    if mood == "lazy":
        pen.ell(hx + 26, hy - 18, 13, 7, (16, 16, 20))
        pen.ell(hx + 26, hy - 18, 15, 3, BHOLA)
    else:
        pen.ell(hx + 26, hy - 18, 14, 13, (240, 236, 220))
        pen.ell(hx + 28, hy - 17, 7, 7, (16, 16, 20))

    # horns (curved) + LED between them
    pen.poly([(hx - 6, hy - 44), (hx + 18, hy - 78), (hx + 44, hy - 70), (hx + 26, hy - 44)], HORN)
    pen.poly([(hx - 46, hy - 44), (hx - 30, hy - 86), (hx - 2, hy - 76), (hx - 14, hy - 42)], HORN)
    pen.arc(hx - 26, hy - 62, 26, 30, 250, 340, (160, 148, 118), 9)
    # LED flashlight duct-taped between horns
    pen.poly([(hx - 22, hy - 96), (hx + 26, hy - 96), (hx + 30, hy - 76), (hx - 26, hy - 76)], (176, 178, 186))
    pen.poly([(hx - 30, hy - 98), (hx - 6, hy - 98), (hx - 6, hy - 74), (hx - 30, hy - 74)], (120, 122, 130))
    pen.poly([(hx - 12, hy - 70), (hx + 16, hy - 70), (hx + 12, hy - 62), (hx - 8, hy - 62)], (150, 150, 156))
    led_col = (255, 240, 170) if led_on > 0.5 else (120, 110, 80)
    pen.ell(hx - 4, hy - 86, 7, 7, led_col)
    # tape straps
    pen.line([(hx - 26, hy - 86), (hx + 30, hy - 86)], (206, 208, 214), 6)
    if led_on > 0.3:
        glow(pen.d, *pen.P(hx + 4, hy - 86), 46 * pen.s, (255, 236, 150), int(90 * led_on))

    # steam puffs when charging
    if charge > 0.5:
        for k in range(3):
            age = (t * 1.6 + k * 0.33) % 1.0
            pen.ell(hx + 90 + age * 60, hy + 30 - age * 40, 14 + age * 18, 12 + age * 16,
                    (220, 225, 235))


# --------------------------------------------------------------------------
# KAALU THE THIEF
# --------------------------------------------------------------------------
def kaalu(pen, t, fear=0.0, crouch=0.0, rub=0.0):
    """Small hooded thief. Origin at feet."""
    tremble = math.sin(t * 38) * (3 + fear * 6)
    c = crouch
    hoodie = (40, 44, 66)
    hoodie_d = (26, 28, 44)
    # legs
    pen.poly([(-26, -90), (-4, -90), (-2, -8), (-22, -8)], hoodie_d)
    pen.poly([(4, -90), (26, -90), (24, -8), (4, -8)], hoodie_d)
    pen.ell(-12, -4, 18, 9, (70, 60, 50))
    pen.ell(14, -4, 18, 9, (70, 60, 50))
    # torso (oversized hoodie)
    pen.poly([(-44, -210 + c), (42, -210 + c), (52, -110 + c), (44, -84), (-42, -84), (-52, -118 + c)],
             hoodie)
    # pocket
    pen.poly([(-26, -132), (26, -132), (30, -104), (-30, -104)], hoodie_d)
    # arms
    if rub > 0:
        pen.taper((-44, -196 + c), (-66, -150), 16, 13, hoodie)
        pen.taper((-66, -150), (-18, -146 + math.sin(t * 12) * 4), 13, 11, hoodie)
        pen.taper((42, -196 + c), (66, -152), 16, 13, hoodie)
        pen.taper((66, -152), (22, -158 - math.sin(t * 12) * 4), 13, 11, hoodie)
    else:
        pen.taper((-44, -196 + c), (-70, -148), 16, 13, hoodie)
        pen.taper((42, -196 + c), (68, -150), 16, 13, hoodie)
        pen.ell(-72, -142, 14, 14, (150, 120, 96))
        pen.ell(70, -144, 14, 14, (150, 120, 96))
    # hood + face
    hx, hy = tremble * 0.6, -240 + c
    pen.ell(hx, hy, 46, 42, hoodie)
    pen.ell(hx + 10, hy + 6, 30, 28, (150, 120, 96))
    # scared eyes
    for sx in (0, 22):
        pen.ell(hx + sx, hy - 2, 9 + fear * 3, 10 + fear * 4, (248, 248, 240))
        pen.ell(hx + sx + 3, hy - 1, 4, 4 + fear * 2, (20, 20, 24))
    # mouth
    if fear > 0.3:
        pen.ell(hx + 12, hy + 24, 11, 9 + fear * 5, (60, 20, 24))
    else:
        pen.line([(hx + 2, hy + 24), (hx + 22, hy + 22)], (80, 40, 34), 3)
    # hood rim
    pen.arc(hx, hy, 44, 40, 200, 340, hoodie_d, 6)
    # sweat drops
    if fear > 0.2:
        for i in range(3):
            dy = (t * 90 + i * 20) % 60
            pen.ell(hx - 34 - i * 8, hy - 20 + dy, 4, 6, (150, 210, 240))


def wrench(pen, x, y, rot, s=1.0):
    ca, sa = math.cos(rot), math.sin(rot)
    def R(px, py):
        return (x + (px * ca - py * sa) * s, y + (px * sa + py * ca) * s)
    pen.poly([R(-8, -60), R(8, -60), R(8, 40), R(-8, 40)], (150, 154, 164))
    pen.ell(*R(0, 46), 18 * s, 18 * s, (150, 154, 164))
    pen.ell(*R(0, 52), 9 * s, 9 * s, (60, 62, 70))
    pen.ell(*R(0, -64), 15 * s, 15 * s, (170, 174, 184))
    pen.ell(*R(0, -68), 7 * s, 7 * s, (60, 62, 70))


# --------------------------------------------------------------------------
# SHERU THE DESI BOSS (street dog, Bijli Vibhag lineman)
# --------------------------------------------------------------------------
def sheru(pen, t, smirk=1.0, lever_down=0.0, blink=0.0):
    """Dog standing upright in khaki lineman vest, yellow helmet, aviators."""
    fur = (176, 132, 82)
    fur_d = (130, 94, 56)
    # tail (wagging lazily)
    tw = math.sin(t * 4.0) * 16
    pen.taper((26, -96), (72 + tw * 0.4, -132 + tw), 12, 7, fur)
    pen.ell(76 + tw * 0.4, -138 + tw, 10, 10, fur_d)
    # legs
    pen.poly([(-30, -104), (-6, -104), (-8, -8), (-32, -8)], fur_d)
    pen.poly([(6, -104), (30, -104), (30, -8), (8, -8)], fur_d)
    pen.ell(-22, -4, 18, 9, (70, 60, 50))
    pen.ell(20, -4, 18, 9, (70, 60, 50))
    # torso + vest
    pen.poly([(-44, -230), (44, -230), (46, -100), (-46, -100)], fur)
    pen.poly([(-46, -224), (46, -224), (48, -112), (-48, -112)], KHADI)
    # vest front + pockets
    pen.poly([(-14, -224), (14, -224), (12, -116), (-12, -116)], (166, 144, 94))
    pen.poly([(-38, -178), (-16, -178), (-16, -148), (-38, -148)], (136, 116, 74))
    pen.poly([(16, -178), (38, -178), (38, -148), (16, -148)], (136, 116, 74))
    # BIJLI VIBHAG label
    tfont = _labelfont(int(15 * pen.s))
    pen.d.text(pen.P(0, -140), "BIJLI VIBHAG", font=tfont, fill=rgba((40, 32, 18)), anchor="mm")

    # arms: right arm on lever
    pen.taper((-44, -214), (-86, -188), 17, 14, fur)
    pen.taper((-86, -188), (-96, -238 + lever_down * 70), 14, 12, fur)
    pen.ell(-98, -246 + lever_down * 70, 14, 14, fur_d)
    pen.taper((44, -214), (86, -196), 17, 14, fur)
    pen.taper((86, -196), (90, -140), 14, 12, fur)
    pen.ell(90, -132, 14, 14, fur_d)

    # head
    hx, hy = 0, -286
    pen.ell(hx, hy, 46, 44, fur)
    # ears flopped
    pen.poly([(-46, hy - 12), (-70, hy + 18), (-44, hy + 22)], fur_d)
    pen.poly([(46, hy - 12), (70, hy + 18), (44, hy + 22)], fur_d)
    # snout
    pen.ell(hx + 2, hy + 26, 30, 22, (206, 164, 112))
    pen.ell(hx + 2, hy + 12, 13, 10, (32, 26, 24))
    # mouth / smirk
    if smirk > 0.5:
        pen.arc(hx + 2, hy + 30, 20, 14, 20, 120, (60, 40, 30), 4)
    else:
        pen.line([(hx - 16, hy + 36), (hx + 20, hy + 36)], (60, 40, 30), 4)
    # aviator sunglasses
    pen.poly([(hx - 42, hy - 16), (hx - 6, hy - 16), (hx - 8, hy + 4), (hx - 34, hy + 8)], (18, 20, 26))
    pen.poly([(hx + 6, hy - 16), (hx + 42, hy - 16), (hx + 38, hy + 8), (hx + 10, hy + 4)], (18, 20, 26))
    pen.line([(hx - 6, hy - 10), (hx + 6, hy - 10)], (18, 20, 26), 5)
    pen.line([(hx - 38, hy - 8), (hx - 26, hy - 4)], (120, 140, 160), 3)
    pen.line([(hx + 10, hy - 8), (hx + 22, hy - 4)], (120, 140, 160), 3)
    # yellow safety helmet
    pen.arc(hx, hy - 16, 54, 56, 180, 360, YELLOW, 26)
    pen.poly([(hx - 66, hy - 18), (hx + 66, hy - 18), (hx + 62, hy - 28), (hx - 62, hy - 28)], (206, 168, 34))
    pen.poly([(hx - 8, hy - 68), (hx + 8, hy - 68), (hx + 10, hy - 44), (hx - 10, hy - 44)], (250, 214, 70))
    if blink > 0:
        pen.ell(hx - 6, hy + 16, 26, 10 * blink, fur)


_labfont_cache = {}


def _labelfont(px):
    from gfx import font
    return font("bold", px)
