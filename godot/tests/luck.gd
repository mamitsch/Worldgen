extends SceneTree
## How do parties get on after a beginning with good or bad luck? Every party fights two packs of wild creatures a day near the place where it
## began, brings home a quest every other day, sleeps at the inn or in the open, and has its dead called back when it can pay, until it is of
## level ``Fortune.UNTIL``: godot --headless --path godot -s tests/luck.gd -- [RUNS] [FORTUNE]

const DAYS := 60
const RUN_BELOW := 0.4
const PACKS := 2

var w: World
var made_up := true                     # does bad luck give anything in return?


func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var runs := int(args[0]) if args else 40
	w = World.new(3, 65)
	w.generate()
	print("fortune              lost   days to level %d   gold then   times somebody died" % Fortune.UNTIL)
	var only := args[1] if args.size() > 1 else ""
	for key: String in ["quiet", "patron", "plenty", "teacher", "find", "want", "robbed", "restless"]:
		if only in ["", key]:
			_row(key, runs)
	made_up = false
	print("and with nothing in return:")
	for key: String in ["want", "robbed", "restless"]:
		if only in ["", key]:
			_row(key, runs)
	quit(0)


var early := {}                         # level at the end of day 10, for the first days are the hard ones


func _row(key: String, runs: int) -> void:
	var lost := 0
	var days := []
	var gold := []
	var died := 0
	early = {}
	for k in range(runs):
		var end := _run(key, k)
		died += end[2]
		if end[0] < 0:
			lost += 1
		else:
			days.append(end[0])
			gold.append(end[1])
	var mean := func(a: Array) -> float: return a.reduce(func(x: float, y: float) -> float: return x + y, 0.0) / maxi(1, a.size())
	print("%-18s %5d %%  %10.1f  %14d  %10.1f    level %.1f after 10 days, %.1f after 20, %d %% lost by then" % [key, 100 * lost / runs, mean.call(days), mean.call(gold), died / float(runs), mean.call(early.get(10, [])), mean.call(early.get(20, [])), 100 - 100 * early.get(20, []).size() / runs])


## [days it took or -1 when the party was lost, gold, deaths]
func _run(key: String, k: int) -> Array:
	var rng := Lattice.rng(["luck", k])
	var start: Vector2i = w.starts[k % w.starts.size()]
	var site := w.layout.site_in(start.y * w.w + start.x)
	var p := Party.ready_made(k)
	for h: Hero in p.members:
		Minor.decide(h)
	Ranks.arrange(p)
	Camp.outfit(p)
	Fortune.befall(p, w, site, key)
	var towns := Towns.new(w)
	var fauna := Fauna.new(w, start * World.TILE + Vector2i.ONE * (World.TILE / 2), Callable())
	var tile := start.y * w.w + start.x
	var deaths := 0
	for day in range(DAYS):
		var bad := Fortune.bad(p) if made_up else 0
		var level := clampf(floorf(p.level()), 2.0, 5.0)     # it goes where it can learn something
		if level < 4:                                       # still near the place
			level += Fortune.unrest(p)
		var won := true
		for _n in range(PACKS):
			var end := _fight(p, fauna, tile, level, rng, 1 + Fortune.LEARNS * bad)
			if end == 2:
				return [-1, 0, deaths + p.members.size()]
			won = won and end == 0
		if won and rng.random() < 0.5 * (1 + Fortune.WORK * bad / 6.0):      # a quest is done; six notices are usual, and more where luck is bad
			_pay(p, level, bad)
		deaths += p.members.filter(func(h: Hero) -> bool: return not h.alive()).size()
		_night(p, towns.at(site, p, day * 1440 + 480), towns, day * 1440 + 1200)
		for h: Hero in p.members:
			while h.alive() and h.can_level_up():
				h.level_up(rng)
			if h.alive():
				h.realm = maxi(h.realm, Realms.at(h.level))
		if day + 1 in [10, 20]:
			early.get_or_add(day + 1, []).append(p.level())
		if p.level() >= Fortune.UNTIL:
			for d: int in [10, 20]:
				if d > day + 1:
					early.get_or_add(d, []).append(p.level())
			return [day + 1, Purse.total(p), deaths]
	return [DAYS, Purse.total(p), deaths]


func _pay(p: Party, level: float, bad: int) -> void:
	var xp: float = QuestBook.MONSTERS.cull * Monster.derive("quest", "quest", int(level), [], "medium", [2, 3]).xp
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive())
	for h: Hero in up:
		h.gold += int((QuestBook.GOLD.cull[0] + QuestBook.GOLD.cull[1] * level) * (1 + Fortune.PAYS * bad) / up.size())
		h.gain_xp(int((1 + Fortune.LEARNS * bad) * minf(xp * Rules.xp_share(h.level, int(level)) / up.size(), QuestBook.LEVEL_SHARE * (h.xp_for(h.level + 1) - h.xp_for(h.level)))), false)


## 0 won, 1 ran, 2 never came back
func _fight(p: Party, fauna: Fauna, tile: int, level: float, rng: PyRandom, learns: float) -> int:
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
			h.gain_xp(int(e.shares[h] / Fortune.learns(p) * learns), false)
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
