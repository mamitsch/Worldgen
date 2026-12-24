# Weltgenerator (Prototyp)

Erzeugt aus einem Seed eine Fantasy-Welt als reine Objektstruktur: Platten, Höhen, Klima, Flüsse,
Biome, Vegetation, Gesteinsschichten, Grundwasserleiter, Erze, Höhlen mit eigener Flora, Ley-Linien,
Völker und Ruinen. Voxel werden pro Chunk auf Abruf berechnet. Keine Grafik, nur Daten. Benötigt Python 3.11+ und numpy.

## Benutzen

```bash
python -m worldgen --seed 7 --map                 # Welt erzeugen, Textkarte ausgeben
python -m worldgen --seed 7 --size pocket --map   # Weltgrößen wie in Dwarf Fortress, oder eine Zahl
python -m worldgen --seed 7 --tile 66 71         # eine Kachel, ihre Schichten und ein Voxel-Chunk
python -m worldgen --seed 7 --area 1062 1142 4 4   # Startgebiet: RX RY BREITE HÖHE in Regionskacheln
python -m worldgen --seed 7 --area 1062 1142 4 4 --level 1   # dasselbe mit Monsterstufe der Zelle (1 bis 20, 0 = Wildnis)
python -m worldgen --seed 7 --out out/seed7       # world.json, fields.npz, map.txt schreiben
python -m worldgen.balance                        # Mineralbilanz: Soll und Ist je Mineral
python -m worldgen --seed 7 --legends             # Völker, Kriege, Ruinen, Artefakte, verlorene Bücher
python -m worldgen --seed 7 --civ 0               # Chronik eines Volkes
python -m worldgen --seed 7 --site 12             # ein Ort oder eine Ruine mit Grundriss
python -m pytest tests                            # Tests
```

```python
from worldgen import WorldConfig, generate_world

world = generate_world(WorldConfig.preset("medium", seed=7))   # pocket, smaller, small, medium, large
area = world.area_of_tile(66, 71)   # Startgebiet, 4 x 4 Regionskacheln = 192 x 192 x 352 Voxel
east = world.area(area.rx + 4, area.ry)   # Nachbargebiet, schließt nahtlos an
area.summary(world)                  # Kacheln, Oberfläche, Grundwasser, Fluss, Flora, Lagerstätten
area.water_table, area.aquifer       # Grundwasserspiegel (z) und Grundwasserleiter (0, 1 leicht, 2 stark) je Säule
area.aquifer_mask()                  # wasserführende Voxel
area.river_level                     # Wasserspiegel des Flusses je Säule, -1 ohne Fluss
area.plants                          # Plant: Bäume, Sträucher, Kräuter, Höhlenpilze mit Art und Position
area.creatures                       # Creature: Tiere und Monster in Rudeln, mit Art, Stufe, Position, Herkunft
area.level, area.level_map           # Monsterstufe der Zelle und Stufe jeder Säule (steigt zum Rand zur Wildnisstufe)
area.fauna_summary(), area.packs()   # Kennzahlen der Fauna; Kreaturen nach Rudel
world.area(rx, ry, 4, 4, level=5)    # Nachbarzelle mit eigener Stufe, schließt trotzdem nahtlos an
world.fauna(66, 71, level=3)         # Kreaturen einer Weltkachel je Lebensraum mit Anteilen
area.surface_resources()             # Linsen, Seifen und Ausbisse an der Oberfläche
world.flora(66, 71)                  # Arten einer Weltkachel mit Anteilen
world.aquifers, world.caverns        # Grundwasserleiter; Höhlenebenen mit ihrer Flora
world.summary()                      # Kennzahlen
world.tile(66, 71)                  # Tile: Höhe, Klima, Biom, Region, Magie ...
world.column(66, 71)                # StrataColumn: Boden und Gesteinsschichten
chunk = world.chunk_of_tile(66, 71) # Chunk: eine Regionskachel, 48 x 48 x 352 Voxel
chunk.column_runs(0, 0)              # eine Voxelsäule, lauflängenkodiert
chunk.deposits                       # Erzadern und Nester in diesem Chunk
world.voxel(53400, 84000, 150)       # einzelner Voxel in Weltkoordinaten
world.rivers, world.regions, world.civilizations, world.sites, world.events
world.figures, world.dynasties, world.religions, world.deities      # Geschichte, alles über ids verknüpft
world.artifacts, world.books, world.trade_routes, world.wars
plan = world.site_plan(12)           # Grundriss eines Ortes: Räume, Zustand, Fundstücke, Gräber
plan.rooms, plan.features, plan.grid(0)
world.language("dwarf").compound("iron", "hold")   # ("Kazgul", "Ironhold"): Name und Bedeutung
```

## Spiel-UI (Prototyp)

`gameui/` ist eine einfache Oberfläche mit pygame-ce (`pip install pygame-ce`). Sie liest nur aus dem
Generator, der selbst ohne Grafik bleibt.

```bash
python -m gameui --seed 7 --size smaller          # Fenster öffnen, Start in einer Siedlung
python -m gameui --tile 10 16                     # Start in einer bestimmten Weltkachel
python -m gameui --screenshot bild.png --tab 1    # ein Bild rendern, ohne Bildschirm
```

Links die Karte von oben (Umgebung der Gruppe, mit `M` die Weltkarte), rechts die Gruppe mit den Reitern
Character, Inventory, Spellbook, Skills und Journal, unten Protokoll und Aktionsleiste. Bewegen mit
Pfeiltasten oder WASD, `1` bis `6` wählt die Figur, `Tab` den Reiter, Klick auf die Karte sieht nach.

| Datei | Inhalt |
| --- | --- |
| `gameui/party.py` | Sichtmodell der Gruppe (`Character`, `Item`, `Spell`, `Skill`) und Platzhalter-Gruppe |
| `gameui/game.py` | Spielzustand und Aktionen, ohne pygame: Bewegen, Umsehen, Suchen, Sammeln, Rasten, Reisen |
| `gameui/combat.py` | Kampfablauf ohne pygame: Befehle je Figur, Ziele, Runden; Platzhalter-Würfel |
| `gameui/mapview.py` | Zeichnen der Umgebung, der Weltkarte und des Kampfbilds |
| `gameui/app.py` | Fenster, Aufteilung, Reiter, Eingaben |

Tiere und Monster der Umgebung kommen aus dem Generator (`area.creatures`): Tiere als Kreise, alles andere
als Rauten, die Farbe zeigt die Stufe. Die Zelle, in der die Gruppe startet, hat die Startstufe, alle
anderen die Wildnisstufe. Die Kreaturen stehen noch still.

**Kampf.** Tritt die Gruppe neben ein feindliches Wesen (alles außer gewöhnlichen Tieren) oder greift
sie mit `Attack` an, weicht die Karte dem Kampfbild: die Gegner in bis zu vier Gruppen, rechts bleibt die
Gruppe. Wie in Wizardry bekommt jede Figur der Reihe nach einen Befehl (Fight, Parry, Spell, Use, Run),
die Aktionsleiste zeigt immer die Befehle der Figur, die dran ist. Danach läuft die Runde ab und steht im
Protokoll. `gameui/combat.py` trennt den Ablauf (`Battle`) von den Würfeln (`PlaceholderEncounter`, nur
ein Platzhalter, bis das Charakter- und Kampfsystem angeschlossen ist). `python -m gameui --battle`
startet direkt in einem Kampf.

Die Gruppe ist ein Platzhalter im Stil von Wizardry 7. Die echten Regeln werden angeschlossen, sobald das
Charakter- und Kampfsystem da ist; neue Aktionen kommen in `default_actions()`.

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
| `worldgen/stages/hydrology.py` | Erosion, Abfluss, Flüsse mit Wasserspiegel, Seen |
| `worldgen/stages/climate.py` | Temperatur, Wind und Regen, Drainage, Wildheit, arkane Strömung |
| `worldgen/stages/biomes.py` | Biome nach Dwarf-Fortress-Regeln, benannte Regionen |
| `worldgen/stages/vegetation.py` | Pflanzendecke, Baumbestand, Arten je Kachel |
| `worldgen/stages/geology.py` | geologische Provinzen, Schichtsäulen, Höhlenebenen und ihre Flora |
| `worldgen/stages/groundwater.py` | Grundwasserspiegel und Grundwasserleiter |
| `worldgen/stages/history.py` | Einstieg der Geschichtsstufe |
| `worldgen/history/sim.py` | Simulation Jahr für Jahr: Herrscher, Dynastien, Glaube, Handel, Kriege, Werke, Katastrophen, Zerfall |
| `worldgen/history/records.py` | Objekte der Geschichte: `Figure`, `Dynasty`, `Religion`, `Deity`, `Artifact`, `Book`, `TradeRoute`, `War` |
| `worldgen/history/ruins.py` | Grundriss eines Ortes nach Baukultur, Räume nach Geschichte, Zustand nach Untergangsursache |
| `worldgen/history/legends.py` | Lesetexte aus den Objekten |
| `worldgen/language.py` | Sprache je Volk: Lautsystem und Wortschatz, Namen mit Bedeutung |
| `worldgen/data/cultures.py` | Regierungsform, Lebensspanne, Bauweise, Glaube und Handwerk je Volk |
| `worldgen/voxel.py` | Chunk-Erzeugung: Schichten, Magma, Höhlen, Lagerstätten, Flüsse, Seen, Grundwasser, Pflanzen |
| `worldgen/balance.py` | misst die Häufigkeit der Minerale und kalibriert die Platzierung |
| `worldgen/data/materials.py` | Gesteine, Erze, Edelsteine, arkane Minerale, Wirtsgesteine, Sollhäufigkeit, Oberflächenvorkommen |
| `worldgen/data/balance_table.py` | erzeugte Kalibriertabelle, mit `python -m worldgen.balance --write` neu schreiben |
| `worldgen/stages/fauna.py` | Wildnisstufe der Welt, Stufe einer Zelle, Kreaturen je Kachel, Rudel im Startgebiet |
| `worldgen/data/fauna.py` | 257 Kreaturen: Tierwelt aus Dwarf Fortress, Monster aus Wizardry 1 und 6 bis 8, je mit Stufe |
| `worldgen/data/flora.py` | Pflanzenarten der Biome und der drei Höhlenebenen |
| `worldgen/data/races.py` | Völker aus Dwarf Fortress und Wizardry |

Felder liegen als numpy-Arrays in `world.fields`, indiziert mit `[y, x]`. Chunks sind `[x, y, z]`.
Plan und Architektur stehen im Dokument "Weltgenerator: Plan und Architektur".

## Geologie im Detail

- **Minerale.** Jedes Mineral hat eine Sollhäufigkeit (`abundance`), ein Tiefenfenster und optional eine
  tektonische Vorliebe. Weil Wirtsgesteine verschieden häufig sind, teilt der Generator das Soll durch
  die gemessene Eignung (`balance_table.py`). Langsames Rauschen bildet Reviere: manche Gegend ist reich
  an einem Mineral, manche leer. `mineral_richness` und `mineral_scarcity` stellen die Gesamtmenge ein.
- **Grundwasser.** Der Grundwasserspiegel liegt in feuchten Niederungen und an Flüssen flach, unter
  Wüsten und Hängen tief. Grundwasserleiter gibt es in durchlässigem Boden, porösem Sedimentgestein und
  Karst. Wie in Dwarf Fortress sind die meisten leicht, wenige stark.
- **Flüsse.** Jede Flusskachel hat einen Wasserspiegel, der flussabwärts nie steigt. In den Voxeln wird
  er entlang des Laufs interpoliert, das Gelände richtet sich nach dem Fluss: Täler, wo es höher liegt,
  Uferwälle, wo es tiefer liegt.
- **Pflanzen.** Pflanzendecke und Baumbestand folgen Feuchte, Wärme und Biom. Einzelne Pflanzen
  entstehen erst im Startgebiet. Die drei Höhlenebenen haben eigene Pilzflora, gesegnete, verderbte
  und stark arkane Gegenden eigene Arten.
- **Oberfläche.** Linsen im Boden (Ton, Torf, Raseneisenerz, Salz, Schwefel, Bauxit, Kaolin), Seifen in
  Flussbetten (Gold, Zinnstein, Platin, Edelsteine) und Ausbisse von Lagerstätten.

## Fauna und Monsterstufe

- **Kreaturen.** Jede Art hat eine Stufe von 1 (Hase, Bubbly Slime) bis 20 (Bronzekoloss), Lebensräume
  (Biome, Fluss, See, Meer, Höhlenebene 1 bis 3), ein Medium (Land, Wasser, Luft) und eine Rudelgröße.
  Die Tierwelt und die niedrigen Stufen kommen aus Dwarf Fortress, die meisten Monster ab Stufe 3 aus
  Wizardry. Riesentiere und Tiermenschen gibt es wie in Dwarf Fortress nur in wilden Gegenden, Untote
  nur in verderbten, Konstrukte und Dämonen nur bei starker arkaner Strömung.
- **Stufe einer Zelle.** `level` ist ein Eingabewert des Startgebiets. Er gilt in der Mitte. Zum Rand
  hin geht er in die Wildnisstufe über (`wild_level`, ein Feld der Weltkarte aus Wildheit, Gesinnung und
  arkaner Strömung, meist 3 bis 10), der äußerste Streifen hat genau die Wildnisstufe. Ein Startgebiet
  der Stufe 1 hat deshalb innen harmlose Tiere und am Rand stärkere Monster. Weil die Wildnisstufe nur
  vom Ort abhängt, passen Nachbarzellen an der Grenze immer zusammen, egal welche Stufe sie haben und
  in welcher Reihenfolge sie entstehen. Jede Höhlenebene liegt zwei Stufen höher (`cavern_level_step`).
- **Auswahl.** An einem Ort der Stufe N lebt nichts über Stufe N + 1. Gewöhnliche Tiere stellen bei
  Stufe 1 etwa 90 Prozent, ihr Anteil sinkt mit der Stufe auf 15 Prozent.
- **Platzierung.** Wie die Pflanzen ohne Zufallsfolge: Die Welt ist in Felder von 16 Voxeln geteilt, ein
  Hash entscheidet je Feld über Rudel, Art und Standorte. Rudel an einer Grenze sind von beiden Seiten
  dasselbe Rudel. `fauna_density`, `start_level`, `level_edge_band`, `wild_level_min` und
  `wizardry_share` stellen das ein.

