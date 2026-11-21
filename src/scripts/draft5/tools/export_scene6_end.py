"""
export_scene6_end.py -- l'ultimo fotogramma di draft5/scene-6.py, come dati,
per il raccordo di draft5/scene-7.py (src/libs/raccordo_6_7.py).

Costruisce scene-6 in un Blender senza finestra e salva in
saffaro/assets/data-raccordo/scene6_end.json:

* la camera (matrice nel mondo, focale);
* M: i vertici delle 20 facce nel mondo, all'ultimo fotogramma e a quello
  prima (da li' il raccordo ricava la velocita' con cui M gira);
* gli spigoli: per ognuno dei 20 oggetti-bordo la mesh valutata (forma,
  smooth, e per ogni faccia se e' della spezzata esterna o un raggio);
* il sole (direzione verso il sole), il pavimento, il fondo.

Si rilancia ogni volta che cambia la fine di scene-6:

  blender -b --factory-startup --python export_scene6_end.py

Per un'altra scena 6 (per esempio quella di draft6) si danno lo script e il
file d'uscita, relativo a saffaro/assets:

  blender -b --factory-startup --python export_scene6_end.py --       ../../draft6/scene-6.py data-raccordo/scene6_end_draft6.json
"""

import bpy
import json
import math
import os
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
# tools -> draft5 -> scripts -> src -> saffaro-delthedra -> saffaro
SAFFARO = HERE
for _ in range(5):
    SAFFARO = os.path.dirname(SAFFARO)
_ARGS = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
SCENE6 = (os.path.abspath(os.path.join(HERE, _ARGS[0])) if _ARGS
          else os.path.join(os.path.dirname(HERE), "scene-6.py"))
OUT = os.path.join(SAFFARO, "assets", *(_ARGS[1].split("/") if len(_ARGS) > 1
                                       else ("data-raccordo", "scene6_end.json")))

# --- costruisce scene-6 (come quando la si lancia dallo script editor) ---
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
txt = bpy.data.texts.load(SCENE6)
g = {"__name__": "__main__"}
exec(compile(txt.as_string(), SCENE6, "exec"), g)

scene = bpy.context.scene
last = scene.frame_end


def r6(x):
    return round(float(x), 6)


def faces_world(frame):
    scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    for o in sorted(bpy.data.objects, key=lambda o: o.name):
        if not o.name.startswith(g["FAN_PREFIX"] + "_") or o.type != 'MESH':
            continue
        oe = o.evaluated_get(dg)
        m = oe.to_mesh()
        out.append([[r6(c) for c in (oe.matrix_world @ v.co)] for v in m.vertices])
        oe.to_mesh_clear()
    return out


before = faces_world(last - 1)
faces = faces_world(last)

dg = bpy.context.evaluated_depsgraph_get()
cam = scene.camera.evaluated_get(dg)

# i bordi: le facce dei materiali dei lati e degli angoli sono la spezzata
# esterna (EDGE_SRGB), quelle del materiale 'spoke' sono i raggi (SPOKE_SRGB)
wires = []
for o in sorted(bpy.data.objects, key=lambda o: o.name):
    if not o.name.startswith(g["WIRE_PREFIX"] + "_") or o.type != 'MESH':
        continue
    oe = o.evaluated_get(dg)
    glow = [float(oe.get(f"glow{i}", 0.0)) for i in range(3)]
    if max(glow) > 1e-6:
        raise RuntimeError(f"{o.name}: all'ultimo fotogramma un lato e' ancora acceso ({glow})")
    m = oe.to_mesh()
    slots = [s.material.name if s.material else "" for s in o.material_slots]
    wires.append({
        "verts": [[r6(c) for c in (oe.matrix_world @ v.co)] for v in m.vertices],
        "polys": [list(p.vertices) for p in m.polygons],
        "smooth": [bool(p.use_smooth) for p in m.polygons],
        "spoke": [slots[p.material_index].endswith("_spoke") for p in m.polygons],
    })
    oe.to_mesh_clear()

sky = next(n for n in scene.world.node_tree.nodes if n.type == 'TEX_SKY')
e, r = sky.sun_elevation, sky.sun_rotation
data = {
    "source": os.path.relpath(SCENE6, os.path.dirname(os.path.dirname(HERE))).replace(os.sep, "/"),
    "frame": last,
    "fps": scene.render.fps,
    "camera": {"matrix": [[r6(x) for x in row] for row in cam.matrix_world],
               "lens": cam.data.lens},
    "faces": faces,
    "faces_before": before,
    "wires": wires,
    "colors": {"face": list(g["FACE_SRGB"]), "edge": list(g["EDGE_SRGB"]),
               "spoke": list(g["SPOKE_SRGB"]), "floor": list(g["FLOOR_SRGB"])},
    "face_roughness": g["FACE_ROUGHNESS"],
    "wire_specular": g["WIRE_SPECULAR"], "wire_roughness": g["WIRE_ROUGHNESS"],
    # la direzione verso il sole, nella convenzione di m_scene.sky_rotation
    "toward_sun": [r6(math.cos(e) * math.sin(r)), r6(math.cos(e) * math.cos(r)), r6(math.sin(e))],
    "sky_strength": g["SKY_STRENGTH"], "sun_size_deg": g["SUN_SIZE_DEG"],
    "sun_intensity": float(sky.sun_intensity),
    "floor": {"z": -g["FLOOR_BELOW"], "roughness": g["FLOOR_ROUGHNESS"],
              "specular": g["FLOOR_SPECULAR"]},
    "background": {"corners": {k: list(v) for k, v in g["BACKGROUND_CORNERS_SRGB"].items()},
                   "bleed": g["BACKGROUND_BLEED"], "depth": g["BACKGROUND_DEPTH"]},
    "glare": {"threshold": g["GLARE_THRESHOLD"], "strength": g["GLARE_STRENGTH"],
              "size": g["GLARE_SIZE"]},
}
os.makedirs(os.path.dirname(OUT), exist_ok=True)
with open(OUT, "w", encoding="utf-8") as f:
    json.dump(data, f, separators=(",", ":"))
print(f"[export_scene6_end] fotogramma {last}: {len(faces)} facce, {len(wires)} bordi -> {OUT}")
