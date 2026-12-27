extends SceneTree
## Prints the homes and territories of the sects of some worlds: godot --headless --path godot -s tests/sect_map.gd -- [SEED ...]


func _init() -> void:
	Tables.warm()
	var seeds := OS.get_cmdline_user_args()
	for text: String in seeds if seeds else PackedStringArray(["1", "2", "3", "7"]):
		var w := World.new(int(text), 65)
		w.generate()
		var s := Sects.new(w)
		print("World ", text, ", ", w.sites.filter(func(o: Records.Site) -> bool: return Towns.tier_of(o) > 0).size(), " places")
		for f: Dictionary in Reputation.all_factions().filter(func(o: Dictionary) -> bool: return o.kind == "sect"):
			var home: Records.Site = s.homes.get(f.key)
			print("  %-28s %s" % [f.name, "%s (%s, %s, %s) owns %s" % [home.name, home.race, home.rank, Biomes.KEYS[w.f.biome[home.y * w.w + home.x]],
				", ".join(s.territory(f.key).map(func(o: Records.Site) -> String: return "%s (%s)" % [o.name, o.rank]))] if home else "no home"])
	quit()
