class_name Story
extends RefCounted
## A story: a small party of its own, a place in a world to begin, a chain of chapters, and foes that come for it. Only in the Godot game.
##
## The first one tells of three friends from a village and their cat. They join the sect of their land, are worked hard and paid badly, find out what
## the sect really is, flee, and are hunted until they are strong enough to come back for its master.
##
## A story changes four things about a journey:
##   - the world and the place are given: a village in quiet land, and the nearest larger place of people as the home of the sect;
##   - the party is given, and it is small. It has the luck of those a tale is told about: when all of them are down, their cat leads them away, and
##     the journey goes on, a day later and poorer, see ``rescue``;
##   - chapters follow each other by what the party does, see ``STEPS`` and ``at_home``;
##   - once they have fled, the sect sends hunters, rung by rung: outer disciples, core disciples, personal disciples, then the elders one by one. Each
##     band is made for the level the party has that day. A band that is beaten is followed by the next rung, one that the party runs from or is saved
##     from comes again some days later, see ``hunt``.
## The master waits at home and is made for a party of level ``MASTER``, whatever level it has. Every elder who still lives stands beside him, so
## the hunters are also the way to prepare. He lays a formation and fills the air with a cloud, as the rules of ``Dispel`` have it: a party that
## carries barrier talismans and can dispel has a far easier time.

const KEY := "three_friends"
const TITLE := "Three friends and a cat"
const SEED := 20
const SIDE := 33
const SECT := "Crimson Lotus Sect"
const MASTER_NAME := "Patriarch Xue"
const ELDERS := ["Elder Gou, the Whip", "Elder Shan, the Ledger", "Elder Mo, the Needle", "Elder Yin, the Bell"]
## name, people, profession, sex
const FRIENDS := [["Wei", "human", "fighter", "male"], ["Mei", "human", "priest", "female"], ["Jun", "human", "mage", "male"]]
const CAT := "Dumpling"
const CAT_KIND := "tiger"               # the kitten is more than it seems
const CAT_OF := 1                       # it sleeps on the bed of Mei

enum { HOME, DISCIPLES, CELLAR, HUNTED, FREE }
const STEPS := ["At home", "Disciples of the sect", "What lies below the hall", "On the run", "The land is free"]
const CHORES := 2                       # times the party is sent out before it is let near the cellar
const CHORE_FIGHTS := 3                 # fights to win for one chore
const TITHE := 0.5                      # of its gold, each time the party reports
const CELLAR_LEVEL := 3                 # the party is of this level before anybody trusts it with the key
## The rungs of the hunt: name, [species that gives the look and the blows, heads, levels above the party], ... The last four are the elders.
const RUNGS := [
	["outer disciples", [["rogue", 4, 1]]],
	["outer disciples", [["rogue", 5, 1]]],
	["core disciples", [["cutthroat", 3, 2]]],
	["core disciples", [["cutthroat", 4, 2]]],
	["personal disciples", [["blackguard", 2, 2], ["cutthroat", 2, 0]]],
	["personal disciples", [["blackguard", 3, 3]]],
	["elder", [["bandit_lord", 1, 3], ["cutthroat", 2, 1]]],
	["elder", [["bandit_lord", 1, 3], ["cutthroat", 2, 1]]],
	["elder", [["bandit_lord", 1, 3], ["blackguard", 2, 1]]],
	["elder", [["bandit_lord", 1, 3], ["blackguard", 2, 1]]]]
## Who comes when no elder is left: the master does not forget.
const GUARD := ["the Patriarch's own guard", [["blackguard", 4, 2]]]
const DISCIPLE_LIFE := 1.6              # they are cultivators, not robbers: tougher than the outlaws whose blows they share
const FIRST_ELDER := 6                  # index of the first rung with an elder
const ELDER_LEAST := [6, 8, 10, 11]     # no elder is weaker than this, however weak the party is
const NAMES := {"rogue": "Outer Disciple", "cutthroat": "Core Disciple", "blackguard": "Personal Disciple"}
const FIRST_HUNT := 1440                # minutes after the flight until the first band finds the party
const NEXT_HUNT := [2880, 4320]         # after a band is beaten, and after the party got away from one
const MASTER := 12                      # the level the master is made for
const MASTER_ABOVE := 1                   # levels he stands above that party
const MASTER_LOOK := "demon_prince"
const MASTER_LIFE := 1.8                # times the life of such a creature
const ELDER_AT_HOME := 11               # level of an elder who was never drawn out and stands beside the master
const RESCUED_LIFE := 0.25              # of their life the friends have when the cat has led them away
const RESCUED_GOLD := 0.25              # of their gold that is lost on the way
const RESCUED_MINUTES := 180
const REWARD := 3000                    # gold found in the hall of the master
## What a turn of the tale teaches, in parts of the way to the next level: a report, the flight, a band beaten, an elder beaten
const LEARNT := {"chore": 0.05, "flight": 0.1, "band": 0.05, "elder": 0.15}

var step := HOME
var chores := 0                         # reports made
var wins := 0                           # fights won since the last report
var rung := 0                           # the next band of hunters
var hunt_at := -1                       # minute at which it finds the party; -1: nobody hunts
var rescues := 0
var village := -1                       # id of the site where it begins ...
var home := -1                          # ... and of the home of the sect
var log: Array = []                     # what has happened, for the page of the story: [minute, line]


# ------------------------------------------------------------- places ----
## Where the story is set in a world: {"village": Site, "home": Site}; {} when the world has no such pair. The village is a small place of humans in
## the quietest land that has a larger living place two to six tiles away.
static func setting(w: World) -> Dictionary:
	var best := {}
	var least := INF
	for v: Records.Site in w.sites:
		if not v.stands() or v.kind != "village" or Towns.people_of(v.race) != "human" or Towns.tier_of(v) == Towns.NONE:
			continue
		var near: Records.Site = null
		var far := INF
		for s: Records.Site in w.sites:
			var d := Vector2(Grid.wrap_delta(s.x - v.x, w.w, w.wrap), s.y - v.y).length()
			if s.stands() and s.rank in ["town", "city"] and Towns.people_of(s.race) == "human" and d >= 2 and d <= 6 and d < far:
				near = s
				far = d
		var wild := Rumour.strength(w, v)
		if near and wild < least:
			least = wild
			best = {"village": v, "home": near}
	return best


func settle(w: World) -> bool:
	var s := setting(w)
	if s.is_empty():
		return false
	village = s.village.id
	home = s.home.id
	return true


func site(w: World, id: int) -> Records.Site:
	for s: Records.Site in w.sites:
		if s.id == id:
			return s
	return null


# -------------------------------------------------------------- party ----
## The three friends, and the cat at the side of one of them.
static func party(seed_: int = SEED) -> Party:
	var p := Party.new()
	for f: Array in FRIENDS:
		p.add(Hero.create(f[0], f[1], f[2], {"sex": f[3], "seed": seed_}))
	for h: Hero in p.members:
		Minor.decide(h)
	var cat := Beast.make(CAT_KIND, p.members[CAT_OF].name, seed_)
	cat.name = CAT
	Companion.give(p.members[CAT_OF], cat)
	Ranks.arrange(p)
	return p


## All of them are down, and the cat leads them away: they live, with little life, less gold and some hours gone. Returns the lines to tell.
func rescue(p: Party, minutes: int) -> Array:
	rescues += 1
	for h: Hero in p.members:
		h.conditions.clear()
		h.hp = maxi(1, int(h.max_hp * RESCUED_LIFE))
		h.gold -= int(h.gold * RESCUED_GOLD)
		for c: Beast in h.companions:
			c.conditions.clear()
			c.hp = maxi(1, int(c.max_hp * RESCUED_LIFE))
	var line := "%s finds a way where there was none, and the three wake in a thicket far from the fight, sore, poorer and alive." % CAT
	_note(minutes, line)
	return [line]


## Those who live learn from what they have been through, see ``LEARNT``.
static func learn(p: Party, what: String) -> void:
	for h: Hero in p.members:
		if h.alive():
			h.gain_xp(int(LEARNT[what] * (h.xp_for(h.level + 1) - h.xp_for(h.level))), false)


# ----------------------------------------------------------- chapters ----
func _note(minutes: int, line: String) -> void:
	log.append([minutes, line])


## What the party should do next, for the list of quests.
func aim(w: World) -> String:
	var at := site(w, home).name
	match step:
		HOME:
			return "Walk to %s and ask to be taken in by the %s." % [at, SECT]
		DISCIPLES:
			if wins < CHORE_FIGHTS:
				return "The sect wants the land cleared: win %d more %s, then report at %s." % [CHORE_FIGHTS - wins, "fight" if CHORE_FIGHTS - wins == 1 else "fights", at]
			return "Report at %s." % at
		CELLAR:
			return "Carry the offering down into the cellar below the hall of %s." % at
		HUNTED:
			return "Stay ahead of the hunters of the sect and grow. %s still %s. When you are ready, face %s in %s. He is a match for a party of level %d." % [
				Words.count(elders_left(), "elder"), "lives" if elders_left() == 1 else "live", MASTER_NAME, at, MASTER]
	return "%s is gone. The land around %s breathes again." % [MASTER_NAME, at]


func elders_left() -> int:
	return ELDERS.size() - maxi(0, rung - FIRST_ELDER)


## A fight in the open is won.
func won_fight() -> void:
	if step == DISCIPLES:
		wins += 1


## What happens when the party comes to the home of the sect: {"text": lines, "fight": templates or [], "intro"}. ``lost_gold`` is taken at once.
func at_home(p: Party, minutes: int, w: World) -> Dictionary:
	var name_ := site(w, home).name
	match step:
		HOME:
			step = DISCIPLES
			var line := "The %s of %s takes the three in as outer disciples. A robe each, a bunk in a cold hall, and Elder Gou's first words: \"You owe the sect for all of it.\"" % [SECT, name_]
			_note(minutes, line)
			return {"text": [line, aim(w)]}
		DISCIPLES:
			if wins < CHORE_FIGHTS:
				return {"text": ["Elder Gou does not look up. \"Come back when the work is done.\"", aim(w)]}
			chores += 1
			wins = 0
			var taken := 0
			for h: Hero in p.members:
				var part := int(h.gold * TITHE)
				h.gold -= part
				taken += part
			learn(p, "chore")
			var line := "Elder Shan counts what the three bring back and keeps %d gold \"for their keep\". The lesson they were promised is an hour of sweeping the yard. What they have learnt, they have learnt out there." % taken
			if chores >= CHORES and p.level() >= CELLAR_LEVEL:
				step = CELLAR
				line += " That night %s will not stop scratching at the cellar door. In the morning Elder Mo hands them a covered bowl: \"Take this down. Do not look.\"" % CAT
			elif chores >= CHORES:
				line += " \"When you are worth something, there is other work for you.\" (The party needs level %d.)" % CELLAR_LEVEL
			_note(minutes, line)
			return {"text": [line, aim(w)]}
		CELLAR:
			var line := "Below the hall there is no storeroom. There are cages, and in the bowl there is blood. What is fed here turns towards the three."
			_note(minutes, line)
			return {"text": [line], "fight": _templates([["horned_fiend", 1, 1]], Rules.rounded(p.level()), {"horned_fiend": "Thing in the Cellar"}), "intro": "It comes out of the dark:", "cellar": true}
		HUNTED:
			var beside := elders_left()
			var line := "%s sits where he always sat. %s" % [MASTER_NAME, "Nobody stands beside him any more." if beside == 0 else "%s beside him." % Words.upper("%s %s" % [Words.count(beside, "elder"), "stands" if beside == 1 else "stand"])]
			return {"text": [line], "fight": master(), "intro": "\"You came back.\"", "master": true}
	return {"text": ["The hall of the %s stands empty. Somebody has planted beans in the yard." % SECT]}


## After the fight in the cellar, however it went: the three run.
func fled_cellar(minutes: int, won: bool, p: Party) -> Array:
	step = HUNTED
	learn(p, "flight")
	hunt_at = minutes + FIRST_HUNT
	var line := ("The thing lies still, and the bell of the sect begins to ring. " if won else "") + "The three run, out through the kitchen and over the wall, %s ahead of them. By morning the %s will have their names on every gate it owns." % [CAT, SECT]
	_note(minutes, line)
	return [line]


## After the fight with the master.
func met_master(minutes: int, won: bool, p: Party) -> Array:
	if not won:
		return []
	step = FREE
	hunt_at = -1
	var all := p.members.filter(func(h: Hero) -> bool: return h.alive())
	for h: Hero in all:
		h.gold += REWARD / maxi(1, all.size())
	var line := "%s falls, and what he was shows as he falls. The cages are opened. In his hall the three find %d gold, taken from the villages over forty years, and nobody stops them at the gate." % [MASTER_NAME, REWARD]
	_note(minutes, line)
	return [line]


# --------------------------------------------------------------- foes ----
## Templates for ``Encounter.against``: every row is [species, heads, levels above ``level``].
static func _templates(rows: Array, level: int, names: Dictionary = NAMES, least: int = 1) -> Array:
	var out := []
	for r: Array in rows:
		var t: Dictionary = Monster.template_of(Dungeon.species(r[0]), maxi(least if r == rows[0] else 1, level + r[2])).duplicate(true)
		t.name = names.get(r[0], t.name)
		if r[0] != "bandit_lord" and NAMES.has(r[0]):
			t.hp = Monster._times(t.hp, DISCIPLE_LIFE)
		t.story = true
		for _i in range(r[1]):
			out.append([t])
	return out


## Is a band due? Not before the party has fled, and not while it stands in a place of people.
func hunters_due(minutes: int) -> bool:
	return step == HUNTED and hunt_at >= 0 and minutes >= hunt_at


## The band that finds the party now: {"fight", "intro", "called"}.
func hunt(p: Party) -> Dictionary:
	var r: Array = RUNGS[rung] if rung < RUNGS.size() else GUARD
	var names := NAMES.duplicate()
	var least := 1
	if rung >= FIRST_ELDER and rung < RUNGS.size():
		names["bandit_lord"] = ELDERS[rung - FIRST_ELDER]
		least = ELDER_LEAST[rung - FIRST_ELDER]
	var called: String = names.get("bandit_lord", r[0])
	return {"fight": _templates(r[1], Rules.rounded(p.level()), names, least), "called": called,
		"intro": "\"There they are!\" The %s has found you:" % SECT if called == r[0] else "%s has come in person:" % called}


## After a fight with hunters. ``won``: the band is beaten; else the party ran or was led away.
func hunted(minutes: int, won: bool, p: Party) -> Array:
	hunt_at = minutes + NEXT_HUNT[int(not won)]
	if not won:
		return ["The hunters lose the trail. They will pick it up again in a few days."]
	if rung >= RUNGS.size():
		learn(p, "band")
		return ["The guard of the Patriarch is beaten. He has more."]
	var elder := rung >= FIRST_ELDER
	var called: String = ELDERS[rung - FIRST_ELDER] if elder else RUNGS[rung][0]
	learn(p, "elder" if elder else "band")
	rung += 1
	var line := "The %s are beaten. The sect will send somebody better." % called
	if elder:
		line = "%s will hunt nobody again. %s" % [called, "No elder is left to stand beside the Patriarch." if rung >= RUNGS.size() else "%s left." % Words.upper(Words.count(elders_left(), "elder"))]
	_note(minutes, line)
	return [line]


## The master and whoever still stands beside him.
func master() -> Array:
	var t: Dictionary = Monster.template_of(Dungeon.species(MASTER_LOOK), MASTER + MASTER_ABOVE).duplicate(true)
	t.name = MASTER_NAME
	t.hp = Monster._times(t.hp, MASTER_LIFE)
	t.story = true
	var out := [[t]]
	for _i in range(elders_left()):
		var e: Dictionary = Monster.template_of(Dungeon.species("bandit_lord"), ELDER_AT_HOME).duplicate(true)
		e.name = "Elder of the Crimson Lotus"
		e.story = true
		out.append([e])
	return out


# --------------------------------------------------------------- save ----
func to_dict() -> Dictionary:
	return {"key": KEY, "step": step, "chores": chores, "wins": wins, "rung": rung, "hunt_at": hunt_at, "rescues": rescues, "village": village, "home": home, "log": log}


static func from_dict(d: Dictionary) -> Story:
	var s := Story.new()
	for k: String in ["step", "chores", "wins", "rung", "hunt_at", "rescues", "village", "home"]:
		s.set(k, int(d.get(k, s.get(k))))
	s.log = d.get("log", [])
	return s
