# Bergen as a white architectural model, Hotel Hordaheimen (C. Sundts gate 18) picked out in warm wood (user 2026-12-19).
# Data: Kartverket / Geonorge national height model (NHM DOM + DTM, 1 m) and Matrikkelen parcel 165/49, both CC BY 4.0,
# cleaned by /root/isdal-v2/bergen/prep_bergen.py into data/bergen_model.npz (heights in dm, classes, tree crowns, hotel outline).
# Scale 1:500 (1 m -> 2 mm), so the camera, depth of field and light behave like a real table model.
import bpy, bmesh, math, os, sys, numpy as np
from mathutils import Vector
argv = sys.argv[sys.argv.index('--') + 1:]
OUT = argv[0]; SAMPLES = int(argv[3]) if len(argv) > 3 else 128
HERE = os.path.dirname(os.path.abspath(globals().get('__file__') or sys.argv[sys.argv.index('-P') + 1]))
DS = int(os.environ.get('DS', '1'))                     # local tests: DS=2/4 thins the grid
def log(*a): print('[isd]', *a, flush=True)
ONLY = os.environ.get('SHOTS', 'b01').split(',')
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene; r = sc.render
SC = 0.002
D = np.load(os.path.join(HERE, 'data', 'bergen_model.npz'))
F = D['F'].astype('float32') / 10.0; CLS = D['cls']; T = D['trees']; HP = D['hotel']; HZ = D['hotel_z']
CX, CY = HP[:-1, 0].mean(), HP[:-1, 1].mean()          # model origin = the hotel
F = F[::DS, ::DS]; CLS = CLS[::DS, ::DS]; NR, NC = F.shape
log('grid', F.shape, 'trees', len(T))

def lin(hexv):
    c = [((hexv >> s) & 255) / 255 for s in (16, 8, 0)]
    return tuple((x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4) for x in c) + (1,)
def mat(name, rgb, rough=0.6, bump=0.0, sheen=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True; nt = m.node_tree
    b = nt.nodes['Principled BSDF']; b.inputs['Base Color'].default_value = lin(rgb); b.inputs['Roughness'].default_value = rough
    if sheen: b.inputs['Sheen Weight'].default_value = sheen
    if bump:
        n = nt.nodes.new('ShaderNodeTexNoise'); n.inputs['Scale'].default_value = 900; n.inputs['Detail'].default_value = 6
        bp = nt.nodes.new('ShaderNodeBump'); bp.inputs['Strength'].default_value = bump; bp.inputs['Distance'].default_value = 0.0004
        nt.links.new(n.outputs['Fac'], bp.inputs['Height']); nt.links.new(bp.outputs['Normal'], b.inputs['Normal'])
    return m
M_GRASS = mat('model_grass', 0x8a9e6c, 0.95, 0.8, 0.3)   # flocked model grass (user 2026-12-19: open ground as grass)
M_ROAD = mat('road', 0x505357, 0.8, 0.15)                 # asphalt
M_PAVE = mat('paving', 0xcbc6bc, 0.8, 0.2)                # pavements, footpaths, quays
M_BLD = mat('card_blocks', 0xf1f0ec, 0.7, 0.2)
M_WATER = mat('water_card', 0x8b9aa6, 0.45, 0.05)        # harbour: pale slate card, faint sheen
M_TREE = mat('model_trees', 0xb4bcae, 0.85, 0.6)
M_BASE = mat('base_edge', 0xe9e7e2, 0.8)
# hotel: warm birch ply - fine grain + soft rings
M_WOOD = bpy.data.materials.new('hotel_wood'); M_WOOD.use_nodes = True; nt = M_WOOD.node_tree; b = nt.nodes['Principled BSDF']
w = nt.nodes.new('ShaderNodeTexWave'); w.inputs['Scale'].default_value = 140; w.inputs['Distortion'].default_value = 6; w.inputs['Detail'].default_value = 4
ramp = nt.nodes.new('ShaderNodeValToRGB'); ramp.color_ramp.elements[0].color = lin(0xb9824f); ramp.color_ramp.elements[1].color = lin(0xd9a56c)
nt.links.new(w.outputs['Fac'], ramp.inputs['Fac']); nt.links.new(ramp.outputs['Color'], b.inputs['Base Color']); b.inputs['Roughness'].default_value = 0.55

# ---- city heightfield (one mesh, vertical-looking walls because cells are only 2 mm wide) ----
ys, xs = np.mgrid[0:NR, 0:NC].astype('float32')
X = (xs * DS + 0.5 - CX) * SC; Y = -(ys * DS + 0.5 - CY) * SC; Z = F * SC
V = np.stack([X, Y, Z], -1).reshape(-1, 3)
idx = np.arange(NR * NC).reshape(NR, NC)
a, b_, c, d_ = idx[:-1, :-1], idx[:-1, 1:], idx[1:, 1:], idx[1:, :-1]
Q = np.stack([a, d_, c, b_], -1).reshape(-1, 4)          # counter-clockwise seen from above
C4 = np.stack([CLS[:-1, :-1], CLS[:-1, 1:], CLS[1:, 1:], CLS[1:, :-1]])
anyb = (C4 == 1).any(0); wat = (C4 == 2).all(0)
# material slots: 0 grass, 1 blocks, 2 water, 3 base edge, 4 road, 5 paving
MAPC = np.array([0, 1, 2, 4, 5], 'int32')
MI = np.where(wat, 2, np.where(anyb, 1, MAPC[np.where(C4[0] == 2, 4, C4[0])])).reshape(-1).astype('int32')
# skirt down to the model's base all round the edge
ring = np.concatenate([idx[0, :], idx[1:, -1], idx[-1, -2::-1], idx[-2:0:-1, 0]])
BZ = -0.05
bv = V[ring].copy(); bv[:, 2] = BZ
base0 = len(V); V = np.concatenate([V, bv])
nb = len(ring); k = np.arange(nb)
SQ = np.stack([ring[k], base0 + k, base0 + (k + 1) % nb, ring[(k + 1) % nb]], -1)
Q = np.concatenate([Q, SQ]); MI = np.concatenate([MI, np.full(nb, 3, 'int32')])
me = bpy.data.meshes.new('bergen')
me.vertices.add(len(V)); me.vertices.foreach_set('co', V.reshape(-1))
me.loops.add(Q.size); me.loops.foreach_set('vertex_index', Q.reshape(-1).astype('int32'))
me.polygons.add(len(Q)); me.polygons.foreach_set('loop_start', np.arange(0, Q.size, 4, dtype='int32')); me.polygons.foreach_set('loop_total', np.full(len(Q), 4, 'int32'))
me.polygons.foreach_set('material_index', MI)
me.update(calc_edges=True); me.validate()
for m in (M_GRASS, M_BLD, M_WATER, M_BASE, M_ROAD, M_PAVE): me.materials.append(m)
city = bpy.data.objects.new('bergen', me); sc.collection.objects.link(city)
log('city mesh', len(me.vertices), 'verts')
# base plate under the model
bpy.ops.mesh.primitive_cube_add(size=1); bp_ = bpy.context.object; bp_.name = 'model_base'
x0, x1, y0, y1 = V[:, 0].min(), V[:, 0].max(), V[:, 1].min(), V[:, 1].max()
bp_.scale = (x1 - x0, y1 - y0, 0.02); bp_.location = ((x0 + x1) / 2, (y0 + y1) / 2, BZ - 0.01); bp_.data.materials.append(M_BASE)

# ---- hotel: the real parcel outline, extruded to its roof line, in wood ----
bm = bmesh.new()
pts = [Vector(((p[0] - CX) * SC, -(p[1] - CY) * SC, HZ[0] * SC - 0.002)) for p in HP[:-1]]
vs = [bm.verts.new(p) for p in pts]; f0 = bm.faces.new(vs); bmesh.ops.recalc_face_normals(bm, faces=[f0])
if f0.normal.z < 0: f0.normal_flip()
ex = bmesh.ops.extrude_face_region(bm, geom=[f0])
top = [e for e in ex['geom'] if isinstance(e, bmesh.types.BMVert)]
H_ROOF = 20.5
for v in top: v.co.z = H_ROOF * SC
hm = bpy.data.meshes.new('hotel'); bm.to_mesh(hm); bm.free(); hm.materials.append(M_WOOD)
hotel = bpy.data.objects.new('hotel_hordaheimen', hm); sc.collection.objects.link(hotel)
bev = hotel.modifiers.new('bev', 'BEVEL'); bev.width = 0.00015; bev.segments = 2

# ---- tree crowns: one mesh of soft ico-balls ----
bm = bmesh.new(); bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0); tv = np.array([v.co[:] for v in bm.verts], 'float32')
tf = [[v.index for v in f.verts] for f in bm.faces]; bm.free()
T2 = T[::max(1, DS // 2)]
rad = T2[:, 4]                                             # crown radius already kept clear of buildings
cen = np.stack([(T2[:, 0] - CX) * SC, -(T2[:, 1] - CY) * SC, (T2[:, 2] + T2[:, 3] - rad * 0.9) * SC], 1)
TV = (cen[:, None, :] + tv[None, :, :] * (rad * SC)[:, None, None] * np.array([1, 1, 0.85], 'float32')).reshape(-1, 3)
TF = (np.array(tf)[None, :, :] + (np.arange(len(T2)) * len(tv))[:, None, None]).reshape(-1, 3)
tm = bpy.data.meshes.new('trees'); tm.from_pydata(TV.tolist(), [], TF.tolist()); tm.materials.append(M_TREE)
for p in tm.polygons: p.use_smooth = True
trees = bpy.data.objects.new('model_trees', tm); sc.collection.objects.link(trees)
log('trees', len(T2))

# ---- table + room ----
bpy.ops.mesh.primitive_plane_add(size=30, location=(0, 0, BZ - 0.02)); tab = bpy.context.object; tab.name = 'table'
tab.data.materials.append(mat('table', 0x2a2522, 0.5))
wd = bpy.data.worlds.new('w'); sc.world = wd; wd.use_nodes = True
bg = wd.node_tree.nodes['Background']; bg.inputs['Color'].default_value = lin(0xc9d0d6); bg.inputs['Strength'].default_value = 0.35
def lamp(name, kind, loc, rot, energy, size, col=0xffffff):
    ld = bpy.data.lights.new(name, kind); ld.energy = energy; ld.color = lin(col)[:3]
    if kind == 'SUN': ld.angle = math.radians(size)
    else: ld.size = size
    o = bpy.data.objects.new(name, ld); o.location = loc; o.rotation_euler = [math.radians(x) for x in rot]; sc.collection.objects.link(o); return o
SUN = lamp('sun', 'SUN', (0, 0, 5), (52, 0, 215), 3.2, 6, 0xfff4e6)      # soft late-morning sun from the south-west
lamp('sky_fill', 'AREA', (1.5, 2.5, 3.0), (-40, 0, 200), 120, 4, 0xdfe8f2)

# ---- cameras (model metres; 1 m here = 500 m in Bergen) ----
cams = {}
def camera(name, loc, look, lens, fstop, focus=None):
    cd = bpy.data.cameras.new(name); cd.lens = lens; cd.sensor_width = 36
    o = bpy.data.objects.new(name, cd); sc.collection.objects.link(o); o.location = loc
    o.rotation_euler = (Vector(look) - Vector(loc)).to_track_quat('-Z', 'Y').to_euler()
    cd.dof.use_dof = True; cd.dof.aperture_fstop = fstop
    cd.dof.focus_distance = (Vector(focus or look) - Vector(loc)).length; cd.clip_start = 0.01; cd.clip_end = 50
    cams[name] = o; return o
HC = (0, 0, 0.02)
camera('b01', (-0.95, -1.2, 1.4), (0.08, 0.15, 0.0), 45, 4.0, HC)      # wide, high: over Nordnes towards Vågen, Bryggen and Fløyen
camera('b02', (0.36, 0.46, 0.55), (0.0, 0.0, 0.01), 50, 4.0, HC)          # closer, high three-quarter from over the harbour

cy = sc.cycles; r.engine = 'CYCLES'; cy.samples = SAMPLES; cy.use_denoising = True; cy.max_bounces = 6
cy.device = 'CPU'; r.resolution_x, r.resolution_y = 1920, 1080; r.resolution_percentage = int(os.environ.get('PCT', '100'))
sc.view_settings.view_transform = 'AgX'; sc.view_settings.look = 'AgX - Medium High Contrast'
os.makedirs(OUT, exist_ok=True)
MOVES = {'b01': (6.0, dict(orbit=6, push=0.04)), 'b02': (5.0, dict(right0=-0.05, right=0.1))}
CALM = True; HANDLE = 5; CAP_ORBIT = 2.0
if os.environ.get('ANIM'):
    exec(open(os.path.join(HERE, 'anim_moves.py')).read())
else:
    for k in ONLY:
        sc.camera = cams[k]; r.filepath = f'{OUT}/{k}.png'; bpy.ops.render.render(write_still=True); log('rendered', k)
