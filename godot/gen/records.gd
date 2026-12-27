class_name Records
extends RefCounted
## What history leaves behind, see ``worldgen/model.py`` and ``history/records.py``. All of it is plain data; things refer to
## each other by their place in the lists of the world. Two stand-ins take the part of Python's ``None``.

const NOBODY := -1                      # no such person, place or realm
const NEVER := 1 << 40                  # a year that has not come: still alive, still standing


class Site:
	var id: int
	var name: String
	var kind: String                    # capital, city, town, village, fortress, temple, farm, mine, ruin, precursor_vault
	var x: int
	var y: int
	var civ := NOBODY
	var founded: int
	var ruined := NEVER
	var population := 0
	var notes := ""
	var meaning := ""
	var race := ""                      # the people that built it
	var style := ""                     # how they build, see ``SitePlan``
	var original_kind := ""             # what a ruin used to be
	var ruin_cause := ""
	var peak_population := 0
	var defenses := 0                   # 0 open to 3 fortress
	var resources: Array = []
	var religion := NOBODY
	var owners: Array = []              # [year, realm] each time it changed hands
	var rank := ""                      # size of a living place: city, town, village, hamlet
	var subtype := ""                   # "grain farm", "iron mine", "fishing village" ...
	var parent := NOBODY                # the town a village, farm or mine belongs to
	var residents := {}                 # people -> how many
	var mixed := false
	var quarter := ""                   # how the town looks at its half peoples: low, fair, or "" without a quarter
	var rx := -1                        # chunk of the north-west corner of its ground ...
	var ry := -1
	var extent := 1                     # ... and its side in chunks

	func stands() -> bool:
		return ruined == NEVER

	func lives() -> bool:
		return ruined == NEVER and civ != NOBODY


class Realm:
	var id: int
	var name: String
	var race: String
	var founded: int
	var capital := NOBODY
	var sites: Array[int] = []
	var population := 0
	var fallen := NEVER
	var meaning := ""
	var origin := "native"
	var language := ""
	var government := ""
	var ruler_title := ""
	var ruler := NOBODY
	var dynasty := NOBODY
	var rulers: Array[int] = []
	var religion := NOBODY
	var domains: Array = []
	var techs: Array = []
	var chances := {}                   # yearly odds of events
	var relations := {}                 # realm -> standing, below 0 is hostile
	var wealth := 0
	var peak_population := 0
	var fall_cause := ""


class Figure:
	var id: int
	var name: String
	var meaning: String
	var race: String
	var civ: int
	var born: int
	var role: String
	var site := NOBODY
	var dynasty := NOBODY
	var parents: Array[int] = []
	var children: Array[int] = []
	var spouse := NOBODY
	var traits: Array = []
	var titles: Array[String] = []
	var skill := 0.5
	var renown := 0
	var died := NEVER
	var death_cause := ""
	var buried_at := NOBODY
	var events: Array[int] = []


class Dynasty:
	var id: int
	var name: String
	var meaning: String
	var civ: int
	var founder: int
	var founded: int
	var rulers: Array[int] = []
	var members: Array[int] = []
	var ended := NEVER
	var end_cause := ""


class Deity:
	var id: int
	var name: String
	var epithet: String
	var spheres: Array
	var kind := "god"


class Religion:
	var id: int
	var name: String
	var deities: Array
	var founded: int
	var origin_civ: int
	var origin_site := NOBODY
	var founder := NOBODY
	var parent := NOBODY
	var tenets: Array = []
	var holy_site := NOBODY
	var sites := 0


class Artifact:
	var id: int
	var name: String
	var meaning: String
	var kind: String
	var material: String
	var made: int
	var maker := NOBODY
	var civ := NOBODY
	var site_made := NOBODY
	var powers: Array = []
	var depicts := NOBODY
	var holder := NOBODY
	var site := NOBODY
	var lost := false
	var history: Array = []             # [year, what happened]


class Book:
	var id: int
	var title: String
	var native_title: String
	var form: String
	var subject_kind: String
	var subject: Variant
	var author: int
	var year: int
	var civ: int
	var language: String
	var site_written: int
	var copies: Array[int] = []
	var lost := false
	var destroyed := false


class Route:
	var id: int
	var a: int
	var b: int
	var opened: int
	var goods_ab: Array
	var goods_ba: Array
	var mode: String
	var path: PackedInt32Array          # tiles from a to b
	var cost: float
	var closed := NEVER
	var close_cause := ""


class War:
	var id: int
	var name: String
	var attacker: int
	var defender: int
	var start: int
	var cause: String
	var end := NEVER
	var outcome := ""
	var battles: Array[int] = []
	var wins := {}                      # while it lasts: realm -> battles won, the planned length and the lead that ends it
	var length := 0
	var margin := 3

	func between(a: int, b: int) -> bool:
		return (attacker == a and defender == b) or (attacker == b and defender == a)


class Event:
	var id: int
	var year: int
	var kind: String
	var text: String
	var civ := NOBODY
	var site := NOBODY
	var figures: Array = []
	var other := NOBODY
	var war := NOBODY
	var artifact := NOBODY
	var cause := ""


# ---------------------------------------------------- picking as Python does ----
## The items in the order of ``key(item)``; equal ones keep their order, which Godot's own sort does not promise.
static func ordered(items: Array, key: Callable) -> Array:
	var rows := []
	for i in range(items.size()):
		rows.append([key.call(items[i]), i])
	rows.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0] or (a[0] == b[0] and a[1] < b[1]))
	return rows.map(func(r: Array) -> Variant: return items[r[1]])


## The first of the items with the largest key.
static func largest(items: Array, key: Callable) -> Variant:
	var best: Variant = null
	var most: Variant = null
	for item: Variant in items:
		var k: Variant = key.call(item)
		if best == null or most < k:
			best = item
			most = k
	return best


static func smallest(items: Array, key: Callable) -> Variant:
	var best: Variant = null
	var least: Variant = null
	for item: Variant in items:
		var k: Variant = key.call(item)
		if best == null or k < least:
			best = item
			least = k
	return best


static func unique(items: Array) -> Array:
	var seen := {}
	for item: Variant in items:
		seen[item] = true
	return seen.keys()
