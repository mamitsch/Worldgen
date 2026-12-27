class_name Keeps
extends RefCounted
## Life at the strongholds: who may use them, what that costs, and the hosts that come for them. See ``worldgen/play/strongholds.py``.
##
## Monsters gather in the land around a stronghold; packs beaten nearby thin them out. At 100 a host marches and arrives two days later. Whoever sleeps,
## trades or heals there owes the place a defence for a week: then it is a duty. A host comes in waves, the last one with a warlord, and healers patch
## the party up in between. A garrison left alone throws back one host, not two in a row; a fallen stronghold can be retaken, or the realm does so
## after a month. This life begins when the party first comes near.
##
##     keeps.arrive(tile); keeps.tick(); for line in keeps.read_news(): ...
##     keeps.used(site)                     # after a service: the pledge
##     if keeps.can_fight(site): fight = keeps.wave(site, party, dark); ...; keeps.after_wave(site, party, won)

const CALM := "calm"
const WARNED := "warned"
const SIEGE := "siege"
const FALLEN := "fallen"

const REACH := 3.0                          # tiles around a stronghold that count as its land
const PER_DAY := 8.0                        # pressure that gathers in a day
const FIRST := [35, 65]                     # pressure when the party first comes near
const BEATEN := {"land": 6.0, "dungeon": 1.0, "boss": 15.0}      # taken off by a won fight
const WARNING := 48 * 60                    # from the news of a host to its arrival
const LASTS := 24 * 60                      # from its arrival until the garrison has to do without the party
const NEXT_WAVE := 120                      # the next wave does not wait longer than this
const PLEDGE := 7                           # days a service binds the party
const WAVES := [[8, 5], [6, 4], [1, 3]]     # from this danger up: number of waves
const RESPITE := 0.35                       # share of hit points and stamina, and ...
const RESPITE_MANA := 0.25                  # ... of spell points the healers give back between two waves
const GOLD := 40                            # for a defence, times the level of the last wave
const DEFENDED := 20                        # standing for a beaten host ...
const RETAKEN := 30                         # ... for a stronghold taken back ...
const BROKEN := -30                         # ... for a pledge that was not kept ...
const CLEARED := 1                          # ... and for a pack beaten above ground, as long as it is below 0
const CLOSED := -50                         # at this standing the gates stay closed
const HONOURED := 40                        # from this standing on the beds are free
const FALLS_AFTER := 2                      # hosts in a row the garrison had to meet alone
const RELIEF := 30                          # days until the realm takes a fallen stronghold back


## What the party has to do with one stronghold. Times are minutes of the game.
class Hold:
	var site := 0
	var pressure := 0.0
	var standing := 0
	var state := CALM
	var pledged_until := -1                 # a service was used; until then the party owes a defence
	var bound := false                      # the pledge held when the host was announced: this defence is a duty
	var due := 0                            # when the host arrives
	var ends := 0                           # when the garrison fights alone, or the realm retakes a fallen place
	var waves_beaten := 0
	var respite := 0                        # until then the next wave of an occupying host waits; later it has recovered
	var assaults := 0
	var alone := 0                          # hosts in a row the garrison met alone
	var warned_of := 0                      # number of the last host the party has heard of
	var seen := 0                           # up to when its life has been worked out


var w: World
var quests: QuestBook
var now := func() -> int: return 0          # the minute it is
var sites := {}
var holds := {}                             # those the party has come near
var tile := Vector2i(-1, -1)
var regard := func(_site: Records.Site) -> float: return 0.0
var heard := func(_site: Records.Site, _by: float) -> void: pass
var renown: Renown = null                   # who has done what, where every hero has a name of their own
var _news: Array = []


func _init(world: World, book: QuestBook = null) -> void:
	w = world
	quests = book
	for s: Records.Site in w.sites:
		if s.kind == "stronghold" and s.stands():
			sites[s.id] = s


func has(site: Records.Site) -> bool:
	return site != null and sites.has(site.id)


# ------------------------------------------------------------- where ----
func _gap(site: Records.Site, at: Vector2i) -> float:
	var dx := posmod(site.x - at.x + w.w / 2, w.w) - w.w / 2
	return Vector2(dx, site.y - at.y).length()


## The strongholds whose land a tile belongs to, the nearest first.
func near(at: Vector2i) -> Array:
	var found := sites.values().filter(func(s: Records.Site) -> bool: return _gap(s, at) <= REACH)
	return Records.ordered(found, func(s: Records.Site) -> Array: return [_gap(s, at), s.id])


## The party is in this tile of the world now.
func arrive(at: Vector2i) -> void:
	if at == tile:
		return
	tile = at
	for s: Records.Site in near(at):
		if holds.has(s.id):
			_herald(holds[s.id])
			continue
		var h := Hold.new()
		h.site = s.id
		h.pressure = float(w.rng(["stronghold", s.id]).randint(FIRST[0], FIRST[1]))
		h.seen = now.call()
		holds[s.id] = h
		_tell("The sect outpost %s stands %s: beds, traders and healers, and walls that need defenders." % [s.name,
			"here" if Vector2i(s.x, s.y) == at else Words.count(maxi(1, Rules.rounded(_gap(s, at))), "tile") + " away"])


# ------------------------------------------------------------- facts ----
func danger(site: Records.Site) -> int:
	return int(w.f.danger[site.y * w.w + site.x])


func standing(site: Records.Site) -> int:
	return Rules.rounded(clampf(deeds(site) + regard.call(site), -100, 100))


func deeds(site: Records.Site) -> int:
	if renown:
		return Rules.rounded(renown.earned(renown.speaker(), "site:%d" % site.id))
	return holds[site.id].standing if holds.has(site.id) else 0


func waves(site: Records.Site) -> int:
	for row: Array in WAVES:
		if danger(site) >= row[0]:
			return row[1]
	return WAVES[-1][1]


## Level of the monsters in a wave, counted from 0. The warlord stands above it.
func wave_level(site: Records.Site, wave_: int) -> int:
	return maxi(1, Rules.rounded(Danger.level_of(danger(site))) - waves(site) + 1 + wave_)


func top_level(site: Records.Site) -> int:
	return wave_level(site, waves(site) - 1)


func reward(site: Records.Site) -> int:
	return GOLD * top_level(site)


func honoured(site: Records.Site) -> bool:
	return standing(site) >= HONOURED


func state(site: Records.Site) -> String:
	return holds[site.id].state if holds.has(site.id) else CALM


func bound(site: Records.Site) -> bool:
	return holds.has(site.id) and holds[site.id].bound


func waves_beaten(site: Records.Site) -> int:
	return holds[site.id].waves_beaten if holds.has(site.id) else 0


## Why nobody serves the party there, or "".
func refusal(site: Records.Site) -> String:
	if not holds.has(site.id):
		return ""
	if state(site) == FALLEN:
		return "%s has fallen. Nobody serves here until the monsters are driven out." % site.name
	if state(site) == SIEGE:
		return "%s is under attack. Everybody is on the walls." % site.name
	if standing(site) <= CLOSED:
		return "%s does not open to %s. Clear the land around it, or stand on its walls when the next host comes." % [site.name,
			"those who let it down" if deeds(site) < 0 else "the party: its people think too badly of it"]
	return ""


func can_fight(site: Records.Site) -> bool:
	return state(site) in [SIEGE, FALLEN]


static func span(minutes: int) -> String:
	var hours := maxi(1, ceili(minutes / 60.0))
	return Words.count(hours, "hour") if hours < 48 else Words.count(Rules.rounded(hours / 24.0), "day")


## How things stand there.
func text(site: Records.Site) -> String:
	var h: Hold = holds.get(site.id, Hold.new())
	match h.state:
		WARNED: return "A host marches on %s. It arrives in %s." % [site.name, span(h.due - now.call())]
		SIEGE: return "The host is at the walls: wave %d of %d. The garrison holds out for %s." % [h.waves_beaten + 1, waves(site), span(h.ends - now.call())]
		FALLEN: return "%s is in the hands of monsters. %d waves have to be beaten to take it back." % [site.name, waves(site)]
	return "No host is in sight. The land around is %s." % ("quiet" if h.pressure < 35 else "restless" if h.pressure < 70 else "swarming with monsters")


## What the party owes the place.
func duty(site: Records.Site) -> String:
	var h: Hold = holds.get(site.id, Hold.new())
	if h.state == FALLEN:
		return ""
	if h.state != CALM:
		return "The party has given its word to stand on the walls." if h.bound else "The party owes nothing here, but every sword is welcome."
	if h.pledged_until > now.call():
		return "The party is pledged to its defence for %s." % span(h.pledged_until - now.call())
	return "Whoever sleeps, trades or heals here is pledged to its defence for %d days." % PLEDGE


# ----------------------------------------------------- what happens ----
func _tell(line: String) -> void:
	_news.append(line)


func read_news() -> Array:
	var out := _news
	_news = []
	return out


## The party has used a service: it owes the place a defence.
func used(site: Records.Site) -> void:
	if not holds.has(site.id):
		return
	var h: Hold = holds[site.id]
	if h.pledged_until <= now.call():
		_tell("The party is pledged to the defence of %s for the next %d days." % [site.name, PLEDGE])
	h.pledged_until = maxi(h.pledged_until, now.call() + PLEDGE * 1440)
	if h.state == WARNED and not h.bound:                   # it knew of the host and took the bed anyway
		_bind(h)


## Something other than a siege has changed what the garrison thinks of the party.
func change(site: Records.Site, by: int) -> void:
	if holds.has(site.id):
		_change(holds[site.id], by)


## The party has won a fight in the land of a stronghold: "land", "dungeon" or "boss".
func beaten(at: Vector2i, kind: String = "land") -> void:
	for s: Records.Site in near(at):
		if state(s) != CALM or not holds.has(s.id):
			continue
		var h: Hold = holds[s.id]
		h.pressure = maxf(0.0, h.pressure - BEATEN[kind])
		if kind == "land" and deeds(s) < 0:
			var closed := standing(s) <= CLOSED
			if renown:
				_change(h, CLEARED)
			else:
				h.standing = mini(0, h.standing + CLEARED)
			if closed and standing(s) > CLOSED:
				_tell("%s has seen what the party does for the land. Its gates are open again." % s.name)


## Works out what time has brought.
func tick() -> void:
	for h: Hold in holds.values():
		_live(h)


func _live(h: Hold) -> void:
	var t: int = now.call()
	while true:
		if h.state == CALM:
			var full := h.seen + maxi(0, ceili((100.0 - h.pressure) * 1440 / PER_DAY))
			if full > t:
				h.pressure += (t - h.seen) * PER_DAY / 1440
				h.seen = t
				return
			h.seen = full
			h.pressure = 100.0
			_announce(h)
		elif h.state == WARNED:
			if h.due > t:
				return
			h.seen = h.due
			h.state = SIEGE
			h.waves_beaten = 0
			if _knows(h) and h.ends > t:
				_tell("The host has reached %s. The garrison holds out for %s." % [sites[h.site].name, span(h.ends - t)])
		else:
			if h.ends > t:
				return
			h.seen = h.ends
			if h.state == FALLEN:
				_relieved(h)
			else:
				_alone(h)


## Whether news of a stronghold reaches the party: riders look for those who gave their word.
func _knows(h: Hold) -> bool:
	return h.bound or (tile.x >= 0 and _gap(sites[h.site], tile) <= REACH)


func _announce(h: Hold) -> void:
	h.state = WARNED
	h.assaults += 1
	h.waves_beaten = 0
	h.due = h.seen + WARNING
	h.ends = h.due + LASTS
	h.bound = false
	if h.pledged_until > h.seen:
		_bind(h)
	else:
		_herald(h)


## Tells the party of a host once, if the news reaches it.
func _herald(h: Hold) -> void:
	if h.state in [WARNED, SIEGE] and h.warned_of < h.assaults and h.ends > now.call() and _knows(h):
		h.warned_of = h.assaults
		_tell(text(sites[h.site]) + (" The party has given its word to be there." if h.bound else " The garrison calls for help."))


## This defence is a duty now.
func _bind(h: Hold) -> void:
	h.bound = true
	h.warned_of = 0
	_herald(h)
	if quests == null or h.ends <= now.call():
		return
	var s: Records.Site = sites[h.site]
	var q := QuestBook.Quest.new()
	q.kind = "defend"
	q.giver = s.id
	q.payer = s.id
	q.tile = Vector2i(s.x, s.y)
	q.title = "Defend " + s.name
	q.text = "A host marches on %s. Stand on its walls when it comes and beat %d waves, up to monster level %d. The party has slept and traded there and is bound by its word." % [
		s.name, waves(s), top_level(s)]
	q.level = top_level(s)
	q.gold = reward(s)
	q.deadline = h.ends
	q.assault = h.assaults
	quests.give(q)


func _quest(h: Hold) -> QuestBook.Quest:
	for q: QuestBook.Quest in quests.open if quests else []:
		if q.kind == "defend" and q.giver == h.site and q.assault == h.assaults:
			return q
	return null


func _change(h: Hold, by: int) -> void:
	if renown:
		renown.earn("site:%d" % h.site, by, renown.heroes(), by == RETAKEN)
		return
	var before := h.standing
	h.standing = clampi(before + by, -100, 100)
	heard.call(sites[h.site], h.standing - before)


## The garrison has met a host without the party.
func _alone(h: Hold) -> void:
	var s: Records.Site = sites[h.site]
	h.alone += 1
	var fallen := h.alone >= FALLS_AFTER
	if _knows(h):
		_tell("%s has fallen. The host is within its walls." % s.name if fallen else "The garrison of %s has thrown the host back alone, and paid for it dearly." % s.name)
	if h.bound:
		var open := standing(s) > CLOSED
		_change(h, BROKEN)
		_tell("The party did not keep its word to %s. Its standing there falls to %d.%s" % [s.name, standing(s), " The gates are closed to it." if open and standing(s) <= CLOSED else ""])
		var q := _quest(h)
		if q:
			quests.fail(q)
	_calm(h, 30.0)
	if fallen:
		h.state = FALLEN
		h.ends = h.seen + RELIEF * 1440


func _relieved(h: Hold) -> void:
	if _knows(h):
		_tell("The realm has taken %s back." % sites[h.site].name)
	h.alone = 1                                             # the new garrison is weak
	_calm(h, 30.0)


func _calm(h: Hold, pressure: float) -> void:
	h.state = CALM
	h.pressure = pressure
	h.bound = false
	h.waves_beaten = 0


# --------------------------------------------------------- the fight ----
## The next wave. After a flight the same one comes again.
func wave(site: Records.Site, party: Party, dark: int) -> Encounter:
	var h: Hold = holds[site.id]
	if h.state == FALLEN and h.waves_beaten and now.call() > h.respite:
		h.waves_beaten = 0
		_tell("The monsters have used the time. Their ranks are full again.")
	var key := Lattice.mix([w.seed_value, "assault", site.id, h.assaults])
	var kinds: Array = Dungeon.table().themes.map(func(t: Dictionary) -> String: return t.key)
	kinds.sort()
	var theme: String = Lattice.rng([key]).choice(kinds)    # one kind of monster to a host
	var rng := Lattice.rng([key, "wave", h.waves_beaten])
	var level := wave_level(site, h.waves_beaten)
	var last := h.waves_beaten == waves(site) - 1
	var pack := Dungeon.make_boss(rng, 0, -1, level, theme, "warlord") if last else Dungeon.make_pack(rng, 0, -1, "horde" if h.waves_beaten % 2 == 0 else "standard", level, theme)
	var alive := party.members.filter(func(m: Hero) -> bool: return m.alive()).size()
	var groups := Delve.spawn_pack(pack, rng, alive, party.members.size(), 1.0, key, "host")
	var fight := Encounter.new(party.members, groups, Lattice.mix([key, h.waves_beaten, now.call()]) & 0x7FFFFFFF, {"dark": dark})
	fight.foes_stay = true                                  # who runs is behind the walls
	var n := 0
	for g: Array in groups:
		n += g.size()
	_tell("Wave %d of %d: %s" % [h.waves_beaten + 1, waves(site), "%s leads the last of the host." % pack.name if last else "%d attackers." % n])
	return fight


## Call when the fight of a wave is decided and the party lives. True if the whole host is beaten.
func after_wave(site: Records.Site, party: Party, won: bool) -> bool:
	var h: Hold = holds[site.id]
	var t: int = now.call()
	if not can_fight(site):                                 # time ran out during the fight
		return false
	if h.state == SIEGE:
		h.ends = mini(h.ends, t + NEXT_WAVE)
	if not won:
		_tell("The party falls back behind the walls. The wave comes again%s." % ("; the garrison holds out for " + span(h.ends - t) if h.state == SIEGE else ""))
		return false
	h.waves_beaten += 1
	h.respite = t + NEXT_WAVE
	if h.waves_beaten < waves(site):
		for m: Hero in party.members:
			if m.alive():
				m.hp = mini(m.max_hp, m.hp + ceili(m.max_hp * RESPITE)) if m.hp < m.max_hp else m.hp
				m.stamina = mini(m.max_stamina, m.stamina + ceili(m.max_stamina * RESPITE))
				for pool: Array in m.sp.values():
					pool[0] = mini(pool[1], pool[0] + ceili(pool[1] * RESPITE_MANA))
		_tell("The wave is broken. Healers run along the walls while the next one forms.")
		return false
	var retaken := h.state == FALLEN
	h.alone = 0
	_change(h, RETAKEN if retaken else DEFENDED)
	_tell("%s is free again." % site.name if retaken else "The host is beaten, and %s stands." % site.name)
	_tell("The standing of the party there is %d now." % standing(site))
	var q := _quest(h)
	if q:
		_tell(quests.finish(q, party))
	else:
		Purse.give(party, reward(site))
		_tell("The garrison pays %d gold." % reward(site))
	_calm(h, 0.0)
	h.seen = t
	return true


# -------------------------------------------------------------- save ----
const KEPT := ["site", "pressure", "standing", "state", "pledged_until", "bound", "due", "ends", "waves_beaten", "respite", "assaults", "alone", "warned_of", "seen"]


func to_dict() -> Dictionary:
	return {"tile": [tile.x, tile.y], "holds": holds.values().map(func(h: Hold) -> Array: return KEPT.map(func(k: String) -> Variant: return h.get(k)))}


## The quests must have been loaded before.
func load_from(d: Dictionary) -> void:
	holds.clear()
	if d.has("tile"):
		tile = Vector2i(int(d.tile[0]), int(d.tile[1]))
	for row: Array in d.get("holds", []):
		if sites.has(int(row[0])):
			var h := Hold.new()
			for i in range(KEPT.size()):
				h.set(KEPT[i], int(row[i]) if row[i] is float and KEPT[i] != "pressure" else row[i])
			holds[h.site] = h
