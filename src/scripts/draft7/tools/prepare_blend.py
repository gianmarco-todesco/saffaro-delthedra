"""
prepare_blend.py -- costruisce una scena di draft7 e ne salva il .blend pronto
per il render finale (che l'utente fa sulle macchine AWS: qui non si rende).

    blender -b --factory-startup --python prepare_blend.py -- <scene-N.py> <scene-N.blend> <N>

Le convenzioni (2026-11-28):
* Cycles, sulla GPU (scene.cycles.device = 'GPU'): lo imposta gia' la scena
  con m_scene.use_cycles, qui si controlla;
* risoluzione al 50%;
* uscita: sequenza di PNG accanto al .blend, //frames/scene_<N>_####.png.

Il tipo di GPU (OptiX, CUDA...) non sta nel .blend ma nelle preferenze di
Blender della macchina che rende: la si controlla qui solo per sapere che su
questa macchina la scena vede una GPU.
"""

import sys
import bpy

argv = sys.argv[sys.argv.index("--") + 1:]
script, out, n = argv[0], argv[1], argv[2]

for o in list(bpy.data.objects):
    bpy.data.objects.remove(o, do_unlink=True)
txt = bpy.data.texts.load(script)
exec(compile(txt.as_string(), script, "exec"), {"__name__": "__main__"})

scene = bpy.context.scene
scene.render.engine = 'CYCLES'
scene.cycles.device = 'GPU'
scene.render.resolution_percentage = 50
scene.render.image_settings.file_format = 'PNG'
scene.render.filepath = f"//frames/scene_{n}_"
scene.render.use_file_extension = True

prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.refresh_devices()
gpus = [d.name for d in prefs.devices if d.use and d.type != 'CPU']
if prefs.compute_device_type == 'NONE' or not gpus:
    raise RuntimeError(f"nessuna GPU attiva su questa macchina (compute_device_type = {prefs.compute_device_type})")

bpy.ops.wm.save_as_mainfile(filepath=out)
r = scene.render
print(f"[prepare_blend] {out}: {r.engine}, device {scene.cycles.device} ({prefs.compute_device_type}: "
      f"{', '.join(gpus)}), {scene.cycles.samples} campioni, {r.resolution_x}x{r.resolution_y} al "
      f"{r.resolution_percentage}%, fotogrammi {scene.frame_start}-{scene.frame_end} a {r.fps} fps, "
      f"uscita {r.filepath}#### ({r.image_settings.file_format})")
