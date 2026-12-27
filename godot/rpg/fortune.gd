class_name Fortune
extends RefCounted
## The luck of the place in which a journey begins. Only in the Godot game.
##
## Before the player chooses, a place shows its land, its people and what it offers, and one rumour. Every rumour fits a good and a bad fortune, so
## nobody can be sure. A place with bad luck makes up for it: its people have more work and pay better, and the party learns faster, until it has
## reached level ``UNTIL``. By then the luck of the beginning, good or bad, is used up.

const UNTIL := 6
const LEARNS := 0.15                    # more experience for each step of bad luck ...
const PAYS := 0.25                      # ... more gold for the quests of that place ...
const WORK := 1                         # ... and more notices on its board
const NEAR := 3.0                       # tiles around the place in which restless beasts are bolder
const PATRON := 120                     # gold for each hero
const LESSON := 6                       # skill points for each hero
const BOLDER := 0.5                     # levels that restless beasts have more
const LOST := 0.8                       # share of the gold that robbers take
const FIND := 3                         # level of a thing found on the road

## key -> [luck, the rumour that is heard before, what turned out]
const ALL := {
	"patron": [1, "stranger", "A merchant of %s was looking for armed travellers, and pays in advance."],
	"restless": [-2, "stranger", "The beasts around %s have grown bold this year. That is why everybody looked for armed travellers."],
	"plenty": [1, "carts", "The harvest around %s was better than ever. Everything is cheap."],
	"want": [-1, "carts", "The harvest around %s has failed. Everything is dear."],
	"find": [2, "road", "Somebody has lost something on the road to %s, and the party has found it."],
	"robbed": [-1, "road", "Robbers were waiting on the road to %s. They took the supplies and most of the gold."],
	"teacher": [1, "inn", "An old master in %s has nobody left to teach, and takes the party for a few lessons."],
	"quiet": [0, "inn", "Nothing much has happened in %s for years. It is a place like any other."]}
const RUMOURS := {
	"stranger": "They say that the people there ask every traveller whether they can handle a sword.",
	"carts": "They say that carts stand in long rows before its gate.",
	"road": "They say that the road there has seen strange things of late.",
	"inn": "They say that an old man sits in the inn there every evening, and waits."}


static func _roll(w: World, site: Records.Site) -> String:
	return w.rng(["fortune", site.id]).choice(ALL.keys())


static func rumour(w: World, site: Records.Site) -> String:
	return RUMOURS[ALL[_roll(w, site)][1]]


## The party sets out from here. Returns what turned out, for a scroll.
static func begin(party: Party, w: World, site: Records.Site) -> Array:
	return befall(party, w, site, _roll(w, site))


static func befall(party: Party, w: World, site: Records.Site, key: String) -> Array:
	party.fortune = {"key": key, "site": site.id}
	var rng := w.rng(["fortune", site.id, key])
	var gives := ""
	match key:
		"patron":
			for h: Hero in party.members:
				h.gold += PATRON
			gives = "%d gold for each hero." % PATRON
		"robbed":
			for h: Hero in party.members:
				h.gold -= int(h.gold * LOST)
				h.take("supplies", h.count("supplies"))
			gives = "The party has %d gold left and nothing to eat." % Purse.total(party)
		"teacher":
			for h: Hero in party.members:
				h.skill_points += LESSON
			gives = "%d skill points for each hero." % LESSON
		"find":
			for _k in range(60):
				var t := Loot.random_item(FIND, rng, ["weapon", "armor", "accessory", "wand"], false)
				var able := party.members.filter(func(h: Hero) -> bool: return h.can_use(t[0]) and Bags.room_for(h, t[0]) > 0)
				if t[0].get("magical", false) and able:
					able[0].give(t[0])
					gives = "%s: %s %s takes it." % [Words.upper(t[0].name), t[0].about, able[0].name]
					break
		"plenty", "want":
			gives = "Prices there are %d %% %s than usual." % [absi(roundi((_price(key) - 1) * 100)), "lower" if key == "plenty" else "higher"]
		"restless":
			gives = "Creatures within %d tiles are stronger than usual." % int(NEAR)
	var out := [ALL[key][2] % site.name]
	if gives:
		out.append(["For now", gives])
	var bad := -_luck(key)
	if bad > 0:
		out.append(["But", "Hard times make strong heroes. Until level %d the party gains %d %% more experience, %s has %s more on its board, and its quests pay %d %% more gold." % [UNTIL, roundi(100 * LEARNS * bad), site.name, Words.count(WORK * bad, "notice"), roundi(100 * PAYS * bad)]])
	return out


static func _luck(key: String) -> int:
	return ALL[key][0]


## Steps of bad luck that still weigh on a party.
static func bad(party: Party) -> int:
	return maxi(0, -_luck(party.fortune.key)) if _lasts(party) else 0


static func _lasts(party: Party) -> bool:
	return not party.fortune.is_empty() and party.level() < UNTIL


static func _here(party: Party, site: Records.Site) -> bool:
	return _lasts(party) and party.fortune.site == site.id


## Factor on all experience.
static func learns(party: Party) -> float:
	return 1 + LEARNS * bad(party) if party else 1.0


## Factor on the gold for a quest of this place.
static func pays(party: Party, site: Records.Site) -> float:
	return 1 + PAYS * bad(party) if _here(party, site) else 1.0


## More notices on the board of this place.
static func work(party: Party, site: Records.Site) -> int:
	return WORK * bad(party) if _here(party, site) else 0


## Factor on the prices of this place.
static func prices(party: Party, site: Records.Site) -> float:
	return _price(party.fortune.key) if _here(party, site) else 1.0


static func _price(key: String) -> float:
	return {"plenty": 0.75, "want": 1.4}.get(key, 1.0)


## Levels that creatures around the place of the beginning have more than elsewhere.
static func unrest(party: Party) -> float:
	return BOLDER if _lasts(party) and party.fortune.key == "restless" else 0.0
