class_name DungeonBook
extends RefCounted
## All dungeons of one journey: where their stairs are, how dangerous they are, what the party did in them. See ``worldgen/dungeon/book.py``.

const NEAR := 220                       # columns within which the party hears of a stair

var dungeons: Dungeons
var home: Records.Site = null           # the place where the journey began: its catacombs are the easiest
var _kept := {}                         # site -> [surface level, Delve]
var _saved := {}                        # site -> the same as it was saved, until somebody asks


func _init(world: World, ground: Callable, start: Vector2i) -> void:
	dungeons = Dungeons.new(world, ground)
	var site := world.layout.site_in(start.y * world.w + start.x)
	home = site if site and site.stands() and site.rank in Dungeons.CATACOMBS else null


## The place whose stair lies here, or null.
func at(column: Vector2i, below: int, reach: int = 1) -> Records.Site:
	return dungeons.at(column, below, reach)


func stair(site: Records.Site) -> Vector3i:
	return dungeons.entrance_of(site)


func surface_level(site: Records.Site) -> int:
	return 1 if site == home else dungeons.zone_level(site)


func delve(site: Records.Site, party: Party) -> Delve:
	if not _kept.has(site.id):
		var old: Dictionary = _saved.get(site.id, {})
		var level := int(old.get("level", surface_level(site)))
		var d := Delve.new(dungeons.build(site, level), party)
		if old:
			d.load_from(old)
		_kept[site.id] = d
	_kept[site.id].party = party
	return _kept[site.id]


## Floor of the last boss the party has slain in a place, without building anything.
func beaten(id: int) -> int:
	return _kept[id].beaten if _kept.has(id) else int(_saved.get(id, {}).get("beaten", 0))


## The dungeon of a place if the party has been there, else null.
func visited(site: Records.Site, party: Party) -> Delve:
	return delve(site, party) if _kept.has(site.id) or _saved.has(site.id) else null


## What stands at the stair: the words, and whether the party is ready for it.
func sign_of(site: Records.Site, party: Party) -> Dictionary:
	var d := delve(site, party)
	var deep := d.dungeon.depth()
	var next := mini(d.beaten + 1, deep)
	var theme: Dictionary = {}
	for t: Dictionary in Dungeon.table().themes:
		if t.key == d.dungeon.theme:
			theme = t
	var text := "%s, %s: " % [d.dungeon.name, theme.name]
	if d.beaten == deep:
		text += "all %d floors are beaten. A portal leads to the last hall." % deep
	elif d.beaten:
		text += "a portal leads to floor %d of %d, recommended from level %s." % [next, deep, d.dungeon.recommended_text(next)]
	else:
		text += "%d floors, recommended from level %s. %s" % [deep, d.dungeon.recommended_text(1), theme.omen]
	return {"name": d.dungeon.name, "text": text, "ready": d.beaten == deep or party.level() >= d.dungeon.recommended(next)}


func to_dict() -> Dictionary:
	var out := {}
	for id: int in _saved:
		out[id] = _saved[id]
	for id: int in _kept:
		if _kept[id].steps or _kept[id].beaten or _kept[id].minutes:         # one that was only read about is as it was
			out[id] = _kept[id].to_dict()
	return out


func load_from(d: Dictionary) -> void:
	for id: String in d:
		_saved[int(id)] = d[id]
