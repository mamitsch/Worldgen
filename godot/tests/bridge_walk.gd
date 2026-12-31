extends "res://tests/walk.gd"
var told := ""
## Walks over a bridge, and lets a tap lead across a river: godot --path godot -s tests/bridge_walk.gd -- OUTPUT_DIRECTORY


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	var w: World = game.world
	game._pace = "fast"
	LandView.step_time = 0.02
	land.clear = 200.0
	var all := w.bridges.all()
	check("the world has bridges", all.size() > 0)
	for i in range(all.size()):
		var b: Bridges.Bridge = all[i]
		await _stand(b.middle())
		check("one stands on %s: %s" % [b.called(), game._tell_ground(land.party, true)[0]], game._open(land.party) and game._deed(land.party + Vector2i(1, 1)) != "fish")
		game._chart()
		await picture("bridge-%d" % i)
	var b: Bridges.Bridge = all[0]
	await _stand(b.path[0].round())
	game._walk_to(Vector2i(b.far))
	check("from %s the tap leads over the bridge" % b.site.name, await _comes(Vector2i(b.far)))

	# --- away from the bridge, straight across the river ---
	var best := []
	for s: PackedFloat64Array in w.segments[b.site.y * w.w + b.site.x]:
		for k in range(1, 100):
			var ends := Brooks.banks(w, s, k / 100.0)
			var far := ends[0].distance_to(b.middle())
			if game.world.layout.site_in(int(ends[0].y) / 768 * w.w + int(ends[0].x) / 768) == b.site and far > 95 and far < 260 and (best.is_empty() or far < best[0]):
				best = [far, Vector2i(ends[0].round()), Vector2i(ends[1].round())]
	check("a place beside the river to try it", not best.is_empty())
	await _stand(best[1])
	game._walk_to(best[2])
	check("the tap leads to the other bank", await _comes(best[2]))
	check("the party was told: %s" % told, "river lies between" in told)
	var way := Vector2i((Vector2(best[1] - best[2])).normalized().round())
	for _k in range(12):
		if not game._step(way):
			break
	check("the deep water names the crossing: %s" % game._log[-1], " nearest " in game._log[-1])

	# --- a beast may use it ---
	var g := land.column(b.middle())
	check("beasts can stand on it", g[0].over[g[1]] == 1)
	game._atlas.visit(Vector2i(b.site.x, b.site.y), 4)
	game._toggle_map()
	await picture("map")
	for _k in range(5):
		game.map.change_zoom(1)
	await picture("map-near")
	game._toggle_map()
	await _stand(Vector2i(b.path[b.path.size() - 6].round()))
	land.clear = 60.0
	game._atlas.see(land.party, 60)
	land.change_zoom(-1)
	await picture("path")
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)


func _stand(at: Vector2i) -> void:
	game.land.party = at
	await process_frame
	while not game.land.ready_here():
		await process_frame


## Whether the party gets there on its own. Whoever meets it on the way is put aside.
func _comes(to: Vector2i) -> bool:
	told = ""
	for k in range(4000):
		for t: String in game._log:                          # only the last three are kept
			if "river lies between" in t:
				told = t
		if game.land.party == to:
			return true
		if game._goal == null:
			print("      it stopped at %s, %s: %s" % [game.land.party, to, game._log[-1]])
			return false
		game._grace = 50
		game._life.party_there = false
		await process_frame
	return false
