extends SceneTree
## Checks where peoples live and that every inn, shop and temple has a house one can walk to, in worlds of the newest edition and in
## those of saved journeys: godot --headless --path godot -s tests/places.gd -- [SEED ...]

var bad := 0


func _init() -> void:
	quit(1)
	Tables.warm()
	var seeds := OS.get_cmdline_user_args()
	for text: String in seeds if seeds else PackedStringArray(["1", "2", "3"]):
		for edition: int in [1, 2]:
			_world(int(text), edition)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)


func _wrong(text: String) -> void:
	bad += 1
	print("  WRONG ", text)


func _world(seed_: int, edition: int) -> void:
	var w := World.new(seed_, 65, edition)
	w.generate()
	var lands := {}
	var count := {"houses": 0, "halls": 0, "sites": 0, "ruins": 0}
	for s in w.sites:
		if not s.lives():
			if s.kind != "lair" and Halls.has(w, s):
				count.ruins += 1
				_reach(w, s, w.layout.of(s))
			continue
		count.sites += 1
		var land: String = Biomes.CATEGORY[w.f.biome[s.y * w.w + s.x]]
		if s.kind in ["capital", "town", "city", "fortress", "temple", "village"]:
			var of: Dictionary = lands.get_or_add(s.race, {})
			of[land] = of.get(land, 0) + 1
			if edition == 2 and History.HOMES.has(s.race) and land not in History.HOMES[s.race]:
				print("    %s of %s lies in %s" % [s.kind, s.race, land])
		var built := w.layout.of(s)
		var deep := Halls.has(w, s)
		var wanted: Array = Layout.ROLES.get(s.rank, []) + (["shop_quarter"] if s.quarter else [])
		for role: String in wanted:
			var doors := built.filter(func(st: Layout.Structure) -> bool: return st.role == role)
			if doors.is_empty():
				_wrong("%s (%s, %s %s) has no %s" % [s.name, s.race, s.style, s.rank, role])
			for st: Layout.Structure in doors:
				if st.kind != Layout.BUILDING or st.level != (-1 if deep else 0):
					_wrong("%s of %s (%s) is no house: level %d" % [role, s.name, s.style, st.level])
				count.houses += 1
		if deep:
			count.halls += 1
			_reach(w, s, built)
	print("seed %d, edition %d: %s, %s" % [seed_, edition, count, lands])


## Every house of a city below must be reached from the stair.
func _reach(w: World, s: Records.Site, built: Array) -> void:
	var h := w.layout.halls_of(s)
	var start := Halls.gate_of(s)
	var seen := {start: true}
	var line := [start]
	while line:
		var at: Vector2i = line.pop_back()
		for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			if not seen.has(at + d) and h.cell(at + d) in [Halls.FLOOR, Halls.PAVED]:
				seen[at + d] = true
				line.append(at + d)
	for st: Layout.Structure in built:
		if st.level == -1 and st.kind != Layout.YARD and not seen.has(st.box.get_center()):
			_wrong("%s of %s cannot be reached" % [st.role + " " + st.label, s.name])
