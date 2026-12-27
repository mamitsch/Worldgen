extends SceneTree
## Compares heroes of every people and class, new and grown, with the Python game: godot --headless --path godot -s tests/hero_compare.gd -- REFERENCE.json
## The reference comes from ``hero_reference.py``.

var bad := 0
var seen := 0


func digest(h: Hero) -> Dictionary:
	var s := Bags.space(h)
	var full := func(d: Dictionary) -> Dictionary:
		var out := {}
		for k: String in d:
			if d[k]:
				out[k] = d[k]
		return out
	var known := h.spells.keys()
	known.sort()
	var worn := {}
	for k: String in h.equipment:
		if h.equipment[k]:
			worn[k] = h.equipment[k].key
	var obstacles := {}
	for k: Dictionary in Rules.table("skills").filter(func(s: Dictionary) -> bool: return s.key != Knowing.SKILL):
		obstacles[k.key] = h.tier_obstacle(k.key)
	var mods := {}
	for k: String in known:
		mods[k] = h.spell_mods(Rules.entry("spells", k))
	var able := h.abilities.duplicate()
	able.sort()
	return {
		"level": h.level, "hp": h.max_hp, "stamina": h.max_stamina, "attributes": h.attributes, "skills": full.call(h.skills), "tiers": full.call(h.tiers),
		"branches": h.branches, "roots": h.roots, "element": h.element, "path": h.path, "blood": h.blood, "stage": h.blood_stage, "techniques": h.techniques,
		"spells": known, "sp": h.sp, "equipment": worn, "inventory": h.inventory.map(func(i: Dictionary) -> String: return i.key), "ammo": h.ammo, "gold": h.gold,
		"points": h.skill_points, "picks": h.spell_picks, "miss": h.miss_chance, "xp": h.xp, "ac": h.armor_class(),
		"resist": Rules.REALMS.map(h.resist), "load": snappedf(h.load_felt(), 0.001), "capacity": h.carrying_capacity(), "slots": [s.used, s.slots],
		"attacks": h.attack_profiles().map(func(p: Dictionary) -> Array: return [p.name, Rules.dice_text(p.dice), snappedf(h.to_hit_base() + p.to_hit, 0.001),
			p.attacks, p.swings, p.reach, p.crit, p.condition if p.condition else "", p.chance, p.realm if p.realm else "", p.stamina]),
		"options": h.body_options().map(func(o: Dictionary) -> String: return "%s|%s|%s" % [o.key, o.name, o.text]), "body": h.body_obstacle(),
		"obstacles": obstacles, "higher": h.higher_dao(), "learnable": h.learnable_spells().map(func(x: Dictionary) -> String: return x.key), "regen": h.regen(),
		"sight": h.sight(), "abilities": able, "power": known.map(func(k: String) -> int: return h.power_limit(Rules.entry("spells", k))),
		"crit": h.killing_blow(true), "stealth": h.stealth(), "mods": mods, "room": Bags.room_for(h, Rules.item("torch")),
	}


## The same up to the last digits of a number, and to int or float.
func same(a: Variant, b: Variant) -> bool:
	if (a is int or a is float) and (b is int or b is float):
		return absf(a - b) < 0.002
	if a is Array and b is Array:
		return a.size() == b.size() and range(a.size()).all(func(i: int) -> bool: return same(a[i], b[i]))
	if a is Dictionary and b is Dictionary:
		return a.size() == b.size() and a.keys().all(func(k: Variant) -> bool: return b.has(k) and same(a[k], b[k]))
	return typeof(a) == typeof(b) and a == b


func check(what: String, h: Hero, ref: Dictionary) -> bool:
	seen += 1
	var mine := digest(h)
	var wrong := ref.keys().filter(func(k: String) -> bool: return not same(mine[k], ref[k]))
	if wrong:
		bad += 1
		if bad <= 12:
			print("  WRONG ", what, ": ", wrong)
			for k: String in wrong.slice(0, 2):
				print("      ", k, "  here ", str(mine[k]).left(300), "\n      ", " ".repeat(k.length()), "  there ", str(ref[k]).left(300))
	return wrong.is_empty()


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var t := Time.get_ticks_msec()
	for r: Dictionary in ref.heroes:
		var h := Hero.create(r.name, r.people, r.cls, {"sex": r.sex, "seed": int(r.seed)})
		var steps: Array = r.steps
		var what := "%s, %s %s" % [r.name, r.people, r.cls]
		if not check(what + ", new", h, steps[0]):
			continue
		for i in range(1, steps.size()):
			if r.has("xp"):
				h.gain_xp(int(r.xp[i - 1]))
			else:
				h.rise_to(int(steps[i].level))
			if not check("%s, level %d" % [what, h.level], h, steps[i]):
				break
			var again := Hero.from_dict(JSON.parse_string(JSON.stringify(h.to_dict())))
			if not check("%s, level %d, saved and loaded" % [what, h.level], again, steps[i]):
				break
	var party := Party.ready_made(int(ref.seed))
	for i in range(party.members.size()):
		check("party, " + party.members[i].name, party.members[i], ref.party[i])
	print("seed ", ref.seed, ": ", seen, " sheets, ", "%d WRONG" % bad if bad else "all the same", ", ", Time.get_ticks_msec() - t, " ms")
	quit(int(bad > 0))
