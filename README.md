# Weltgenerator (Prototyp)

Erzeugt aus einem Seed eine Fantasy-Welt als reine Objektstruktur: Platten, Höhen, Klima, Flüsse,
Biome, Gesteinsschichten, Erze, Höhlen, Ley-Linien, Völker und Ruinen. Voxel werden pro Chunk auf
Abruf berechnet. Keine Grafik, nur Daten. Benötigt Python 3.11+ und numpy.

## Benutzen

```bash
python -m worldgen --seed 7 --map                 # Welt erzeugen, Textkarte ausgeben
python -m worldgen --seed 7 --size pocket --map   # Weltgrößen wie in Dwarf Fortress, oder eine Zahl
python -m worldgen --seed 7 --tile 66 71         # eine Kachel, ihre Schichten und ein Voxel-Chunk
python -m worldgen --seed 7 --area 1062 1142 4 4   # Startgebiet: RX RY BREITE HÖHE in Regionskacheln
python -m worldgen --seed 7 --out out/seed7       # world.json, fields.npz, map.txt schreiben
python -m pytest tests                            # Tests
```

```python
from worldgen import WorldConfig, generate_world

world = generate_world(WorldConfig.preset("medium", seed=7))   # pocket, smaller, small, medium, large
area = world.area_of_tile(66, 71)   # Startgebiet, 4 x 4 Regionskacheln = 192 x 192 x 352 Voxel
east = world.area(area.rx + 4, area.ry)   # Nachbargebiet, schließt nahtlos an
area.summary(world)                  # Kacheln, Oberfläche, Lagerstätten
world.summary()                      # Kennzahlen
world.tile(66, 71)                  # Tile: Höhe, Klima, Biom, Region, Magie ...
world.column(66, 71)                # StrataColumn: Boden und Gesteinsschichten
chunk = world.chunk_of_tile(66, 71) # Chunk: eine Regionskachel, 48 x 48 x 352 Voxel
chunk.column_runs(0, 0)              # eine Voxelsäule, lauflängenkodiert
chunk.deposits                       # Erzadern und Nester in diesem Chunk
world.voxel(53400, 84000, 150)       # einzelner Voxel in Weltkoordinaten
world.rivers, world.regions, world.civilizations, world.sites, world.events
```

## Maßstab (wie Dwarf Fortress)

| Ebene | Größe | Wird berechnet |
| --- | --- | --- |
| Welt | 17, 33, 65, 129 oder 257 Weltkacheln pro Seite (Pocket bis Large), frei wählbar | einmal, grob: Platten, Klima, Flüsse, Biome, Provinzen, Geschichte |
| Weltkachel | 16 x 16 Regionskacheln | als Felder und Objekte |
| Regionskachel | 48 x 48 Voxelsäulen, 352 Ebenen | im Detail, erst bei Abruf (`world.chunk`) |
| Startgebiet | 4 x 4 Regionskacheln (1 bis 16 pro Seite) | im Detail, erst bei Abruf (`world.area`) |

Die Karte ist ein Planet in Zylinderprojektion: Ost- und Westrand schließen aneinander an (`wrap_x`),
die Breitengrade laufen von 75° Nord bis 75° Süd, die Pole liegen jenseits der Polarmeere am oberen
und unteren Rand. Ein Startgebiet darf über die Datumsgrenze reichen.

Ein Startgebiet ist nur ein Fenster auf die Welt. Jede Regionskachel hängt allein von Konfiguration und
Position ab, deshalb passen Gebiete nahtlos aneinander, egal in welcher Reihenfolge sie entstehen.

## Aufbau

| Datei | Inhalt |
| --- | --- |
| `worldgen/config.py` | alle Parameter einer Welt |
| `worldgen/core.py` | Seed-Ableitung, kohärentes Rauschen, Hilfsfunktionen |
| `worldgen/model.py` | Objektmodell: `World`, `Tile`, `Plate`, `River`, `Region`, `StrataColumn`, `Deposit`, `Site` ... |
| `worldgen/stages/tectonics.py` | Platten, Kollisionen, Rohhöhen, Vulkanismus |
| `worldgen/stages/hydrology.py` | Erosion, Abfluss, Flüsse, Seen |
| `worldgen/stages/climate.py` | Temperatur, Wind und Regen, Drainage, Wildheit, arkane Strömung |
| `worldgen/stages/biomes.py` | Biome nach Dwarf-Fortress-Regeln, benannte Regionen |
| `worldgen/stages/geology.py` | geologische Provinzen, Schichtsäulen, Höhlenebenen |
| `worldgen/stages/history.py` | vorläufig: Vorläuferkultur, Zivilisationen, Kriege, Ruinen |
| `worldgen/voxel.py` | Chunk-Erzeugung: Schichten, Magma, Höhlen, Lagerstätten, Flüsse, Seen |
| `worldgen/data/materials.py` | Gesteine, Erze, Edelsteine, arkane Minerale und ihre Wirtsgesteine |
| `worldgen/data/races.py` | Völker aus Dwarf Fortress und Wizardry |

Felder liegen als numpy-Arrays in `world.fields`, indiziert mit `[y, x]`. Chunks sind `[x, y, z]`.
Plan und Architektur stehen im Dokument "Weltgenerator: Plan und Architektur".
