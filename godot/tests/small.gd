extends SceneTree
## Who of the small animals lives where, what a stroke at them does and what it brings: godot --headless --path godot -s tests/small.gd

const STROKES := 1500                   # at each kind

var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func _init() -> void:
	Tables.warm()
	var kinds: Array = Tables.of("small")
	for k: Dictionary in kinds:
		var pictures := ["swallow_up", "swallow_down"] if k.picture == "swallow" else [k.picture] + ([k.picture + "_up", k.picture + "_down"] if k.has("wings") else [])
		check("%s: its pictures, words and lands are there, and what it leaves is bait or a reagent somebody uses" % k.key, pictures.all(func(p: String) -> bool: return Strokes.has("small/" + p))
			and k.finds.all(func(f: Array) -> bool: return Rules.item(f[0]).has("bait") or Crafts.all().values().any(func(r: Crafts.Recipe) -> bool: return r.needs.any(func(n: Array) -> bool: return n[0] == f[0]))) and k.group[1] < SmallLife.NUMBERS.size() and k.habitats.all(func(h: String) -> bool: return h == "town" or h in Biomes.KEYS))
	for home: String in ["town"] + Biomes.KEYS.slice(Biomes.GLACIER):
		var warm: float = {"glacier": -12.0, "tundra": -6.0, "taiga": 0.0, "mountain": 2.0, "jungle": 26.0, "desert_sand": 26.0}.get(home, 13.0)
		var by := [false, true].map(func(night: bool) -> int: return SmallLife.kinds_for(home, warm, night, false).size())
		check("%-16s has %d kinds by day and %d by night" % [home, by[0], by[1]], by[0] > 0 and (by[1] > 0 or home == "glacier"))
	check("day and night begin when the creatures think so", SmallLife.time_of(299) + 1 == SmallLife.time_of(300) and SmallLife.time_of(1259) + 1 == SmallLife.time_of(1260) and SmallLife.time_of(1439) == SmallLife.time_of(1440))

	var w := World.new(7, 33)
	w.generate()
	var land := LandView.new()
	land.world = w
	var life := SmallLife.new(w)
	var patches := 0
	var there := {}
	var slow := 0
	var wrong := 0
	for k in range(60):
		var tile := int(Lattice.point(k, 1, 0, 3) * w.w * w.h)
		if w.f.biome[tile] <= Biomes.LAKE:
			continue
		land.party = Vector2i(tile % w.w, tile / w.w) * World.TILE + Vector2i(384, 384)
		for y in range(-1, 2):
			for x in range(-1, 2):
				land.ground(LandView.chunk_of(land.party) + Vector2i(x, y))
		for minutes: int in [720, 1380]:
			for _t in range(26):
				var began := Time.get_ticks_usec()
				life.tend(land, minutes)
				slow = maxi(slow, Time.get_ticks_usec() - began)
			patches += life.groups.size()
			for g: SmallLife.Group in life.groups.values():
				if g:
					there[g.kind.key] = there.get(g.kind.key, 0) + 1
					wrong += int(g.kind.when == ("night" if minutes == 720 else "day") or not life._fits(land, land.party + life.gap(land.party, g)))
	var all: int = there.values().reduce(func(a: int, b: int) -> int: return a + b, 0)
	print("      %d groups on %d patches: %s; at most %.1f ms a frame" % [all, patches, there, slow / 1000.0])
	check("some patches have them, most do not", all > patches * 0.1 and all < patches * 0.5)
	check("nobody is there at the wrong time or in the wrong place", wrong == 0)

	var party := Party.ready_made(7)
	var before := party.members.map(func(m: Hero) -> int: return m.xp)
	print("      %-14s one hit in  brings something in  worth, of a hundred strokes" % "")
	for k: Dictionary in kinds:
		var none := 0
		var whole := 0
		var finds := 0
		var worth := 0.0
		for i in range(STROKES):
			if i % 20 == 0:
				party = Party.ready_made(7)
			var g := SmallLife.Group.new()
			g.key = "x"
			g.kind = k
			g.at = Vector2i(i, 7)
			g.many = int(k.group[0]) + i % int(k.group[1] - k.group[0] + 1)
			var done := life.strike(party, g, i)
			none += int(done.hits == 0)
			whole += int(done.hits == g.many and g.many >= SmallLife.SWARM)
			for t: Array in done.items:
				worth += t[0].value * t[1]
			finds += int(done.items.size() > 0)
			if i < 2:
				print("        ", done.text)
		print("      %-14s %3.0f  %3.0f  %4.0f gold" % [k.key, 100.0 - 100.0 * none / STROKES, 100.0 * finds / STROKES, 100.0 * worth / STROKES])
		check("%s: some strokes hit and some do not, no swarm dies out, and finds stay small" % k.key, none > STROKES * 0.03 and none < STROKES * 0.9 and whole == 0 and finds > 0 and finds < STROKES * 0.55 and worth < 4.0 * STROKES)
	await _catching(kinds, life)
	check("nobody learns anything from it", party.members.map(func(m: Hero) -> int: return m.xp) == before)
	land.free()
	print("all well" if bad == 0 else "%d things are WRONG" % bad)
	quit(int(bad > 0))


## Plays the game of catching as somebody would whose finger follows the eye by a quarter of a second, and not always to the same moment.
func _play(g: SmallLife.Group, who: Hero, dice: int) -> Catching:
	var rng := RandomNumberGenerator.new()
	rng.seed = dice
	var game := Catching.new(g, who, 1.0, dice)
	var seen := []                                           # [when the finger comes down, the hole]
	var known := {}
	var now := 0.0
	while not game.over:
		game.step(1 / 60.0)
		now += 1 / 60.0
		if game.flies:
			var there := game.quarry.filter(func(q: Catching.Quarry) -> bool: return q.caught < 0 and q.at.distance_to(game.net) < game.wide * 0.8).size()
			if seen.is_empty() and game.closed == 0 and there >= (1 if game.quarry.size() - game.caught() < 4 else 2):
				seen.append([now + rng.randfn(0.27, 0.05), -1])
		else:
			for i in range(game.holes.size()):
				var h := game.holes[i]
				if h.who and h.out > 0.1 and known.get(i) != h.who:
					seen.append([now + rng.randfn(0.55, 0.13), i])
				known[i] = h.who if h.who and h.out > 0.1 else null
		for s: Array in seen.duplicate():
			if s[0] <= now:
				game.reach_for(s[1])
				seen.erase(s)
	return game


## Catching has to be worth the trouble, a game of skill that a nimble hero makes easier, and the numbers have to add up.
func _catching(kinds: Array, life: SmallLife) -> void:
	print("      %-14s caught of all, clumsy and nimble  worth, of a hundred games  (and of a hundred strokes)" % "")
	for k: Dictionary in kinds:
		var share := {13: 0.0, 21: 0.0}
		var worth := {"catch": 0.0, "strike": 0.0}
		var wrong := 0
		var secs := 0.0
		const GAMES := 40
		for dex: int in share:
			for i in range(GAMES):
				var party := Party.ready_made(7)
				var who := SmallLife.striker(party)
				who.attributes.dex = dex
				var g := SmallLife.Group.new()
				g.key = "y"
				g.kind = k
				g.at = Vector2i(i, 9)
				g.many = int(k.group[0]) + i % int(k.group[1] - k.group[0] + 1)
				var many := g.many
				var game := _play(g, who, i * 7 + dex)
				var n := game.caught()
				secs += game.whole - game.time
				share[dex] += n / float(game.quarry.size()) / GAMES
				wrong += int(n > game.quarry.size() or game.tries < 0 or game.time < 0)
				var done := life.caught(party, g, n, i)
				wrong += int(done.items.reduce(func(sum: int, t: Array) -> int: return sum + t[1], 0) > n or g.many != maxi(0, many - n) or done.text == "")
				if i < 2 and dex == 13:
					print("        ", done.text)
				var other := SmallLife.Group.new()
				other.kind = k
				other.key = "z"
				other.at = Vector2i(i, 11)
				other.many = many
				for t: Array in done.items:
					worth.catch += t[0].value * t[1]
				for t: Array in life.strike(party, other, i).items:
					worth.strike += t[0].value * t[1]
		print("      %-14s %3.0f %3.0f   %4.0f gold (%.0f)   %.0f s" % [k.key, 100 * share[13], 100 * share[21], worth.catch / GAMES * 50, worth.strike / GAMES * 50, secs / GAMES / 2])
		check("%s: some are caught and some are not, a nimble hero catches more, and it brings more than a stroke" % k.key, wrong == 0 and share[13] > 0.2 and share[21] < 0.98 and share[21] > share[13] and worth.catch > worth.strike)
		await process_frame
