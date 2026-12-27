extends SceneTree
## How ready-made parties of the same level fare against dire animals and against their kin at that level, fighting by themselves:
## godot --headless --path godot -s tests/dire_fights.gd -- [FIGHTS] [tune]
## ``tune`` looks for the might at which the party wins about WANTED percent, and prints it.

const WANTED := 65


func _init() -> void:
	quit(0)
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var n := int(args[0]) if args else 40
	for s: Dictionary in Tables.of("dire").species:
		if args.size() > 2 and s.key not in args:
			continue
		if "tune" in args:
			var low := 0.5
			var high := 4.0
			for _k in range(6):
				s.art.might = (low + high) / 2
				if _fight(s, n)[0] > WANTED:
					low = s.art.might
				else:
					high = s.art.might
			s.art.might = snappedf((low + high) / 2, 0.05)
			print(s.key, " ", s.art.might)
		_tell(s, _fight(s, n))
		if "tune" not in args:
			var kin: Dictionary = Dungeon.species(s.looks).duplicate()
			kin.level = s.level
			kin.group = s.group
			_tell(kin, _fight(kin, n))


func _tell(s: Dictionary, r: Array) -> void:
	print("%-24s level %2d %s: won %3d %%, %.1f rounds, %.1f of 6 fall, %2d %% of the life lost" % [s.name, s.level, s.group, r[0], r[1], r[2], r[3]])


func _fight(s: Dictionary, n: int) -> Array:
	var won := 0
	var fell := 0
	var rounds := 0
	var hurt := 0.0
	for k in range(n):
		var p := Party.ready_made(k % 20 + 1)
		for h: Hero in p.members:
			h.rise_to(int(s.level))
			h.hp = h.max_hp
		Ranks.arrange(p)
		var rng := Lattice.rng(["dire", k])
		var pack := []
		for _i in range(rng.randint(int(s.group[0]), int(s.group[1]))):
			pack.append([s, int(s.level), ""])
		var e := Encounter.against(p, pack, k, {"dark": 2})
		e.run()
		rounds += e.round_no
		won += int(e.winner == "party")
		for h: Hero in p.members:
			fell += int(not h.alive())
			hurt += 1 - maxf(0, h.hp) / h.max_hp
	return [won * 100 / n, rounds / float(n), fell / float(n), hurt * 100 / 6 / n]
