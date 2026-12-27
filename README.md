# Weltgenerator (Prototyp)

Erzeugt aus einem Seed eine Fantasy-Welt als reine Objektstruktur: Platten, Höhen, Klima, Flüsse,
Biome, Vegetation, Gesteinsschichten, Grundwasserleiter, Erze, Höhlen mit eigener Flora, Geisteradern,
Völker und Ruinen. Voxel werden pro Chunk auf Abruf berechnet. Keine Grafik, nur Daten. Benötigt Python 3.11+ und numpy.
Ein Befehl holt alles, auch für das Spiel: `pip install -r requirements.txt`.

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
python -m worldgen --seed 7 --settlements         # lebende Reiche mit Städten, Dörfern, Höfen und Minen
python -m worldgen --seed 7 --danger              # Gefahrenzonen als Textkarte, dazu die Prüfung der Welt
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

## Östliche Welt

Die Tierwelt, die Simulation und fünf Völker (Menschen, Zwerge, Elfen, Goblins, Kobolde) sind die von Dwarf Fortress.
Alles andere trägt Namen aus Xianxia, Wuxia und alter Folklore aus China, Japan, Korea und Indien: Völker, Wesen, Klassen,
Zauber, Pillen und Talismane, Geisteradern statt Ley-Linien, Array-Steine (`waystone`) und Missionshallen (`quests`).

- **Schlüssel bleiben alt.** `orc`, `trang`, `valkyrie`, `fireball` stehen in Spielständen, Bildern und Regeltabellen. Was ein
  Spieler liest, kommt aus `data/lore.py` (`called("orc")` ist „lesser oni“, `about`, `folk`) oder aus dem Feld `name` von
  Volk, Klasse, Zauber und Gegenstand. Nie einen Schlüssel mit `replace("_", " ")` anzeigen.
- **Sprachen.** `language.EASTERN` gibt Menschen und den Völkern aus der Folklore neue Laute. Spielstände merken sich die Namen der
  Orte, deshalb haben Welten von vorher `WorldConfig.eastern = False`. Die Geschichte ist in beiden Fällen dieselbe.
- **Titel.** `rpg.realm_title(level)`: Qi Refining, Foundation Establishment (10), Golden Core (20), Nascent Soul (30), Spirit
  Severing (40), Ascension (50). Nur Anzeige.
- **Monster.** Wesen der chinesischen Mythologie und des Xianxia, keine rein japanischen.
- **Aspekte.** Jedes dieser Wesen ab Stufe 3 kann in einem Aspekt auftreten: flame, frost, thunder, venom, iron, yin, blood und
  ab Stufe 8 ancient („flame qiongqi“). Ein Rudel teilt ihn. `data/aspects.py` rechnet ihn aus Seed und Name des Rudels aus,
  gespeichert wird nichts; 25 % der Rudel auf Stufe 3, 1 % mehr je Stufe, höchstens 45 %. `rpg.monsters.varied` macht daraus
  Resistenzen, Schwächen (im Kampf angezeigt), Zustände, Atem und mehr Erfahrung. Bosse und Tiere haben keinen, wessen Name schon ein Element nennt auch nicht.
- **Völker, die es nicht mehr gibt.** `races.RETIRED` (T'Rang, Umpani, Lizardman, Munk) sind weder spielbar noch in neuen Welten.
  Alte Spielstände laden mit `WorldConfig.retired_peoples = True` und behalten ihre Reiche und Figuren.
- **Reiche neuer Welten.** `races.REALM_FOUNDERS`: Menschen, Zwerge, Elfen, Goblins, Kobolde und fünf Höfe der Yao (`COURTS`: Drache,
  Fuchs, Wolf, Tiger, Peng). In großen Welten gründet ein Volk auch mehrere Reiche. Halbe haben kein eigenes Reich; in Orten, in
  denen Menschen neben Zwergen, Elfen oder Yao leben, tauchen sie unter den Leuten mit Aufträgen auf. Alte Spielstände laden mit
  `WorldConfig.courts = False`: gleiche Orte, gleiche Geschichte, nur die Höfe heißen auch dort nach ihrem Blut.
- **Regeln für neue Namen.** Nur alte Folklore, nichts aus heutigen Romanen oder Spielen, keine wirklichen Menschen als
  Monster, niemand als Gegner, der heute verehrt wird.

## Siedlungen der lebenden Völker

Nach der Geschichte läuft die Stufe `settlements` (`worldgen/stages/settlements.py`). Sie macht aus den
überlebenden Reichen ein besiedeltes Land. Alle Orte sind `Site`-Objekte in `world.sites`, höchstens einer
je Weltkachel.

```python
s = world.sites[12]
s.kind, s.rank                       # capital | city | town | village | fortress | temple | farm | mine; Größe: city | town | village | hamlet
s.subtype, s.resources               # "grain farm", "iron mine", "fishing village" ... und was der Ort liefert
s.parent, world.settlements_of(12)   # zu welcher Stadt ein Dorf, Hof oder eine Mine gehört, und umgekehrt
s.residents, s.mixed                 # {"gnome": 3053, "human": 1386}: gemischte Stadt verträglicher Völker
s.rx, s.ry, s.extent                 # Grundfläche in Regionskacheln, trocken gelegt (nicht im Fluss, See oder Meer)
world.fields["territory"]            # Reich (civ id) je Weltkachel, -1 = herrenlos
world.structures(12)                 # Structure: Gebäude, Mauern mit vier Toren, Treppen zu unterirdischen Orten, Felder, Teiche, Straßenfläche in Welt-Voxelkoordinaten
world.structures_in(gx0, gy0, gx1, gy1, level=0)
area.structures, area.sites, area.settlements(world)    # dasselbe für ein Startgebiet; chunk.structures je Chunk
from worldgen.layout import service_buildings
service_buildings(world, 12)         # {"inn": Structure, "shop_general": ..., "temple": ...} je nach Größe des Ortes
from worldgen.data.relations import compatibility      # 0..1, ab 0.55 teilen zwei Völker eine Stadt
```

- **Größe:** ab 2500 Einwohnern Stadt, ab 500 Kleinstadt, darunter Dorf (`city_population`, `town_population`).
  Eine "town" aus der Geschichte heißt danach `city` oder `village`; Hauptstadt, Festung und Tempel behalten ihre Art.
- **Umland:** Jede Stadt bekommt in ihrem Gebiet Dörfer, Höfe und Minen (`settlement_density`). Was angebaut wird,
  hängt von Land und Volk ab: Getreide im Grasland, Wein in warmen Hügeln, Reis im warmen Sumpf, Pilzhöhlen bei
  Zwergen, Gnomen, Kobolden und Rattkin, Waldgärten bei Elfen, Feen und Trynnie, Brutteiche bei T'Rang.
  Minen stehen nur, wo die Gesteinsschichten der Kachel das Mineral nach den Regeln der Voxel-Stufe führen können.
- **Gemischte Städte:** Städte, die mit einem verträglichen Volk handeln, an es grenzen oder ihm abgenommen wurden,
  beherbergen einen Teil davon (`mixing`). Verträglichkeit steht in `data/relations.py`: Feindschaften und
  Freundschaften aus den Spielen, sonst aus dem Temperament; lange gute Beziehungen in der Geschichte der Welt
  heben sie an, Krieg und schlechtes Ansehen schließen das Zusammenleben aus. Auf Karten über 129 Kacheln Breite handeln
  und kämpfen die Völker entsprechend weiter (`Simulation.reach`), sonst träfen sie sich dort nie.
- **Viertel der Halben:** Wo Menschen mit Zwergen, Elfen oder Yao in einer Stadt leben, haben Halbzwerge, Halbelfen und
  Halb-Yao fast immer ein eigenes Viertel; reichen Handel oder Grenze dafür, in der Hälfte der Städte (`_halves`). Es sind 2 bis 9 %
  der Einwohner. `s.quarter` sagt, wie die Stadt sie ansieht: `low` (drei von vier, das arme Ende der Stadt) oder `fair`.
  Die Häuser stehen beieinander am Rand (`Structure.quarter`, eigene Dachfarbe), eines ist der Markt (`shop_quarter`,
  im Spiel ein zweiter Gemischtwarenladen mit `Shop.quarter`; im armen Viertel eine Ladenstufe schlechter).
  `relations.halves_of(s)`, `relations.quarter_name(s)`, `Game.in_quarter`.
- **Verhältnis der großen Völker** (`relations.REGARD`): Zwerge und Elfen hassen einander, handeln nicht und teilen keine Stadt.
  Elfen mögen Yao, Zwerge Menschen; Menschen und Elfen, Zwerge und Yao sind neutral, Menschen und Yao leicht misstrauisch.
  Die Reiche beginnen mit diesem Ansehen. Beides gilt nur für neue Welten (`WorldConfig.halves`), alte Spielstände bleiben gleich.
- **Im Startgebiet:** Die Räume des Grundrisses (`world.site_plan`) liegen als `Structure` an festen Weltkoordinaten,
  Höfe haben Felder, Weiden oder Teiche auf den acht Regionskacheln um das Gehöft. Zwei Nachbargebiete nennen
  dieselbe `Structure`, wenn sie über die Grenze reicht, deshalb schließen Siedlungen so nahtlos an wie der Boden.
  In bewohnten Orten wachsen keine Wildpflanzen und stehen keine wilden Kreaturen; Ruinen bleiben überwuchert.
  Die Gebäude sind noch nicht in die Voxel geschnitten.
- Sind am Ende der Geschichte alle Reiche gefallen, sammeln sich die Überlebenden des letzten zu einem neuen.

## Spiel-UI (Prototyp)

`gameui/` ist eine einfache Oberfläche mit pygame-ce (`pip install -r requirements.txt`). Sie liest nur aus dem
Generator, der selbst ohne Grafik bleibt.

```bash
python -m gameui --seed 7 --size smaller          # Fenster öffnen, Start in einer Siedlung
python -m gameui --tile 10 16                     # Start in einer bestimmten Weltkachel
python -m gameui --screenshot bild.png --tab 1    # ein Bild rendern, ohne Bildschirm
```

Links die Karte von oben (Umgebung der Gruppe, mit `M` die Weltkarte), rechts die Gruppe mit den Reitern
Character, Inventory, Spellbook, Skills, Journal und Quests, unten Protokoll und Aktionsleiste. Bewegen mit
Pfeiltasten oder WASD, `1` bis `6` wählt die Figur, `Tab` den Reiter, Klick auf die Karte sieht nach.

| Datei | Inhalt |
| --- | --- |
| `gameui/party.py` | was die Charakterbögen zeigen, gefüllt aus `worldgen.rpg` |
| `gameui/creation.py` | Auswahlschritte der Charaktererschaffung |
| `gameui/game.py` | Spielzustand und Aktionen, ohne pygame: Bewegen, Umsehen, Suchen, Sammeln, Rasten, Reisen, Begegnungen, Stufenaufstieg |
| `gameui/combat.py` | Kampfablauf ohne pygame: Befehle je Figur, Machtstufe, Ziele, Runden |
| `gameui/mapview.py` | Zeichnen der Umgebung, der Weltkarte und des Kampfbilds |
| `gameui/app.py` | Fenster, Aufteilung, Reiter, Eingaben |
| `gameui/art.py` | Bilder des Retro-Looks: Sprites, Figuren der Gruppe, Bodentexturen, Häuser |
| `gameui/crawl.py` | Dungeon in Ich-Sicht: Wände, Drehen, Plan in der Ecke |
| `gameui/iso.py` | Das Land schräg von oben: Blöcke, Häuser, Drehen, Klicks |
| `gameui/scenery.py` | Kacheln der Weltkarte, Landschaft und Halle hinter dem Kampf |

**Retro-Look.** Karte, Weltkarte, Kampf, Inventar und Läden zeigen Bilder statt Farbflächen; `F6` schaltet auf die schlichte
Darstellung zurück, die Wahl bleibt gespeichert. Alle Sprites liegen in `gameui/art/sprites.png` (32 × 32 Pixel). Den Bogen baut
`python tools/build_art.py <Checkout von github.com/crawl/tiles>` aus freien Dungeon-Crawl-Kacheln (CC0, Kacheln mit unklarer
Lizenz weist das Skript ab) und aus Tieren und Dingen, die `tools/art_beasts.py` zeichnet. Welches Bild wofür steht, legt
`tools/art_recipes.py` fest; ein neues Wesen ohne Eintrag erscheint als Silhouette, ein neuer Gegenstand mit dem Bild seiner Art.
Herkunft: `gameui/art/CREDITS.md`. Bodentexturen entstehen beim Start aus der Farbe jedes Materials.

**Schräge Ansicht.** `F7` wechselt zwischen der Draufsicht und der isometrischen Ansicht derselben Voxelsäulen, `Bild auf` und
`Bild ab` drehen sie um eine Vierteldrehung. Die Pfeiltasten gehen dorthin, wohin sie auf dem Bildschirm zeigen: „hoch“
führt ohne Drehung nach Nordwesten, die Knöpfe unten nennen die Himmelsrichtung. Häuser, in oder hinter denen die Gruppe
steht, öffnen sich; ist die Gruppe sonst verdeckt, bleibt ihr goldener Umriss sichtbar.

**Dungeon in Ich-Sicht.** Im Dungeon sieht man durch die Augen der Gruppe, mit dem Plan der Umgebung in der Ecke. `Hoch` und
`runter` gehen vor und zurück, `links` und `rechts` drehen, `7` und `9` auf dem Ziffernblock gehen seitwärts. Ein Klick auf
den Plan läuft dorthin. `N` blendet den kleinen Plan aus und wieder ein, `F8` wechselt zum Plan der ganzen Ebene. Wände, Boden und Licht richten sich nach dem Thema des
Dungeons (`LOOKS` in `crawl.py`), auch hinter einem Kampf. Die Ansicht zeigt nur, was die Gruppe kennt. Dafür reicht ihr Licht
in Gängen jetzt vier Felder weit (`LIGHT` in `worldgen/dungeon/delve.py`) statt eines. Treppen sind aus Blöcken gebaut und stimmen von allen Seiten: hinauf durch
eine Öffnung in der Decke, hinab durch eine im Boden. `delve.stair_way` sagt, in welche Richtung man sie betritt.

**Tuschezeichnung.** Das Spiel sieht aus wie eine japanische Tuschezeichnung (Sumi-e): schwarze Pinselstriche, gedämpfte
Pastelltöne, alles auf einem Bogen Japanpapier. Blutrot kommt nur in Kämpfen vor (`look.C.fight`). `F10` wechselt zur
Pixelgrafik und zurück; die Wahl steht als `look` in `window.json`. Gemalt wird auf weißem Grund, das Papier legt
`ink.lay_paper` am Ende über das ganze Fenster. `gameui/brush.py` enthält Pinsel und Pflanzen, `gameui/ink.py` Gelände,
Häuser, Weltkarte, Dungeonwände, Kampfbilder und Rahmen, `gameui/look.py` die Farben beider Looks. Alle Wesen
sind je Art aus ihrem Körperbau gemalt: Tiere in `gameui/beasts.py` (`KINDS`), Geister, Dämonen, Drachen und Mischwesen in
`gameui/yaoguai.py` (`MYTHS`), die spielbaren Völker mit der Tracht ihrer Berufe in `gameui/folk.py`. Neue Wesen ohne Eintrag dort und
alle Gegenstände entstehen aus den vorhandenen Bildern, mit Pinselkontur und Pastelltönen (`brush.brushed`).

Tiere und Monster der Umgebung kommen aus dem Generator und leben in der Lebenssimulation
(`worldgen.sim.LifeSim`): Jeder Schritt und jede Aktion der Gruppe lässt Spielzeit vergehen, in der sie
weiterziehen. Tiere als Kreise, alles andere als Rauten, die Farbe zeigt die Stufe. Die Zelle, in der die
Gruppe startet, hat die Startstufe, alle anderen die Stufe ihrer Gefahrenzone. Bis zu neun Zellen um die Gruppe sind
aktiv, weiter entfernte schlafen. Feindliche Wesen kommen von selbst auf die Gruppe zu.

**Erschaffung.** Das Spiel beginnt mit der Charaktererschaffung wie in Wizardry: Volk wählen, Bonuspunkte
würfeln, Klasse nach Mindestwerten, restliche Punkte auf die Attribute verteilen. Bis zu sechs Figuren,
`Companions` füllt freie Plätze mit fertigen Gefährten, `Dismiss` schickt die gewählte Figur wieder weg.
`--quick` überspringt die Erschaffung.

**Kleine Gruppen.** Losziehen darf man mit einer bis sechs Figuren. Die Erfahrung eines Kampfs teilen sich alle, die
ihn überleben, eine kleine Gruppe steigt also schneller auf: zu zweit braucht sie auf Stufe 1 etwa ein Drittel der
Kämpfe einer Sechsergruppe. Dafür kämpft sie härter. Rudel an der Oberfläche richten sich nicht nach der Gruppe; allein
sind Rudel der eigenen Stufe ab Stufe 2 fast immer tödlich.

**Startzelle.** Danach wählt der Spieler auf der Weltkarte, wo es losgeht: Sterne markieren die sicheren
Startorte, `Tab` oder ein Klick wechselt, `Enter` beginnt. Die Weltkarte färbt das Land nach Gefahr und zeigt
die Herde als Rauten mit ihrer Zahl; `O` schaltet die Farben um. Das Journal nennt die Zone der Gruppe.

**Kampf.** Tritt die Gruppe neben ein feindliches Wesen (alles außer gewöhnlichen Tieren) oder greift
sie mit `Attack` an, weicht die Karte dem Kampfbild: die Gegner in bis zu vier Gruppen, rechts bleibt die
Gruppe. Jede Figur bekommt der Reihe nach einen Befehl (Fight, Parry, Spell, Use, Run, dazu je nach Klasse
Hide, Berserk, Breathe, Dispel); die Aktionsleiste zeigt immer die Befehle der Figur, die dran ist.
Zauber fragen nach Machtstufe und Ziel. Danach läuft die Runde ab und steht im Protokoll.
`python -m gameui --battle` startet direkt in einem Kampf.

**Stufenaufstieg.** Erfahrung gibt es nach dem Sieg, die Stufe selbst nimmt man mit `Level` (Taste `V`):
Der Bildschirm zeigt, was die Stufe gebracht hat, und lässt Skillpunkte und neue Zauber verteilen.

**Zeit, Lager, Stadt.** Die Spieluhr (`worldgen.play.GameClock`) läuft mit jeder Aktion, Abend und Nacht
dunkeln die Karte ab. `Camp` (Taste `R`) schlägt ein Lager auf (`play.camp`); wird es überfallen, beginnt der
Kampf. In einer Kachel mit Siedlung öffnet `Town` (Taste `N`) die Stadt statt der Karte: Gasthaus mit
Zimmern und die Läden mit Kaufen und Verkaufen für die gewählte Figur.

**Rucksack und Zauberbuch.** Beide Listen rollen mit dem Mausrad und mit Umschalt+Pfeiltasten; im Kampf, in der Stadt und
unterwegs genügen die Pfeile allein. Der Rucksack ist nach Arten gruppiert, die Beschreibung steht fest darunter. Jede Figur
behält ihre eigene Wahl von Zauber und Gegenstand. `Give to` (Umschalt+G) übergibt etwas an eine andere Figur, `Drop`
(Umschalt+D) lässt es endgültig zurück; beides fragt nach Menge und Ziel, geht überall außer im Kampf, und Verfluchtes
bleibt am Körper. Auch die Rucksäcke der Gefallenen lassen sich leeren. Alles läuft über `Game.give_to` und `Game.drop`,
die Regel ist `rpg.hand_over`. Beim Schmieden und Ledern fragt die Werkbank, für wen das Stück ist (`Game.craft_for`), und
vor dem Ersetzen einer Rune wird gewarnt.

**Hinweise vor dem Rasten.** Ist jemand verletzt und zugleich vergiftet oder krank, nennen Lager und Gasthaus das vorher
(`play.ailing`). Wer im Gasthaus mitten in der Nacht aufwachen würde, kann bis zum Morgen bleiben (`Inn.stay(...,
until_morning=True)`). Zauber (`C`) und Tränke (`U`) gehen auch im Stadtbildschirm. Höfe und Bergwerke betritt eine
Reisegruppe neben den Gebäuden; `Town` nennt dort den Ort mit Abstand und Richtung.

**Gegenstände, Munition, Beute.** Das Inventar zeigt Stapel mit Stückzahl (Pfeile, Wurfwaffen, Tränke), `E` für
Getragenes und `L` für die geladene Munition; magische Stücke sind blau, verfluchte rosa. `Use` (Taste `U`)
legt an oder ab, lädt die gewählte Munition oder benutzt Tränke, Schriftrollen und Stäbe (`rpg.use_item`).
Im Kampf wechselt `Switch` (Taste `W`) die Waffe (`rpg.Equip`, kostet die Runde), die Zeile unter den
Befehlen nennt die Munition in der Hand. `Enter` (`Repeat`) lässt alle, die
noch keinen Befehl haben, das Gleiche tun wie in der Runde davor (`Battle.repeat`), sonst kämpfen; Heiler wählen, wer es am
nötigsten hat. Nach einem Sieg stehen Erfahrung, Gold und Fundstücke neben
`Continue`.

**Siedlungen.** Die Karte zeichnet Straßen, Gebäude, Mauern, Felder und Teiche der lebenden Orte
(`world.structures_in`, nur Ebene 0). Gasthaus (I), Läden (G, W, A, P, F, M) und Tempel (T) tragen
ein Zeichen auf dem Dach; wer hineinläuft, steht im Gasthaus oder Laden. Die Gruppe beginnt neben dem
Gasthaus. Heile Stadt- und Festungsmauern halten auf, hinein geht es durch eines der vier Tore; vor der Mauer
nennt das Spiel das nächste. Häuser und Ruinen lassen die Gruppe durch. Auch Tiere und Monster gehen nicht über Mauern.
Auf der Weltkarte richtet sich die Punktgröße nach dem Rang, Höfe und Minen sind kleine Quadrate.
`+`, `-` und das Mausrad vergrößern sie, die Pfeiltasten verschieben den Ausschnitt, auch über den Kartenrand im Osten und Westen.
Große Welten öffnen gleich vergrößert; auf dem ganzen Planeten stehen dort nur Großstädte und die gefährlichsten Herde.

**Neue Zellen.** `play.Frontier` führt Buch über die Zellen: Tritt die Gruppe über den Rand, wird die nächste
Zelle berechnet und im Protokoll angesagt, mit der Monsterstufe ihres Landes.

**Wegsteine.** In jedem Dorf, jeder Kleinstadt und Großstadt steht ein Wegstein in der Nähe des Gasthauses, ebenso
neben dem Eingang jedes Dungeons im Herzen einer Gefahrenzone ab Stufe 4. Einige weitere stehen in der Wildnis, nie in Dungeons (`play.Waystones`). Wer auf zwei Schritte herankommt, berührt ihn; danach
führt von jedem Stein ein Weg gegen Gold dorthin zurück. Unberührte Steine der Wildnis summen: Das Protokoll und das
Journal nennen ab 300 Schritten Richtung und Entfernung. `Enter` (Taste `E`) öffnet am Stein die Seite zum Speichern
und Reisen, in einer Stadt auch die Zeile `Waystone`. Berührte Steine leuchten, auf der Weltkarte sind sie hellblaue
Rauten.

**Speichern und Niederlage.** Gespeichert wird nur an Wegsteinen, mit `F5` oder dem Knopf dort. Dazu kommt ein erster
Stand, wenn eine neue Gruppe aufbricht. Fällt die ganze Gruppe, an Land, auf der Reise oder im Dungeon, ist das Spiel
vorbei (`Game.over`): Man lädt einen Stand oder beginnt mit einer neuen Gruppe; ein verlorenes Spiel wird nie gespeichert.
Wer das Spiel verlässt, darf überall eine Pause einlegen, auch im Dungeon, nur nicht im Kampf: Sie hält den genauen Ort
fest und wird gelöscht, sobald ein Stand dieser Gruppe geladen wird, macht also keine Niederlage ungeschehen.
Jede Gruppe hat eine eigene Datei unter `~/.worldgen/saves/` (Umgebungsvariable `WORLDGEN_SAVES` ändert den Ort), die
Pause liegt als `...-pause` daneben. `F9` zeigt die Stände der Welt, `python -m gameui --continue` setzt den neuesten
fort. Gespeichert wird nur, was das Spiel verändert hat (`gameui/save.py`); ändert sich der Generator, passt der Stand
nicht mehr und wird nicht mehr angeboten. Ältere Stände behalten ihre Portale als berührte Wegsteine.

**Reisen.** Auf der Weltkarte zeigt ein Streifen Stunden und Nächte bis zur gewählten Kachel oder warum kein Weg
dorthin führt (`plan_route`). Nach jeder Begegnung unterwegs hält die Gruppe an: Heilen, `Travel on` (`T`) oder
`Stop here` (`X`).

**Vorausrechnen.** Zwischen zwei Bildern rechnet `Game.prepare()` je einen Chunk der Nachbarzelle voraus, der die Gruppe
näher als 72 Schritte kommt. Das füllt nur den Chunk-Speicher; bekannt und wach wird eine Zelle erst beim Betreten.
Ist nichts vorbereitet (Wegstein, Reise), steht ein Hinweis im Bild.

**Stadt und Preise.** `Town` (Taste `N`) wirkt nur bis 30 Schritte vom nächsten Gebäude, sonst nennt es Richtung und
Entfernung. Läden rechnen mit dem Gold der ganzen Gruppe und nennen, wer mitbezahlt hat. Im Tempel (T, Städte und Kleinstädte) werden
Gefallene erweckt.

**Dungeons.** Eine Treppe auf der Karte markiert den Eingang, das Journal nennt den nächsten. `Enter` (Taste `E`)
führt hinein, statt der Karte erscheint die bekannte Ebene mit Türen, Truhen, Brunnen, entdeckten Fallen und
Treppen (`dungeon.DungeonBook`, `Delve.view`). Die Knöpfe folgen `Delve.actions()`; ein Klick auf ein bekanntes
Feld läuft dorthin und hält an, sobald etwas geschieht. Bei Schlössern, Fallen und Truhen fragt die UI, wer es
versuchen soll, mit den Chancen (`Delve.odds`); hilfreiche Zauber stehen als Knopf dabei
(`T` Detect Secret, `K` Knock-Knock, `Y` Divine Trap, `L` Levitate). Am Eingang und auf jeder
Treppe nach unten steht die empfohlene Stufe, rot, wenn die Gruppe darunter liegt. Kämpfe nutzen den normalen Kampfbildschirm. Nach einer
Niederlage erwacht die Gruppe wie an der Oberfläche in der letzten Stadt.

Alle Regeln kommen aus `worldgen.rpg`, `worldgen.play` und `worldgen.dungeon`; die UI würfelt nichts selbst. `Use` legt Ausrüstung an oder ab und verbraucht Tränke und Schriftrollen, auch außerhalb des Kampfs. Gesammelte Pflanzen liegen vorerst nur im Gepäck der Gruppe. Neue Aktionen kommen in `default_actions()`.

## Zeit, Rasten, Gasthäuser und Läden

Das Paket `worldgen/play/` enthält die Spiellogik zwischen den Kämpfen, ohne Grafik. Demo: `python -m worldgen.play --seed 7 --danger 4`.

```python
from worldgen.play import GameClock, ServiceBook, camp

clock = GameClock()                         # Tag 1, 08:00; clock.phase: dawn, day, dusk, night; clock.light 0.15 bis 1.0
clock.subscribe(lambda c, m: sim.advance(m, night=c.is_night))   # eine Uhr für alle, hier die Kreaturensimulation
book = ServiceBook(world, clock)            # Gasthäuser und Läden aller Siedlungen, mit Warenbestand
book.arrive(tx, ty)                         # Ankunft per Reise: die Siedlung der Kachel gilt als besucht (Rückkehr nach Niederlage)
town = book.at(site)                        # Services: .inn, .shops, .temple, .listing(); book.at_position(gx, gy)
shop = town.shop("alchemist")               # general, weapons, armor, alchemist, fletcher, magic
shop.listing(buyer)                         # Regal: Preis, Stückzahl je Kauf, Bestand, für die Figur benutzbar
shop.buy(party, buyer, "heal_potion")       # Receipt; ShopError mit lesbarem Text, wenn es nicht geht
shop.buying(seller); shop.sell(party, seller, "dagger")
night = town.inn.stay(party, clock, "room") # sicher; stable, common, room, suite
night = camp(party, clock, world=world, tile=(tx, ty), danger=area_level, sim=sim, position=(gx, gy))
if night.ambush:                            # Überfall: night.ambush.creatures, night.ambush.asleep
    fight = night.encounter(party)
```

- **Uhr.** Minuten seit Mitternacht von Tag 1. Dämmerung 5 bis 7 Uhr, Tag bis 19, Abend bis 21, dann Nacht. Wer auf Zeit reagiert, meldet sich mit `subscribe` an.
- **Schlaf.** Wie in Wizardry kommt Ausdauer schnell zurück (4 Stunden), Zauberpunkte je Stunde und Reich nach der Startklasse (Magier 3,3,2,2,2,3 für Feuer, Wasser, Luft, Erde, Geist, Göttlich; Priester 2,2,3,3,2,3; Alchemist 3,2,3,3,2,2; Psioniker 2,2,2,2,4,2; Bischof 1,1,1,1,3,3; alle anderen 1; Faerie +1, Lizardman -1, Vitalität ab 16 +1), im Zimmer und in der Suite alle über Nacht. Trefferpunkte kommen langsam: im Lager etwa ein Viertel pro Nacht, im Gemeinschaftsraum die Hälfte, im Zimmer alles. Gift und Krankheit verhindern die Heilung. Gift lässt aber nach: im Schlaf, unterwegs und beim Gehen im Freien vergeht alle 6 Minuten eine Runde (`fade_poison`), Fallengift (40 Runden) ist also nach 4 Stunden weg, ein Biss (6 Runden) in gut einer halben; ab der nächsten vollen Stunde Schlaf heilen die Wunden. Krankheit bleibt, bis sie kuriert wird; die Suite der Städte kuriert beides. Wer abends einkehrt, schläft bis 7 Uhr.
- **Vorräte.** Eine volle Rast außerhalb eines Gasthauses verbraucht je lebendem Mitglied eine Portion Vorräte (`supplies`, 5 Pfund, in jedem Gemischtwarenladen; der Einkauf verteilt sich auf alle Rucksäcke und endet an der Tragkraft). Der Preis je Portion steigt mit der Durchschnittsstufe der Gruppe (`supplies.value`): 2 Gold auf Stufe 1, 11 auf 5, 30 auf 10, 120 auf 20, 330 auf 30, 1350 auf 50, dazu der Aufschlag des Orts; beim Verkauf zählt immer der Grundwert. Kürzere Rasten kosten anteilig, und was ein Überfall übrig lässt, zählt für die nächste Rast (`clock.fed_hours`). Ohne Vorräte schläft die Gruppe trotzdem, erholt sich aber halb so schnell und nur bis zur Hälfte der Trefferpunkte und einem Viertel der Zauberpunkte; mit zu wenigen liegt es dazwischen. Essbare Pflanzen (Gather, 30 Minuten) ergeben je eine Portion, wer Zeit hat, kommt also auch ohne Gold weiter. Eine neue Gruppe startet mit zwei Nächten. Gemessen mit einem vorsichtigen Autopiloten: ein Dreierblock kostet in Zone 1 etwa 3 Nächte, in Zone 4 etwa 5; ohne Überladung trägt eine neue Gruppe rund 9. `supplies.portions(party)`, `supplies.nights(party)`, `route.supplies(party)`, `supplies.outfit(party)`; Zahlen in `RestRules` (`hungry_*`) und `play/supplies.py`.
- **Überfall.** Draußen wird jede Stunde gewürfelt: 2 % plus 1 % je Monsterstufe des Orts (höchstens 12 %), nachts das Anderthalbfache, plus 10 %, wenn feindliche Kreaturen in der Nähe wach sind. Dann greift deren Rudel an, sonst ein Rudel aus der Fauna der Kachel (nachts eher Untote). Die Größe des Trupps richtet sich nach Monsterstufe und Gruppengröße (Summe der Monsterstufen höchstens 0,6 je Schläfer und Stufe), in der Startzelle also ein bis drei schwache Gegner. Wer nicht rechtzeitig aufwacht, beginnt den Kampf schlafend. Über eine ganze Nacht liegt das Risiko nie über 40 %, und nach einem Überfall bleibt die Gruppe zwölf Stunden ungestört (`clock.quiet_until`): Einfach noch einmal `camp` mit `night.remaining_hours` aufrufen. Alle Zahlen stehen in `RestRules`.
- **Läden.** Das Sortiment kommt zur Laufzeit aus `worldgen.rpg.items`: Dorf (Gemischtwaren mit Grundausstattung, Heiltränken und Munition), Stadt (dazu Waffen, Rüstungen, Alchemist), Großstadt (dazu Bogner und Magieladen, alle Stufen). Preis = `Item.value` mal Aufschlag (Dorf 1,25, Stadt 1,1, Großstadt 1,0), Ankauf zur Hälfte, beides um bis zu 8 % je nach Persönlichkeit der Figur. Läden haben eine eigene Kasse (Dorf 300, Stadt 800, Großstadt 1500 Gold), die sich langsam füllt (150, 400, 500 je Tag); kein Stück bringt mehr als eine volle Kasse. Sie füllen Verbrauchsware täglich auf und bekommen wöchentlich neue Ware. Verfluchtes wird weder verkauft noch angekauft.
- **Tod und Niederlage.** Kleinstädte und Städte haben einen Tempel: `town.temple.listing(party)` nennt die Toten mit Preis (40 Gold je Stufe bis Stufe 5, für jede weitere 100 mehr: 200 auf Stufe 5, 300 auf 6, 700 auf 10), `town.temple.raise_dead(party, figur)` erweckt sie mit halben Trefferpunkten. Wer den Preis nicht zahlen kann, bekommt alle drei Tage einen Toten für das ganze restliche Gold zurück (`charity` in der Liste). Das Spiel endet, wenn die ganze Gruppe fällt (siehe Spiel-UI); die mildere Regel `defeat` bleibt als Baustein erhalten, die UI nutzt sie nicht: `defeat(party, book, tile=(tx, ty))` bringt die Gruppe in die zuletzt besuchte Siedlung (`book.visit(town)` bei jedem Betreten aufrufen, sonst die nächstgelegene) und nimmt die Hälfte des Goldes. Wer schon vor dem verlorenen Kampf tot war, bleibt tot und braucht den Tempel; `result.tile` sagt, wohin. Danach bleibt ein Lager 24 Stunden ungestört, und der Stall ist gratis. Jede Rückkehr aus dem Tod kostet wie in Wizardry einen Punkt Vitalität. Zahlen in `TempleRules`.
- **Gemeinsames Gold.** `shop.listing(figur, party)` rechnet `affordable` mit dem Gold der ganzen Gruppe; `needs_pool` heißt, dass andere mitzahlen müssen. Der Beleg nennt in `shares` und im Text, wer wie viel gegeben hat.
- **Siedlungen.** `services_for` richtet sich nach `Site.rank` und setzt Gasthaus und Läden in die Gebäude aus `worldgen.layout.service_buildings`. Dazu gehört ein Wegstein, siehe nächster Abschnitt.

## Aufträge

Jedes Dorf, jede Kleinstadt und jede Großstadt hat ein Questboard (`worldgen/quests.py`): im Dorf 3 Aushänge, in der
Kleinstadt 4, in der Großstadt 6. In der Stadtansicht steht es als `Quest board`, ein Klick nimmt einen Aushang an. Der Reiter
`Quests` zeigt angenommene Aufträge mit Richtung, Stand und Frist, die Karten markieren Ziele mit einem Ausrufezeichen.

```python
from worldgen.quests import QuestBook

quests = QuestBook(world, dungeons, clock)      # dungeons: DungeonBook; im Spiel Game.quests
quests.board(site, party)                       # Aushänge, für die Stufe der Gruppe geschrieben, eine Woche lang gleich
quests.people(site, party)                      # wer im Ort diese Woche Hilfe sucht, oft niemand
quests.take(q.id); quests.drop(q.id)            # annehmen (höchstens 8 zugleich), aufgeben
quests.claim(q.id, site, party)                 # Belohnung am Board abholen
quests.give("defend", site, id="defend:12:1", title="...", text="...", level=12, gold=500, xp=9000,
            deadline=clock.minutes + 4320, can_drop=False, data={})      # Auftrag ohne Board, auch mit eigener Art
quests.finish(id, party); quests.fail(id)       # sofort bezahlt; verloren
quests.subscribe(lambda q, was: ...)            # "taken", "done", "paid", "failed", "dropped"
```

| Art | Aufgabe |
| --- | --- |
| `hunt` | ein Monster mit eigenem Namen und sein Gefolge in seinem Bau erschlagen, eine Stufe über dem Land |
| `cull` | eine Anzahl beliebiger Monster in einer Weltkachel und den acht darum erschlagen, nicht in Dungeons |
| `clear` | den nächsten unbesiegten Boss eines Dungeons besiegen |
| `letter` | einen Brief in eine andere Siedlung bringen, bezahlt wird dort |
| `fetch` | Monsterteile abliefern (Felle, Giftdrüsen ...), egal woher sie stammen; `Sell all trophies` behält sie zurück |
| `ore`, `plants` | Erz und Edelsteine graben, Kräuter und Fasern sammeln, nur was die Gruppe kann; es zählt nur, was sie nach der Annahme selbst sammelt, denn Läden verkaufen dasselbe |
| `relic` | einen Gegenstand aus einer Truhe eines Dungeons holen; ist der Boss darunter tot, liegt er in dessen Hort |
| `stray` | nur von Leuten: ein entlaufenes Tier finden, oft in Bedrängnis |
| `rescue` | nur von Leuten: eine verschollene Gruppe in einem Dungeon finden und hinausführen |

- **Leute.** Besondere Aufträge hängen nicht am Board. Sucht jemand Hilfe, zeigt die Stadtansicht die Zeile `People`; dort
  gibt es verlorene Tiere, verschollene Gruppen und Jagden aus persönlichen Gründen. Bezahlt wird bei derselben Person.

- **Ziele.** Alle liegen zu Fuß erreichbar im Umkreis von 25 Kacheln. Bevorzugt wird, was nahe liegt und zur Stufe der Gruppe
  passt; keine zwei Boards schicken in dieselbe Jagd oder denselben Dungeon.
- **Belohnung.** Gold und Erfahrung nach der Stufe des Auftrags, bei Dungeons immer und bei Jagden manchmal ein Gegenstand.
  Die Erfahrung teilen sich die Lebenden wie nach einem Kampf, kleine Gruppen steigen also schneller auf.
  Ein Auftrag gibt aber keiner Figur mehr als 40 % ihrer Stufe (`QuestRules.level_share`).
- **Fristen.** Ein Teil der Jagden, Säuberungen und Briefe eilt und zahlt dafür die Hälfte mehr Gold. Die Frist beginnt mit
  der Annahme und richtet sich nach der Entfernung. Dungeons eilen nie. Was getan ist, verfällt nicht mehr.
- Alle Zahlen stehen in `QuestRules`. Boards und Aufträge stehen im Spielstand; ältere Stände beginnen ohne Aufträge.

## Neue Zellen erkunden und Wegsteine

Eine Zelle ist ein Startgebiet (`embark_size` x `embark_size` Regionskacheln) auf einem festen Raster über den
ganzen Planeten. Berechnet wird nur, wohin die Gruppe kommt. `worldgen/play/explore.py` führt darüber Buch,
`worldgen/play/waystones.py` verbindet die Orte.

```python
from worldgen.play import Frontier, Waystones

frontier = Frontier(world, sim, clock)      # sim: LifeSim oder None; clock: GameClock
frontier.start(gx, gy)                      # Heimatzelle mit der Startstufe
crossing = frontier.move(gx, gy)            # nach jedem Schritt; None, solange die Gruppe in ihrer Zelle bleibt
if crossing:                                # Crossing: .cell, .new, .calculated, .direction, .places, .text, .record
    log(crossing.text)                      # "The party enters unexplored land to the east. ..."
frontier.blocked(gx, gy)                    # True jenseits des Nord- und Südrands; Ost-West läuft um
frontier.wake(cell); frontier.area(cell)    # Zelle in Sichtweite berechnen und beleben; ihr Area-Objekt
frontier.level_of(cell); frontier.danger_at(gx, gy)       # Stufe der Zelle; Monsterstufe einer Säule
frontier.known, frontier.calculated, frontier.summary()   # betretene Zellen / alle berechneten, auch nur gesehene
frontier.to_dict(); frontier.load(data)     # Spielstand, zusammen mit LifeSim.state()

stones = Waystones(world, clock, frontier)
here = stones.near(gx, gy) or stones.in_tile(tx, ty)      # der Stein, an dem die Gruppe steht, oder None
stones.touch(here)                          # berühren, kostenlos; danach ist er von jedem Stein aus erreichbar
stones.sense(gx, gy)                        # unberührter Stein der Wildnis in Hörweite: (Stein, Schritte, dx, dy)
stones.destinations(here, party)            # Zeilen: id, name, tile, wild, known, distance, toll, affordable
leap = stones.travel(party, here, row["id"])              # Leap: .position (dort steht die Gruppe jetzt), .cost, .log
stones.to_dict(); stones.load(data)         # Spielstand: nur, was berührt ist
```

- **Übertritt.** Tritt die Gruppe über den Rand ihrer Zelle, wird die nächste berechnet, der Lebenssimulation
  übergeben und zur Zelle der Gruppe. Höchstens `ExploreRules.active_cells` (9) Zellen sind wach; die am
  längsten nicht benutzten schlafen ein und wachen genau so wieder auf, wie sie eingeschlafen sind.
- **Naht.** Der Boden einer Zelle hängt nur vom Seed und ihrer Lage ab, deshalb passt eine neue Zelle an jeden
  vorhandenen Nachbarn, egal welche zuerst berechnet wurde: Voxel, Flüsse, Gebäude über die Grenze, und die
  Monsterstufe, die am Rand jeder Zelle die Wildnisstufe des Landes ist.
- **Stufe neuer Zellen.** Mit Gefahrenzonen hat jede Zelle außer der Heimatzelle die Stufe ihrer Zone. Der Rest dieses
  Punkts gilt nur für Welten ohne Zonen (alte Spielstände): Die Heimatzelle hat `start_level`. Mit jeder Zelle Abstand steigt die Stufe um
  `ExploreRules.level_step` (1,5), bis sie die Wildnisstufe des Landes erreicht; ab dort ist eine Zelle
  einfach Wildnis. Die Stufe wird bei der ersten Berechnung festgelegt und bleibt.
- **Sicherer Start.** `frontier.start` legt zusätzlich eine zahme Zone (`stages.fauna.Haven`) um das Gasthaus der
  Startstadt: Startstufe bis mindestens 48 Voxel und über den letzten Laden hinaus, danach steigt sie über 64 Voxel
  auf die Stufe des Landes. Die Zone hängt nur vom Ort ab und darf über die Zellgrenze reichen; alle Zellen
  werden mit derselben Zone berechnet (`world.area(..., haven=)`), deshalb bleibt die Naht geschlossen.
- **Wegsteine.** Jede Siedlung ab Dorfgröße hat einen, ebenso jeder Dungeon im Herzen einer Gefahrenzone ab Stufe 4
  (acht Schritte oder etwas mehr vom Eingang), dazu 5 % der übrigen Landkacheln; wo sie stehen, folgt aus dem
  Seed. Zwischen berührten Steinen kostet ein Sprung 10 Gold plus 1 Gold je Weltkachel für die ganze Gruppe und dauert
  10 Minuten. Der Stein einer Großstadt nennt zum doppelten Preis auch wenige unberührte: die Hauptstadt des eigenen
  Reichs, Handelspartner und die nächste Großstadt; verfeindete Reiche (Ansehen unter -50) verschweigen ihre. Von jeder
  Landmasse mit Großstädten nennt außerdem eine davon immer eine Großstadt jenseits des Meeres, sonst käme ohne Schiffe
  niemand dorthin. Die Ankunft berührt den Zielstein. Zahlen in `WaystoneRules`.

## Dungeons

Unter jeder Ruine und jedem Gewölbe der Vorläufer liegt ein Dungeon, unter jeder lebenden Stadt und jedem Dorf mit
Gasthaus liegen Katakomben mit drei Ebenen. Das Paket `worldgen/dungeon/` baut sie (`gen.py`), führt die Gruppe
hindurch (`delve.py`) und merkt sich, was sie dort getan hat (`book.py`). Reine Logik ohne Grafik.

```python
from worldgen.dungeon import DungeonBook

book = DungeonBook(world, frontier, clock)
site = book.at(gx, gy)                      # Eingang in Reichweite? sonst None; book.nearest(gx, gy) sucht den nächsten
book.sign(site, party)                      # Schild am Eingang: "..., an insect hive: 3 floors, recommended from level 2. ...", ready, visited
delve, notes = book.enter(site, party)      # Note: .kind für das Programm, .text für den Spieler, .data
notes = delve.move(1, 0)                    # ein Schritt; Karte und Dinge für den Bildschirm: delve.view()
delve.actions()                             # "search", "open chest", "drink", "pick door", "descend", "camp" ...
notes = delve.do("search")                  # delve.do(aktion, figur) lässt eine bestimmte Figur handeln
if delve.fight:                             # ein Encounter aus worldgen.rpg; nach dem Kampf:
    notes = delve.after_fight()
delve.over                                  # None, "left" (wieder draußen) oder "defeat"
book.to_dict(); book.load(data, party)      # Spielstand
```

`python -m worldgen.dungeon --seed 7` listet die Dungeons einer Welt, mit `--site 4` zeigt es die Ebenen, und
`--surface 1 --floors 3 --play --party-level 5` schickt eine Gruppe auf Autopilot hindurch.

- **Tiefe.** Immer ein Vielfaches von drei und höchstens dreimal die Gefahrenstufe des Orts, also 3 bis 27 Ebenen. Unter
  einem Gefahrenherd die volle Tiefe, unter Ruinen und Gewölben mindestens die Hälfte, unter lebenden Orten höchstens 9.
  Bosse behalten bis ganz unten ihre volle Stärke; Ausrüstung über Stufe 20 (siehe Handwerk) hält damit Schritt. In Welten ohne Gefahrenzonen: 3, 6 oder 9 Ebenen, Vorläufergewölbe und große Hauptstädte 9, Festungen,
  Tempel, Städte und Minen 6, alles andere 3.
- **Stufen.** Hat die Oberfläche Stufe S, hat Ebene 1 Stufe S+1, Ebene 2 S+2 und so weiter. S ist die Stufe der Zelle, in der
  der Eingang liegt, und steht ab dem ersten Betreten fest.
- **Empfohlene Stufe.** `dungeon.recommended(ebene)`: Ebene 1 die Stufe ihrer Monster, tiefer eine mehr, mit Boss drei mehr. Gemessen mit
  Gruppen in Startausrüstung. `book.sign` nennt sie am Eingang, `delve.stair_sign()` an jeder Treppe nach unten.
- **Begegnungen.** Entweder Monster der Ebenenstufe, eine größere Horde niedrigerer Stufe oder ein einzelnes
  Unikat mit Namen, eine Stufe höher (höchstens eins je Ebene). Dazu selten umherziehende Monster in den Gängen.
  Auf der ersten Ebene sind die Rudel auf 60 % verkleinert (`FIRST_FLOOR_PACKS`), die Stufen bleiben.
- **Plätze.** Treppen liegen in einer Nische in der Wand, möglichst im Norden. Portal, Truhen, Brunnen und Sammelstellen stehen an der
  Wand oder in einer Ecke, nie vor einer Tür, einem Durchgang oder einer Treppe, und man kommt um alles herum (`Floor.places`,
  `gen._arrange`). Türen öffnen nicht auf Türen, Fallen liegen nicht auf Schwellen. Ältere Spielstände finden alles am neuen Platz wieder
  (`Floor.moved`).
- **Portale.** Ist ein Boss besiegt, öffnet sich neben der Treppe hinter seiner Halle ein Portal, auf der letzten Ebene in der Halle
  selbst beim Hort. Es führt hinaus (Aktion `portal`) und bleibt offen. Beim nächsten Betreten beginnt die Gruppe dort
  (`delve.beaten`), die Ebenen darüber sind für sie geschlossen, der besiegte Boss auch. In einem ganz bezwungenen Dungeon bleibt nur
  die letzte Halle, dort meditiert man für Legendär und Göttlich.
- **Nachschub.** Geräumte Räume sind nach einer Stunde je Gefahrenstufe wieder besetzt (`REFILL_HOURS`), sobald die Gruppe die Ebene neu
  betritt. Solange sie auf der Ebene bleibt, auch beim Rasten, füllt sich nichts. Wer vor dem nächsten Boss hinausgeht
  oder unterliegt, beginnt wieder oben an diesen drei Ebenen, findet bis dahin aber noch leere Räume. Karte, geöffnete Truhen und entschärfte Fallen bleiben.
- **Rückkehr.** Ein Boss kommt mit seinem Hort nach einer Woche je Gefahrenstufe wieder (`BOSS_RETURN_DAYS`), aber nur für Gruppen, die ihn
  nicht besiegt haben. Mit einer einzigen Gruppe spielt das keine Rolle. Mehrere Gruppen unterscheidet `party.key`.
- **Gruppengröße.** Kleine Gruppen treffen auf kleinere Rudel, aber nicht im gleichen Maß (`pack_scale`): zwei auf gut die Hälfte,
  drei auf sieben Zehntel. So bekommt jede Figur mehr Erfahrung als in einer Sechsergruppe. Wer allein kommt, trifft auf ein Sechstel,
  und Gefallene machen die Rudel im gleichen Maß kleiner. Bosse werden nicht schwächer: zu dritt
  braucht es dafür etwa drei Stufen mehr als zu sechst.
- **Themen.** Jeder Dungeon hat eines (`THEMES` in `themes.py`): Insekten, Untote, Goblins und Trolle, Kobolde und Drachen,
  Magma, Frost, Stein, Sturm, Maschinen, Dämonen, Gesetzlose oder wilde Bestien. Es legt fest, welche Arten dort leben, von schwach
  nach stark: Magma beginnt mit Glutkäfern und Magmaechsen und endet über Magmabasilisken und Magmaelementare beim
  Magmakoloss. Die Vorgeschichte des Ortes und das Land darüber (Vulkanismus, Kälte, Höhe) bestimmen, welches Thema wo vorkommt. Wesen
  aus Feuer, Frost, Stein oder Sturm widerstehen ihrem Element und sind für das Gegenteil anfällig. Der Eingang verrät das Thema.
- **Bosse.** Auf jeder dritten Ebene. Er bewacht die Treppe nach unten, auf der letzten Ebene den Hort. Drei Varianten, das Thema
  verschiebt die Häufigkeit (`make_boss`):
  Empfohlen sind zwei Stufen über der Ebene (`BOSS_READY`): ausgeruht und mit der Ausrüstung ihrer Stufe gewinnt eine Sechsergruppe
  dort mehr als neun von zehn Kämpfen, nach drei Ebenen voller Kämpfe etwa acht, vier Ebenen zu tief etwa jeden zweiten. Zwischen Ebenenstufe 9 und 47 sind Bosse dafür
  bis zu ein Achtel stärker (`BOSS_EDGE`), davor und beim letzten Boss der Welt nicht.
  - *Titan:* allein, drei Stufen über der Ebene, zwei oder drei Aktionen je Runde, trifft auch schwere Rüstung und schüttelt Schlaf,
    Lähmung und Furcht oft ab.
  - *Kriegsherr:* zwei Stufen darüber, hinter Wachen und einem oder zwei Unterbossen mit eigenem Namen.
  - *Königin:* zwei Stufen darüber, hinter einem Schwarm niedrigerer Stufe, den sie bis zu dreimal nachruft.
- **Vor der Halle.** Vor der Halle eines lebenden Bosses hält die Gruppe einmal an und erfährt die empfohlene Stufe (`boss_door`); erst der
  nächste Schritt weckt ihn. Einem Boss entkommt man leicht (`Encounter.foes_stay`), denn er verlässt seine Halle nicht.
- **Alte Spielstände.** Füllt eine neue Version die Ebenen anders, wird `CONTENTS` in `delve.py` erhöht. Ältere Spielstände behalten dann Karte
  und besiegte Bosse, Monster, Truhen, Brunnen und Fallen beginnen neu.
- **Befehle.** Königinnen und die meisten Kriegsherren stärken ihr Gefolge (`rpg/rally.py`): Raserei, Tempo, Deckung, Heilung, Nachschub.
  Jeder Befehl weckt auch Schlafende. Wer den Anführer zum Schweigen bringt, einschläfert oder lähmt, unterbricht das; stirbt er,
  verliert das Gefolge die Wirkung.
- **Geheimtüren** sehen wie Wand aus, bis jemand sie im Vorbeigehen oder beim Suchen findet (Scouting). Dahinter liegt
  immer eine Truhe. Kein Pflichtweg führt durch eine Geheimtür oder ein Schloss.
- **Fallen** liegen in Gängen und in Truhen: Pfeile, Gruben, Klingen, Gas, Flammen, Alarm, Teleporter, Manaraub.
- **Fertigkeiten.** Scouting findet Geheimtüren und bemerkt Bodenfallen, bevor sie auslösen; Diebe, Barden und Shadow Assassins
  bemerken Fallen auch mit Skulduggery. Skulduggery untersucht Truhen (wer patzt, nennt eine falsche Falle), entschärft Fallen und
  öffnet Schlösser an Türen und Truhen. Ein Fertigkeitspunkt ist ein Prozent; dazu kommen 25 für eine Hauptfertigkeit der
  Klasse oder 12, wenn die Klasse sie lernen kann, das Attribut und zwei je Stufe. Wer beim Entschärfen weit danebenliegt, löst die
  Falle aus. `delve.odds(aktion)` nennt die Chance jeder Figur.
- **Gewalt.** Schlösser lassen sich mit Stärke aufbrechen. Das löst die Falle einer Truhe aus und macht an Türen Lärm.
- **Zauber.** `delve.spells()` und `delve.cast(figur, zauber, macht)`: Knock-Knock öffnet Schlösser, Divine Trap nennt
  die Falle einer Truhe und irrt nie, Detect Secret zeigt Geheimtüren und Fallen in der Nähe, Levitate trägt über Gruben.
- **Brunnen** heilen, füllen Zauberpunkte oder Ausdauer auf, reinigen, vergiften oder schläfern ein. Was einer tut, zeigt
  erst der erste Schluck; nach drei bis sechs Schlucken ist er trocken.

## Reisen über die Weltkarte

`worldgen/play/travel.py` führt die Gruppe zu Fuß über die Weltkarte, mit Lagern und Begegnungen.

```python
from worldgen.play import Journey, TravelError, plan_route

route = plan_route(world, here, goal)       # Weltkacheln; TravelError mit lesbarem Text, wenn kein Landweg hinführt
route.text, route.hours, route.nights       # "31 hours on foot, 2 nights in camp", Aufbruch am Morgen
route.describe(clock), route.supplies(party, clock)          # dasselbe für einen Aufbruch jetzt
journey = Journey(world, party, clock, route, frontier)       # die verlassenen Zellen schlafen ein
stop = journey.go()                         # läuft bis zum nächsten Halt: "encounter" oder "arrived"
while stop.kind == "encounter":             # stop.creatures, stop.at_night, stop.log
    ...                                     # kämpfen; nach einer Niederlage journey.stop()
    stop = journey.go()
# Gruppe in stop.tile absetzen, dann frontier.move(gx, gy, via="travel")
```

- **Weg.** Der Weg macht Umwege um Land, das für die Gruppe zu gefährlich ist, und das Spiel nennt die höchste
  Gefahr unterwegs. Sonst schnellster Weg über Land, 6 Stunden je Weltkachel, in Sumpf, Dschungel, Sand und Schnee das
  Anderthalbfache, im Gebirge das Doppelte. Meer und Seen sind nicht begehbar, andere Landmassen erreicht man nur per Wegstein.
- **Tage.** 12 Stunden Marsch, dann Lager bis 6 Uhr nach den Regeln von `play.rest`. Nach einem Überfall schläft
  die Gruppe den Rest der Nacht ungestört.
- **Begegnungen.** Je Marschstunde 1 % plus 0,5 % je Monsterstufe des Landes (höchstens 6 %), in Kacheln mit einer
  Siedlung ein Viertel davon, nach einem Kampf 6 Stunden Ruhe. Die Truppgröße begrenzt `RestRules.pack_budget`.
  Zahlen in `TravelRules`.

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

## Plausibilität prüfen

```bash
python -m worldgen.review                       # 8 Welten: Klimazonen, Biome, Geologie, mit Vergleichswerten der Erde
python -m worldgen.review --tilt 0 --seeds 1 2  # dieselbe Messung für einen Planeten ohne Achsneigung
```

Die Temperatur folgt der Sonneneinstrahlung: `axial_tilt_deg` (Standard 23,5°) bestimmt, wie viel Sonne jeder
Breitengrad im Jahr bekommt und wie stark Sommer und Winter auseinanderliegen. Felder dazu: `temperature`
(Jahresmittel), `temp_summer`, `temp_winter`, `seasonality`, `continentality`. `tests/test_plausibility.py`
sichert die Zusammenhänge ab (kalte Pole, Regengürtel, Regenschatten, Biome in ihrer Klimazone, Gebirge an
Plattengrenzen, Ozeane mit Schelf und Tiefsee).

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
| `worldgen/stages/danger.py` | Gefahrenzonen, Gefahrenherde, Startorte und ihre Prüfung |
| `worldgen/stages/fauna.py` | Wildnisstufe der Welt, Stufe einer Zelle, Kreaturen je Kachel, Rudel im Startgebiet |
| `worldgen/data/fauna.py` | 341 Kreaturen: Tierwelt aus Dwarf Fortress, Wesen aus asiatischer Folklore, je mit Stufe |
| `worldgen/data/aspects.py` | Aspekte der Wesen: was sie sind und wer sie haben kann |
| `worldgen/data/lore.py` | Namen und Kurzbeschreibungen der Wesen und Völker, siehe „Östliche Welt“ |
| `worldgen/data/flora.py` | Pflanzenarten der Biome und der drei Höhlenebenen |
| `worldgen/data/races.py` | fünf Völker aus Dwarf Fortress, dreizehn aus asiatischer Folklore, dazu vier nur für alte Spielstände |
| `worldgen/dungeon/` | Dungeons unter Ruinen, Gewölben und Städten: Ebenen, Begegnungen, Fallen, Truhen, Brunnen, Erkundung |
| `worldgen/quests.py` | Questboards: Aufträge aus Land, Dungeons und Siedlungen, Fristen, Belohnungen |
| `worldgen/sim/life.py` | Lebenssimulation der aktiven Zellen: zellulärer Automat (Futter, Witterung), wandernde Tiere und Monster |
| `worldgen/data/behavior.py` | Verhalten je Kreaturenart: Streifradius, Unruhe, Nahrung, Verhalten gegenüber der Gruppe |
| `tools/balance/` | Messskripte für die Balance von Stufe 1 bis 50, Ergebnisse vorher und nachher in `results.md` |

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

## Gefahrenzonen

`worldgen/stages/danger.py` läuft als letzte Stufe der Welt und gibt jeder Landkachel eine Gefahrenstufe von 1 bis 9
(`world.fields["danger"]`).

| Stufe | Monsterstufe des Lands | Köpfe je Rudel etwa | Ebenen höchstens | Stufe der letzten Ebene |
| --- | --- | --- | --- | --- |
| 1 | 2 | 3 | 3 | 5 |
| 2 | 3 | 3 | 6 | 9 |
| 3 | 5 | 3 | 9 | 14 |
| 4 | 7 | 3 | 12 | 19 |
| 5 | 10 | 3 | 15 | 25 |
| 6 | 13 | 3,5 | 18 | 31 |
| 7 | 17 | 4 | 21 | 38 |
| 8 | 20 | 5 | 24 | 44 |
| 9 | 23 | 6,5 | 27 | 50 |

- **Verdopplung.** Bedrohung = Trefferpunkte mal Schaden aller Köpfe eines Rudels (`threat`). Sie wächst je Stufe um das
  Zwei- bis Dreifache. An echten Rudeln aus vier Welten gemessen verdoppelt sie sich im Schnitt je Stufe (1,6 bis 3,1).
- **Herde.** Gefahr fällt von Gipfeln (`world.hearts`) nach außen ab, der Weg dorthin führt also immer durch schwächeres
  Land. Unter jedem Herd liegt ein Dungeon mit voller Tiefe; fehlt dort eine Ruine, entsteht ein Schlund (`Site.kind == "lair"`).
  Hohe Herde sind selten und halten Abstand voneinander, mittlere sind häufig.
- **Startorte.** `world.starts`: Orte mit Gasthaus auf Land der Stufe 1, der beste zuerst. Jeder hat auf dem Landweg höchstens vier
  Kacheln weiter Land der Stufe 2 oder mehr, und von jedem kommt man zu Fuß oder über einen Wegstein in den Rest der Welt.
- **Prüfung.** `check(world)` zählt Kacheln, Herde und Startorte und nennt Mängel: zu wenige Startorte, zu wenig zahmes Land,
  kein Herd ab Stufe 7 oder eine Lücke in den Ebenenstufen der Dungeons. `run` legt die Zonen bis zu sechsmal, je nach
  Mangel zahmer oder kühner, und behält die beste. In der kleinsten Weltgröße (`pocket`) reicht der Platz in etwa jeder
  dritten Welt nur für Stufe 5 oder 6.
- **Erfahrung.** Der Anteil einer Figur hängt vom Stufenabstand ab (`rules.xp_share`): bis zwei Stufen unter ihr voll, danach
  halbiert er sich je zwei Stufen, für stärkere Gegner gibt es 10 % je Stufe mehr (höchstens 50 %).
- **Alte Spielstände.** `WorldConfig.danger_zones` fehlt dort und gilt als aus: Die Welt bleibt, wie sie war.

Zahlen in `LEVELS`, `HEADS` und `DangerRules`.

## Festungen

Jenseits der Gefahrenstufe 3 siedelt niemand mehr. Damit Gruppen dort eine Basis haben, steht bei jedem Herz ab
Stufe 5 eine Festung (`stages/strongholds.py`, `Site.kind == "stronghold"`), höchstens 3,5 Kacheln entfernt und in Land ab
Stufe 4. Nahe Herzen teilen sich eine; ein Herz der Stufe 5 mitten zwischen Dörfern hat keine. Jede bietet Gasthaus,
vier Läden, Tempel und Wegstein. Auf der Weltkarte ist sie ein kleiner Zinnenturm.

```python
from worldgen.play import Strongholds
keeps = Strongholds(world, clock)       # Zahlen in StrongholdRules
keeps.arrive(tile)                      # nach jedem Schritt in eine andere Kachel
clock.subscribe(lambda c, m: keeps.tick())
keeps.admit(site_id)                    # ShopError mit Begründung, wenn die Tore zu sind
keeps.used(site_id)                     # nach einer Dienstleistung: das Versprechen, sie zu verteidigen
keeps.beaten(tile, "land")              # gewonnener Kampf: "land", "dungeon" oder "boss"
fight = keeps.wave(site_id, party)      # nächste Welle als Encounter, danach keeps.after_wave(...)
keeps.report(site_id)                   # alles für die Anzeige
```

* **Druck**: Im Umkreis von 3 Kacheln sammeln sich Monster, 8 Punkte am Tag. Ein Rudel im Freien nimmt 6 weg, ein
  Kampf im Dungeon 1, ein Boss 15. Bei 100 bricht ein Heer auf und wird zwei Tage vorher angekündigt.
* **Versprechen**: Wer schläft, handelt oder heilen lässt, schuldet der Festung sieben Tage lang die Verteidigung. Bricht in
  dieser Zeit ein Heer auf, ist sie Pflicht.
* **Belagerung**: Ist das Heer da, schließen die Dienste. Die Gruppe hat 24 Stunden, um 3 bis 5 Wellen zu schlagen. Die
  letzte führt ein Kriegsherr. Zwischen zwei Wellen heilen die Heiler 35 %, länger als zwei Stunden wartet keine.
* **Ruf** von -100 bis 100: Verteidigt +20, zurückerobert +30, Wort gebrochen -30. Ab -50 bleiben die Tore zu, ab 40 sind die
  Betten frei. Geräumte Rudel in der Nähe heben schlechten Ruf langsam bis 0. Der Wegstein bleibt immer offen.
* **Fall**: Zwei Heere hintereinander ohne Hilfe, und die Festung fällt. Die Gruppe kann sie zurückerobern, sonst tut es
  das Reich nach 30 Tagen.

Eine Festung lebt erst, wenn die Gruppe ihr zum ersten Mal nahe kommt. Ältere Spielstände laden weiter und bekommen die
Festungen dazu. Gemessen mit Gruppen aus simulierten Laufbahnen, die der Autopilot ohne Flucht und Tränke spielt: Auf der
Stufe des Landes gewinnen etwa 60 bis 70 % die ganze Verteidigung, vier Stufen darüber etwa 80 bis 100 %.

## Stadtwachen

Folgt ein Rudel der Gruppe in ein Dorf oder eine Stadt, greifen die Wachen es an (`worldgen/play/guards.py`, Zahlen in
`GuardRules`). Wer folgt, sagt die Lebenssimulation (`LifeSim.followers()`); `Game.call_guards` ruft die Wachen, sobald das
Rudel in der Stadt oder nahe bei der Gruppe ist. Der Kampf läuft von selbst ab und steht im Logbuch, ohne Erfahrung und Beute.

| Ort | Trupps zu fünft | Stufe |
| --- | --- | --- |
| Dorf | 1 | Monsterstufe des Landes + 1 |
| Kleinstadt, Festung | 2 | + 3 |
| Stadt | 3 (Hauptstadt 4) | + 5 |

```python
from worldgen.play import Guards
guards = Guards(world, clock, keeps)
clash = guards.meet(site_id, creatures)     # slain, fled, left, hurt, killed, wounded, change, log
guards.admit(site_id)                       # ShopError, wenn der Ort die Gruppe nicht mehr bedient
guards.report(site_id)                      # alles für die Anzeige
```

* **Ablauf**: Ein Trupp kämpft, der nächste löst ihn ab, wenn er geschlagen ist. Die Monster behalten ihre Wunden. Schlägt ein
  Rudel alle Trupps, bleibt es auf der Fährte der Gruppe.
* **Ruf** von -100 bis 100: je tote Wache -6, je schwer verwundete (unter einem Drittel der Trefferpunkte) -2, alle Trupps
  geschlagen -10. Ab -50 bedienen Gasthaus, Läden, Tempel und Lehrer die Gruppe nicht mehr; Questtafel und Wegstein bleiben.
  Ein bezahlter Auftrag des Orts bringt +10, ein schlechter Ruf bessert sich um 1 am Tag.
* **Verluste**: Gefallene werden ersetzt, zwei am Tag. Bis dahin sind es weniger.
* Festungen haben auch Wachen. Ihr Ruf ist der, den `Strongholds` führt. Während einer Belagerung sind sie nicht frei.
* Höfe, Minen und Ruinen haben keine Wachen.

## Ruf bei Völkern, Städten, Sekten und Organisationen

`worldgen/play/reputation.py` (Zahlen in `ReputationRules`, Tabellen `BLOOD` und `ECHO`), Sekten und Organisationen in
`worldgen/data/factions.py`, Tests in `tests/test_reputation.py`. Jeder Ruf läuft von -100 bis 100:

    Ruf = Herkunft der Gruppe (Mittel über alle Mitglieder) + Taten für das Volk + Taten für den Ort, die Sekte, die Organisation

* **Herkunft**: Zwerge und Elfen hassen sich (-40), Halbe verlieren überall 20 und gewinnen unter sich 20, bei Halben verlieren
  alle anderen 20. Menschen und Yao -10, Elfen und Yao +10, Zwerge und Menschen +10, das eigene Volk +10, sonst 0.
* **Nebenwirkungen**: Jeder Ort, jede Sekte und jede Organisation gehört zu einem Volk. Das Volk rechnet 30 % jeder Tat an, und
  davon spüren Freunde und Feinde einen Teil (Elfen +10: Zwerge -6, Yao +3). Allein dadurch bewegt sich kein Ruf über 40 hinaus.
* **Wirkung**: Preise (`Reputation.terms`, hängt als `terms` an Gasthaus, Laden, Tempel und Lehrern), ab -50 geschlossene Türen.
  Neue Dienste mit `Game.reputation.admit(service)` prüfen. Arbeit gibt es immer, schlechter Ruf verblasst.
* **Sekten und Organisationen**: Hallen folgen aus der Welt (`halls(world)`) und stehen in keinem Spielstand. Arbeit über
  `QuestBook.work`, Beitritt ab 25, vier Ränge nach Ruf und Stufe, Vorteil je Rang und Wochenlohn. Eine Sekte und eine Organisation zugleich.
* **Viertel der Halben**: Ein Laden, dessen `race` ein halbes Volk ist, zählt mit eigenem Ruf (`Reputation.quarter`); Aufträge von
  dort tragen `data={"people": "half_elf"}`.
* Die Taten für Orte führen weiter `Guards` und `Strongholds` (`deeds`); `standing` enthält das Volk schon.

## Fauna und Monsterstufe

- **Kreaturen.** Jede Art hat eine Stufe von 1 (Hase, Nuppeppo) bis 20 (Bronzekoloss), Lebensräume
  (Biome, Fluss, See, Meer, Höhlenebene 1 bis 3), ein Medium (Land, Wasser, Luft) und eine Rudelgröße.
  Die Tierwelt und die niedrigen Stufen kommen aus Dwarf Fortress, die meisten Wesen ab Stufe 3 aus
  asiatischer Folklore. Riesentiere und Tiermenschen gibt es wie in Dwarf Fortress nur in wilden Gegenden, Untote
  nur in verderbten, Konstrukte und Dämonen nur bei starker arkaner Strömung.
- **Stufe einer Zelle.** `level` ist ein Eingabewert des Startgebiets. Er gilt in der Mitte. Zum Rand
  hin geht er in die Wildnisstufe über (`wild_level`, ein Feld der Weltkarte, das aus den Gefahrenzonen kommt), der äußerste Streifen hat genau die Wildnisstufe. Ein Startgebiet
  der Stufe 1 hat deshalb innen harmlose Tiere und am Rand stärkere Monster. Weil die Wildnisstufe nur
  vom Ort abhängt, passen Nachbarzellen an der Grenze immer zusammen, egal welche Stufe sie haben und
  in welcher Reihenfolge sie entstehen. Jede Höhlenebene liegt zwei Stufen höher (`cavern_level_step`).
- **Auswahl.** An einem Ort der Stufe N lebt nichts über Stufe N + 1. Gewöhnliche Tiere stellen bei
  Stufe 1 etwa 90 Prozent, ihr Anteil sinkt mit der Stufe auf 15 Prozent.
- **Älteste.** In Land ab Stufe 5 stehen auch schwächere Arten auf mindestens 90 % der Stufe des Orts
  (`individual_level`), bis Stufe 40. So hat gefährliches Land genug Arten, obwohl die stärkste Stufe 20 hat.
  Einzelgänger tun sich dort zusammen, in den höchsten Zonen sind alle Rudel größer (höchstens neun Köpfe).
- **Weniger, aber bunter.** Je höher das Land, desto weniger Monsterrudel stehen darin (`CROWD` in `stages/fauna.py`: ab
  Gefahr 4 noch 60 %, auf Gefahr 9 noch 15 %). So bleibt es überall bei zwei bis vier Kämpfen je 100 Schritte. Ab
  Ortsstufe 10 stellt keine Art mehr als die Hälfte der Monster, wo wenigstens drei passende leben (`VARIED_FROM`).
  Fünf Arten der Dungeons (Trollberserker, Sturmriese, Frostwyrm, Gletscherkoloss, Frostelementar) leben deshalb auch im Freien.
- **Platzierung.** Wie die Pflanzen ohne Zufallsfolge: Die Welt ist in Felder von 16 Voxeln geteilt, ein
  Hash entscheidet je Feld über Rudel, Art und Standorte. Rudel an einer Grenze sind von beiden Seiten
  dasselbe Rudel. `fauna_density`, `start_level`, `level_edge_band`, `wild_level_min` und
  `wizardry_share` stellen das ein.


- **Schwache Rudel am Start.** Eine Zelle mit eigener Stufe bis 2 (die Startzelle) hat mindestens
  `starter_packs` (10) feindliche Rudel der Stufen 1 und 2, auch in der Wüste. Sie stehen auf dem zahmsten
  freien Boden, mindestens 32 Voxel vom Startpunkt und nie am Zellrand, die Nähte bleiben also gleich.
  Besteht die Zelle fast nur aus Wasser oder Stadt, können es weniger sein.

## Lebenssimulation: wandernde Tiere und Monster

Der Generator sagt, wer in einer Zelle lebt. `worldgen/sim` sagt, wo sie jetzt sind. Die Simulation
schreibt nie in die Welt oder in ein Startgebiet, der veränderliche Zustand liegt nur in `LifeSim`.

```python
from worldgen.sim import LifeSim, SimConfig

sim = LifeSim(world, SimConfig(monster_roam_scale=1.5))
cell = sim.activate(rx, ry, 4, 4, level=1)      # wie world.area(...); oder activate(0, 0, area=fertiges_gebiet)
sim.set_actors([(gruppe_x, gruppe_y, 0)])       # wo die Gruppe steht (x, y, Ebene)
events = sim.step()                             # ein Tick; liefert Risse und Geburten
sim.creatures(cell)                             # LiveCreature: Art, Ort, uid, Heimat, Hunger, Stimmung
sim.positions(layer=0)                          # {(x, y): Kreatur} für eine Karte
sim.remove(uid)                                 # im Kampf gefallen
sim.advance(minutes, night=True)                # an eine Spieluhr hängen: Minuten statt Ticks, Tag oder Nacht
sim.hostiles_near(x, y, radius)                 # feindliche Kreaturen in der Nähe, für Überfälle beim Rasten
```

Ansehen im Terminal: `python -m worldgen.sim --seed 7 --ticks 400 --every 100 --party`
(`--monster-roam 3` lässt Monster dreimal so weit streifen, `--neighbours` schaltet die acht Nachbarzellen dazu).

- **Zellulärer Automat.** Über allen aktiven Zellen liegt ein Gitter mit Feldern von 4 Voxeln Kantenlänge
  und drei Größen. *Futter* wächst bis zu dem nach, was die Pflanzendecke hergibt, und breitet sich von
  bewachsenen Nachbarfeldern auf kahle aus. *Beutewitterung* und *Gefahrenwitterung* werden von den Tieren
  gelegt, verteilen sich auf die Nachbarfelder und verfliegen.
- **Kreaturen.** Jede bewertet pro Tick die neun Voxelsäulen um sich und nimmt die beste. Pflanzenfresser
  gehen dem Futter nach und der Gefahr aus dem Weg, Jäger folgen der Beutewitterung und reißen Beute bis
  zu ihrer eigenen Stufe, Rudel halten zusammen. Satte Pflanzenfresser füllen ihr Rudel wieder auf, aber
  nie über die erzeugte Größe. Futter und Jagd gibt es
  bisher nur an der Oberfläche, in Wasser, Luft und Höhlen streifen die Kreaturen nur.
- **Wie weit sie streifen** steht je Art in `data/behavior.py` (`roam`, in Voxeln um den erzeugten
  Standort): Konstrukte bewachen ihren Platz (3), Rehe ziehen durch ihren Wald (20), ein Drache
  patrouilliert ein Tal (48). Dazu `pace` (wie oft sie sich bewegen), Nahrung und das Verhalten gegenüber
  der Gruppe: scheue fliehen, feindliche kommen bis `chase` Voxel über ihren Streifradius hinaus nach, siehe auch „Weglaufen und Verfolgen“,
  niemand tritt auf das Feld der Gruppe. Zur Laufzeit stellen `SimConfig.roam_scale`,
  `monster_roam_scale`, `pace_scale` und `overrides` (Art oder Kreaturentyp) das um.
- **Rückkehr.** Drei Spieltage nach dem letzten Verlust (`respawn_days`, 0 = nie), in der Startzelle schon
  nach einem (`respawn_days_start`), stehen die fehlenden
  Mitglieder eines Rudels wieder an ihrem alten Standort, sobald die Gruppe mehr als 30 Voxel entfernt ist.
  Herden gleichen kleine Verluste weiter durch Geburten aus und kommen nur zurück, wenn keines mehr lebt.
  `advance(minutes, night, max_ticks=15)` kürzt lange Zeitspannen ab, zählt die Zeit dafür aber voll.
- **Tag und Nacht.** Jede Art hat `active` (`day`, `night`, `any`): Pflanzenfresser sind tagsüber
  unterwegs, Untote, Wölfe, Eulen, Werwesen und Spinnen nachts. Außerhalb ihrer Zeit bewegen sie sich
  nur ein Viertel so oft und bemerken die Gruppe erst auf halbe Entfernung. Die Simulation hat keine
  eigene Uhr: `set_night` oder `advance(minutes, night)` sagt ihr die Tageszeit, ein Tick steht für
  `SimConfig.minutes_per_tick` Spielminuten (Vorgabe 1).
- **Zellgrenzen.** Zwischen aktiven Nachbarzellen wandern Kreaturen frei. Die Grenze zu einer nicht
  aktiven Zelle ist für sie eine Wand. `deactivate` legt eine Zelle mit allem schlafen, was gerade in ihr
  ist, auch mit Besuchern von nebenan; `activate` weckt sie unverändert, die Zeit dazwischen wird nicht
  nachgeholt. Aktive Zellen liegen in einem gemeinsamen Raster, deshalb eine `LifeSim` je zusammenhängender
  Gegend.
- **Kein Zufall.** Jede Entscheidung ist ein Hash aus Seed, Kreatur und Tick. Gleiche Aufrufe ergeben
  dieselbe Welt. `state()` und `LifeSim.restore()` speichern und laden den Zustand als einfache Listen.
- **Tempo.** Etwa 2 ms je Tick für eine Zelle von 4 x 4 Regionskacheln mit rund 370 Kreaturen.

## Charaktere und Kampf (Regeln nach Wizardry VI/VII)

`worldgen/rpg/` ist das Regelwerk für Charaktere und rundenbasierten Kampf, als reine Logik ohne Grafik.
Es hängt nur an `worldgen.core` (Zufall aus dem Seed), an der Völkerliste `data/races.py` und an der
Kreaturenliste `data/fauna.py`.

```bash
python -m worldgen.rpg --seed 7 --level 3 --foes wolf:3 zombie:2   # Gruppe auswürfeln und kämpfen lassen
python -m pytest tests/test_rpg.py                                  # 44 Tests, ca. 5 s
```

```python
from worldgen.rpg import *

# Erschaffung wie in Wizardry: Volk wählen, Bonuspunkte würfeln, Klasse nach Mindestwerten
bonus = roll_bonus_points(rng)                       # meist 6 bis 11, selten viel mehr
eligible_classes("felpurr", bonus, sex="female")     # welche Klassen damit erreichbar sind
vi = create_character("Vi", "felpurr", "samurai", sex="female", bonus=bonus, allocate={"spd": 2})
party = create_party([("Brenna", "dwarf", "fighter"), ("Sil", "elf", "mage"), ...], seed=7)

# Stufenaufstieg: automatisch, oder Schritt für Schritt für einen Aufstiegsbildschirm
vi.gain_xp(5000)                                     # steigt sofort auf, verteilt selbst
up = vi.level_up(auto_train=False, auto_spells=False)   # LevelUp: Trefferpunkte, Attribute, Punkte
vi.train("sword", 3); vi.learn_spell(vi.learnable_spells()[0].key)
vi.sheet()                                           # alles als einfache Daten (für UI und JSON)

# Kampf: alle wählen, dann wird die Runde nach Initiative ausgespielt
fight = encounter_from_creatures(party, area.creatures[:5], seed=1)   # platzierte Kreaturen der Fauna
fight.options(vi)                                    # erlaubte Aktionen und Ziele dieser Runde
events = fight.round({vi: Attack(0), sil: Cast("sleep", 2, 0)})   # ohne Befehl handelt die Figur selbst
[e.text for e in events]; fight.state()              # Protokoll und Zustand beider Seiten
result = fight.run()                                 # oder bis zum Ende: Sieger, Erfahrung, Gold
cast_outside_combat(odo, SPELL_BY_KEY["heal_wounds"], 2, target=vi)   # Zaubern im Lager
use_item_outside_combat(vi, "heal_potion")           # Trank oder Schriftrolle im Lager, ohne Zauberpunkte
```

| Datei | Inhalt |
| --- | --- |
| `rpg/rules.py` | Attribute, Reiche, Zustände, Reichweiten, Würfel; `Rules` mit allen Stellschrauben |
| `rpg/races.py` | Startwerte der sieben spielbaren Völker, dazu die älteren für alte Spielstände |
| `rpg/lineage.py` | Abstammungen, Blutlinien, Körpertechniken und ihre Stufen |
| `rpg/classes.py` | die 14 Klassen: Mindestwerte, Trefferwürfel, Zauberbücher, Skills, Erfahrungstabelle |
| `rpg/skills.py` | 34 Skills: Waffen, Körper, Wissen, persönliche Skills |
| `rpg/tiers.py` | Skill-Stufen: Obergrenze, Preis, Mindeststufe |
| `rpg/branches.py` | zwei Versionen je Skill auf Master |
| `rpg/dao.py` | Wurzeln, Elemente, Pfade und höhere Daos |
| `rpg/legends.py` | was Legendär und Göttlich je Skill bewirken |
| `rpg/spells.py` | 96 Zauber in 6 Familien (Reichen) und 4 Zauberbüchern, Machtstufen 1 bis 7 |
| `rpg/items.py` | Waffen, Rüstungen, Munition, Tränke, Bomben, Schriftrollen, Stäbe, Schmuck; Startausrüstung je Klasse |
| `rpg/cultivation.py` | Titel der Stufen: von Qi Refining bis Ascension |
| `rpg/loot.py` | Beute der Besiegten und Schatztruhen nach Stufe |
| `rpg/character.py` | `Character`, `Party`: Erschaffung, Stufenaufstieg, Klassenwechsel, Ausrüstung, Rast |
| `rpg/monsters.py` | `MonsterTemplate`: Kampfwerte aus Stufe, Art und Größe; Adapter für `data/fauna.py` |
| `rpg/magic.py` | Zaubern: Kosten, Versprecher (Oratory), Resistenz, Wirkungen; `Event` |
| `rpg/combat.py` | `Encounter`: Reihen und Reichweiten, Initiative, Angriffe, Wolken, Beschwörungen, Flucht, Gegner-KI |

**Charaktere.** Acht Attribute (Stärke, Intelligenz, Frömmigkeit, Vitalität, Geschick, Tempo, Persönlichkeit,
Karma, höchstens 18). Jedes Volk hat Startwerte, die Klasse verlangt Mindestwerte, die Lücke füllen die
gewürfelten Bonuspunkte. Elf Völker haben Startwerte und Resistenzen aus den Spielen (nach
der FAQ von Stephen S. Lee), die übrigen (Goblins, Kobolde, Nezumi ...) eigene Werte
im selben Rahmen. Das Geschlecht ändert nichts an Werten oder Klassenwahl; die Regeln des Originals (Frauen 2 Stärke
weniger, je 1 Persönlichkeit und Karma mehr, Walküre nur weiblich) liegen abgeschaltet in
`Rules.sex_modifiers` und `Rules.valkyrie_female_only`. Beim Aufstieg gibt es Trefferpunkte nach den Würfeln der Klasse
(Kämpfer 1W5+5, Magier 1W3 ...) plus Vitalität ab 15 (bei der Erschaffung einmalig
6 dazu, `Rules.starting_hp_bonus`, damit Stufe 1 die ersten Kämpfe übersteht), ein bis zwei Attributszuwächse, 4+1W6 Skillpunkte,
neue Zauber und Zauberpunkte je Reich. Jede Figur hat eine verdeckte Fehlchance, die bei 100 beginnt und
bis Stufe 20 je Aufstieg um den Würfel der Klasse sinkt (Zauberer 1W3, Kämpfer 1W4+1, Sword Cultivator und Shadow Assassin
1W4+2); daraus entsteht der Grundwert zum Treffen. Die Erfahrungstabellen sind die des Spiels: Verdopplung
bis Stufe 11, danach ein fester Betrag je Stufe. Geschick und Tempo ab 15 senken die Rüstungsklasse,
Stärke ab 15 hebt den Schaden. Tragkraft 9 Pfund je Stärke plus 4,5 je Vitalität, Überladung kostet
Trefferchance und Rüstungsklasse in den Stufen des Handbuchs. Waffen- und Körperskills wachsen außerdem
durch Benutzen. Der Klassenwechsel setzt auf Stufe 1 und die Mindestwerte der neuen Klasse zurück;
Trefferpunkte, Skills, Zauber und Fehlchance bleiben, und bis zur alten Höchststufe gibt es je Aufstieg
nur 1 Trefferpunkt.

**Magie.** Ein Zauber kostet Grundkosten mal Machtstufe aus dem Punktevorrat seines Reichs (Feuer, Wasser,
Luft, Erde, Geist, Göttlich). Jedes Reich ist eine **Zauberfamilie** mit eigenem Skill (Fire,
Water, Air, Earth, Mental und Divine Magic; die heiligen Zauber sind Divine). Er wächst nur, wenn man Zauber dieser
Familie spricht, und öffnet ihre Zauberstufen (18, 36, 54, 72, 90, 98); eine vernachlässigte Familie bleibt höchstens
zwei Zauberstufen hinter der besten. Die vier Zauberbücher sagen nur noch, welche Zauber eine Klasse lernen kann;
ein Zauber der Stufe X lässt sich mit Machtstufe Y erst ab Charakterstufe X + Y - 1 sprechen. Mischklassen
lernen ab Stufe 3, der Shadow Assassin ab Stufe 5. Nur eine beschworene Gruppe je Seite.
Gesprochene Zauber können misslingen oder zurückschlagen, dagegen hilft Oratory; Alchemie wird nicht
gesprochen und trotzt dem Verstummen.

**Kampf.** Die Gruppe steht in zwei Reihen (die ersten drei vorn), die Gegner in Gruppen hintereinander.
Reichweiten wie im Handbuch: kurze Waffen von den ersten drei Plätzen auf die ersten zwei Gegnergruppen,
lange Nahkampfwaffen von allen Plätzen auf die ersten zwei, Wurfwaffen auf die ersten drei, Schusswaffen
und Zauber überallhin; fällt eine Reihe, rückt die nächste auf. Jeder Schwung hat drei Würfe wie im
Original: treffen, die Rüstung durchdringen, Schaden. Ein Treffer, der nicht durchdringt, prallt ab
(Ereignis `glance`). Die Angriffsarten haben die Werte des Handbuchs, zum Beispiel Stoß -2 Treffen,
+2 Durchdringen, +1 Schaden, und Rundumschlag -4, -4, doppelter Schaden. Trefferchance aus Fehlchance,
Waffenskill, Geschick und Rüstungsklasse des Ziels (10 ist ungerüstet, kleiner ist besser). Bis zu zwei
Angriffe je Hand und bis zu drei Schwünge je Angriff nach Stufe, Tempo und Geschick. Die Formeln hinter
den drei Würfen und die Initiative sind eigene, die des Originals hat niemand veröffentlicht. Zustände: schlafend, gelähmt, vergiftet, versteinert,
wahnsinnig, geblendet, übel, juckend, verängstigt, krank, verstummt, verlangsamt. Klassenfähigkeiten:
tödlicher Treffer (Sword Cultivator, Shadow Assassin, Mönch), Verstecken und Hinterhalt (Dieb, Shadow Assassin, Mönch), Untote bannen
(Priester, Bischof, Lord), Berserker (Kämpfer), Säureatem (Dracon), Lieder ohne Zauberpunkte (Barde).

**Monster.** Die Arten kommen aus `data/fauna.py`, ihre Stufe (1 bis 20) ist dieselbe Skala wie die
Charakterstufe. `MonsterTemplate.from_creature` leitet Trefferpunkte, Rüstung, Angriffe, Resistenzen,
Immunitäten und Erfahrung aus Stufe, Art und Größe ab; einzelne Werte lassen sich je Art überschreiben.
Einzelgänger sind zäher als Rudeltiere gleicher Stufe. Eingestellt per Simulation: eine Gruppe aus sechs
Charakteren mit Startausrüstung und Autopilot gewinnt gegen Gegner ihrer Stufe in etwa neun von zehn Kämpfen
und verliert dabei etwa ein Fünftel ihrer Trefferpunkte; drei Stufen darüber gewinnt sie noch etwa zwei
von drei. Ein Stufenaufstieg braucht rund 15 bis 25 solcher Kämpfe. Magier, Priester, Alchemisten,
Psioniker und Bischöfe beginnen mit Schleuder und 40 Steinen in der Hand und der Nahkampfwaffe im
Gepäck, damit sie auch aus der hinteren Reihe angreifen.

**Skill-Stufen.** Jeder Skill hat Stufen (`rpg/tiers.py`): Basic bis 25, Expert bis 50, Master bis 75,
Grandmaster bis 100. Innerhalb der Stufe wächst er durch Gebrauch, ist er voll, öffnen Skillpunkte die nächste
Stufe (5, 10, 20 Punkte, ab Charakterstufe 3, 6, 12; `Character.open_tier`). Grandmaster öffnet nur ein Lehrer für
1.000 Gold: `play/trainers.py` verteilt alle Skills nach Volk auf die Städte, jeden auf mindestens zwei. Waffen, Schild, Zauberfamilien und
Oratory wachsen nur durch Gebrauch, Wissens- und persönliche Skills, Shadow Arts und Vital Strike nur durch Lernen
(ein Punkt bringt 3), selten gebrauchte wie Skulduggery durch beides. Stufen einer Zauberfamilie
kosten die Hälfte, und ein Zauber übt doppelt (`Rules.family_price`, `lessons_spell`), weil Zauberer sich auf mehrere
Familien verteilen. `gain_xp` bringt keine Übung;
`Character.rise_to(stufe)` macht eine Figur mit der üblichen Übung erfahren.

**Wer gar nicht erst angreift.** Normale und territoriale Monster, die acht oder mehr Stufen unter dem Durchschnitt der Gruppe
liegen, gehen nicht mehr von selbst auf sie los, auch nicht nachts oder auf Reisen. Jäger kommen weiterhin, und wer angegriffen
wird, wehrt sich. In Dungeons gilt das nicht. `OVERAWED_LEVELS = 0` in `data/behavior.py` schaltet die Regel ab.

**Wer mitkämpft.** Im Freien kommen höchstens zwei Rudel und zwölf Gegner in einen Kampf: das angegriffene und das nächste
feindliche in drei Schritten Umkreis (`join_packs`, `join_foes` in `SimConfig`). Wer sonst dort steht, hält sich heraus und lässt die
Gruppe zwei Stunden in Ruhe.

**Weglaufen und Verfolgen.** Die Gruppe läuft gemeinsam: ein Versuch je Runde, nicht einer je Figur (`Encounter.flee_chance`).
Wer nachsetzt, entscheidet das Wesen der Art (`nature_of` in `data/behavior.py`, `Encounter.would_follow`):

| Wesen | Wer | Im Kampf | Danach |
| --- | --- | --- | --- |
| scheu (`timid`) | Rehe, Vögel, andere Pflanzenfresser | folgt nie, läuft selbst davon | |
| normal | Orks, Untote, Insekten, Bären, die meisten Monster | folgt, wenn das Rudel noch die Hälfte seiner Trefferpunkte hat und die Gruppe höchstens 60 % | bleibt bis zu einer Stunde in der Nähe seines Reviers dran |
| Jäger (`hunter`) | Wölfe, Hyänen, Gesetzlose, Dämonen, Vampire | folgt immer | bleibt einen Tag auf der Spur, auch durch Stadttore; Lagern ist unmöglich |
| Revier (`territorial`) | Drachen, Riesen, Trolle, Konstrukte, Elementare, Schleime | folgt, solange es nicht schwer verletzt ist | bis zur Grenze seines Reviers (`roam` + `chase`); im Revier greift es jeden an |

`R` lässt eine Figur laufen, `Umschalt+R` alle auf einmal. Bosse laufen nie davon, auch nicht aus Furcht. Folgt niemand, gelingt die Flucht zu 90 %, bei Verfolgern zu 50 %, bei Jägern zu 30 %. Tempo, höhere Stufe und Überzahl der
Verfolger zählen mit; wer weiterkämpft, statt zu laufen, senkt die Chance. Misslingt der Versuch, bekommt der schnellste Verfolger
sofort einen freien Angriff; danach kann die Gruppe es wieder versuchen, jedes Mal mit 10 % mehr. Die Zahlen stehen in `Rules`
(`flee_*`, `follow_*`, `territory_fit`, `timid_flight`).

Auf der Karte führt `LifeSim` die Verfolger (`followers`, `follow`, `forget`): Die Gruppe hat sechs Minuten Vorsprung, dann laufen
Jäger den kürzesten Weg zu ihr. Sind sie schneller, holen sie sie ein; sind sie langsamer, verlieren sie nach 60 Voxeln die Spur.
Verletzte Monster behalten ihre Wunden (`hurt`, heilen in zwölf Stunden) und meiden die Gruppe, Jäger ausgenommen. In Dungeons
verlassen nur Jäger ihren Raum (`Delve.hunt`): Wer steht, sucht oder lagert, den holen sie ein.

Gemessen mit sechs Figuren in Startausrüstung, 120 Kämpfe je Fall: Gegen Gegner drei Stufen über der Gruppe endet höchstens jede
zwanzigste späte Flucht tödlich. Gegen Gegner sechs Stufen darüber wird die Gruppe, wenn sie erst nach zwei Gefallenen läuft, von
Jägern in 6 bis 40 % der Kämpfe ausgelöscht, von Revierwächtern in 6 bis 21 %, von normalen Monstern in 2 bis 10 % (am häufigsten
auf Stufe 1), bei sofortiger Flucht in 0 bis 18 %. Auf der Karte: 2 von 24 Gruppen der Stufe 1 starben, während sie einen Tag durch
ihr Startland liefen, vorher keine; auf Stufe 2 keine.

**Verstecken und tödlicher Treffer.** Shadow Arts ist eine Leiter: Basic versteckt sich vor dem Kampf nur im
Dunkeln (Nacht oder Dungeon, nicht gegen Humanoide und Gesetzlose mit Licht, nicht in Bosshallen), Expert vor jedem
Kampf, Master im Kampf, Grandmaster schlägt zu und verschwindet in einem Zug. Der Shadow Assassin beginnt bei der dritten
Sprosse, der Dieb bei der zweiten. Überfälle im Schlaf lassen keine Zeit. Tiere, Drachen, Untote und Bosse können
Versteckte am Rundenende entdecken. Vital Strike wirkt auf Basic nur gegen Hilflose, ab Expert auch aus dem
Versteck, ab Master gegen jeden.

**Verzweigungen** (`rpg/branches.py`). Auf Master wählt die Figur eine von zwei Versionen, die andere bleibt zu:
Sword (Duelist, Cleaver), Shadow Arts (Assassin, Ghost), Vital Strike (Headsman, Nerve Strike), Fire Magic (Blast,
Lance), Water Magic (Frost, Undertow), Air Magic (Lingering, Caustic), Earth Magic (Shatter, Ramparts), Mental Magic
(Dominion, Mindblade), Divine Magic (Mercy, Wrath).

**Völker und Blut** (`rpg/lineage.py`). Neue Figuren gehören zu einem von sieben Völkern (`PEOPLE`), gemessen am Menschen.
Zwerge (Stein) und Elfen (Wald) haben eine feste *Abstammung*, Yao eine von zwölf *Blutlinien*, die man wählt:
`create_character("Ling", "yao:fox", "mage")`. Beides gibt eine starke Wurzel, Attribute, Resistenzen, Sicht und eine Gabe und
sperrt die Gegenelemente. Menschen haben keine Wurzel und dürfen jedem Element folgen; sie und die Halben (Halbzwerg, Halbelf,
Halb-Yao) wählen eine *Körpertechnik* (`TECHNIQUES`) und bekommen je Stufe einen Skillpunkt mehr. Bei Halben schläft das Blut
bis Stufe 20, die Gegenelemente üben sie nur halb so schnell. Der Körper wächst bei allen in denselben Schritten (`STEPS`):
Stufe 20 für 20 Punkte, Stufe 40 für 30. Volles Blut braucht dazu fünf Essenzen ab Bright Dust und bei 40 die Prüfung des
Ahnen: Meditation in der Halle des letzten Bosses eines Dungeons ab Monsterstufe 35 (`Delve.has_ancestor`). Bosse ab Stufe 40
hinterlassen selten Herzblut (`heart_blood_*`), das einem Menschen ab Stufe 40 eine Blutlinie gibt. Zahlen liest man mit
`Character.body_mod(key)`, Gaben mit `Character.gift(key)`. Figuren alter Spielstände behalten Volk, Werte und Wurzeln
(`Character.old_people`). `python tools/balance/bloods.py` vergleicht alle in Kämpfen.

**Vom Schicksal gewürfelt** (`rpg/fate.py`, `rpg/treasures.py`, `gameui/fateroll.py`). Der zweite Weg der Erschaffung, Taste `F1`
oder „Roll by fate“; der gewohnte bleibt der erste. `roll_fate(rng)` legt Volk, Blutlinie, Wurzel, Körpertechnik, Karma, sieben Werte
und vielleicht eine Gabe fest. Frei sind nur der Beruf, der Platz jedes Werts (zwei Attribute anklicken tauscht sie), Name und
Geschlecht. Ein Wert ist 2W6+3 (5 bis 15), die Summe liegt zwischen 62 und 84, im Mittel bei 71; Volk und Blut kommen oben drauf.
Würfeln (`F2`) geht beliebig oft und bei jedem Besuch anders, Links und Rechts blättern in früheren Würfen, bis zu vier lassen sich
behalten (`Hoch`, `Runter`). Ein gewünschter Beruf bleibt gemerkt, bis ein Wurf ihn erlaubt. Etwa jeder zweite Wurf bringt eine Gabe
(`GIFTS`, in Prozent): eine Waffe mit dem Zeichen eines Elements (16), eine Dao-Perle, die den Bonus ihres Elements noch einmal gibt
(10), einen Raumring (10), ein Geistertier, das einen Platz in der Gruppe braucht (10), oder eine Gabe des Bluts (5): Bei Halben ist
es von Geburt an wach, volles Blut wird ohne Essenz und Prüfung rein. Menschen bekommen sie nur in 1 von 100 Würfen, als versiegeltes
Herzblut, das wie jedes andere erst ab Stufe 40 wirkt. Waffen, Perlen und Ringe wachsen mit der Stufe ihres Trägers (`GROWTH`), sind
unverkäuflich und für kein Handwerk zu haben; ihre Schlüssel (`fate_sword_fire_3`) stehen in keiner Beutetabelle.

**Licht und Sicht.** Licht trägt die Gruppe mit sich (`play/light.py`). Eine *Fackel* (`torch`, 1 Gold) brennt 60 Minuten, ein Schritt im
Dungeon kostet eine, eine Suche zehn; dann wird die nächste angezündet. Sie brennt nur im Dungeon und nachts in der Wildnis, nicht am Tag,
in Orten oder beim Rasten. Ein *Glowstone* geht nie aus, ist aber schwächer, eine *Spirit Lantern* (`magic_lantern`) geht nie aus und reicht am
weitesten (`light.REACH`: 4, 3 und 6 Felder). Ein Fünftel bis Viertel der Dungeonebenen ab Monsterstufe 8 dämpft magisches Licht
(`Dungeon.smothers`): Glowstone und Laterne zeigen dort nur zwei Felder und im Kampf ist es wie bei Mondlicht, Fackeln brennen normal.
Eine neue Gruppe hat zwölf Fackeln, alte Spielstände bekommen sie geschenkt. Taste `0` löscht oder entzündet das beste Licht, „Use“ im
Inventar ein bestimmtes. `Party.lit`, `lamp` und `fuel` halten den Stand; mit `lamp = None` (Simulationen) brennt das Licht ohne Ende.
Ohne Licht zählt `Character.sight` (`lineage.BLINDNESS`): bei Mondlicht trifft *day* 10 % schlechter, in völliger Dunkelheit (Dungeon, drei
mondlose Nächte in 28, `GameClock.is_moonless`) *day* und *night* 25 %, *dark* nie. Im Dungeon sieht eine Gruppe ohne Licht und ohne *dark*
nur das nächste Feld. Dafür streifen dort weniger Monster heran (`WANDER_UNLIT`), und sehen alle genug, sind Gegner in 30 % der Kämpfe
überrascht (15 % bei Tieren, Untoten, Drachen). Gegner, die selbst Licht tragen, heben beides auf. `Encounter(dark=, faint=)` nimmt
`GameClock.darkness` (0 hell, 1 Mondlicht, 2 dunkel) und ob das Licht der Gruppe gedämpft ist.

**Dao** (`rpg/dao.py`). Ab Stufe 4 wählt eine Figur eins von acht Elementen mit kleinem Bonus: Die starke Wurzel verdoppelt ihn, unter
der schwachen wächst Übung nur halb so schnell. Das Element bestimmt auch, was die schwere Wunde eines Bosses
hinterlässt. Ab Stufe 8 kommt im Tempel einer von neun Pfaden dazu: Seine Skills öffnen Stufen um ein Fünftel
billiger und wachsen anderthalbmal so schnell. Wechseln kostet 10 Skillpunkte, geht beim Element nicht zum
Gegenpol und beim Pfad nur zu einem verwandten; Shadow (Shadow Arts) und Severing Edge (Vital Strike) sind es nie.

**Legendär und Göttlich** (`rpg/legends.py`, `dungeon/trials.py`). Über Grandmaster hinaus kommen nur Skills des eigenen
Pfads, ab Stufe 20 (30 Punkte) und 30 (40 Punkte), und jede der beiden Stufen gibt eine neue Wirkung. Davor steht eine
Prüfung: Zu jedem Skill gehört je Stufe ein Dungeon der Welt (auf den größten Karten vier), der Aufstiegsbildschirm nennt den nächsten. Für Legendär
meditiert man in der Halle des letzten Bosses, sobald er tot ist. Für Göttlich ruft man dort seinen Geist, drei Stufen
über der Figur und mit einem bis drei Schatten an der Seite, und muss ihn besiegen. Zahl der Schatten und Stärke hängen vom Thema
des Dungeons ab (`SPIRITS`), sodass überall etwa die Hälfte der Gruppen siegt. Legerdemain, Swimming, Climbing, Mythology,
Mapping und Diplomacy enden bei Grandmaster, bis es Regeln für sie gibt.
Passen Element und Pfad zusammen, werden sie mit dem ersten legendären Skill des Pfads zu einem **höheren Dao**, etwa
Metall und Blade zu Sharpness. Jeder Pfad hat drei davon, 27 insgesamt (`HIGHER_DAOS` in `rpg/dao.py`); schon bei der
Wahl des Elements steht dabei, mit welchem Pfad es zu welchem höheren Dao wird.

**Automatischer Aufstieg.** Er öffnet zuerst Stufen und spart auf die nächste. Reine Zauberer lernen
neben Kampfzaubern auch Open Gate, Sense Trap, Detect Secret und Cloud Step. Cloud Step ist wie im Original
ein Zauber der Stufe 5: automatisch um Charakterstufe 18 bis 24, wer viel Luftmagie zaubert und deren Stufen zuerst öffnet, um Stufe 10.

**Herkunft der Zahlen.** Geprüft gegen die Wizardry-VI-FAQ von Stephen S. Lee (stützt sich auf den
Editor Cosmic Forge und eigene Tests) und das Handbuch von Wizardry Gold: Startwerte und Resistenzen der
Völker, Klassenanforderungen, Trefferpunktwürfel, Fehlchance, Erfahrungstabellen, Skillpunkte,
Zauberstufen und Machtstufen, Tragkraft und Überladung, Angriffsarten, Reichweiten, tödlicher Treffer
(Vital Strike 0,2 % je Punkt, Shadow Assassin +5 %). Stufen, Kosten und Bücher der Zauber stammen aus zwei
übereinstimmenden Zauberlisten im Netz. Nirgends veröffentlicht und deshalb eigene Formeln im Stil der
Vorlage: die genaue Rechnung für Treffen, Durchdringen, Schaden und Initiative, dazu Monsterwerte und
Erfahrung je Monster. Bewusst nicht übernommen: die Paraden Block/Dodge/Guard, Resistenzen je Klasse, der
Wechsel der Bischofs-Zauberstufen und die Manaregeneration je Reich (Rasten liegt in `worldgen/play/`).
Die Namen kommen nicht von dort, siehe „Östliche Welt“.

**Bosse und Übung.** Bosse und einzigartige Monster (`MonsterTemplate.deathless`) sterben nicht am tödlichen
Treffer, an Todeszaubern oder am Bannen: Sie erleiden eine schwere Wunde (dreifacher Schaden, bei Zaubern ein
Fünftel der vollen Trefferpunkte) und sind einige Runden geschwächt, mit Vital Strike länger. Skills wachsen nur
durch erfolgreichen Gebrauch gegen Gegner, die höchstens zwei Stufen unter dem Durchschnitt der
Gruppe liegen (`Rules.worthy_levels`; wer unter dem Durchschnitt ist, wird an der eigenen Stufe gemessen); der Schild übt an abgewehrten Schlägen, Schlösser und Fallen zählen je Erfolg doppelt.

## Geistertiere

`rpg/beasts.py`. Ein Geistertier nimmt den Platz eines Gruppenmitglieds ein und kämpft, lernt und fällt wie die anderen. Es gibt zwölf
Arten, eine je Blutlinie (Wolf, Tiger, Fuchs, Schildkröte, Schlange, Affe, Kranich, Goldene Krähe, Peng, Qilin, Phönix, Drache), jede mit
der Gabe ihres Blutes; Fuchs, Kranich, Krähe, Qilin und Phönix finden mit den Stufen auch Zauber in ihrem Blut.

* **Zähmen.** Ein wildes Tier, das höchstens noch die Hälfte seiner Trefferpunkte hat, kann im Kampf gezähmt werden (`Tame`, Taste `T`,
  Chance steht am Knopf). Wunden, Stufe, Ausstrahlung und Karma zählen, gleiches Blut bringt 20 % mehr. Der Versuch kostet den Zug. Drache,
  Phönix und Qilin sind scheuer. Bosse und Beschworene folgen niemandem. Das gezähmte Tier zählt für die Erfahrung als besiegt, lässt aber
  keine Beute. Es kommt mit der Stufe des Wildtiers, höchstens der des Zähmenden. Ein vom Schicksal gewürfelter Held bringt manchmal eines mit.
* **Wachsen.** Stufen, Zauber und Blut kommen von selbst. Mit Stufe 20 ist es ausgewachsen, mit 40 uralt, samt
  neuem Bild. Es trägt keine Ausrüstung, kein Gepäck und kein Gold; was Ausrüstung den anderen bringt, wächst mit (`HIDE`, `AIM`, `MIGHT`).
  Es springt, trifft also auch aus der hinteren Reihe die ersten beiden Gegnergruppen. Für die Fächer der Packs zählen nur Helden.
* **Künste** (Taste `V`, wenn das Tier gewählt ist, auch im Dungeon). Einen Punkt bringt das Tier mit, jede vierte Stufe bringt einen weiteren,
  zusammen 13. Sechs Künste stehen allen offen (stärkere Angriffe, Haut, Trefferpunkte, Schnelligkeit, Wunde des Elements, Widerstand), eine
  siebte den zaubernden Tieren (Mana). Jede hat drei Tiefen; die zweite braucht ein ausgewachsenes, die dritte ein uraltes Tier. Für alle drei
  Tiefen überall reichen die Punkte nicht. Punkte folgen aus der Stufe, ein spät gezähmtes Tier hat also genauso viele (`ARTS`).
* **Kern.** Fünf Essenzen eines höheren Grades aus den Packs der Gruppe heben den Kern auf diesen Grad, so wie bessere Ausrüstung einen Helden
  (`feed`, je Grad 3 % Stärke, 2 % Trefferpunkte, 1 Rüstung). Welche Grade es verträgt, hängt an seiner Stufe; Grade dürfen übersprungen werden.
* **Tierbeutel** (Knopf „Beasts“, Taste `P`, nicht im Dungeon). Bis zu drei Tiere ruhen darin, erholen sich nachts und lernen nichts.
  Hier wird getauscht, umbenannt und freigelassen.
* **Platz schaffen.** In jedem Gasthaus („Companions“) kann ein Held zurückbleiben; er wartet mit allem, was er trägt, in jedem anderen
  Gasthaus wieder. Ein lebender Held muss immer dabei sein.

Gemessen mit `tools/balance/beasts.py`: frisch gezähmt ersetzt ein Tier einen Helden fast, mit Künsten und Kern ganz (Zahlen in `results.md`).

## Gegenstände, Munition und Beute

```python
from worldgen.rpg import ITEM_BY_KEY, items_of, Equip, UseItem, use_item, roll_loot, treasure_chest, random_item

items_of(("potion", "ammo"), max_level=3)            # Katalog filtern: Art, Stufe, magisch, verflucht
it = ITEM_BY_KEY["long_sword_plus1"]                 # it.kind, it.value (Preis je Stück), it.level, it.bonus, it.cursed

robin.give("arrow", 20); robin.take("arrow", 5); robin.count("arrow")   # Munition und Wurfwaffen sind Stapel
robin.load_ammo("peacemaker")                        # welche Pfeile verschossen werden
robin.ammo_status(); robin.sheet()["inventory"]      # Anzeige: Vorrat, Stückzahl, Preis, benutzbar, verflucht

fight.round({robin: Attack(0), brenna: UseItem("mana_potion", sil), miu: Equip("dagger")})
fight.options(robin)                                 # darin "ammo", "use" und "equip" für die Anzeige
result = fight.run(); result.gold; result.loot       # [(Item, Anzahl, Empfänger)], schon verteilt
use_item(sil, "mana_potion")                         # im Lager: Trank, Schriftrolle, Stab
treasure_chest(6, rng); random_item(4, rng, kinds=("potion",))
```

- **Arten** (`Item.kind`): weapon, armor, shield, ammo, accessory, potion, bomb, scroll, wand, instrument,
  trophy, supply, material.
  `value` ist der Preis für ein Stück, `bundle` die übliche Verkaufsmenge (20 Pfeile), `level` sagt, wie tief
  im Spiel der Gegenstand zu Hause ist. Läden und Beute wählen danach.
- **Fernkampf:** Bogen, Armbrust, Schleuder und Muskete brauchen Munition ihrer Familie (`Item.ammo`: arrow,
  bolt, stone, shot). Jeder Schuss verbraucht ein Stück, bessere Munition trifft und verwundet besser oder
  vergiftet. Wurfwaffen (Flying Star, Wurfmesser, Wurfspeere) sind selbst der Stapel. Ohne Munition bleibt nur
  die Faust oder ein Waffenwechsel (`Equip`, kostet die Runde); ohne Befehl greift die Figur selbst zur
  Ersatzwaffe. Missile Shield senkt die Trefferchance von Fernangriffen, Enchanted Blade hilft auch Schützen.
- **Tränke:** Heiltränke in drei Stärken, Manatränke (4 Zauberpunkte je Stärke in jedem Reich), Heilmittel
  gegen Gift, Lähmung, Krankheit und Versteinerung, dazu Bomben und Schriftrollen. Stäbe (`wand`) kann jeder
  benutzen, sie zerfallen mit einer kleinen Chance bei jedem Einsatz.
- **Magisches:** verzauberte Fassungen aller einfachen Waffen und Rüstungen (+1 bis +3), benannte Stücke,
  Ringe und Amulette (zwei Plätze) mit Wirkungen auf Attribute, Resistenzen, Rüstungsklasse und Regeneration.
  Verfluchte Stücke lassen sich nicht ablegen, bis Remove Curse sie zerstört (`Character.remove_curse()`).
- **Trophäen** (`kind` trophy, Tabelle in `data/trophies.py`): Tiere und Monster ohne Geldbeutel hinterlassen mit
  80 % ein Stück zum Verkaufen, etwa Wolfspelz, Giftdrüse, Panzer oder Kern. Wert rund 12 Gold je Stufe, nach Größe
  mehr oder weniger. Jeder Gemischtwarenladen kauft sie für 40 %, der passende Fachladen (`Item.trade`) für 50 %;
  `shop.sell_trophies(party)` verkauft alles auf einmal. Gemessen bringt ein Kampf gegen Tiere und Monster auf
  Stufe 1 etwa 23 Gold: Ein Tag mit vier Kämpfen zahlt den Gemeinschaftsraum (12) und Pfeile und lässt gut
  50 Gold übrig, knapp einen Heiltrank.
- **Beute:** Humanoide, echte Riesen, Untote und Dämonen lassen Gold und mit 15 % plus 2 % je
  Stufe einen Gegenstand nahe ihrer Stufe fallen, selten deutlich Besseres, Drachen einen Hort. Die Zahlen
  stehen oben in `rpg/loot.py`. Der feste Katalog endet bei Stufe 20; darüber ist jeder vierte Fund an Waffen und Rüstung ein
  gemachtes Stück höherer Güte, siehe Handwerk.
- **Rüstung:** Mehr als 50 Punkte (10 minus Rüstungsklasse) zählen nur noch halb (`Rules.armour_full`).
- Noch offen: Gegenstände sind immer erkannt (kein Identify), Fallen und Schlösser an Truhen fehlen. Preise,
  Werte und Beutechancen sind eigene Zahlen im Stil von Wizardry VII.

## Packs, Platz und Raumtaschen

`worldgen/rpg/bags.py`, `worldgen/play/piles.py`. Jede Figur trägt höchstens so viel, wie Platz **und** Gewicht erlauben.

```python
ch.space                     # Space(used=9, slots=18, special=(("ore", 4, 15),), ...)
ch.room_for("iron_ore")      # so viele Stücke passen noch
```

- **Fächer:** Ein Pack hat 12, in kleinen Gruppen mehr (`bags.pack_slots`): zu fünft 14, zu viert 18, zu dritt und kleiner 24. Getragenes braucht keins, wiegt aber. Kleines stapelt sich: 60 Pfeile, 20 Wurfwaffen, 12 Fackeln, 6 Vorräte,
  5 Tränke, Bomben, Schriftrollen oder Material, 2 Trophäen je Fach. Zweihänder, Schilde und Beinkleider brauchen 2, Rumpfrüstung 3.
- **Gewicht:** Über die volle Traglast (9 × Stärke + 4,5 × Vitalität) nimmt niemand etwas auf.
- **Raumtaschen** geben Fächer, und ihr Inhalt wiegt nichts. Jede Figur nutzt bis zu drei. Taschen für Kräuter, Erz und Edelsteine oder
  Monsterteile (auch Häute und Essenzen) kosten dasselbe und fassen das 2,5-Fache, aber nur ihre Sorte. Eingeräumt wird von selbst.

| Größe | Fächer | Spezialtasche | Preis in Gold | zu kaufen ab |
| --- | ---: | ---: | ---: | --- |
| klein | 6 | 15 | 1.200 | Dorf |
| mittel | 10 | 25 | 10.000 | Stadt |
| groß | 16 | 40 | 42.000 | Großstadt |
| gewaltig | 24 | 60 | 120.000 | Großstadt |

- **Was nicht passt,** bleibt liegen (`Game.piles`), ebenso Abgelegtes: auf derselben Dungeon-Ebene oder Weltkachel, einen Tag lang.
  „Pick up“ (`,`) nimmt das Wertvollste zuerst.
- Funde gehen an die Figur, die sie brauchen kann und Platz hat, Material zuerst in eine passende Spezialtasche.
- Gemessen (Sechsergruppe, alles aufheben): Ohne Taschen bleiben aus drei Dungeon-Ebenen etwa 40 % des Werts liegen, mit drei kleinen
  Taschen je Figur nichts. Aus sechs Ebenen bleiben 76 %, mit kleinen 31 %, mit mittleren 1 %.

## Handwerk: Sammeln, Schmieden, Leder, Alchemie, Verzaubern

```python
from worldgen.play import gather
from worldgen.rpg import crafts

gather.seams(world, x, y, gather.reach(party), around=2)     # was die Suche im Boden findet: Mineral, Tiefe, Richtung
take = gather.mine(party, world, x, y, mined, clock)         # Take: .text, .minutes, .items, .used
gather.found_in(world, tx, ty)                               # [(Material, Anteil, nötiger Skill)] einer Weltkachel

r = crafts.recipe("smithing:long_sword:3")                   # Handwerk, Grundstück, Güte
crafts.outlook(party, brenna, r, forge=True)                 # Chance, Zutaten, "obstacle" (was noch fehlt)
work = crafts.craft(party, brenna, r, rng, forge=True)       # Work: .ok, .item, .text, .minutes
crafts.craft(party, sil, crafts.recipe("enchanting:plus:2"), rng, target=crafts.find_target(party, "long_sword"))
```

Sechs neue Skills (Gruppe „Craft“) stehen allen Klassen offen. Sie wachsen durch Benutzen und durch Skillpunkte, ihre Stufen
kosten den halben Preis, und von selbst verteilt das Spiel keine Punkte auf sie. Volk und Klasse bringen etwas mit, ein Zwerg
etwa Bergbau und Schmieden (`CRAFT_TALENTS`).

- **Bergbau** (`Dig`, `B`): Gegraben wird im echten Boden. Was in den Voxeln unter der Gruppe liegt, kommt heraus. Jedes Mineral
  gibt ein Feld von 6 × 6 Schritten einmal her. Jeder kommt 8 Ebenen tief, je Skillpunkt eine halbe Ebene tiefer. `Search`
  meldet Erz und Kräuter in der Nähe.
- **Kräuterkunde** (`Gather`, `G`): Heilkräuter, Manawurzeln und Fasern um die Gruppe, in gefährlichem Land auch seltenere.
  Bäume geben Holz. Essbares wird weiter zu Vorräten.
- **Dungeons:** Auf jeder Ebene liegen eine bis drei Fundstellen (Ader, Kristalle, Pilze) mit Material der Ebenenstufe. Nach
  sieben Tagen sind sie nachgewachsen.
- **Beute:** Tiere hinterlassen Häute, magische Wesen und Bosse Essenzen, Truhen etwas von allem.
- **Güte:** Material und Ausrüstung gibt es in sechs Güten (`data/reagents.py`), ab Stufe 1, 16, 24, 32, 40 und 48: einfach,
  Silberstahl, Sterneneisen, Runenstahl, Adamant, Ätherstahl, entsprechend für Leder, Stoff und Holz. Läden verkaufen Material
  bis zur zweiten Güte.
- **Schmieden** (Metall, braucht eine Siedlung in Reichweite), **Lederverarbeitung** (Leder, Stoff, Bögen, Stäbe, Pfeile),
  **Alchemie** (im Code `brewing`: Tränke, Bomben, sechs Stück einer Güte zu einem der nächsten). Was gut gelingt, wird Fine,
  Superior oder Masterwork.
- **Verzaubern:** +1 bis +5 und eine von 15 Runen in drei Rängen auf vorhandene Stücke, auch auf getragene und gefundene.
  Von gleichen Runen zählt nur die stärkste, die eine Figur trägt.
  `Take apart` zerlegt magische Funde zu Essenz und einfache Stücke zu Material.
- **Schwierigkeit:** 4 + 1,6 × Stufe. Bei gleichem Skill gelingen 70 %, je Punkt zwei Prozent mehr. Ein Fehlschlag kostet die
  halben Zutaten, nie das Stück. Niemand arbeitet an Dingen, die mehr als vier Stufen über der eigenen liegen.
- **Verkauf:** Für Selbstgemachtes zahlen Läden nur nach dem Wert der Zutaten, für verzauberte Funde den alten Wert plus Zutaten.
  Fertigen für den Verkauf lohnt also nicht. Die Gruppe merkt sich dafür ihre eigenen Stücke (`Party.made`); hat sie dasselbe
  Stück auch gefunden, geht das eigene zuerst weg.
- **Handwerker mieten:** In Siedlungen arbeiten andere mit dem Material der Gruppe für 5 × Stufe² Gold (Verzaubern doppelt),
  sicher, aber ohne bessere Qualität. Im Dorf bis etwa Stufe 10, in der Stadt bis 28, in der Großstadt alles.

Gemachte Stücke haben einen zusammengesetzten Schlüssel wie `long_sword~g3~q2~e4~rmight2`; `ITEM_BY_KEY` baut sie daraus,
Spielstände speichern nur den Schlüssel (`rpg/forge.py`). `gameui/workshop.py` enthält die Werkstatt ohne Bild,
`gameui/craftview.py` das Bild dazu.

Gemessen mit zwei Gruppen, die von Stufe 1 bis 50 gespielt wurden, je 40 Kämpfe auf Stufe 50 gegen den Boss der passenden
Ebene und den vier Ebenen tiefer: mit der Ausrüstung von früher 45 bis 50 % und 35 bis 40 % Siege, nur mit neuen Funden 88 bis
92 % und 70 bis 75 %, mit Handwerk 90 bis 98 % und 80 bis 82 %. Bosse werden deshalb in der Tiefe nicht mehr abgeschwächt.

## Godot-Version

Unter `godot/` entsteht das Spiel neu in Godot, für iPad, Web und Desktop. Fünf Schritte sind spielbar: dieselben Welten mit
ihrer Geschichte, ihren Städten und Ruinen, ihren Gefahrenzonen und lebenden Kreaturen, und eine Gruppe von bis zu sechs
Helden, fertig oder selbst erschaffen, die kämpft, Beute macht, aufsteigt und im Freien lagert, in Tusche gezeichnet und mit Tastatur oder Finger zu begehen, im Browser unter https://mamitsch.github.io/Worldgen/. Was schon übertragen ist
und wie man es baut, steht in [godot/README.md](godot/README.md).
