class_name Companion
extends RefCounted
## What spirit beasts and familiars have in common. Only in the Godot game.
##
## They are bound to the soul of a hero, see ``Bonds`` for how many. They take no place in the party, have no turn and never attack by themselves: the
## player gives each a task, and it does that for its hero a few times a round. Beasts are of this world and answer blows, familiars are called from other planes and
## answer magic. The bond has seven levels. It is fed with a tenth of the experience of its hero, like a treasure, and then raised with essence and a ritual.
## One that is beaten does not die. It rests in the soul for days, from the fourth level of the bond on it also needs medicine.

const TASKS := {"guard": ["Guard", "takes part of a blow at %s on itself"], "dodge": ["Help dodge", "pulls %s out of the way of blows"],
	"counter": ["Counterattack", "strikes back at whoever strikes %s"],
	"ward": ["Ward", "takes part of the magic that hits %s on itself"], "focus": ["Focus", "makes the spells of %s stronger"],
	"spring": ["Spring", "gives back part of what a spell costs %s"]}
const BEASTS := ["guard", "dodge", "counter"]
const FAMILIARS := ["ward", "focus", "spring"]
const BEST := {"wolf": "counter", "tiger": "counter", "fox": "dodge", "tortoise": "guard", "serpent": "counter", "ape": "guard", "crane": "dodge", "crow": "dodge",
	"peng": "dodge", "qilin": "guard", "phoenix": "guard", "dragon": "counter",
	"salamander": "focus", "undine": "spring", "sylph": "spring", "earth_sprite": "ward", "dream_cat": "ward", "star_spark": "focus"}
const TIMES := [1, 1, 1, 2, 2, 2, 3]    # a round, by the level of the bond
const SHARE := [50, 70]                 # percent of a blow or spell it takes for its hero; the second number is for what it is best at
const LEAP := [30, 45]                  # percent chance to pull its hero away, more with every level of the bond
const LEAP_MORE := 3
const BITE := [100, 150]                # percent of one of its blows
const FOCUS := [15, 25]                 # percent more damage and healing, and more with every level of the bond
const FOCUS_MORE := 3
const SPRING := [25, 40]                # percent of the price of a spell
const SPRING_MORE := 4
const WEAR := 0.25                      # of a blow at its hero, when it was in the way without guarding; of its life for a focus or spring a twelfth
const EFFORT := 12
const DAYS := [1, 2, 3, 4, 5, 6, 7]     # in the soul after a defeat
const MEDICINE := {4: "heavy_heal_potion", 5: "superior_heal_potion", 6: "supreme_heal_potion", 7: "elixir_of_life"}
const HEALS_IN := 720                   # minutes until all its wounds are closed
const SLOWER := 10                      # times, for one that is too strong for a hero with a broken foundation
const LONGER := 3                       # times the days in the soul
const TAKES := 0.1                      # of the experience of its hero, less when the soul carries more bonds
const TOP := 7


## The companions of an actor that are there and awake.
static func awake(a: Actor) -> Array:
	if not Ranks.on or not a is Hero or a.companions.is_empty() or not a.alive():
		return []
	return a.companions.filter(func(c: Beast) -> bool: return c.rests == 0)


## Too strong for a hero whose foundation was broken: until the hero is back in that realm it only stands before its hero, and recovers slowly.
static func beyond(c: Beast, h: Hero) -> bool:
	return h.broken > 0 and Realms.at(maxi(c.level, Rules.table("growth")[c.soul - 1])) > h.realm


static func tasks(c: Beast) -> Array:
	return FAMILIARS if c is Familiar else BEASTS


static func best(c: Beast) -> String:
	return BEST[c.blood]


static func _of(c: Beast, table: Array) -> int:
	return table[int(c.task == best(c))]


static func give(h: Hero, c: Beast) -> void:
	h.companions.append(c)
	c.master = h.name
	if c.task == "":
		c.task = best(c)
	keep_up(h)


## They grow with their hero.
static func keep_up(h: Hero) -> void:
	for c: Beast in h.companions:
		if c.level < h.level:
			c.rise_to(h.level)


## "takes 70 % of a blow at Bram on itself, twice a round"
static func words(c: Beast, h: Hero, task: String = "") -> String:
	if (task if task else c.task) == Bonds.BACK:
		return "Keeps out of the fight and takes no wounds."
	var was: String = c.task
	c.task = task if task else was
	var n: int = TIMES[c.soul - 1]
	var often := ["once", "twice", "three times"][n - 1] as String
	var out := ""
	match c.task:
		"guard":
			out = "Takes %d %% of a blow at %s on itself, %s a round." % [_of(c, SHARE), h.name, often]
		"dodge":
			out = "Pulls %s out of the way of a blow that would hit, chance %d %%, %s a round." % [h.name, leap(c), often]
		"counter":
			out = "Strikes back when %s is struck at hand to hand, with %d %% of its strength, %s a round." % [h.name, _of(c, BITE), often]
		"ward":
			out = "Takes %d %% of the magic that hits %s on itself, %s a round." % [_of(c, SHARE), h.name, often]
		"focus":
			out = "Spells of %s do and heal %d %% more, %s a round. That tires it." % [h.name, focus_more(c), often]
		"spring":
			out = "Gives back %d %% of what a spell costs %s, %s a round. That tires it." % [spring_back(c), h.name, often]
	if c.task == best(c):
		out += " It is best at this."
	c.task = was
	return out


static func leap(c: Beast) -> int:
	return mini(80, _of(c, LEAP) + LEAP_MORE * c.soul + c.body_mod("initiative"))


static func focus_more(c: Beast) -> int:
	return _of(c, FOCUS) + FOCUS_MORE * c.soul


static func spring_back(c: Beast) -> int:
	return _of(c, SPRING) + SPRING_MORE * c.soul


# -------------------------------------------------------------- fight ----
static func new_round(h: Hero) -> void:
	h.warded.clear()
	for c: Beast in h.companions:
		c.left = TIMES[c.soul - 1]


## The one that is free to do this task for its hero now, the least hurt of several, or null.
static func free_for(a: Actor, task: String) -> Beast:
	var there := awake(a).filter(func(c: Beast) -> bool: return c.task == task and c.left > 0)
	return null if there.is_empty() else Records.smallest(there, func(c: Beast) -> float: return -c.hp / float(c.max_hp))


## The same, and that is one time less this round.
static func ready(a: Actor, task: String) -> Beast:
	var c := free_for(a, task)
	if c:
		c.left -= 1
	return c


## Wounds it. True when it goes to rest in the soul.
static func hurt(c: Beast, h: Hero, dmg: int, ev: Array) -> void:
	c.hp -= maxi(0, dmg)
	if c.hp > 0:
		return
	c.hp = 1
	var days: int = DAYS[c.soul - 1] * (LONGER if beyond(c, h) else 1)
	c.rests = days * 1440
	c.healing = MEDICINE.has(c.soul)
	ev.append(FightEvent.new("companion_down", h, null, 0, "%s is beaten and sinks into the soul of %s. It rests for %s." % [c.name, h.name, Words.count(days, "day")]))


## What is left of a blow or a spell for the hero, when its companion takes a part.
static func share(h: Actor, dmg: int, task: String, ev: Array) -> int:
	var c := ready(h, task) if dmg > 1 else null
	if c == null:
		return dmg
	var part := dmg * _of(c, SHARE) / 100
	var felt := maxi(1, part * (100 - c.body_mod("physical" if task == "guard" else "resist_all")) / 100)
	ev.append(FightEvent.new("companion", h, h, felt, "%s throws itself before %s and takes %d." % [c.name, h.name, felt]))
	hurt(c, h, felt, ev)
	return dmg - part


## How much stronger a spell gets. Asked once for each spell.
static func focus(h: Actor, ev: Array) -> float:
	var c := ready(h, "focus")
	if c == null:
		return 1.0
	ev.append(FightEvent.new("companion", h, null, 0, "%s gathers the power of the spell." % c.name))
	hurt(c, h, c.max_hp / EFFORT, ev)
	return 1 + focus_more(c) / 100.0


## After a spell was paid for.
static func refund(h: Actor, realm: String, cost: int, ev: Array) -> void:
	var c := ready(h, "spring") if cost > 0 else null
	if c == null:
		return
	var back := maxi(1, Rules.rounded(cost * spring_back(c) / 100.0))
	h.sp[realm][0] = mini(h.sp[realm][1], h.sp[realm][0] + back)
	ev.append(FightEvent.new("companion", h, null, back, "%s gives %d mana back to %s." % [c.name, back, h.name]))
	hurt(c, h, c.max_hp / EFFORT, ev)


# --------------------------------------------------------------- rest ----
## Time goes by for all companions. Returns what there is to tell.
static func pass_time(party: Party, minutes: int) -> Array:
	var out := []
	for h: Hero in party.members + party.waiting:
		Treasure.recover(h, minutes)
		for c: Beast in h.companions:
			if _mend(c, minutes, SLOWER if beyond(c, h) else 1):
				out.append("%s has recovered in the soul of %s." % [c.name, h.name])
	for c: Beast in party.pouch:
		if _mend(c, minutes, 1):
			out.append("%s has recovered in the beast pouch." % c.name)
	return out


## Time heals wounds slowly, and brings back who was defeated, where no medicine is needed. True when it is back.
static func _mend(c: Beast, minutes: int, slower: int) -> bool:
	if c.rests > 0:
		if not c.healing or c.rests > 1:
			c.rests = maxi(int(c.healing), c.rests - minutes)
			if c.rests == 0:
				c.hp = c.max_hp
				return true
	elif c.hp < c.max_hp:
		c.mended += minutes * c.max_hp / float(HEALS_IN * slower)
		c.hp = mini(c.max_hp, c.hp + int(c.mended))
		c.mended -= int(c.mended)
	return false


## "Rests in the soul for 2 more days and needs a Greater Healing Pill."
static func state(c: Beast) -> String:
	if c.rests < 1:
		return "%d of %d life" % [c.hp, c.max_hp]
	var days := ceili(c.rests / 1440.0)
	return "Rests in the soul" + (" for %s" % Words.count(days, "more day") if c.rests > 1 or not c.healing else "") + (", and needs a %s" % Rules.item(MEDICINE[c.soul]).name if c.healing else "")


static func medicine(c: Beast, party: Party) -> Dictionary:
	return Rules.item(MEDICINE[c.soul]) if c.healing and Crafts.held(party, MEDICINE[c.soul]) else {}


static func treat(c: Beast, party: Party) -> bool:
	for m: Hero in party.members:
		if c.healing and m.take(MEDICINE[c.soul]):
			c.healing = false
			return true
	return false


# --------------------------------------------------------------- bond ----
static func level(c: Beast) -> int:
	return Rules.table("growth")[c.soul]


static func need(c: Beast, h: Hero) -> int:
	return maxi(1, int(TAKES * Treasure.SATED * (h.xp_for(level(c)) - h.xp_for(Rules.table("growth")[c.soul - 1]))))


static func sated(c: Beast, h: Hero) -> bool:
	return c.soul >= TOP or c.taken >= need(c, h)


## Each takes its share of the experience of its hero, unless it rests or the realm of the hero carries no deeper bond. Returns what is left.
## ``of``: what the shares are counted from.
static func feed(h: Hero, xp: int, of: int) -> int:
	var left := xp
	for c: Beast in awake(h):
		if sated(c, h) or beyond(c, h) or c.soul >= h.realm:
			continue
		var part := mini(Rules.rounded(of * Bonds.share(h, TAKES)), need(c, h) - c.taken)
		c.taken += part
		left -= part
		if sated(c, h):
			h.news.append("The bond of %s with %s is sated. From level %d on essence can raise it." % [h.name, c.name, level(c)])
	return left


static func essence(c: Beast) -> Dictionary:
	return Rules.item(Rules.table("grades")[mini(c.soul, 6) - 1].essence)


## What still keeps the bond from its next level, "" when it can be raised.
static func obstacle(c: Beast, h: Hero, party: Party) -> String:
	if c.soul >= TOP:
		return "the bond is perfect"
	if beyond(c, h):
		return "too strong for the realm of %s" % Realms.called(h.realm)
	if c.rests:
		return "it rests"
	if h.level < level(c):
		return "needs level %d" % level(c)
	if Bonds.shut(h, c.soul + 1):
		return Bonds.shut(h, c.soul + 1)
	if not sated(c, h):
		return "fed %d %%" % (100 * c.taken / need(c, h))
	if c is Familiar and h.skill(c.family()) < Familiar.SKILL[c.soul]:
		return "needs %s %d" % [Rules.entry("skills", c.family()).name, Familiar.SKILL[c.soul]]
	if Crafts.held(party, essence(c).key) < Rules.table("core_pieces"):
		return "needs %d %s" % [Rules.table("core_pieces"), essence(c).name]
	return "" if Purse.total(party) >= Bonds.ritual(h, c.soul) else "the ritual costs %d gold" % Bonds.ritual(h, c.soul)


static func raise(c: Beast, h: Hero, party: Party) -> bool:
	if obstacle(c, h, party):
		return false
	Purse.pay(party, Bonds.ritual(h, c.soul), h)
	var left: int = Rules.table("core_pieces")
	for m: Hero in Crafts.members(party):
		left -= m.take(essence(c).key, left) if left else 0
	c.soul += 1
	c.taken = 0
	c.core = c.soul - 1
	c._refresh()
	c._settle_body()
	return true
