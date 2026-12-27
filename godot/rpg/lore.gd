class_name Lore
extends RefCounted
## What the party can tell about a creature. New in the Godot game; the Python game has no such rule.
##
## Its best eye counts: the level of a hero and a tenth of its mythology, "recognising monsters and their weaknesses". From afar the party looks,
## near by it inspects, and in a fight somebody may give up a turn to study a group, which tells everything.
##
## Depth of knowledge: 0 what it is and does, 1 its level, 2 its element and wounds, 3 what it withstands and fears, 4 life, armour and blows, 5 all.

const LOOK := 0
const INSPECT := 2
const ALL := 5
const EYE_PER_STEP := 6              # a better eye by this much sees one step deeper
const ABOVE := 6                     # a creature this far above the eye keeps one step to itself
const ELDER := 3                     # levels above the usual one of its kind at which it stands out

const TEMPERS := {"hostile": "It attacks whoever comes near.", "shy": "It runs from people."}
const MOODS := {Life.CHASE: "It is after the party.", Life.FLEE: "It is running away.", Life.GRAZE: "It is grazing.", Life.HUNT: "It is hunting.", Life.REST: "It is resting."}
const FOOD := {"grazer": " that lives on grass and leaves", "hunter": " that lives on what it catches"}
const HOURS := {"day": ", awake by day", "night": ", awake by night"}


static func eye(party: Party) -> int:
	var best := 1
	for h in party.members:
		if h.alive():
			best = maxi(best, h.level + h.skill("mythology") / 10)
	return best


## How many columns away the party can still inspect.
static func reach(eye_: int) -> int:
	return mini(10, 2 + eye_ / 3)


static func depth(eye_: int, level: int, close: bool, studied: bool = false) -> int:
	if studied:
		return ALL
	var d := (INSPECT if close else LOOK) + eye_ / EYE_PER_STEP - int(level > eye_ + ABOVE)
	return clampi(d, 1, ALL) if close else clampi(d, 0, 3)


## Its name as far as the party knows it.
static func called(c: Variant, deep: int) -> String:
	return "%s %s" % [c.aspect, c.species.name] if c.aspect and deep >= 2 else c.species.name


static func strength(level: int, of_party: float) -> String:
	var gap := level - roundi(of_party)
	return "far stronger than the party, keep away" if gap >= 5 else "stronger than one of the party" if gap >= 2 else "about as strong as one of the party" if gap >= -2 else "weaker than one of the party"


## Parts for a scroll. ``c``: something with species, level, aspect and hurt. ``foes``: the monsters of a group in a fight.
static func tells(c: Variant, deep: int, party: Party, mood: int = -1, foes: Array = []) -> Array:
	var sp: Dictionary = c.species
	var out := [Words.upper(sp.about if sp.about else Words.a(sp.kind.replace("_", " ")) + FOOD.get(sp.diet, "") + HOURS.get(sp.active, "")) + "."]
	out.append("%s %s" % [TEMPERS.get(sp.temper, "It leaves people alone."), MOODS.get(mood, "")])
	var level := Words.upper(strength(c.level, party.level())) + "."
	if deep >= 1:
		var above: int = c.level - sp.level
		if above >= ELDER:
			level += " A mighty one: its kind is usually level %d." % sp.level
	out.append(["Level %d" % c.level if deep >= 1 else "Strength", level])
	if deep >= 2:
		if c.aspect:
			for a: Dictionary in Tables.of("fauna").aspects:
				if a.key == c.aspect:
					out.append([Words.upper(a.key), Words.upper(a.about) + "."])
		if c.hurt > 0.02 and foes.is_empty():
			out.append(["Wounds", "It has lost %d %% of its life." % roundi(c.hurt * 100)])
	elif c.aspect:
		out.append("Its colour is strange. Something has steeped it.")
	var t := Monster.template_of(sp, c.level, c.aspect)
	if deep >= 3:
		var holds := []
		var fears := []
		for r: String in Rules.REALMS:
			if t.resist[r] < 0:
				fears.append(r)
			elif t.resist[r] >= 25:
				holds.append("%s %d %%" % [r, mini(100, t.resist[r])])
		out.append(["Magic", ("Weak to %s. " % Words.listing(fears) if fears else "") + ("Withstands %s." % ", ".join(holds) if holds else "No magic is lost on it.")])
	if deep >= 4:
		var life := "About %d hit points" % roundi(Rules.mean(t.hp))
		if foes and deep >= ALL:
			life = "Hit points: " + ", ".join(foes.map(func(m: Actor) -> String: return "%d of %d" % [m.hp, m.max_hp]))
		out.append(["Body", "%s. Armour class %d, lower is harder to hit. Speed %d." % [life, t.ac, t.speed]])
		out.append(["Attacks", "; ".join(t.attacks.map(func(b: Dictionary) -> String:
			return "%s%s, %s damage%s%s" % [b.mode, " x%d" % b.attacks if b.attacks > 1 else "", Rules.dice_text(b.dice), " to all" if b.area else "",
				", %d %% %s" % [b.chance, b.condition] if deep >= ALL and b.condition else ""])) + "."])
	if deep >= ALL:
		if t.spells:
			out.append(["Spells", ", ".join(t.spells.map(func(k: String) -> String: return Rules.entry("spells", k).name)) + "."])
		if t.immune:
			out.append(["Never", ", ".join(t.immune) + "."])
		if t.regeneration:
			out.append(["Wounds", "They close by themselves."])
	else:
		out.append(InkTheme.label(["Closer, or with more experience, the party would know more.", "With a higher level or more mythology the party would know more."][int(deep >= 2)], 14, InkTheme.DIM, true))
	return out
