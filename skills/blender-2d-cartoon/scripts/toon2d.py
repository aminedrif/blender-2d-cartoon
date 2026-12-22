"""toon2d: thick-ink 2D cartoon characters that live and move inside a 3D Blender set.

Runs inside Blender (4.2 or newer), headless or through the Blender connector. Quick start:

    st = Stage("demo", seconds=6)
    bob = st.toon("bob", at=(-.6, 0), skin="brown", hair="afro", outfit="#e2a72e", pattern="stripes")
    bob.pose(0, "hips", face="bored", look=.6)
    bob.pose(2, "shock", face="shocked")
    st.cam.cut(0, *st.cam.frame((0, 0, 1.2), tall=3.6))
    st.bake(); st.save("demo.blend")

Units: a character is about 2.15 tall and stands on z = 0. Drawings lie in the X-Z plane, x to screen right, z up, and always
turn to face the camera. Angles are degrees; a positive lean or tilt goes to screen right. Times are seconds.
"""
import math
import random

import bpy
from mathutils import Vector, noise

TAU = math.tau
INK = "#1b1420"
R = .40                 # inner head radius: every face measure below is a part of it
LINE = .045             # outline thickness, about 5 % of the head's width. Thinner lines lose the style.
LIMB = .026             # arm and leg radius: limbs are as thick as the outline
HIP, NECK = .76, .54    # hip height above the ground, neck height above the hip
SHOULDER = (.19, .42)
ARM, LEG = .60, .728

SKINS = {"white": "#fff8ee", "pale": "#fdeedd", "tan": "#eec39a", "olive": "#d9a878", "brown": "#a9704a", "deep": "#7d4d33"}


# ------------------------------------------------------------------- colours
def rgb(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def hexa(c):
    return "#" + "".join(f"{round(min(max(v, 0), 1) * 255):02x}" for v in c)


def mix(a, b, k):
    return hexa(tuple(x + (y - x) * k for x, y in zip(rgb(a), rgb(b))))


def dark(c, k=.28):
    return mix(c, "#1a1030", k)


def light(c, k=.3):
    return mix(c, "#fff6e4", k)


def lin(h):
    return (*(c / 12.92 if c <= .04045 else ((c + .055) / 1.055) ** 2.4 for c in rgb(h)), 1.0)


# ----------------------------------------------------------------- 2D shapes
def ellipse(cx, cz, rx, rz=None, n=48, a0=0., a1=360., p=2., turn=0.):
    """Points of an ellipse or arc. p > 2 gets boxier. turn = degrees anticlockwise."""
    rz = rx if rz is None else rz
    full, out, ct, st = abs(a1 - a0) >= 360, [], math.cos(math.radians(turn)), math.sin(math.radians(turn))
    for i in range(n if full else n + 1):
        a = math.radians(a0 + (a1 - a0) * i / n)
        c, s = math.cos(a), math.sin(a)
        x, z = rx * math.copysign(abs(c) ** (2 / p), c), rz * math.copysign(abs(s) ** (2 / p), s)
        out.append((cx + x * ct - z * st, cz + x * st + z * ct))
    return out


def smooth(ctrl, closed=False, k=8):
    """Soft curve through the given points."""
    n, out = len(ctrl), []
    for i in range(n if closed else n - 1):
        g = (lambda j: ctrl[j % n]) if closed else (lambda j: ctrl[min(max(j, 0), n - 1)])
        q = [g(i + j) for j in (-1, 0, 1, 2)]
        for s in range(k):
            t = s / k
            out.append(tuple(.5 * (2 * b + (c - a) * t + (2 * a - 5 * b + 4 * c - d) * t * t + (3 * b - a - 3 * c + d) * t ** 3)
                             for a, b, c, d in zip(*q)))
    if not closed:
        out.append(tuple(ctrl[-1]))
    return out


def move(pts, dx=0., dz=0., s=1., sx=1.):
    return [(x * s * sx + dx, z * s + dz) for x, z in pts]


def area(pts):
    return sum(a[0] * b[1] - b[0] * a[1] for a, b in zip(pts, pts[1:] + pts[:1])) / 2


def clean(pts):
    out = [p for i, p in enumerate(pts) if math.dist(p, pts[i - 1]) > 1e-6]
    return out if area(out) > 0 else out[::-1]


def grow(pts, t):
    out, n = [], len(pts)
    for i in range(n):
        dx, dz = pts[(i + 1) % n][0] - pts[i - 1][0], pts[(i + 1) % n][1] - pts[i - 1][1]
        m = math.hypot(dx, dz) or 1
        out.append((pts[i][0] + dz / m * t, pts[i][1] - dx / m * t))
    return out


def clip(pts, hull):
    """Cut a shape so it stays inside a round (convex) one, for example a sash on the body or hair on the skull."""
    out = list(pts)
    for a, b in zip(hull, hull[1:] + hull[:1]):
        side = lambda p: (b[0] - a[0]) * (p[1] - a[1]) - (b[1] - a[1]) * (p[0] - a[0])
        src, out = out, []
        for i, p in enumerate(src):
            q = src[i - 1]
            sp, sq = side(p), side(q)
            if (sp >= 0) != (sq >= 0):
                k = sq / (sq - sp)
                out.append((q[0] + (p[0] - q[0]) * k, q[1] + (p[1] - q[1]) * k))
            if sp >= 0:
                out.append(p)
        if len(out) < 3:
            return []
    return out


class Drawing:
    """One flat picture. Every new shape lies on top of the shapes before it, like paper cut-outs."""
    STEP = .0011

    def __init__(self):
        self.v, self.f, self.c, self.y = [], [], [], 0.

    def _add(self, pts, faces, cols):
        b = len(self.v)
        self.v += [(x, self.y, z) for x, z in pts]
        self.f += [tuple(b + i for i in f) for f in faces]
        self.c += [lin(c) for c in cols] if isinstance(cols, list) else [lin(cols)] * len(pts)

    def fill(self, pts, color, line=0., inside=None, ink=INK):
        """Filled shape. line = outline thickness around it; inside = shape it must stay within."""
        pts = clean(list(pts))
        if inside:
            pts = clip(pts, clean(list(inside)))
            pts = clean(pts) if len(pts) > 2 else []
        if len(pts) < 3:
            return self
        if line:
            self._add(grow(pts, line), [range(len(pts))], ink)
            self.y -= self.STEP
        self._add(pts, [range(len(pts))], color)
        self.y -= self.STEP
        return self

    def soft(self, pts, color, shade, depth=1., lamp=(.5, .75)):
        """Round shape with an airbrushed edge: the shade colour gathers at the rim, away from the lamp."""
        pts = clean(list(pts))
        n, cx, cz = len(pts), sum(p[0] for p in pts) / len(pts), sum(p[1] for p in pts) / len(pts)
        radii, v, c = (1, .95, .89, .81, .70, .5), [], []
        for r in radii:
            e = max(0, (r - .5) / .5) ** 1.7
            for x, z in pts:
                m = math.hypot(x - cx, z - cz) or 1
                d = ((x - cx) * lamp[0] + (z - cz) * lamp[1]) / m
                v.append((cx + (x - cx) * r, cz + (z - cz) * r))
                c.append(mix(color, shade, min(1, e * (.30 + .70 * (1 - d) / 2) * depth)))
        f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(radii) - 1) for i in range(n)]
        self._add(v, f + [range((len(radii) - 1) * n, len(radii) * n)], c)
        self.y -= self.STEP
        return self

    def ring(self, pts, w=LINE, color=INK, inner=.3):
        """Thick outline laid on top, so whatever is drawn inside ends cleanly under it."""
        pts = clean(list(pts))
        n = len(pts)
        self._add(grow(pts, -w * inner) + grow(pts, w * (1 - inner)), [(i, n + i, n + (i + 1) % n, (i + 1) % n) for i in range(n)], color)
        self.y -= self.STEP
        return self

    def stroke(self, ctrl, r, color=INK, curved=True, taper=0., inside=None):
        """Pen line with round ends. taper 0..1 thins both ends (eyebrows, hair strands)."""
        pts = smooth(ctrl, k=6) if curved and len(ctrl) > 2 else [tuple(p) for p in ctrl]
        pts = [p for i, p in enumerate(pts) if i == 0 or math.dist(p, pts[i - 1]) > 1e-6]
        n, a, b, w = len(pts), [], [], []
        for i, (x, z) in enumerate(pts):
            q, s = pts[max(i - 1, 0)], pts[min(i + 1, n - 1)]
            m = math.hypot(s[0] - q[0], s[1] - q[1]) or 1
            nx, nz = -(s[1] - q[1]) / m, (s[0] - q[0]) / m
            u = i / max(n - 1, 1)
            w.append(r * (1 - taper * (2 * u - 1) ** 2))
            a.append((x + nx * w[-1], z + nz * w[-1]))
            b.append((x - nx * w[-1], z - nz * w[-1]))
        if inside:
            hull = clean(list(inside))
            for i in range(n - 1):
                q = clip([b[i], b[i + 1], a[i + 1], a[i]], hull)
                if len(q) > 2:
                    self._add(q, [range(len(q))], color)
            self.y -= self.STEP
            return self
        self._add(b + a, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], color)
        for i in (0, -1):
            self._add(ellipse(*pts[i], w[i], n=14), [range(14)], color)
        self.y -= self.STEP
        return self

    def build(self, stage, name, parent=None, y=0., shadow=False):
        me = bpy.data.meshes.new(stage.pre + name)
        me.from_pydata(self.v, [], [tuple(f) for f in self.f])
        if self.v:
            at = me.color_attributes.new("Col", "FLOAT_COLOR", "POINT")
            at.data.foreach_set("color", [k for c in self.c for k in c])
        me.materials.append(stage.toon_mat)
        o = stage.link(bpy.data.objects.new(stage.pre + name, me), parent)
        o.location.y = y
        o.visible_shadow = shadow
        return o


# ---------------------------------------------------------- faces: the drawings
EX = .28 * R            # eyes sit this far from the middle of the face
GOLD = "#ffd35a"


def draw_eyes(d, kind):
    for s in (-1, 1):
        x = s * EX
        if kind in ("lid", "angry", "sad", "side"):
            a = {"angry": -16, "sad": 14}.get(kind, 0) * s * -1
            px = x + (.07 * R if kind == "side" else 0)
            tilt = lambda pts: [(x + (u - x) * math.cos(math.radians(a)) - v * math.sin(math.radians(a)),
                                 (u - x) * math.sin(math.radians(a)) + v * math.cos(math.radians(a))) for u, v in pts]
            d.fill(tilt(ellipse(px, 0, .085 * R, .175 * R, 24, 180, 360)), INK)
            d.stroke(tilt([(x - .185 * R, 0), (x + .185 * R, 0)]), .027 * R)
        elif kind == "dot":
            d.fill(ellipse(x, 0, .072 * R, .115 * R, 24), INK)
        elif kind in ("open", "star"):
            d.fill(ellipse(x, 0, .10 * R, .155 * R, 32), INK)
            if kind == "star":
                star = [(x + math.sin(TAU * i / 8) * R * (.036, .15)[i % 2 == 0], math.cos(TAU * i / 8) * R * (.036, .17)[i % 2 == 0] + .03 * R) for i in range(8)]
                d.fill(star, GOLD).fill(ellipse(x, .03 * R, .03 * R, n=12), "#fffbe2")
            else:
                d.fill(ellipse(x + .03 * R, .06 * R, .03 * R, n=12), "#ffffff")
        elif kind == "wide":
            d.fill(ellipse(x, 0, .185 * R, n=36), "#ffffff", .034 * R).fill(ellipse(x, 0, .045 * R, n=16), INK)
        elif kind == "squeeze":
            d.stroke([(x + s * .10 * R, .10 * R), (x - s * .10 * R, 0), (x + s * .10 * R, -.10 * R)], .028 * R, curved=False)
        elif kind == "happy":
            d.stroke([(x - .14 * R, -.05 * R), (x, .09 * R), (x + .14 * R, -.05 * R)], .028 * R)
        elif kind == "closed":
            d.stroke([(x - .16 * R, 0), (x, -.02 * R), (x + .16 * R, 0)], .027 * R)
        elif kind == "dead":
            for k in (-1, 1):
                d.stroke([(x - .10 * R, -.10 * R * k), (x + .10 * R, .10 * R * k)], .028 * R)
        elif kind == "dizzy":
            d.stroke([(x + .17 * R * i / 22 * math.cos(i * .75), .17 * R * i / 22 * math.sin(i * .75)) for i in range(23)], .020 * R, curved=False)
        else:
            raise ValueError(f"unknown eyes '{kind}'")


def _open_mouth(d, w, h, teeth=True, tongue=True, bow=.05):
    """Open mouth with a curved top; teeth and tongue stay inside."""
    top = [(w * (2 * i / 12 - 1), -bow * R * math.cos(math.pi * (i / 12 - .5))) for i in range(13)]
    low = [(w * math.cos(a), -h * math.sin(a) ** .8) for a in (math.pi * i / 18 for i in range(1, 18))]
    shape = clean(top[::-1] + low[::-1])
    d.fill(shape, "#6d1626", .030 * R)
    hull = ellipse(0, -h * .42, w * .97, h * .62, 40, p=2.2)
    if tongue:
        d.fill(ellipse(0, -h * 1.02, w * .62, h * .42, 28), "#e8606f", inside=hull)
    if teeth:
        d.fill(clean(top[::-1] + [(x, z - .085 * R) for x, z in top]), "#fffdf5", inside=hull)


def draw_mouth(d, kind):
    if kind == "small":
        d.fill(ellipse(0, 0, .095 * R, .036 * R, 20, turn=-8), INK)
    elif kind == "flat":
        d.stroke([(-.13 * R, 0), (0, .01 * R), (.13 * R, 0)], .026 * R)
    elif kind == "smile":
        d.stroke([(-.20 * R, .05 * R), (0, -.05 * R), (.20 * R, .05 * R)], .028 * R)
    elif kind == "smirk":
        d.stroke([(-.13 * R, -.02 * R), (.04 * R, -.03 * R), (.18 * R, .08 * R)], .028 * R)
    elif kind == "frown":
        d.stroke([(-.17 * R, -.05 * R), (0, .05 * R), (.17 * R, -.05 * R)], .028 * R)
    elif kind == "worried":
        d.stroke([(-.15 * R, -.05 * R), (-.08 * R, .03 * R), (0, -.02 * R), (.08 * R, .03 * R), (.15 * R, -.05 * R)], .026 * R)
    elif kind == "wavy":
        d.stroke([(-.24 * R + .06 * R * i, .035 * R * (-1) ** i) for i in range(9)], .026 * R)
    elif kind == "o":
        d.fill(ellipse(0, 0, .085 * R, .105 * R, 28), "#6d1626", .030 * R)
    elif kind == "scream":
        d.fill(ellipse(0, -.06 * R, .17 * R, .25 * R, 36, p=2.3), "#6d1626", .032 * R)
        d.fill(ellipse(0, -.22 * R, .11 * R, .08 * R, 24), "#e8606f")
    elif kind == "talk":
        _open_mouth(d, .20 * R, .19 * R)
    elif kind == "talk_wide":
        _open_mouth(d, .27 * R, .27 * R)
    elif kind == "laugh":
        _open_mouth(d, .34 * R, .38 * R, bow=.02)
    elif kind == "grin":
        W, lip = .36 * R, lambda x: .06 * R - .11 * R * math.cos(math.pi * x / (.72 * R))
        top = [(W * (2 * i / 16 - 1), lip(W * (2 * i / 16 - 1))) for i in range(17)]
        low = lambda k: [(W * math.cos(a), .06 * R - (.06 + .23 * k) * R * math.sin(a)) for a in (math.pi * i / 24 for i in range(1, 24))]
        d.fill(top + low(1), "#c8414f", .032 * R)
        d.fill(top + low(.52), "#fffdf5")
        for i in range(-3, 4):
            x = i * .082 * R
            z = .06 * R - .1796 * R * math.sqrt(1 - (x / W) ** 2)
            d.fill([(x - .008 * R, z), (x + .008 * R, z), (x + .008 * R, lip(x)), (x - .008 * R, lip(x))], INK)
    elif kind in ("talk_e", "teeth"):
        sh = ellipse(0, 0, .27 * R, .095 * R, 40, p=3.4) if kind == "teeth" else ellipse(0, 0, .25 * R, .085 * R, 40, turn=4)
        d.fill(sh, "#fffdf5", .032 * R)
        for i in range(-3, 4):
            x = i * .078 * R
            d.fill([(x - .008 * R, -.1 * R), (x + .008 * R, -.1 * R), (x + .008 * R, .1 * R), (x - .008 * R, .1 * R)], INK, inside=sh)
        if kind == "teeth":
            d.fill([(-.3 * R, -.009 * R), (.3 * R, -.009 * R), (.3 * R, .009 * R), (-.3 * R, .009 * R)], INK, inside=sh)
    else:
        raise ValueError(f"unknown mouth '{kind}'")


# name: eyes, mouth, brow height, brow angle (+ = angry, inner ends down), one-sided lift, extras
FACES = {
    "neutral":    ("dot", "flat", 0, 0, 0, ()),
    "bored":      ("lid", "small", -.05, 0, 0, ()),
    "tired":      ("lid", "flat", -.02, -8, 0, ("bags",)),
    "smug":       ("lid", "smirk", .02, 4, .10, ()),
    "suspicious": ("side", "small", -.06, 8, .12, ()),
    "angry":      ("angry", "frown", -.12, 20, 0, ()),
    "furious":    ("angry", "teeth", -.13, 24, 0, ("anger",)),
    "evil":       ("angry", "grin", -.10, 20, 0, ()),
    "curious":    ("dot", "small", .10, -6, .06, ()),
    "surprised":  ("dot", "o", .14, -8, 0, ()),
    "shocked":    ("wide", "scream", .20, -10, 0, ("sweat", "lines")),
    "scared":     ("wide", "teeth", .16, -16, 0, ("sweat", "lines")),
    "nervous":    ("dot", "worried", .06, -14, 0, ("sweat",)),
    "strain":     ("squeeze", "teeth", -.08, 18, 0, ("sweat",)),
    "hurt":       ("squeeze", "o", .02, -12, 0, ()),
    "sad":        ("sad", "frown", .06, -20, 0, ()),
    "crying":     ("squeeze", "laugh", .08, -22, 0, ("tears",)),
    "happy":      ("happy", "smile", .08, -4, 0, ("blush",)),
    "laughing":   ("happy", "laugh", .10, -4, 0, ()),
    "excited":    ("open", "grin", .12, -6, 0, ()),
    "greedy":     ("star", "grin", .12, -6, 0, ()),
    "asleep":     ("closed", "small", .0, -6, 0, ()),
    "dead":       ("dead", "flat", .04, -10, 0, ()),
    "dizzy":      ("dizzy", "wavy", .08, -10, 0, ()),
}


def draw_extra(d, kind):
    """Little comic signs. Coordinates start at the middle of the head."""
    if kind == "sweat":
        drop = smooth([(0, .20 * R), (.09 * R, -.02 * R), (0, -.12 * R), (-.09 * R, -.02 * R)], True)
        d.fill(move(drop, .60 * R, .42 * R, 1.15), "#a9def5", .028 * R)
        d.stroke([(.565 * R, .40 * R), (.58 * R, .345 * R)], .016 * R, "#ffffff")
    elif kind == "lines":
        for s in (-1, 1):
            for a in (14, 32, 50):
                c, z = math.cos(math.radians(a)) * s, math.sin(math.radians(a))
                d.stroke([(c * 1.28 * R, z * 1.28 * R), (c * 1.55 * R, z * 1.55 * R)], .030 * R, "#fff3dc")
    elif kind == "blush":
        for s in (-1, 1):
            d.fill(ellipse(s * .50 * R, -.20 * R, .13 * R, .055 * R, 20), "#f5a59c")
    elif kind == "bags":
        for s in (-1, 1):
            d.stroke([(s * EX - .13 * R, -.02 * R), (s * EX, -.075 * R), (s * EX + .13 * R, -.02 * R)], .014 * R, "#a89aa4")
    elif kind == "tears":
        for s in (-1, 1):
            d.fill(smooth([(s * .34 * R, .02 * R), (s * .46 * R, .0), (s * .52 * R, -.6 * R), (s * .40 * R, -.62 * R)], True), "#a9def5", .022 * R)
    elif kind == "anger":
        for a in range(4):
            c, s = math.cos(a * TAU / 4), math.sin(a * TAU / 4)
            q = [(.05, .15), (.055, .055), (.15, .05)]
            d.stroke([((x * c - z * s) * R + .55 * R, (x * s + z * c) * R + .55 * R) for x, z in q], .024 * R, "#d3302c")
    elif kind in ("exclaim", "question"):
        z0 = 1.55 * R
        if kind == "exclaim":
            d.fill([(-.125 * R, z0 + .74 * R), (.125 * R, z0 + .74 * R), (.065 * R, z0 + .20 * R), (-.065 * R, z0 + .20 * R)], "#ffd23f", .045 * R)
        else:
            hook = [(-.16 * R, z0 + .42 * R), (-.10 * R, z0 + .58 * R), (.06 * R, z0 + .60 * R), (.14 * R, z0 + .46 * R), (.03 * R, z0 + .32 * R), (0, z0 + .19 * R)]
            d.stroke(hook, .095 * R).stroke(hook, .052 * R, "#ffd23f")
        d.fill(ellipse(0, z0, .095 * R, n=20), "#ffd23f", .045 * R)
    else:
        raise ValueError(f"unknown sign '{kind}'")


# ---------------------------------------------------------- hair, hats, beards
def _h(pts):
    """Head units (1 = head radius, 0,0 = middle of the head) to drawing units."""
    return [(x * R, z * R) for x, z in pts]


FRINGE = {
    "short": [(-1.2, .16), (-.92, .18), (-.78, .46), (-.42, .66), (.0, .70), (.44, .66), (.78, .46), (.92, .18), (1.2, .16)],
    "cap": [(-1.2, -.22), (-.90, -.16), (-.80, .26), (-.42, .50), (.14, .60), (.60, .52), (.83, .20), (.94, -.10), (1.2, -.12)],
    "zigzag": [(-1.2, 0), (-.94, -.02), (-.82, .50), (-.56, .38), (-.36, .72), (-.10, .50), (.12, .76), (.38, .50), (.60, .70), (.82, .42), (.95, .02), (1.2, 0)],
    "side": [(-1.2, -.30), (-.88, -.24), (-.84, .22), (-.66, .44), (.10, .74), (.68, .46), (.86, .22), (.94, -.05), (1.2, -.05)],
}


def draw_hair(style, color, skull):
    """Returns (behind the head, on the head, back view)."""
    behind, on, back = Drawing(), Drawing(), Drawing()
    hi = light(color, .16)
    top = [(1.2, 1.3), (-1.2, 1.3)]
    fringe = None
    if style == "afro":
        puff = [((1.33 + .055 * math.cos(17 * a)) * math.cos(a), .20 + (1.27 + .055 * math.cos(17 * a)) * math.sin(a)) for a in (TAU * i / 170 for i in range(170))]
        behind.fill(_h(puff), color, LINE)
        fringe = "short"
    elif style == "spiky":
        behind.fill(_h([(-1.0, .02), (-1.44, .26), (-1.06, .46), (-1.42, .92), (-.84, .90), (-.92, 1.46), (-.38, 1.16), (-.06, 1.70), (.26, 1.16), (.74, 1.52),
                        (.72, .96), (1.28, 1.00), (1.02, .54), (1.44, .32), (1.0, .02)]), color, LINE)
        fringe = "zigzag"
    elif style in ("bun", "topknot"):
        behind.fill(_h(ellipse(.08, 1.16, .30, .24, 36)), color, LINE * .9)
        fringe = "cap" if style == "bun" else None
    elif style == "long":
        behind.fill(_h(smooth([(-1.02, .4), (-.6, 1.02), (0, 1.12), (.6, 1.02), (1.04, .4), (1.12, -.4), (1.02, -1.0), (1.12, -1.42), (.62, -1.34), (0, -1.40), (-.62, -1.34), (-1.12, -1.42), (-1.02, -1.0), (-1.12, -.4)], True)), color, LINE)
        fringe = "side"
    elif style == "ponytail":
        behind.fill(_h(smooth([(-.7, .75), (-1.25, .72), (-1.55, .2), (-1.45, -.5), (-1.2, -.2), (-1.1, .25), (-.8, .4)], True)), color, LINE)
        fringe = "cap"
    elif style == "mohawk":
        behind.fill(_h([(-.34, .7), (-.52, 1.32), (-.24, 1.18), (-.16, 1.58), (.04, 1.28), (.24, 1.58), (.28, 1.18), (.56, 1.28), (.34, .7)]), color, LINE)
    elif style == "balding":
        for s in (-1, 1):
            on.fill(_h([(s * 1.2, -.18), (s * .88, -.10), (s * .90, .06), (s * .80, .10), (s * .84, .28), (s * .66, .52), (s * 1.2, .5)]), color, inside=skull)
    elif style in FRINGE:
        fringe = style
    elif style not in (None, "none"):
        raise ValueError(f"unknown hair '{style}'")
    if fringe:
        on.fill((_h(FRINGE[fringe]) if fringe == "zigzag" else smooth(_h(FRINGE[fringe]), k=6)) + _h(top), color, inside=skull)
        for a in (112, 96, 80, 64):
            c, s = math.cos(math.radians(a)), math.sin(math.radians(a))
            on.stroke(_h([(c * .92, s * .92), (c * .84 - .02, s * .80), (c * .74 - .05, s * .68)]), .010 * R, hi, taper=.7)
    if style not in (None, "none"):
        low = -.12 if style == "balding" else -.42
        back.fill(_h([(-1.2, low), (-.6, low - .10), (0, low - .02), (.6, low - .12), (1.2, low), (1.2, .45 if style == "balding" else 1.3), (-1.2, .45 if style == "balding" else 1.3)]), color, inside=skull)
        for x in (-.6, -.3, 0, .3, .6):
            z1 = .34 if style == "balding" else math.sqrt(1 - x * x) * .88
            back.stroke(_h([(x * .8, z1), (x, (z1 + low) / 2), (x * 1.04, low + .10)]), .010 * R, hi, taper=.7)
    return behind, on, back


def draw_hat(style, color):
    behind, on = Drawing(), Drawing()
    sh, hi, li = dark(color, .30), light(color, .30), LINE * .85
    up = {"beanie": .15, "cap": .20, "helmet": .20, "headband": .14, "chef": .10, "crown": .10}.get(style, .08)
    _h = lambda pts: [(x * R, (z + up) * R) for x, z in pts]
    if style == "beanie":
        on.fill(_h(ellipse(0, .22, 1.06, 1.02, 40, 5, 175)), color, li)
        on.fill(_h(ellipse(0, .22, 1.06, 1.02, 24, 118, 175) + ellipse(.22, .22, 1.06, .98, 24, 170, 122)), sh)
        cuff = smooth([(-1.10, .22), (-.55, .38), (0, .43), (.55, .38), (1.10, .22), (1.12, .50), (.55, .68), (0, .73), (-.55, .68), (-1.12, .50)], True, 5)
        on.fill(_h(cuff), color, li)
        for i in range(-4, 5):
            x = i * .23
            on.stroke(_h([(x, .46 - .19 * x * x), (x * 1.01, .66 - .19 * x * x)]), .014 * R, sh)
        behind.fill(_h([((.27 + .04 * math.cos(9 * a)) * math.cos(a), 1.30 + (.25 + .04 * math.cos(9 * a)) * math.sin(a)) for a in (TAU * i / 72 for i in range(72))]), "#f4e9d2", li)
    elif style == "cap":
        on.fill(_h(ellipse(0, .30, 1.04, .84, 40, 0, 180)), color, li)
        on.stroke(_h([(0, 1.12), (.03, .72), (0, .32)]), .014 * R, sh)
        on.fill(_h(smooth([(-.15, .30), (.55, .42), (1.55, .22), (1.62, .10), (1.0, .10), (.4, .18), (-.15, .16)], True)), sh, li)
        on.fill(_h(ellipse(0, 1.15, .09, .06, 20)), color, li * .7)
    elif style in ("brim", "tophat", "cone"):
        on.fill(_h(ellipse(0, .50, 1.62 if style == "brim" else 1.30, .17, 48)), color, li)
        if style == "brim":
            on.fill(_h(ellipse(0, .56, .86, .56, 40, 0, 180) + [(-.86, .50), (0, .42), (.86, .50)]), color, li)
        elif style == "tophat":
            on.fill(_h([(-.74, .50), (-.80, 1.52), (.80, 1.52), (.74, .50), (.4, .44), (-.4, .44)]), color, li)
        else:
            on.fill(_h([(-.80, .50), (-.56, .98), (-.33, 1.50), (-.13, 1.98), (0, 2.08), (.13, 1.98), (.33, 1.50), (.56, .98), (.80, .50), (.4, .43), (-.4, .43)]), color, li)
        band = [(-.80, .52), (-.4, .45), (.4, .45), (.80, .52), (.78, .72), (.4, .65), (-.4, .65), (-.78, .72)]
        on.fill(_h(band), "#c9332f" if style != "cone" else sh)
        on.stroke(_h([(-1.42 if style == "brim" else -1.12, .52), (-.6, .39), (.6, .39), (1.42 if style == "brim" else 1.12, .52)]), .014 * R, hi)
    elif style == "crown":
        on.fill(_h([(-.80, .48), (-.92, 1.22), (-.46, .92), (0, 1.38), (.46, .92), (.92, 1.22), (.80, .48), (.4, .40), (-.4, .40)]), color, li)
        for x, c in ((-.42, "#d9363e"), (0, "#3a7bd5"), (.42, "#d9363e")):
            on.fill(_h(ellipse(x, .62, .10, .10, 20)), c, li * .5)
    elif style == "headband":
        on.fill(_h([(-1.05, .28), (-.5, .42), (0, .46), (.5, .42), (1.05, .28), (1.05, .52), (.5, .68), (0, .72), (-.5, .68), (-1.05, .52)]), color, li * .6)
        on.fill(_h(smooth([(.95, .42), (1.40, .62), (1.48, .42), (1.10, .34)], True)), color, li * .6).fill(_h(smooth([(.95, .38), (1.42, .26), (1.36, .08), (1.05, .28)], True)), color, li * .6)
    elif style == "helmet":
        on.fill(_h(ellipse(0, .28, 1.12, .98, 44, 0, 180)), color, li)
        on.fill(_h(smooth([(-1.24, .20), (-.5, .33), (.5, .33), (1.24, .20), (1.26, .40), (.5, .52), (-.5, .52), (-1.26, .40)], True, 5)), sh, li)
        on.stroke(_h([(-.62, .86), (-.42, 1.02), (-.15, 1.10)]), .03 * R, hi)
    elif style == "chef":
        on.fill(_h(smooth([(-.70, .80), (-1.02, 1.12), (-.80, 1.52), (-.35, 1.50), (0, 1.72), (.35, 1.50), (.80, 1.52), (1.02, 1.12), (.70, .80)], True)), color, li)
        on.fill(_h([(-.78, .44), (0, .36), (.78, .44), (.76, .86), (0, .78), (-.76, .86)]), color, li)
    elif style not in (None, "none"):
        raise ValueError(f"unknown hat '{style}'")
    return behind, on


def draw_beard(d, style, color, skin):
    """Drawn around the mouth, so 0,0 is the middle of the mouth."""
    if style == "goatee":
        d.fill([(-.17 * R, -.22 * R), (0, -.18 * R), (.17 * R, -.22 * R), (.10 * R, -.52 * R), (0, -.60 * R), (-.10 * R, -.52 * R)], color)
    elif style == "moustache":
        for s in (-1, 1):
            d.fill(smooth([(0, .16 * R), (s * .20 * R, .17 * R), (s * .42 * R, .02 * R), (s * .20 * R, .06 * R), (0, .08 * R)], True), color)
    elif style == "full":
        d.fill(smooth([(-.66 * R, .26 * R), (-.34 * R, .16 * R), (0, .21 * R), (.34 * R, .16 * R), (.66 * R, .26 * R), (.58 * R, -.26 * R), (.26 * R, -.68 * R), (0, -.78 * R), (-.26 * R, -.68 * R), (-.58 * R, -.26 * R)], True), color)
        d.fill(ellipse(0, -.02 * R, .30 * R, .13 * R, 30), skin)
    elif style not in (None, "none"):
        raise ValueError(f"unknown beard '{style}'")


# ------------------------------------------------------------------ clothes
def bean(w, h):
    """The body: a rounded bean, a little wider at the bottom."""
    pts = ellipse(0, 0, w / 2, h / 2, 60, p=2.7)
    return [(x * (1 - .26 * z / h), z + h / 2 - .06) for x, z in pts]


def draw_outfit(d, body, color, pattern, items, w, h, back=False):
    """back: only what goes all the way round is drawn."""
    c2, hi, z0, z1 = dark(color, .34), light(color, .28), -.06, h - .06
    bar = lambda a, b: [(-w, a), (w, a), (w, b), (-w, b)]
    if pattern == "pleats":
        for i in range(-6, 7):
            x = i * w / 12
            d.stroke([(x * .88, z1), (x, (z0 + z1) / 2), (x * 1.06, z0)], .0040, c2, inside=body)
            d.stroke([(x * .88 + .008, z1), (x + .008, (z0 + z1) / 2), (x * 1.06 + .008, z0)], .0024, hi, inside=body)
    elif pattern == "stripes":
        for i in range(4):
            z = z0 + h * (.10 + .235 * i)
            d.fill(bar(z, z + h * .105), hi if i < 0 else mix(color, "#fff6e4", .72), inside=body)
    elif pattern == "bands":
        for i in range(6):
            z = z0 + h * (.03 + .165 * i)
            d.fill(bar(z, z + .016), c2, inside=body).fill(bar(z + .022, z + .029), GOLD, inside=body)
            for k in range(-5, 6):
                if i % 2 == 0 and abs(k) * .046 < w * .43:
                    d.fill(ellipse(k * .046, z + .062, .0105, n=12), "#f3dfb2", .005)
    elif pattern == "dots":
        for i in range(6):
            for k in range(-4, 5):
                d.fill(ellipse((k + (i % 2) / 2) * .085, z0 + .05 + i * .11, .016, n=14), hi, inside=body)
    elif pattern == "plaid":
        for i in range(-3, 4):
            d.fill([(i * .085 - .012, z0), (i * .085 + .012, z0), (i * .085 + .012, z1), (i * .085 - .012, z1)], c2, inside=body)
        for i in range(6):
            d.fill(bar(z0 + .06 + i * .10, z0 + .078 + i * .10), hi, inside=body)
    elif pattern not in (None, "plain"):
        raise ValueError(f"unknown pattern '{pattern}'")
    for it in items:
        name, col = it if isinstance(it, (tuple, list)) else (it, None)
        if back:
            if name in ("belt", "sash"):
                lo, up = (.26, .38) if name == "belt" else (.30, .44)
                d.fill(bar(z0 + h * lo, z0 + h * up), col or ("#5b3a22" if name == "belt" else "#d5322e"), .007, inside=body)
            elif name == "overalls":
                c = col or "#3f6fb0"
                d.fill(bar(z0 - .02, z0 + h * .48), c, .008, inside=body)
                for s in (-1, 1):
                    d.stroke([(-s * .10, z0 + h * .46), (s * .12, z1)], .018, c, inside=body)
            elif name == "strap":
                d.fill([(-.10, z1 + .05), (-.18, z1), (.17, z0 + .02), (.25, z0 + .08)], col or "#6b4426", .009, inside=body)
            elif name == "scarf":
                d.fill(smooth([(-.20, z1 + .03), (0, z1 + .06), (.20, z1 + .03), (.22, z1 - .05), (0, z1 - .09), (-.22, z1 - .05)], True), col or "#d8433b", .020)
            continue
        if name == "collar":
            d.fill([(-.11, z1), (0, z1 - .15), (.11, z1), (.06, z1 + .05), (-.06, z1 + .05)], col or "#f4ead6", .008, inside=body)
        elif name == "robe":
            c = col or "#f1dfb6"
            d.fill([(-.10, z1 + .02), (.10, z1 + .02), (.055, z0 - .02), (-.055, z0 - .02)], c, .010, inside=body)
            d.stroke([(-.085, z1), (0, z1 - .13), (.085, z1)], .008, dark(c, .5), curved=False)
        elif name == "suit":
            d.fill([(-.12, z1 + .02), (.12, z1 + .02), (0, z1 - .32)], "#f7f4ee", .008, inside=body)
            d.fill([(-.022, z1 - .02), (.022, z1 - .02), (.034, z1 - .22), (0, z1 - .28), (-.034, z1 - .22)], col or "#c0392b", .006, inside=body)
            d.stroke([(0, z1 - .32), (0, z0)], .006, c2, inside=body)
        elif name == "belt":
            d.fill(bar(z0 + h * .26, z0 + h * .38), col or "#5b3a22", .007, inside=body)
            d.fill(ellipse(0, z0 + h * .32, .045, .042, 20, p=4), GOLD, .008)
        elif name == "sash":
            c = col or "#d5322e"
            d.fill(bar(z0 + h * .30, z0 + h * .44), c, .007, inside=body)
            d.stroke([(-w / 2, z0 + h * .37), (w / 2, z0 + h * .37)], .003, dark(c, .4), inside=body)
            for s in (-1, 1):
                d.fill([(s * .01, z0 + h * .34), (s * .05, z0 + h * .33), (s * .075, z0 + h * .08), (s * .03, z0 + h * .10)], c, .009)
                d.fill(smooth([(0, z0 + h * .37), (s * .075, z0 + h * .48), (s * .09, z0 + h * .32)], True), c, .009)
            d.fill(ellipse(0, z0 + h * .37, .022, .026, 16), c, .008)
        elif name == "strap":
            c = col or "#6b4426"
            d.fill([(.10, z1 + .05), (.18, z1), (-.17, z0 + .02), (-.25, z0 + .08)], c, .009, inside=body)
        elif name == "buttons":
            for i in range(3):
                d.fill(ellipse(.02, z1 - .16 - i * .13, .018, n=16), col or "#f6ead0", .008)
        elif name == "zip":
            d.stroke([(0, z1), (.01, h * .4), (0, z0)], .006, col or c2, inside=body)
            d.fill(ellipse(.004, z1 - .14, .012, .020, 14), "#d9dde3", .006)
        elif name == "pocket":
            d.fill(ellipse(-.09, z0 + h * .36, .062, .056, 24, p=4.5), col or c2, .008)
        elif name == "apron":
            d.fill(smooth([(-.13, z1 - .13), (.13, z1 - .13), (.19, h * .42), (.18, z0 + .04), (-.18, z0 + .04), (-.19, h * .42)], True, 6), col or "#f5efe2", .009, inside=body)
        elif name == "overalls":
            c = col or "#3f6fb0"
            d.fill(bar(z0 - .02, z0 + h * .48), c, .008, inside=body).fill([(-.12, z0 + h * .44), (.12, z0 + h * .44), (.105, z0 + h * .74), (-.105, z0 + h * .74)], c, .008)
            for s in (-1, 1):
                d.stroke([(s * .085, z0 + h * .72), (s * .13, z1)], .018, c).fill(ellipse(s * .085, z0 + h * .69, .016, n=14), GOLD, .006)
        elif name == "scarf":
            c = col or "#d8433b"
            d.fill([(-.13, z1 - .02), (-.03, z1 - .03), (-.03, z1 - .30), (-.14, z1 - .28)], c, .016)
            for z in (.12, .20):
                d.fill([(-.135, z1 - z), (-.032, z1 - z - .01), (-.032, z1 - z - .04), (-.137, z1 - z - .03)], "#f6ead0")
            d.fill(smooth([(-.20, z1 + .03), (0, z1 + .06), (.20, z1 + .03), (.22, z1 - .05), (0, z1 - .09), (-.22, z1 - .05)], True), c, .020)
        else:
            raise ValueError(f"unknown clothing item '{name}'")


# --------------------------------------------------------------- body language
# hands are measured from the hip (x right, z up, turning with the body); lean / tilt in degrees; crouch lowers the hip
POSES = {
    "stand":     dict(L=(-.31, -.11), R=(.31, -.11)),
    "hips":      dict(L=(-.21, .10), R=(.21, .10)),
    "one_hip":   dict(L=(-.31, -.11), R=(.21, .10), lean=-3, tilt=4),
    "crossed":   dict(L=(.13, .20), R=(-.13, .25)),
    "hold":      dict(L=(-.09, .17), R=(.10, .17)),
    "carry":     dict(L=(-.31, -.11), R=(.36, .22)),
    "point":     dict(L=(-.21, .10), R=(.80, .50), lean=5),
    "point_up":  dict(L=(-.21, .10), R=(.52, 1.02)),
    "wave":      dict(L=(-.31, -.11), R=(.58, .92), tilt=5),
    "cheer":     dict(L=(-.52, .98), R=(.52, .98), tilt=-2),
    "shock":     dict(L=(-.52, .74), R=(.52, .74), lean=-7, tilt=-4),
    "scared":    dict(L=(-.10, .47), R=(.10, .47), lean=-5, crouch=.07),
    "shrug":     dict(L=(-.56, .34), R=(.56, .34), tilt=9),
    "think":     dict(L=(.08, .18), R=(.13, .50), tilt=7),
    "facepalm":  dict(L=(.06, .14), R=(.05, .94), lean=4, tilt=9),
    "reach":     dict(L=(.44, .20), R=(.78, .30), lean=11, tilt=4),
    "push":      dict(L=(.62, .34), R=(.70, .40), lean=17, crouch=.05),
    "pick_up":   dict(L=(.40, -.02), R=(.62, -.10), lean=52, tilt=-14, crouch=.20),
    "creep":     dict(L=(.16, .34), R=(.40, .36), lean=15, tilt=-6, crouch=.09),
    "sit":       dict(L=(-.16, .02), R=(.16, .02), crouch=.30, feet=.20),
    "back_off":  dict(L=(-.34, .38), R=(.34, .42), lean=-13, tilt=5, crouch=.04),
    "laugh":     dict(L=(-.08, .22), R=(.16, .24), lean=-9, tilt=-12),
    "sad":       dict(L=(-.24, -.16), R=(.24, -.16), lean=7, tilt=11, crouch=.03),
    "salute":    dict(L=(-.31, -.08), R=(.27, .98)),
}


def ease(k, how):
    k = min(max(k, 0.), 1.)
    if how == "linear":
        return k
    if how == "snap":                                    # fast start, tiny overshoot, settle: the usual cartoon move
        return 1 - (1 - k) ** 3 * math.cos(k * 4.2)
    if how == "in":
        return k * k
    if how == "out":
        return 1 - (1 - k) ** 2
    return k * k * (3 - 2 * k)


def _lerp(a, b, k):
    return tuple(x + (y - x) * k for x, y in zip(a, b)) if isinstance(a, tuple) else a + (b - a) * k


class Track:
    """A value over time, described as moves: at t start going to v, arriving after dur seconds."""

    def __init__(self, start):
        self.start, self.moves = start, []

    def to(self, t, v, dur=0., how="smooth"):
        self.moves.append((t, len(self.moves), v, dur, how))

    def run(self, times):
        moves, i, a, cur, out = sorted(self.moves, key=lambda m: m[:2]), 0, self.start, self.start, []
        live = None
        for t in times:
            while i < len(moves) and moves[i][0] <= t + 1e-6:
                if live:
                    cur = _lerp(a, live[2], ease((moves[i][0] - live[0]) / live[3], live[4]) if live[3] else 1)
                a, live, i = cur, moves[i], i + 1
            if live:
                cur = _lerp(a, live[2], ease((t - live[0]) / live[3], live[4]) if live[3] else 1)
            out.append(cur)
        return out


def bend(a, b, length, side, stretch=1.3, down=0.):
    """Elbow or knee between a and b. side = which way it sticks out (-1 left, 1 right); down > 0 lets it hang, as elbows do.
    Too far away: the limb stretches."""
    dx, dz = b[0] - a[0], b[1] - a[1]
    d = math.hypot(dx, dz) or 1e-6
    if d > length * stretch:
        b = (a[0] + dx / d * length * stretch, a[1] + dz / d * length * stretch)
        dx, dz, d = b[0] - a[0], b[1] - a[1], length * stretch
    h = math.sqrt(max((length / 2) ** 2 - (d / 2) ** 2, 0)) + .012
    nx, nz = dz / d, -dx / d
    if nx * side - nz * down < 0 or (abs(nx) < .15 and nz > 0):
        nx, nz = -nx, -nz
    return (a[0] + dx / 2 + nx * h, a[1] + dz / 2 + nz * h), b


# ----------------------------------------------------------------- keyframes
def put(idb, path, index, frames, vals, mode="LINEAR"):
    """Write one animation curve; keys that say nothing new are left out so the file stays light and editable."""
    keep = [i for i in range(len(vals)) if i in (0, len(vals) - 1) or
            (vals[i] != vals[i - 1] if mode == "CONSTANT" else abs(vals[i] * 2 - vals[i - 1] - vals[i + 1]) > 1e-6)]
    if max(vals) - min(vals) < 1e-7:
        keep = [0]
    ad = idb.animation_data_create()
    if not ad.action:
        ad.action = bpy.data.actions.new(idb.name)
    act = ad.action
    if hasattr(act, "fcurve_ensure_for_datablock"):
        fc = act.fcurve_ensure_for_datablock(idb, path, index=index)
    else:
        fc = act.fcurves.find(path, index=index) or act.fcurves.new(path, index=index)
    kp = fc.keyframe_points
    kp.add(len(keep))
    kp.foreach_set("co", [c for i in keep for c in (frames[i], vals[i])])
    kp.foreach_set("interpolation", [{"CONSTANT": 0, "LINEAR": 1}[mode]] * len(keep))
    fc.update()


def put_vec(idb, path, frames, rows):
    for i in range(len(rows[0])):
        put(idb, path, i, frames, [r[i] for r in rows])


# ----------------------------------------------------------------- the camera
class Cam:
    LENS = 35

    def __init__(self, stage):
        self.st, self.pos, self.look, self.shakes, self.drift = stage, Track((0., -6., 1.4)), Track((0., 0., 1.2)), [], .012
        d = bpy.data.cameras.new(stage.pre + "cam")
        d.lens, d.clip_end = self.LENS, 400
        self.obj = stage.link(bpy.data.objects.new(stage.pre + "cam", d))
        self.aim = stage.empty("aim")
        c = self.obj.constraints.new("TRACK_TO")
        c.target, c.track_axis, c.up_axis = self.aim, "TRACK_NEGATIVE_Z", "UP_Y"
        stage.scene.camera = self.obj

    def frame(self, look, tall=3.6, yaw=0., pitch=5.):
        """Camera spot that shows `tall` units of height around `look`. yaw > 0 films from screen right, pitch > 0 from above.
        Close-up 1.4, waist up 2.0, full body 3.2, two people 4, wide place 7 or more. In a tall video the width shown is only
        tall x 9/16, so two people 1.1 apart need about 4."""
        k = self.st.w / self.st.h
        d = tall / 2 / (18 / self.LENS * (1 if k <= 1 else 1 / k))
        y, p = math.radians(yaw), math.radians(pitch)
        return (look[0] + d * math.sin(y) * math.cos(p), look[1] - d * math.cos(y) * math.cos(p), look[2] + d * math.sin(p)), tuple(map(float, look))

    def cut(self, t, pos, look):
        self.pos.to(t, tuple(map(float, pos)))
        self.look.to(t, tuple(map(float, look)))

    def glide(self, t, dur, pos, look, how="smooth"):
        self.pos.to(t, tuple(map(float, pos)), dur, how)
        self.look.to(t, tuple(map(float, look)), dur, how)

    def shake(self, t, amount=.06, dur=.35):
        self.shakes.append((t, amount, dur))

    def bake(self, ts, fr):
        P, L = self.pos.run(ts), self.look.run(ts)
        for i, t in enumerate(ts):
            n = [self.drift * noise.noise((t * .55, k * 9.1, 3.3)) for k in range(3)]
            for a, amt, dur in self.shakes:
                if a <= t < a + dur:
                    q = amt * (1 - (t - a) / dur)
                    n[0] += q * math.sin(t * 95)
                    n[2] += q * math.cos(t * 81)
            L[i] = tuple(v + k for v, k in zip(L[i], n))
        self.P, self.L = P, L
        put_vec(self.obj, "location", fr, P)
        put_vec(self.aim, "location", fr, L)


# -------------------------------------------------------------- the character
class Toon:
    def __init__(self, stage, name, at=(0, 0), size=1., skin="pale", hair="short", hair_color="#221a24", hat=None, hat_color="#3f8f6b",
                 beard=None, brows=1., outfit="#3fae92", pattern="plain", items=(), head=1., body=(1., 1.), extras=(), seed=None):
        self.st, self.name, self.size, self.hs = stage, name, size, head
        self.rng = random.Random(seed if seed is not None else name)
        self.skin = SKINS.get(skin, skin)
        self.hair_color, self.always, self.beard = hair_color, tuple(extras), beard
        self.w, self.h = .47 * body[0], .62 * body[1]
        self.neck = self.h - .08
        at = tuple(map(float, at)) + (0.,) * (3 - len(at))
        self.pos, self.jump = Track(at), Track(0.)
        self.lean, self.tilt, self.crouch, self.look, self.feet = Track(0.), Track(0.), Track(0.), Track(0.), Track(.12)
        self.stretch = Track(1.)
        self.moves = {"L": [], "R": []}
        self.face_keys, self.mouth_keys, self.signs, self.walks, self.backs = [(0., "neutral")], [], [], [], []
        self.idle, self.blinks, self.knee = 1., True, 0
        self.body_shape = bean(self.w, self.h)
        self._last = at
        self._build(hair, hat, hat_color, outfit, pattern, items, brows)
        self.pose(0, "stand", dur=0)

    # ------------------------------------------------------------- drawing
    def _build(self, hair, hat, hat_color, outfit, pattern, items, brows):
        st, n = self.st, self.name + "_"
        self.root = st.empty(n + "root")
        self.root.scale = (self.size,) * 3
        c = self.root.constraints.new("LOCKED_TRACK")
        c.target, c.track_axis, c.lock_axis = st.cam.obj, "TRACK_NEGATIVE_Y", "LOCK_Z"
        self.sq = st.empty(n + "squash", self.root)
        self.upper = st.empty(n + "upper", self.sq)
        self.head = st.empty(n + "head", self.upper)
        self.head.scale = (self.hs,) * 3
        self.limb = {k: self._limb(n + k, -.052 if "arm" in k else .05, 7 if "leg" in k else 5) for k in ("legL", "legR", "armL", "armR")}
        self.hand = {}
        for s in "LR":
            d = Drawing().fill(ellipse(0, 0, .047, .043, 24), INK).stroke(ellipse(.004, .002, .021, n=10, a0=20, a1=200), .004, "#57434f")
            self.hand[s] = d.build(st, n + "hand" + s, self.sq, -.060)
        B = self.body_shape
        Drawing().fill(grow(clean(B), LINE * .7), INK).build(st, n + "body_shadow", self.upper, .004, True)
        Drawing().soft(B, outfit, dark(outfit, .45), .95).build(st, n + "body", self.upper)
        self.clothes = []
        for tag in ("clothes", "clothes_back"):
            d = Drawing()
            draw_outfit(d, clean(B), outfit, pattern, items, self.w, self.h, tag == "clothes_back")
            self.clothes.append(d.build(st, n + tag, self.upper, -.004))
        d = Drawing().ring(B)
        rim = [p for p in grow(clean(B), -.028) if p[0] > self.w * .30 and p[1] > self.h * .30]
        d.stroke(sorted(rim, key=lambda p: p[1]), .0042, light(outfit, .62), taper=.8)
        for s in (-1, 1):
            d.fill(ellipse(s * SHOULDER[0] * self.w / .47, SHOULDER[1] * self.h / .62, LIMB, n=16), INK)
        d.build(st, n + "body_line", self.upper, -.034)
        skull = [(x * (1 + .055 * z / R), z) for x, z in ellipse(0, 0, R * 1.015, R * .985, 80, p=2.12)]
        H = st.empty(n + "skull", self.head)               # everything below starts at the middle of the head
        H.location.z = R * .97
        warm = mix(self.skin, "#c98fb4", .42) if sum(rgb(self.skin)) > 2 else dark(self.skin, .34)
        Drawing().fill(grow(clean(skull), LINE * .7), INK).build(st, n + "head_shadow", H, -.066, True)
        Drawing().soft(skull, self.skin, warm, 1.15).build(st, n + "skin", H, -.070)
        behind, on, back = draw_hair(hair, self.hair_color, skull)
        d = Drawing().ring(skull)
        if hair in ("afro", "spiky", "long", "mohawk"):       # hair that rises over the head: no black line through it
            d.stroke(ellipse(0, 0, R * 1.015 + LINE * .18, R * .985 + LINE * .18, 40, 66 if hair == "mohawk" else 16, 114 if hair == "mohawk" else 164), LINE * .60, self.hair_color, curved=False)
        d.stroke(ellipse(0, 0, R * .925, R * .90, 20, 22, 62), .0042, light(self.skin, .8), taper=.8)
        d.build(st, n + "head_line", H, -.096)
        self.shift = [(behind.build(st, n + "hair_behind", H, .020, True), -.05), (on.build(st, n + "hair", H, -.080), .05)]
        self.back_view = back.build(st, n + "hair_back", H, -.088)
        hb, ho = draw_hat(hat, hat_color)
        self.shift += [(hb.build(st, n + "hat_behind", H, .014, True), -.04), (ho.build(st, n + "hat", H, -.140, True), .05)]
        self.H = H
        self.face = st.empty(n + "face", H)
        self.face.location.y = -.100
        self.mouth_at = st.empty(n + "mouth", self.face)
        self.mouth_at.location = (0, -.004, -.34 * R)
        d = Drawing()
        draw_beard(d, self.beard, self.hair_color, self.skin)
        d.build(st, n + "beard", self.mouth_at, .003)
        self.brow = {}
        ink = mix(self.hair_color, INK, .6)
        for s in (-1, 1):
            d = Drawing()
            if brows:
                d.stroke([(-.20 * R, -.035 * R), (-.02 * R * s, .025 * R), (.20 * R, -.035 * R)], .052 * R * brows, ink, taper=.45)
            self.brow[s] = d.build(st, n + ("browL" if s < 0 else "browR"), self.face, -.012)
        self.parts = {}

    def _limb(self, name, y, n):
        cu = bpy.data.curves.new(self.st.pre + name, "CURVE")
        cu.dimensions, cu.bevel_depth, cu.bevel_resolution, cu.use_fill_caps, cu.resolution_u = "3D", LIMB, 2, True, 6
        sp = cu.splines.new("NURBS")
        sp.points.add(n - 1)
        for p in sp.points:
            p.co = (0, 0, 0, 1)
        sp.order_u, sp.use_endpoint_u = 3, True
        if n == 7:
            sp.points[-1].radius = .8
        cu.materials.append(self.st.ink_mat)
        o = self.st.link(bpy.data.objects.new(self.st.pre + name, cu), self.sq)
        o.location.y, o.scale.y = y, .12
        o.visible_shadow = "leg" in name
        return o

    def part(self, group, kind):
        """Eyes, mouths and signs are drawn once, the first time they are used."""
        if (group, kind) not in self.parts:
            d = Drawing()
            {"eyes": draw_eyes, "mouth": draw_mouth, "sign": draw_extra}[group](d, kind)
            on_face = kind in ("blush", "bags", "tears")
            parent = {"eyes": self.face, "mouth": self.mouth_at, "sign": self.face if on_face else self.H}[group]
            y = {"eyes": -.006, "mouth": 0, "sign": -.003 if on_face else -.160}[group]
            self.parts[group, kind] = d.build(self.st, f"{self.name}_{group}_{kind}", parent, y)
        return self.parts[group, kind]

    def draw_on(self, where):
        """Custom drawing on "head" (0,0 = middle of the head), "body" (0,0 = hip) or "face" (0,0 = between the eyes).
        Use as:  with toon.draw_on("head") as d: d.fill(...)"""
        toon = self

        class _Ctx:
            def __enter__(s):
                s.d = Drawing()
                return s.d

            def __exit__(s, *exc):
                if exc[0] is None:
                    par, y = {"head": (toon.H, -.145), "body": (toon.upper, -.038), "face": (toon.face, -.010)}[where]
                    s.d.build(toon.st, f"{toon.name}_{where}_extra", par, y)
        return _Ctx()

    # -------------------------------------------------------------- acting
    def pose(self, t, name=None, face=None, look=None, dur=.20, mirror=False, how="snap", **over):
        """Go to a body pose. mirror swaps left and right. Extra keywords change single values: lean, tilt, crouch, L, R, feet."""
        dur = dur if t > 0 else 0.
        if name:
            p = dict(lean=0, tilt=0, crouch=0, feet=.12) | POSES[name]
            if mirror:
                p |= dict(L=(-p["R"][0], p["R"][1]), R=(-p["L"][0], p["L"][1]), lean=-p["lean"], tilt=-p["tilt"])
            over = p | over
        for k in ("lean", "tilt", "crouch", "feet"):
            if k in over:
                getattr(self, k).to(t, float(over[k]), dur, how)
        for s in "LR":
            if s in over:
                self.moves[s].append((t, ("body", *map(float, over[s])), dur, how))
        if face:
            self.feel(t, face)
        if look is not None:
            self.look.to(t, float(look), max(dur, .10) if t else 0, "smooth")
        return self

    def feel(self, t, face):
        """Change the face. See FACES."""
        if face not in FACES:
            raise ValueError(f"unknown face '{face}', use one of {sorted(FACES)}")
        self.face_keys.append((t, face))
        return self

    def turn(self, t, look, dur=.14):
        """Turn the head: -1 screen left ... 0 to us ... 1 screen right."""
        self.look.to(t, float(look), dur, "smooth")
        return self

    def show_back(self, t0, t1):
        """Seen from behind between t0 and t1."""
        self.backs.append((t0, t1))
        return self

    def sign(self, t0, t1, kind):
        """sweat, lines, blush, tears, anger, bags, exclaim or question."""
        self.signs.append((t0, t1, kind))
        return self

    def reach(self, t, hand, point, dur=.22, how="snap"):
        """Put a hand on a point of the world (x, y, z), and keep it there until the next pose."""
        self.moves[hand].append((t, ("world", *map(float, point)), dur, how))
        return self

    def hop(self, t, height=.22, dur=.32):
        """Jump of fright or joy, with squash before and after."""
        self.stretch.to(t - .10, .90, .09)
        self.stretch.to(t, 1.10, .05)
        self.jump.to(t, height, dur / 2, "out")
        self.jump.to(t + dur / 2, 0., dur / 2, "in")
        self.stretch.to(t + dur, .88, .04)
        self.stretch.to(t + dur + .06, 1., .22, "snap")
        return self

    def tremble(self, t0, t1, amount=.010):
        self.walks.append(dict(kind="tremble", t0=t0, t1=t1, amount=amount))
        return self

    def walk(self, t, to, style="walk", t1=None, arms=True, look=None):
        """Walk to (x, y). style: walk, run or sneak. Returns the arrival time."""
        a, b = self._last, tuple(map(float, to)) + (0.,) * (3 - len(to))
        dist = math.dist(a[:2], b[:2])
        step, beat, lift, lean = {"walk": (.46, .26, .10, 7), "run": (.74, .165, .20, 17), "sneak": (.44, .42, .20, 13)}[style]
        n = max(2, round(dist / step / self.size))
        t1 = t1 or t + n * beat
        self.pos.to(t, b, t1 - t, "linear")
        self.walks.append(dict(kind="walk", t0=t, t1=t1, a=a, b=b, n=n, lift=lift, lean=lean, arms=arms, look=look))
        self._last = b
        return t1

    def say(self, words):
        """Move the lips. words = [(start, end, "text"), ...]"""
        shape = {"a": "talk_wide", "i": "talk_e", "e": "talk_e", "y": "talk_e", "o": "o", "u": "o"}
        for a, b, text in words:
            v = [shape[c] for c in text.lower() if c in shape] or ["talk"]
            v = [m for i, m in enumerate(v) if i == 0 or m != v[i - 1]]
            n = max(1, round((b - a) / .10))
            for i in range(n):
                m = v[min(i // 2 * len(v) // max(1, (n + 1) // 2), len(v) - 1)] if i % 2 == 0 else ("talk" if n > 2 else "small")
                self.mouth_keys.append((a + (b - a) * i / n, m))
            self.mouth_keys.append((b, None))
        return self

    # --------------------------------------------------------------- baking
    def bake(self, ts, fr):
        rng, sz = self.rng, self.size
        pos, jump, lean, tilt, crouch, look, feet, stretch = (tr.run(ts) for tr in (
            self.pos, self.jump, self.lean, self.tilt, self.crouch, self.look, self.feet, self.stretch))
        ph = [rng.uniform(0, TAU) for _ in range(4)]
        self.yaw = [math.atan2(c[0] - p[0], -(c[1] - p[1])) for c, p in zip(self.st.cam.P, pos)]
        rows = {k: [] for k in ("root", "sq", "up", "upr", "headr", "face", "facesx", "handL", "handR", "legL", "legR", "armL", "armR", "armYL", "armYR")}
        self.world = {"L": [], "R": [], "head": []}
        hand = {s: dict(m=sorted(self.moves[s], key=lambda m: m[0]), i=0, a=None, live=None, cur=None) for s in "LR"}
        feet_now = {"L": (-.12, 0.), "R": (.12, 0.)}
        since = 9.
        for i, t in enumerate(ts):
            th, wob = self.yaw[i], self.idle
            le = lean[i] + wob * .8 * math.sin(t * 1.9 + ph[0])
            ti = tilt[i] + wob * 1.3 * math.sin(t * 1.35 + ph[1])
            hz, x0, lk = HIP - crouch[i], 0., look[i]
            st = stretch[i] * (1 + .006 * wob * math.sin(t * 3.1 + ph[2]))
            goal = {s: (k * feet[i], 0.) for s, k in (("L", -1), ("R", 1))}
            swing, walking, knee = 0., False, self.knee
            for w in self.walks:
                if not w["t0"] <= t < w["t1"]:
                    continue
                if w["kind"] == "tremble":
                    x0 += w["amount"] * math.sin(t * 88)
                    continue
                walking = True
                u = (t - w["t0"]) / (w["t1"] - w["t0"]) * w["n"]
                k, q = int(u), u - int(u)
                dx, dy = w["b"][0] - w["a"][0], w["b"][1] - w["a"][1]
                dist = math.hypot(dx, dy) or 1
                side = (dx * math.cos(th) + dy * math.sin(th)) / dist          # 1 = to screen right, 0 = towards or away from us
                sl, last = dist / w["n"] / sz, w["n"]
                q2 = ease(min(q / .82, 1), "smooth")
                a, b = max(k - 1, 0), min(k + 1, last)
                spots = {k % 2: (a + (b - a) * q2, w["lift"] * math.sin(math.pi * q2)), 1 - k % 2: (min(k, last), 0.)}
                for s, j in (("L", 0), ("R", 1)):
                    goal[s] = ((spots[j][0] - u) * sl * side + (-1, 1)[j] * .11 * (1 - .75 * abs(side)), spots[j][1])
                hz -= (.035 * math.cos(TAU * q) * (1 if w["lean"] < 15 else 1.6) + .035) * (.25 + .75 * abs(side))
                le += w["lean"] * side + 5 * math.sin(math.pi * u) * (1 - abs(side))
                ti += -w["lean"] * .45 * side + 2.5 * math.sin(TAU * u)
                swing = math.sin(math.pi * u + math.pi / 2) * w["arms"] * (.30 * abs(side) + .08) * (1.3 if w["lean"] > 15 else 1)
                lk = w["look"] if w["look"] is not None else (.75 * side if abs(side) > .3 else lk * .5)
                knee = 1 if side > .3 else -1 if side < -.3 else 0
            since = 0 if walking else since + 1 / self.st.fps
            k = .55 if since < .4 and not walking else 1. if walking and since == 0 and i and feet_now.get("walk") else .6
            feet_now["walk"] = walking
            for s in "LR":
                g = goal[s]
                f = feet_now[s]
                feet_now[s] = (f[0] + (g[0] - f[0]) * k, f[1] + (g[1] - f[1]) * k)
            ca, sa = math.cos(math.radians(le)), math.sin(math.radians(le))
            up = lambda x, z: (x0 + x * ca + z * sa, hz - x * sa + z * ca)      # body space to standing space
            rows["root"].append((pos[i][0], pos[i][1], pos[i][2] + jump[i]))
            rows["sq"].append((st ** -.7, 1., st))
            rows["up"].append((x0, 0., hz))
            rows["upr"].append((0., math.radians(le), 0.))
            rows["headr"].append((0., math.radians(ti), 0.))
            rows["face"].append((lk * .30 * R, -.100, -.05 * R))
            rows["facesx"].append((1 - .13 * abs(lk), 1., 1.))
            to_local = lambda p: (((p[0] - pos[i][0]) * math.cos(th) + (p[1] - pos[i][1]) * math.sin(th)) / sz, (p[2] - pos[i][2] - jump[i]) / sz)
            to_world = lambda p, near=0.: (pos[i][0] + (p[0] * math.cos(th) + near * math.sin(th)) * sz, pos[i][1] + (p[0] * math.sin(th) - near * math.cos(th)) * sz, pos[i][2] + jump[i] + p[1] * st * sz)
            hx, hz2 = up(0, self.neck)
            hx, hz2 = hx + R * self.hs * math.sin(math.radians(le + ti)), hz2 + R * self.hs * math.cos(math.radians(le + ti))
            behind = any(a <= t < b for a, b in self.backs)
            for s, sg in (("L", -1), ("R", 1)):
                H = hand[s]
                spot = lambda v: up(v[1] + swing * (-sg), v[2]) if v[0] == "body" else to_local(v[1:]) if v[0] == "world" else v[1:]
                while H["i"] < len(H["m"]) and H["m"][H["i"]][0] <= t + 1e-6:
                    done = H["live"] and t >= H["live"][0] + H["live"][2]
                    H["a"] = H["live"][1] if done else ("plain", *H["cur"]) if H["cur"] else H["m"][H["i"]][1]
                    H["live"] = H["m"][H["i"]]
                    H["i"] += 1
                m = H["live"]
                pt = _lerp(tuple(spot(H["a"])), tuple(spot(m[1])), ease((t - m[0]) / m[2], m[3]) if m[2] else 1)
                sh = up(sg * SHOULDER[0] * self.w / .47, SHOULDER[1] * self.h / .62)
                elbow, pt = bend(sh, pt, ARM, sg, down=1.3)
                H["cur"] = pt
                self.world[s].append(to_world(pt))
                tx, tz = pt[0] - hx, pt[1] - hz2
                over = math.hypot(tx, tz) < 1.18 * R * self.hs or (pt[1] > sh[1] and abs(tx) < .30)
                rows["hand" + s].append((pt[0], .028 if behind else -.185 if over else -.060, pt[1]))
                rows["armY" + s].append(.034 if behind else -.178 if over else -.052)
                rows["arm" + s].append([sh, _lerp(sh, elbow, .55), elbow, _lerp(elbow, pt, .45), pt])
                hip, ft = up(sg * .085 * self.w / .47, -.02), (x0 + feet_now[s][0], feet_now[s][1] + LIMB)
                kn, ft = bend(hip, ft, LEG, knee or sg, 1.12)
                toe = (knee or sg) * (1 if walking and knee else .85)
                tip = (ft[0] + .105 * toe, max(ft[1] - .012 - (.05 if feet_now[s][1] > .03 else 0), LIMB * .7))
                rows["leg" + s].append([hip, _lerp(hip, kn, .66), kn, _lerp(kn, ft, .34), ft, ft, tip])
            self.world["head"].append(to_world((hx, hz2)))
        self.head.location.z = self.neck
        put_vec(self.root, "location", fr, rows["root"])
        put_vec(self.sq, "scale", fr, rows["sq"])
        put_vec(self.upper, "location", fr, rows["up"])
        put_vec(self.upper, "rotation_euler", fr, rows["upr"])
        put_vec(self.head, "rotation_euler", fr, rows["headr"])
        put_vec(self.face, "location", fr, rows["face"])
        put_vec(self.face, "scale", fr, rows["facesx"])
        for o, k in self.shift:
            put(o, "location", 0, fr, [f[0] / .30 * k for f in rows["face"]])
        put(self.clothes[0], "location", 0, fr, [f[0] / .30 / R * .030 for f in rows["face"]])
        for s in "LR":
            put(self.hand[s], "location", 0, fr, [h[0] for h in rows["hand" + s]])
            put(self.hand[s], "location", 1, fr, [h[1] for h in rows["hand" + s]], "CONSTANT")
            put(self.hand[s], "location", 2, fr, [h[2] for h in rows["hand" + s]])
            put(self.limb["arm" + s], "location", 1, fr, rows["armY" + s], "CONSTANT")
        for k, o in self.limb.items():
            for j in range(len(rows[k][0])):
                for ax, comp in ((0, 0), (2, 1)):
                    put(o.data, f"splines[0].points[{j}].co", ax, fr, [r[j][comp] for r in rows[k]])
        self._bake_face(ts, fr)

    def _bake_face(self, ts, fr):
        keys, fps = sorted(self.face_keys, key=lambda k: k[0]), self.st.fps
        blink, t = [], self.rng.uniform(.8, 2.2)
        while self.blinks and t < ts[-1]:
            blink.append((t, t + 3 / fps))
            t += self.rng.uniform(1.6, 3.4)
        blink += [(t, t + 2 / fps) for t, f in keys if t > .05 and FACES[f][0] != "wide"]   # a new face arrives through a blink, a fright does not
        mouths = sorted(self.mouth_keys, key=lambda k: k[0])
        seen, brow = {}, {-1: [], 1: []}
        cur = None
        for i, t in enumerate(ts):
            name = [f for a, f in keys if a <= t + 1e-6][-1]
            eyes, mouth, dz, ang, lift, extra = FACES[name]
            if eyes not in ("wide", "squeeze", "happy", "closed", "dead", "dizzy") and any(a <= t + 1e-6 < b for a, b in blink):
                eyes = "closed"
            said = [m for a, m in mouths if a <= t + 1e-6]
            if said and said[-1]:
                mouth = said[-1]
            back = any(a <= t < b for a, b in self.backs)
            on = {("sign", k) for k in extra + self.always} | {("sign", k) for a, b, k in self.signs if a <= t < b}
            if not back:
                on |= {("eyes", eyes), ("mouth", mouth)}
            else:
                on = {o for o in on if o[1] in ("lines", "exclaim", "question")}
            for o in on:
                seen.setdefault(o, [0.] * len(ts))[i] = 1.
            seen.setdefault("back", [0.] * len(ts))[i] = float(back)
            goal = {s: (s * EX, .37 * R + min(dz + (lift if s > 0 else 0), .15) * R, math.radians(-ang * s)) for s in (-1, 1)}
            cur = goal if cur is None else {s: _lerp(cur[s], goal[s], .55) for s in goal}
            for s in (-1, 1):
                brow[s].append(cur[s])
        for s, o in self.brow.items():
            put(o, "location", 0, fr, [b[0] for b in brow[s]])
            put(o, "location", 2, fr, [b[1] for b in brow[s]])
            put(o, "rotation_euler", 1, fr, [b[2] for b in brow[s]])
        back = seen.pop("back")
        for o in (*self.brow.values(), *(c for c in self.mouth_at.children if "beard" in c.name)):
            self._show(o, fr, [1 - b for b in back])
        self._show(self.back_view, fr, back)
        self._show(self.clothes[0], fr, [1 - b for b in back])
        self._show(self.clothes[1], fr, back)
        self._show(self.shift[1][0], fr, [1 - b for b in back])
        for (group, kind), vis in seen.items():
            pop = vis[:]
            if group == "sign":                                                   # signs pop in: big, small, normal
                for i in range(1, len(vis)):
                    if vis[i] and not vis[i - 1]:
                        for j, k in enumerate((.88, 1.10, 1.10, .97) if kind in ("exclaim", "question") else (.6, 1.2, 1.2, .95)):
                            if i + j < len(vis) and vis[i + j]:
                                pop[i + j] = k
            self._show(self.part(group, kind), fr, pop)

    @staticmethod
    def _show(o, fr, vis):
        for ax in (0, 2):
            put(o, "scale", ax, fr, vis, "CONSTANT")
        put(o, "hide_render", 0, fr, [float(v == 0) for v in vis], "CONSTANT")


# ---------------------------------------------------------------------- props
class Prop:
    """Any 3D object that is carried, thrown, rolled or put down."""

    def __init__(self, stage, obj, at=(0, 0, 0)):
        self.st, self.obj, self.start, self.acts = stage, obj, tuple(map(float, at)), []

    def place(self, t, at, dur=0., how="smooth"):
        self.acts.append((t, "place", tuple(map(float, at)), dur, how))
        return self

    def hold(self, t, toon, hand="R", off=(.10, .03)):
        """Stick to a hand from t on. off = shift from the hand (right, up)."""
        self.acts.append((t, "hold", toon, hand, off))
        return self

    def toss(self, t, dur, to, height=.5, spin=1.):
        """Fly in a curve to a point, or to (toon, hand). Follow with hold() or place() at t + dur."""
        self.acts.append((t, "toss", to, dur, height, spin))
        return self

    def roll(self, t, dur, to, radius=.15, how="out"):
        self.acts.append((t, "roll", tuple(map(float, to)), dur, radius, how))
        return self

    def bake(self, ts, fr):
        acts, cur, rot, i, live, a, r0 = sorted(self.acts, key=lambda k: k[0]), self.start, 0., 0, None, self.start, 0.
        P, Q = [], []

        def held(toon, hand, off, n):
            p, th = toon.world[hand][n], toon.yaw[n]
            near = .11 * toon.size
            return (p[0] + off[0] * math.cos(th) + near * math.sin(th), p[1] + off[0] * math.sin(th) - near * math.cos(th), p[2] + off[1])
        for n, t in enumerate(ts):
            while i < len(acts) and acts[i][0] <= t + 1e-6:
                live, a, r0, i = acts[i], cur, rot, i + 1
            if live:
                kind = live[1]
                if kind == "hold":
                    cur = held(*live[2:], n)
                else:
                    k = min((t - live[0]) / live[3], 1) if live[3] else 1
                    if kind == "place":
                        cur = _lerp(a, live[2], ease(k, live[4]))
                    elif kind == "roll":
                        e = ease(k, live[5])
                        cur = _lerp(a, live[2], e)
                        rot = r0 + math.copysign(math.dist(a, live[2]) / live[4] * e, live[2][0] - a[0] or 1)
                    else:
                        end = live[2]
                        if isinstance(end[0], Toon):
                            end = held(end[0], end[1], (.10, .03), min(n, len(ts) - 1))
                        x = _lerp(a, tuple(map(float, end)), k)
                        cur = (x[0], x[1], x[2] + live[4] * 4 * k * (1 - k))
                        rot = r0 + TAU * live[5] * k
            P.append(cur)
            Q.append((0., rot, 0.))
        put_vec(self.obj, "location", fr, P)
        put_vec(self.obj, "rotation_euler", fr, Q)


# ------------------------------------------------------------------ the stage
class Stage:
    """A fresh scene of its own. Other scenes in the open file are never touched."""

    def __init__(self, name="toon", seconds=6., fps=30, size=(1080, 1920), ambient=.52, tint="#ffffff", samples=24):
        self.name, self.fps, (self.w, self.h), self.pre = name, fps, size, name + "."
        self.frames = round(seconds * fps)
        old = bpy.data.scenes.get(name)
        sc = bpy.data.scenes.new(name)
        if old and old.get("toon2d"):
            for o in list(old.collection.all_objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.scenes.remove(old)
            sc.name = name
        sc["toon2d"] = True
        self.scene, self.toons, self.props = sc, [], []
        sc.render.engine = "BLENDER_EEVEE" if "BLENDER_EEVEE" in [e.identifier for e in sc.render.bl_rna.properties["engine"].enum_items] else "BLENDER_EEVEE_NEXT"
        sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *size, 100
        sc.render.fps, sc.frame_start, sc.frame_end = fps, 1, self.frames
        sc.view_settings.view_transform = "Standard"         # other view transforms wash the flat colours out
        sc.eevee.taa_render_samples = samples
        sc.render.image_settings.file_format = "PNG"
        self._materials(ambient, tint)
        self.cam = Cam(self)
        if bpy.context.window:
            bpy.context.window.scene = sc

    def link(self, o, parent=None):
        self.scene.collection.objects.link(o)
        o.parent = parent
        return o

    def empty(self, name, parent=None):
        o = bpy.data.objects.new(self.pre + name, None)
        o.empty_display_size = .05
        return self.link(o, parent)

    def _materials(self, ambient, tint):
        """Drawn colours stay readable in the dark and never burn out: colour x (ambient + capped light)."""
        m = self.toon_mat = bpy.data.materials.new(self.pre + "drawn")
        m.use_nodes = True
        nt = m.node_tree
        nt.nodes.clear()
        N, L = nt.nodes.new, nt.links.new
        col, dif, s2r, cap, add, mul, em, out = (N(x) for x in (
            "ShaderNodeVertexColor", "ShaderNodeBsdfDiffuse", "ShaderNodeShaderToRGB", "ShaderNodeVectorMath", "ShaderNodeVectorMath",
            "ShaderNodeVectorMath", "ShaderNodeEmission", "ShaderNodeOutputMaterial"))
        col.layer_name = "Col"
        dif.inputs[0].default_value = (1, 1, 1, 1)
        cap.operation, add.operation, mul.operation = "MINIMUM", "MULTIPLY_ADD", "MULTIPLY"
        gain = N("ShaderNodeVectorMath")
        gain.operation, gain.inputs[1].default_value = "MULTIPLY", (1.7,) * 3
        cap.inputs[1].default_value = (1, 1, 1)
        add.inputs[1].default_value = (1.04 - ambient,) * 3
        add.inputs[2].default_value = [ambient * c for c in lin(tint)[:3]]
        L(dif.outputs[0], s2r.inputs[0]); L(s2r.outputs[0], gain.inputs[0]); L(gain.outputs[0], cap.inputs[0]); L(cap.outputs[0], add.inputs[0])
        L(col.outputs[0], mul.inputs[0]); L(add.outputs[0], mul.inputs[1]); L(mul.outputs[0], em.inputs[0]); L(em.outputs[0], out.inputs[0])
        self.ink_mat = self.glow_mat("ink", INK, 1.)

    def glow_mat(self, name, color, strength=1.):
        """Flat colour that ignores light: ink, flames, moon, lamps, magic."""
        m = bpy.data.materials.new(self.pre + name)
        m.use_nodes = True
        m.diffuse_color = lin(color)
        nt = m.node_tree
        nt.nodes.clear()
        e, o = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeOutputMaterial")
        e.inputs[0].default_value, e.inputs[1].default_value = lin(color), strength
        nt.links.new(e.outputs[0], o.inputs[0])
        return m

    def toon(self, name, **kw):
        t = Toon(self, name, **kw)
        self.toons.append(t)
        return t

    def prop(self, obj, at=None):
        p = Prop(self, obj, at if at is not None else tuple(obj.location))
        self.props.append(p)
        return p

    def bake(self):
        """Turn the acting into ordinary keyframes. Call once, after everything is described."""
        ts, fr = [i / self.fps for i in range(self.frames)], list(range(1, self.frames + 1))
        self.cam.bake(ts, fr)
        for t in self.toons:
            t.bake(ts, fr)
        for p in self.props:
            p.bake(ts, fr)
        self.scene.frame_set(1)
        self.check()
        return self

    def check(self):
        """Prints notes about people who touch or whose head is cut by the picture or covered by the captions. Entrances are normal."""
        found, half = {}, 18 / self.cam.LENS
        kx, ky = (half * self.w / self.h, half) if self.w <= self.h else (half, half * self.h / self.w)
        for i in range(0, self.frames, 3):
            p, seen = Vector(self.cam.P[i]), []
            f = (Vector(self.cam.L[i]) - p).normalized()
            rt = f.cross(Vector((0, 0, 1))).normalized()
            up = rt.cross(f)
            for a, t in enumerate(self.toons):
                v, rad = Vector(t.world["head"][i]) - p, 1.1 * (R + LINE) * t.hs * t.size
                d = v.dot(f)
                if d <= .1:
                    continue
                x, z, q = v.dot(rt) / d / kx, v.dot(up) / d / ky, rad / d
                if abs(x) < 1 and abs(z) < 1.2:
                    if abs(x) + q / kx * .85 > 1:
                        seen.append(f"{t.name}: head cut by the side of the picture")
                    if z + q / ky * .85 > 1:
                        seen.append(f"{t.name}: head cut by the top of the picture")
                    if abs(z + .41) < q / ky * .8 + .04 and abs(x) < .6 + q / kx:
                        seen.append(f"{t.name}: face where the captions go")
                    for u in self.toons[a + 1:]:
                        w = Vector(u.world["head"][i]) - Vector(t.world["head"][i])
                        if abs(w.dot(rt)) < .9 * (t.size + u.size) / 2 and abs(w.dot(f)) < .24 and abs(w.z) < .9:
                            seen.append(f"{t.name} and {u.name}: heads run into each other, move one of them 0.3 back (y)")
            for m in seen:
                found.setdefault(m, []).append(i / self.fps)
        for m, t in found.items():
            if len(t) > 2:
                print(f"[toon2d] {m}, about {len(t) * 3 / self.fps:.1f} s between {t[0]:.1f} and {t[-1]:.1f}")

    def save(self, path):
        import os
        if bpy.app.background:                              # a file of its own: drop the start-up scene
            for s in [s for s in bpy.data.scenes if s != self.scene and not s.get("toon2d")]:
                for o in list(s.collection.all_objects):
                    bpy.data.objects.remove(o, do_unlink=True)
                bpy.data.scenes.remove(s)
        os.makedirs(os.path.dirname(os.path.abspath(path)), exist_ok=True)
        bpy.ops.wm.save_as_mainfile(filepath=os.path.abspath(path), copy=not bpy.app.background)

    def stills(self, folder, times, percent=35):
        """Quick pictures at the given seconds, for checking."""
        import os
        r = self.scene.render
        keep = r.resolution_percentage, r.filepath
        r.resolution_percentage = percent
        os.makedirs(folder, exist_ok=True)
        out = []
        for t in times:
            self.scene.frame_set(min(max(1 + round(t * self.fps), 1), self.frames))
            r.filepath = os.path.join(os.path.abspath(folder), f"t{t:06.2f}.png")
            bpy.ops.render.render(write_still=True, scene=self.scene.name)
            out.append(r.filepath)
        r.resolution_percentage, r.filepath = keep
        return out
