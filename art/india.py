"""The four landscapes behind Arzi's first page, modelled in code and filmed with Blender's Cycles.

    pip install bpy numpy                                  (in an environment of its own, Python 3.13)
    python art/india.py <0-3> <folder> [first last] [width]   0 Himalaya, 1 the ghats of Varanasi, 2 Hampi, 3 Kerala

The camera glides forward and back once in 2 * FRAMES pictures, so art/film.py can join them into a loop without a seam.
"""
import math
import random
import sys

import bpy
import numpy as np
from mathutils import Euler, Matrix, Vector

FRAMES = 144
PLACE, OUT = int(sys.argv[1]), sys.argv[2]
FIRST, LAST = (int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 4 else (0, 0)
WIDTH = int(sys.argv[5]) if len(sys.argv) > 5 else 1600
random.seed(7 + PLACE)
rng = np.random.default_rng(7 + PLACE)
AZ, EL = math.atan(.09), math.radians(1.9)                          # where the sun stands in the picture
SUN = Vector((math.sin(AZ) * math.cos(EL), math.cos(AZ) * math.cos(EL), math.sin(EL)))
LOOK = [dict(sky=.115, cool=(.30, .36, .56), warm=(1.05, .60, .36), haze=.00030, key=4.6, key_at=(48, 17), color=(1, .66, .42)),
        dict(sky=.115, cool=(.42, .34, .42), warm=(1.15, .58, .28), haze=.0040, key=4.6, key_at=(52, 16), color=(1, .60, .32)),
        dict(sky=.115, cool=(.42, .33, .38), warm=(1.10, .55, .28), haze=.0026, key=4.8, key_at=(50, 17), color=(1, .60, .34)),
        dict(sky=.115, cool=(.36, .42, .44), warm=(1.10, .68, .36), haze=.0038, key=5.6, key_at=(62, 27), color=(1, .70, .42))][PLACE]

# materials --------------------------------------------------------------------------------------------------------------


class Nodes:
    def __init__(self, tree):
        self.t = tree
        tree.nodes.clear()

    def __call__(self, kind, inputs=None, **props):
        n = self.t.nodes.new("ShaderNode" + kind)
        for k, v in props.items():
            setattr(n, k, v)
        for k, v in (inputs or {}).items():
            s = n.inputs[k]
            if isinstance(v, bpy.types.NodeSocket):
                self.t.links.new(v, s)
            else:
                s.default_value = v
        return n

    def math(self, op, a, b=0.0, clamp=False):
        return self("Math", {0: a, 1: b}, operation=op, use_clamp=clamp).outputs[0]

    def mix(self, f, a, b, blend="MIX"):
        a, b = [(*x, 1) if isinstance(x, tuple) and len(x) == 3 else x for x in (a, b)]
        return self("Mix", {0: f, 6: a, 7: b}, data_type="RGBA", blend_type=blend, clamp_factor=True).outputs[2]

    def ramp(self, f, *stops):
        n = self("ValToRGB", {0: f})
        while len(n.color_ramp.elements) < len(stops):
            n.color_ramp.elements.new(.5)
        for e, (at, c) in zip(n.color_ramp.elements, stops):
            e.position, e.color = at, (*c, 1) if isinstance(c, tuple) else (c, c, c, 1)
        return n.outputs[0]

    def noise(self, scale, detail=6, rough=.55, at=None, **k):
        return self("TexNoise", {"Scale": scale, "Detail": detail, "Roughness": rough, "Vector": at or self.where(), **k}).outputs[0]

    def where(self, stretch=None):
        p = self("NewGeometry").outputs["Position"]
        return self("VectorMath", {0: p, 1: stretch}, operation="MULTIPLY").outputs[0] if stretch else p


def material(name, build):
    """build(nodes) gives a surface; the air between it and the camera is laid over it."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    n = Nodes(m.node_tree)
    shader = build(n)
    away = n("CameraData").outputs["View Distance"]
    thick = n.math("SUBTRACT", 1.0, n.math("EXPONENT", n.math("MULTIPLY", away, -LOOK["haze"])))
    height = n.math("EXPONENT", n.math("MULTIPLY", n("SeparateXYZ", {0: n.where()}).outputs[2], -.0012 if PLACE == 0 else -.012))
    seen = n("LightPath").outputs["Is Camera Ray"]
    toward = n("VectorMath", {0: n("NewGeometry").outputs["Incoming"], 1: tuple(-SUN)}, operation="DOT_PRODUCT").outputs["Value"]
    air = n.mix(n.math("POWER", n.math("MAXIMUM", toward, 0.0), 14.0), LOOK["cool"], LOOK["warm"])
    glow = n("Emission", {0: air, 1: .62}).outputs[0]
    mixed = n("MixShader", {0: n.math("MULTIPLY", n.math("MULTIPLY", thick, height), seen, True), 1: shader, 2: glow}).outputs[0]
    n("OutputMaterial", {0: mixed})
    return m


def solid(n, color, rough=.8, bump=None, strength=.5, reach=.05, **more):
    k = {"Base Color": (*color, 1) if isinstance(color, tuple) else color, "Roughness": rough, **more}
    if bump is not None:
        k["Normal"] = n("Bump", {"Height": bump, "Strength": strength, "Distance": reach}).outputs[0]
    return n("BsdfPrincipled", k).outputs[0]


def stone(light, dark, grain=1.0, bricks=0.0, stain=True, rough=.85):
    def build(n):
        big, small = n.noise(.35 * grain, 5), n.noise(6 * grain, 8, .65)
        streak = n.noise(1.0, 4, at=n.where((1.7, 1.7, .16)))
        c = n.mix(n.ramp(big, (.35, 0.0), (.68, 1.0)), light, dark)
        c = n.mix(n.math("MULTIPLY", n.ramp(streak, (.48, 0.0), (.72, 1.0)), .55), c, tuple(x * .36 for x in dark))
        c = n.mix(.30, c, n.ramp(small, (.3, .25), (.7, .9)), "OVERLAY")
        height = n.math("MULTIPLY", small, .5)
        if bricks:
            p = n("SeparateXYZ", {0: n.where()})
            flat = n("CombineXYZ", {0: n.math("ADD", p.outputs[0], p.outputs[1]), 1: p.outputs[2]}).outputs[0]
            b = n("TexBrick", {"Vector": flat, "Color1": (1, 1, 1, 1), "Color2": (.72, .72, .72, 1), "Mortar": (.18, .18, .18, 1), "Scale": bricks, "Mortar Size": .012, "Mortar Smooth": .4}).outputs[0]
            c, height = n.mix(.62, c, b, "MULTIPLY"), n.math("ADD", height, n.math("MULTIPLY", b, .5))
        if stain:                                                   # the river's mark
            z = n("SeparateXYZ", {0: n.where()}).outputs[2]
            wet = n("MapRange", {0: n.math("ADD", z, n.math("MULTIPLY", big, .9)), 1: .45, 2: 1.7, 3: 1.0, 4: 0.0}).outputs[0]
            c = n.mix(n.math("MULTIPLY", wet, .72), c, (.045, .042, .030))
        return solid(n, c, rough, height, .55, .06)
    return build


def plain(color, rough=.6, **more):
    return lambda n: solid(n, n.mix(n.ramp(n.noise(4, 5), (.35, 0.0), (.7, 1.0)), color, tuple(x * .55 for x in color)), rough, n.noise(18, 4), .3, .02, **more)


def lamp(color, power):
    return lambda n: n("Emission", {0: (*color, 1), 1: power}).outputs[0]


def leaf(a, b, through=.35):
    def build(n):
        c = n.mix(n("ObjectInfo").outputs["Random"], a, b)
        s = solid(n, c, .45)
        return n("MixShader", {0: through, 1: s, 2: n("BsdfTranslucent", {0: n.mix(.5, c, (.55, .60, .10))}).outputs[0]}).outputs[0]
    return build


def river(deep, ripple):
    def build(n):
        t = n("Value")
        t.outputs[0].default_value = 0
        d = t.outputs[0].driver_add("default_value").driver
        d.expression = "frame * .0042"
        far = n("CameraData").outputs["View Distance"]
        calm = n("MapRange", {0: far, 1: 10.0, 2: 260.0, 3: 1.0, 4: .30}).outputs[0]
        kind = {"noise_dimensions": "4D"}
        w = lambda s, st, k: n("TexNoise", {"Vector": n.where(st), "W": n.math("MULTIPLY", t.outputs[0], k), "Scale": s, "Detail": 4, "Roughness": .5, "Distortion": .4}, **kind).outputs[0]
        h = n.math("ADD", n.math("ADD", n.math("MULTIPLY", w(.22, (1, .55, 1), 3.0), 1.4), n.math("MULTIPLY", w(.95, (1, .6, 1), 6.0), .55)), n.math("MULTIPLY", w(3.6, (1, .7, 1), 11.0), .13))
        b = n("Bump", {"Height": h, "Strength": n.math("MULTIPLY", calm, ripple), "Distance": .34}).outputs[0]
        return n("BsdfPrincipled", {"Base Color": (*deep, 1), "Roughness": .045, "IOR": 1.33, "Normal": b, "Specular IOR Level": .62}).outputs[0]
    return build


# shapes -----------------------------------------------------------------------------------------------------------------


def mesh(name, v, f, mat, smooth=False, link=True):
    v, f = np.asarray(v, np.float32), np.asarray(f, np.int32)
    me = bpy.data.meshes.new(name)
    me.vertices.add(len(v))
    me.vertices.foreach_set("co", v.ravel())
    three = f[:, 2] == f[:, 3]                                      # a triangle is written as four corners, the last one twice
    keep = np.ones(f.shape, bool)
    keep[three, 3] = False
    corners, count = f[keep], keep.sum(1)
    me.loops.add(len(corners))
    me.loops.foreach_set("vertex_index", corners)
    me.polygons.add(len(f))
    me.polygons.foreach_set("loop_start", np.r_[0, np.cumsum(count)[:-1]].astype(np.int32))
    me.materials.append(mat)
    me.update(calc_edges=True)
    me.validate()
    if smooth:
        me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    if link:
        put(me)
    return me


def put(me, at=(0, 0, 0), turn=(0, 0, 0), size=1.0):
    o = bpy.data.objects.new(me.name, me)
    o.location, o.rotation_euler, o.scale = at, turn, (size,) * 3 if isinstance(size, (int, float)) else size
    bpy.context.scene.collection.objects.link(o)
    return o


class Kit:
    """Collects boxes, turned shapes and lofts, one mesh for each material."""

    def __init__(self):
        self.v, self.f, self.n = {}, {}, {}

    def add(self, mat, v, f, at=None):
        v, f = np.asarray(v, float), np.asarray(f, int)
        if f.shape[1] == 3:
            f = np.c_[f, f[:, 2]]
        if at is not None:
            v = np.c_[v, np.ones(len(v))] @ np.array(at).T
            v = v[:, :3]
        k = self.n.get(mat, 0)
        self.v.setdefault(mat, []).append(v)
        self.f.setdefault(mat, []).append(f + k)
        self.n[mat] = k + len(v)

    def box(self, mat, x0, x1, y0, y1, z0, z1, at=None):
        v = [(x, y, z) for z in (z0, z1) for x, y in ((x0, y0), (x1, y0), (x1, y1), (x0, y1))]
        self.add(mat, v, [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], at)

    def loft(self, mat, rings, at=None, closed=True, caps=True):
        k, m = len(rings), len(rings[0])
        v = np.concatenate([np.asarray(r, float) for r in rings])
        f = [(i * m + j, i * m + (j + 1) % m, (i + 1) * m + (j + 1) % m, (i + 1) * m + j) for i in range(k - 1) for j in range(m if closed else m - 1)]
        if caps:
            for i in (0, k - 1):
                c = len(v)
                v = np.r_[v, [np.mean(v[i * m:(i + 1) * m], 0)]]
                f += [(c, i * m + j, i * m + (j + 1) % m, i * m + (j + 1) % m) for j in range(m)]
        self.add(mat, v, f, at)

    def lathe(self, mat, profile, n=20, at=None, ribs=0, deep=0.0):
        a = np.linspace(0, 2 * math.pi, n, endpoint=False)
        k = 1 - deep * (.5 + .5 * np.cos(a * ribs)) if ribs else np.ones(n)
        self.loft(mat, [np.c_[r * k * np.cos(a), r * k * np.sin(a), np.full(n, z)] for r, z in profile], at)

    def build(self, mats, smooth=(), **k):
        return {m: mesh(m, np.concatenate(self.v[m]), np.concatenate(self.f[m]), mats[m], m in smooth, **k) for m in self.v}


def move(x=0, y=0, z=0, turn=0.0, size=1.0, tilt=0.0):
    return Matrix.Translation((x, y, z)) @ Euler((tilt, 0, turn)).to_matrix().to_4x4() @ Matrix.Diagonal((*(size if isinstance(size, tuple) else (size,) * 3), 1))


def grad(x, y, seed=0):
    xi, yi = np.floor(x).astype(np.int64), np.floor(y).astype(np.int64)
    xf, yf = x - xi, y - yi

    def g(i, j):
        h = ((xi + i) * 374761393 + (yi + j) * 668265263 + seed * 1274126177) & 0x7fffffff
        h = ((h ^ (h >> 13)) * 1103515245) & 0x7fffffff
        a = (h ^ (h >> 16)) % 65536 / 65536 * 2 * np.pi
        return np.cos(a) * (xf - i) + np.sin(a) * (yf - j)
    u, w = xf ** 3 * (xf * (xf * 6 - 15) + 10), yf ** 3 * (yf * (yf * 6 - 15) + 10)
    return 1.5 * ((g(0, 0) * (1 - u) + g(1, 0) * u) * (1 - w) + (g(0, 1) * (1 - u) + g(1, 1) * u) * w)


def fbm(x, y, n=6, seed=0, gain=.5):
    s, a = 0, 1.0
    for i in range(n):
        s, a = s + a * grad(x, y, seed + i), a * gain
        x, y = (.8 * x - .6 * y) * 2.03 + 3.1, (.6 * x + .8 * y) * 2.03 + 1.7
    return s


def worn(x, y, n=9, seed=0):
    """Ridges cut by water: finer detail fades where the slope is already steep."""
    s, a, gx, gy, e = 0, 1.0, 0, 0, .01
    for i in range(n):
        h = grad(x, y, seed + i)
        gx, gy = gx + a * (grad(x + e, y, seed + i) - h) / e, gy + a * (grad(x, y + e, seed + i) - h) / e
        s = s + a * (1 - 2 * np.abs(h)) / (1 + .55 * (gx * gx + gy * gy))
        a *= .52
        x, y = (.8 * x - .6 * y) * 2.0 + 5.2, (.6 * x + .8 * y) * 2.0 + 1.3
    return s


def step(a, b, x):
    t = np.clip((x - a) / (b - a), 0, 1)
    return t * t * (3 - 2 * t)


def ground(height, mat, near=5.0, far=9000.0, n=1300, m=1300, wide=44):
    """Land on a fan of points around the camera, so near and far have the same detail in the picture."""
    a, r = np.meshgrid(np.radians(np.linspace(-wide, wide, n)), np.geomspace(near, far, m))
    x, y = r * np.sin(a), r * np.cos(a) - 2
    i = (np.arange(m - 1)[:, None] * n + np.arange(n - 1)).ravel()
    return mesh("land", np.c_[x.ravel(), y.ravel(), height(x, y).ravel()], np.c_[i, i + 1, i + n + 1, i + n], mat, True)


def water(mat, far=9000):
    mesh("water", [(-far, -60, 0), (far, -60, 0), (far, far, 0), (-far, far, 0)], [(0, 1, 2, 3)], mat)


def at_height(height, x, y):
    return float(height(np.array([float(x)]), np.array([float(y)]))[0])


# building blocks ----------------------------------------------------------------------------------------------------------

RATHA = [(-.80, .80), (-.55, .80), (-.55, .91), (-.28, .91), (-.28, 1.0), (.28, 1.0), (.28, .91), (.55, .91), (.55, .80)]
PLAN = np.array([(x * c - y * s, x * s + y * c) for q in range(4) for c, s in [(math.cos(-q * math.pi / 2), math.sin(-q * math.pi / 2))] for x, y in RATHA])


def shikhara(k, x, y, z, w, tall, mat="stone", gold="gold", flag=True, small=True, turn=0.0):
    """A north Indian temple tower: stepped plan, bands, the ribbed stone disc and its golden pot."""
    at, rings = move(x, y, z, turn), []
    ring = lambda s, h: rings.append(np.c_[PLAN * w * s, np.full(len(PLAN), h)])
    foot = .27 * tall
    for h, s in ((0, 1.16), (.035, 1.16), (.036, 1.08), (.06, 1.08), (.062, 1.13), (.08, 1.13), (.082, 1.0), (.20, 1.0), (.202, 1.09), (.222, 1.09), (.224, 1.02), (.24, 1.02), (.242, 1.12), (.262, 1.06), (.27, 1.0)):
        ring(s, h * tall)
    bands = 30
    for i in range(bands):
        a, b = i / bands, (i + 1) / bands
        s = lambda t: 1 - .66 * t ** 1.75
        h = lambda t: foot + (tall - foot) * t
        ring(s(a), h(a) + .001)
        ring(s(a + .68 / bands), h(a + .68 / bands))
        ring(s(a + .68 / bands) - .045, h(a + .70 / bands))
        ring(s(b) - .045, h(b))
    k.loft(mat, rings, at)
    r = .34 * w
    top = at @ Matrix.Translation((0, 0, tall))
    k.lathe(mat, [(r * .78, -.02), (r * .78, .10 * w)], 24, top)
    k.lathe(mat, [(r * (.80 + .55 * math.sin(math.pi * t)), .10 * w + .30 * w * t) for t in np.linspace(0, 1, 9)], 72, top, 24, .12)
    k.lathe(gold, [(.10 * w, .40 * w), (.20 * w, .46 * w), (.24 * w, .56 * w), (.16 * w, .66 * w), (.06 * w, .72 * w), (.09 * w, .78 * w), (.03 * w, .86 * w), (.004, 1.02 * w)], 16, top)
    if small and w > 1.6:
        for q in range(4):
            c, s = math.cos(q * math.pi / 2), math.sin(q * math.pi / 2)
            shikhara(k, x + c * w * .62, y + s * w * .62, z + foot * .95, w * .50, tall * .50, mat, gold, False, False)
    if flag:
        k.lathe("wood", [(.035, .9 * w), (.025, .9 * w + 2.6)], 6, top)
        n = 9
        up = [(.12 + 1.7 * t, .16 * math.sin(t * 7) * t, .9 * w + 2.55 - .12 * t) for t in np.linspace(0, 1, n)]
        dn = [(.12 + 1.7 * t, .16 * math.sin(t * 7 + .5) * t, .9 * w + 1.65 + .62 * t) for t in np.linspace(0, 1, n)]
        k.add("saffron", up + dn, [(i, i + 1, n + i + 1, n + i) for i in range(n - 1)], top @ Euler((0, 0, -2.4)).to_matrix().to_4x4())


def arch(k, mat, at, w, h, deep, cusp=.0):
    """An upright arch shape, standing out from a wall in the direction of -y."""
    t = np.linspace(0, math.pi, 13)
    p = [(-w / 2, 0), *[(-w / 2 * math.cos(a), h - w * .62 + w * .62 * math.sin(a) ** .8) for a in t], (w / 2, 0)]
    k.loft(mat, [[(x, 0, z) for x, z in p], [(x, -deep, z) for x, z in p]], at)


def chhatri(k, x, y, z, r, mat="stone", dome="stone"):
    n = 8 if r > 1.1 else 4
    for i in range(n):
        a = 2 * math.pi * (i + .5) / n
        k.lathe(mat, [(.11 * r, 0), (.08 * r, .1 * r), (.08 * r, 1.45 * r), (.13 * r, 1.6 * r)], 8, move(x + r * .82 * math.cos(a), y + r * .82 * math.sin(a), z))
    k.lathe(mat, [(1.25 * r, 1.6 * r), (1.32 * r, 1.66 * r), (1.0 * r, 1.78 * r)], n * 2, move(x, y, z))
    k.lathe(dome, [(r * .92 * math.cos(t) ** .75, 1.76 * r + 1.02 * r * math.sin(t)) for t in np.linspace(0, 1.45, 12)], 32, move(x, y, z), 16, .035)
    k.lathe("gold", [(.09 * r, 2.76 * r), (.12 * r, 2.86 * r), (.02 * r, 3.0 * r), (.008, 3.3 * r)], 10, move(x, y, z))


def palace(k, x, y, z, deep, wide, floors, mat):
    """A riverside building: its long face looks at the river (+x), its short face at the camera (-y)."""
    tall = floors * 3.5
    k.box(mat, x - deep, x, y, y + wide, z - 3, z + tall)
    faces = [(move(x, y, z, math.pi / 2), wide), (move(x - deep, y, z), deep)]
    for at, long in faces:
        bays = max(2, round(long / 2.5))
        for f in range(floors):
            base = f * 3.5
            k.box(mat, -.05, long + .05, -.42, 0, base + 3.22, base + 3.42, at)
            for b in range(bays):
                m = at @ Matrix.Translation(((b + .5) * long / bays, 0, base + (.05 if f == 0 else .75)))
                h = 2.6 if f == 0 else 1.95
                arch(k, "trim", m, 1.36, h + .24, .13)
                arch(k, "glow" if random.random() < .11 else "dark", m, 1.0, h, .16)
                if f:
                    k.box("trim", -.75, .75, -.34, 0, -.16, -.04, m)
            if f == floors - 1 and long > 9:                         # an enclosed balcony in the middle
                m = at @ Matrix.Translation((long / 2, 0, base + .4))
                k.box("trim", -1.5, 1.5, -1.25, 0, -.3, .75, m)
                for i in (-1.4, -.47, .47, 1.4):
                    k.box("trim", i - .08, i + .08, -1.2, -1.04, .7, 2.3, m)
                k.box("dark", -1.4, 1.4, -.12, -.02, .7, 2.3, m)
                k.box("trim", -1.75, 1.75, -1.5, 0, 2.3, 2.45, m)
                k.lathe("trim", [(1.5 * math.cos(t), 2.45 + .85 * math.sin(t)) for t in np.linspace(0, 1.5, 8)], 20, m @ Matrix.Translation((0, -.55, 0)) @ Matrix.Diagonal((1, .62, 1, 1)))
        for i in range(int(long / .9)):
            k.box(mat, i * .9 + .1, i * .9 + .68, -.12, .12, tall + .5, tall + .95, at)
        k.box(mat, 0, long, -.16, .16, tall, tall + .5, at)
    for px, py in ((x - .9, y + .9), (x - .9, y + wide - .9)):
        chhatri(k, px, py, z + tall, .85, "trim", mat)


def hull(k, mat, at, long=7.0, beam=.95, sheer=.75, side=.55, inside="wood", trim=None):
    rings, rim = [], []
    for s in np.linspace(-1, 1, 25):
        b, up = beam * max(1 - abs(s) ** 2.7, 0) ** .62 + .035, sheer * abs(s) ** 2.6
        t = np.linspace(-math.pi / 2, math.pi / 2, 11)
        outer = [(b * math.copysign(abs(math.sin(a)) ** .72, a), s * long / 2, side + up - (side + .22) * math.cos(a) ** 1.15) for a in t]
        inner = [(x * .90, yy, z + .07) for x, yy, z in outer[::-1]]
        rings.append(outer + inner)
        rim.append((b, s * long / 2, side + up))
    k.loft(mat, rings, at)
    for s in (-1, 1):
        k.loft(trim or inside, [[(s * x + e, yy, z + f) for e, f in ((-.05, -.06), (.05, -.06), (.05, .05), (-.05, .05))] for x, yy, z in rim], at)
    for i in (-.45, -.1, .28, .55):
        k.box(inside, -beam * .86, beam * .86, i * long / 2 - .16, i * long / 2 + .16, side - .16, side - .1, at)


CLOTH = ["saffron", "red", "white", "blue", "green", "pink"]


def person(k, x, y, z, tall=1.62, turn=0.0, sits=False):
    c, h = random.choice(CLOTH), tall * (.62 if sits else 1)
    at = move(x, y, z, turn, (1, .72, 1))
    k.lathe(c, [(.20, 0), (.23, .06 * h), (.17 if not sits else .30, .30 * h), (.15, .52 * h), (.21, .74 * h), (.19, .82 * h), (.07, .87 * h)], 12, at)
    k.lathe("skin", [(.10 * math.sin(t) + .001, (.93 * h) - .125 * math.cos(t)) for t in np.linspace(.3, math.pi, 8)], 12, at)
    k.lathe("dark", [(.108 * math.sin(t) + .001, (.945 * h) - .125 * math.cos(t)) for t in np.linspace(1.75, math.pi, 6)], 12, at)


def parasol(k, x, y, z, r=1.35, lean=.25):
    at = move(x, y, z, random.random() * 6, 1, lean)
    k.lathe("wood", [(.03, 0), (.03, 2.3)], 6, at)
    k.lathe("cane", [(r, 2.0), (r * .98, 2.03), (r * .5, 2.32), (.02, 2.5)], 28, at, 14, .03)


def palm_mesh(name, seed, mats, tall=10.0):
    r, k = random.Random(seed), Kit()
    lean, way = r.uniform(.8, 3.0), r.uniform(-.4, .4)
    path = lambda t: Vector((lean * t ** 1.8, way * t * t, tall * t))
    rings = []
    for i in range(46):
        t, p = i / 45, path(i / 45)
        w = (.15 - .06 * t + .16 * math.exp(-t * 22)) * (1.06 if i % 2 else .96)
        rings.append([(p.x + w * math.cos(a), p.y + w * math.sin(a), p.z) for a in np.linspace(0, 2 * math.pi, 10, endpoint=False)])
    k.loft("bark", rings)
    top = path(1)
    for i in range(27):
        a, up = i * 2.39996, r.uniform(-.55, 1.15) if i > 5 else r.uniform(1.0, 1.35)
        long, bend = r.uniform(3.7, 4.8), r.uniform(1.25, 1.9)
        out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        p, pts = Vector(top), []
        for j in range(17):
            s = j / 16
            el = up - bend * s ** 1.25
            d = out * math.cos(el) + Vector((0, 0, math.sin(el)))
            pts.append((p.copy(), d))
            p = p + d * long / 16
        k.loft("rib", [[q + side * .022 * (1 - j / 18), q - side * .022 * (1 - j / 18), q - Vector((0, 0, .05 * (1 - j / 18)))] for j, (q, d) in enumerate(pts)])
        v, f = [], []
        for j in range(52):
            s = .10 + .90 * j / 51
            g = s * 15.99
            q0, d0 = pts[int(g)]
            q = q0.lerp(pts[int(g) + 1][0], g % 1)
            size = 1.05 * math.sin(math.pi * min(s * .86 + .13, 1)) ** .6 * r.uniform(.85, 1.1)
            for sg in (-1, 1):
                dirn = (side * sg * .78 + d0 * .62 + Vector((0, 0, -.30 - .35 * r.random()))).normalized()
                mid, end = q + dirn * size * .5, q + dirn * size + Vector((0, 0, -.24 * size))
                b, c = d0 * .042, len(v)
                v += [q - b, q + b, mid + b * .95, mid - b * .95, end]
                f += [(c, c + 1, c + 2, c + 3), (c + 3, c + 2, c + 4, c + 4)]
        k.add("frond", v, f)
    for i in range(9):
        a = i * 2.1
        k.lathe("nut", [(.15 * math.sin(t) + .001, .17 * -math.cos(t)) for t in np.linspace(0, math.pi, 8)], 10, move(top.x + .27 * math.cos(a), top.y + .27 * math.sin(a), top.z - .25 - .12 * (i % 3)))
    return k.build(mats, ("bark",), link=False)


def conifer(name, seed, mats, tall=16.0):
    r, k = random.Random(seed), Kit()
    k.lathe("bark", [(.32, 0), (.22, tall * .4), (.03, tall * .98)], 8)
    v, f = [], []
    for i in range(330):
        t = (i / 330) ** .85
        z, a = tall * (.10 + .89 * t), i * 2.39996 + r.random()
        long = (tall * .235 * (1 - t) ** .8 + .25) * r.uniform(.65, 1.1)
        out, side = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
        for j in range(9):
            s = (j + 1) / 9
            p = Vector((0, 0, z)) + out * long * s + Vector((0, 0, -.42 * long * s ** 1.6 + .12 * long * s))
            w = .34 * long * (1.08 - s) + .10
            for sg in (-1, 1):
                q, c = p + side * sg * w + out * .30 * w + Vector((0, 0, -.30 * w)), len(v)
                v += [p - out * .11 * long / 2, p + out * .11 * long / 2, q]
                f += [(c, c + 1, c + 2)]
    k.add("needle", v, f)
    return k.build(mats, (), link=False)


def tuft(name, seed, mat, blades=46, tall=.55, spread=.5, wide=.016):
    r, v, f = random.Random(seed), [], []
    for _ in range(blades):
        a, h, d = r.random() * 6.28, tall * r.uniform(.5, 1.15), r.random() ** .5 * spread
        x, y, b, c = d * math.cos(a), d * math.sin(a), r.uniform(.2, .75), len(v)
        o = Vector((math.cos(a + r.uniform(-1, 1)), math.sin(a + r.uniform(-1, 1)), 0))
        s = Vector((-o.y, o.x, 0)) * wide
        p = Vector((x, y, 0))
        for t in (0, .5, 1):
            q = p + o * b * h * t * t + Vector((0, 0, h * t * (1 - .25 * t * b)))
            v += [q - s * (1 - t * .92), q + s * (1 - t * .92)]
        f += [(c, c + 1, c + 3, c + 2), (c + 2, c + 3, c + 5, c + 4)]
    return mesh(name, v, f, mat, link=False)


def bush(name, seed, mat, leaves=1500, size=1.0, leafy=.17):
    r, v, f = random.Random(seed), [], []
    lumps = [(Vector((r.uniform(-.7, .7), r.uniform(-.7, .7), r.uniform(.25, .95))), r.uniform(.35, .68)) for _ in range(9)]
    for _ in range(leaves):
        c, rad = r.choice(lumps)
        d = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized()
        p = (c + d * rad * r.uniform(.82, 1.05)) * size
        a = Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1) - .5)).normalized() * leafy * r.uniform(.6, 1.2)
        b, i = a.cross(d).normalized() * leafy * .30, len(v)
        v += [p, p + a * .5 + b, p + a, p + a * .5 - b]
        f += [(i, i + 1, i + 2, i + 3)]
    return mesh(name, v, f, mat, link=False)


def boulder(name, seed, mat, detail=5):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=detail, radius=1)
    o = bpy.context.object
    me, r = o.data, random.Random(seed)
    v = np.empty(len(me.vertices) * 3)
    me.vertices.foreach_get("co", v)
    v = v.reshape(-1, 3)
    for _ in range(9):                                               # worn flat on a few sides
        d = np.array(Vector((r.gauss(0, 1), r.gauss(0, 1), r.gauss(0, 1))).normalized())
        cut, over = r.uniform(.62, .92), None
        over = np.maximum(v @ d - cut, 0)
        v = v - over[:, None] * d * .86
    s = r.random() * 50
    v = v * (1 + .10 * fbm(v[:, 0] * 1.3 + s, v[:, 1] * 1.3 + v[:, 2] * 1.7, 5)[:, None]) * (r.uniform(.9, 1.25), r.uniform(.8, 1.1), r.uniform(.66, .95))
    me.vertices.foreach_set("co", v.ravel())
    me.polygons.foreach_set("use_smooth", np.ones(len(me.polygons), bool))
    me.materials.clear()
    me.materials.append(mat)
    me.name = name
    bpy.data.objects.remove(o)
    return me


def scatter(meshes, spots, size, sink=0.0, tilt=.0):
    """spots: (x, y, z); one of the meshes at each, turned at random."""
    for x, y, z in spots:
        s, m = random.uniform(*size), random.choice(meshes)
        for me in m.values() if isinstance(m, dict) else (m,):
            put(me, (x, y, z - sink * s), (random.uniform(-tilt, tilt), random.uniform(-tilt, tilt), 0), s).rotation_euler.z = hash((round(x, 3), round(y, 3))) % 628 / 100


def fan(n, near, far, height, mid=None):
    """Places inside the picture, as dense near as far: x, y, the land's height there, and how far the river's middle is."""
    y = np.exp(rng.uniform(math.log(near), math.log(far), n))
    x = y * rng.uniform(-.72, .72, n)
    return [tuple(map(float, p)) for p in zip(x, y, height(x, y), np.abs(x - mid(y)) if mid else x)]


def patchy(x, y, size, seed):
    return grad(np.array([x / size]), np.array([y / size]), seed)[0]


# the four places ----------------------------------------------------------------------------------------------------------


def common():
    return {k: material(k, b) for k, b in {
        "gold": lambda n: solid(n, (.95, .62, .20), .28, Metallic=1.0), "wood": plain((.20, .115, .060), .75), "bark": stone((.30, .235, .175), (.15, .11, .08), 3, stain=False), "dark": plain((.022, .018, .018), .9),
        "glow": lamp((1, .46, .13), .95), "saffron": plain((.90, .27, .03)), "red": plain((.52, .035, .035)), "white": plain((.72, .68, .60)), "blue": plain((.045, .16, .34)), "green": plain((.05, .24, .13)), "pink": plain((.62, .12, .24)),
        "skin": plain((.20, .105, .062)), "cane": lambda n: solid(n, n.mix(n("TexWave", {"Vector": n.where(), "Scale": 5.5, "Distortion": 1.2}).outputs[0], (.42, .27, .12), (.21, .125, .055)), .85, n("TexWave", {"Vector": n.where(), "Scale": 5.5, "Distortion": 1.2}).outputs[0], .8, .05),
        "frond": leaf((.055, .12, .022), (.10, .16, .030), .32), "rib": plain((.24, .24, .07)), "nut": plain((.20, .22, .06)), "needle": leaf((.020, .058, .030), (.036, .082, .036), .16), "blade": leaf((.075, .135, .028), (.17, .19, .045), .4), "shrub": leaf((.040, .095, .020), (.085, .135, .030), .3),
        "trim": stone((.74, .60, .45), (.50, .37, .26), 1.3, stain=False)}.items()}


def himalaya():
    mats = common()
    mid = lambda y: .09 * y * step(120, 900, y) + 9 * np.sin(y / 75.) * (1 - step(200, 700, y))

    def height(x, y):
        d = np.abs(x - mid(y)) - (8.5 + 1.8 * grad(y / 21., y * 0 + .4, 5) + 1.3 * grad(x / 7, y / 7, 3))
        r = np.hypot(x, y)
        bank = np.clip(d, -4, 1e9) * .085 + step(0, 50, d) * 2.2 * fbm(x / 26, y / 26, 5, 11) + step(0, 9, d) * .30 * fbm(x / 2.7, y / 2.7, 5, 21)
        foot = step(40, 420, d) * (34 + 62 * worn(x / 330, y / 330, 8, 31)) * step(60, 700, r)
        side = np.where(x < mid(y), 1.0, .92)
        high = step(260, 1900, d) * step(900, 3300, r) * (190 + 640 * np.maximum(worn(x / 1500 + 3.3, y / 1500 + .9, 11, 43), 0) ** 1.25) * side
        return bank + foot + high - .25

    def land(n):
        g, p = n("NewGeometry"), n("SeparateXYZ", {0: n.where()})
        flat = n("SeparateXYZ", {0: g.outputs["Normal"]}).outputs[2]
        near, small = n.noise(.9, 9, .62), n.noise(.012, 10, .65)
        rock = n.mix(n.noise(.05, 9, .7), (.115, .105, .105), (.30, .27, .25))
        meadow = n.mix(n.ramp(near, (.35, 0.0), (.65, 1.0)), (.105, .125, .040), (.21, .165, .080))
        low = n.mix(n.ramp(n.math("ADD", flat, n.math("MULTIPLY", n.math("SUBTRACT", near, .5), .35)), (.70, 0.0), (.86, 1.0)), rock, meadow)
        pebbles = n("TexVoronoi", {"Vector": n.where(), "Scale": 3.6}).outputs[0]
        shore = n("MapRange", {0: n.math("ADD", p.outputs[2], n.math("MULTIPLY", near, .9)), 1: .55, 2: 1.25, 3: 1.0, 4: 0.0}).outputs[0]
        low = n.mix(shore, low, n.mix(pebbles, (.34, .31, .29), (.13, .12, .12)))
        line = n.math("ADD", p.outputs[2], n.math("MULTIPLY", n.math("SUBTRACT", small, .5), 260.0))
        cover = n.math("MULTIPLY", n("MapRange", {0: line, 1: 170.0, 2: 300.0}).outputs[0], n.ramp(n.math("ADD", flat, n.math("MULTIPLY", n.math("SUBTRACT", small, .5), .5)), (.42, 0.0), (.60, 1.0)))
        c = n.mix(cover, low, (.84, .87, .93))
        return solid(n, c, .86, n.math("ADD", near, n.math("MULTIPLY", pebbles, n.math("MULTIPLY", shore, .5))), .6, .14)
    ground(height, material("land", land), 5, 9000, 1300, 1300)
    water(material("river", river((.012, .050, .055), .95)))
    trees = [conifer(f"pine{i}", i, mats, 10 + 1.6 * i) for i in range(4)]
    spots = []
    for x, y, h, d in fan(4200, 58, 1100, height, mid):
        if d > 25 + 16 * random.random() and h < 190 and patchy(x, y, 46, 9) > -.10 - .0006 * y:
            spots.append((x, y, h))
    scatter(trees, spots[:2600], (.5, 1.2), .02)
    rocks = [boulder(f"rock{i}", i, material(f"rock{i}", stone((.36, .33, .31), (.15, .14, .14), 1.4)), 4) for i in range(6)]
    near = [p[:3] for p in fan(1500, 9, 160, height)]
    scatter(rocks, [p for p in near if -.15 < p[2] < 1.1], (.12, .95), .1, .4)
    scatter(rocks, [p for p in near if p[2] > 1.1][:60], (.4, 2.2), .25, .4)
    grass = [tuft(f"grass{i}", i, mats["blade"], 50, .42, .45) for i in range(5)]
    scatter(grass, [p[:3] for p in fan(9000, 8, 95, height) if p[2] > .75], (.6, 1.3))
    k = Kit()                                                        # a stone temple of the hills, with its flags
    tx, ty = -21, 62
    tz = at_height(height, tx, ty)
    k.box("grey", tx - 6, tx + 6.5, ty - 6, ty + 9, tz - 5, tz + .7)
    k.box("grey", tx - 6.4, tx + 6.9, ty - 6.4, ty + 9.4, tz - 5, tz + .25)
    shikhara(k, tx, ty + 3.5, tz + .7, 2.7, 10.5, "grey")
    k.box("grey", tx - 2.2, tx + 2.2, ty - 3.6, ty + 1.4, tz + .7, tz + 4)
    k.loft("wood", [[(tx - 2.9, ty - 4.3, tz + 3.9), (tx + 2.9, ty - 4.3, tz + 3.9), (tx + 2.9, ty + 1.6, tz + 3.9), (tx - 2.9, ty + 1.6, tz + 3.9)], [(tx - .1, ty - 4.3, tz + 5.7), (tx + .1, ty - 4.3, tz + 5.7), (tx + .1, ty + 1.6, tz + 5.7), (tx - .1, ty + 1.6, tz + 5.7)]])
    arch(k, "trim", move(tx, ty - 3.6, tz + .7), 1.7, 2.7, .14)
    arch(k, "glow", move(tx, ty - 3.6, tz + .7), 1.25, 2.4, .17)
    for px, py in ((tx + 1.6, ty - 5), (tx - 1.4, ty - 5.2), (tx + 4, ty - 3)):
        person(k, px, py, tz + .7, turn=random.random() * 6)
    a, b = Vector((tx + 5.5, ty - 4, tz + 5.5)), Vector((tx + 16, ty - 16, at_height(height, tx + 16, ty - 16) + 1.6))
    k.lathe("wood", [(.06, 0), (.05, 5)], 6, move(a.x, a.y, tz + .6))
    for i in range(24):
        t = (i + .5) / 24
        p, c = a.lerp(b, t) - Vector((0, 0, 1.6 * 4 * t * (1 - t))), ["blue", "white", "red", "green", "saffron"][i % 5]
        d = (b - a).normalized() * .27
        k.add(c, [p - d, p + d, p + d * .95 - Vector((.06, .02, .55)), p - d * .95 - Vector((.02, .07, .55))], [(0, 1, 2, 3)])
    mats["grey"] = material("grey", stone((.44, .41, .38), (.20, .185, .18), 1.2, 1.1, stain=False))
    k.build(mats)


def varanasi():
    mats = common()
    mats.update(stone=material("stone", stone((.66, .36, .23), (.36, .17, .11), 1.0, .9)), steps=material("steps", stone((.60, .47, .36), (.34, .25, .19), 1.0, .8)), sand=material("sand", stone((.62, .52, .41), (.42, .33, .25), .1, stain=False)),
                rose=material("rose", stone((.62, .30, .21), (.38, .16, .12), 1.0, 1.0)), ochre=material("ochre", stone((.80, .56, .28), (.50, .31, .15), 1.0, stain=False)), cream=material("cream", stone((.78, .69, .57), (.50, .41, .32), 1.0, stain=False)), indigo=material("indigo", stone((.30, .40, .50), (.17, .22, .30), 1.0, stain=False)))
    k, y, seg, tops = Kit(), 4.0, 0, []
    while y < 520:
        long, x, z = random.uniform(13, 24), -8.6 - random.uniform(0, 1.6) - .012 * max(0, y - 60), -.5
        for i in range(30):                                          # steps, with a landing after every ten
            run = 2.3 if i in (9, 19) else .46
            k.box("steps", x - run - .02, x, y, y + long, -3, z + .25)
            if i in (4, 9, 14, 19):
                tops.append((x - run / 2, y, long, z + .25, run))
            x, z = x - run, z + .25
        k.box("steps", -120, x, y, y + long, -3, z + .02)
        if seg % 2 == 0 and y > 20:                                             # an eight-sided bastion at the water
            bx, r, h = -10.6 - .012 * max(0, y - 60), random.uniform(1.7, 2.4), random.uniform(3.2, 5.2)
            at = move(bx - .5, y + long, 0, math.pi / 8)
            k.lathe("rose", [(r * 1.22, -2), (r * 1.05, .3), (r, 1.4), (r, h - .5), (r * 1.12, h - .4), (r * 1.12, h), (r * .99, h), (r * .99, h - .25)], 8, at)
            (chhatri if seg % 4 == 0 else parasol)(k, bx - .5, y + long, h - .25, 1.35)
        b = y + .4
        while b < y + long - 5:                                      # the houses above
            wide = random.uniform(6, 11)
            if y < 30 or 52 < y < 112:
                break
            palace(k, x - random.uniform(1.5, 3), b, z, random.uniform(7, 10), min(wide, y + long - b - .5), random.choice((2, 3, 3, 4)), random.choice(("rose", "ochre", "cream", "stone", "indigo", "cream")))
            b += wide + random.uniform(.3, 1.4)
        if y > 118 and seg % 3 == 1:
            shikhara(k, x - 13, y + long / 2, z + 3, random.uniform(2.3, 3.4), random.uniform(17, 24))
        y, seg = y + long, seg + 1
    z = 7.0
    for x, yy, w, tall in ((-29, 78, 4.0, 21), (-25, 64, 2.1, 10.5), (-34, 98, 4.0, 25), (-26, 95, 2.2, 12), (-27, 108, 2.6, 15), (-24.5, 54, 1.5, 7.5)):
        shikhara(k, x, yy, z, w, tall)
        if w > 2:
            k.box("stone", x - w * .85, x + w * 1.9, yy - w * .8, yy + w * .8, z, z + .24 * tall)
            chhatri(k, x + w * 1.5, yy, z + .24 * tall, w * .42)
            arch(k, "trim", move(x + w * .5, yy - w * .8, z), w * .7, .19 * tall, .16)
            arch(k, "glow", move(x + w * .5, yy - w * .8, z), w * .5, .165 * tall, .2)
    for x, yy, long, top, run in tops:
        for _ in range(3 if run > 1 else 1):
            if yy < 230 and random.random() < .75:
                person(k, x + random.uniform(-.1, .1) * run, yy + random.uniform(.5, long - .5), top, random.uniform(1.45, 1.72), random.random() * 6, random.random() < .4)
        if run > 1 and yy < 260 and random.random() < .7:
            parasol(k, x, yy + random.uniform(1, long - 1), top)
    paints = ["blue", "green", "wood", "red", "white", "wood"]
    for i in range(46):                                              # boats tied at the steps, nose to the bank
        yy = 15 + i * 3.1 + random.uniform(-.4, .4) + (i > 20) * (i - 20) * 1.2
        hull(k, random.choice(paints), move(-5.4 - .012 * max(0, yy - 60) + random.uniform(-.7, .5), yy, -.12, 1.57 + random.uniform(-.22, .22), random.uniform(.8, 1.12)), trim=random.choice(("white", "saffron", "wood")))
    for x, yy, t, s in ((.6, 31, .5, 1.0), (6.8, 58, -.35, 1.1), (1.5, 92, .7, 1.1), (15, 105, .3, 1.2), (21, 64, -.8, 1.0)):
        hull(k, random.choice(("wood", "blue", "green")), move(x, yy, -.12, t, s), trim="white")
        at = move(x, yy, 0, t, s)
        for j, sit in ((-2.6, False), (-.3, True), (.95, True), (1.9, True)):
            p = at @ Vector((random.uniform(-.2, .2), j, .32))
            person(k, p.x, p.y, p.z, turn=random.random() * 6, sits=sit)
        o1, o2 = at @ Vector((.2, -2.5, 1.35)), at @ Vector((2.5, -3.3, -.25))
        s1 = Vector((0, 0, .03))
        k.loft("wood", [[o1 - s1, o1 + s1, o1 + Vector((.03, .03, 0))], [o2 - s1, o2 + s1, o2 + Vector((.03, .03, 0))]])
    k.build(mats, ("skin",))
    far = lambda x, y: -1.2 + 2.1 * step(0, 60, x - 62 - .10 * y - 14 * fbm(x * 0, y / 90, 3)) + .35 * fbm(x / 30, y / 30, 5) + 5 * step(700, 2500, y) * (step(80, 900, x - .09 * y))
    ground(far, mats["sand"], 40, 6000, 500, 500)
    trees = [bush(f"tree{i}", i, mats["shrub"], 2600, 4.6, .55) for i in range(4)]
    scatter(trees, [(x, y, 0) for x, y in ((random.uniform(120, 460), random.uniform(330, 900)) for _ in range(170))], (.7, 1.5), .4)
    water(material("river", river((.030, .040, .040), .85)))


def hampi():
    mats = common()
    mid = lambda y: .085 * y * step(150, 900, y) + 7 * np.sin(y / 60. + .5) * (1 - step(150, 500, y))

    def height(x, y):
        d, r = np.abs(x - mid(y)) - (9 + 2.2 * grad(y / 19., y * 0, 5) + 1.2 * grad(x / 6, y / 6, 3)), np.hypot(x, y)
        bank = np.clip(d, -4, 40) * .055 + step(0, 26, d) * .9 * fbm(x / 21, y / 21, 5, 3) + step(0, 8, d) * .14 * fbm(x / 2, y / 2, 5, 13)
        hill = step(24, 120, d) * step(60, 230, r) * np.maximum(25 + 42 * fbm(x / 105 + .3, y / 105 + 5, 5, 61), 0)
        far = step(260, 1500, d) * step(700, 2200, r) * np.maximum(30 + 160 * fbm(x / 800, y / 800, 6, 71), 0)
        return bank + hill + far - .22

    def land(n):
        near, z = n.noise(.8, 9, .62), n("SeparateXYZ", {0: n.where()}).outputs[2]
        soil = n.mix(n.ramp(n.noise(.11, 6), (.4, 0.0), (.6, 1.0)), (.33, .205, .125), (.19, .175, .070))
        soil = n.mix(.5, soil, n.ramp(near, (.3, .22), (.7, .85)), "OVERLAY")
        wet = n("MapRange", {0: n.math("ADD", z, n.math("MULTIPLY", near, .4)), 1: .15, 2: .75, 3: 1.0, 4: 0.0}).outputs[0]
        return solid(n, n.mix(wet, soil, (.075, .058, .040)), .9, near, .6, .10)
    ground(height, material("land", land), 5, 7000, 1100, 1100)
    water(material("river", river((.026, .046, .044), .8)))
    granite = [material(f"granite{i}", stone(a, b, .9)) for i, (a, b) in enumerate((((.62, .46, .34), (.34, .235, .175)), ((.56, .40, .30), (.29, .20, .155)), ((.66, .50, .36), (.40, .28, .20))))]
    rocks = [boulder(f"rock{i}", i + 40, granite[i % 3], 5) for i in range(12)]
    spots = []
    for x, y, h, d in fan(16000, 26, 900, height):
        if h > 7 and random.random() < .55:
            spots.append((x, y, h + random.random() ** 3 * 3))
    scatter(rocks, spots[:5200], (1.3, 5.2), .12, .5)
    near = [p[:3] for p in fan(1500, 9, 230, height)]
    scatter(rocks, [p for p in near if -.2 < p[2] < .9 and abs(p[0]) > 5.5][:330], (.25, 1.5), .15, .4)
    scatter(rocks, [p for p in near if .9 < p[2] < 6 and not (-34 < p[0] < -9 and 26 < p[1] < 62)][:210], (.5, 3.3), .15, .4)
    grass = [tuft(f"grass{i}", i, mats["blade"], 50, .5, .5) for i in range(5)]
    scatter(grass, [(x, y, h) for x, y, h, d in fan(9500, 8, 120, height) if h > .45 and patchy(x, y, 9, 4) > -.12], (.6, 1.4))
    shrubs = [bush(f"shrub{i}", i, mats["shrub"], 1500, 1.5, .24) for i in range(4)]
    scatter(shrubs, [(x, y, h) for x, y, h, d in fan(700, 24, 420, height, mid) if d > 16 and not (-36 < x < -6 and y < 66)], (.4, 1.3), .15)
    palms = [palm_mesh(f"palm{i}", i, mats, 9 + i) for i in range(4)]
    scatter(palms, [(x, y, h) for x, y, h, d in fan(230, 40, 300, height, mid) if 13 < d < 48 and not (-40 < x < -8 and y < 80)], (.7, 1.05), .02)
    k = Kit()
    mats.update(stone=material("stone", stone((.60, .44, .32), (.31, .215, .155), 1.0, .7, stain=False)), plaster=material("plaster", stone((.82, .66, .46), (.52, .37, .24), 1.2, stain=False)))
    x0, y0 = -20.5, 34
    z0 = at_height(height, x0 + 4, y0 + 8) + .6                       # an open hall of carved pillars
    for i in range(3):
        k.box("stone", x0 - 5.5 - .4 * (2 - i), x0 + 6.5 + .4 * (2 - i), y0 - .4 * (2 - i), y0 + 19 + .4 * (2 - i), z0 - 4, z0 - .35 * (2 - i) + .1)
    for i in range(5):
        for j in range(7):
            at = move(x0 - 4.6 + i * 2.55, y0 + .9 + j * 2.85, z0 + .1)
            for a, b, w in ((0, .5, .40), (.5, 1.15, .27), (1.15, 1.6, .36), (1.6, 2.35, .25), (2.35, 2.7, .37), (2.7, 3.2, .27)):
                k.box("stone", -w, w, -w, w, a, b, at)
            k.box("stone", -.85, .85, -.32, .32, 3.2, 3.5, at)
            k.box("stone", -.32, .32, -.85, .85, 3.2, 3.5, at)
    k.box("stone", x0 - 5.6, x0 + 6.6, y0, y0 + 18.9, z0 + 3.6, z0 + 4.15)
    k.box("stone", x0 - 6.3, x0 + 7.3, y0 - .7, y0 + 19.6, z0 + 4.15, z0 + 4.4)
    for i in range(12):
        k.box("stone", x0 - 5.3 + i, x0 - 4.7 + i, y0 + .1, y0 + .6, z0 + 4.4, z0 + 5.0 + .25 * (i % 2))
    gx, gy = -30, 118                                                # the great gate tower
    gz, w, d, tall, tiers = at_height(height, gx, gy) - 1, 8.6, 6.2, 34, 10
    k.box("stone", gx - w, gx + w, gy - d, gy + d, gz - 4, gz + 9)
    arch(k, "dark", move(gx, gy - d, gz), 4.4, 7.4, .2)
    z = gz + 9
    for i in range(tiers):
        s, h = 1 - .62 * (i / tiers) ** .92, (tall / tiers) * (1.12 - .024 * i)
        a, b = w * s, d * s
        k.box("plaster", gx - a, gx + a, gy - b, gy + b, z, z + h * .74)
        k.box("plaster", gx - a * 1.055, gx + a * 1.055, gy - b * 1.07, gy + b * 1.07, z + h * .74, z + h * .86)
        k.box("plaster", gx - a * .98, gx + a * .98, gy - b * .98, gy + b * .98, z + h * .86, z + h)
        m = max(5, int(13 * s)) | 1
        for j in range(m):
            px = gx - a + (j + .5) * 2 * a / m
            mid_bay = j == m // 2
            k.box("dark" if mid_bay else "plaster", px - a / m * .56, px + a / m * .56, gy - b - (.12 if mid_bay else .42), gy - b, z + .08, z + h * (.60 if mid_bay else .56))
            k.lathe("plaster", [(a / m * .62 * math.cos(t), h * .56 + a / m * .8 * math.sin(t)) for t in np.linspace(0, 1.5, 6)], 10, move(px, gy - b - .2, z))
        for j in range(max(3, int(9 * s))):
            py = gy - b + (j + .5) * 2 * b / max(3, int(9 * s))
            k.box("plaster", gx + a, gx + a + .42, py - .34, py + .34, z + .08, z + h * .58)
        z += h
    top = w * .40
    t = np.linspace(0, math.pi, 15)
    k.loft("plaster", [[(gx + q, gy + 2.3 * math.cos(a), z + 2.9 * math.sin(a) ** .8) for a in t] for q in np.linspace(-top, top, 9)])
    for i in range(7):
        k.lathe("gold", [(.12, 0), (.26, .22), (.20, .55), (.05, .75), (.10, .9), (.01, 1.45)], 12, move(gx - top + .3 + i * (2 * top - .6) / 6, gy, z + 2.8))
    for x, y, s in ((-13, 26, 1), (-14.5, 27.5, 1), (-12.4, 31, 1)):
        person(k, x, y, at_height(height, x, y), turn=random.random() * 6)
    for x, y, r in ((.4, 30, 1.25), (4.4, 47, 1.25), (-3.6, 62, 1.25)):   # round basket boats
        k.lathe("cane", [(.2, -.12), (r * .8, -.10), (r, .2), (r * 1.05, .55), (r * 1.0, .58), (r * .93, .2), (r * .7, .0), (.1, -.03)], 40, move(x, y, 0))
        person(k, x + .3, y, .02, turn=2)
        person(k, x - .4, y + .2, .02, turn=1, sits=True)
        person(k, x, y - .5, .02, turn=1, sits=True)
    k.build(mats, ("skin",))


def kerala():
    mats = common()
    mid = lambda y: .09 * y * step(100, 700, y) + 5.5 * np.sin(y / 48. + .9) * (1 - step(120, 420, y))

    def height(x, y):
        d = np.abs(x - mid(y)) - (10.5 + 2.0 * grad(y / 17., y * 0, 5) + .9 * grad(x / 5, y / 5, 3) + .05 * np.minimum(y, 220))
        return -.7 + 1.25 * step(-.9, 1.5, d) + np.clip(d, 0, 60) * .012 + step(0, 5, d) * .16 * fbm(x / 4, y / 4, 5, 8) + step(700, 3000, np.hypot(x, y)) * step(300, 1500, d) * np.maximum(60 + 170 * fbm(x / 700, y / 700, 6, 31), 0)

    def land(n):
        near, z = n.noise(1.4, 8, .62), n("SeparateXYZ", {0: n.where()}).outputs[2]
        c = n.mix(near, (.055, .085, .020), (.155, .135, .055))
        wet = n("MapRange", {0: n.math("ADD", z, n.math("MULTIPLY", near, .3)), 1: .25, 2: .60, 3: 1.0, 4: 0.0}).outputs[0]
        return solid(n, n.mix(wet, c, (.050, .038, .024)), .9, near, .6, .08)
    ground(height, material("land", land), 5, 7000, 1000, 1000)
    water(material("river", river((.018, .046, .040), .62)))
    palms = [palm_mesh(f"palm{i}", i + 3, mats, 8.5 + 1.1 * i) for i in range(7)]
    spots = []
    for y in np.geomspace(20, 420, 36):                              # rows leaning over the water, then the groves behind
        for side in (-1, 1):
            y1 = float(y + random.uniform(-1.4, 1.4) * (1 + y / 70))
            x = float(mid(np.float64(y1))) + side * (12.2 + .05 * min(y1, 220) + random.uniform(0, 2.6))
            spots.append((x, y1, at_height(height, x, y1)))
    for i, (x, y, z) in enumerate(spots):
        side = 1 if x > float(mid(np.float64(y))) else -1
        for me in palms[i % 7].values():
            put(me, (x, y, z - .1), (0, 0, (math.pi if side > 0 else 0) + random.uniform(-.7, .7)), random.uniform(.8, 1.12))
    scatter(palms, [(x, y, h) for x, y, h, d in fan(300, 34, 520, height, mid) if d > 19 + .05 * min(y, 220)], (.7, 1.1), .01)
    grass = [tuft(f"grass{i}", i, mats["blade"], 60, .62, .5, .02) for i in range(6)]
    scatter(grass, [p[:3] for p in fan(16000, 8, 130, height) if p[2] > .12], (.55, 1.35))
    shrubs = [bush(f"shrub{i}", i, mats["shrub"], 2000, 1.35, .30) for i in range(6)]
    scatter(shrubs, [(x, y, h) for x, y, h, d in fan(1500, 16, 420, height, mid) if d > 12.5 + .05 * min(y, 220) + random.random() * 9], (.45, 1.6), .15)
    pads = [tuft(f"pad{i}", i, mats["shrub"], 70, .20, .8, .055) for i in range(4)]
    scatter(pads, [(x, y, -.02) for x, y, h, d in fan(2600, 12, 150, height) if -.42 < h < .02], (.5, 1.1))
    k = Kit()
    mats["tile"] = material("tile", stone((.50, .17, .085), (.27, .085, .05), 1.5, 2.6, stain=False))
    mats["wall"] = material("wall", stone((.82, .76, .64), (.58, .50, .40), 1.0, stain=False))
    for x, y, t, s in ((1.4, 47, .42, 1.0), (12.5, 104, -.25, 1.0)):   # houseboats: a long hull under a roof of woven cane
        at = move(x, y, -.1, t, s)
        hull(k, "wood", at, 21, 2.25, 1.5, .95, trim="wood")
        k.box("wood", -1.9, 1.9, -8, 7.6, .9, 1.02, at)
        k.box("cane", -1.72, 1.72, -3.6, 6.4, 1.0, 2.35, at)
        for a, b, w, h in ((-7.0, -3.2, 2.15, 1.42), (-3.6, 2.2, 2.05, 1.62), (1.8, 7.2, 2.15, 1.42)):
            t1 = np.linspace(0, math.pi, 19)
            shell = lambda q, e: [(e * w * math.cos(c), q, 2.25 + e * h * math.sin(c)) for c in t1]
            k.loft("cane", [shell(q, 1) for q in np.linspace(a, b, 12)] + [shell(q, .95) for q in np.linspace(b, a, 12)], at, closed=False, caps=False)
            for q in (a, b):
                k.loft("wood", [[(1.02 * w * math.cos(c), q + e, 2.25 + 1.03 * h * math.sin(c)) for e in (-.06, .06)] for c in t1], at, closed=False, caps=False)
        for sg in (-1, 1):
            for q in (-2.3, -.2, 1.9, 4.0):
                a, b = sorted((sg * 1.66, sg * 1.78))
                k.box("dark", a, b, q, q + 1.15, 1.35, 2.1, at)
                a, b = sorted((sg * 1.70, sg * 1.80))
                for e, f, g, h in ((q - .08, q + 1.23, 1.27, 1.35), (q - .08, q + 1.23, 2.1, 2.18), (q - .08, q, 1.27, 2.18), (q + 1.15, q + 1.23, 1.27, 2.18), (q + .54, q + .61, 1.3, 2.1)):
                    k.box("trim", a, b, e, f, g, h, at)
            for q in (-6.9, -5.6, -4.3):
                k.lathe("wood", [(.055, 1), (.055, 2.7)], 8, at @ Matrix.Translation((sg * 1.85, q, 0)))
            k.box("wood", sg * 1.85 - .04, sg * 1.85 + .04, -7.0, -3.6, 1.62, 1.70, at)
        k.box("glow", -.25, .25, -3.72, -3.62, 2.0, 2.35, at)
        for px, py, sit in ((.7, -5.2, True), (-.6, -4.8, True), (.2, -8.4, False)):
            p = at @ Vector((px, py, 1.02))
            person(k, p.x, p.y, p.z, turn=random.random() * 6, sits=sit)
    for x, y, t in ((-6.3, 24, .25), (9.4, 33, -.3), (-6.8, 73, .6)):
        hull(k, "wood", move(x, y, -.1, t, .85), 7.6, .62, .55, .42)
    for x, y, t in ((-21, 47, .3), (24, 74, -.25), (-25, 112, .2)):   # tiled houses among the palms
        z, at = at_height(height, x, y), None
        at = move(x, y, z, t)
        k.box("wall", -4, 4, -3, 3, -1, 2.9, at)
        for a, b, h, w in ((5.2, 4.2, 2.6, .8), (0, 0, 0, 0)):
            if a:
                k.loft("tile", [[(-a, -b, h), (a, -b, h), (a, b, h), (-a, b, h)], [(-a * w * .55, -.06, h + 2.5), (a * w * .55, -.06, h + 2.5), (a * w * .55, .06, h + 2.5), (-a * w * .55, .06, h + 2.5)]], at)
        for q in (-2.4, 2.4):
            k.box("dark", q - .5, q + .5, -3.06, -2.98, 1.0, 2.1, at)
        k.box("wood", -.55, .55, -3.08, -2.98, 0, 2.15, at)
        for q in (-4.6, -2.3, 2.3, 4.6):
            k.box("wood", q - .08, q + .08, -4.0, -3.84, -1, 2.6, at)
    k.build(mats, ("skin",))


# light, camera, film --------------------------------------------------------------------------------------------------------


def light():
    w = bpy.data.worlds.new("sky")
    bpy.context.scene.world = w
    w.use_nodes = True
    n = Nodes(w.node_tree)
    look = n("TexCoord").outputs["Generated"]
    sky = n("TexSky", sky_type="MULTIPLE_SCATTERING", sun_disc=False, sun_elevation=math.radians(5.5), sun_rotation=AZ, altitude=200.0, air_density=1.25, aerosol_density=2.0, ozone_density=2.4).outputs[0]
    base = n("Background", {0: n("HueSaturation", {"Saturation": 1.35, "Color": sky}).outputs[0], 1: LOOK["sky"]}).outputs[0]
    p = n("SeparateXYZ", {0: look})
    up = p.outputs[2]
    over = n.math("ADD", n.math("MAXIMUM", up, 0.0), .055)            # clouds on a flat layer, so they crowd at the horizon
    plane = n("CombineXYZ", {0: n.math("DIVIDE", p.outputs[0], over), 1: n.math("DIVIDE", p.outputs[1], over)}).outputs[0]
    cloud = lambda shift: n("TexNoise", {"Vector": n("Mapping", {0: plane, 1: (3.1 + PLACE * 7.7 + shift[0], 1.2 + shift[1], 0), 3: (.42, .17, 1)}).outputs[0], "Scale": 1.0, "Detail": 9, "Roughness": .58, "Distortion": .35}).outputs[0]
    here, there = cloud((0, 0)), cloud((-.02, -.10))
    dense = n.math("MULTIPLY", n.ramp(here, (.50, 0.0), (.74, 1.0)), n("MapRange", {0: up, 1: .02, 2: .12}).outputs[0])
    lit = n.math("ADD", n.math("MULTIPLY", n.math("SUBTRACT", here, there), 5.0), .45, True)
    toward = n.math("MAXIMUM", n("VectorMath", {0: look, 1: tuple(SUN)}, operation="DOT_PRODUCT").outputs["Value"], 0.0)
    warm = n.mix(n.math("POWER", toward, 5.0), (.70, .36, .40), (1.5, .66, .28))
    puffs = n("Emission", {0: n.mix(lit, (.20, .19, .32), warm), 1: .72}).outputs[0]
    seen = n("MixShader", {0: n.math("MULTIPLY", dense, .80), 1: base, 2: puffs}).outputs[0]
    halo = n.math("ADD", n.math("MULTIPLY", n.math("POWER", toward, 26.0), .34), n.math("MULTIPLY", n.math("POWER", toward, 420.0), .95))
    disc = n("MapRange", {0: toward, 1: math.cos(math.radians(1.28)), 2: math.cos(math.radians(1.12)), 3: 0.0, 4: 26.0}).outputs[0]
    glow = n("Emission", {0: (1, .56, .22, 1), 1: n.math("ADD", halo, disc)}).outputs[0]
    n("OutputWorld", {0: n("AddShader", {0: seen, 1: glow}).outputs[0]})
    s = bpy.data.lights.new("sun", "SUN")
    s.energy, s.color, s.angle = LOOK["key"], LOOK["color"], math.radians(1.6)
    a, e = map(math.radians, LOOK["key_at"])
    o = bpy.data.objects.new("sun", s)
    o.rotation_euler = Vector((-math.sin(a) * math.cos(e), -math.cos(a) * math.cos(e), -math.sin(e))).to_track_quat("-Z", "Y").to_euler()
    bpy.context.scene.collection.objects.link(o)


def film():
    s = bpy.context.scene
    c = bpy.data.cameras.new("cam")
    c.lens, c.shift_y, c.clip_end = 30, .048, 20000
    o = bpy.data.objects.new("cam", c)
    s.collection.objects.link(o)
    s.camera, s.frame_start, s.frame_end = o, 0, FRAMES - 1
    for f in range(FRAMES):
        t = (1 - math.cos(math.pi * f / (FRAMES - 1))) / 2
        o.location, o.rotation_euler = (.9 - .8 * t, -1.5 + 4.2 * t, 2.7 + .55 * t), (math.pi / 2, 0, math.radians(.5 - 1.0 * t) * .5)
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
    s.render.engine = "CYCLES"
    p = bpy.context.preferences.addons["cycles"].preferences
    p.compute_device_type = "OPTIX"
    p.get_devices()
    for d in p.devices:
        d.use = d.type == "OPTIX"
    y = s.cycles
    y.device, y.samples, y.use_adaptive_sampling, y.adaptive_threshold = "GPU", 48, True, .03
    y.use_denoising, y.denoiser, y.denoising_input_passes = True, "OPTIX", "RGB_ALBEDO_NORMAL"
    y.max_bounces, y.diffuse_bounces, y.glossy_bounces, y.transmission_bounces, y.transparent_max_bounces = 5, 2, 3, 2, 4
    y.caustics_reflective = y.caustics_refractive = False
    y.sample_clamp_indirect = 4
    r = s.render
    r.use_persistent_data, r.resolution_x, r.resolution_y, r.resolution_percentage = True, WIDTH, WIDTH * 9 // 16, 100
    r.image_settings.file_format, r.image_settings.quality = "JPEG", 96
    s.view_settings.view_transform, s.view_settings.look, s.view_settings.exposure = "AgX", "AgX - Medium High Contrast", .42
    for f in range(FIRST, LAST + 1):
        s.frame_set(f)
        r.filepath = f"{OUT}/{f:04d}.jpg"
        bpy.ops.render.render(write_still=True)


bpy.ops.wm.read_factory_settings(use_empty=True)
bpy.context.preferences.filepaths.use_scripts_auto_execute = True
light()
(himalaya, varanasi, hampi, kerala)[PLACE]()
film()
