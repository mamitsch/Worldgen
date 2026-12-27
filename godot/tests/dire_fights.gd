extends SceneTree
## How ready-made parties of the same level fare against dire animals and against other creatures of the deep: godot --headless --path godot -s tests/dire_fights.gd


func _init() -> void:
	quit(0)
	Tables.warm()
	var all: Array = Tables.of("dire").species + ["giant_rat", "large_rat", "gorlak", "cave_crocodile", "blind_cave_bear", "blind_cave_ogre", "giant_cave_spider", "voracious_cave_crawler"].map(
		func(k: String) -> Dictionary: return Dungeon.species(k))
	for s: Dictionary in all:
		var won := 0
		var fell := 0
		var rounds := 0
		var hurt := 0.0
		var cries := 0
		const N := 40
		for k in range(N):
			var p := Party.ready_made(k + 1)
			for h: Hero in p.members:
				h.rise_to(int(s.level))
				h.hp = h.max_hp
			var rng := Lattice.rng(["dire", k])
			var pack := []
			for _i in range(rng.randint(int(s.group[0]), int(s.group[1]))):
				pack.append([s, int(s.level), ""])
			var e := Encounter.against(p, pack, k, {"dark": 2})
			var n := 0
			while not e.winner and n < 60:
				for line: Variant in e.play():
					cries += int(str(line.text).contains("howls!") or str(line.text).contains("roars!") or str(line.text).contains("shrieks!") or str(line.text).contains("throws its web!"))
				n += 1
			rounds += n
			won += int(e.monsters.standing().is_empty())
			for h: Hero in p.members:
				fell += int(not h.alive())
				hurt += 1 - maxf(0, h.hp) / h.max_hp
		print("%-24s level %2d %s: won %3d %%, %.1f rounds, %.1f of 6 fall, %2d %% of the life lost, %.1f cries" % [s.name, s.level, s.group, won * 100 / N, rounds / float(N), fell / float(N), hurt * 100 / 6 / N, cries / float(N)])
