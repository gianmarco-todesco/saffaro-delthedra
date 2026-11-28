"""
draft7_world.py -- la luce di draft7.

Decisione del 2026-11-28, dopo il confronto su un fotogramma della scena 2
(cielo + sole di draft6; solo sole; sole + luce del cielo senza ombre; la
stessa con sole caldo e cielo azzurro): resta la luce di draft6, cielo e
sole (USE_SKY = True). Era la piu' bella, e non ha le ombre doppie che si
volevano togliere. Con USE_SKY sun_only non fa niente e FLOOR_SRGB e'
quello di draft6; la prova del solo sole resta qui sotto, a portata di
mano.

La prova del solo sole:

Col cielo di draft6 (la Sky Texture del mondo) la luce era due: il disco del
sole e la volta azzurra, che schiariva le ombre e dava al pavimento una
seconda luce, diffusa (2026-11-28, prima in draft7/scene-2). Qui il cielo
resta nel mondo ma lo vede solo la camera (dove non c'e' altro davanti: nelle
scene col piano di fondo non lo vede nessuno), e la luce la fa una lampada Sun
nella direzione e col disco del sole del cielo.

SUN_STRENGTH e FLOOR_SRGB sono tarati insieme su draft7/scene-2 (il
pavimento inclinato del mondo virtuale, il sole a 30 gradi sopra di lui):
il pavimento al sole esce come col cielo di draft6, sRGB (194, 193, 203)
circa. Senza la volta azzurra il colore lo deve dare il materiale, che e'
piu' azzurro di draft6_world.FLOOR_SRGB. Le ombre vengono piu' scure e piu'
nette, grigie invece che azzurre.
"""

import math

import bpy
from mathutils import Vector

import draft6_world

USE_SKY = True                     # la luce di draft6: il cielo e il suo sole (si veda in testa)

SUN_STRENGTH = 5.0                 # W/m2 della lampada (solo sole)
FLOOR_SRGB = draft6_world.FLOOR_SRGB if USE_SKY else (216, 215, 225)   # il materiale del pavimento


def sun_only(kit, toward_sun, sun_size_deg):
    """Dopo m_scene.setup_sky_world: il mondo smette di illuminare (lo vede
    solo la camera) e la luce la fa una lampada Sun. toward_sun e' la
    direzione dal centro verso il sole, nel mondo; sun_size_deg il diametro
    del disco. Restituisce la lampada; con USE_SKY non fa niente (None)."""
    if USE_SKY:
        return None
    world = bpy.context.scene.world
    nodes, links = world.node_tree.nodes, world.node_tree.links
    bg = next(n for n in nodes if n.type == 'BACKGROUND')
    path = nodes.new("ShaderNodeLightPath")
    strength = nodes.new("ShaderNodeMath")
    strength.operation = 'MULTIPLY'
    strength.inputs[1].default_value = bg.inputs["Strength"].default_value
    links.new(path.outputs["Is Camera Ray"], strength.inputs[0])
    links.new(strength.outputs[0], bg.inputs["Strength"])
    lamp = bpy.data.lights.new(kit.name("sun"), 'SUN')
    lamp.energy = SUN_STRENGTH
    lamp.angle = math.radians(sun_size_deg)
    sun = kit.new_object("sun", lamp)
    sun.rotation_mode = 'QUATERNION'
    # la luce va lungo il -Z della lampada: dal sole verso la scena
    sun.rotation_quaternion = (-Vector(tuple(toward_sun))).to_track_quat('-Z', 'Y')
    return sun
