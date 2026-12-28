extends SceneTree
## How do parties get on where the surroundings are weak, and where they are strong? Every day a party goes to the best place for its level that it
## finds within a day's walk, and on the way back it meets whatever lives where it happens to be. Every other day it brings home a quest. It sleeps
## at the inn or in the open, and has its dead called back when it can pay, until it is of level ``UNTIL``:
## godot --headless --path godot -s tests/starts.gd -- [RUNS] [WORLD ...]

const UNTIL := 6
const DAYS := 60
const RUN_BELOW := 0.4
const WALK := 3                         # tiles

var early := {}


func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var runs := int(args[0]) if args else 100
	var places := []
	for seed_: String in args.slice(1) if args.size() > 1 else ["3", "7", "11", "23"]:
		var w := World.new(int(seed_), 65)
		w.generate()
		for t: Vector2i in w.starts:
			var site := w.layout.site_in(t.y * w.w + t.x)
			if site:
				places.append([Rumour.strength(w, site), w, t, site])
				if places.size() % 7 == 1:
					print("%.1f  %s: %s" % [places[-1][0], site.name, Rumour.of(w, Fauna.new(w, t * World.TILE, Callable()), site)])
	places.sort_custom(func(a: Array, b: Array) -> bool: return a[0] < b[0])
	var third := places.size() / 3
	print("%d places. surroundings: lost, days to level %d, gold then, times somebody died" % [places.size(), UNTIL])
	_row("weak", places.slice(0, third), runs)
	_row("middling", places.slice(third, places.size() - third), runs)
	_row("strong", places.slice(places.size() - third), runs)
	quit(0)


func _row(called: String, places: Array, runs: int) -> void:
	var lost := 0
	var days := []
	var gold := []
	var died := 0
	early = {}
	for k in range(runs):
		var end := _run(places[k % places.size()], k)
		died += end[2]
		if end[0] < 0:
			lost += 1
		else:
			days.append(end[0])
			gold.append(end[1])
	var mean := func(a: Array) -> float: return a.reduce(func(x: float, y: float) -> float: return x + y, 0.0) / maxi(1, a.size())
	print("%-9s level %.1f around: %3d %% lost, %5.1f days, %5d gold, %4.1f deaths; level %.1f after 5 days, %.1f after 10, %.1f after 20" % [called, mean.call(places.map(func(p: Array) -> float: return p[0])),
		100 * lost / runs, mean.call(days), mean.call(gold), died / float(runs), mean.call(early.get(5, [])), mean.call(early.get(10, [])), mean.call(early.get(20, []))])


func _run(place: Array, k: int) -> Array:
	var w: World = place[1]
	var start: Vector2i = place[2]
	var site: Records.Site = place[3]
	var rng := Lattice.rng(["starts", k])
	var p := Party.ready_made(k)
	for h: Hero in p.members:
		Minor.decide(h)
	Ranks.arrange(p)
	Camp.outfit(p)
	var towns := Towns.new(w)
	var fauna := Fauna.new(w, start * World.TILE + Vector2i.ONE * (World.TILE / 2), Callable())
	var deaths := 0
	for day in range(DAYS):
		var spots := []                                     # [tile, level] of what lies within a day's walk
		for _n in range(12):
			var at := start * World.TILE + Vector2i.ONE * (World.TILE / 2) + Vector2i(rng.randint(-WALK * World.TILE, WALK * World.TILE), rng.randint(-WALK * World.TILE, WALK * World.TILE))
			at = Vector2i(posmod(at.x, w.voxels()), clampi(at.y, 0, w.h * World.TILE - 1))
			var tile := at.y / World.TILE * w.w + at.x / World.TILE
			if not w.f.ocean[tile]:
				spots.append([tile, fauna.danger_at(at)])
		if spots.is_empty():
			spots.append([start.y * w.w + start.x, 1.0])
		var want := p.level()
		var best: Array = Records.smallest(spots, func(s: Array) -> float: return absf(s[1] - want))
		var won := true
		for s: Array in [best, spots[0]]:
			var end := _fight(p, fauna, s[0], s[1], rng)
			if end == 2:
				return [-1, 0, deaths + p.members.size()]
			won = won and end == 0
		if won and rng.random() < 0.5:
			_pay(p, clampi(Rules.rounded(best[1]), 1, 8))
		deaths += p.members.filter(func(h: Hero) -> bool: return not h.alive()).size()
		_night(p, towns.at(site, p, day * 1440 + 480), towns, day * 1440 + 1200)
		for h: Hero in p.members:
			while h.alive() and h.can_level_up():
				h.level_up(rng)
			if h.alive():
				h.realm = maxi(h.realm, Realms.at(h.level))
		if day + 1 in [5, 10, 20]:
			early.get_or_add(day + 1, []).append(p.level())
		if p.level() >= UNTIL:
			for d: int in [5, 10, 20]:
				if d > day + 1:
					early.get_or_add(d, []).append(p.level())
			return [day + 1, Purse.total(p), deaths]
	return [DAYS, Purse.total(p), deaths]


func _pay(p: Party, level: int) -> void:
	var q := QuestBook.Quest.new()
	q.level = level
	q.xp = QuestBook.MONSTERS.cull * Monster.derive("quest", "quest", level, [], "medium", [2, 3]).xp
	var all := QuestBook.shares(q, p)
	for h: Hero in all:
		h.gold += int((QuestBook.GOLD.cull[0] + QuestBook.GOLD.cull[1] * level) / all.size())
		h.gain_xp(all[h], false)


## 0 won, 1 ran, 2 never came back
func _fight(p: Party, fauna: Fauna, tile: int, level: float, rng: PyRandom) -> int:
	var fierce := fauna.shares(tile, level, "land").filter(func(r: Array) -> bool: return not r[0].benign)
	if fierce.is_empty():
		return 0
	var kind: Dictionary = rng.weighted(fierce.map(func(r: Array) -> Dictionary: return r[0]), fierce.map(func(r: Array) -> float: return r[1]))
	var heads := rng.randint(kind.group[0], kind.group[1])
	var foes := []
	for _k in range(mini(heads, 8)):
		foes.append([kind, maxi(1, Rules.rounded(level + rng.uniform(-0.5, 0.5))), ""])
	var e := Encounter.against(p, foes, rng.below(1 << 30))
	e.award_xp = false
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	while e.winner == "" and e.round_no < 60:
		var standing := p.members.filter(func(h: Hero) -> bool: return h.in_fight())
		var orders := {}
		if Encounter._fitness(p.members) < RUN_BELOW or up - standing.size() >= 2:
			for h: Hero in standing:
				orders[h] = Order.of(Order.FLEE)
		e.play(orders)
	if e.winner == "party":
		for h: Hero in e.shares:
			h.gain_xp(e.shares[h], false)
	return 0 if e.winner == "party" else 2 if e.winner == "monsters" else 1


func _night(p: Party, t: Towns.Town, towns: Towns, minutes: int) -> void:
	if t.temple:
		for h: Hero in p.members:
			if not h.alive():
				towns.raise_dead(t, h, p, minutes)
	var inn := false
	for room: Dictionary in towns.rooms(t):
		if not inn and towns.take_room(t, room, p).ok:
			inn = true
	for h: Hero in p.members:
		if h.alive():
			h.conditions.clear()
			h.stamina = h.max_stamina
			h.hp = h.max_hp if inn else mini(h.max_hp, h.hp + h.max_hp / 3)      # in the open, hungry and cold
			for r: String in h.sp:
				h.sp[r][0] = h.sp[r][1] if inn else mini(h.sp[r][1], h.sp[r][0] + h.sp[r][1] / 3)
