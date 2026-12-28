extends "res://tests/blocks.gd"
## Compares the fighting professions: godot --headless --path godot -s tests/fighters.gd -- NAME=PARTIES.json [NAME=PARTIES.json ...] [RUNS] [LEVELS]
## The parties come from ``career.gd`` with ``swap=``: two of one profession and the same four others. Every party goes through the same blocks of three
## floors. For each level: blocks won, and of the two together the share of the party's damage, foes slain by one of them and how often one fell, in a fight.

var dealt := [0.0, 0.0]                 # by the two, by all
var slain := 0
var fell := 0
var fought := 0


func _init() -> void:
	Tables.warm()
	var files := []
	var runs := 60
	for a: String in OS.get_cmdline_user_args():
		if a.begins_with("step="):                         # of the monk, to find the right numbers
			Monk.step = Array(a.get_slice("=", 1).split_floats(","))
		elif "=" in a:
			files.append(a.split("="))
		elif "," in a:
			LEVELS = Array(a.split(",")).map(func(l: String) -> int: return int(l))
		else:
			runs = int(a)
	print("%-12s" % "won %" + "".join(LEVELS.map(func(l: int) -> String: return "%22s" % ("level %d" % l))) + "   all")
	for f: PackedStringArray in files:
		careers = JSON.parse_string(FileAccess.get_file_as_string(f[1]))
		var line := "%-12s" % f[0]
		var all := 0
		for level: int in LEVELS:
			dealt = [0.0, 0.0]
			slain = 0
			fell = 0
			fought = 0
			var won := 0
			for k in range(runs):
				won += int(_run(level, k, [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]) == 0)
			all += won
			line += "%22s" % ("%d (%d%% %.2f/%.2f)" % [100 * won / runs, 100 * dealt[0] / maxf(1, dealt[1]), slain / float(fought), fell / float(fought)])
		print(line, "   %d" % (100 * all / runs / LEVELS.size()))
	quit(0)


func _fight(p: Party, pack: Dungeon.Pack, rng: PyRandom, boss: bool) -> int:
	var seed_ := rng.below(1 << 30)
	var two := p.members.filter(func(h: Hero) -> bool: return h.name.right(2) in [" 1", " 2"])
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	var lived := two.filter(func(h: Hero) -> bool: return h.alive()).size()
	var e := Encounter.new(p.members, Delve.spawn_pack(pack, Lattice.rng(["pack", seed_]), up, p.members.size(), 1.0, seed_, theme_name(), hard), seed_, {"dark": 0 if boss else 2})
	e.home = p
	e.award_xp = false
	e.foes_stay = boss
	fought += 1
	while e.winner == "" and e.round_no < 60:
		var standing := p.members.filter(func(h: Hero) -> bool: return h.in_fight())
		var orders := {}
		if Encounter._fitness(p.members) < RUN_BELOW or up - standing.size() >= RUN_FALLEN:
			for h: Hero in standing:
				orders[h] = Order.of(Order.FLEE)
		for ev: FightEvent in e.play(orders):
			if ev.target is Monster and ev.actor is Hero:
				if ev.kind in ["hit", "spell_damage"]:
					dealt[0] += ev.amount * int(ev.actor in two)
					dealt[1] += ev.amount
				slain += int(ev.kind == "death" and ev.actor in two)
	fell += lived - two.filter(func(h: Hero) -> bool: return h.alive()).size()
	return 0 if e.winner == "party" else 2 if e.winner == "monsters" else 1
