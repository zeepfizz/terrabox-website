"""Previz 3D de «Tu primera compra» (guion 2): 4 planos, 12 s a 24 fps.

  blender -b --python primera_compra.py -- <carpeta_salida> [claves|animatica]

claves     = primer y último fotograma de cada plano a 1280x720 (entrada para los modelos de video)
animatica  = los 288 fotogramas a 640x360
Guarda también primera_compra.blend para abrirlo y ajustar cámaras o luces.
"""
import bmesh, bpy, math, random, sys
from pathlib import Path
from mathutils import Vector

args = sys.argv[sys.argv.index('--') + 1:]
OUT, MODE = Path(args[0]).resolve(), (args[1] if len(args) > 1 else 'claves')
OUT.mkdir(parents=True, exist_ok=True)
random.seed(7)
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
SHOTS = [('P1_compra', 1, 72), ('P2_miami', 73, 144), ('P3_vuelo', 145, 216), ('P4_puerta', 217, 288)]
sc.frame_start, sc.frame_end, sc.render.fps = 1, 288, 24


def mat(name, hexa, rough=.75, emit=0):
    m = bpy.data.materials.get(name)
    if m: return m
    m = bpy.data.materials.new(name); m.use_nodes = True
    c = [int(hexa[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    c = [x / 12.92 if x <= .04045 else ((x + .055) / 1.055) ** 2.4 for x in c] + [1]
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value, b.inputs['Roughness'].default_value = c, rough
    if emit:
        b.inputs['Emission Color'].default_value, b.inputs['Emission Strength'].default_value = c, emit
    return m


KRAFT, CYAN, NAVY = mat('kraft', 'c8945a', .9), mat('cian', '4dd1f3', .4), mat('navy', '15369c', .5)
WHITE, WOOD, CREAM = mat('blanco', 'f7f4ee'), mat('madera', '86684e', .6), mat('crema', 'ead9c3')
BRICK, TURQ, GREEN = mat('ladrillo', 'a66a50', .9), mat('turquesa', '2f8f8c', .55), mat('hoja', '4f7d3a')
PINK, STEEL, DARK = mat('flor', 'd8407f'), mat('acero', '8f9aa6', .35), mat('oscuro', '22242b', .4)


def mesh(build, loc, m, rot=(0, 0, 0), scale=(1, 1, 1), parent=None):
    """Objeto desde bmesh, sin bpy.ops: con cientos de piezas los operadores tardan minutos."""
    bm = bmesh.new(); build(bm)
    me = bpy.data.meshes.new('m'); bm.to_mesh(me); bm.free(); me.materials.append(m)
    o = bpy.data.objects.new('pieza', me); o.location, o.rotation_euler, o.scale, o.parent = loc, rot, scale, parent
    sc.collection.objects.link(o)
    return o


def cube(loc, size, m, bevel=.01, rot=(0, 0, 0), parent=None):
    o = mesh(lambda bm: (bmesh.ops.create_cube(bm, size=1), bmesh.ops.scale(bm, vec=size, verts=bm.verts)), loc, m, rot, parent=parent)
    if bevel:
        b = o.modifiers.new('b', 'BEVEL'); b.width, b.segments = bevel, 3
    return o


def smooth(bm):
    for f in bm.faces: f.smooth = len(f.verts) <= 4


def ball(loc, r, m, scale=(1, 1, 1), parent=None):
    return mesh(lambda bm: (bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=12, radius=r), smooth(bm)), loc, m, scale=scale, parent=parent)


def cyl(loc, r, h, m, rot=(0, 0, 0), parent=None):
    return mesh(lambda bm: (bmesh.ops.create_cone(bm, cap_ends=True, segments=48, radius1=r, radius2=r, depth=h), smooth(bm)), loc, m, rot, parent=parent)


def text(body, loc, size, m, rot, parent=None, align='LEFT'):
    c = bpy.data.curves.new(body, 'FONT'); c.body, c.size, c.align_x = body, size, align
    o = bpy.data.objects.new(body, c); o.location, o.rotation_euler = loc, rot
    c.materials.append(m); sc.collection.objects.link(o); o.parent = parent
    return o


def empty(loc):
    o = bpy.data.objects.new('grupo', None); o.location = loc; sc.collection.objects.link(o); return o


def carton(loc, s=(.5, .36, .34), rot=0):
    """La caja TerraBox: kraft, cinta cian, etiqueta TB-300 y corazón. Origen en la base."""
    g = empty(loc); g.rotation_euler.z = rot; x, y, z = s
    cube((0, 0, z / 2), s, KRAFT, .008, parent=g)
    cube((0, 0, z / 2), (x * .13, y + .004, z + .004), CYAN, 0, parent=g)
    cube((x * .29, -y / 2 - .002, z * .62), (x * .3, .003, z * .24), WHITE, 0, parent=g)
    text('TB-300', (x * .29, -y / 2 - .0045, z * .57), z * .12, NAVY, (math.pi / 2, 0, 0), g, 'CENTER')
    return g


def key(o, prop, frame, value):
    setattr(o, prop, value); o.keyframe_insert(prop, frame=frame)


def light(loc, target, size, watts, color):
    d = bpy.data.lights.new('area', 'AREA'); d.size, d.energy, d.color = size, watts, color
    o = bpy.data.objects.new('area', d); o.location = loc; sc.collection.objects.link(o)
    o.rotation_euler = (Vector(target) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()


def camera(name, start, end, a, b, target, lens, fstop):
    d = bpy.data.cameras.new(name); d.lens = lens
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    d.dof.use_dof, d.dof.aperture_fstop = True, fstop
    d.dof.focus_distance = (Vector(target) - Vector(b)).length
    for f, p in ((start, a), (end, b)):
        o.location = p; o.rotation_euler = (Vector(target) - Vector(p)).to_track_quat('-Z', 'Y').to_euler()
        o.keyframe_insert('location', frame=f); o.keyframe_insert('rotation_euler', frame=f)
    sc.timeline_markers.new(name, frame=start).camera = o
    return o


WARM, SUN = (1, .82, .62), (1, .7, .45)

# P1 · La compra: portátil, café y la dirección que se escribe sola -------------------------
cube((0, .3, -.03), (2.4, 1.4, .06), WOOD); cube((0, 1.6, .8), (6, .1, 4), CREAM, 0)
cube((0, .1, .012), (.62, .42, .02), STEEL, .008)
cube((0, .06, .024), (.52, .2, .004), DARK, .002)
scr = empty((0, .31, .02)); scr.rotation_euler.x = math.radians(-14)
cube((0, 0, .21), (.62, .014, .42), STEEL, .006, parent=scr); cube((0, -.009, .21), (.58, .004, .37), WHITE, 0, parent=scr)
up = (math.pi / 2, 0, 0)
text('Dirección de envío', (-.25, -.013, .33), .038, NAVY, up, scr)
for i, line in enumerate(('Tu nombre TB-300', 'Miami, FL')):
    z = .25 - i * .085
    cube((0, -.011, z), (.5, .002, .062), CREAM, 0, parent=scr)
    full = text(line, (-.23, -.0135, z - .013), .036, DARK, up, scr)
    for k in range(len(line)):                       # una letra cada 2 fotogramas
        t = full if k == len(line) - 1 else text(line[:k + 1], full.location, .036, DARK, up, scr)
        f0 = 10 + i * 36 + k * 2
        key(t, 'hide_render', 1, True); key(t, 'hide_render', f0, False)
        if t is not full: key(t, 'hide_render', f0 + 2, True)
cube((0, -.012, .065), (.24, .003, .05), CYAN, 0, parent=scr); text('Pagar', (0, -.0145, .053), .034, NAVY, up, scr, 'CENTER')
cyl((.55, .12, .05), .05, .1, NAVY); cyl((.55, .12, .099), .043, .004, WOOD)
cyl((-.68, .45, .09), .09, .18, TURQ)
for k in range(9):
    a = k * .7; ball((-.68 + .1 * math.cos(a), .45 + .1 * math.sin(a), .27 + .03 * (k % 3)), .07, GREEN, (.5, 1, 1.2))
light((-2, -1, 1.8), (0, .2, .1), 1.2, 55, WARM); light((1.8, -1.2, 1.4), (0, .2, .2), 1.5, 14, (.8, .9, 1))
camera('P1_compra', 1, 72, (.42, -1.25, .55), (.12, -.92, .36), (.02, .28, .2), 45, 4)

# P2 · Miami: tres compras entran en una caja -------------------------------------------------
X = 20
cube((X, 2, -.03), (12, 12, .06), mat('piso', 'b9b4ab', .5), 0); cube((X, 5, 2), (12, .1, 5), CREAM, 0)
for sx in (-2.4, 0, 2.4):
    for z in (.5, 1.25, 2.0):
        cube((X + sx, 3, z), (2.1, .7, .05), WOOD)
        for k in range(4):
            h = random.uniform(.25, .5); cube((X + sx - .75 + k * .5, 3, z + .025 + h / 2), (.36, .45, h), random.choice((KRAFT, KRAFT, CREAM, NAVY)), .01)
    for px in (-1.05, 1.05): cube((X + sx + px, 3, 1.3), (.06, .7, 2.6), NAVY)
cube((X, 0, .72), (2.2, .9, .06), WOOD); [cube((X + a, b, .35), (.07, .07, .7), NAVY) for a in (-1, 1) for b in (-.35, .35)]
T = .75; bx, by, bz, w = .62, .46, .38, .012
for loc, size in (((0, 0, w / 2), (bx, by, w)), ((0, -by / 2, bz / 2), (bx, w, bz)), ((0, by / 2, bz / 2), (bx, w, bz)),
                  ((-bx / 2, 0, bz / 2), (w, by, bz)), ((bx / 2, 0, bz / 2), (w, by, bz))):
    cube((X + loc[0], loc[1], T + loc[2]), size, KRAFT, .002)
for side in (-1, 1):                                   # solapas que cierran al final
    p = empty((X, side * by / 2, T + bz)); cube((0, side * by / 4, 0), (bx, by / 2, .01), KRAFT, .002, parent=p)
    cube((0, side * by / 4, -.007), (bx * .13, by / 2, .003), CYAN, 0, parent=p)
    p.rotation_euler.x = side * math.radians(-60); p.keyframe_insert('rotation_euler', frame=118)
    p.rotation_euler.x = side * math.radians(180); p.keyframe_insert('rotation_euler', frame=140)
cube((X + .18, -by / 2 - .008, T + .23), (.19, .003, .09), WHITE, 0)
text('TB-300', (X + .18, -by / 2 - .011, T + .213), .05, NAVY, up, None, 'CENTER')
for k, (dx, size, m) in enumerate(((-.17, (.2, .3, .2), NAVY), (.03, (.17, .3, .26), WHITE), (.2, (.13, .28, .16), CYAN))):
    o = cube((0, 0, 0), size, m, .012); f = 76 + k * 12; z1 = T + .02 + size[2] / 2
    key(o, 'location', f, (X + dx * 3.6 - .1, -.02, T + 1.0)); key(o, 'location', f + 9, (X + dx, 0, T + .75)); key(o, 'location', f + 17, (X + dx, 0, z1))
light((X - 2.5, -2.5, 3.2), (X, 0, .9), 2, 190, WARM); light((X + 3, -1, 3), (X, 2.5, 1), 2.5, 150, (1, .93, .84))
camera('P2_miami', 73, 144, (X + .9, -2.5, 1.85), (X + .55, -1.95, 1.6), (X, 0, 1.0), 40, 4)

# P3 · El vuelo: avión sin marca sobre nubes al atardecer --------------------------------------
X = 60
pl = empty((X, 0, 30))
ball((0, 0, 0), .5, WHITE, (5, 1, 1), pl); cube((.2, 0, -.12), (.95, 6.4, .07), WHITE, .03, parent=pl)
cube((-2.05, 0, .1), (.5, 2, .05), WHITE, .02, parent=pl); cube((-2.05, 0, .62), (.6, .06, 1), CYAN, .02, parent=pl)
for s in (-1, 1):
    cyl((.45, s * 1.4, -.33), .17, .6, NAVY, (0, math.pi / 2, 0), pl)
    for k in range(9): ball((1.2 - k * .32, s * .47, .14), .05, DARK, (1, .3, 1.2), pl)
key(pl, 'location', 145, (X - 1.9, 0, 30)); key(pl, 'location', 216, (X + .5, 0, 30.3))
pl.rotation_euler = (math.radians(7), math.radians(-5), 0)
cube((X, 60, 30), (160, .1, 90), mat('cielo', '9fcbe6', 1, .9), 0)
cloud = mat('nube', 'fbe6d3', 1)
for k in range(46):
    cx, cy = X + random.uniform(-16, 16), random.uniform(-3, 24)
    for j in range(5): ball((cx + random.uniform(-1.6, 1.6), cy + random.uniform(-.8, .8), 26.6 + random.uniform(-.3, .5)), random.uniform(.7, 1.4), cloud, (1.3, 1, .7))
light((X - 7, -7, 35), (X, 0, 30), 4, 1500, SUN); light((X + 6, -8, 31), (X, 0, 30), 5, 500, (.8, .87, 1))
light((X, 12, 38), (X, 10, 26), 12, 3000, SUN)
camera('P3_vuelo', 145, 216, (X + 3.0, -10.2, 31.5), (X + 2.2, -9.4, 31.2), (X, 0, 30.1), 38, 8)

# P4 · La puerta en Colombia: se abre y la luz de la casa cae sobre la caja --------------------
X = 100
cube((X, .5, -.05), (9, 6, .1), mat('anden', 'c9b9a3', .9), 0); cube((X, 1.05, .06), (1.9, .9, .12), CREAM)
for row in range(24):
    for col in range(-14, 15):
        x = col * .3 + (row % 2) * .15
        if abs(x) < .72 and row * .14 < 2.5: continue
        cube((X + x, 1.6, .07 + row * .14), (.285, .16, .125), BRICK, .008)
for x in (-.62, .62): cube((X + x, 1.55, 1.25), (.13, .24, 2.3), WHITE)
cube((X, 1.55, 2.42), (1.37, .24, .13), WHITE)
cube((X, 4.2, 1.5), (4, .1, 3), mat('sala', 'f0c58d', .9), 0); cube((X, 3, .1), (4, 3, .04), WOOD, 0)
hinge = empty((X - .55, 1.55, .12)); cube((.55, 0, 1.12), (1.09, .06, 2.24), TURQ, .01, parent=hinge)
for z in (.62, 1.62): cube((.55, -.035, z), (.72, .03, .78), TURQ, .015, parent=hinge)
ball((.98, -.07, 1.08), .035, mat('laton', 'c99a3c', .25), parent=hinge)
hinge.rotation_euler.z = 0; hinge.keyframe_insert('rotation_euler', frame=232)
hinge.rotation_euler.z = math.radians(82); hinge.keyframe_insert('rotation_euler', frame=274)
carton((X + .12, .95, .12), (.56, .42, .38), math.radians(-14))
for px in (-1.15, 1.2):
    cyl((X + px, 1.15, .2), .19, .4, BRICK)
    for k in range(60):
        a, r = random.uniform(0, 6.28), random.uniform(0, .32); ball((X + px + r * math.cos(a), 1.15 + r * math.sin(a), .5 + random.uniform(0, .65)), random.uniform(.05, .09), PINK if k % 3 else GREEN)
light((X - 3, -2.5, 3.2), (X, 1.2, .8), 1.6, 210, SUN); light((X + 3, -2, 2.5), (X, 1.2, 1), 2.5, 50, (.8, .88, 1))
light((X, 3.6, 2.3), (X, 1, .3), 1, 170, (1, .72, .4))
camera('P4_puerta', 217, 288, (X + 1.0, -3.4, 1.35), (X + .55, -2.3, 1.05), (X, 1.2, .95), 35, 4)

# Mundo, motor y salida ----------------------------------------------------------------------
wd = bpy.data.worlds.new('cielo'); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes.get('Background') or wd.node_tree.nodes.new('ShaderNodeBackground')
bg.inputs[0].default_value, bg.inputs[1].default_value = (.95, .62, .42, 1), .55
r = sc.render
r.engine = 'BLENDER_EEVEE'; sc.eevee.taa_render_samples = 48
if hasattr(sc.eevee, 'use_raytracing'): sc.eevee.use_raytracing = True
sc.view_settings.view_transform = 'AgX'
try: sc.view_settings.look = 'AgX - Medium High Contrast'
except TypeError: pass
r.image_settings.file_format, r.image_settings.quality = 'JPEG', 92
r.resolution_x, r.resolution_y = (1280, 720) if MODE == 'claves' else (640, 360)
sc.frame_set(1); sc.camera = bpy.data.objects['P1_compra']
bpy.ops.wm.save_as_mainfile(filepath=str(OUT / 'primera_compra.blend'))
if MODE == 'claves':
    for name, a, b in SHOTS:
        for tag, f in (('inicio', a), ('fin', b)):
            sc.frame_set(f); sc.camera = bpy.data.objects[name]
            r.filepath = str(OUT / f'{name}_{tag}.jpg'); bpy.ops.render.render(write_still=True)
else:
    sc.eevee.taa_render_samples = 16
    r.filepath = str(OUT / 'anim_####'); bpy.ops.render.render(animation=True)
print('LISTO', OUT)
