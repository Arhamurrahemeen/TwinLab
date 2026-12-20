# TwinLab machine set: pump, compressor, genset, chiller.
# Solids (skids, canopy, tank saddles, cabinets, exhaust) come from OpenCAD (skids.fbx, mm); detail is added here.
# Local frame per machine (mm): x = length, y = side (centred), z = up, floor z=0. Exported to glTF Y-up, metres.
import bpy, bmesh, math
from mathutils import Vector, Matrix

K = 0.001
import os
DIR = os.environ.get("TWINLAB_MODEL_OUT", "D:/TwinLab/assets/models-detailed/")   # where the .glb files are written

def lin(c): c /= 255; return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4
def make_mat(name, hexv, metal=0.35, rough=0.55):
    m = bpy.data.materials.new(name)
    try: m.use_nodes = True
    except Exception: pass
    b = next(n for n in m.node_tree.nodes if n.type == 'BSDF_PRINCIPLED')
    b.inputs['Base Color'].default_value = (lin(hexv >> 16 & 255), lin(hexv >> 8 & 255), lin(hexv & 255), 1)
    b.inputs['Metallic'].default_value = metal; b.inputs['Roughness'].default_value = rough
    return m

PAINT = {  # neutral twin paint: only status is dyed (DESIGN.md)
    'base': 0x5E6B7E, 'housing': 0xAAB6C8, 'terminal': 0xC6CFDB, 'bearing_de': 0x6B7A90, 'bearing_nde': 0x6B7A90,
    'cowl': 0x8D9AAF, 'fan': 0x55627A, 'shaft': 0x8A93A3, 'coupling': 0x55627A, 'nameplate': 0xE4E9F0, 'fasteners': 0x3B4659,
    'casing': 0x7C8CA3, 'pipes': 0x8896AA, 'tank': 0x7F8DA2, 'motor': 0xA3AFC2, 'guard': 0x9AA7BA, 'coil': 0x6F8296,
    'exhaust': 0x667080, 'flywheel': 0x55627A, 'pulley': 0x55627A, 'display': 0x2A3646, 'radiator': 0x8D9AAF,
    'fan1': 0x55627A, 'fan2': 0x55627A, 'fan3': 0x55627A, 'belts': 0x2B323D, 'gauge': 0xE4E9F0,
}
LOOK = {'display': (0.1, 0.25), 'belts': (0.0, 0.9), 'base': (0.3, 0.7), 'gauge': (0.0, 0.4)}

def P(x, y, z): return Vector((x * K, y * K, z * K))
T = lambda v: Matrix.Translation(v)
ROT = {'z': Matrix.Identity(4), 'x': Matrix.Rotation(math.radians(90), 4, 'Y'), 'y': Matrix.Rotation(math.radians(-90), 4, 'X')}

BM = {}
def bm_of(part):
    if part not in BM: BM[part] = bmesh.new()
    return BM[part]

def box(part, c, size, bevel=2.0, rot=None):
    bm = bm_of(part)
    m = T(P(*c)) @ (rot if rot is not None else Matrix.Identity(4)) @ Matrix.Diagonal((size[0] * K, size[1] * K, size[2] * K, 1))
    r = bmesh.ops.create_cube(bm, size=1.0, matrix=m)
    if bevel:
        edges = {e for v in r['verts'] for e in v.link_edges}
        bmesh.ops.bevel(bm, geom=list(edges), offset=bevel * K, segments=2, profile=0.5, affect='EDGES')
def cyl(part, c, r, L, axis='z', r2=None, seg=32, caps=True):
    bmesh.ops.create_cone(bm_of(part), cap_ends=caps, cap_tris=False, segments=seg, radius1=r * K, radius2=(r if r2 is None else r2) * K,
                          depth=L * K, matrix=T(P(*c)) @ ROT[axis])
def sphere(part, c, rad, seg=24):
    bmesh.ops.create_uvsphere(bm_of(part), u_segments=seg, v_segments=max(8, seg // 2), radius=1.0,
                              matrix=T(P(*c)) @ Matrix.Diagonal((rad[0] * K, rad[1] * K, rad[2] * K, 1)))
def torus(part, c, R, r, axis='z', seg=40, tube=10):
    bm = bm_of(part); M = T(P(*c)) @ ROT[axis]; vs = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; row = []
        for j in range(tube):
            b = 2 * math.pi * j / tube
            row.append(bm.verts.new(M @ Vector(((R + r * math.cos(b)) * math.cos(a) * K, (R + r * math.cos(b)) * math.sin(a) * K, r * math.sin(b) * K))))
        vs.append(row)
    for i in range(seg):
        for j in range(tube):
            bm.faces.new((vs[i][j], vs[(i + 1) % seg][j], vs[(i + 1) % seg][(j + 1) % tube], vs[i][(j + 1) % tube]))
def ring_tube(part, c, ro, ri, L, axis='z', seg=48):
    bm = bm_of(part); M = T(P(*c)) @ ROT[axis]; o = []; n = []
    for i in range(seg):
        a = 2 * math.pi * i / seg; ca, sa = math.cos(a), math.sin(a)
        o.append([bm.verts.new(M @ Vector((ro * ca * K, ro * sa * K, z * L / 2 * K))) for z in (-1, 1)])
        n.append([bm.verts.new(M @ Vector((ri * ca * K, ri * sa * K, z * L / 2 * K))) for z in (-1, 1)])
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((o[i][0], o[j][0], o[j][1], o[i][1])); bm.faces.new((n[i][0], n[i][1], n[j][1], n[j][0]))
        bm.faces.new((o[i][0], n[i][0], n[j][0], o[j][0])); bm.faces.new((o[i][1], o[j][1], n[j][1], n[i][1]))
def arc_shell(part, c, r, a0, a1, L, axis='x', seg=24):
    """open half-tube (single skin); solidified later"""
    bm = bm_of(part); M = T(P(*c)) @ ROT[axis]; rows = []
    for i in range(seg + 1):
        a = math.radians(a0 + (a1 - a0) * i / seg)
        rows.append([bm.verts.new(M @ Vector((r * math.cos(a) * K, r * math.sin(a) * K, z * L / 2 * K))) for z in (-1, 1)])
    for i in range(seg): bm.faces.new((rows[i][0], rows[i + 1][0], rows[i + 1][1], rows[i][1]))
def radial(part, c, axis, ang, r_mid, s_rad, s_tan, s_ax, pitch=0.0):
    """box on a radius around `axis` through c: s_rad outward, s_tan tangential, s_ax along the axis"""
    m = T(P(*c)) @ ROT[axis] @ Matrix.Rotation(math.radians(ang), 4, 'Z') @ T(Vector((r_mid * K, 0, 0))) \
        @ Matrix.Rotation(math.radians(pitch), 4, 'X') @ Matrix.Diagonal((s_rad * K, s_tan * K, s_ax * K, 1))
    bmesh.ops.create_cube(bm_of(part), size=1.0, matrix=m)
def beam(part, p1, p2, w, t):
    a, b = P(*p1), P(*p2); d = (b - a); L = d.length / K
    q = d.normalized().to_track_quat('X', 'Z').to_matrix().to_4x4()
    bmesh.ops.create_cube(bm_of(part), size=1.0, matrix=T((a + b) / 2) @ q @ Matrix.Diagonal((L * K, w * K, t * K, 1)))
def bolts_ring(part, c, R, n, r, h, axis='x', a0=0.0, seg=6):
    for i in range(n):
        a = math.radians(a0 + 360 * i / n)
        v = ROT[axis] @ Vector((R * math.cos(a), R * math.sin(a), 0))
        cyl(part, (c[0] + v.x, c[1] + v.y, c[2] + v.z), r, h, axis, seg=seg)

def ocs(h, part, oy, bevel=3.0):
    """copy an OpenCAD solid into `part`, re-centred on the machine (oy = its Y offset in the drawing), mm -> m"""
    src = bpy.data.objects['Mesh_' + h]; tmp = bmesh.new(); tmp.from_mesh(src.data)
    bmesh.ops.transform(tmp, matrix=Matrix.Scale(K, 4) @ Matrix.Translation((0, -oy, 0)) @ src.matrix_world, verts=tmp.verts)
    if len(tmp.faces) <= 16 and bevel:
        bmesh.ops.bevel(tmp, geom=list(tmp.edges), offset=bevel * K, segments=2, profile=0.5, affect='EDGES')
    m2 = bpy.data.meshes.new('t'); tmp.to_mesh(m2); tmp.free(); bm_of(part).from_mesh(m2); bpy.data.meshes.remove(m2)

# ---------------------------------------------------------------------------------------------------
def finish(name, pivots, pins, solid=('guard',)):
    sc = bpy.context.scene; objs = {}
    for part, bm in BM.items():
        bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
        for e in bm.edges: e.smooth = not (len(e.link_faces) == 2 and e.calc_face_angle(0) > math.radians(38))
        for f in bm.faces: f.smooth = True
        me = bpy.data.meshes.new('part_' + part); bm.to_mesh(me); bm.free()
        ob = bpy.data.objects.new('part_' + part, me); sc.collection.objects.link(ob)
        mt, rg = LOOK.get(part, (0.35, 0.55)); ob.data.materials.append(make_mat(part, PAINT.get(part, 0x8896AA), mt, rg)); objs[part] = ob
    for part in solid:
        if part in objs:
            ob = objs[part]; mod = ob.modifiers.new('wall', 'SOLIDIFY'); mod.thickness = 6 * K; mod.offset = 0
            with bpy.context.temp_override(object=ob, active_object=ob, selected_objects=[ob]): bpy.ops.object.modifier_apply(modifier='wall')
    allobjs = list(objs.values())
    for pv in pivots:
        e = bpy.data.objects.new('spin_' + pv['name'], None); e.empty_display_type = 'ARROWS'; e.empty_display_size = 0.08
        sc.collection.objects.link(e); e.location = P(*pv['loc']); bpy.context.view_layer.update()
        for part in pv['parts']:
            objs[part].parent = e; objs[part].matrix_parent_inverse = e.matrix_world.inverted()
        act = bpy.data.actions.new('run_' + pv['name']); e.animation_data_create(); e.animation_data.action = act; e.rotation_mode = 'XYZ'
        idx = {'x': 0, 'y': 1, 'z': 2}[pv['axis']]
        for fr, deg in zip((0, 2, 4, 6, 8), (0, 90, 180, 270, 360)):
            eul = [0, 0, 0]; eul[idx] = math.radians(deg); e.rotation_euler = eul; e.keyframe_insert('rotation_euler', index=idx, frame=fr)
        fcs = []
        try: fcs = list(act.fcurves)
        except Exception:
            for l in act.layers:
                for s in l.strips:
                    for cb in s.channelbags: fcs += list(cb.fcurves)
        for fc in fcs:
            for kp in fc.keyframe_points: kp.interpolation = 'LINEAR'
        e.rotation_euler = (0, 0, 0); allobjs.append(e)
    for pn, p in pins.items():
        e = bpy.data.objects.new('pin_' + pn, None); e.empty_display_type = 'PLAIN_AXES'; e.empty_display_size = 0.03
        sc.collection.objects.link(e); e.location = P(*p); allobjs.append(e)
    sc.render.fps = 24; sc.frame_start = 0; sc.frame_end = 8
    return allobjs

def export(name, allobjs):
    for o in bpy.data.objects: o.select_set(False)
    for o in allobjs: o.select_set(True)
    path = DIR + name + '.glb'; kw = dict(filepath=path, export_format='GLB', use_selection=True, export_apply=True, export_animations=True,
                                         export_yup=True, export_cameras=False, export_lights=False)
    try: bpy.ops.export_scene.gltf(export_animation_mode='ACTIVE_ACTIONS', **kw)
    except TypeError: bpy.ops.export_scene.gltf(**kw)
    tris = sum(sum(len(p.vertices) - 2 for p in o.data.polygons) for o in allobjs if o.type == 'MESH')
    import os; print(name, 'tris', tris, 'bytes', os.path.getsize(path))

def clear_built():
    for o in list(bpy.data.objects):
        if not o.name.startswith('Mesh_'): bpy.data.objects.remove(o, do_unlink=True)
    for coll in (bpy.data.actions, bpy.data.materials):
        for d in list(coll): coll.remove(d)
    for me in list(bpy.data.meshes):
        if me.users == 0: bpy.data.meshes.remove(me)
    BM.clear()

# ===================================================================================================
def build_pump():
    AX = 420
    ocs('7E', 'base', 0); ocs('82', 'base', 0); ocs('86', 'base', 0)
    for sx in (-1030, 1030):
        for sy in (-290, 290): cyl('fasteners', (sx, sy, 100), 14, 16, 'z', seg=6)
    # motor
    box('motor', (-550, 0, 235), (520, 330, 150), 4)                       # foot block
    box('motor', (-550, 0, 170), (580, 360, 20), 3)                        # flange
    for sx in (-780, -320):
        for sy in (-155, 155): cyl('fasteners', (sx, sy, 190), 12, 12, 'z', seg=6)
    cyl('housing', (-540, 0, AX), 175, 660, 'x', seg=56)
    for i in range(30):
        a = i * 12
        if min(a, 360 - a) <= 30 or abs(a - 270) <= 18: continue
        radial('housing', (-540, 0, AX), 'x', a - 90 if False else a, 175 + 8, 16, 5, 600)
    cyl('bearing_de', (-180, 0, AX), 172, 60, 'x'); cyl('bearing_de', (-135, 0, AX), 92, 30, 'x')
    cyl('bearing_nde', (-900, 0, AX), 172, 60, 'x'); cyl('bearing_nde', (-928, 0, AX), 60, 14, 'x')
    ring_tube('cowl', (-985, 0, AX), 182, 176, 110, 'x', seg=56)
    for R in (45, 95, 145): torus('cowl', (-1038, 0, AX), R, 3.2, 'x', seg=44, tube=8)
    for i in range(8): radial('cowl', (-1038, 0, AX), 'x', i * 45 + 10, 90, 180, 5, 5)
    cyl('cowl', (-1038, 0, AX), 20, 10, 'x')
    cyl('fan', (-955, 0, AX), 26, 56, 'x')
    for i in range(9): radial('fan', (-955, 0, AX), 'x', i * 40, 30 + 55, 110, 28, 3.5, 28)
    box('terminal', (-540, 0, 640), (190, 170, 90), 3); box('terminal', (-540, 0, 693), (210, 190, 12), 2.5)
    for sx in (-615, -465):
        for sy in (-70, 70): cyl('fasteners', (sx, sy, 704), 6, 7, 'z', seg=6)
    cyl('terminal', (-540, 105, 640), 18, 22, 'y'); cyl('terminal', (-540, 125, 640), 10, 30, 'y')
    box('housing', (-400, 0, AX + 190), (30, 30, 25), 3); torus('housing', P(-400, 0, AX + 213) / K, 14, 4, 'y', seg=24, tube=8)
    box('housing', (-540, 178, AX), (150, 12, 86), 2); box('nameplate', (-540, 186, AX), (120, 3, 62), 0.6)
    # shaft + coupling (spin)
    cyl('shaft', (80, 0, AX), 27, 480, 'x'); box('shaft', (-30, 0, AX + 28), (90, 8, 6), 0.8)
    cyl('coupling', (40, 0, AX), 64, 60, 'x'); cyl('coupling', (120, 0, AX), 64, 60, 'x'); cyl('coupling', (80, 0, AX), 32, 30, 'x')
    for i in range(6):
        a = math.radians(i * 60 + 20); cyl('coupling', (40, 50 * math.cos(a), AX + 50 * math.sin(a)), 6, 90 if i == 0 else 70, 'x', seg=6)
    arc_shell('guard', (80, 0, AX), 96, -15, 195, 230, 'x'); box('guard', (80, 0, AX - 90), (230, 10, 10), 1)
    # pump
    cyl('casing', (520, 0, AX), 225, 240, 'x', seg=64)
    cyl('casing', (365, 0, AX), 180, 70, 'x', seg=48)
    torus('casing', (640, 0, AX), 205, 9, 'x', seg=56, tube=8); torus('casing', (400, 0, AX), 205, 9, 'x', seg=56, tube=8)
    bolts_ring('fasteners', (650, 0, AX), 190, 12, 11, 16, 'x', seg=6)
    cyl('casing', (710, 0, AX), 88, 140, 'x', seg=36); cyl('casing', (790, 0, AX), 135, 22, 'x', seg=36)
    bolts_ring('fasteners', (806, 0, AX), 112, 8, 11, 16, 'x', seg=6)
    cyl('casing', (520, 0, AX + 285), 72, 150, 'z', seg=32); cyl('casing', (520, 0, AX + 365), 112, 22, 'z', seg=36)
    bolts_ring('fasteners', (520, 0, AX + 378), 90, 8, 11, 16, 'z', seg=6)
    box('casing', (520, 0, 240), (240, 270, 100), 4)
    cyl('pipes', (930, 0, AX), 88, 260, 'x', seg=32); cyl('pipes', (520, 0, AX + 520), 72, 300, 'z', seg=28)
    cyl('bearing_de', (260, 0, AX), 96, 170, 'x', seg=40); torus('bearing_de', (180, 0, AX), 96, 8, 'x', seg=36, tube=8)
    box('bearing_de', (260, 0, 255), (130, 150, 140), 4)
    return finish('pump', [dict(name='shaft', loc=(80, 0, AX), axis='x', parts=['shaft', 'coupling', 'fan'])],
                  dict(bearing_de=(260, 0, 620), bearing_nde=(-900, 0, 640), housing=(-380, 0, 720), terminal=(-540, 0, 780),
                       base=(-700, 330, 100), casing=(520, 0, 960)))

def build_compressor():
    oy = 3000; ocs('8A', 'base', oy); ocs('8E', 'base', oy); ocs('92', 'base', oy); ocs('96', 'base', oy)
    ocs('9A', 'terminal', oy)
    for sx in (-1220, 1220):
        for sy in (-420, 420): cyl('fasteners', (sx, sy, 110), 14, 14, 'z', seg=6)
    box('terminal', (1204, -350, 450), (8, 220, 640), 3); box('display', (1210, -350, 640), (4, 150, 90), 2)
    box('nameplate', (1210, -350, 520), (4, 150, 40), 0.6); box('fasteners', (1212, -270, 380), (6, 18, 120), 2)
    for i in range(3): cyl('fasteners', (1210, -410 + i * 60, 330), 14, 8, 'x', seg=14)
    for i in range(8): box('terminal', (1050, -222, 700 - i * 14), (240, 6, 6), 0.5)
    # receiver tank
    cyl('tank', (0, 0, 580), 330, 1700, 'x', seg=64)
    for sx in (-850, 850): sphere('tank', (sx, 0, 580), (115, 330, 330), seg=36)
    for sx in (-430, 0, 430): torus('tank', (sx, 0, 580), 330, 5, 'x', seg=64, tube=8)
    for sx in (-680, 680): box('base', (sx, 0, 270), (150, 800, 20), 2)
    cyl('pipes', (650, 0, 930), 12, 40, 'z', seg=12); cyl('gauge', (650, 20, 1010), 56, 28, 'y', seg=32); torus('gauge', (650, 34, 1010), 56, 5, 'y', seg=32, tube=8)
    box('gauge', (650, 31, 1030), (3, 2, 36), 0.4, rot=Matrix.Rotation(math.radians(35), 4, 'Y'))
    cyl('pipes', (-640, 0, 960), 24, 100, 'z', seg=20); cyl('fasteners', (-640, 0, 1022), 32, 18, 'z', seg=6)
    cyl('pipes', (950, 0, 580), 26, 200, 'x', seg=20); box('pipes', (1010, 0, 580), (80, 80, 80), 5); cyl('pipes', (1010, 0, 650), 36, 14, 'z', seg=16)
    cyl('pipes', (0, 0, 215), 20, 70, 'z', seg=12); box('pipes', (0, 0, 175), (60, 60, 40), 4)
    box('housing', (0, 0, 585), (200, 14, 100), 2)            # not visible on this side; keep nameplate saddle below
    box('housing', (0, -332, 580), (240, 18, 120), 3); box('nameplate', (0, -342, 580), (200, 3, 90), 0.6)
    # compressor block on the platform (z = 950)
    box('housing', (50, 0, 1080), (420, 290, 260), 6)
    cyl('housing', (130, 0, 1365), 100, 310, 'z', seg=40); cyl('housing', (-90, 0, 1335), 62, 250, 'z', seg=32)
    for i in range(9): cyl('housing', (130, 0, 1250 + i * 32), 114, 9, 'z', seg=40)
    for i in range(7): cyl('housing', (-90, 0, 1240 + i * 32), 74, 8, 'z', seg=32)
    cyl('housing', (130, 0, 1540), 110, 40, 'z', seg=40); cyl('housing', (-90, 0, 1478), 70, 36, 'z', seg=32)
    cyl('housing', (130, 0, 1605), 78, 90, 'z', seg=36); cyl('cowl', (130, 0, 1655), 84, 12, 'z', seg=36)
    cyl('pipes', (20, 0, 1535), 18, 220, 'x', seg=16); cyl('pipes', (-90, 0, 1515), 18, 44, 'z', seg=16)
    for sx in (-110, 230):
        for sy in (-110, 110): cyl('fasteners', (sx, sy, 1212), 8, 10, 'z', seg=6)
    cyl('bearing_de', (-20, 140, 1130), 74, 60, 'y', seg=32); cyl('bearing_de', (-20, 172, 1130), 40, 14, 'y', seg=24)
    cyl('bearing_nde', (-20, -165, 1130), 66, 50, 'y', seg=32); cyl('bearing_nde', (-20, -192, 1130), 36, 14, 'y', seg=24)
    # flywheel (spin about y)
    ring_tube('flywheel', (-20, 205, 1130), 150, 122, 38, 'y', seg=48); cyl('flywheel', (-20, 205, 1130), 38, 38, 'y', seg=24)
    for i in range(6): radial('flywheel', (-20, 205, 1130), 'y', i * 60, 80, 90, 22, 18)
    cyl('flywheel', (-20, 225, 1130), 12, 20, 'y', seg=6); box('flywheel', (-20, 228, 1130 + 118), (14, 14, 22), 1)
    # motor, belts, guard
    box('motor', (-330, -60, 985), (180, 300, 70), 4)
    cyl('motor', (-330, -60, 1130), 115, 330, 'y', seg=40)
    for i in range(22):
        a = i * (360 / 22)
        if abs(a - 90) < 20: continue
        radial('motor', (-330, -60, 1130), 'y', a, 115 + 7, 14, 4, 270)
    cyl('motor', (-330, 118, 1130), 108, 24, 'y', seg=36); cyl('motor', (-330, -230, 1130), 108, 24, 'y', seg=36)
    ring_tube('cowl', (-330, -260, 1130), 118, 112, 40, 'y', seg=36)
    box('motor', (-330, -60, 1262), (120, 120, 60), 3); box('motor', (-330, -60, 1297), (136, 136, 10), 2)
    cyl('pulley', (-330, 150, 1130), 52, 70, 'y', seg=28); cyl('pulley', (-330, 120, 1130), 22, 40, 'y', seg=16)
    for yy in (150, 168):
        beam('belts', (-330, yy, 1182), (-20, yy, 1278 if False else 1278), 12, 5); beam('belts', (-330, yy, 1078), (-20, yy, 982), 12, 5)
    for sx in (-420, 140):
        for sz in (940, 1340): box('guard', (sx, 235, sz + 10), (12, 12, 12), 0)
    box('guard', (-140, 255, 1350), (560, 12, 12), 1); box('guard', (-140, 255, 925), (560, 12, 12), 1)
    for sx in (-410, -250, -80, 90, 140): box('guard', (sx, 255, 1135), (8, 8, 430), 0.8)
    return finish('compressor', [dict(name='flywheel', loc=(-20, 205, 1130), axis='y', parts=['flywheel']),
                                 dict(name='pulley', loc=(-330, 150, 1130), axis='y', parts=['pulley'])],
                  dict(bearing_de=(-20, 280, 1400), bearing_nde=(-20, -200, 1330), housing=(50, 0, 1740), terminal=(1050, -350, 900), base=(1250, 520, 110), tank=(0, 0, 940)), solid=())

def build_genset():
    oy = 6000; ocs('9E', 'base', oy); ocs('A2', 'housing', oy, 6); ocs('A6', 'radiator', oy, 5); ocs('AA', 'terminal', oy, 3)
    ocs('AE', 'exhaust', oy, 0); ocs('B2', 'exhaust', oy, 0)
    for sx in (-1500, 1500):
        for sy in (-575, 575): cyl('fasteners', (sx, sy, 160), 18, 10, 'z', seg=6)
    # canopy panelling
    for s in (-1, 1):
        for x0, w in ((-1000, 780), (-80, 780), (-1650, 90)):
            if w == 90: continue
            box('housing', (x0, s * 580, 700), (w, 10, 900), 4)
        for x0 in (-1000 + 340, -80 + 340): box('nameplate', (x0, s * 592, 760), (70, 14, 24), 1.5)
        for i in range(12): box('housing', (630, s * 580, 1240 + i * 17), (400, 8, 8), 0.8)
    for sx in (-1500, 800):
        for sy in (-480, 480): box('housing', (sx, sy, 1465), (90, 70, 30), 3); torus('housing', P(sx, sy, 1485) / K, 26, 6, 'x', seg=24, tube=8)
    box('housing', (-275, 0, 1462), (2800, 1100, 24), 3)
    for sx in (-1650, -1000, 1100):
        for s in (-1, 1): box('fasteners', (sx, s * 565, 1000), (10, 8, 380), 0)
    box('housing', (-275, 590, 220), (2840, 10, 120), 2)
    # control panel face
    box('display', (-1050, 622, 960), (240, 6, 150), 2); box('terminal', (-1050, 628, 960), (270, 3, 180), 1)
    for i in range(6): cyl('fasteners', (-1190 + i * 56, 626, 780), 15, 12, 'y', seg=14)
    box('nameplate', (-880, 625, 650), (170, 3, 60), 0.6)
    # radiator end: grille, guard, fan
    ring_tube('cowl', (1700, 0, 805), 425, 400, 40, 'x', seg=64)
    for R in (110, 220, 320): torus('cowl', (1712, 0, 805), R, 6, 'x', seg=56, tube=8)
    for i in range(8): radial('cowl', (1712, 0, 805), 'x', i * 45 + 8, 215, 430, 9, 7)
    cyl('cowl', (1712, 0, 805), 38, 14, 'x', seg=20)
    for i in range(14): box('radiator', (1425, 0, 280 + i * 70), (500, 780, 6), 0.5)     # radiator slats behind grille (visible at the sides)
    cyl('fan', (1640, 0, 805), 70, 60, 'x', seg=24)
    for i in range(9): radial('fan', (1640, 0, 805), 'x', i * 40, 70 + 160, 320, 85, 10, 24)
    # exhaust clamps, flange, rain cap
    for z in (1600, 1950): torus('exhaust', (-300, -250, z), 190, 7, 'z', seg=44, tube=8)
    torus('exhaust', (-300, -250, 2150), 70, 8, 'z', seg=32, tube=8)
    cyl('exhaust', (-300, -250, 2890), 110, 8, 'z', seg=28)
    for i in range(3):
        a = math.radians(i * 120); box('exhaust', (-300 + 55 * math.cos(a), -250 + 55 * math.sin(a), 2860), (8, 8, 55), 0.5)
    return finish('genset', [dict(name='fan', loc=(1640, 0, 805), axis='x', parts=['fan'])],
                  dict(bearing_de=(900, 0, 1560), bearing_nde=(-1400, 0, 1560), housing=(300, 0, 1620), terminal=(-1050, 640, 1250),
                       base=(1000, 575, 120), exhaust=(-300, -250, 2960)))

def build_chiller():
    oy = 9000; ocs('B6', 'base', oy); ocs('BA', 'housing', oy, 6); ocs('CA', 'housing', oy, 3)
    ocs('BE', 'coil', oy, 0); ocs('C2', 'coil', oy, 0); ocs('C6', 'terminal', oy, 3)
    for sx in (-1500, 1500):
        for sy in (-700, 700): cyl('fasteners', (sx, sy, 150), 18, 10, 'z', seg=6)
    for s in (-1, 1):                                  # coil fins + headers
        y = s * 765
        for i in range(105): box('coil', (-1560 + i * 30, y + s * 8, 630), (5, 10, 740), 0)
        box('coil', (0, y + s * 10, 252), (3340, 22, 18), 1.5); box('coil', (0, y + s * 10, 1008), (3340, 22, 18), 1.5)
        for sx in (-1655, 1655): box('coil', (sx, y + s * 10, 630), (22, 22, 760), 1.5)
    # fans
    for k, fx in enumerate((-1000, 0, 1000)):
        nm = 'fan%d' % (k + 1); cz = 1090
        ring_tube('cowl', (fx, 0, cz + 80), 505, 480, 160, 'z', seg=64); torus('cowl', (fx, 0, cz + 165), 492, 18, 'z', seg=64, tube=10)
        for R in (130, 270, 400): torus('cowl', (fx, 0, cz + 158), R, 5, 'z', seg=56, tube=8)
        for i in range(8): radial('cowl', (fx, 0, cz + 158), 'z', i * 45 + 8, 250, 500, 9, 7)
        cyl('cowl', (fx, 0, cz + 158), 48, 14, 'z', seg=20)
        box('cowl', (fx, 0, cz + 20), (1000, 26, 26), 2); box('cowl', (fx, 0, cz + 20), (26, 1000, 26), 2, rot=None)
        cyl(nm, (fx, 0, cz + 70), 78, 70, 'z', seg=28)
        for i in range(7): radial(nm, (fx, 0, cz + 70), 'z', i * (360 / 7), 80 + 195, 390, 130, 10, 22)
        cyl('housing', (fx, 0, cz + 6), 520, 12, 'z', seg=64)
    # electrical door + details
    box('display', (1768, 150, 760), (6, 160, 90), 2); box('nameplate', (1766, -150, 800), (4, 200, 70), 0.8)
    box('terminal', (1773, 330, 520), (12, 22, 120), 2); cyl('fasteners', (1768, -330, 560), 16, 14, 'x', seg=14)
    for i in range(4): box('fasteners', (1766, -350 + i * 230, 280), (4, 120, 8), 0.5)
    # refrigerant line + valves
    cyl('pipes', (0, -815, 210), 36, 2800, 'x', seg=24); cyl('pipes', (0, -815, 330), 26, 2800, 'x', seg=20)
    for sx in (-1000, 1000): box('pipes', (sx, -815, 270), (110, 90, 170), 5); cyl('pipes', (sx, -815, 385), 36, 14, 'z', seg=20)
    for sx in (-1400, 1400): cyl('pipes', (sx, -790, 270), 14, 120, 'y', seg=12)
    torus('pipes', (0, -815, 210), 40, 6, 'x', seg=24, tube=8)
    return finish('chiller', [dict(name='fan1', loc=(-1000, 0, 1160), axis='z', parts=['fan1']),
                              dict(name='fan2', loc=(0, 0, 1160), axis='z', parts=['fan2']),
                              dict(name='fan3', loc=(1000, 0, 1160), axis='z', parts=['fan3'])],
                  dict(bearing_de=(-1000, 0, 1450), bearing_nde=(1000, 0, 1450), housing=(0, 0, 1500), terminal=(1800, 0, 1000), base=(1500, -760, 150)))

MACHINES = (('pump', build_pump), ('compressor', build_compressor), ('genset', build_genset), ('chiller', build_chiller))
for nm, fn in MACHINES:
    clear_built(); objs = fn(); export(nm, objs)
print('done')
