"""
draft6_world.py -- il pavimento e il sole di tutte le scene di draft6, in un
posto solo: cambiandoli qui cambiano dappertutto, e i raccordi restano.

Il sole (SUN_INTENSITY, l'intensita' del disco nella Sky Texture) e' il piu'
forte che non brucia le facce: con 1, una faccia chiara girata verso il sole
passava il bianco (scene 4 e 5 fino al 3%, scena 7 fino al 26% dei pixel). Si
e' provato su due o tre fotogrammi per scena, i peggiori, col pavimento gia'
compensato: a 0,25 nella scena 7 restava lo 0,3% di pixel bianchi, a 0,2
nessuno (2026-11-21).

Col sole piu' debole il pavimento si scurisce (lo illumina soprattutto il
cielo): FLOOR_SRGB e' il colore del materiale che lo riporta, nell'immagine,
dov'era col sole pieno e il colore (125, 132, 150), misurato sul pavimento
vuoto della scena 4. Quello che si vede e' piu' azzurro di questo colore:
e' la luce del cielo.
"""

SUN_INTENSITY = 0.2
FLOOR_SRGB = (226, 217, 212)
