extends SceneTree
## Random orders through the same door the fight screen uses: godot --headless --path godot -s tests/orders.gd -- SEED FIGHTS
## What counts is that every kind of order is taken, that no question stays open and that no script error shows.
const CLS := ["fighter", "mage", "priest", "thief", "ranger", "alchemist", "bard", "psionic", "valkyrie", "bishop", "lord", "samurai", "monk", "ninja"]
const PEOPLE := ["human", "dwarf", "elf", "yao", "half_dwarf", "half_elf", "half_yao"]
func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var rng := RandomNumberGenerator.new()
	rng.seed = int(args[0])
	var usable: Array = Rules.items().filter(func(it: Dictionary) -> bool: return Encounter.usable(it))
	var used := {}
	var ends := {}
	var odd := {}
	var fights := int(args[1])
	for k in range(fights):
		var level: int = [1, 3, 6, 9, 14, 22, 31, 42][k % 8]
		var party := Party.new()
		for i in range(1 + rng.randi() % 6):
			var h := Hero.create("H%d" % i, PEOPLE[rng.randi() % PEOPLE.size()], CLS[(k + i * 3 + rng.randi() % 2) % CLS.size()], {"seed": k * 7 + i + 1, "sex": "female" if rng.randi() % 2 else "male"})
			if h == null:
				continue
			h.rise_to(level)
			Minor.decide(h)
			for _n in range(3):
				h.give(usable[rng.randi() % usable.size()])
			if rng.randi() % 3 == 0:
				h.give(Rules.item(Talismans.STONES))
			if rng.randi() % 2 == 0:
				var kinds := Familiar.callable(h).map(func(c: Array) -> String: return c[0])
				var c: Beast = Familiar.summon(kinds[rng.randi() % kinds.size()], h, k) if Familiar.is_mage(h) and kinds else Beast.make(["tortoise", "wolf", "peng", "tiger", "ape", "fox"][rng.randi() % 6], h.name, k)
				Companion.give(h, c)
				c.task = Companion.tasks(c)[rng.randi() % 3]
			party.add(h)
		if party.members.is_empty():
			continue
		Ranks.arrange(party)
		var able: Array = Tables.of("fauna").species.filter(func(s: Dictionary) -> bool: return absi(int(s.level) - level) <= 3 and s.medium != "water")
		if able.is_empty():
			able = Tables.of("fauna").species.filter(func(s: Dictionary) -> bool: return int(s.level) >= 18 and s.medium != "water")
		var foes := []
		for _g in range(1 + rng.randi() % 3):
			var s: Dictionary = able[rng.randi() % able.size()] if rng.randi() % 5 else {"key": "undead_kobold"}
			for _i in range(1 + rng.randi() % 4):
				foes.append(Battle.Shape.new({"key": s.key, "level": maxi(1, level + rng.randi() % 3 - 1), "aspect": ""}))
		var b := Battle.new(party, foes, k + 1, rng.randi() % 3, rng.randi() % 6 == 0)
		var turns := 0
		while b.state() == Battle.ONGOING and turns < 400:
			turns += 1
			if b.current() < 0:
				odd["nobody to order but the fight goes on"] = odd.get("nobody to order but the fight goes on", 0) + 1
				break
			var before := b.orders.size()
			var round_ := b.enc.round_no
			var vs: Array = b.verbs()
			var v: String = vs[rng.randi() % vs.size()]
			if b.options().items.is_empty():                # what nobody here can handle or reach with is only shown
				vs.erase("use")
			if b.options().spells.is_empty():
				vs.erase("spell")
			if v not in vs:
				v = vs[rng.randi() % vs.size()]
			if rng.randi() % 4 and "fight" in vs:
				v = "fight" if rng.randi() % 3 else v
			var o := b.options()
			var what := ""
			if v == "spell" and o.spells:
				what = o.spells[rng.randi() % o.spells.size()][0].key
			elif v == "use" and o.items:
				what = o.items[rng.randi() % o.items.size()].key
			elif v == "switch" and o.equip:
				what = o.equip[rng.randi() % o.equip.size()].key
			# every second order is for somebody who was picked first, as on the screen
			var who: Actor = null
			if rng.randi() % 2:
				var all: Array = b.enc.monsters.standing() + party.members
				who = all[rng.randi() % all.size()]
				if v == "spell" or v == "use":
					var fits: Array = (b.spells_on(who) if v == "spell" else b.things_on(who)).filter(func(r: Array) -> bool: return r[1] == "")
					if fits:
						what = fits[rng.randi() % fits.size()][0].key
					else:
						who = null
				elif b.bars(v, who) != "":
					who = null
			b.choose(v, what, who)
			if who and v in ["fight", "inspect", "spell", "use", "tame", "exorcise", "berserk"] and b.pending and b.pending.ask != "power":
				odd["asks although somebody is picked: " + v] = odd.get("asks although somebody is picked: " + v, 0) + 1
			var asks := 0
			while b.pending and asks < 6:
				asks += 1
				var p: Battle.Pending = b.pending
				match p.ask:
					"power": b.power(1 + rng.randi() % p.max_power)
					"group":
						if p.groups:
							b.target(p.groups[rng.randi() % p.groups.size()])
						else:
							b.back()
					"ally":
						if p.verb == "swap" and p.free and (p.allies.is_empty() or rng.randi() % 2):
							b.step(p.free[rng.randi() % p.free.size()])
						else:
							var pool: Array = p.allies if p.allies else party.members
							b.ally(party.members.find(pool[rng.randi() % pool.size()]))
					_: b.back()
			if b.pending:
				odd["question left open: %s %s" % [v, b.pending.ask]] = odd.get("question left open: %s %s" % [v, b.pending.ask], 0) + 1
				b.back()
			var took := b.orders.size() > before or b.enc.round_no != round_ or b.state() != Battle.ONGOING
			used[v] = used.get(v, [0, 0])
			used[v][0] += 1
			used[v][1] += int(took)
		ends[b.state()] = ends.get(b.state(), 0) + 1
		if k % 40 == 39:
			print("RESULT after ", k + 1, " ends ", ends, " verbs ", used, " odd ", odd)
	print("RESULT fights ", fights, " ends ", ends)
	print("RESULT verbs [times chosen, times it became an order]: ", used)
	print("RESULT odd: ", odd)
	var bad: int = odd.size() + used.values().filter(func(n: Array) -> bool: return n[0] != n[1]).size()
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
