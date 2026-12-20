# TwinLab 3 kW motor, detailed pass. Run inside Blender: exec(open(path).read())
# CAD frame (mm): z = shaft axis, y = up, x = side, base top at y=0. Scaled by K and mapped to Blender Z-up.
# Blender X = shaft axis, Y = side, Z = up. glTF export turns that into Y-up with the shaft on X.
import bpy, bmesh, math
from mathutils import Vector, Matrix

K = 0.003
import os
OUT = os.environ.get("TWINLAB_MODEL_OUT", "D:/TwinLab/assets/models-detailed/") + "motor.glb"

def P(x, y, z): return Vector(((z - 240) * K, x * K, (y + 24) * K))
AX = lambda z: P(0, 100, z)                      # point on the shaft axis

# ---- clean scene -------------------------------------------------------------------
for o in list(bpy.data.objects): bpy.data.objects.remove(o, do_unlink=True)
for coll in (bpy.data.meshes, bpy.data.materials, bpy.data.actions):
    for d in list(coll): coll.remove(d)

PAINT = {  # neutral twin paint (DESIGN.md: only status is dyed)
    'base': 0x7B889C, 'housing': 0xAAB6C8, 'terminal': 0xC6CFDB, 'bearing_de': 0x6B7A90, 'bearing_nde': 0x6B7A90,
    'cowl': 0x8D9AAF, 'fan': 0x55627A, 'shaft': 0x8A93A3, 'coupling': 0x55627A, 'nameplate': 0xE4E9F0, 'fasteners': 0x3B4659,
}
def lin(c): c /= 255; return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def make_mat(name, hexv):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (lin(hexv >> 16 & 255), lin(hexv >> 8 & 255), lin(hexv & 255), 1)
    b.inputs['Metallic'].default_value = 0.35; b.inputs['Roughness'].default_value = 0.55
    return m

BM = {}
def bm_of(part):
    if part not in BM: BM[part] = bmesh.new()
    return BM[part]

# ---- primitives (all dimensions in CAD mm) -----------------------------------------
def T(v): return Matrix.Translation(v)
RY90 = Matrix.Rotation(math.radians(90), 4, 'Y')   # local Z -> Blender X (shaft axis)
RX90 = Matrix.Rotation(math.radians(90), 4, 'X')   # local Z -> Blender Y (side)

def cyl_z(part, cx, cy, z0, r, length, r2=None, seg=64, caps=True):
    """cylinder / frustum along the shaft axis, from z0 to z0+length"""
    bm = bm_of(part)
    bmesh.ops.create_cone(bm, cap_ends=caps, cap_tris=False, segments=seg, radius1=r * K, radius2=(r if r2 is None else r2) * K,
                          depth=length * K, matrix=T(P(cx, cy, z0 + length / 2)) @ RY90)
def cyl_y(part, cx, y0, cz, r, h, seg=32):
    """vertical cylinder from y0 up to y0+h"""
    bmesh.ops.create_cone(bm_of(part), cap_ends=True, cap_tris=False, segments=seg, radius1=r * K, radius2=r * K, depth=h * K, matrix=T(P(cx, y0 + h / 2, cz)))
def cyl_x(part, x0, cy, cz, r, length, seg=32):
    """sideways cylinder along CAD x, from x0 to x0+length"""
    bmesh.ops.create_cone(bm_of(part), cap_ends=True, cap_tris=False, segments=seg, radius1=r * K, radius2=r * K, depth=length * K, matrix=T(P(x0 + length / 2, cy, cz)) @ RX90)
def box(part, cx, cy, cz, dx, dy, dz, bevel=1.2):
    """box centred at CAD (cx,cy,cz), sizes along CAD x,y,z"""
    bm = bm_of(part)
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=T(P(cx, cy, cz)) @ Matrix.Diagonal((dz * K, dx * K, dy * K, 1)))
    if bevel:
        edges = {e for v in r['verts'] for e in v.link_edges}
        bmesh.ops.bevel(bm, geom=list(edges), offset=bevel * K, segments=2, profile=0.5, affect='EDGES')
def torus(part, centre, R, r, rot, seg=40, tube=12):
    """ring; local axis Z, rotated by rot"""
    bm = bm_of(part); vs = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; row = []
        for j in range(tube):
            b = 2 * math.pi * j / tube
            row.append(bm.verts.new(T(centre) @ rot @ Vector(((R + r * math.cos(b)) * math.cos(a) * K, (R + r * math.cos(b)) * math.sin(a) * K, r * math.sin(b) * K))))
        vs.append(row)
    for i in range(seg):
        for j in range(tube):
            bm.faces.new((vs[i][j], vs[(i + 1) % seg][j], vs[(i + 1) % seg][(j + 1) % tube], vs[i][(j + 1) % tube]))
def radial_box(part, z_mid, r_mid, ang_deg, along, tang, radial, pitch_deg=0):
    """box on a radius around the shaft axis: thickness `along` the axis, `tang` tangentially, `radial` outwards"""
    bm = bm_of(part)
    m = T(AX(z_mid)) @ Matrix.Rotation(math.radians(ang_deg), 4, 'X') @ T(Vector((0, 0, r_mid * K))) @ Matrix.Rotation(math.radians(pitch_deg), 4, 'Z') @ Matrix.Diagonal((along * K, tang * K, radial * K, 1))
    bmesh.ops.create_cube(bm, size=1.0, matrix=m)

# ---- base ---------------------------------------------------------------------------
box('base', 0, -12, 240, 340, 24, 640, bevel=2.5)
for sx in (-145, 145):
    for z in (-50, 530):
        cyl_y('fasteners', sx, 0, z, 10, 8, 6); cyl_y('fasteners', sx, 0, z, 6, 3, 24)   # anchor bolt head
for z in (110, 270):       # raised machined pads under the feet
    box('base', 0, 2, z, 200, 4, 110, bevel=1)

# ---- housing: frame, longitudinal fins, feet, lifting eye ---------------------------
cyl_z('housing', 0, 100, 40, 95, 300)
for i in range(30):
    a = i * 12
    if min(a, 360 - a) <= 26 or abs(a - 270) <= 16: continue   # leave room for the terminal box (top) and the nameplate (side)
    radial_box('housing', 190, 95 + 7, a, 270, 4.5, 16, 0)
for z in (105, 275):       # feet
    box('housing', 0, 11, z, 190, 22, 78, bevel=2)
    for sx in (-72, 72):
        for dz in (-24, 24):
            cyl_y('fasteners', sx, 22, z + dz, 7, 6, 6)
box('housing', 0, 205, 190, 22, 16, 26, bevel=3)       # lifting eye boss
torus('housing', P(0, 217, 190), 9, 3.2, RX90.to_4x4() if False else Matrix.Rotation(math.radians(90), 4, 'Y'), seg=28, tube=10)
# nameplate saddle + plate
box('housing', 91, 100, 190, 8, 52, 96, bevel=1.5)
box('nameplate', 95.5, 100, 190, 2, 40, 82, bevel=0.6)

# ---- terminal box -------------------------------------------------------------------
box('terminal', 0, 219, 175, 84, 58, 90, bevel=3)
box('terminal', 0, 253, 175, 96, 10, 102, bevel=2.5)
for sx in (-38, 38):
    for dz in (-40, 40):
        cyl_y('fasteners', sx, 258, 175 + dz, 5, 5, 6)
cyl_x('terminal', 42, 222, 175, 14, 14); cyl_x('terminal', 56, 222, 175, 9, 30)      # cable gland + conduit stub
cyl_x('terminal', -56, 222, 175, 14, 14)

# ---- end shields --------------------------------------------------------------------
cyl_z('bearing_de', 0, 100, 340, 90, 36)
cyl_z('bearing_de', 0, 100, 340, 93, 6)                  # rim
cyl_z('bearing_de', 0, 100, 376, 52, 12)
cyl_z('bearing_de', 0, 100, 388, 34, 8)                  # bearing cap
for i in range(8):
    a = math.radians(i * 45 + 22.5); cyl_z('fasteners', 78 * math.cos(a), 100 + 78 * math.sin(a), 376, 5, 5, seg=6)
cyl_z('bearing_nde', 0, 100, 4, 90, 36)
cyl_z('bearing_nde', 0, 100, 34, 93, 6)
for i in range(8):
    a = math.radians(i * 45 + 22.5); cyl_z('fasteners', 78 * math.cos(a), 100 + 78 * math.sin(a), -1, 5, 5, seg=6)

# ---- fan cowl with open grille, fan inside ------------------------------------------
cyl_z('cowl', 0, 100, -60, 92, 64, seg=64, caps=False)    # tube; thickened below with a solidify
for rr in (28, 54, 80):
    torus('cowl', AX(-58), rr, 2.4, RY90, seg=48, tube=8)
for i in range(8):
    radial_box('cowl', -58, 52, i * 45 + 10, 4, 5, 82, 0)
cyl_z('cowl', 0, 100, -66, 16, 8)                        # grille centre cap
cyl_z('fan', 0, 100, -42, 22, 34)
for i in range(9):
    radial_box('fan', -25, 22 + 30, i * 40, 3.5, 30, 62, 28)

# ---- shaft + coupling (spin together with the fan) ----------------------------------
cyl_z('shaft', 0, 100, 392, 17, 125)
box('shaft', 0, 117, 424, 6, 5, 52, bevel=0.6)           # key
cyl_z('coupling', 0, 100, 430, 34, 48)
cyl_z('coupling', 0, 100, 478, 46, 9)
for i in range(4):
    a = math.radians(i * 90 + 45)
    cyl_z('coupling', 34 * math.cos(a), 100 + 34 * math.sin(a), 487, 5.5, 14 if i == 0 else 7, seg=6)   # one tall bolt: makes the turn visible

# ---- bmesh -> objects ---------------------------------------------------------------
SPIN = {'shaft', 'coupling', 'fan'}
objs = {}
for part, bm in BM.items():
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    for e in bm.edges:
        e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(38))
    for f in bm.faces: f.smooth = True
    me = bpy.data.meshes.new('part_' + part); bm.to_mesh(me); bm.free()
    ob = bpy.data.objects.new('part_' + part, me); bpy.context.scene.collection.objects.link(ob)
    ob.data.materials.append(make_mat(part, PAINT[part])); objs[part] = ob

# cowl: give the tube a wall
bpy.context.view_layer.objects.active = objs['cowl']
mod = objs['cowl'].modifiers.new('wall', 'SOLIDIFY'); mod.thickness = 5 * K; mod.offset = -1
with bpy.context.temp_override(object=objs['cowl'], active_object=objs['cowl'], selected_objects=[objs['cowl']]):
    bpy.ops.object.modifier_apply(modifier='wall')

# spin group
pivot = bpy.data.objects.new('spin_shaft', None); pivot.empty_display_type = 'ARROWS'; pivot.empty_display_size = 0.1
bpy.context.scene.collection.objects.link(pivot); pivot.location = AX(240); bpy.context.view_layer.update()
for part in SPIN:
    objs[part].parent = pivot; objs[part].matrix_parent_inverse = pivot.matrix_world.inverted()

# pins
PINS = {'bearing_de': (0, 196, 358), 'bearing_nde': (0, 196, 22), 'housing': (0, 205, 150), 'terminal': (0, 266, 175), 'base': (170, -12, 300)}
for name, p in PINS.items():
    e = bpy.data.objects.new('pin_' + name, None); e.empty_display_type = 'PLAIN_AXES'; e.empty_display_size = 0.03
    bpy.context.scene.collection.objects.link(e); e.location = P(*p)

# run clip: 5 keys per turn about the shaft (Blender X)
sc = bpy.context.scene; sc.render.fps = 24; sc.frame_start = 0; sc.frame_end = 8
act = bpy.data.actions.new('run'); pivot.animation_data_create(); pivot.animation_data.action = act
pivot.rotation_mode = 'XYZ'
for fr, deg in zip((0, 2, 4, 6, 8), (0, 90, 180, 270, 360)):
    pivot.rotation_euler = (math.radians(deg), 0, 0); pivot.keyframe_insert('rotation_euler', index=0, frame=fr)
try:
    for fc in act.fcurves:
        for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
except Exception as ex:
    print('interp note:', ex)
pivot.rotation_euler = (0, 0, 0)

# camera + light for look()
cam = bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (-1.9, -2.6, 1.7); cam.rotation_euler = (math.radians(68), 0, math.radians(-36))
sun = bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')); sun.data.energy = 3; sun.rotation_euler = (math.radians(50), 0, math.radians(30)); sc.collection.objects.link(sun)
print('built', {p: len(o.data.polygons) for p, o in objs.items()}, 'tris-ish total', sum(len(o.data.polygons) for o in objs.values()))
