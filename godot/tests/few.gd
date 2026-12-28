extends SceneTree
## Small parties learn more, and find monsters that live alone: godot --headless --path godot -s tests/few.gd -- [SEED]

var world: World
var grounds := {}
var bad := 0


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func ground(c: Vector2i) -> Ground:
	if not grounds.has(c):
		grounds[c] = Ground.new(world, c.x, c.y)
	return grounds[c]


## What each of so many heroes of level 30 learns from the same dead ogres.
func learnt(size: int, foe: int) -> int:
	var p := Party.ready_made(5)
	p.members.assign(p.members.slice(0, size))
	for h: Hero in p.members:
		h.rise_to(30)
	var ogres: Array = range(3).map(func(k: int) -> Monster: return Monster.spawn(Monster.derive("ogre", "Ogre", foe, ["giant"], "large", [1, 1]), Lattice.rng(["ogre", k])))
	var before: int = p.members[0].xp
	var e := Encounter.new(p.members, [ogres], 1)
	for m: Monster in ogres:
		m.die()
	while e.winner == "":
		e.play({})
	return p.members[0].xp - before


func _angry(life: Life, b: Life.Being) -> bool:
	b.trail = life.time + 10
	return life.attacks(b)


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	Tables.warm()
	var got := {}
	for foe: int in [28, 22]:
		got[foe] = range(1, 7).map(func(n: int) -> int: return learnt(n, foe))
		print("      each learns from three ogres of level %d, one to six heroes: %s" % [foe, got[foe]])
		check("the fewer, the more, up to a level at once", range(5).all(func(i: int) -> bool: return got[foe][i] >= got[foe][i + 1] and (i < 2 or got[foe][i] > got[foe][i + 1])))
	check("three learn more than twice what six do", got[28][2] > 2 * got[28][5])
	check("and even more from what is weaker", got[22][2] * got[28][5] > got[28][2] * got[22][5])
	Ranks.on = false
	check("not by the rules of the Python game", Rules.few(3) == 1.0 and Rules.xp_share(8, 4, 3) == Rules.xp_share(8, 4))
	Ranks.on = true
	world = World.new(int(args[0]) if args and args[0].is_valid_int() else 7, 33)
	world.generate()
	var fauna := Fauna.new(world, world.start_tile() * World.TILE + Vector2i.ONE * 8, ground)
	var life := Life.new(world, fauna, ground)
	var alone := 0
	var packs := {}
	var above := {true: [], false: []}                      # levels above the land: of those that live alone, and of the packs
	var starts := 0
	for k in range(64):
		var cell := fauna.home + Vector2i(k % 8 - 4, k / 8 - 4)
		for c: Fauna.Creature in fauna.populate(cell):
			if not c.species.benign:
				above[c.group.begins_with(Fauna.STRAY)].append(c.level - fauna.level_at(c.x, c.y, cell))
			if c.group.begins_with(Fauna.STRAY):
				alone += 1
			else:
				packs[c.group] = true
	for b: Life.Being in life.beings:
		starts += int(b.group.begins_with(Fauna.STRAY) and life.attacks(b))
	print("      in 64 cells: %d live alone, beside %d packs and herds" % [alone, packs.size()])
	check("some monsters live alone, but far fewer than packs and herds", alone > 0 and alone < packs.size() / 2)
	var mean := func(v: Array) -> float: return v.reduce(func(a: float, b_: float) -> float: return a + b_, 0.0) / maxi(1, v.size())
	print("      levels above the land: alone %.1f, in packs %.1f" % [mean.call(above[true]), mean.call(above[false])])
	check("they are no stronger than one of a pack", mean.call(above[true]) <= mean.call(above[false]) + 0.3)
	var b := Life.Being.new()
	b.species = fauna.strays(fauna._lie.owner(world.start_tile().x * World.TILE, world.start_tile().y * World.TILE), 4.0)[0][0]
	b.group = Fauna.STRAY + ":1:1"
	check("and start no fight", not life.attacks(b) and starts == 0)
	check("but one that was attacked and fled from follows", _angry(life, b))
	var came := 0
	var met := 0
	var home := fauna.home
	for c: Fauna.Creature in fauna.populate(home + Vector2i(2, 1)) + fauna.populate(home + Vector2i(-2, 1)) + fauna.populate(home + Vector2i(1, -2)):
		if not c.group.begins_with(Fauna.STRAY) or met >= 6:
			continue
		var there := Life.new(world, fauna, ground)
		there.party_level = 1.0
		there.wake(fauna.cell_of(Vector2i(c.x, c.y)))
		there.party = Vector2i(c.x + 4, c.y)
		there.party_there = true
		met += 1
		for _k in range(20):
			there.step()
			came += there.beings.filter(func(o: Life.Being) -> bool: return o.group == c.group and o.mood == Life.CHASE).size()
	check("they do not come at the party either, %d met" % met, came == 0)
	print("all well" if bad == 0 else "%d things are wrong" % bad)
	quit(int(bad > 0))
