extends "res://tests/walk.gd"
## Pictures of every kind of land, for looking at what grows there: godot --path godot -s tests/lands.gd -- OUTPUT_DIRECTORY [BIOME ...]


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	game._creation.fill()
	game._creation._set_out()
	await calm()
	var land: LandView = game.land
	var world: World = game.world
	var wanted := OS.get_cmdline_user_args().slice(1)
	for biome: String in wanted if wanted else Scrub.COVER.keys():
		for k in range(4000):
			var tile := int(Lattice.point(k, 0, 0, 3) * world.w * world.h)
			if Biomes.KEYS[world.f.biome[tile]] == biome:
				land.party = Vector2i(tile % world.w, tile / world.w) * World.TILE + Vector2i(384, 384)
				await process_frame
				while not land.ready_here():
					await process_frame
				await create_timer(0.3).timeout
				await picture("l_" + biome)
				break
	print("all well" if bad == 0 else "WRONG: %d" % bad)
	quit(bad)
