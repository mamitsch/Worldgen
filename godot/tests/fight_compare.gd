extends SceneTree
## Fights the fights of ``fight_reference.py`` again and compares every line of the log: godot --headless --path godot -s tests/fight_compare.gd -- REFERENCE.json

const BOSS := {"deathless": true, "actions": 2, "resolve": 40, "rally": ["fury", "haste", "shelter", "mend", "brood"]}
var bad := 0


func same(a: Variant, b: Variant) -> bool:
	if (a is int or a is float) and (b is int or b is float):
		return absf(a - b) < 0.002
	if a is Array and b is Array:
		return a.size() == b.size() and range(a.size()).all(func(i: int) -> bool: return same(a[i], b[i]))
	if a is Dictionary and b is Dictionary:
		return a.size() == b.size() and a.keys().all(func(k: Variant) -> bool: return b.has(k) and same(a[k], b[k]))
	return typeof(a) == typeof(b) and a == b


func check(what: String, mine: Variant, ref: Variant) -> bool:
	if same(mine, ref):
		return true
	bad += 1
	if bad <= 12:
		if mine is Array and ref is Array:
			for i in range(mini(mine.size(), ref.size())):
				if not same(mine[i], ref[i]):
					print("  WRONG ", what, " at ", i, "\n      before ", str(mine[maxi(0, i - 2)]).left(200), "\n             ", str(mine[maxi(0, i - 1)]).left(200),
						"\n      here   ", str(mine[i]).left(500), "\n      there  ", str(ref[i]).left(500))
					return false
		print("  WRONG ", what, "\n      here  ", str(mine).left(600), "\n      there ", str(ref).left(600))
	return false


func state(m: Hero) -> Dictionary:
	var held := {}
	for s: String in m.equipment:
		if m.equipment[s]:
			held[s] = m.equipment[s].key
	var skills := {}
	for k: String in m.skills:
		if m.skills[k]:
			skills[k] = m.skills[k]
	return {"name": m.name, "level": m.level, "hp": m.hp, "stamina": m.stamina, "sp": m.sp, "conditions": m.conditions, "skills": skills, "gold": m.gold, "xp": m.xp,
		"inventory": m.inventory.map(func(i: Dictionary) -> String: return i.key), "ammo": m.ammo, "equipment": held}


func order_for(e: Encounter, m: Hero, rng: PyRandom) -> Order:
	var o := e.options(m)
	var can := []
	for i: int in o.attack_groups:
		can.append(["fight", i])
	for _k in range(2):
		for i in range(o.spells.size()):
			can.append(["spell", i])
	for i in range(o.items.size()):
		can.append(["item", i])
	if o.equip:
		can.append(["equip", 0])
	for k: String in ["hide", "breathe", "dispel", "berserk"]:
		if o[k]:
			can.append([k, 0])
	for _k in range(3):
		for i: int in o.tame:
			can.append(["tame", i])
	can.append(["parry", 0])
	if rng.random() < 0.04:
		return Order.of(Order.FLEE)
	var c: Array = rng.choice(can)
	var group := rng.randint(0, e.monsters.live_groups().size() - 1)
	match c[0]:
		"spell":
			var s: Dictionary = o.spells[c[1]][0]
			var power := rng.randint(1, o.spells[c[1]][1])
			return Order.cast(s, power, group if s.target != "ally" else e.members[rng.randint(0, e.members.size() - 1)])
		"item":
			return Order.use(o.items[c[1]], group)
		"equip":
			return Order.equip(o.equip[0])
		"fight":
			return Order.of(Order.ATTACK, c[1])
		"tame":
			return Order.of(Order.TAME, c[1])
		"berserk":
			var blow := Order.of(Order.ATTACK, group)
			blow.berserk = true
			return blow
	return Order.of({"hide": Order.HIDE, "breathe": Order.BREATHE, "dispel": Order.DISPEL, "parry": Order.DEFEND}[c[0]], group)


func fight(r: Dictionary, seed_: int) -> void:
	var what := "fight %d" % int(r.seed)
	var party := Party.new()
	for i in range(r.party.size()):
		var who: Array = r.party[i]
		var h := Hero.create(who[0], who[1], who[2], {"sex": "female" if Rules.entry("classes", who[2]).sex == "female" else "male", "seed": seed_})
		if r.level > 1:
			h.rise_to(int(r.level))
		h.inventory = r.gear[i][0].map(Rules.item)
		h.ammo = Rules.whole(r.gear[i][1])
		for s: String in h.equipment:
			h.equipment[s] = Rules.item(r.gear[i][2][s]) if r.gear[i][2].has(s) else null
		party.add(h)
	var species := {}
	for s: Dictionary in Tables.of("fauna").species:
		species[s.key] = s
	var foes := []
	for f: Array in r.foes:
		foes.append([Monster.template_of(species[f[0]], int(f[1]), f[2])])
	if r.boss:
		foes[0] = [foes[0][0].merged(BOSS, true).merged({"key": foes[0][0].key + "_boss"}, true)]
	if not check(what + " monsters", foes.map(func(f: Array) -> Array:
		var t: Dictionary = f[0]
		return [t.key, t.name, t.level, t.kinds, t.size, Rules.dice_text(t.hp), t.ac, t.speed, t.xp, t.resist, t.nature, t.attacks.map(func(a: Dictionary) -> Array:
			return [a.mode, Rules.dice_text(a.dice), a.attacks, a.condition if a.condition else "", a.chance, a.realm if a.realm else "", a.area])]), r.templates):
		return
	var e := Encounter.against(party, foes, int(r.seed), {"dark": int(r.dark), "unlit": r.unlit, "surprised": r.surprised})
	e.award_xp = r.award
	var events := e.opening.duplicate()
	var rng := Lattice.rng(["orders", int(r.seed)])
	while e.winner == "" and e.round_no < 40:
		var orders := {}
		if r.orders:
			for m: Hero in e.members:
				if m.can_act():
					orders[m] = order_for(e, m, rng)
		events.append_array(e.play(orders))
	if not check(what + " log", events.map(func(x: FightEvent) -> Array: return [x.kind, x.actor.name if x.actor else "", x.target.name if x.target else "", x.amount, x.text]), r.log):
		return
	check(what + " end", [e.winner, e.round_no, e.xp_each, e.gold, e.loot.map(func(l: Array) -> Array: return [l[0].key, l[1], l[2].name if l[2] else ""])],
		[r.winner, r.rounds, r.each, r.gold, r.loot])
	check(what + " tamed", e.joined.map(func(b: Beast) -> Array: return [b.name, b.blood, b.level, b.hp, b.sex, b.master, b in party.members]), r.tamed)
	check(what + " heroes", e.members.map(state), r.after)
	check(what + " followers", e.monsters.actors().map(e.would_follow), r.flee)
	if not r.has("night"):
		return
	var now := int(r.night.from)
	Camp.stow(party, Rules.item("supplies"), int(r.night.supplies))
	var c := Camp.new(party, now, 0.0)
	for _n in range(Camp.HOURS):
		c.disturbed(r.level, false, false, false)           # nobody is there to come, but the dice are thrown
		now += 60
		c.hour(now)
	c.wake(now)
	check(what + " night", [c.log, c.fed_hours], [r.night.log, r.night.fed])
	check(what + " morning", party.members.slice(0, r.party.size()).map(state), r.night.after)


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var t := Time.get_ticks_msec()
	for k in range(ref.finds.size()):
		var f := Loot.random_item(1 + k % 50, Lattice.rng(["find", int(ref.seed), k]))
		var it: Dictionary = f[0]
		check("find %d" % k, [it.key, f[1], it.name, it.value, it.level, it.damage if it.damage else "", it.to_hit, it.ac, it.crit, it.weight, it.mods, it.rune, it.about], ref.finds[k])
	for name: String in ref.plurals:
		check("plural", Words.plural(name), ref.plurals[name])
	for r: Dictionary in ref.fights:
		fight(r, int(ref.seed))
	print("seed %d: %d fights and %d finds in %d ms, %s" % [ref.seed, ref.fights.size(), ref.finds.size(), Time.get_ticks_msec() - t, "all the same" if bad == 0 else "%d WRONG" % bad])
	quit(1 if bad else 0)
