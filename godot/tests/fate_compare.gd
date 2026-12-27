extends "res://tests/hero_compare.gd"
## Compares rolls of fate, the heroes made of them and spirit beasts with the Python game: godot --headless --path godot -s tests/fate_compare.gd -- REFERENCE.json
## The reference comes from ``fate_reference.py``.


func equal(what: String, mine: Variant, there: Variant) -> void:
	seen += 1
	if not same(mine, there):
		bad += 1
		if bad <= 12:
			print("  WRONG ", what, "\n      here  ", str(mine).left(400), "\n      there ", str(there).left(400))


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var rng := Lattice.rng(["fates", int(ref.seed)])
	for i in range(ref.rolls.size()):
		var r: Dictionary = ref.rolls[i]
		var f := Fate.roll(rng)
		var g := f.gift
		var orders := {}
		for c: Dictionary in Rules.table("classes"):
			orders[c.key] = f.arrange(c.key)
		var change := {}
		for a: String in Fate.ORDER:
			change[a] = f.change(a)
		var mine := {"people": f.people, "blood": f.blood, "element": f.element, "technique": f.technique, "values": f.values, "karma": f.karma,
			"gift": [g.kind, g.key, g.name, g.text] if g else [], "luck": f.luck(), "classes": f.classes(), "advice": f.advice(), "orders": orders, "change": change}
		for k: String in mine:
			equal("roll %d, %s" % [i, k], mine[k], r[k])
		if not r.has("cls"):
			continue
		var made := f.create("Fate %d" % i, r.cls, orders[r.cls], r.sex, i)
		check("hero %d, %s %s" % [i, f.origin(), r.cls], made[0], r.hero[0])
		if r.beast:
			equal("name of a beast", made[1].name, r.beast[1])
			check("beast of roll %d" % i, made[1], r.beast[0])
		if r.hero.size() > 1:
			made[0].rise_to(int(r.hero[1].level))
			check("hero %d, grown" % i, made[0], r.hero[1])
	for r: Dictionary in ref.beasts:
		var b := Beast.make(r.kind, "Ling", int(ref.seed), int(r.level))
		b.follow_instinct()
		b.core = b.level / 10
		b._refresh()
		b._settle_body()
		var words := []
		for a: Dictionary in b.art_choices():
			for n in [1, 2, 3]:
				words.append(b.art_words(a.key, n))
		var made := b.kinds.duplicate()
		made.sort()
		var strike := b.dao_strike()
		var mine := {"name": b.name, "arts": b.arts, "points": b.art_points(), "hunger": b.hunger(), "core": b.core_words(b.core),
			"strike": [strike[0] if strike[0] else "", strike[1]], "kinds": made, "words": words}
		for k: String in mine:
			equal("%s, level %d, %s" % [r.kind, r.level, k], mine[k], r[k])
		check("%s, level %d" % [r.kind, r.level], b, r.beast)
		check("%s, level %d, saved" % [r.kind, r.level], Hero.from_dict(JSON.parse_string(JSON.stringify(b.to_dict()))), r.beast)
	print("seed ", ref.seed, ": ", seen, " rolls, heroes and beasts, ", "%d WRONG" % bad if bad else "all the same")
	quit(int(bad > 0))
