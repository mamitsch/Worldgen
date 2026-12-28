extends "res://tests/walk.gd"
## A dense forest in view: how long its first look and every step of the zoom hold the game up, and how it looks:
## godot --path godot -s tests/forest.gd -- OUTPUT_DIRECTORY [fixed: with the fixed pictures] [new: as at the first start]

const LONG := 34.0                      # milliseconds a frame may take without being told of


func _watch(what: String, seconds: float) -> void:
	var land: LandView = game.land
	var frames := []
	var began := Time.get_ticks_usec()
	var last := began
	while last - began < seconds * 1e6:
		await process_frame
		var now := Time.get_ticks_usec()
		frames.append((now - last) / 1000.0)
		last = now
	frames.sort()
	print("%-22s %4d frames, half of them within %5.1f ms, the longest %s; sheet of %d, hung in %.0f ms" % [what, frames.size(), frames[frames.size() / 2], frames.slice(-3).map(func(f: float) -> String: return "%.0f" % f), Sheet.cell, Sheet.took])
	print("      %d plants in view, %s" % [_plants(land), "whole" if land.ready_here() else "not whole yet"])


func _plants(land: LandView) -> int:
	var half: Vector2 = root.get_visible_rect().size / 2 / land.zoom
	var many := 0
	for y in range(land.party.y - int(half.y), land.party.y + int(half.y) + 1):
		for x in range(land.party.x - int(half.x), land.party.x + int(half.x) + 1):
			var g: Ground = land._grounds.get(LandView.chunk_of(Vector2i(x, y)))
			many += int(g != null and g.plants.has(Vector2i(posmod(x, LandView.S), posmod(y, LandView.S))))
	return many


func _play() -> void:
	if "new" in OS.get_cmdline_user_args():
		for f in DirAccess.get_files_at(Studio.HOME):
			DirAccess.remove_absolute(Studio.HOME.path_join(f))
	var began := Time.get_ticks_msec()
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	print("the first page after %d ms, sheet of %d" % [Time.get_ticks_msec() - began, Sheet.cell])
	if "fixed" in OS.get_cmdline_user_args():
		Studio.off = true
		Sheet.plain()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	var world: World = game.world
	var best := land.party
	var most := -1
	var wide: int = world.voxels() / world.w
	var tried := 0
	for name: String in ["jungle", "forest_conifer", "forest_broadleaf"]:
		for tile in range(world.w * world.h):
			if world.f.biome[tile] != Biomes.KEYS.find(name) or tried == 12 or most > 180:
				continue
			tried += 1
			land.party = Vector2i(tile % world.w, tile / world.w) * wide + Vector2i(wide, wide) / 2
			await process_frame
			while not land.ready_here():
				await process_frame
			if _plants(land) > most:
				most = _plants(land)
				best = land.party
	land.party = land.party + Vector2i(world.voxels() / 2, 0)      # far away, for the forest to be forgotten
	await create_timer(1.0).timeout
	print("%d ms until here; the most plants in view were %d" % [Time.get_ticks_msec() - began, most])
	land.party = best
	await _watch("first look", 3.0)
	await picture("f_28")
	while land.zoom != LandView.ZOOMS[0]:
		land.change_zoom(-1)
		await _watch("out to %d" % land.zoom, 2.0)
	await picture("f_10")
	while land.zoom != LandView.ZOOMS[-1]:
		land.change_zoom(1)
		await _watch("in to %d" % land.zoom, 2.0)
	await create_timer(3.0).timeout
	await picture("f_56")
	print("      ", Studio.me().report())
	check("the plants are painted here", Studio.off or Sheet.cell > 0 and Sheet.texture != Pictures.ATLAS)
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)
