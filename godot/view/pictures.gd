class_name Pictures
extends RefCounted
## The pictures of the ink painter, see ``tools/build_godot.py``. ``Sheet`` has the atlas as it is shown.

const ATLAS := preload("res://art/ink.png")
const GRAIN := preload("res://art/grain.png")
const FAMILIARS := {"salamander": ["fire_elemental", Color.WHITE], "undine": ["frost_elemental", Color.WHITE], "sylph": ["pixie", Color.WHITE], "earth_sprite": ["golem", Color.WHITE],
	"dream_cat": ["lynx", Color8(190, 160, 220)], "star_spark": ["will_o_wisp", Color8(255, 240, 200)]}      # borrowed from creatures
const CREATURE := "creature:"            # "creature:carp" or "creature:carp|frost" is the picture of a creature, for pages that show one
const PAPER := preload("res://art/paper.jpg")

static var _sheets := {}                # people -> their fixed pictures


## Where a picture lies in the atlas, from 0 to 1. A little of the rim is left out, for the neighbours not to shine in.
static func part(name: String) -> Rect2:
	var t: Dictionary = Tables.of("ink")
	var i := int(t.places[name])
	var across := int(t.columns)
	var size := ATLAS.get_size() / float(t.cell)
	return Rect2(Vector2(i % across, i / across) / size, Vector2.ONE / size).grow_individual(-0.02 / size.x, -0.02 / size.y, -0.02 / size.x, -0.02 / size.y)


static func brush() -> ShaderMaterial:
	var m := ShaderMaterial.new()
	m.shader = preload("res://view/ink.gdshader")
	m.set_shader_parameter("grain", GRAIN)
	return m


## [species, element] of such a picture.
static func _creature(look: String) -> Array:
	var what := look.trim_prefix(CREATURE)
	return [what.get_slice("|", 0), what.get_slice("|", 1) if "|" in what else ""]


## Where the strokes of a hero are, see ``Hero.look`` and ``Studio.picture``.
static func strokes(look: String) -> String:
	var who := look.split("/")
	if who[0].begins_with(CREATURE):
		return BeastView.strokes(_creature(look)[0])
	if who[0].begins_with("familiar:"):
		return BeastView.strokes(FAMILIARS[who[0].get_slice(":", 1)][0])
	if who[0].begins_with("beast:"):
		return BeastView.strokes(Rules.entry("beasts", who[0].get_slice(":", 1)).looks[int(who[1])][0])
	return "hero_%s/%s/%s" % [who[0].replace(":", "_"), who[1], who[2]]


## The fixed picture of a hero where the device does not paint, or null. See ``Hero.look``. Every people has a sheet of its own, read when it is first needed.
static func hero(look: String) -> AtlasTexture:
	if Studio.paints() or not Studio.fixed():
		return null
	var who := look.split("/")
	var t := AtlasTexture.new()
	if who[0].begins_with(CREATURE):
		t.atlas = BeastView.atlas()
		t.region = BeastView.place(_creature(look)[0])
		return t
	if who[0].begins_with("familiar:"):
		t.atlas = BeastView.atlas()
		t.region = BeastView.place(FAMILIARS[who[0].get_slice(":", 1)][0])
		return t
	if who[0].begins_with("beast:"):
		t.atlas = BeastView.atlas()
		t.region = BeastView.place(Rules.entry("beasts", who[0].get_slice(":", 1)).looks[int(who[1])][0])
		return t
	t.atlas = _sheets.get(who[0])
	if t.atlas == null:
		t.atlas = load("res://art/heroes/%s.png" % who[0].replace(":", "_"))
		_sheets[who[0]] = t.atlas
	var cell := t.atlas.get_height() / 2.0
	var trade := 0
	for c: Dictionary in Rules.table("classes"):
		if c.key == who[1]:
			break
		trade += 1
	t.region = Rect2(trade * cell, cell * int(who[2] == "male"), cell, cell).grow(-1)
	return t


## [species, element] of a beast steeped in one, else [].
static func steeped(look: String) -> Array:
	if look.begins_with(CREATURE):
		return _creature(look) if _creature(look)[1] else []
	var pair: Array = Rules.entry("beasts", look.get_slice("/", 0).get_slice(":", 1)).looks[int(look.get_slice("/", 1))] if look.begins_with("beast:") else []
	return pair if pair and pair[1] else []


## The colour that lies over such a picture: of a beast steeped in an element.
static func tint(look: String) -> Color:
	if look.begins_with(CREATURE):
		return BeastView.tint(_creature(look)[1])
	if look.begins_with("familiar:"):
		return FAMILIARS[look.get_slice(":", 1)][1]
	return BeastView.tint(Rules.entry("beasts", look.get_slice("/", 0).get_slice(":", 1)).looks[int(look.get_slice("/", 1))][1]) if look.begins_with("beast:") else Color.WHITE
