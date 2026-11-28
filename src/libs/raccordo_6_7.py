"""
raccordo_6_7.py -- l'inizio di draft5/scene-7.py (lo script di Leo) si salda
alla fine di draft5/scene-6.py.

Si chiama in fondo a scene-7.py, dopo che lo script di Leo ha costruito la sua
scena: non tocca i tempi, le animazioni e gli oggetti di Leo, salvo quello
che serve al raccordo. La fine di scene-6 arriva come dati
(assets/data-raccordo/scene6_end.json, si rifa' con
draft5/tools/export_scene6_end.py).

LE SCELTE (decise il 2026-11-19)
* Il mondo della scena 6 per tutta la scena: Cycles a 256 campioni, vista
  Standard, cielo col sole, pavimento orizzontale, fondo sfumato figlio della
  camera, bagliore del compositor. Via la stanza e la lampada Sun di Leo; il
  faretto finale (luce_dipinto) resta, e il muro nero c'e' solo nel finale.
* Il mondo della scena 6 entra in quello di Leo con una similitudine: la scala
  e' quella di M (Leo lo ha 1,098 volte piu' grande) e la rotazione e' solo
  attorno alla verticale, cosi' il pavimento resta orizzontale. L'angolo
  (beta) e' quello per cui la camera della scena 6 sta dalla parte da cui la
  camera di Leo guarda alla fine del raccordo: nel raccordo la camera sale e
  si allontana, senza girare attorno a M.
* Il raccordo, sovrapposto ai primi BRIDGE_SECONDS secondi di Leo:
  - al primo fotogramma tutto e' come all'ultimo della scena 6;
  - la camera passa da quella della scena 6 a quella di Leo (distanza,
    azimut ed elevazione attorno al centro di M, con un raccordo dolce),
    sempre puntata su M e con l'orizzonte dritto; poi e' quella di Leo;
  - M continua a girare come nella scena 6, rallenta fino a fermarsi, e
    intanto ruota nella posa di Leo (slerp). M ha la simmetria
    dell'icosaedro: delle 60 rotazioni che lo portano su se stesso si
    sceglie quella che gli fa fare meno strada;
  - gli spigoli della scena 6 svaniscono in EDGES_FADE.
* M ha il materiale della scena 6 (azzurro tenue, senza ombre). Gli altri
  poliedri di Leo hanno pastelli OKLCH come le scene 3-5: la tinta di Leo,
  luminosita' e saturazione uguali per tutti. Le basi (i solidi platonici)
  restano come sono.
* La camera di render e' nuova (prefisso S7R): i suoi keyframe, uno per
  fotogramma, sono la camera di Leo valutata (rig, empty e vincolo), col
  raccordo all'inizio. Il rig di Leo resta e comanda: cambiandolo e
  rilanciando lo script, la camera nuova lo segue.
* Il finale di Leo, il quadro ricomposto (si vedano FLOOR_DOWN, WALL_IN,
  WALL_SHOWS, M_PAINTED): il muro nero col buco compare all'inizio
  dell'ultimo movimento di camera, alle sue spalle, ed entra
  nell'inquadratura mentre la camera arretra e passa per il buco; della
  stanza resta la parete di fondo, beige come il fondo di m.jpg, che compare
  in dissolvenza; il pavimento della scena 6 scende fino alla quota a cui, nel
  buco, la sua striscia e' alta quanto la fascia scura in basso del quadro; e
  M passa ai colori del quadro mentre la camera arretra.
* La posa finale di M e' quella che Leo prende dalla scena 1
  (story.ORIENT_EULER_DEG, a meno di 0,1 gradi), e resta: un fit del contorno
  del modello su quello del quadro, su tutte le rotazioni, non ne trova una
  migliore. Quello che resta di diverso dal quadro viene dal dipinto, che non
  e' una proiezione esatta del modello (e ha una prospettiva piu' forte).
"""

import json
import math
import os

import bpy
import numpy as np
from mathutils import Matrix, Quaternion, Vector

import bl_anim
import m_scene
import story

PREFIX = "S7R"
COLLECTION_NAME = "scene-7_raccordo"
DATA_FILE = os.path.join("data-raccordo", "scene6_end.json")

BRIDGE_SECONDS = 2.0          # il raccordo di camera e posa
EDGES_FADE = (2.0, 3.0)       # gli spigoli svaniscono (secondi)
M_FACES = "M_ico_Faccia_"     # le 20 facce di M, nello script di Leo
M_EMPTY = "M_ico_base_Empty"  # il loro padre
LEO_REMOVE = ("stanza", "luce_sole")
FLOOR_SIZE = 1000.0           # la camera di Leo scende all'orizzonte: il pavimento arriva al fondo

# --- il finale: il quadro ricomposto (fotogrammi di Leo) ---
# Leo lo fa con una stanza e un muro nero col buco (Muro_nero): la camera
# arretra in orizzontale e passa per il buco, che ha le proporzioni del
# quadro; dentro si vedono la parete di fondo beige e una striscia di
# pavimento, che rifanno il fondo e la fascia scura in basso del dipinto. Qui
# la stanza non c'e' (coprirebbe il mondo della scena 6): resta la sua parete
# di fondo, e il pavimento della scena 6 scende (alla sua quota la striscia
# sarebbe meta' della finestra).
ROOM = "stanza"
ROOM_BACK_MATERIAL = "Material.270"   # la parete beige
WALL = "Muro_nero"
FLOOR_DOWN = (60, 560)        # il pavimento scende, mentre la camera lo guarda dall'alto
WALL_IN = (590, 628)          # la parete beige compare, prima che la camera la guardi
WALL_SHOWS = 628              # il muro nero: l'inizio dell'ultimo movimento, alle spalle della camera
M_PAINTED = (628, 700)        # M prende i colori del quadro, mentre la camera arretra
PAINTING_BEIGE = (219, 216, 199)   # il fondo di m.jpg, misurato
PAINTING_STRIP = 0.089        # la fascia scura in basso di m.jpg, in frazione dell'altezza (misurata)
PASTEL_L, PASTEL_C, PASTEL_ROUGHNESS = 0.82, 0.085, 0.5   # come draft5/scene-4 e scene-5
CYCLES_SAMPLES = 256


# =============================================================================
# GEOMETRIA
# =============================================================================

def _rz(a):
    c, s = math.cos(a), math.sin(a)
    return np.array([[c, -s, 0.0], [s, c, 0.0], [0.0, 0.0, 1.0]])


def _unique(points, tol=1e-4):
    out = []
    for p in points:
        if not any(np.linalg.norm(p - q) < tol for q in out):
            out.append(p)
    return np.array(out)


def _set_distance(P, Q):
    """Il massimo, sui punti di P, della distanza dal punto piu' vicino di Q."""
    return max(float(np.min(np.linalg.norm(Q - p, axis=1))) for p in P)


def _rotations_onto(A, B):
    """Le rotazioni R con R A = B come insiemi di punti (centrati
    nell'origine), dalla migliore: [(scarto, R)]. Si cercano accoppiando due
    vertici fra i piu' lontani dal centro."""
    rA, rB = np.linalg.norm(A, axis=1), np.linalg.norm(B, axis=1)
    far = rA.max()
    ia = [i for i in range(len(A)) if rA[i] > far - 1e-3 * far]
    ib = [i for i in range(len(B)) if rB[i] > far - 1e-3 * far]
    a0 = ia[0]
    a1 = next(i for i in ia if abs(A[i] @ A[a0]) < 0.9 * far * far)
    cos01 = A[a0] @ A[a1]

    def frame(p, q):
        x = p / np.linalg.norm(p)
        z = np.cross(p, q)
        z /= np.linalg.norm(z)
        return np.column_stack([x, np.cross(z, x), z])

    FA = frame(A[a0], A[a1])
    out = []
    for i in ib:
        for j in ib:
            if i != j and abs(B[i] @ B[j] - cos01) < 1e-3 * far * far:
                R = frame(B[i], B[j]) @ FA.T
                out.append((_set_distance(A @ R.T, B), R))
    out.sort(key=lambda x: x[0])
    return out


def _angle(R):
    return math.acos(max(-1.0, min(1.0, (np.trace(R) - 1.0) / 2.0)))


def _quat(R):
    return Matrix([list(r) for r in R]).to_quaternion()


def _smoother(u):
    u = min(1.0, max(0.0, u))
    return u * u * u * (u * (6.0 * u - 15.0) + 10.0)


def _spin_rate(before, after, fps):
    """La velocita' angolare (rad/s, attorno a +z) di M fra due fotogrammi:
    Kabsch sugli stessi vertici."""
    A = np.array([v for f in before for v in f])
    B = np.array([v for f in after for v in f])
    A -= A.mean(axis=0)
    B -= B.mean(axis=0)
    U, _, Vt = np.linalg.svd(A.T @ B)
    d = np.sign(np.linalg.det(Vt.T @ U.T))
    R = Vt.T @ np.diag([1.0, 1.0, d]) @ U.T
    axis = np.array([R[2, 1] - R[1, 2], R[0, 2] - R[2, 0], R[1, 0] - R[0, 1]])
    if abs(axis[2]) < 0.999 * np.linalg.norm(axis):
        raise ValueError(f"alla fine della scena 6 M non gira attorno alla verticale: asse {axis}")
    return math.copysign(_angle(R), axis[2]) * fps


def _spherical(p, c):
    v = np.asarray(p, dtype=float) - c
    d = float(np.linalg.norm(v))
    return d, math.atan2(v[1], v[0]), math.asin(v[2] / d)


def _look_at(eye, target):
    f = Vector(tuple(np.asarray(target, dtype=float) - np.asarray(eye, dtype=float))).normalized()
    return f.to_track_quat('-Z', 'Y')


# =============================================================================
# COLORI
# =============================================================================

def _linear_to_oklch(rgb):
    r, g, b = rgb[:3]
    l = (0.4122214708 * r + 0.5363325363 * g + 0.0514459929 * b) ** (1.0 / 3.0)
    m = (0.2119034982 * r + 0.6806995451 * g + 0.1073969566 * b) ** (1.0 / 3.0)
    s = (0.0883024619 * r + 0.2817188376 * g + 0.6299787005 * b) ** (1.0 / 3.0)
    L = 0.2104542553 * l + 0.7936177850 * m - 0.0040720468 * s
    A = 1.9779984951 * l - 2.4285922050 * m + 0.4505937099 * s
    B = 0.0259040371 * l + 0.7827717662 * m - 0.8086757660 * s
    return L, math.hypot(A, B), math.degrees(math.atan2(B, A)) % 360.0


def _principled(mat):
    return next((n for n in mat.node_tree.nodes if n.type == 'BSDF_PRINCIPLED'), None)


def _horizon_fog(mat, near, far, frames):
    """La nebbia sul pavimento lontano (draft7/scene-7, 2026-11-28): il
    pavimento diventa trasparente con la distanza dalla camera, da `near`
    (pieno) a `far` (trasparente), con un raccordo morbido, e lascia vedere
    il fondo che ha dietro: sfuma esattamente nel colore del fondo, qualunque
    sia, e la linea dell'orizzonte non c'e' piu'. (Una prima prova sfumava
    in un colore fisso: il fondo cambia colore da un fotogramma all'altro, e
    la linea restava.) Non c'e' sempre: il nodo 'Fog' la porta da
    0 a 1 fra frames[0] e frames[1] e di nuovo a 0 fra frames[2] e frames[3],
    i fotogrammi in cui l'orizzonte si vede. E' un trasparente mescolato al
    materiale, non un volume: non costa quasi niente in Cycles."""
    nodes, links = mat.node_tree.nodes, mat.node_tree.links
    out = next(n for n in nodes if n.type == 'OUTPUT_MATERIAL')
    surface = out.inputs["Surface"].links[0].from_socket
    cam = nodes.new("ShaderNodeCameraData")
    dist = nodes.new("ShaderNodeMapRange")
    dist.interpolation_type = 'SMOOTHSTEP'
    dist.inputs["From Min"].default_value = near
    dist.inputs["From Max"].default_value = far
    links.new(cam.outputs["View Distance"], dist.inputs["Value"])
    fog = nodes.new("ShaderNodeValue")
    fog.name = "Fog"
    fog.outputs[0].default_value = 0.0
    weight = nodes.new("ShaderNodeMath")
    weight.operation = 'MULTIPLY'
    links.new(dist.outputs["Result"], weight.inputs[0])
    links.new(fog.outputs[0], weight.inputs[1])
    clear = nodes.new("ShaderNodeBsdfTransparent")
    mix = nodes.new("ShaderNodeMixShader")
    links.new(weight.outputs[0], mix.inputs["Fac"])
    links.new(surface, mix.inputs[1])
    links.new(clear.outputs["BSDF"], mix.inputs[2])
    links.new(mix.outputs["Shader"], out.inputs["Surface"])
    a, b, c, d = frames
    bl_anim.key_value(mat.node_tree, 'nodes["Fog"].outputs[0].default_value',
                      [(f, _smoother((f - a) / (b - a)) * (1.0 - _smoother((f - c) / (d - c))))
                       for f in range(a, d + 1)], interpolation='LINEAR')


def _fading_wire_material(kit, suffix, srgb, specular, roughness):
    """Un materiale opaco per gli spigoli, col nodo 'Fade' (1 = pieno)."""
    mat, nodes, links = kit.new_material(suffix)
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    color = m_scene.linear_rgba(srgb)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = specular
    clear = nodes.new("ShaderNodeBsdfTransparent")
    fade = nodes.new("ShaderNodeMixShader")
    fade.name = "Fade"
    fade.inputs["Fac"].default_value = 1.0
    links.new(clear.outputs["BSDF"], fade.inputs[1])
    links.new(bsdf.outputs["BSDF"], fade.inputs[2])
    links.new(fade.outputs["Shader"], out.inputs["Surface"])
    mat.diffuse_color = color
    return mat


def _face_material(kit, srgb, roughness, light_direction):
    """Le facce di M. Il nodo 'Look' passa da quelle della scena 6 (0: un
    Principled uniforme) ai colori del quadro (1: la tavolozza di
    m_scene.PAINTING_PALETTE secondo (n.l + 1) / 2, emissiva, come
    m_scene.painted_face_material ma senza la grana della texture: le facce
    di Leo non hanno le UV). Valore di partenza 0."""
    mat, nodes, links = kit.new_material("M_face")
    out = nodes.new("ShaderNodeOutputMaterial")
    bsdf = nodes.new("ShaderNodeBsdfPrincipled")
    color = m_scene.linear_rgba(srgb)
    bsdf.inputs["Base Color"].default_value = color
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Specular IOR Level"].default_value = 0.2

    geo = nodes.new("ShaderNodeNewGeometry")
    facing = nodes.new("ShaderNodeVectorMath")
    facing.operation = 'DOT_PRODUCT'
    facing.inputs[1].default_value = tuple(-Vector(light_direction).normalized())
    lit = nodes.new("ShaderNodeMath")
    lit.operation = 'MULTIPLY_ADD'
    lit.inputs[1].default_value = 0.5
    lit.inputs[2].default_value = 0.5
    links.new(geo.outputs["Normal"], facing.inputs[0])
    links.new(facing.outputs["Value"], lit.inputs[0])
    ramp = nodes.new("ShaderNodeValToRGB")
    elements = ramp.color_ramp.elements
    while len(elements) < len(m_scene.PAINTING_PALETTE):
        elements.new(0.5)
    for element, (pos, rgb) in zip(elements, m_scene.PAINTING_PALETTE):
        element.position = pos
        element.color = m_scene.linear_rgba(rgb)
    links.new(lit.outputs["Value"], ramp.inputs["Fac"])
    emit = nodes.new("ShaderNodeEmission")
    links.new(ramp.outputs["Color"], emit.inputs["Color"])

    look = nodes.new("ShaderNodeMixShader")
    look.name = "Look"
    look.inputs["Fac"].default_value = 0.0
    links.new(bsdf.outputs["BSDF"], look.inputs[1])
    links.new(emit.outputs["Emission"], look.inputs[2])
    links.new(look.outputs["Shader"], out.inputs["Surface"])
    mat.diffuse_color = color
    return mat


def _backdrop(kit, room):
    """La parete di fondo della stanza di Leo, beige come il fondo del quadro:
    emissiva e fuori dalla luce, come il quadro di scene-5, col nodo 'Fade'
    (parte da 0). Restituisce (oggetto, materiale, quota del pavimento della
    stanza)."""
    slot = next(i for i, s in enumerate(room.material_slots)
                if s.material and s.material.name == ROOM_BACK_MATERIAL)
    walls = [p for p in room.data.polygons if p.material_index == slot]
    nrm = room.matrix_world.to_3x3()
    back = min(walls, key=lambda p: (nrm @ p.normal).y)       # quella che guarda verso -y
    verts = [tuple(room.matrix_world @ room.data.vertices[i].co) for i in back.vertices]
    floor_z = min((room.matrix_world @ v.co).z for v in room.data.vertices)
    mesh = bpy.data.meshes.new(kit.name("backdrop"))
    mesh.from_pydata(verts, [], [list(range(len(verts)))])
    mat, nodes, links = kit.new_material("backdrop")
    out = nodes.new("ShaderNodeOutputMaterial")
    emit = nodes.new("ShaderNodeEmission")
    emit.inputs["Color"].default_value = m_scene.linear_rgba(PAINTING_BEIGE)
    clear = nodes.new("ShaderNodeBsdfTransparent")
    fade = nodes.new("ShaderNodeMixShader")
    fade.name = "Fade"
    fade.inputs["Fac"].default_value = 0.0
    links.new(clear.outputs["BSDF"], fade.inputs[1])
    links.new(emit.outputs["Emission"], fade.inputs[2])
    links.new(fade.outputs["Shader"], out.inputs["Surface"])
    mesh.materials.append(mat)
    obj = kit.new_object("backdrop", mesh)
    m_scene.hide_from_light(obj)
    return obj, mat, floor_z


def _hole(wall):
    """Il buco del muro: (x0, x1, z0, z1, y del muro). Il muro e' un piano
    y = costante; il buco e' il contorno interno, cioe' i vertici di bordo
    (sugli spigoli di una sola faccia) che non stanno sul rettangolo esterno."""
    count = {}
    for p in wall.data.polygons:
        for e in p.edge_keys:
            count[e] = count.get(e, 0) + 1
    V = np.array([tuple(wall.matrix_world @ v.co) for v in wall.data.vertices])
    tol = 1e-4                                 # il modello di Leo ha scarti di qualche 1e-6
    if np.ptp(V[:, 1]) > tol:
        raise ValueError(f"{wall.name}: non e' un piano y = costante")
    lo, hi = V.min(axis=0), V.max(axis=0)
    border = {i for e, n in count.items() if n == 1 for i in e}
    inner = [V[i] for i in sorted(border)
             if min(abs(V[i][0] - lo[0]), abs(V[i][0] - hi[0]),
                    abs(V[i][2] - lo[2]), abs(V[i][2] - hi[2])) > tol]
    if len(inner) < 4:
        raise ValueError(f"{wall.name}: non trovo il buco")
    inner = np.array(inner)
    return inner[:, 0].min(), inner[:, 0].max(), inner[:, 2].min(), inner[:, 2].max(), float(V[0, 1])


# =============================================================================
# IL RACCORDO
# =============================================================================

def apply(assets_dir, data_file=DATA_FILE, background_corners=None, finale_floor_srgb=None,
          horizon_fog=None):
    """Il raccordo. `data_file` e' la fine della scena 6, relativa ad
    assets_dir (draft6 usa la sua): ne vengono anche il pavimento e il sole,
    intensita' del disco compresa.

    Per il pavimento chiaro di draft6: `background_corners` (sRGB, come
    BACKGROUND_CORNERS) sostituisce il fondo sfumato della scena 6, che si vede
    sopra l'orizzonte quando la camera di Leo scende (al primo fotogramma non
    si vede, il raccordo non cambia); `finale_floor_srgb` e' il colore a cui
    passa il pavimento in M_PAINTED, perche' nel buco del muro la sua striscia
    sia scura come la fascia in basso del quadro.

    `horizon_fog` (draft7): una nebbia sul pavimento lontano, perche' la linea
    dell'orizzonte non sia netta; si veda _horizon_fog per le chiavi."""
    scene = bpy.context.scene
    fps = scene.render.fps
    with open(os.path.join(assets_dir, data_file), encoding="utf-8") as f:
        d6 = json.load(f)
    if d6["fps"] != fps:
        raise ValueError(f"la scena 6 e' a {d6['fps']} fps, la 7 a {fps}")

    kit = m_scene.Kit(PREFIX, COLLECTION_NAME, assets_dir)
    kit.clear_previous_run()
    kit.new_collection(scene)
    f0 = scene.frame_start
    bridge_end = f0 + int(round(BRIDGE_SECONDS * fps))
    frames = list(range(f0, scene.frame_end + 1))

    # --- M di Leo, a riposo (al primo fotogramma non e' ancora animato) ---
    scene.frame_set(f0)
    m_empty = bpy.data.objects[M_EMPTY]
    faces = sorted((o for o in bpy.data.objects if o.name.startswith(M_FACES)), key=lambda o: o.name)
    if len(faces) != 20:
        raise RuntimeError(f"M di Leo: {len(faces)} facce '{M_FACES}*', non 20")
    dg = bpy.context.evaluated_depsgraph_get()
    pts7, edge7 = [], math.inf
    for o in faces:
        oe = o.evaluated_get(dg)
        vs = [np.array(oe.matrix_world @ v.co) for v in oe.data.vertices]
        pts7 += vs
        for p in oe.data.polygons:
            for a, b in zip(p.vertices, list(p.vertices[1:]) + [p.vertices[0]]):
                edge7 = min(edge7, float(np.linalg.norm(vs[a] - vs[b])))
    P7 = _unique(pts7)
    c7 = P7.mean(axis=0)
    P7 = P7 - c7
    P6 = _unique([np.array(v) for f in d6["faces"] for v in f])
    c6 = P6.mean(axis=0)
    P6 = P6 - c6
    k = edge7                                  # nella scena 6 lo spigolo vale 1

    # --- la camera di Leo, fotogramma per fotogramma ---
    leo_cam = scene.camera
    leo = {}
    for f in frames:
        scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        mw = leo_cam.evaluated_get(dg).matrix_world
        leo[f] = (np.array(mw.translation), mw.to_quaternion())
    lens = leo_cam.data.lens

    # --- la similitudine dal mondo della scena 6 a quello di Leo ---
    cam6 = Matrix(d6["camera"]["matrix"])
    eye6 = np.array(cam6.translation) - c6
    _, az6, _ = _spherical(eye6, np.zeros(3))
    _, az7, _ = _spherical(leo[bridge_end][0], c7)
    beta = az7 - az6
    Rb = _rz(beta)

    def to7(p):
        return c7 + k * (Rb @ (np.asarray(p, dtype=float) - c6))

    # --- la posa: M della scena 6, portato nel mondo di Leo, e' Q0 M di Leo ---
    omega = _spin_rate(d6["faces_before"], d6["faces"], fps)
    spin_total = omega * BRIDGE_SECONDS / 2.0  # rallenta fino a fermarsi: meta' strada
    target = k * (P6 @ Rb.T)
    cands = _rotations_onto(P7, target)
    if not cands or cands[0][0] > 1e-3 * k:
        raise RuntimeError("M di Leo e quello della scena 6 non combaciano: "
                           f"scarto {cands[0][0] if cands else 'n/d'}")
    good = [R for err, R in cands if err < cands[0][0] + 1e-3 * k]
    Q0 = min(good, key=lambda R: _angle(_rz(spin_total) @ R))

    def m_rotation(f):
        t = (f - f0) / fps
        u = min(t, BRIDGE_SECONDS)
        phi = omega * (u - u * u / (2.0 * BRIDGE_SECONDS))
        a = _quat(_rz(phi) @ Q0)
        return a.slerp(Quaternion(), _smoother(t / BRIDGE_SECONDS))

    # un empty nel centro di M, padre dell'empty di M di Leo: ruota durante il
    # raccordo e poi resta all'identita', cosi' dopo tutto e' come lo vuole Leo
    bridge = kit.new_object("M_bridge")
    bridge.location = tuple(c7)
    bridge.rotation_mode = 'QUATERNION'
    keys, prev = [], None
    for f in range(f0, bridge_end + 1):
        q = m_rotation(f)
        if prev is not None:
            q.make_compatible(prev)
        keys.append((f, tuple(q)))
        prev = q
    bl_anim.key_value(bridge, "rotation_quaternion", keys, interpolation='LINEAR')
    scene.frame_set(bridge_end)                # dove Leo vuole M alla fine del raccordo
    old_parent = m_empty.parent
    old_inverse = m_empty.matrix_parent_inverse.copy()
    world_before = m_empty.matrix_world.copy()
    m_empty.parent = bridge
    # con il ponte all'identita' l'empty torna dov'era: ponte @ inversa @ base
    # = vecchio padre @ vecchia inversa @ base
    m_empty.matrix_parent_inverse = Matrix.Translation(Vector(tuple(-c7))) @ (
        (old_parent.matrix_world if old_parent is not None else Matrix.Identity(4)) @ old_inverse)
    # finito il raccordo, l'empty di M dev'essere dove lo mette Leo
    scene.frame_set(bridge_end)
    drift = max(abs(a - b) for ra, rb in zip(m_empty.matrix_world, world_before) for a, b in zip(ra, rb))
    if drift > 1e-5:
        raise RuntimeError(f"dopo il raccordo M non e' nella posa di Leo (scarto {drift:.2e})")

    # --- M: il materiale della scena 6, senza ombre ---
    # alla fine la camera di Leo guarda lungo +y, come quella della scena 1:
    # la luce del quadro e' la stessa (story.LIGHT_DIRECTION)
    face_mat = _face_material(kit, d6["colors"]["face"], d6["face_roughness"], story.LIGHT_DIRECTION)
    bl_anim.key_value(face_mat.node_tree, 'nodes["Look"].inputs[0].default_value',
                      [(M_PAINTED[0], 0.0), (M_PAINTED[1], 1.0)])
    for o in faces:
        o.data.materials.clear()
        o.data.materials.append(face_mat)
        o.visible_shadow = False

    # --- gli spigoli della scena 6, figli dell'empty di M ---
    scene.frame_set(f0)
    dg = bpy.context.evaluated_depsgraph_get()
    inv = m_empty.evaluated_get(dg).matrix_world.inverted()
    edge_mat = _fading_wire_material(kit, "edge", d6["colors"]["edge"],
                                     d6["wire_specular"], d6["wire_roughness"])
    spoke_mat = _fading_wire_material(kit, "spoke", d6["colors"]["spoke"],
                                      d6["wire_specular"], d6["wire_roughness"])
    fade_keys = [(f0 + EDGES_FADE[0] * fps, 1.0), (f0 + EDGES_FADE[1] * fps, 0.0)]
    for mat in (edge_mat, spoke_mat):
        bl_anim.key_value(mat.node_tree, m_scene.FADE_PATH, fade_keys)
    for i, w in enumerate(d6["wires"]):
        verts = [tuple(inv @ Vector(tuple(to7(v)))) for v in w["verts"]]
        mesh = bpy.data.meshes.new(kit.name(f"edges_{i:02d}"))
        mesh.from_pydata(verts, [], w["polys"])
        mesh.materials.append(edge_mat)
        mesh.materials.append(spoke_mat)
        for p, smooth, spoke in zip(mesh.polygons, w["smooth"], w["spoke"]):
            p.use_smooth = smooth
            p.material_index = 1 if spoke else 0
        mesh.update()
        obj = kit.new_object(f"edges_{i:02d}", mesh, parent=m_empty)
        obj.visible_shadow = False
        bl_anim.key_visibility(obj, [(f0, True), (f0 + int(round(EDGES_FADE[1] * fps)) + 1, False)])

    # --- gli altri poliedri: pastelli con la tinta di Leo ---
    pastels = {}
    for mat in [m for m in bpy.data.materials if m.name.startswith("Colore_")]:
        bsdf = _principled(mat)
        rgb = bsdf.inputs["Base Color"].default_value if bsdf else mat.diffuse_color
        _, _, hue = _linear_to_oklch(rgb)
        color, _ = m_scene.oklch_to_linear(PASTEL_L, PASTEL_C, hue)
        pastels[mat.name] = m_scene.wire_material(kit, f"pastello_{mat.name}", color,
                                                  roughness=PASTEL_ROUGHNESS)
    for mesh in bpy.data.meshes:
        for i, mat in enumerate(mesh.materials):
            if mat is not None and mat.name in pastels:
                mesh.materials[i] = pastels[mat.name]

    # --- il finale: della stanza di Leo resta la parete di fondo ---
    backdrop, backdrop_mat, room_floor_z = _backdrop(kit, bpy.data.objects[ROOM])
    bl_anim.key_value(backdrop_mat.node_tree, m_scene.FADE_PATH, [(WALL_IN[0], 0.0), (WALL_IN[1], 1.0)])
    bl_anim.key_visibility(backdrop, [(f0, False), (WALL_IN[0], True)])

    # --- il muro nero: compare alle spalle della camera (prima si vedrebbe a
    # meta' scena, dove non c'entra), ed entra nell'inquadratura arretrando ---
    wall = bpy.data.objects[WALL]
    loc, q = leo[WALL_SHOWS]
    forward = np.array(q @ Vector((0.0, 0.0, -1.0)))
    ahead = max(float((np.array(wall.matrix_world @ v.co) - loc) @ forward) for v in wall.data.vertices)
    if ahead >= 0.0:
        raise RuntimeError(f"al fotogramma {WALL_SHOWS} il muro nero non e' alle spalle della camera: "
                           "comparirebbe nell'inquadratura")
    bl_anim.key_visibility(wall, [(f0, False), (WALL_SHOWS, True)])

    # --- via l'ambiente di Leo ---
    for name in LEO_REMOVE:
        obj = bpy.data.objects.get(name)
        if obj is not None:
            bpy.data.objects.remove(obj, do_unlink=True)

    # --- la camera di render: quella di Leo, col raccordo all'inizio ---
    eye6_7 = to7(np.array(cam6.translation))
    s_d, s_az, s_el = _spherical(eye6_7, c7)
    rig = m_scene.CameraRig('PERSP', s_d, 36.0, (scene.render.resolution_x, scene.render.resolution_y))
    depth = d6["background"]["depth"]
    cam = rig.build(kit, Vector(tuple(eye6_7)), clip_end=depth + 2.0 * FLOOR_SIZE)
    cam.data.lens = lens
    if abs(d6["camera"]["lens"] - lens) > 1e-6:
        raise ValueError(f"focali diverse: scena 6 {d6['camera']['lens']}, Leo {lens}")
    cam.rotation_mode = 'QUATERNION'
    locs, rots, prev = [], [], None
    for f in frames:
        loc, q = leo[f]
        if f < bridge_end:
            w = _smoother((f - f0) / (bridge_end - f0))
            l_d, l_az, l_el = _spherical(loc, c7)
            daz = (l_az - s_az + math.pi) % (2.0 * math.pi) - math.pi
            dd = math.exp(math.log(s_d) + (math.log(l_d) - math.log(s_d)) * w)
            az, el = s_az + daz * w, s_el + (l_el - s_el) * w
            loc = c7 + dd * np.array([math.cos(el) * math.cos(az), math.cos(el) * math.sin(az), math.sin(el)])
            q = _look_at(loc, c7)
        q = q.copy()
        if prev is not None:
            q.make_compatible(prev)
        prev = q
        locs.append((f, tuple(loc)))
        rots.append((f, tuple(q)))
    bl_anim.key_value(cam, "location", locs, interpolation='LINEAR')
    bl_anim.key_value(cam, "rotation_quaternion", rots, interpolation='LINEAR')
    bg = d6["background"]
    corners = background_corners or {kk: tuple(v) for kk, v in bg["corners"].items()}
    m_scene.build_background(kit, rig, cam, lens, depth, corners, bg["bleed"])

    # --- il mondo della scena 6 ---
    sun = Rb @ np.array(d6["toward_sun"])
    m_scene.setup_sky_world(kit, math.asin(sun[2]), m_scene.sky_rotation(sun), d6["sky_strength"],
                            sun_size=math.radians(d6["sun_size_deg"]),
                            sun_intensity=d6.get("sun_intensity", 1.0))
    fl = d6["floor"]
    floor = m_scene.build_floor(kit, d6["colors"]["floor"], fl["roughness"], fl["specular"], FLOOR_SIZE)
    z6 = c7[2] + k * (fl["z"] - c6[2])         # la quota della scena 6...
    floor.location = (c7[0], c7[1], z6)
    if horizon_fog is not None:
        _horizon_fog(floor.active_material, **horizon_fog)
    if finale_floor_srgb is not None:
        floor_bsdf = _principled(floor.active_material)
        bl_anim.key_value(floor.active_material.node_tree,
                          f'nodes["{floor_bsdf.name}"].inputs["Base Color"].default_value',
                          [(M_PAINTED[0], m_scene.linear_rgba(d6["colors"]["floor"])),
                           (M_PAINTED[1], m_scene.linear_rgba(finale_floor_srgb))])
    # ... e quella a cui scende (si veda FLOOR_DOWN): dall'ultima camera, la
    # linea dove il pavimento incontra la parete di fondo si vede nel buco del
    # muro all'altezza della fascia scura del quadro
    x0, x1, z0, z1, y_wall = _hole(wall)
    eye = leo[frames[-1]][0]
    y_back = backdrop.data.vertices[0].co.y
    z_line = z0 + PAINTING_STRIP * (z1 - z0)
    floor_z = eye[2] + (z_line - eye[2]) * (y_back - eye[1]) / (y_wall - eye[1])
    if floor_z < room_floor_z:
        raise RuntimeError(f"il pavimento scenderebbe a {floor_z:.2f}, sotto la parete beige "
                           f"({room_floor_z:.2f}): fra i due si vedrebbe il cielo")
    bl_anim.key_value(floor, "location",
                      [(f, (c7[0], c7[1], z6 + (floor_z - z6) * _smoother(
                          (f - FLOOR_DOWN[0]) / (FLOOR_DOWN[1] - FLOOR_DOWN[0]))))
                       for f in range(FLOOR_DOWN[0], FLOOR_DOWN[1] + 1)], interpolation='LINEAR')
    scene.render.engine = 'CYCLES'
    m_scene.use_cycles(scene, CYCLES_SAMPLES)
    scene.view_settings.view_transform = 'Standard'
    scene.view_settings.look = 'None'
    gl = d6["glare"]
    if hasattr(scene, "compositing_node_group"):
        m_scene.setup_glare(kit, scene, gl["threshold"], gl["strength"], gl["size"])
    else:
        # Leo lavora con un Blender precedente al 5: li' il compositor ha
        # un'altra API. Il bagliore serve solo ai lati accesi, che qui non ci sono
        print("[raccordo_6_7] Blender prima del 5.0: niente bagliore del compositor")

    scene.frame_set(f0)
    print(f"[raccordo_6_7] M di Leo = M della scena 6 x {k:.4f}, girato di {math.degrees(beta):.1f} gradi "
          f"attorno alla verticale; M gira a {math.degrees(omega):.1f} gradi/s, nel raccordo ruota "
          f"di {math.degrees(_angle(_rz(spin_total) @ Q0)):.1f} gradi verso la posa di Leo; "
          f"raccordo fotogrammi {f0}-{bridge_end}, spigoli via a {EDGES_FADE[1]:.1f} s; "
          f"{len(pastels)} pastelli; il pavimento scende da {z6:.2f} a {floor_z:.2f} "
          f"(fotogrammi {FLOOR_DOWN[0]}-{FLOOR_DOWN[1]}), la parete beige compare a {WALL_IN}, "
          f"il muro nero a {WALL_SHOWS}, M coi colori del quadro a {M_PAINTED}")
