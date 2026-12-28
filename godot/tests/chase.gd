extends SceneTree
## How long a party runs behind shy animals until it has one, with and without the territory they flee in:
## godot --headless --path godot -s tests/chase.gd -- [WORLD] [CELLS]
const LONGEST := 300

var world: World
var grounds := {}


func ground(c: Vector2i) -> Ground:
	if not grounds.has(c):
		grounds[c] = Ground.new(world, c.x, c.y)
	return grounds[c]


func _init() -> void:
	var args := OS.get_cmdline_user_args()
	Tables.warm()
	world = World.new(int(args[0]) if args else 7, 33)
	world.generate()
	var fauna := Fauna.new(world, world.start_tile() * World.TILE + Vector2i.ONE * 8, ground)
	var rows := {false: [], true: []}
	var far := {false: 0, true: 0}
	var hurdles := 0
	for k in range(int(args[1]) if args.size() > 1 else 12):
		var cell := fauna.home + Vector2i(k % 4 - 1, k / 4 - 1)
		for ranks: bool in [false, true]:
			Ranks.on = ranks
			for pick in range(4):
				var life := Life.new(world, fauna, ground)
				life.party_level = 1.0
				for c: Vector2i in [cell, cell + Vector2i(1, 0), cell + Vector2i(0, 1), cell + Vector2i(1, 1)]:
					for y in range(4):
						for x in range(4):
							ground(c * 4 + Vector2i(x, y))
					life.wake(c)
				var shy: Array = life.beings.filter(func(b: Life.Being) -> bool: return b.species.temper == "shy" and b.domain == Life.LAND and life.beings.size() > 0)
				if shy.size() <= pick * 5:
					continue
				var prey: Life.Being = shy[pick * 5]
				var from := Vector2i(prey.x, prey.y)
				life.party = from + Vector2i(6, 0)
				life.party_there = true
				var t := 0
				while t < LONGEST and maxi(absi(prey.x - life.party.x), absi(prey.y - life.party.y)) > 1 and not prey.dead:
					var d := Vector2i(signi(prey.x - life.party.x), signi(prey.y - life.party.y))
					for way: Vector2i in [d, Vector2i(d.x, 0), Vector2i(0, d.y)]:
						if way != Vector2i.ZERO and life._stand(Life.LAND, posmod(life.party.x + way.x - life._ox, world.voxels()), life.party.y + way.y - life._oy) != Life.NOWHERE or t == 0:
							life.party += way
							break
					life.step()
					t += 1
				if prey.dead:
					continue
				hurdles += int(t == LONGEST and ranks)
				rows[ranks].append(t)
				far[ranks] = maxi(far[ranks], maxi(absi(prey.x - from.x), absi(prey.y - from.y)))
	for ranks: bool in [false, true]:
		var r: Array = rows[ranks]
		r.sort()
		if r:
			print("%s: %d chases, half are over after %d minutes, nine in ten after %d; %d not caught in %d minutes; farthest %d columns away" % ["with a territory" if ranks else "as in the Python game", r.size(), r[r.size() / 2], r[r.size() * 9 / 10], r.count(LONGEST), LONGEST, far[ranks]])
	print("all well" if hurdles * 10 < rows[true].size() and rows[true][rows[true].size() / 2] >= 5 else "WRONG")
	quit()
