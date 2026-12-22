"""Blender (arka planda) fizik sahnesi: toplarla dolu üç açık cam kavanoz merdivenden yuvarlanır.
Çalıştırma: blender -b -P sim/jars.py   (ortam: MODE=preview|full, OUT=klasör, SEED=sayı)
Çıktılar: OUT/frames/####.png, OUT/events.json (çarpışmalar), OUT/counts.json (kavanozda kalan toplar)."""
import bpy, bmesh, json, math, os, random
from mathutils import Vector, Matrix

MODE = os.environ.get("MODE", "preview"); OUT = os.path.abspath(os.environ.get("OUT", "simout"))
SEED = int(os.environ.get("SEED", "7")); random.seed(SEED)
FPS = 30; SECONDS = float(os.environ.get("SECONDS", "15")); END = int(FPS * SECONDS)
N_STEPS, TREAD, RISE, WIDTH = 8, 0.45, 0.33, 4.0
JAR_R, JAR_H, WALL = 0.24, 0.52, 0.028
MOUTH_R = float(os.environ.get("MOUTH", "0.115"))
BALL_R, PER_JAR = 0.042, 35
COLORS = [("KIRMIZI", (0.90, 0.08, 0.10)), ("TURKUAZ", (0.02, 0.75, 0.70)), ("SARI", (1.0, 0.72, 0.02))]
os.makedirs(os.path.join(OUT, "frames"), exist_ok=True)

# ---------------- temiz sahne
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS; sc.frame_start = 1; sc.frame_end = END
bpy.ops.rigidbody.world_add()
rw = sc.rigidbody_world
try: rw.substeps_per_frame = 20
except Exception: rw.steps_per_second = 600
rw.solver_iterations = 30
rw.point_cache.frame_start = 1; rw.point_cache.frame_end = END


def mat(name, color=(0.8, 0.8, 0.8), rough=0.5, metal=0.0, glass=False, emit=None):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = m.node_tree.nodes.get("Principled BSDF")
    def setin(keys, v):
        for k in keys:
            if k in b.inputs: b.inputs[k].default_value = v; return
    setin(["Base Color"], (*color, 1)); setin(["Roughness"], rough); setin(["Metallic"], metal)
    if glass:
        setin(["Transmission Weight", "Transmission"], 1.0); setin(["IOR"], 1.45)
    if emit:
        setin(["Emission Color", "Emission"], (*emit, 1)); setin(["Emission Strength"], 2.0)
    return m

def add_rb(o, kind="ACTIVE", shape="CONVEX_HULL", mass=1.0, fr=0.5, rest=0.3, margin=0.004, lin=0.04, ang=0.1):
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    bpy.ops.rigidbody.object_add(); rb = o.rigid_body
    rb.type = kind; rb.collision_shape = shape; rb.friction = fr; rb.restitution = rest
    rb.use_margin = True; rb.collision_margin = margin
    if kind == "ACTIVE": rb.mass = mass; rb.linear_damping = lin; rb.angular_damping = ang
    o.select_set(False); return rb

def box(name, loc, size, rot=(0, 0, 0), material=None, passive=True, render=True):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc, rotation=rot); o = bpy.context.object
    o.name = name; o.scale = size; bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if material: o.data.materials.append(material)
    if passive:
        add_rb(o, "PASSIVE", "BOX", fr=0.7, rest=0.2); o.rigid_body.collision_collections = [True] * 20
    o.hide_render = not render
    return o

def smooth(o):
    bpy.context.view_layer.objects.active = o; o.select_set(True)
    try: bpy.ops.object.shade_smooth_by_angle()
    except Exception:
        bpy.ops.object.shade_smooth()
        if hasattr(o.data, "use_auto_smooth"): o.data.use_auto_smooth = True
    o.select_set(False)

# ---------------- merdiven, rampa, zemin
stone = mat("Ahsap", (0.22, 0.12, 0.06), 0.45)
dark = mat("Zemin", (0.06, 0.06, 0.08), 0.3)
for i in range(N_STEPS):
    h = (N_STEPS - i) * RISE
    box(f"Basamak{i}", (i * TREAD + TREAD / 2, 0, h / 2), (TREAD, WIDTH, h), material=stone)
top = N_STEPS * RISE; ang = math.radians(14); L = 2.8
box("Rampa", (-L / 2 * math.cos(ang), 0, top + L / 2 * math.sin(ang) - 0.1), (L, WIDTH, 0.2), rot=(0, ang, 0), material=stone)
box("Zemin", (6, 0, -0.1), (30, 30, 0.2), material=dark)
acryl = mat("Akrilik", (0.85, 0.92, 1.0), 0.05, glass=True)
for yd in (-WIDTH / 6, WIDTH / 6):   # şerit ayırıcılar: basamak profilini izleyen şeffaf akrilik
    for i in range(N_STEPS):
        h = (N_STEPS - i) * RISE + 0.42
        box(f"Ayirici{yd:.1f}_{i}", (i * TREAD + TREAD / 2, yd, h / 2), (TREAD + 0.002, 0.03, h), material=acryl).visible_shadow = False
    box(f"AyiriciR{yd:.1f}", (-L / 2 * math.cos(ang), yd, top + L / 2 * math.sin(ang) + 0.2), (L, 0.03, 0.62), rot=(0, ang, 0), material=acryl).visible_shadow = False
    box(f"AyiriciZ{yd:.1f}", (4.0, yd, 0.21), (5.2, 0.03, 0.42), material=acryl).visible_shadow = False
box("Tampon", (6.4, 0, 0.75), (0.4, 9, 1.5), render=False)          # kavanozlar kameraya kaçmasın
for s in (-1, 1): box(f"Yan{s}", (2.5, s * (WIDTH / 2 + 0.1), 3), (12, 0.2, 6), render=False)

# ---------------- kavanozlar ve toplar
glass = mat("Cam", (0.92, 0.97, 1.0), 0.02, glass=True)
jars, balls = [], []
starts = [(-1.15, -WIDTH / 3), (-1.35, 0.0), (-1.0, WIDTH / 3)]
for j, ((cname, col), (x0, y0)) in enumerate(zip(COLORS, starts)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=40, radius=JAR_R, depth=JAR_H, location=(0, 0, 0))
    jar = bpy.context.object; jar.name = f"Kavanoz{j}"
    bm = bmesh.new(); bm.from_mesh(jar.data)
    topf = [f for f in bm.faces if f.normal.z > 0.9]
    res = bmesh.ops.inset_region(bm, faces=topf, thickness=JAR_R - MOUTH_R, depth=0.0)   # dar ağız (omuz)
    bmesh.ops.delete(bm, geom=topf, context="FACES")
    bm.to_mesh(jar.data); bm.free()
    sol = jar.modifiers.new("kalinlik", "SOLIDIFY"); sol.thickness = WALL; sol.offset = 1.0
    bpy.context.view_layer.objects.active = jar; bpy.ops.object.modifier_apply(modifier="kalinlik")
    bev = jar.modifiers.new("yumusat", "BEVEL"); bev.width = 0.006; bev.segments = 2
    bpy.ops.object.modifier_apply(modifier="yumusat")
    smooth(jar); jar.data.materials.append(glass)
    # yan yatır: ağız +Y ya da -Y yönünde
    flip = 1 if j % 2 == 0 else -1
    jar.rotation_euler = (flip * math.radians(90), 0, math.radians(random.uniform(-10, 10)))
    x0 += random.uniform(-0.15, 0.15)
    zc = top + (-x0) * math.tan(ang) + JAR_R + WALL + 0.02
    jar.location = (x0, y0, zc)
    bpy.context.view_layer.update()
    add_rb(jar, "ACTIVE", "MESH", mass=1.2, fr=0.55, rest=0.25, margin=0.002, lin=0.06, ang=0.25)
    jar.rigid_body.mesh_source = "BASE"
    jar.rigid_body.collision_collections = [i == j + 1 for i in range(20)]
    jar.visible_shadow = False
    jars.append(jar)
    bmat = mat(f"Top{j}", col, 0.22)
    # topları kavanozun iç hacmine ızgara ile yerleştir (yerel koordinat: eksen Z)
    pts, sp = [], BALL_R * 2.15
    rin = JAR_R - BALL_R - 0.012
    z = -JAR_H / 2 + WALL + BALL_R + 0.01
    while len(pts) < PER_JAR and z < JAR_H / 2 - BALL_R - 0.05:
        for xx in [k * sp for k in range(-5, 6)]:
            for yy in [k * sp for k in range(-5, 6)]:
                if xx * xx + yy * yy <= rin * rin and len(pts) < PER_JAR:
                    pts.append(Vector((xx + random.uniform(-0.003, 0.003), yy, z)))
        z += sp
    for k, p in enumerate(pts):
        w = jar.matrix_world @ p
        bpy.ops.mesh.primitive_uv_sphere_add(segments=20, ring_count=10, radius=BALL_R, location=w)
        b = bpy.context.object; b.name = f"Top{j}_{k}"; smooth(b); b.data.materials.append(bmat)
        add_rb(b, "ACTIVE", "SPHERE", mass=0.03, fr=0.35, rest=0.55, margin=0.003, lin=0.05, ang=0.2)
        b.rigid_body.collision_collections = [i == j + 1 for i in range(20)]
        balls.append((j, b))
    print(f"[sahne] kavanoz {cname}: {len(pts)} top")

# ---------------- ışık, kamera, dünya
world = bpy.data.worlds.new("Dunya"); sc.world = world; world.use_nodes = True
bg = world.node_tree.nodes["Background"]; bg.inputs[0].default_value = (0.035, 0.04, 0.07, 1); bg.inputs[1].default_value = 1.0
def light(name, loc, rot, energy, size, color=(1, 1, 1)):
    d = bpy.data.lights.new(name, "AREA"); d.energy = energy; d.size = size; d.color = color
    o = bpy.data.objects.new(name, d); o.location = loc; o.rotation_euler = rot; sc.collection.objects.link(o)
light("Ana", (5.5, -3.5, 6.5), (math.radians(40), math.radians(35), math.radians(30)), 650, 4)
light("Dolgu", (6.5, 4, 3), (math.radians(65), 0, math.radians(130)), 160, 5, (0.8, 0.85, 1.0))
light("Arka", (-4, 0, 6), (0, math.radians(-50), 0), 450, 3, (1.0, 0.85, 0.7))
cam_d = bpy.data.cameras.new("Kamera"); cam_d.lens = 26; cam_d.sensor_fit = "VERTICAL"; cam_d.sensor_height = 36
cam = bpy.data.objects.new("Kamera", cam_d); sc.collection.objects.link(cam); sc.camera = cam
cam.location = (7.6, 1.1, 1.55)
target = Vector((0.9, 0.0, 1.55)); cam.rotation_euler = (target - cam.location).to_track_quat("-Z", "Y").to_euler()

# ---------------- render
r = sc.render; r.engine = "CYCLES"; sc.cycles.device = "CPU"
full = MODE == "full"
r.resolution_x, r.resolution_y = (720, 1280); r.resolution_percentage = 100 if full else 50
sc.cycles.samples = 48 if full else 12
try: sc.cycles.use_adaptive_sampling = True; sc.cycles.adaptive_threshold = 0.04
except Exception: pass
sc.cycles.use_denoising = True
try: sc.cycles.denoiser = "OPENIMAGEDENOISE"
except Exception: pass
sc.cycles.max_bounces = 10; sc.cycles.transmission_bounces = 10; sc.cycles.glossy_bounces = 4
sc.cycles.caustics_reflective = False; sc.cycles.caustics_refractive = False
try: sc.cycles.blur_glossy = 1.0
except Exception: pass
r.use_persistent_data = True
r.image_settings.file_format = "PNG"; r.image_settings.color_mode = "RGB"
try: sc.view_settings.view_transform = "AgX"; sc.view_settings.look = "AgX - Medium High Contrast"
except Exception:
    try: sc.view_settings.view_transform = "Filmic"; sc.view_settings.look = "Medium High Contrast"
    except Exception: pass

STEP = 1 if full else 30
def cam_follow(f, state={}):
    c = sum((o.matrix_world.translation for o in jars), Vector()) / 3
    c.y *= 0.3; c.z = max(c.z, 0.5)
    sm = state.get("c", c); sm = sm.lerp(c, 0.06 if f > 1 else 1.0); state["c"] = sm
    cam.location = sm + Vector((4.0, 1.4, 1.25))
    cam.rotation_euler = ((sm + Vector((0, 0, -0.15))) - cam.location).to_track_quat("-Z", "Y").to_euler()

# ---------------- simülasyon (sırayla kare ilerlet) + çarpışma olayları + aynı anda render
objs = [("jar", j, o) for j, o in enumerate(jars)] + [("ball", j, o) for j, o in balls]
prev_v = {o.name: Vector() for _, _, o in objs}; prev_p = {}; mind = 99.0
events = []
for f in range(1, END + 1):
    sc.frame_set(f)
    for kind, j, o in objs:
        p = o.matrix_world.translation.copy()
        if o.name in prev_p:
            v = (p - prev_p[o.name]) * FPS
            dv = (v - prev_v[o.name]).length
            thr = 0.9 if kind == "ball" else 0.7
            if dv > thr and f > 3:
                events.append({"f": f, "k": kind, "j": j, "m": round(dv, 3), "x": round(p.x, 2)})
            prev_v[o.name] = v
        prev_p[o.name] = p
    if f % 60 == 0: print(f"[sim] kare {f}/{END}, olay {len(events)}")
    cam_follow(f)
    if not os.environ.get("DEBUG") and (f - 1) % STEP == 0:
        r.filepath = os.path.join(OUT, "frames", f"{f:04d}.png"); bpy.ops.render.render(write_still=True)
    for a in range(3):
        for b2 in range(a + 1, 3):
            mind = min(mind, (jars[a].matrix_world.translation - jars[b2].matrix_world.translation).length)
    if os.environ.get("DEBUG") == "2" and (f <= 10 or f % 15 == 0):
        js = " | ".join(f"{tuple(round(v, 2) for v in o.matrix_world.translation)}" for o in jars)
        b0 = balls[0][1].matrix_world.translation
        print(f"[dbg] f{f} kavanoz {js} top0 {tuple(round(v, 2) for v in b0)}")

# kavanozda kalan toplar (son karede kavanoz yerel koordinatında silindirin içinde mi?)
counts = []
for j, jar in enumerate(jars):
    inv = jar.matrix_world.inverted(); n = 0
    for jj, b in balls:
        if jj != j: continue
        q = inv @ b.matrix_world.translation
        if (q.x * q.x + q.y * q.y) <= (JAR_R + 0.01) ** 2 and -JAR_H / 2 - 0.01 <= q.z <= JAR_H / 2 + 0.01: n += 1
    counts.append({"name": COLORS[j][0], "color": COLORS[j][1], "kept": n, "total": PER_JAR})
json.dump(counts, open(os.path.join(OUT, "counts.json"), "w"), ensure_ascii=False)
json.dump({"fps": FPS, "end": END, "events": events}, open(os.path.join(OUT, "events.json"), "w"))
print("[sonuç]", counts)
far = max(abs(j.matrix_world.translation.y) for j in jars) < WIDTH / 2 and all(j.matrix_world.translation.z > 0 for j in jars)
print(f"[özet] seed={SEED} kalan={[c['kept'] for c in counts]} min_mesafe={mind:.2f} sahnede={far}")

if os.environ.get("DEBUG"):
    for o in bpy.data.objects:
        if o.rigid_body and o.rigid_body.type == "PASSIVE": print("[dbg] pasif", o.name, tuple(round(v,2) for v in o.location), tuple(round(v,2) for v in o.dimensions))
    raise SystemExit(0)
print("[render] bitti")
