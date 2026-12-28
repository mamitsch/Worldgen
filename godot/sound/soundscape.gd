class_name Soundscape
extends RefCounted
## Decides what is to be heard: which music, what of nature, which effect for what happens. ``game`` is ``main.gd``.

const LOOK := 0.4                       # seconds between two looks at where the party is
const LINGER := 6.0                     # ... that the music of a place goes on after the party has left it
const STAGGER := 0.27                   # ... between two blows of a round
const STRIKE := 0.1                     # ... between a weapon that is swung and its blow
const WORK := 0.42                      # ... between the gathering of a spell and what it does
const LONGEST := 4.5                    # ... of a round, what comes later is not heard

# families of ``data/families.json``: what they let hear, and how high
const VOICES := {"wolf": ["snarl", 1.0], "fox": ["snarl", 1.45], "cat": ["roar", 1.15], "bear": ["roar", 0.85], "hoof": ["swine", 0.75], "small": ["swine", 1.6],
	"ape": ["ape", 0.85], "bird": ["wings", 1.0], "bat": ["wings", 1.3], "serpent": ["hiss", 1.0], "scale": ["hiss", 0.7], "water": ["water", 0.9],
	"insect": ["buzz", 1.0], "slime": ["water", 0.6], "dragon": ["roar", 0.65], "undead": ["moan", 0.9], "spirit": ["mend", 0.7], "puppet": ["bones", 0.8],
	"demon": ["roar", 0.75], "giant": ["roar", 0.7], "strange": ["moan", 1.2]}
# What a weapon lets hear: in the air, when it strikes, and when it is turned aside
const ARMS := {"dagger": ["swing_dagger", "stab", "clash_blade"], "sword": ["swing_sword", "cut", "clash_blade"], "estoc": ["swing_sword", "stab", "clash_blade"],
	"axe": ["swing_axe", "chop", "clash_heavy"], "mace": ["swing_mace", "crush", "clash_heavy"], "flail": ["swing_flail", "crush", "clash_heavy"],
	"staff": ["swing_staff", "knock", "clash_wood"], "glaive": ["swing_axe", "cut", "clash_blade"], "spear": ["swing_spear", "stab", "clash_wood"],
	"bow": ["shot_bow", "pierce", "clash_wood"], "crossbow": ["shot_crossbow", "pierce", "clash_heavy"], "sling": ["shot_sling", "knock", "clash_wood"],
	"knife": ["shot_throw", "pierce", "clash_blade"], "thrown_axe": ["shot_throw", "chop", "clash_heavy"], "javelin": ["swing_spear", "pierce", "clash_wood"],
	"punch": ["swing_fist", "punch", ""], "kick": ["swing_kick", "kick", ""], "melee": ["swing_mace", "crush", "clash_heavy"], "bite": ["swing_bite", "maul", ""],
	"claw": ["swing_claw", "cut", ""], "sting": ["swing_sting", "stab", ""], "lash": ["swing_lash", "punch", ""], "touch": ["swing_touch", "", "ward_holds"],
	"gaze": ["swing_gaze", "", "ward_holds"]}
# ... of those who carry nothing that is known, by the way they strike
const BARE := {"swing": "sword", "thrust": "spear", "bash": "mace", "throw": "knife", "shoot": "bow"}
# What the body of a creature is made of, by its family; the armour of heroes comes first
const BODIES := {"undead": "on_bone", "puppet": "on_stone", "spirit": "on_ghost", "slime": "on_slime", "insect": "on_shell", "scale": "on_shell", "dragon": "on_shell",
	"outlaw": "on_mail"}
const ARMOURS := {"plate": "on_plate", "mail": "on_mail"}
const DEEP := {"tiny": 1.25, "small": 1.12, "large": 0.88, "huge": 0.76}      # how high the blows of the small and the big sound

# What spells sound like; those that are not named go by their kind, and then by their realm
const SPELLS := {"energy_blast": "fire_bolt", "prismic_missile": "fire_bolt", "psionic_fire": "fire_bolt", "fireball": "fire_ball", "fire_bomb": "fire_ball", "firestorm": "fire_storm",
	"nuclear_blast": "fire_storm", "lightning": "lightning", "blinding_flash": "flash", "dazzling_lights": "flash",
	"chilling_touch": "frost", "iceball": "ice_shards", "deepfreeze": "deep_freeze", "draining_cloud": "drain", "terror": "dread", "weaken": "hush", "slow": "hush",
	"paralyze": "frost", "haste": "quicken", "superman": "quicken",
	"poison": "gas", "shrill_sound": "shriek", "stink_bomb": "gas", "whirlwind": "gust", "noxious_fumes": "gas", "deadly_air": "choke", "deadly_poison": "choke",
	"asphyxiation": "choke", "silence": "hush", "missile_shield": "gust", "purify_air": "gust",
	"acid_splash": "acid", "acid_bomb": "acid", "blades": "steel_rain", "whipping_rocks": "rocks", "crush": "rocks", "web": "web", "itching_skin": "acid", "armormelt": "crumble",
	"armor_shield": "stone_skin", "armorplate": "stone_skin",
	"mental_attack": "mind_blast", "psionic_blast": "mind_blast", "mind_flay": "mind_blast", "sleep": "lull", "charm": "charm", "confusion": "daze", "hold_monsters": "hold",
	"spooks": "dread", "death": "doom",
	"make_wounds": "wounds", "magic_missile": "smite", "zap_undead": "smite", "word_of_death": "holy_word", "dispel_undead": "holy_word", "astral_gate": "holy_word",
	"death_wish": "doom", "anti_magic": "hold", "enchanted_blade": "bless", "blink": "quicken", "sunlight": "smite", "dispel": "undo"}
const KINDS := {"heal": "heal", "cure": "heal", "resurrect": "revive", "ward": "ward", "buff": "bless", "summon": "summon", "stamina": "refresh", "drain": "drain",
	"cloud": "gas", "condition": "daze", "kill": "doom", "purify": "gust", "utility": ""}
const REALMS := {"fire": "fire_bolt", "water": "frost", "air": "gust", "earth": "rocks", "mental": "mind_blast", "divine": "smite"}
const BREATHS := {"fire": "breath_fire", "water": "breath_ice", "air": "breath_air", "earth": "breath_earth", "mental": "cry", "divine": "breath_fire"}
# Everything else that happens: effect and loudness
const EVENTS := {"critical": ["critical", 1.0], "death": ["fall", 1.0], "heal": ["heal", 0.7], "cure": ["heal", 0.6], "resurrect": ["revive", 1.0], "buff": ["bless", 0.7],
	"cheat_death": ["revive", 0.8], "weak_spot": ["clash_blade", 0.6], "wound": ["wounds", 0.8], "poison": ["wounds", 0.5], "drain": ["drain", 0.8],
	"fizzle": ["fizzle", 1.0], "backfire": ["fire_ball", 0.8], "resist": ["ward_holds", 0.6], "immune": ["ward_holds", 0.6], "barrier": ["ward", 0.9], "companion": ["on_wood", 0.8],
	"companion_down": ["fall", 0.7], "summon": ["summon", 0.9], "lightning": ["lightning", 0.8], "use": ["drink", 0.8], "flee": ["step_soft", 1.5], "dispel": ["undo", 1.0],
	"undo": ["undo", 1.0], "tamed": ["heal", 0.8], "equip": ["take", 0.9], "lay": ["stone_skin", 0.7], "rally": ["bless", 0.7], "fury": ["cry", 0.6], "vanish": ["quicken", 0.6]}
const CRAFTS := {"smithing": "hammer", "leatherworking": "take", "brewing": "water", "enchanting": "cast", "scribe": "page"}
# notes of ``Delve``
const BELOW := {"alarm": "trap", "ascend": "stairs", "descend": "stairs", "stairs": "stairs", "boss_door": "gate", "chest": "chest", "trap": "trap", "disarmed": "secret", "drink": "drink",
	"gather": "gather", "loot": "coins", "item": "take", "light": "flame", "locked": "secret", "secret_found": "secret", "trap_found": "secret", "unlocked": "chest",
	"teleport": "cast", "portal": "cast", "fountain": "water", "fumble": "trap", "damage": "crush", "refilled": "water", "treasure": "coins", "wall": "step_soft"}

# by the kind of land: what always sounds by day, and what now and then by day and by night
const LANDS := {"forest": [{"forest": 1.0, "wind": 0.25}, ["bird", "bird", "bird", "crow"], ["owl", "owl", "far_howl"]],
	"jungle": [{"jungle": 1.0}, ["bird", "monkey", "bird", "frog"], ["frog", "monkey", "owl"]],
	"grassland": [{"wind": 0.5, "forest": 0.35}, ["bird", "bird", "crow"], ["owl", "far_howl"]],
	"hills": [{"wind": 0.7, "forest": 0.3}, ["bird", "crow"], ["far_howl", "owl"]],
	"wetland": [{"forest": 0.4, "river": 0.35}, ["frog", "frog", "bird"], ["frog", "frog", "frog", "owl"]],
	"mountain": [{"wind": 1.0}, ["crow"], ["far_howl"]], "desert": [{"wind": 0.9}, ["crow"], ["far_howl"]],
	"tundra": [{"wind": 1.0}, ["crow"], ["far_howl", "far_howl"]], "glacier": [{"wind": 1.2}, [], ["far_howl"]],
	"ocean": [{"sea": 0.8, "wind": 0.3}, ["gull"], []], "lake": [{"river": 0.4, "forest": 0.4}, ["bird", "frog"], ["frog", "owl"]]}
const CRICKETS := ["forest", "jungle", "grassland", "hills", "wetland", "lake"]

var game: Node
var _wait := 0.0
var _place := ""                        # the piece of the place the party is in ...
var _since := 0.0                       # ... and how long it has been out of it
var _chirp := 6.0                       # seconds until something calls
var _gold := -1
var _foot := 0
var _was_open := {}
static var _busy_until := 0.0            # when the last round of a fight has been heard
var _water := []                        # [column, sound of the water near it, loudness]


func _init(of: Node) -> void:
	game = of


## Called every frame.
func tick(delta: float) -> void:
	_chirp -= delta
	_wait -= delta
	if _wait > 0:
		return
	_wait = LOOK
	_pages()
	_music()
	_nature()


# ---------------------------------------------------------- the music ----
func _music() -> void:
	var s := Sounds.me()
	if Sounds.silent("Music"):
		return s.music("")
	var w: World = game.world
	if game._fight.visible and game._fight.battle:
		var b: Battle = game._fight.battle
		if b.state() != Battle.ONGOING:
			return s.music("")
		var seed_ := w.seed_value
		var fury := int(game._siege != null or game._hunted != null or (game._delve != null and game._delve.fight_pack != null and game._delve.fight_pack.kind == "boss"))
		var which: int = game._fights % 5                      # five of each kind in every world, so that they become familiar
		return s.music("fight %d %d" % [fury, which], func() -> Composer.Score: return Composer.battle([seed_, fury, which], fury))
	if game._creation.visible or game._front.visible or w == null or game.party == null:
		return s.music("beginning", func() -> Composer.Score: return Composer.town(["beginning"], "human", 2))
	if game._end.visible:
		return s.music("")
	if game._delve:
		var theme: String = game._delve.dungeon.theme
		return s.music("dungeon %d" % game._below.id, Composer.dungeon.bind([w.seed_value, game._below.id], theme))
	if game.land.depth and not game._in_city():
		var tile: int = game._tile()
		return s.music("cave", Composer.cave.bind([w.seed_value, tile]))
	var site: Records.Site = w.layout.site_in(game._tile())
	if site and (game._service.visible or game._among_people() or (site.lives() and Towns.tier_of(site) > 0 and game._in_city())):
		var night: bool = game._is_night() and not game._service.visible
		_place = "town %d %s" % [site.id, night]
		_since = 0.0
		var size := {"city": 3, "town": 2}.get(site.rank, 1) as int
		return s.music(_place, Composer.town.bind([w.seed_value, site.id], Composer.style_of(site.race, Towns.people_of(site.race)), size, night))
	_since += LOOK
	if s.piece != _place or _since > LINGER:
		s.music("")


# ------------------------------------------------------------- nature ----
func _nature() -> void:
	var s := Sounds.me()
	if game.world == null or game._life == null or game._front.visible or game._creation.visible or game._end.visible:
		return s.nature({})
	if game._fight.visible:
		return s.nature({"wind": 0.25} if game._delve == null and game.land.depth == 0 else {"deep": 0.4})
	if game._delve:
		if _chirp < 0:
			_call(["drip", "drip", "far_moan"], 9, 22)
		return s.nature({"deep": 0.8})
	if game._curtain.visible and game._curtain_text.text.begins_with("The party makes camp") or game._curtain_text.text.begins_with("The party sleeps") and game._curtain.visible:
		return s.nature({"fire": 1.0, "night": 0.6})
	if game.land.depth:
		var city: bool = game._in_city()
		if _chirp < 0 and not city:
			_call(["drip"], 2, 8)
		return s.nature({"deep": 0.5, "town": 1.0} if city else {"deep": 1.0})
	var key: String = Biomes.KEYS[game.world.f.biome[game._tile()]]
	var land: String = "jungle" if key == "jungle" or key == "mangrove" else Biomes.CATEGORY[game.world.f.biome[game._tile()]]
	var is_night: bool = game._is_night()
	var row: Array = LANDS[land]
	var all := {}
	for name: String in row[0]:
		if not is_night or name not in ["forest", "jungle"]:
			all[name] = row[0][name]
	if is_night and land in CRICKETS:
		all["night"] = 1.0
	var inside: bool = game._house != null or game._service.visible or game._craft.visible
	var people: bool = game._among_people()
	if people and not is_night:
		all["town"] = 1.0
	var near := _near_water()
	if near:
		all[near[1]] = maxf(all.get(near[1], 0.0), near[2])
	for name: String in all:
		all[name] *= 0.35 if inside else 0.6 if people and name != "town" else 1.0
	s.nature(all)
	if _chirp < 0 and not inside and not game._curtain.visible and not game.map.visible:
		var callers: Array = row[2 if is_night else 1].duplicate()
		if people:
			callers = ["dog"] if is_night else ["rooster", "dog", "bird"] if game.minutes % 1440 < 600 else ["dog", "bird", "bird"]
		elif near and near[1] == "sea" and not is_night:
			callers.append_array(["gull", "gull"])
		_call(callers, 7, 20)


## The water within some steps: [column, "sea" or "river", loudness], or nothing.
func _near_water() -> Array:
	var here: Vector2i = game.land.party
	if _water and _water[0] == here:
		return _water if _water[2] > 0 else []
	_water = [here, "river", 0.0]
	for r: int in [2, 5, 9, 14]:
		for k in range(8):
			var col: Array = game.land.column(here + Vector2i((Vector2.from_angle(k * TAU / 8) * r).round()))
			if col and col[0].wet[col[1]]:
				var tile: int = col[0].tiles[col[1]]
				var sea: bool = game.world.f.ocean[tile]
				_water = [here, "sea" if sea else "river", (1.1 if sea else 0.8) * (1.0 - r / 18.0)]
				return _water
	return []


func _call(callers: Array, soon: float, late: float) -> void:
	_chirp = randf_range(soon, late)
	if callers.is_empty():
		return
	var who: String = callers.pick_random()
	if who == "far_moan":
		return Sounds.play("moan", 0.12, 0.7)
	Sounds.play(who, randf_range(0.4, 1.0))


# ----------------------------------------------------- what happens ----
## Pages that open, and gold that changes hands.
func _pages() -> void:
	for row: Array in [[game._scroll, "page"], [game._service, "door"], [game._heroes, ""], [game.map, "page"]]:
		var open: bool = row[0].is_open() if row[0] == game._heroes else row[0].visible
		if open and not _was_open.get(row[0], false):
			Sounds.play(row[1] if row[1] else "page")
		_was_open[row[0]] = open
	var gold := Purse.total(game.party) if game.party else -1
	if gold != _gold and _gold >= 0 and gold >= 0 and (game._service.visible or gold > _gold):
		Sounds.play("coins")
	_gold = gold


## A step of the party over land. Every other one is heard.
func step() -> void:
	_foot += 1
	if _foot % 2 == 0:
		Sounds.play(_underfoot())


func _underfoot() -> String:
	if game._house:
		return "step_wood"
	if game.land.depth:
		return "step_stone"
	var land: String = Biomes.CATEGORY[game.world.f.biome[game._tile()]]
	var st: Layout.Structure = game._stands(game.land.party)
	return "step_soft" if st else {"tundra": "step_snow", "glacier": "step_snow", "mountain": "step_stone", "desert": "step_soft"}.get(land, "step_grass")


## What happened in a dungeon, or just a step when nothing did.
func below(notes: Array, moved: bool) -> void:
	for n: Dictionary in notes:
		if n.kind == "gather" and n.get("items", []).is_empty():
			continue
		if BELOW.has(n.kind):
			return Sounds.play(BELOW[n.kind])
	if moved:
		Sounds.play("step_stone", 1.3)


## The voices of those who come.
static func encounter(b: Battle) -> void:
	Sounds.play("critical", 0.5)
	var after := 0.35
	for g: Dictionary in b.groups().slice(0, 3):
		var t: Dictionary = g.members[0].template
		var family: String = Knowing.family_of(t.key, t.kinds).key
		if family == "wolf" and after < 0.5:
			Sounds.play("howl", 0.8, 1.0, after)
		elif VOICES.has(family):
			Sounds.play(VOICES[family][0], 0.9, VOICES[family][1], after)
		after += 0.8


## The blows and spells of a round, one after the other. A round that begins while the last one is still heard waits for it.
static func round_of(events: Array) -> void:
	var now := Time.get_ticks_msec() / 1000.0
	var from := clampf(_busy_until - now, 0, 1.5)
	var at := from
	var told := {}                                          # what has been heard once and is not heard for every target
	for e: FightEvent in events:
		if at - from > LONGEST:
			break
		at += _let_hear(e, at, told)
	_busy_until = now + at


## Lets one event be heard ``at`` seconds from now. Returns how long the next one waits.
static func _let_hear(e: FightEvent, at: float, told: Dictionary) -> float:
	match e.kind:
		"hit", "miss", "glance":
			return _blow(e, at, told)
		"cast":
			var s: Dictionary = Rules.entry("spells", e.detail)
			told[e.detail] = true
			Sounds.play("cast_" + s.realm, 0.8, 1.0, at)
			var does := spell(s)
			if does == "":
				return WORK
			var wide: bool = s.target in ["all", "party", "cloud"]
			Sounds.play(does, 1.1 if wide else 0.95, 0.9 if wide else 1.0, at + WORK)
			if s.kind == "heal" or s.kind == "drain":
				told["heal"] = true
			for kind: String in ["buff", "summon", "cure", "resurrect"]:
				told[kind] = true
			return WORK + 0.5
		"spell_damage":                                     # without a cast before it, a cloud that has hung there since
			if told.has(e.detail):
				return 0.0
			told[e.detail] = true
			Sounds.play(SPELLS.get(e.detail, "gas"), 0.6, 1.0, at)
			return STAGGER
		"breath":
			told["breath"] = true
			Sounds.play(BREATHS.get(e.detail, "cry"), 1.0, _deep(e.actor), at)
			return 0.8
		"death", "critical", "weak_spot", "wound":          # comes with the blow before it
			if told.has(e.kind) and e.kind == "death" and at < told.death + 0.2:
				return 0.0
			told[e.kind] = at
			Sounds.play(EVENTS[e.kind][0], EVENTS[e.kind][1], _deep(e.target), maxf(0, at - STAGGER + STRIKE + (0.16 if e.kind == "death" else 0.02)))
			return 0.12
	if not EVENTS.has(e.kind) or told.has(e.kind):
		return 0.0
	told[e.kind] = true
	Sounds.play(EVENTS[e.kind][0], EVENTS[e.kind][1], 1.0, at)
	return STAGGER


## The weapon in the air, what it does, and what it meets.
static func _blow(e: FightEvent, at: float, told: Dictionary) -> float:
	if e.detail == "breath":
		if e.kind == "hit" and not told.has("breath"):
			told["breath"] = true
			Sounds.play("breath_fire", 0.8, 1.0, at)
		return 0.0
	var arm: Array = ARMS[weapon_of(e.actor, e.detail)] if e.detail != "image" and e.detail != "pulled" else ["swing_fist", "", ""]
	var deep := _deep(e.actor)
	var lands := at + (0.42 if arm[0] == "shot_sling" else 0.17 if arm[0].begins_with("shot_") or arm[0] == "swing_lash" else STRIKE + 0.06 if arm[0] == "swing_axe" else STRIKE)
	Sounds.play(arm[0], 1.0, deep, at)
	match e.kind:
		"hit":
			if arm[1]:                                      # hard ones a little louder
				Sounds.play(arm[1], clampf(0.7 + 1.2 * e.amount / maxf(e.target.max_hp, 1), 0.7, 1.1), deep, lands)
			var on := body_of(e.target)
			if on:
				Sounds.play(on, 0.8, 1.0, lands + 0.008)
		"glance":
			var on := body_of(e.target)
			var held: Variant = e.target.equipment.get("offhand") if e.target is Hero else null
			Sounds.play("clash_shield" if held and held.kind == "shield" else arm[2] if arm[2] else on if on else "clash_wood", 1.0, 1.0, lands)
		"miss":
			if e.detail == "image":
				Sounds.play("on_ghost", 0.8, 1.0, lands)
	return STAGGER + lands - at - STRIKE


## Which of ``ARMS`` somebody strikes with.
static func weapon_of(a: Actor, mode: String) -> String:
	if a is Hero:
		for slot: String in ["weapon", "offhand"]:
			var it: Variant = a.equipment.get(slot)
			if it and it.kind == "weapon" and mode in it.modes:
				return _arm(it, mode)
	return BARE.get(mode, mode if ARMS.has(mode) else "melee")


static func _arm(it: Dictionary, mode: String) -> String:
	var key: String = it.key
	match it.skill:
		"wand_dagger":
			return "knife" if mode == "throw" else "dagger"
		"sword":
			return "sword" if mode == "swing" else "estoc"
		"axe":
			return "thrown_axe" if mode == "throw" else "axe"
		"mace_flail":
			return "flail" if "flail" in key else "mace"
		"pole_staff":
			if "staff" in key or key.trim_suffix("_plus" + key.right(1)) == "bo":
				return "staff"
			return "javelin" if mode == "throw" else "glaive" if mode == "swing" else "spear"
		"bow", "firearms":
			return "crossbow" if "crossbow" in key or "arbalest" in key or it.skill == "firearms" else "bow"
		"throwing":
			return "javelin" if "javelin" in key else "knife"
	return "sling" if it.skill == "sling" else BARE.get(mode, "melee")


## What a blow meets beside flesh, "" for nothing.
static func body_of(t: Actor) -> String:
	if t is Hero:
		var worn: Variant = t.equipment.get("torso")
		return ARMOURS.get(worn.armor, "") if worn else ""
	var family: String = Knowing.family_of(t.template.key, t.template.kinds).key
	if family == "undead" and ["ghost", "wraith", "spirit", "shade", "spectre", "banshee", "phantom"].any(func(k: String) -> bool: return k in t.template.key):
		return "on_ghost"
	return BODIES.get(family, "")


static func _deep(a: Actor) -> float:
	return DEEP.get(a.template.size, 1.0) if a is Monster else 1.0


## The effect of a spell, "" when only its gathering is heard.
static func spell(s: Dictionary) -> String:
	return SPELLS.get(s.key, KINDS.get(s.kind, REALMS.get(s.realm, "smite")))


# -------------------------------------------------------- the volumes ----
## The page with the volumes.
func page() -> void:
	game._still()
	game._scroll.tell("Music and sounds", ["Music and sounds each have a volume of their own."] + rows(), 460)


## The volumes, for this page and the main menu.
func rows() -> Array:
	var parts := Sounds.BUSES.map(_row)
	if OS.has_feature("web"):
		parts.append(InkTheme.label("An iPad or iPhone in silent mode plays nothing in the browser.", 17, InkTheme.TEXT, true))
	return parts


func _row(bus: String) -> Control:
	var line := InkTheme.flow(8)
	var name := InkTheme.label("Music" if bus == "Music" else "Sounds", 17)
	name.custom_minimum_size.x = 74
	line.add_child(name)
	var now := InkTheme.label("", 17)
	now.custom_minimum_size.x = 54
	now.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	var mute := InkTheme.button("Mute", func() -> void: pass, true)
	var show := func() -> void:
		now.text = "off" if Sounds.silent(bus) else "%d %%" % roundi(Sounds.volumes[bus] * 100)
		mute.set_pressed_no_signal(Sounds.muted[bus])
		Sounds.level()
		game._keep_settings()
	var turn := func(by: float) -> void:
		Sounds.volumes[bus] = clampf(snappedf(Sounds.volumes[bus] + by, 0.1), 0, 1)
		Sounds.muted[bus] = false
		show.call()
		if bus == "Effects":
			Sounds.play("clash_blade", 1.5)
	line.add_child(InkTheme.button("-", turn.bind(-0.1), true))
	line.add_child(now)
	line.add_child(InkTheme.button("+", turn.bind(0.1), true))
	mute.toggle_mode = true
	mute.toggled.connect(func(on: bool) -> void:
		Sounds.muted[bus] = on
		show.call())
	line.add_child(mute)
	show.call()
	return line
