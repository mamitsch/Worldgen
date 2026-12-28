extends SceneTree
## The moons of many worlds: godot --headless --path godot -s tests/heavens.gd

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _initialize() -> void:
	var many := {}
	var airs := {}
	var faults := {"silver": 0, "largest": 0, "cycle": 0, "meet": 0, "same": 0}
	for s in range(400):
		var h := Heavens.new(s)
		many[h.moons.size()] = many.get(h.moons.size(), 0) + 1
		airs[h.air] = airs.get(h.air, 0) + 1
		faults.silver += int(h.moons[0].name != "Silver Moon" or h.moons[0].cycle != 28)
		faults.same += int(h.about() != Heavens.new(s).about())
		var last := 0.0
		for m in h.moons:
			var near := INF
			var far := 0.0
			for d in range(0, int(m.cycle) + 2):
				var l := h.moon(m, d * Heavens.DAY, 40)
				near = minf(near, l.far)
				far = maxf(far, l.far)
				faults.largest += int(m != h.moons[0] and l.size >= h.moon(h.moons[0], d * Heavens.DAY, 40).size)
			faults.meet += int(near <= last)
			last = far
			faults.cycle += int(m.cycle < 28 or m.cycle > 84)
	print("      moons: %s, airs: %s" % [many, airs])
	check("one to three moons", many.keys().size() == 3)
	check("the silver moon is always there and takes a month, all take 28 to 84 days, it looks the largest, no orbits meet, a seed gives the same sky: %s" % faults, faults.values().max() == 0)

	var h := Heavens.new(7)
	var sun := func(hour: float, lat: float) -> Array:
		var l := h.sun(hour * 60, lat)
		return [roundi(l.towards), roundi(l.height)]
	check("the sun rises in the east, stands in the south at 13 and sets in the west", sun.call(6, 45) == [90, 0] and sun.call(13, 45) == [180, 45] and sun.call(20, 45) == [270, 0])
	check("south of the equator it stands in the north", sun.call(13, -45)[0] % 360 == 0)
	check("over the equator it stands above", sun.call(13, 0)[1] == 90)
	var silver := h.moons[0]
	var dark := 0
	for day in range(1, 57):                                 # the rules of the night and the moon in the sky agree
		var l := h.moon(silver, day * Heavens.DAY, 45)
		var moonless := (day * 1440 - 720) / 1440 % 28 in [13, 14, 15]
		dark += int(moonless != (l.lit() < 0.026))
	check("nights without a moon are those in which the silver one is new: %d differ" % dark, dark == 0)
	var full := h.moon(silver, 29 * Heavens.DAY, 45)
	check("full, it stands high at midnight, across from the sun: %d, %d" % [full.towards, full.height], full.lit() > 0.97 and full.height > 20)
	var l := h.moon(silver, (15 + 7) * Heavens.DAY + 20 * 60, 45)
	check("half and waxing it stands in the south at sunset, lit from the west: %d, %s" % [l.towards, l.sunward], absf(l.towards - 180) < 35 and l.sunward.x > 0.5)
	l = h.moon(silver, (15 + 7) * Heavens.DAY + 20 * 60, -45)
	check("south of the equator it stands in the north, lit from the west, which is on the left", absf(wrapf(l.towards, -180, 180)) < 35 and l.sunward.x < -0.5)
	for d in range(0, 30, 4):
		print("      day %d, 23:00: %s" % [d, h.words(d * 1440 + 23 * 60, 45)])
	for s in range(6):
		print("      world %d: %s" % [s, Heavens.new(s).about()])
	print("all well" if bad == 0 else "%d faults" % bad)
	quit(1 if bad else 0)
