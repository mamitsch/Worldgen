extends "res://tests/fight_compare.gd"
## Lets the parties of ``craft_reference.py`` work again, by the same recipes: godot --headless --path godot -s tests/craft_compare.gd -- REFERENCE.json


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var n := 0
	check("the recipes", Crafts.all().keys(), ref.recipes.map(func(r: Array) -> String: return r[0]))
	for r: Array in ref.recipes:
		var x := Crafts.recipe(r[0])
		check(r[0], [x.key, x.craft, x.name, x.level, x.needs, x.minutes, x.makes, x.count, x.grade, x.gear, x.change], r)
		n += 1
	for which: String in ref.order:
		check("order " + which, Crafts.recipes(which.get_slice(" ", 0), int(which.get_slice(" ", 1))).map(func(r: Crafts.Recipe) -> String: return r.key), ref.order[which])
	for key: String in ref.changes:
		var it := Rules.item(key)
		var took := []
		for r: Crafts.Recipe in Crafts.recipes("enchanting"):
			var c := Crafts.changed(r, it)
			if c:
				took.append([r.key, c.key, Crafts.rune_lost(r, it)])
		check("piece " + key, [Crafts.salvage_of(it), took], ref.changes[key])
		n += 1
	for i in range(ref.rows.size()):
		var r: Dictionary = ref.rows[i]
		var party := Party.new()
		for who: Array in r.who:
			var h := Hero.create(who[0], who[1], who[2], {"sex": who[3], "seed": int(ref.seed)})
			h.rise_to(int(r.level))
			for c: String in Crafts.ALL.slice(0, 4):
				h.skills[c] = int(r.skill)
			party.add(h)
		for k in range(r.works.size()):
			var t: Dictionary = r.works[k]
			for g: Array in t.given:
				party.members[0].give(Rules.item(g[0]), int(g[1]))
			var who := party.members[int(t.worker)]
			var x := Crafts.recipe(t.recipe)
			var look := Crafts.outlook(party, who, x, t.forge)
			check("party %d look %d" % [i, k], [look.chance, look.obstacle, look.difficulty, look.skill, look.lacks.size()], t.look)
			var target: Crafts.Target = null
			if t.target:
				for o: Crafts.Target in Crafts.targets(party):
					if party.members.find(o.owner) == int(t.target[0]) and o.item.key == t.target[1] and o.slot == t.target[2]:
						target = o
						break
				check("party %d target %d" % [i, k], target != null, true)
			if t.work == null:
				continue
			var rng := PyRandom.new(int(t.rng))
			var w: Crafts.Work
			if t.kind == "salvage":
				w = Crafts.salvage(party, who, target, rng)
			else:
				var h := Crafts.hire(x, int(t.tier))
				check("party %d hire %d" % [i, k], [h.price, h.obstacle], t.hire)
				w = Crafts.craft(party, who, x, rng, target if x.change else null, t.forge, t.kind == "hire", party.members[int(t.to)] if t.to >= 0 else null)
			check("party %d work %d" % [i, k], [w.ok, w.text, w.minutes, w.item.get("key", ""), w.count, w.owner.name if w.owner else "", w.improved], t.work)
			check("party %d made %d" % [i, k], party.made, t.made)
			n += 1
		check("party %d after it" % i, party.members.map(state), r.after)
	print("seed ", ref.seed, ": ", n, " recipes, pieces and works, ", "all the same" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
