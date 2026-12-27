class_name Pictures
extends RefCounted
## The atlas of the ink painter, see ``tools/build_godot.py``.

const ATLAS := preload("res://art/ink.png")
const GRAIN := preload("res://art/grain.png")
const PAPER := preload("res://art/paper.jpg")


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


## The picture of a hero, see ``Hero.look``. Every people has a sheet of its own, read when it is first needed.
static func hero(look: String) -> AtlasTexture:
	var who := look.split("/")
	var t := AtlasTexture.new()
	t.atlas = load("res://art/heroes/%s.png" % who[0].replace(":", "_"))
	var cell := t.atlas.get_height() / 2.0
	var trade := 0
	for c: Dictionary in Rules.table("classes"):
		if c.key == who[1]:
			break
		trade += 1
	t.region = Rect2(trade * cell, cell * int(who[2] == "male"), cell, cell).grow(-1)
	return t
