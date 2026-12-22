"""toon_sets: simple 3D surroundings for toon2d characters. The set is real 3D with rough, shaded materials; only the people are flat.

Every function takes the Stage first. Ready places: camp_night, field_day, room. Everything else is a building block.
"""
import math
import random

import bpy
from mathutils import Vector, noise

from toon2d import INK, TAU, Drawing, ellipse, lin, mix, smooth


# ----------------------------------------------------------------- materials
def rough(st, name, c1, c2=None, scale=5., bump=.35, stretch=(1, 1, 1), rough_=.9, metal=0.):
    """Two-tone painted surface. stretch (1, 1, 6) makes wood grain along x."""
    key = st.pre + name
    m = bpy.data.materials.get(key)
    if m and m.users:
        return m
    m = bpy.data.materials.new(key)
    m.use_nodes = True
    m.diffuse_color = lin(c1)
    nt = m.node_tree
    p = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    p.inputs["Roughness"].default_value, p.inputs["Metallic"].default_value = rough_, metal
    N, L = nt.nodes.new, nt.links.new
    tc, mp, nz, rp, bp = (N(x) for x in ("ShaderNodeTexCoord", "ShaderNodeMapping", "ShaderNodeTexNoise", "ShaderNodeValToRGB", "ShaderNodeBump"))
    mp.inputs["Scale"].default_value = stretch
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = scale, 5
    e = rp.color_ramp.elements
    e[0].position, e[1].position, e[0].color, e[1].color = .35, .68, lin(c1), lin(c2 or mix(c1, "#ffffff", .16))
    bp.inputs["Strength"].default_value, bp.inputs["Distance"].default_value = bump, .04
    L(tc.outputs["Object"], mp.inputs[0]); L(mp.outputs[0], nz.inputs["Vector"]); L(nz.outputs[0], rp.inputs[0])
    L(rp.outputs[0], p.inputs["Base Color"]); L(nz.outputs[0], bp.inputs["Height"]); L(bp.outputs[0], p.inputs["Normal"])
    return m


# ------------------------------------------------------------- basic 3D shapes
def solid(st, name, verts, faces, mat, at=(0, 0, 0), rot=(0, 0, 0), parent=None, round_=False):
    me = bpy.data.meshes.new(st.pre + name)
    me.from_pydata(verts, [], faces)
    me.materials.append(mat)
    if round_:
        me.polygons.foreach_set("use_smooth", [True] * len(me.polygons))
    o = st.link(bpy.data.objects.new(st.pre + name, me), parent)
    o.location, o.rotation_euler = at, rot
    return o


def lathe(profile, n=24):
    """Turned shape from (radius, height) points: pots, bombs, stools, barrels, hats."""
    v = [(r * math.cos(TAU * i / n), r * math.sin(TAU * i / n), z) for r, z in profile for i in range(n)]
    f = [(j * n + i, j * n + (i + 1) % n, (j + 1) * n + (i + 1) % n, (j + 1) * n + i) for j in range(len(profile) - 1) for i in range(n)]
    return v, f + [tuple(range(n))[::-1], tuple((len(profile) - 1) * n + i for i in range(n))]


def turned(st, name, profile, mat, at=(0, 0, 0), n=24, round_=True, parent=None):
    return solid(st, name, *lathe(profile, n), mat, at, round_=round_, parent=parent)


def box(st, name, size, at, mat, rz=0., bevel=.012, parent=None):
    """at = middle of the underside, so a box stands where you put it."""
    x, y, z = size[0] / 2, size[1] / 2, size[2]
    v = [(sx * x, sy * y, k * z) for k in (0, 1) for sx, sy in ((-1, -1), (1, -1), (1, 1), (-1, 1))]
    f = [(3, 2, 1, 0), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    o = solid(st, name, v, f, mat, at, (0, 0, rz), parent)
    if bevel:
        b = o.modifiers.new("soft edges", "BEVEL")
        b.width, b.segments = bevel, 2
    return o


def rod(st, name, a, b, r, mat, n=12):
    a, b = Vector(a), Vector(b)
    o = solid(st, name, *lathe([(r, 0), (r, (b - a).length)], n), mat, a, round_=False)
    o.rotation_euler = (b - a).to_track_quat("Z", "Y").to_euler()
    return o


def ball(st, name, r, mat, at=(0, 0, 0)):
    prof = [(max(r * math.sin(math.pi * i / 14), .001), -r * math.cos(math.pi * i / 14)) for i in range(15)]
    return turned(st, name, prof, mat, at, 28)


def text3d(st, name, body, at, size, mat, parent=None):
    cu = bpy.data.curves.new(st.pre + name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.offset = body, size, "CENTER", "CENTER", size * .03
    cu.materials.append(mat)
    o = st.link(bpy.data.objects.new(st.pre + name, cu), parent)
    o.location, o.rotation_euler = at, (math.pi / 2, 0, 0)
    return o


# --------------------------------------------------------------------- lights
def lamp(st, name, at, power, color="#ffb066", soft=.2):
    d = bpy.data.lights.new(st.pre + name, "POINT")
    d.energy, d.color, d.shadow_soft_size = power, lin(color)[:3], soft
    o = st.link(bpy.data.objects.new(st.pre + name, d))
    o.location = at
    return o


def sun(st, power=.8, color="#a8c0ff", direction=(-.45, .55, -1), soft=.05):
    d = bpy.data.lights.new(st.pre + "sun", "SUN")
    d.energy, d.color, d.angle = power, lin(color)[:3], soft
    o = st.link(bpy.data.objects.new(st.pre + "sun", d))
    o.rotation_euler = Vector(direction).to_track_quat("-Z", "Y").to_euler()
    return o


def fill_light(st, power=.5, color="#c9d2ff"):
    """Shadowless light from the camera side. Black arms and legs only read when the ground behind them is not black too."""
    d = bpy.data.lights.new(st.pre + "fill", "SUN")
    d.energy, d.color, d.use_shadow = power, lin(color)[:3], False
    o = st.link(bpy.data.objects.new(st.pre + "fill", d))
    o.rotation_euler = Vector((.1, .7, -.75)).to_track_quat("-Z", "Y").to_euler()
    return o


def flicker(st, light, amount=.22):
    """Fire light that dances."""
    base = light.data.energy
    for f in range(0, st.frames + 3, 3):
        light.data.energy = base * (1 + amount * 2 * noise.noise((f * .21, 1.7, 0)))
        light.data.keyframe_insert("energy", frame=f)


# ------------------------------------------------------------------------ sky
SKIES = {   # horizon, middle, top, clouds, brightness
    "night": ("#4d6796", "#2a3a6b", "#10173a", "#7f90bd", .8),
    "dusk": ("#f2a167", "#a5608a", "#2f2a63", "#f0b79a", .9),
    "day": ("#cfe9f7", "#7fc0ea", "#3c86cf", "#ffffff", 1.),
    "storm": ("#7b8894", "#4b5766", "#262e3b", "#9aa5b0", .8),
}


def sky(st, kind="night"):
    lo, mid, hi, cloud, power = SKIES[kind]
    w = bpy.data.worlds.new(st.pre + "sky")
    w.use_nodes = True
    st.scene.world = w
    nt = w.node_tree
    nt.nodes.clear()
    N, L = nt.nodes.new, nt.links.new
    tc, sep, ramp, mp, nz, cr, mx, bg, out = (N(x) for x in (
        "ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB", "ShaderNodeMapping", "ShaderNodeTexNoise",
        "ShaderNodeValToRGB", "ShaderNodeMixRGB", "ShaderNodeBackground", "ShaderNodeOutputWorld"))
    e = ramp.color_ramp.elements
    e[0].position, e[0].color, e[1].position, e[1].color = 0, lin(lo), .75, lin(hi)
    e.new(.22).color = lin(mid)
    mp.inputs["Scale"].default_value = (1.6, 1.6, 6.5)
    nz.inputs["Scale"].default_value, nz.inputs["Detail"].default_value = 1.7, 6
    cr.color_ramp.elements[0].position, cr.color_ramp.elements[1].position = .50, .78
    cr.color_ramp.elements[1].color = (.7, .7, .7, 1)
    L(tc.outputs["Generated"], sep.inputs[0]); L(sep.outputs["Z"], ramp.inputs[0]); L(tc.outputs["Generated"], mp.inputs[0])
    L(mp.outputs[0], nz.inputs["Vector"]); L(nz.outputs[0], cr.inputs[0]); L(cr.outputs[0], mx.inputs[0]); L(ramp.outputs[0], mx.inputs[1])
    mx.inputs[2].default_value = lin(cloud)
    L(mx.outputs[0], bg.inputs[0]); L(bg.outputs[0], out.inputs[0])
    bg.inputs[1].default_value = power


def moon(st, x=7., z=19., r=2.6, y=62.):
    o = st.link(bpy.data.objects.new(st.pre + "moon", bpy.data.meshes.new(st.pre + "moon")))
    o.data.from_pydata([(a, 0, b) for a, b in ellipse(0, 0, r, n=64)], [], [range(64)])
    o.data.materials.append(st.glow_mat("moon", "#fffbe8", 1.15))
    o.location, o.visible_shadow = (x, y, z), False
    return o


def haze(st, y, h, alpha, color):
    """Soft wall of mist. Two or three of them, one behind the other, give the depth."""
    m = bpy.data.materials.new(st.pre + "haze")
    m.use_nodes = True
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    nt.nodes.clear()
    n, k = nt.nodes.new, nt.links.new
    tc, sp, mr, e, tr, mx, out = (n(x) for x in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeMapRange", "ShaderNodeEmission",
                                                "ShaderNodeBsdfTransparent", "ShaderNodeMixShader", "ShaderNodeOutputMaterial"))
    mr.interpolation_type = "SMOOTHSTEP"
    for a, v in (("From Min", 0), ("From Max", h), ("To Min", alpha), ("To Max", 0)):
        mr.inputs[a].default_value = v
    e.inputs[0].default_value = lin(color)
    k(tc.outputs["Object"], sp.inputs[0]); k(sp.outputs["Z"], mr.inputs["Value"]); k(mr.outputs[0], mx.inputs[0])
    k(tr.outputs[0], mx.inputs[1]); k(e.outputs[0], mx.inputs[2]); k(mx.outputs[0], out.inputs[0])
    o = solid(st, "haze", [(-90, 0, -1), (90, 0, -1), (90, 0, h), (-90, 0, h)], [(0, 1, 2, 3)], m, (0, y, 0))
    o.visible_shadow = False
    return o


# ----------------------------------------------------------------- landscape
def ground_z(x, y, flat=3.5):
    """Height of the ground: level near the middle, where the people stand."""
    k = min(max((math.hypot(x, y) - flat) / 8, 0), 1)
    return k * (noise.noise((x * .16, y * .16, 1.3)) * .7 + noise.noise((x * .5, y * .5, 4)) * .12) - .05 * k


def ground(st, c1="#604b3c", c2="#8e6f51", size=46, n=96):
    ax = [math.copysign(abs(u) ** 1.7, u) * size for u in (2 * i / n - 1 for i in range(n + 1))]
    v = [(x, y + 6, ground_z(x, y + 6)) for y in ax for x in ax]
    f = [(j * (n + 1) + i, j * (n + 1) + i + 1, (j + 1) * (n + 1) + i + 1, (j + 1) * (n + 1) + i) for j in range(n) for i in range(n)]
    return solid(st, "ground", v, f, rough(st, "ground", c1, c2, .7, .5), round_=True)


def grass(st, c1="#33452f", c2="#6d7442", tufts=3000, clear=1.9, seed=7):
    """Tufts everywhere except a clear stage in the middle and towards the camera."""
    rng, v, f = random.Random(seed), [], []
    for _ in range(tufts):
        a, d = rng.uniform(0, TAU), 2.7 + 17 * rng.random() ** 1.5
        x, y = d * math.cos(a), d * math.sin(a) + 1.2
        if y < -7 or (abs(x) < clear and y < .8) or noise.noise((x * .45, y * .45, 9)) < -.12:
            continue
        z = ground_z(x, y)
        for _b in range(6):
            g, h, le = rng.uniform(0, TAU), rng.uniform(.14, .42), rng.uniform(.03, .2)
            bx, by, cx, cy, i = x + rng.uniform(-.1, .1), y + rng.uniform(-.1, .1), math.cos(g), math.sin(g), len(v)
            v += [(bx - cy * .012, by + cx * .012, z - .02), (bx + cy * .012, by - cx * .012, z - .02),
                  (bx + cx * le * .4 + cy * .008, by + cy * le * .4 - cx * .008, z + h * .6), (bx + cx * le, by + cy * le, z + h)]
            f += [(i, i + 1, i + 2), (i, i + 2, i + 3)]
    return solid(st, "grass", v, f, rough(st, "grass", c1, c2, .5, 0))


def hills(st, c1="#17273a", c2="#22384c"):
    for x, y, rx, h in ((-24, 44, 20, 9), (4, 52, 24, 8), (30, 46, 18, 11), (-6, 36, 11, 4), (17, 34, 10, 4.5)):
        prof = [(math.cos(a), math.sin(a)) for a in (math.pi / 2 * k / 10 for k in range(10))] + [(.01, 1)]
        turned(st, "hill", prof, rough(st, "hill", c1, c2, .6, .1), (x, y, -.8), 40).scale = (rx, rx * .6, h)


def trees(st, kind="pine", c1="#13302f", c2="#245045", count=46, near=7., seed=3):
    rng, meshes = random.Random(seed), []
    leaf, bark = rough(st, "leaves", c1, c2, 4, .4), rough(st, "bark", "#2c1b14", "#4a2d1e", 6, .5)
    for k in range(3):
        if kind == "pine":
            prof, z = [(.09, 0), (.09, .5)], .5
            for t in range(4):
                r = .95 - t * .2
                prof += [(r, z), (r * .35, z + .62 + .05 * k)]
                z += .55
            v, f = lathe(prof + [(.01, z + .55)], 9)
            v, mats, idx = [(x * (1 + .16 * noise.noise((x * 3, y * 3, z * 4 + k * 7))), y, z) for x, y, z in v], [leaf], None
        else:
            v, f = lathe([(.10, 0), (.07, 1.1)], 8)
            idx, mats = [1] * len(f), [leaf, bark]
            for cx, cy, cz, r in ((0, 0, 1.65, .72), (.45, .1, 1.35, .48), (-.45, 0, 1.40, .50), (.1, -.3, 1.95, .45)):
                bv, bf = lathe([(max(r * math.sin(math.pi * i / 8), .01), -r * math.cos(math.pi * i / 8)) for i in range(9)], 12)
                b = len(v)
                v += [(cx + x * (1 + .18 * noise.noise((x * 4, y * 4, z * 4 + k))), cy + y, cz + z * .85) for x, y, z in bv]
                f += [tuple(b + i for i in q) for q in bf]
                idx += [0] * len(bf)
        me = bpy.data.meshes.new(st.pre + "tree")
        me.from_pydata(v, [], f)
        for m in mats:
            me.materials.append(m)
        if idx:
            me.polygons.foreach_set("material_index", idx)
        meshes.append(me)
    for i in range(count):
        y = rng.uniform(near, near + 23)
        x = rng.choice((-1, 1)) * rng.uniform(2.2 + y * .10, 8 + y * .55)
        o, s = st.link(bpy.data.objects.new(st.pre + "tree", meshes[i % 3])), rng.uniform(1., 1.9)
        o.location, o.rotation_euler, o.scale = (x, y, ground_z(x, y) - .05), (0, 0, rng.uniform(0, TAU)), (s, s, s * rng.uniform(.95, 1.3))


# ---------------------------------------------------------------------- props
def wood(st, dark_=False):
    return rough(st, "wood_dark", "#2c1b14", "#4a2d1e", 6, .5, (1, 1, 5)) if dark_ else rough(st, "wood", "#6b4024", "#9b683c", 5, .4, (1, 1, 6))


def table(st, at, size=(1.1, .6, .55), mat=None):
    m, (w, d, h) = mat or wood(st), size
    box(st, "table_top", (w, d, .06), (at[0], at[1], at[2] + h - .06), m)
    for sx in (-1, 1):
        for sy in (-1, 1):
            box(st, "table_leg", (.07, .07, h - .06), (at[0] + sx * (w / 2 - .08), at[1] + sy * (d / 2 - .08), at[2]), wood(st, True))


def stool(st, at, h=.46):
    turned(st, "stool", [(.21, h - .06), (.22, h - .05), (.22, h), (.01, h)], wood(st), at, 20, False)
    for a in range(3):
        c, s = math.cos(a * TAU / 3 + .5), math.sin(a * TAU / 3 + .5)
        rod(st, "stool_leg", (at[0] + c * .19, at[1] + s * .19, at[2]), (at[0] + c * .11, at[1] + s * .11, at[2] + h - .05), .022, wood(st, True))


def crate(st, at, s=.5, rz=.3):
    root = st.empty("crate")
    root.location, root.rotation_euler.z = at, rz
    box(st, "crate_box", (s, s, s), (0, 0, 0), wood(st), parent=root)
    for z in (0, s - .07):
        box(st, "crate_band", (s + .04, s + .04, .07), (0, 0, z), wood(st, True), parent=root)
    return root


def barrel(st, at, r=.28, h=.72):
    turned(st, "barrel", [(r * .82, 0), (r, h * .35), (r, h * .65), (r * .82, h), (r * .76, h), (r * .76, h - .03)], wood(st), at, 20)
    for z in (.16, .84):
        k = r * (.82 + .18 * math.sin(math.pi * z)) + .012
        turned(st, "hoop", [(k, h * z - .025), (k + .01, h * z), (k, h * z + .025)], rough(st, "iron", "#2b2c33", "#4a4c57", 5, .2, rough_=.45, metal=.8), at, 24)


def pot(st, at, r=.2, color="#8a4a2c"):
    return turned(st, "pot", [(r * .5, 0), (r * .95, r * .7), (r, r * 1.2), (r * .55, r * 1.9), (r * .62, r * 2.1), (r * .5, r * 2.1), (r * .42, r * 1.8)],
                  rough(st, "clay" + color, color, None, 3, .2, rough_=.35), at)


def lantern(st, at, power=30, pole=True):
    x, y, z = at
    if pole:
        rod(st, "lantern_pole", (x + .45, y + .1, 0), (x + .45, y + .1, z + .55), .035, wood(st, True))
        rod(st, "lantern_arm", (x + .47, y + .1, z + .48), (x - .05, y, z + .54), .022, wood(st, True))
    rod(st, "lantern_cord", (x, y, z + .38), (x, y, z + .53), .007, st.ink_mat)
    turned(st, "lantern", [(.05, 0), (.14, .04), (.17, .2), (.14, .34), (.05, .40)], st.glow_mat("lantern", "#ffc460", 1.25), at, 16).visible_shadow = False
    return lamp(st, "lantern_light", (x, y - .25, z + .15), power, "#ffb45e", .15)


def tent(st, at, rz=0., s=1., mat=None, lit=False):
    m = mat or rough(st, "canvas", "#a79a86", "#c7b99f", 3, .2)
    r, a, h, d = st.empty("tent"), 1.25, 1.85, 2.6
    r.location, r.rotation_euler.z, r.scale = at, rz, (s, s, s)
    solid(st, "tent_cloth", [(-a, 0, 0), (0, 0, h), (a, 0, 0), (-a, d, 0), (0, d, h), (a, d, 0)], [(0, 1, 4, 3), (1, 2, 5, 4), (3, 4, 5)], m, parent=r)
    solid(st, "tent_flap", [(-a, 0, 0), (0, 0, h), (-.42, -.06, 0), (a, 0, 0), (.42, -.06, 0)], [(0, 2, 1), (3, 1, 4)], m, parent=r)
    solid(st, "tent_in", [(-a * .9, .5, 0), (a * .9, .5, 0), (0, .5, h * .93)], [(0, 1, 2)], st.glow_mat("tent_lit" if lit else "tent_dark", "#ff9d3c" if lit else "#141a2c", .9), parent=r)
    return r


def signpost(st, at, lines, rz=.1, w=1.05):
    r = st.empty("sign")
    r.location, r.rotation_euler.z = at, rz
    h = .16 + .17 * len(lines)
    box(st, "sign_pole", (.07, .05, 1.75), (0, .05, 0), wood(st, True), parent=r)
    box(st, "sign_board", (w, .05, h), (0, 0, 1.62 - h / 2), wood(st), parent=r)
    m = st.glow_mat("sign_ink", "#f6ead0", .8)
    for i, t in enumerate(lines):
        text3d(st, "sign_text", t, (0, -.032, 1.62 + h / 2 - .16 - .17 * i), .15, m, r)
    return r


def campfire(st, at=(0, 0, 0), size=1., power=125, face=None):
    """Drawn flames on real stones and logs. Returns the light."""
    X, Y, Z = at
    stone = rough(st, "stone", "#4d4a55", "#7b7480", 4, .5)
    for i in range(11):
        a = TAU * i / 11
        v, f = lathe([(.05, -.12), (.13, -.06), (.155, .03), (.10, .11), (.03, .135)], 9)
        v = [(x * (1 + .5 * noise.noise((x * 9, y * 9, i))) * size, y * (1 + .4 * noise.noise((y * 8, z * 9, i + 5))) * size, z * size) for x, y, z in v]
        solid(st, "stone", v, f, stone, (X + .60 * size * math.cos(a), Y + .52 * size * math.sin(a), Z + .06 * size), (0, 0, a * 3), round_=True)
    for a in (.35, 1.9, 2.85, 4.2, 5.4):
        c, s = math.cos(a) * size, math.sin(a) * size
        rod(st, "log", (X + .50 * c, Y + .44 * s, Z + .05), (X - .06 * c, Y - .05 * s, Z + .30 * size), .058 * size, wood(st, True))
    root = st.empty("fire")
    root.location, root.scale = (X, Y, Z + .10 * size), (size,) * 3
    c = root.constraints.new("LOCKED_TRACK")
    c.target, c.track_axis, c.lock_axis = st.cam.obj, "TRACK_NEGATIVE_Y", "LOCK_Z"
    KEYS, STEP = 6, 4

    def flame(W, H, k, seed):
        ph, n, top = TAU * k / KEYS, 64, []
        for i in range(n + 1):
            u, h = -1 + 2 * i / n, 0
            for j, (cx, amp, wd) in enumerate(((-.62, .60, .42), (-.20, .86, .40), (.16, 1., .46), (.60, .66, .42))):
                q = max(0, 1 - abs(u - cx - .07 * math.sin(ph + j * 1.9 + seed)) / wd)
                h = max(h, amp * (1 + .15 * math.sin(ph + j * 2.3 + seed * 2)) * (q * q * (3 - 2 * q)) ** .8)
            h = max(h, .30 * math.sqrt(max(0, 1 - u * u)))
            top.append((W * u * (1 - .22 * h) + W * .20 * h * math.sin(h * 3.2 + ph + seed), H * h))
        return top + [(W * math.cos(a), -.16 * H * math.sin(a)) for a in (math.pi * i / 16 for i in range(1, 16))]

    for li, (W, H, y, col, s) in enumerate(((.50, 1.42, 0, "#ff5a14", 1), (.41, 1.12, -.02, "#ff9a1f", 1.05), (.33, .84, -.04, "#ffd24a", 1.1), (.20, .40, -.05, "#fff3b8", 1.15))):
        shapes = [flame(W, H, k, li * 1.7) for k in range(KEYS)]
        o = solid(st, f"flame{li}", [(x, 0, z) for x, z in shapes[0]], [range(len(shapes[0]))], st.glow_mat(f"flame{li}", col, s), (0, y, .10), parent=root)
        o.visible_shadow = False
        o.shape_key_add(name="Basis")
        for k in range(1, KEYS):
            sk = o.shape_key_add(name=f"lick{k}")
            for vert, (x, z) in zip(sk.data, shapes[k]):
                vert.co = (x, 0, z)
            for step in range(st.frames // STEP + 3):
                sk.value = 1. if step % KEYS == k else 0.
                sk.keyframe_insert("value", frame=1 + step * STEP)
    sparks(st, (X, Y, Z + .4 * size), rise=2.6 * size)
    li = lamp(st, "firelight", (X - .05, Y - .75 * size, Z + .85 * size), power * size, "#ff9a4a", .22)
    flicker(st, li)
    return li


def sparks(st, at, count=22, rise=2.6, spread=.28, t0=None, t1=None, colors=("#ffb13d", "#ff7a22"), seed=5):
    """Glowing specks that float up, for fires, magic, or a fuse."""
    rng, mats = random.Random(seed), [st.glow_mat(f"spark{i}", c, 1.6) for i, c in enumerate(colors)]
    a, b = 0 if t0 is None else round(t0 * st.fps), st.frames if t1 is None else round(t1 * st.fps)
    for i in range(count):
        r = rng.uniform(.009, .019)
        o = solid(st, "spark", [(0, 0, -r * 1.6), (r, 0, 0), (0, 0, r * 1.6), (-r, 0, 0)], [(0, 1, 2, 3)], mats[i % len(mats)])
        o.visible_shadow, o.scale = False, (0, 0, 0)
        o.keyframe_insert("scale", frame=a - 80)
        f0 = a + rng.randint(-60 if t0 is None else 0, 30)
        while f0 < b:
            life, x, y, ph = rng.randint(38, 76), rng.uniform(-spread, spread), rng.uniform(-spread, spread) * .8, rng.uniform(0, TAU)
            for q, s in enumerate((0, 1, 1, .8, .5, 0)):
                u = q / 5
                o.location, o.scale = (at[0] + x + .22 * u * math.sin(ph + u * 6), at[1] + y, at[2] + rise * u), (s, s, s)
                o.keyframe_insert("location", frame=f0 + round(life * u))
                o.keyframe_insert("scale", frame=f0 + round(life * u))
            f0 += life + 2


def poof(st, t, at, size=.5, color="#efe6da"):
    """Cartoon dust cloud: landing, vanishing, a door slam."""
    d, root = Drawing(), st.empty("poof")
    puffs = [(.52 * math.cos(math.radians(g)), .30 * math.sin(math.radians(g)) + .34, q) for g, q in ((195, .24), (150, .27), (90, .33), (32, .28), (345, .24))] + [(0, .28, .30)]
    for grow_, col in ((.04, INK), (0, color)):
        for x, z, q in puffs:
            d.fill(ellipse(x, z, q + grow_, n=30), col)
    for x, z, q in puffs[:5]:
        d.stroke(ellipse(x, z, q * .62, n=10, a0=60, a1=170), .012, mix(color, INK, .35), taper=.6)
    root.location = at
    c = root.constraints.new("LOCKED_TRACK")
    c.target, c.track_axis, c.lock_axis = st.cam.obj, "TRACK_NEGATIVE_Y", "LOCK_Z"
    o = d.build(st, "poof_cloud", root, -.25)
    for f, s in ((-1, 0), (0, .45), (3, 1.), (7, 1.12), (11, .7), (14, 0)):
        o.scale = (s * size,) * 3
        o.keyframe_insert("scale", frame=1 + round(t * st.fps) + f)
    return o


def bomb(st, r=.15):
    """Round black iron bomb, the classic cartoon object."""
    o = ball(st, "bomb", r, rough(st, "bomb_iron", "#1c1c24", "#3a3a46", 6, .15, rough_=.3, metal=.4))
    turned(st, "bomb_neck", [(r * .32, 0), (r * .32, r * .22), (r * .2, r * .22)], rough(st, "bomb_neck", "#6b4a2a", None, 5, .1, rough_=.4, metal=.6), (0, 0, r * .93), 16, parent=o)
    return o


# --------------------------------------------------------------- ready places
def camp_night(st, fire=(1.6, 1.2, 0)):
    """Dark blue night against one warm fire: the strongest look of this style."""
    sky(st, "night"); moon(st); ground(st); grass(st); hills(st); trees(st)
    haze(st, 10, 3.2, .30, "#3f5688"); haze(st, 19, 5.5, .45, "#4a639a"); haze(st, 32, 8., .55, "#4d6796")
    sun(st, .75, "#8fb0ff"); fill_light(st, .55, "#b9c4ff")
    tent(st, (-3.0, 4.6, ground_z(-3, 4.6)), .35, 1.15, lit=True)
    tent(st, (3.5, 6.4, ground_z(3.5, 6.4)), -.45, 1.2, rough(st, "canvas_blue", "#4d6377", "#6c8397", 3, .2))
    lantern(st, (2.0, 1.9, 2.05))
    crate(st, (2.05, 1.0, 0)); barrel(st, (-2.2, 1.6, 0))
    if fire:
        campfire(st, fire)
        lamp(st, "fire_on_faces", (fire[0] - .3, min(fire[1], 0) - 1.7, 1.3), 38, "#ffb478", .4)      # the fire, as it falls on the front of people


def field_day(st):
    """Bright open field: blue sky, green ground, round trees."""
    sky(st, "day")
    ground(st, "#6fa24a", "#93bf5a"); grass(st, "#5d9440", "#a4cb62"); hills(st, "#5c9a63", "#7fb878")
    trees(st, "round", "#3d7d3c", "#66a84b", 34)
    haze(st, 24, 7., .40, "#cfe9f7"); haze(st, 36, 10., .5, "#cfe9f7")
    sun(st, 2.6, "#fff0d2", (.5, .6, -1), .03)


def room(st, w=6., d=5., h=3.4, wall="#b98d6a", floor="#7a4a2c", rug="#a92a30", window=True, power=330, night=True):
    """Warm room, open towards the camera. People stand around (0, 0); the back wall is at y = d - 1.5."""
    sky(st, "night" if night else "day")
    back, W, F = d - 1.5, rough(st, "wall", wall, mix(wall, "#fff2dc", .14), 2, .1), rough(st, "floor", floor, mix(floor, "#ffcf9a", .22), 3, .3, (1, 1, 1))
    front = -9.
    solid(st, "floor", [(-w / 2, front, 0), (w / 2, front, 0), (w / 2, back, 0), (-w / 2, back, 0)], [(0, 1, 2, 3)], F)
    line = st.glow_mat("board_line", mix(floor, INK, .75), 1.)
    for i in range(1, int(w / .5)):
        x = -w / 2 + i * .5
        solid(st, "board", [(x - .008, front, .003), (x + .008, front, .003), (x + .008, back, .003), (x - .008, back, .003)], [(0, 1, 2, 3)], line).visible_shadow = False
    solid(st, "ceiling", [(-w / 2, front, h), (w / 2, front, h), (w / 2, back, h), (-w / 2, back, h)], [(3, 2, 1, 0)], W)
    for s in (-1, 1):
        solid(st, "side_wall", [(s * w / 2, front, 0), (s * w / 2, back, 0), (s * w / 2, back, h), (s * w / 2, front, h)], [(0, 1, 2, 3)], W)
        box(st, "skirting", (.05, back - front, .16), (s * (w / 2 - .025), (back + front) / 2, 0), wood(st, True))
    if window:
        x0, x1, z0, z1 = .5, 1.9, 1.15, 2.35
        for a, b, c, e in ((-w / 2, x0, 0, h), (x1, w / 2, 0, h), (x0, x1, 0, z0), (x0, x1, z1, h)):
            solid(st, "back_wall", [(a, back, c), (b, back, c), (b, back, e), (a, back, e)], [(0, 1, 2, 3)], W)
        for a, b, size in (((x0 + x1) / 2, z0 - .06, (x1 - x0 + .2, .12, .1)), ((x0 + x1) / 2, z1 - .02, (x1 - x0 + .2, .12, .1)), ((x0 + x1) / 2, (z0 + z1) / 2, (x1 - x0, .05, .05))):
            box(st, "window_bar", size, (a, back - .03, b), wood(st, True))
        for x in (x0 - .05, (x0 + x1) / 2, x1 + .05):
            box(st, "window_post", (.09, .1, z1 - z0 + .1), (x, back - .03, z0 - .05), wood(st, True))
        if night:
            moon(st, 7.5, 9.5, 1.5, 40)
        else:
            hills(st, "#5c9a63", "#7fb878")
    else:
        solid(st, "back_wall", [(-w / 2, back, 0), (w / 2, back, 0), (w / 2, back, h), (-w / 2, back, h)], [(0, 1, 2, 3)], W)
    box(st, "skirting", (w, .05, .16), (0, back - .025, 0), wood(st, True))
    if rug:
        for k, (sx, c) in enumerate(((1., rug), (.90, "#e0b25a"), (.86, rug), (.52, "#26304f"), (.47, "#e0b25a"), (.43, rug))):
            pts = ellipse(0, 0, 1.9 * sx, 1.25 * sx, 72, p=2.)
            solid(st, "rug", [(x, y, .006 + k * .0025) for x, y in pts], [range(72)], rough(st, f"rug{k}", c, None, 9, .1)).visible_shadow = False
    lamp(st, "room_light", (-1.4, -1.8, h - .5), power, "#ffcf94", .5)
    lamp(st, "room_fill", (1.9, .4, h - .6), power * .4, "#ffb676", .5)
    fill_light(st, 1.1, "#ffd9b0")
