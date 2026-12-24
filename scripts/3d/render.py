"""Renders the 3D README scenes with Blender. Every model here is built in code.

  blender -b -P scripts/3d/render.py -- <scene> <texture-dir> <out-dir> [frames|all]

Scenes: hero thriftelier snugbolt sweeplark k4. Then run compose.py.
"""
import bpy, math, os, random, sys, time
from math import sin, cos, pi, tau
from mathutils import Vector

scene_name, TEX, OUT, *rest = sys.argv[sys.argv.index("--") + 1:]
FONTS = os.path.join(os.path.dirname(TEX.rstrip("/\\")), "fonts")
N = 160 if scene_name == "hero" else 80
W, H = (1200, 560) if scene_name == "hero" else (1200, 480)
bpy.ops.wm.read_factory_settings(use_empty=True)
S = bpy.context.scene
C = S.collection
random.seed(7)


def rgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c) + (1,)


def mat(col, rough=.35, metal=0, emit=0, coat=0, img=None, sss=0):
    m = bpy.data.materials.new("m"); m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    i = b.inputs
    i["Base Color"].default_value = rgb(col); i["Roughness"].default_value = rough
    i["Metallic"].default_value = metal; i["Coat Weight"].default_value = coat
    if sss:
        i["Subsurface Weight"].default_value = sss; i["Subsurface Scale"].default_value = .1
    if emit:
        i["Emission Color"].default_value = rgb(col); i["Emission Strength"].default_value = emit
    if img:
        t = nt.nodes.new("ShaderNodeTexImage"); t.image = bpy.data.images.load(os.path.abspath(os.path.join(TEX, img)))
        nt.links.new(t.outputs[0], i["Base Color"]); nt.links.new(t.outputs[0], i["Emission Color"])
        i["Emission Strength"].default_value = emit or .8
    return m


def add(name, data, m=None, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1)):
    o = bpy.data.objects.new(name, data); C.objects.link(o)
    if m: data.materials.append(m)
    o.parent = parent; o.location = loc; o.rotation_euler = rot; o.scale = scale
    return o


def empty(parent=None, loc=(0, 0, 0)): return add("e", None, None, parent, loc)


def prim(op, m, parent=None, loc=(0, 0, 0), rot=(0, 0, 0), scale=(1, 1, 1), bevel=0, smooth=True, **k):
    getattr(bpy.ops.mesh, f"primitive_{op}_add")(**k)
    o = bpy.context.object
    o.data.materials.append(m); o.parent = parent
    o.location = loc; o.rotation_euler = rot; o.scale = scale
    if bevel:
        if op == "cube":
            bpy.context.view_layer.update()
            o.data.transform(__import__("mathutils").Matrix.Diagonal((*scale, 1))); o.scale = (1, 1, 1)
        b = o.modifiers.new("b", "BEVEL"); b.width = bevel; b.segments = 4; b.limit_method = "ANGLE"
    if smooth: o.data.shade_smooth()
    return o


def ball(m, p, loc, s, rot=(0, 0, 0)):
    return prim("uv_sphere", m, p, loc, rot, s if isinstance(s, tuple) else (s,) * 3, segments=48, ring_count=24, radius=1)


def box(m, p, loc, size, bevel=.03, rot=(0, 0, 0)):
    return prim("cube", m, p, loc, rot, size, bevel=bevel, size=1)


def cyl(m, p, loc, r, d, rot=(0, 0, 0), bevel=.02):
    return prim("cylinder", m, p, loc, rot, bevel=bevel, vertices=96, radius=r, depth=d)


def torus(m, p, loc, R, r, rot=(0, 0, 0)):
    return prim("torus", m, p, loc, rot, major_radius=R, minor_radius=r, major_segments=128, minor_segments=24)


def poly(m, p, pts, depth, loc=(0, 0, 0), bevel=.02):
    """Extruded XZ outline facing the camera."""
    c = bpy.data.curves.new("p", "CURVE"); c.dimensions = "2D"; c.fill_mode = "BOTH"
    s = c.splines.new("POLY"); s.points.add(len(pts) - 1); s.use_cyclic_u = True
    for q, (x, y) in zip(s.points, pts): q.co = (x, y, 0, 1)
    c.extrude = depth / 2; c.bevel_depth = bevel; c.bevel_resolution = 3
    return add("p", c, m, p, loc, (pi / 2, 0, 0))


def rr(w, h, r, n=10):
    out = []
    for cx, cy, a in ((w/2-r, h/2-r, 0), (-w/2+r, h/2-r, 90), (-w/2+r, -h/2+r, 180), (w/2-r, -h/2+r, 270)):
        out += [(cx + r * cos(math.radians(a + 90 * i / n)), cy + r * sin(math.radians(a + 90 * i / n))) for i in range(n + 1)]
    return out


def panel(img, w, h, p=None, loc=(0, 0, 0), frame="#15161a", emit=.9, r=.09, depth=.1):
    """A real screen: metal body plus a lit screenshot."""
    e = empty(p, loc)
    poly(mat(frame, .3, .7), e, rr(w + .1, h + .1, r + .04), depth, bevel=.02)
    pts = rr(w, h, r)
    me = bpy.data.meshes.new("s"); me.from_pydata([(x, 0, y) for x, y in pts], [], [range(len(pts))])
    uv = me.uv_layers.new()
    for l in me.loops:
        x, y = pts[l.vertex_index]; uv.data[l.index].uv = (x / w + .5, y / h + .5)
    add("s", me, mat("#000000", .25, emit=emit, coat=.3, img=img), e, (0, -depth / 2 - .025, 0))
    return e


def text(s, font, size, m, p=None, loc=(0, 0, 0), depth=.05, bevel=.008, align="CENTER"):
    c = bpy.data.curves.new("t", "FONT"); c.body = s
    c.font = bpy.data.fonts.load(os.path.abspath(os.path.join(FONTS, font)))
    c.size = size; c.extrude = depth; c.bevel_depth = bevel; c.bevel_resolution = 3; c.align_x = align
    return add("t", c, m, p, loc, (pi / 2, 0, 0))


DISPLAY = "bricolage-grotesque-latin-800-normal.ttf"


# ------------------------------------------------------------- mascots: each returns (root, update(phase))
def owl(p=None):
    r = empty(p); body = empty(r)
    blue, deep = mat("#4a78f5", .45, coat=.3, sss=.15), mat("#2444c4", .4, coat=.3)
    pale, white, navy = mat("#b9ccff", .5, sss=.15), mat("#ffffff", .3, coat=.5), mat("#0b1030", .08, coat=1)
    gold, orange, pink = mat("#ffb52e", .3, coat=.6, emit=.25), mat("#ff8a1f", .4), mat("#ff9db4", .6)
    ball(blue, body, (0, 0, 1), (.86, .74, .98)); ball(pale, body, (0, -.2, .74), (.62, .6, .66))
    eyes = []
    for s in (-1, 1):
        ball(white, body, (s * .34, -.42, 1.32), (.42, .34, .42), (0, 0, s * .25))
        eyes.append((ball(navy, body, (s * .31, -.7, 1.32), (.2, .1, .22)), .22))
        ball(mat("#ffffff", .2, emit=2), body, (s * .31 - .07, -.8, 1.41), .055)
        ball(pink, body, (s * .56, -.6, 1.04), (.14, .06, .08), (0, 0, s * .5))
        prim("cone", deep, body, (s * .53, 0, 1.92), (0, s * .38, 0), (.75, .6, 1), radius1=.36, depth=.7, vertices=64)
        ball(orange, r, (s * .28, -.42, .06), (.2, .26, .1))
    wings = [(ball(deep, body, (s * .82, -.05, .92), (.2, .46, .62), (0, s * -.18, 0)), s) for s in (-1, 1)]
    poly(gold, body, [(.06, .24), (-.13, -.03), (-.02, -.03), (-.08, -.27), (.14, .04), (.02, .04), (.1, .24)], .07, (0, -.8, 1.12), .015)

    def up(ph):
        k = sin(ph * 2)
        body.scale = (1 - .012 * k, 1 - .012 * k, 1 + .022 * k)
        body.rotation_euler = (0, .05 * sin(ph), .22 * sin(ph))
        d = abs((ph / tau - .62 + .5) % 1 - .5)
        for o, z in eyes: o.scale.z = z * max(.08, min(1, d / .025))
        for o, s in wings: o.rotation_euler.y = s * (-.18 - .14 * max(0, sin(ph * 3)))
    return r, up


def bird(p=None):
    r = empty(p); fly = empty(r); before = set(bpy.data.objects)
    bpy.ops.import_curve.svg(filepath=os.path.abspath(os.path.join(TEX, "sweeplark-mark.svg")))
    cur = [o for o in bpy.data.objects if o not in before and o.type == "CURVE"]
    bpy.context.view_layer.update()
    xs = [(o.matrix_world @ Vector(c)) for o in cur for c in o.bound_box]
    x0, x1 = min(v.x for v in xs), max(v.x for v in xs); y0, y1 = min(v.y for v in xs), max(v.y for v in xs)
    k = 2.2 / (x1 - x0)
    looks = [("#25cbb6", .02, .02), ("#16b3ab", .17, 0), ("#22c9b6", .13, .01), ("#ffb039", .1, 0), ("#0b1b33", .25, 0),
             ("#0a8f94", .05, .22), ("#2cc9b4", .05, .33), ("#86f0d0", .05, .44)]
    wing = empty(fly)
    px = lambda x, y: ((x - 257) * 2.2 / 418, (268 - y) * 2.2 / 418)   # svg px -> model units
    piv = px(300, 230); wing.location = (piv[0], 0, piv[1])
    for o, (col, d, y) in zip(cur, looks):
        o.data.transform(o.matrix_world); o.matrix_world.identity()
        o.location = (0, 0, 0); o.rotation_euler = (0, 0, 0); o.scale = (1, 1, 1)
        M = __import__("mathutils").Matrix
        o.data.transform(M.Scale(k, 4) @ M.Translation((-(x0 + x1) / 2, -(y0 + y1) / 2, 0)))
        for sp in o.data.splines:   # transform() also scales the bevel radius
            for q in (*sp.bezier_points, *sp.points): q.radius = 1
        o.data.materials.clear(); o.data.materials.append(mat(col, .28, coat=.7, emit=.12))
        o.data.dimensions = "2D"; o.data.fill_mode = "BOTH"; o.data.extrude = d; o.data.bevel_depth = .022; o.data.bevel_resolution = 3
        o.data.resolution_u = 24
        isw = y > .2
        o.parent = wing if isw else fly
        o.rotation_euler = (pi / 2, 0, 0)
        o.location = (-piv[0], -y, -piv[1]) if isw else (0, -y, 0)

    def up(ph):
        fly.location.z = .09 * sin(ph * 2); fly.rotation_euler = (0, .05 * sin(ph), -.12 + .3 * sin(ph))
        wing.rotation_euler = (.25 * sin(ph * 4), .2 * sin(ph * 4), 0)
    return r, up


def coin(p=None):
    r = empty(p); t = empty(r)
    cream, ink, thread = mat("#f2eadf", .35, .1, coat=.5), mat("#241f19", .55), mat("#e8643c", .5, emit=.12)
    steel = mat("#ff7a4a", .22, .75, coat=.5)
    cyl(ink, t, (0, 0, 0), 1, .14, (pi / 2, 0, 0)); torus(cream, t, (0, 0, 0), 1, .085, (pi / 2, 0, 0))
    torus(mat("#8d8474", .5), t, (0, -.07, 0), .84, .014, (pi / 2, 0, 0))
    needle = empty(t, (0, -.17, 0))
    prim("cone", steel, needle, (0, 0, -.28), (pi, 0, 0), radius1=.085, radius2=.004, depth=1.95, vertices=48)
    torus(steel, needle, (0, 0, .8), .09, .035, (pi / 2, 0, 0)).scale = (1, 1.9, 1)
    st = [box(thread, t, (0, -.12, .42), (.17, .06, .06), .028) for _ in range(7)]

    def up(ph):
        t.rotation_euler = (0, 0, .55 * sin(ph)); needle.location.z = .09 * sin(ph * 2)
        for i, o in enumerate(st):
            x = -.77 + ((i + ph / tau * 2) % 7) * .22
            o.location.x = x; f = max(0, min(1, (.79 - abs(x)) / .1)); o.scale = (f, 1, 1) if f > .02 else (.001,) * 3
    return r, up


def k4tile(p=None, vinyl=True):
    r = empty(p); t = empty(r)
    e = panel("k4icon.png", 1.5, 1.5, t, frame="#d8d8dc", r=.32, depth=.2, emit=.8)
    disc = None
    if vinyl:
        disc = empty(r, (.78, .3, 0)); cyl(mat("#0a0a0b", .16, coat=1), disc, (0, 0, 0), .95, .05, (pi / 2, 0, 0))
        for i in range(9): torus(mat("#232326", .25, .3), disc, (0, -.026, 0), .42 + i * .058, .006, (pi / 2, 0, 0))
        cyl(mat("#ff6b2c", .4, emit=.35), disc, (0, -.02, 0), .33, .05, (pi / 2, 0, 0))
        box(mat("#fff1e6", .4), disc, (0, -.05, .18), (.05, .02, .16), .008); cyl(mat("#111111"), disc, (0, -.05, 0), .04, .04, (pi / 2, 0, 0))

    def up(ph):
        t.rotation_euler = (.06 * sin(ph * 2), 0, .25 * sin(ph))
        if disc: disc.rotation_euler.y = ph * 2
    return r, up


# ------------------------------------------------------------- set
def light(kind, loc, tgt, energy, col="#ffffff", size=2):
    d = bpy.data.lights.new("l", kind); d.energy = energy; d.color = rgb(col)[:3]
    if kind == "AREA": d.size = size
    o = add("l", d, None, None, loc); o.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    return o


def floor(col, rough=.22):
    m = mat(col, rough, coat=.2); nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    n = nt.nodes.new("ShaderNodeTexNoise"); n.inputs["Scale"].default_value = 1.7; n.inputs["Detail"].default_value = 6
    r = nt.nodes.new("ShaderNodeMapRange"); r.inputs[3].default_value = rough * .45; r.inputs[4].default_value = rough * 1.9
    co = nt.nodes.new("ShaderNodeNewGeometry"); nt.links.new(co.outputs["Position"], n.inputs["Vector"])
    nt.links.new(n.outputs[0], r.inputs[0]); nt.links.new(r.outputs[0], b.inputs["Roughness"])
    prim("plane", m, size=80)


def dust(n, col, box3, em=6, r=.012):
    m = mat(col, emit=em); L = []
    for _ in range(n):
        q = [random.uniform(*b) for b in box3]
        o = prim("ico_sphere", m, None, q, subdivisions=1, radius=r * random.uniform(.5, 1.6)); L.append((o, q, random.random() * tau, random.choice((1, 1, 2))))

    def up(ph):
        for o, q, a, k in L: o.location = (q[0] + .15 * sin(ph * k + a), q[1], q[2] + .22 * cos(ph * k + a))
    return up


def city(rows=5):
    """Night skyline with procedurally lit windows."""
    m = mat("#0d0c0e", .5); nt = m.node_tree; L = nt.links.new; N_ = nt.nodes.new
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    g = N_("ShaderNodeNewGeometry"); sx = N_("ShaderNodeSeparateXYZ"); L(g.outputs["Position"], sx.inputs[0])

    def M(op, a, b_=None):
        n = N_("ShaderNodeMath"); n.operation = op
        for i, v in enumerate((a, b_)):
            if v is None: continue
            if isinstance(v, (int, float)): n.inputs[i].default_value = v
            else: L(v, n.inputs[i])
        return n.outputs[0]
    u, v = M("MULTIPLY", M("ADD", sx.outputs[0], sx.outputs[1]), 7), M("MULTIPLY", sx.outputs[2], 6)
    cell = N_("ShaderNodeCombineXYZ"); L(M("FLOOR", u), cell.inputs[0]); L(M("FLOOR", v), cell.inputs[1])
    wn = N_("ShaderNodeTexWhiteNoise"); L(cell.outputs[0], wn.inputs["Vector"])
    on = M("MULTIPLY", M("MULTIPLY", M("GREATER_THAN", M("FRACT", u), .45), M("GREATER_THAN", M("FRACT", v), .5)), M("GREATER_THAN", wn.outputs["Value"], .66))
    b.inputs["Emission Color"].default_value = rgb("#ffb066"); L(M("MULTIPLY", on, 1.5), b.inputs["Emission Strength"])
    for j in range(rows):
        x = -17
        while x < 17:
            w = random.uniform(.6, 1.5); h = random.uniform(.5, 1.6) + j * .42 + (1.2 if random.random() < .12 else 0)
            box(m, None, (x + w / 2, 9 + j * 1.7 + random.uniform(-.3, .3), h / 2), (w * .9, 1.1, h), .015); x += w


world = bpy.data.worlds.new("w"); S.world = world; world.use_nodes = True
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
cam_d = bpy.data.cameras.new("c"); cam = add("c", cam_d); S.camera = cam
ups = []


def look(loc, tgt):
    cam.location = loc; cam.rotation_euler = (Vector(tgt) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()


def bob(o, z, a=.05, k=1, off=0): return lambda ph: setattr(o.location, "z", z + a * sin(ph * k + off))


if scene_name == "hero":
    bg.inputs[0].default_value = rgb("#140b08"); bg.inputs[1].default_value = .5
    floor("#0b0a0b", .2); city()
    sun = mat("#ff6b2c", emit=3.2)
    torus(sun, None, (0, 6.6, 2.3), 3.5, .07, (pi / 2, 0, 0))
    cyl(mat("#e03a00", .9, emit=.16), None, (0, 7, 2.3), 3.2, .02, (pi / 2, 0, 0))
    ivory = mat("#fff6e8", .28, coat=.6, emit=.22)
    title = text("Kartik Langwan", DISPLAY, 1.24, ivory, None, (0, 0, 1.52), .16, .022)
    light("AREA", (-5, -6, 6), (0, 0, 1), 520, "#ffe9d6", 4); light("AREA", (6, 3.5, 4), (0, 0, 1), 900, "#ff6b2c", 3)
    light("AREA", (-7, 3, 3), (0, 0, 1), 420, "#3fd9c6", 3); light("AREA", (0, -5, 1.2), (0, 0, .8), 150, "#fff0e0", 5)
    orb = []
    for i, (f, s, z) in enumerate(((owl, .44, -.45), (bird, .52, 0), (coin, .5, 0), (k4tile, .58, 0))):
        r, u = f() if f is not k4tile else f(None, False)
        r.scale = (s,) * 3; ups.append(u); orb.append((r, i, z))

    def orbit(ph):
        for r, i, z in orb:
            a = ph + i * tau / 4
            r.location = (5.0 * sin(a), -1.7 * cos(a) + .5, (2.1 - 1.5 * cos(a)) + z + .06 * sin(ph * 2 + i))
    ups += [orbit, dust(60, "#ff9a52", ((-6, 6), (-3, 5), (.1, 4.5)), 2.5)]
    cam_d.lens = 33; cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 10.3; cam_d.dof.aperture_fstop = 1.6
    view = lambda ph: look((.75 * sin(ph), -10.4, 2.1 + .16 * cos(ph)), (0, 0, 1.82))
else:
    acc, fl, bgc = {"thriftelier": ("#ff7a4a", "#1a130e", "#1c120c"), "snugbolt": ("#4a78f5", "#0a0f1f", "#0a1024"),
                    "sweeplark": ("#2fd3bc", "#071514", "#06201f"), "k4": ("#ff6b2c", "#100b09", "#160d09")}[scene_name]
    bg.inputs[0].default_value = rgb(bgc); bg.inputs[1].default_value = .8
    floor(fl); box(mat(fl, .8), None, (0, 7, 4), (60, .2, 20), .01)
    light("AREA", (-3.5, -5, 5.5), (.2, 0, 1), 330, "#fff2e4", 3); light("AREA", (4.5, 2.5, 3.2), (0, 0, 1), 420, acc, 2)
    light("AREA", (.5, 5, .4), (.5, 7, 3), 260, acc, 3); light("AREA", (-4, 2.5, 1.5), (0, 0, 1), 120, acc, 2)
    ring = torus(mat(acc, emit=3), None, (.55, 5.6, 1.9), 2.3, .025, (pi / 2, 0, 0))
    cyl(mat(fl, .3, .4), None, (-.55, -.6, .07), 1.05, .14, bevel=.04); torus(mat(acc, emit=4), None, (-.55, -.6, .11), 1.075, .014)
    if scene_name == "thriftelier":
        r, u = coin(); r.location = (-.55, -.6, 1.3); r.scale = (.84,) * 3; ups += [u, bob(r, 1.22)]
        b = empty(None, (1.35, .7, 1.45)); b.rotation_euler = (0, 0, -.3)
        poly(mat("#f2eadf", .6), b, rr(2.9, 2.2, .12), .1)
        ink, o_, sand, white = mat("#241f19", .5), mat("#e8643c", .4), mat("#d9cbb6", .6), mat("#fffaf1", .5)
        parts = [((0, .93), (2.6, .13), sand), ((-.72, .52), (1.15, .2), ink), ((-.9, .27), (.8, .09), sand), ((-1.03, .05), (.52, .17), o_),
                 ((.72, .32), (1.1, .74), o_), ((-.9, -.6), (.8, .72), white), ((0, -.6), (.8, .72), ink), ((.9, -.6), (.8, .72), white)]
        blocks = [box(m, b, (x, 0, z), (w, .1, h), .03) for (x, z), (w, h), m in parts]

        def build(ph):
            t = ph / tau
            for i, q in enumerate(blocks):
                s = .04 + i * .055
                k = max(0, min(1, (t - s) / .13)) if t < .85 else max(0, min(1, (1 - t) / .12))
                e = 1 - (1 - k) ** 3
                q.location.y = -.09 - (1 - e) * 1.1; q.scale = (max(e, .001),) * 3
        ups += [build, bob(b, 1.45, .04, 1, 1)]
    else:
        f, tex, z, sc = {"snugbolt": (owl, "snugbolt.png", .15, .84), "sweeplark": (bird, "sweeplark.png", 1.3, .78),
                         "k4": (k4tile, "k4.png", 1.1, .84)}[scene_name]
        r, u = f(); r.location = (-.55, -.6, z); r.scale = (sc,) * 3; ups.append(u)
        b = panel(tex, 3.35, 2.06, None, (1.2, .8, 1.5), emit=1.1)
        ups += [lambda ph: setattr(b, "rotation_euler", (0, 0, -.3 + .05 * sin(ph))), bob(b, 1.5, .04, 1, 1)]
        if scene_name == "k4":
            m = mat("#ff6b2c", .3, emit=1.6)
            bars = [box(m, None, (.68 + i * .125, -1.3, .1), (.09, .09, 1), .03) for i in range(15)]
            amp = [random.uniform(.12, .5) for _ in bars]; off = [random.random() * tau for _ in bars]

            def eq(ph):
                for i, q in enumerate(bars):
                    h = .06 + amp[i] * (.5 + .5 * sin(ph * (3 + i % 4) + off[i])); q.scale.z = h; q.location.z = h / 2
            ups.append(eq)
        if scene_name == "sweeplark":
            m = [mat("#ffb039", .4, emit=.3), mat("#7f8f8c", .5)]
            bits = [(box(m[i % 2], None, (0, 0, 0), (.09,) * 3, .015), random.random(), random.uniform(-1, 0)) for i in range(26)]

            def sweep(ph):
                for o, a, y in bits:
                    t = (ph / tau + a) % 1
                    o.location = (.1 + t * 3.1, -1.1 + y * .7, .05 + .5 * sin(t * pi) * abs(y)); o.rotation_euler = (t * tau, t * tau * 2, 0); o.scale = (max(.001, sin(t * pi)),) * 3
            ups.append(sweep)
    ups.append(dust(30, acc, ((-3, 4), (-1, 4), (.1, 3.6)), 2, .011))
    cam_d.lens = 34.5; cam_d.shift_x = -.2
    cam_d.dof.use_dof = True; cam_d.dof.focus_distance = 8; cam_d.dof.aperture_fstop = 2.2
    view = lambda ph: look((.35 + .5 * sin(ph), -8.4, 2.05 + .1 * cos(ph)), (.35, 0, 1.36))

for o in S.objects:   # keep light shapes out of the floor reflections
    if o.type == "LIGHT": o.visible_glossy = o.location.y < 0

R = S.render
R.engine = "CYCLES"; R.resolution_x, R.resolution_y = W, H; R.use_persistent_data = True
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for d in prefs.devices: d.use = d.type == "OPTIX"
cy = S.cycles; cy.device = "GPU"; cy.samples = 48; cy.use_denoising = True; cy.denoiser = "OPTIX"; cy.max_bounces = 5; cy.caustics_reflective = False
cy.sample_clamp_indirect = 4; cy.seed = 3
S.view_settings.view_transform = "AgX"; S.view_settings.exposure = .45
S.view_settings.look = next(i for i in ("AgX - Medium High Contrast", "Medium High Contrast", "None") if i in [e.identifier for e in type(S.view_settings).bl_rna.properties["look"].enum_items] or i == "None")
R.image_settings.file_format = "PNG"
os.makedirs(OUT, exist_ok=True)
sel = range(N) if not rest or rest[0] == "all" else [int(x) for x in rest[0].split(",")]
for f in sel:
    t0 = time.time(); ph = tau * f / N
    for u in ups: u(ph)
    view(ph)
    R.filepath = os.path.abspath(os.path.join(OUT, f"{scene_name}_{f:03d}.png")); bpy.ops.render.render(write_still=True)
    print(f"FRAME {scene_name} {f} {time.time() - t0:.1f}s", flush=True)
