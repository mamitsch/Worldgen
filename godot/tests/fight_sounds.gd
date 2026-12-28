extends SceneTree
## Looks whether everything that can happen in a fight has a sound of its own: godot --headless --path godot -s tests/fight_sounds.gd [-- OUT.json]
##
## Every weapon, every spell and every way a creature strikes is let to happen once. OUT.json gets what was heard, for ``tools/render_music.py``.

var bad := 0
var table: Dictionary
var out := {}
var weapons := {}                       # way to strike -> how often


func _initialize() -> void:
	table = JSON.parse_string(FileAccess.get_file_as_string("res://data/sound.json")).effects
	var h := Hero.create("Lin", "human", "fighter", {"sex": "female", "seed": 5})
	var foes := {"wolf": _foe("wolf", ["animal"]), "outlaw": _foe("bandit", ["outlaw"]), "undead": _foe("skeleton", ["undead"]), "puppet": _foe("puppet", ["construct"]),
		"ghost": _foe("shade", ["undead"]), "slime": _foe("slime", ["slime"]), "beetle": _foe("beetle", ["insect"])}
	for it: Dictionary in Rules.whole(Tables.of("items")):
		if it.kind == "weapon":
			for mode: String in it.modes:
				h.equipment.weapon = it
				h.equipment.offhand = null
				_sounds("%s, %s" % [it.key, mode], [_event("hit", h, foes.outlaw, mode), _event("miss", h, foes.wolf, mode), _event("glance", h, foes.puppet, mode)], 5)
				var way := Soundscape.weapon_of(h, mode)
				weapons[way] = weapons.get(way, 0) + 1
	for mode: String in ["bite", "claw", "sting", "lash", "touch", "gaze", "punch", "kick", "melee", "swing", "thrust", "bash", "throw", "shoot"]:
		_sounds("a creature's " + mode, [_event("hit", foes.wolf, h, mode), _event("miss", foes.wolf, h, mode)], 2)
	var spells := {}
	for s: Dictionary in Rules.table("spells"):
		_sounds(s.key, [_event("cast", h, null, s.key)], 1 + int(Soundscape.spell(s) != ""))
		if Soundscape.spell(s):
			spells[Soundscape.spell(s)] = true
	for realm: String in Soundscape.BREATHS:
		_sounds("breath of " + realm, [_event("breath", foes.wolf, null, realm), _event("hit", foes.wolf, h, "breath")], 1)
	for kind: String in Soundscape.EVENTS:
		_sounds(kind, [_event(kind, h, h, "")], 1)
	print("%d ways to strike: %s" % [weapons.size(), weapons])
	print("%d sounds of magic" % spells.size())

	for row: Array in [["dagger", "dagger", "thrust"], ["sword", "long_sword", "swing"], ["axe", "battle_axe", "swing"], ["mace", "mace", "bash"], ["flail", "flail", "bash"],
			["staff", "quarterstaff", "swing"], ["spear", "spear", "thrust"], ["halberd", "halberd", "swing"], ["bow", "long_bow", "shoot"], ["crossbow", "crossbow", "shoot"],
			["sling", "sling", "shoot"], ["throwing knife", "throwing_knife", "throw"], ["fist", "", "punch"], ["kick", "", "kick"]]:
		h.equipment.weapon = Rules.entry("items", row[1]) if row[1] else null
		_scene("weapons", row[0], [_event("miss", h, foes.wolf, row[2]), _event("hit", h, foes.wolf, row[2]), _event("hit", h, foes.outlaw, row[2]), _event("glance", h, foes.outlaw, row[2])])
	h.equipment.weapon = Rules.entry("items", "long_sword")
	for on: String in ["outlaw", "undead", "puppet", "beetle", "slime", "ghost"]:
		_scene("bodies", "sword on " + on, [_event("hit", h, foes[on], "swing"), _event("hit", h, foes[on], "swing")])
	for mode: String in ["bite", "claw", "sting", "lash", "touch", "gaze"]:
		_scene("bodies", mode, [_event("hit", foes.wolf, h, mode), _event("hit", foes.wolf, h, mode)])
	for realm: String in ["fire", "water", "air", "earth"]:
		_scene("bodies", "breath of " + realm, [_event("breath", foes.wolf, null, realm)])
	for key: String in ["energy_blast", "fireball", "firestorm", "lightning", "chilling_touch", "iceball", "deepfreeze", "whirlwind", "poison_gas", "shrill_sound", "acid_splash",
			"whipping_rocks", "blades", "web", "armorplate", "psionic_blast", "sleep", "charm", "confusion", "spooks", "death", "magic_missile", "word_of_death", "lifesteal", "heal_wounds",
			"resurrection", "bless", "haste", "magic_screen", "conjuration"]:
		_scene("magic", key, [_event("cast", h, null, key)])
	var fight := [_event("hit", h, foes.outlaw, "swing"), _event("miss", foes.outlaw, h, "swing")]
	h.equipment.offhand = null
	var archer := Hero.create("Bo", "human", "ranger", {"sex": "male", "seed": 6})
	archer.equipment.weapon = Rules.entry("items", "long_bow")
	var monk := Hero.create("An", "human", "monk", {"sex": "male", "seed": 7})
	monk.equipment.weapon = null
	fight.append_array([_event("hit", archer, foes.wolf, "shoot"), _event("death", archer, foes.wolf, ""), _event("cast", monk, null, "fireball"), _event("hit", foes.wolf, monk, "bite")])
	_scene("fight", "round 1", fight)
	_scene("fight", "round 2", [_event("hit", monk, foes.outlaw, "punch"), _event("hit", monk, foes.outlaw, "kick"), _event("glance", foes.outlaw, h, "swing"), _event("cast", archer, null, "heal_wounds"),
		_event("hit", h, foes.outlaw, "swing"), _event("critical", h, foes.outlaw, ""), _event("death", h, foes.outlaw, "")])
	print("all well" if bad == 0 else "%d faults" % bad)
	if OS.get_cmdline_user_args():
		FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE).store_string(JSON.stringify(out))
	quit(1 if bad else 0)


func _foe(key: String, kinds: Array) -> Monster:
	return Monster.spawn(Monster.derive(key, key, 3, kinds), PyRandom.new(1))


func _event(kind: String, a: Actor, t: Actor, detail: String) -> FightEvent:
	return FightEvent.new(kind, a, t, 5, "", detail)


## What is heard of some events: [seconds, effect, loudness, pitch].
func _heard(events: Array) -> Array:
	Soundscape._busy_until = 0.0
	Sounds.me()._later.clear()
	Soundscape.round_of(events)
	return Sounds.me()._later.duplicate()


func _sounds(what: String, events: Array, least: int) -> void:
	var heard := _heard(events)
	var missing := heard.filter(func(r: Array) -> bool: return not table.has(r[1]))
	if heard.size() < least or missing:
		bad += 1
		print("%s: %d heard, no file for %s" % [what, heard.size(), missing])


func _scene(reel: String, what: String, events: Array) -> void:
	if not out.has(reel):
		out[reel] = []
	out[reel].append([what, _heard(events)])
