extends SceneTree
## Does the story of the three friends work out? Parties play it by themselves, day by day, and the numbers say how it went:
## godot --headless --path godot -s tests/story_run.gd -- [RUNS] [DAYS] [FRIENDS]
## Each day the party fights twice in land that suits its level, within a walk that grows as it grows, buys better gear when it can pay, and sleeps at
## an inn. The chapters follow as in ``Story``; hunters come when they are due. A party that is beaten is led away by its cat. It goes for the master
## once no elder is left and it has his level, and again a level later if that fails.
## At the end: how far the parties came by which day, how the hunts went, and how the fight with the master goes for parties of several levels, with
## and without elders beside him and a barrier talisman.

const RUN_BELOW := 0.4
const BARRIER := 70                     # what a Greater Golden Bell Talisman stops

var w: World
var story_site: Dictionary
var kept := {}                          # level -> parties as lists, to try the master with
var friends := 3


func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var runs := int(args[0]) if args.size() > 0 else 20
	var days := int(args[1]) if args.size() > 1 else 150
	friends = int(args[2]) if args.size() > 2 else 3
	w = World.new(Story.SEED, Story.SIDE, World.EDITION)
	w.generate()
	story_site = Story.setting(w)
	if story_site.is_empty():
		print("World %d has no village with a town nearby." % Story.SEED)
		quit(1)
		return
	var v: Records.Site = story_site.village
	var h: Records.Site = story_site.home
	print("World %d: the village of %s (%s, land of level %.1f around), the sect in %s (%s), %.1f tiles away." % [Story.SEED, v.name, v.rank, Rumour.strength(w, v), h.name, h.rank,
		Vector2(Grid.wrap_delta(h.x - v.x, w.w, w.wrap), h.y - v.y).length()])
	var ends := []
	for k in range(runs):
		ends.append(_run(k, days))
	_report(ends, days)
	_master_table()
	quit(0)


func _mean(a: Array) -> float:
	return a.reduce(func(x: float, y: float) -> float: return x + y, 0.0) / maxi(1, a.size())


func _report(ends: Array, days: int) -> void:
	print("\n%d parties of %d, %d days at most." % [ends.size(), friends, days])
	for step in range(1, Story.STEPS.size()):
		var got := ends.filter(func(e: Dictionary) -> bool: return e.days.has(step))
		print("  %-28s reached by %3d %%, on day %5.1f, at level %4.1f" % [Story.STEPS[step], 100 * got.size() / ends.size(), _mean(got.map(func(e: Dictionary) -> float: return e.days[step])),
			_mean(got.map(func(e: Dictionary) -> float: return e.levels[step]))])
	print("  level after 10, 20, 40, 80 days: %s" % ", ".join([10, 20, 40, 80].map(func(d: int) -> String:
		return "%.1f" % _mean(ends.filter(func(e: Dictionary) -> bool: return e.at.has(d)).map(func(e: Dictionary) -> float: return e.at[d])))))
	print("  rescued by the cat %.1f times a party; fights in the land: %d %% won, %d %% run from, %d %% lost" % ([_mean(ends.map(func(e: Dictionary) -> float: return e.rescues))] +
		_shares(ends.map(func(e: Dictionary) -> Array: return e.land))))
	print("  hunts, by rung: met, won, run from, lost, level of the party")
	for r in range(Story.RUNGS.size() + 1):
		var met := 0
		var out := [0, 0, 0]
		var lv := []
		for e: Dictionary in ends:
			for hunt: Array in e.hunts:
				if hunt[0] == r:
					met += 1
					out[hunt[1]] += 1
					lv.append(hunt[2])
		if met:
			print("    %2d %-20s %4d  %3d %%  %3d %%  %3d %%   %4.1f" % [r + 1, "the guard" if r >= Story.RUNGS.size() else Story.ELDERS[r - Story.FIRST_ELDER] if r >= Story.FIRST_ELDER else Story.RUNGS[r][0], met, 100 * out[0] / met, 100 * out[1] / met,
				100 * out[2] / met, _mean(lv)])
	var tries := []
	for e: Dictionary in ends:
		tries += e.master
	print("  the master was faced %d times: won %d, at level %.1f" % [tries.size(), tries.filter(func(t: Array) -> bool: return t[0] == 0).size(), _mean(tries.map(func(t: Array) -> float: return t[1]))])


func _shares(rows: Array) -> Array:
	var sum := [0, 0, 0]
	for r: Array in rows:
		for i in range(3):
			sum[i] += r[i]
	var all: int = maxi(1, sum[0] + sum[1] + sum[2])
	return sum.map(func(n: int) -> int: return 100 * n / all)


func _run(k: int, days: int) -> Dictionary:
	var rng := Lattice.rng(["story", k])
	var story := Story.new()
	story.settle(w)
	var p := Story.party(k)
	while p.members.size() > friends:
		p.members.pop_back()
	Camp.outfit(p)
	var towns := Towns.new(w)
	var v: Records.Site = story_site.village
	var start := Vector2i(v.x, v.y)
	var fauna := Fauna.new(w, start * World.TILE + Vector2i.ONE * (World.TILE / 2), Callable())
	var end := {"days": {}, "levels": {}, "at": {}, "hunts": [], "land": [0, 0, 0], "master": [], "rescues": 0}
	var tried := 0
	for day in range(days):
		var minutes := day * 1440 + 480
		var before := story.step
		var lv := int(p.level())                            # rested, in the morning: as it would set out for the master
		if lv in [10, 11, 12, 13, 14] and kept.get(lv, []).size() < 12 and not kept.get(lv, []).any(func(s: Array) -> bool: return s[0] == k):
			kept.get_or_add(lv, []).append([k, JSON.stringify(p.to_list())])      # as a save keeps it; the list itself shares what the heroes hold
		# the chapter, when the party is where it has to be
		if story.step == Story.HOME or (story.step == Story.DISCIPLES and story.wins >= Story.CHORE_FIGHTS):
			story.at_home(p, minutes, w)
		elif story.step == Story.CELLAR:
			var scene := story.at_home(p, minutes, w)
			var how := _fight(p, scene.fight, rng, story, minutes)
			story.fled_cellar(minutes, how == 0, p)
		elif story.step == Story.HUNTED and story.elders_left() == 0 and p.level() >= maxf(Story.MASTER, tried + 1):
			tried = int(p.level())
			var how := _fight(p, story.at_home(p, minutes, w).fight, rng, story, minutes, 0, true)
			end.master.append([how, p.level()])
			story.met_master(minutes, how == 0, p)
		if story.hunters_due(minutes):
			var band := story.hunt(p)
			var r := story.rung
			var how := _fight(p, band.fight, rng, story, minutes)
			end.hunts.append([r, how, p.level()])
			story.hunted(minutes, how == 0, p)
		if story.step != before:
			end.days[story.step] = day
			end.levels[story.step] = p.level()
		if story.step == Story.FREE:
			break
		# two fights in the land
		var walk := 2 + int(p.level() / 3)
		var spots := []
		for _n in range(16):
			var at := start * World.TILE + Vector2i.ONE * (World.TILE / 2) + Vector2i(rng.randint(-walk * World.TILE, walk * World.TILE), rng.randint(-walk * World.TILE, walk * World.TILE))
			at = Vector2i(posmod(at.x, w.voxels()), clampi(at.y, 0, w.h * World.TILE - 1))
			var tile := at.y / World.TILE * w.w + at.x / World.TILE
			if not w.f.ocean[tile]:
				spots.append([tile, fauna.danger_at(at)])
		if spots:
			var want := p.level()
			var best: Array = Records.smallest(spots, func(s: Array) -> float: return absf(s[1] - want))
			var both := true
			for s: Array in [best, spots[0]]:
				var foes := _wild(fauna, s[0], s[1], rng)
				if foes:
					var how := _fight(p, foes, rng, story, minutes)
					end.land[how] += 1
					both = both and how == 0
					if how == 0:
						story.won_fight()
			if both and rng.random() < 0.5:                     # a quest from the board of the village, as in ``tests/starts.gd``
				_pay(p, clampi(Rules.rounded(best[1]), 1, 8))
		_night(p, towns.at(v, p, minutes), towns, minutes + 720)
		for h: Hero in p.members:
			while h.alive() and h.can_level_up():
				h.level_up(rng)
			if h.alive():
				h.realm = maxi(h.realm, Realms.at(h.level))
				Companion.keep_up(h)
		if day + 1 in [10, 20, 40, 80]:
			end.at[day + 1] = p.level()
	end.rescues = story.rescues
	return end


func _pay(p: Party, level: int) -> void:
	var q := QuestBook.Quest.new()
	q.level = level
	q.xp = QuestBook.MONSTERS.cull * Monster.derive("quest", "quest", level, [], "medium", [2, 3]).xp
	var all := QuestBook.shares(q, p)
	for h: Hero in all:
		h.gold += int((QuestBook.GOLD.cull[0] + QuestBook.GOLD.cull[1] * level) / all.size())
		h.gain_xp(all[h], false)


func _wild(fauna: Fauna, tile: int, level: float, rng: PyRandom) -> Array:
	var fierce := fauna.shares(tile, level, "land").filter(func(r: Array) -> bool: return not r[0].benign)
	if fierce.is_empty():
		return []
	var kind: Dictionary = rng.weighted(fierce.map(func(r: Array) -> Dictionary: return r[0]), fierce.map(func(r: Array) -> float: return r[1]))
	var foes := []
	for _k in range(mini(rng.randint(kind.group[0], kind.group[1]), 8)):
		foes.append([kind, maxi(1, Rules.rounded(level + rng.uniform(-0.5, 0.5))), ""])
	return foes


## 0 won, 1 ran, 2 beaten and led away by the cat
func _fight(p: Party, foes: Array, rng: PyRandom, story: Story, minutes: int, barrier: int = 0, stand: bool = false) -> int:
	if not p.members.any(func(h: Hero) -> bool: return h.alive()):
		return 2
	var e := Encounter.against(p, foes, rng.below(1 << 30))
	e.award_xp = false
	if barrier:
		e.raise(barrier)
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	while e.winner == "" and e.round_no < 60:
		var standing := p.members.filter(func(h: Hero) -> bool: return h.in_fight())
		var orders := {}
		if not stand and (Encounter._fitness(p.members) < RUN_BELOW or up - standing.size() >= maxi(1, up / 2)):
			for h: Hero in standing:
				orders[h] = Order.of(Order.FLEE)
		e.play(orders)
	if e.winner == "party":
		for h: Hero in e.shares:
			h.gain_xp(e.shares[h], false)
		return 0
	if e.winner == "monsters":
		if story:
			story.rescue(p, minutes)
		return 2
	return 1


func _night(p: Party, t: Towns.Town, towns: Towns, minutes: int) -> void:
	if t.temple:
		for h: Hero in p.members:
			if not h.alive():
				towns.raise_dead(t, h, p, minutes)
	for h: Hero in p.members:                               # no temple in a village: the friends carry each other home, and time heals
		if not h.alive():
			h.hp = 1
			h.conditions.clear()
	_shop(p, t)
	var inn := false
	for room: Dictionary in towns.rooms(t):
		if not inn and towns.take_room(t, room, p).ok:
			inn = true
	for h: Hero in p.members:
		h.conditions.clear()
		h.stamina = h.max_stamina
		h.hp = h.max_hp if inn else mini(h.max_hp, h.hp + h.max_hp / 3)
		for r: String in h.sp:
			h.sp[r][0] = h.sp[r][1] if inn else mini(h.sp[r][1], h.sp[r][0] + h.sp[r][1] / 3)
		for c: Beast in h.companions:
			c.hp = c.max_hp
			c.rests = 0
			c.conditions.clear()


## Whoever can pay for something clearly better in a slot buys it and puts it on.
func _shop(p: Party, t: Towns.Town) -> void:
	for h: Hero in p.members:
		for s: Shop in t.shops:
			for row: Dictionary in s.listing(h, p):
				var it: Dictionary = row.item
				if not row.usable or row.used or not it.slot or it.kind not in ["weapon", "armor", "shield"] or row.price > Purse.total(p) / 2:
					continue
				var has: Variant = h.equipment.get(it.slot)
				if it.kind == "weapon" and (has == null or it.skill != has.skill or it.reach != has.reach):
					continue
				if has != null and it.value < has.value * 1.4:
					continue
				if s.buy(p, h, it.key, false).ok:
					h.equip(Rules.item(it.key))


func _master_table() -> void:
	print("\nThe master (made for level %d), 80 fights each: won in percent. Parties as they were on the day they reached the level." % Story.MASTER)
	print("  level   4 elders   2 elders   no elder   no elder, barrier talisman")
	for lv: int in [10, 11, 12, 13, 14]:
		if not kept.has(lv):
			continue
		var cells := []
		for c: Array in [[4, 0], [2, 0], [0, 0], [0, BARRIER]]:
			var won := 0
			for i in range(80):
				var p := Party.from_list(JSON.parse_string(kept[lv][i % kept[lv].size()][1]))
				var story := Story.new()
				story.step = Story.HUNTED
				story.rung = Story.FIRST_ELDER + 4 - c[0]
				if _fight(p, story.master(), Lattice.rng(["master", lv, c[0], c[1], i]), null, 0, c[1], true) == 0:
					won += 1
			cells.append(100 * won / 80)
		print("  %5d %10d %10d %10d %10d   (%d parties)" % [lv, cells[0], cells[1], cells[2], cells[3], kept[lv].size()])
		if OS.get_environment("STORY_DEBUG"):
			for one: Array in kept[lv]:
				var q := Party.from_list(JSON.parse_string(one[1]))
				print("     ", q.members.map(func(h: Hero) -> String: return "%s L%d hp %d/%d realm %d %s beasts %d" % [h.name, h.level, h.hp, h.max_hp, h.realm, h.equipment.weapon.name if h.equipment.weapon else "-", h.companions.size()]))

