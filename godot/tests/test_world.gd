extends SceneTree
## The land of the test world: is everything there, apart from each other and where the kept list says? godot --headless --path godot -s tests/test_world.gd [-- write]
## With "write" it writes the list, ``data/sights.json``; needed after any change to the generator that moves something in this world.

const KEPT := "res://data/sights.json"
var _bad := 0


func check(what: String, ok: bool) -> void:
	print("%s  %s" % ["ok  " if ok else "BAD ", what])
	_bad += int(not ok)


func _init() -> void:
	var from := Time.get_ticks_msec()
	var w := TestWorld.make()
	for stage: Array in w.stages():
		stage[1].call(w)
	var t := w.trial
	print("made in %d ms" % (Time.get_ticks_msec() - from))
	var races := {}
	for s in t.places:
		if s.lives():
			races[s.race] = true
		check("%s has its ground for itself" % s.name, t.places.all(func(o: Records.Site) -> bool: return o == s or not TestWorld.ground_box(o).intersects(TestWorld.ground_box(s)))
			and w.layout.place_at(TestWorld.ground_box(s).get_center()) == s)
	check("ten peoples: %s" % ", ".join(races.keys()), races.size() == TestWorld.PLACES.size() + 1)
	var deep := Dungeons.new(w, func(c: Vector2i) -> Ground: return t._ground(c))
	var themes := {}
	for id: int in t.dungeons:
		themes[deep.theme(w.sites[id])] = true
		check("%s has a dungeon of three floors" % w.sites[id].name, Dungeons.has(w.sites[id]) and deep.build(w.sites[id], t.dungeons[id][1]).depth() == TestWorld.FLOORS)
	check("all themes: %s" % ", ".join(themes.keys()), themes.size() == Dungeon.table().themes.size())
	check("it begins in the town", w.starts == [Vector2i(t.home.x, t.home.y)])
	t.look_around()
	var now := JSON.stringify(t.to_dict(), "\t")
	if "write" in OS.get_cmdline_user_args():
		var f := FileAccess.open(KEPT, FileAccess.WRITE)
		f.store_string(now + "\n")
		f.close()
	for name: String in ["A ford and the river", "A creek", "A pond", "A lake", "The sea", "The foot of a cliff", "The summit of a steep mountain", "A natural cave", "Ore in the ground", "Herbs", "The heart of danger"]:
		check("to see: " + name, t.sights.any(func(s: TestWorld.Sight) -> bool: return s.name == name))
	check("a bridge", t.sights.any(func(s: TestWorld.Sight) -> bool: return s.about.begins_with("Over the river")))
	check("all dungeons can be gone to", t.sights.filter(func(s: TestWorld.Sight) -> bool: return s.group == "Dungeons").size() == TestWorld.DUNGEONS.size())
	check("the kept list is right", FileAccess.get_file_as_string(KEPT).strip_edges() == now)
	var plain := World.new(TestWorld.SEED, TestWorld.SIDE)
	check("all other worlds have none of it", plain.trial == null and plain.stages() == World.STAGES)
	print("%d wrong" % _bad)
	quit(_bad)
