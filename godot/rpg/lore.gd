class_name Lore
extends RefCounted
## What a hero can tell about a creature: what everybody sees, and what this one has learnt, see ``Knowing``. New in the Godot game.
##
## Without knowledge there are only words: stronger than one of the party, far more life. With the family come the level, how its kin fights and how much
## life it has within a range that grows narrower. What is special about it, such as poison, magic or what never harms it, only those tell who have
## inspected or beaten that very kind. The exact numbers are for full mastery.

## Fact -> [points of the family, points of the kind], either is enough.
const NEEDS := {"level_about": [8, 5], "blows": [15, 5], "wounds": [15, 8], "life_rough": [25, 12], "level": [30, 15], "magic": [40, 20], "body": [50, 25], "life_near": [55, 30],
	"numbers": [75, 45], "life_close": [90, 60], "special": [1000, 20], "never": [1000, 40], "life_exact": [1000, 100]}
const AFAR := ["level_about", "level"]                      # what can be told from far away
const SPREAD := {"life_rough": 0.5, "life_near": 0.25, "life_close": 0.1}
const DIRE := 3                         # levels a dire animal is worth more, measured by ``tests/dire_fights.gd``
const ELDER := 3                     # levels above the usual one of its kind at which it stands out

const TEMPERS := {"hostile": "It attacks whoever comes near.", "shy": "It runs from people."}
const MOODS := {Life.CHASE: "It is after the party.", Life.FLEE: "It is running away.", Life.GRAZE: "It is grazing.", Life.HUNT: "It is hunting.", Life.REST: "It is resting."}
const FOOD := {"grazer": " that lives on grass and leaves", "hunter": " that lives on what it catches"}
const HOURS := {"day": ", awake by day", "night": ", awake by night"}


## How many columns away a hero can still inspect.
static func reach(h: Hero) -> int:
	return mini(10, 2 + h.level / 6 + (h.skill(Knowing.SKILL) if Knowing.learns(h) else 0) / 20)


## The facts a hero knows about a kind, as the keys of a dictionary.
static func facts(h: Hero, key: String, kinds: Array, close: bool = true) -> Dictionary:
	var k := [Knowing.of_family(h, Knowing.family_of(key, kinds)), Knowing.of_kind(h, key)]
	var out := {}
	for f: String in NEEDS:
		if (close or f in AFAR) and (k[0] >= NEEDS[f][0] or k[1] >= NEEDS[f][1]):
			out[f] = true
	return out


## Its name. What has steeped it shows to everybody.
static func called(c: Variant) -> String:
	return "%s %s" % [c.aspect, c.species.name] if c.aspect else c.species.name


## How many levels stronger than its own something fights: dire animals, and what dwells on the hard floors of a dungeon. ``t``: its stat block, or {}.
static func beyond(species: Dictionary, t: Dictionary = {}) -> int:
	return (DIRE if species.has("dire") else 0) + t.get("beyond", 0)


static func strength(level: int, of_party: float) -> String:
	var gap := level - roundi(of_party)
	return "far stronger than the party, keep away" if gap >= 5 else "stronger than one of the party" if gap >= 2 else "about as strong as one of the party" if gap >= -2 else "weaker than one of the party"


## "level 7", "level 5 to 9" or "stronger".
static func level_words(level: int, known: Dictionary, of_party: float, more: int = 0) -> String:
	if known.has("level"):
		return "level %d" % level + (", fights like %d" % (level + more) if more else "")
	if known.has("level_about"):
		var from := maxi(1, level - 1 - level % 3)           # so that the middle does not give it away
		return "level %d to %d" % [from, from + 4 + level / 10]
	return strength(level + more, of_party).get_slice(",", 0).replace(" than one of the party", "").replace(" than the party", "").replace(" as one of the party", "")


static func life_words(life: float, beside: float, whom: String) -> String:
	var r := life / maxf(1, beside)
	return "Far less life than %s" % whom if r < 0.4 else "Less life than %s" % whom if r < 0.8 else "About as much life as %s" % whom if r <= 1.25 \
		else "More life than %s" % whom if r <= 2.2 else "Far more life than %s" % whom if r <= 5 else "Many times the life of %s" % whom


## A range around a number. Where in it the number lies differs from kind to kind.
static func span(n: float, wide: float, key: String) -> String:
	var at := (absi(key.hash()) % 61 + 20) / 100.0
	var step := 1 if n < 15 else 5 if n < 200 else 10 if n < 1000 else 50
	var low := maxi(1, int(floorf(n * (1 - wide * 2 * at) / step)) * step)
	return "%d to %d hit points" % [low, maxi(low + 1, int(ceilf(n * (1 + wide * 2 * (1 - at)) / step)) * step)]


static func wounds(hurt: float) -> String:
	return "It is unhurt." if hurt < 0.03 else "It has a few scratches." if hurt < 0.25 else "It is wounded." if hurt < 0.5 else "It is badly wounded." if hurt < 0.8 else "It is close to death."


static func _life(t: Dictionary, known: Dictionary, foes: Array, beside: Array) -> String:
	if foes and known.has("life_exact"):
		return "Hit points: " + ", ".join(foes.map(func(m: Actor) -> String: return "%d of %d" % [m.hp, m.max_hp])) + "."
	var mean := Rules.mean(t.hp)
	if foes:
		mean = 0.0
		for m: Actor in foes:
			mean += m.max_hp / float(foes.size())
	if known.has("life_exact"):
		return "About %d hit points." % roundi(mean)
	for f: String in ["life_close", "life_near", "life_rough"]:
		if known.has(f):
			return span(mean, SPREAD[f], t.key) + (" each." if foes.size() > 1 else ".")
	return life_words(mean, beside[0], beside[1]) + "."


static func _step(n: int, words: Array, steps: Array) -> String:
	for i in range(steps.size()):
		if n < steps[i]:
			return words[i]
	return words[-1]


## Parts for a scroll. ``c``: something with species, level, aspect and hurt. ``foes``: the monsters of a group in a fight. ``whom``: the hero who looks.
static func tells(c: Variant, known: Dictionary, party: Party, whom: Hero, mood: int = -1, foes: Array = []) -> Array:
	var sp: Dictionary = c.species
	var out := [Words.upper(sp.about if sp.about else Words.a(sp.kind.replace("_", " ")) + FOOD.get(sp.diet, "") + HOURS.get(sp.active, "")) + "."]
	if sp.has("dire"):
		out.append("A dire beast: larger and stronger than its kin. " + {"dark": "It sees in total darkness.", "low": "A glimmer is enough for its eyes."}[sp.sight])
	out.append(("%s %s" % [TEMPERS.get(sp.temper, "It leaves people alone."), MOODS.get(mood, "")]).strip_edges())
	var more := beyond(sp, foes[0].template if foes else {})
	var level := Words.upper(strength(c.level + more, party.level())) + "."
	if known.has("level") and c.level - int(sp.level) >= ELDER:
		level += " A mighty one: its kind is usually level %d." % sp.level
	out.append([Words.upper(level_words(c.level, known, party.level(), more)) if known.has("level_about") else "Strength", level])
	var t: Dictionary = foes[0].template if foes else Monster.template_of(sp, c.level, c.aspect)
	var beside := [whom.max_hp, whom.name]
	out.append(["Life", _life(t, known, foes, beside) + (" " + wounds(c.hurt) if foes.is_empty() and known.has("wounds") and c.hurt > 0.02 else "")])
	if c.aspect:
		if known.has("magic"):
			for a: Dictionary in Tables.of("fauna").aspects:
				if a.key == c.aspect:
					out.append([Words.upper(a.key), Words.upper(a.about) + "."])
		else:
			out.append([Words.upper(c.aspect), "Its colour shows that something has steeped it. What that does, %s cannot tell." % whom.name])
	if known.has("magic"):
		var holds := []
		var fears := []
		for r: String in Rules.REALMS:
			if t.resist[r] < 0:
				fears.append(r)
			elif t.resist[r] >= 25:
				holds.append("%s %d %%" % [r, mini(100, t.resist[r])] if known.has("numbers") else r)
		out.append(["Magic", ("Weak to %s. " % Words.listing(fears) if fears else "") + ("Withstands %s." % Words.listing(holds) if holds else "It has no guard against magic.")])
	if known.has("numbers"):
		out.append(["Body", "Armour class %d, lower is harder to hit. Speed %d." % [t.ac, t.speed]])
	elif known.has("body"):
		out.append(["Body", "%s to hit, and %s." % [_step(-t.ac, ["Easy", "Not hard", "Hard", "Very hard"], [-7, -3, 2]), _step(t.speed, ["slow", "no faster than most", "quick", "very quick"], [8, 12, 16])]])
	if known.has("blows"):
		out.append(["Attacks", Words.upper("; ".join(t.attacks.filter(func(b: Dictionary) -> bool: return not b.has("cry") and (not b.area or known.has("special"))).map(func(b: Dictionary) -> String:
			return b.mode + (" x%d, %s damage" % [b.attacks, Rules.dice_text(b.dice)] if known.has("numbers") else ""))) + ".")])
	if known.has("special"):
		var arts := [t.art] if t.has("art") else []
		for b: Dictionary in t.attacks:
			if b.has("cry"):
				continue
			if b.area:
				arts.append("Its breath hits everybody.")
			if b.condition and (not t.has("art") or known.has("numbers")):
				arts.append("Its %s can leave one %s%s." % [b.mode, b.condition, " (%d %%)" % b.chance if known.has("numbers") else ""])
		if t.spells:
			arts.append("It casts %s." % Words.listing(t.spells.map(func(k: String) -> String: return Rules.entry("spells", k).name)))
		if t.has("ward"):
			arts.append("It raises a barrier with a talisman." if t.ward == "talisman" else "It lays a formation that closes to a barrier.")
		if t.regeneration:
			arts.append("Its wounds close by themselves.")
		out.append(["Special", " ".join(arts) if arts else "Nothing out of the ordinary."])
	if known.has("never") and t.immune:
		out.append(["Never", Words.upper(", ".join(t.immune)) + "."])
	out.append(InkTheme.label(_expert(whom, sp, t), 14, InkTheme.DIM, true))
	return out


## How well the hero who looks knows it, and how to learn more.
static func _expert(h: Hero, sp: Dictionary, t: Dictionary) -> String:
	if not Knowing.learns(h):
		return "%s cannot tell more about it." % h.name
	var f := Knowing.family_of(sp.key, t.kinds)
	var top := Knowing.ceiling(h)
	var a := int(Knowing.of_family(h, f))
	var b := int(Knowing.of_kind(h, sp.key))
	var text := "%s knows: %s %d, this kind %d, of %d at this tier of Inspect." % [h.name, f.name, a, b, top]
	if b >= 100:
		return text + " There is nothing left to learn."
	return text + (" More takes the next tier." if a >= top and b >= top else " %s learns by inspecting, and everybody by defeating them." % h.name)
