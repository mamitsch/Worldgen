class_name Below
extends Ground
## A chunk of the world under the mountains: rock with its ore, caves, and the halls of those who live there.
## What is ``solid`` can be dug away. Heights count from the floor, which is level everywhere.

const DEEP := 24                        # heights below the ground
const HIGH := 3                         # of the walls
const WILD := 56                        # columns around a city in which there are caves nobody has cut

var dug := {}                           # Vector2i in the chunk -> true: what the party took away
var _z := 0
var _halls: Array
var _wild := []                         # frames in which caves may lie
var _seed: int
var _mouths: Array                      # of natural caves around here
var _mushrooms := []


func _init(world: World, chunk_x: int, chunk_y: int) -> void:
	super(world, chunk_x, chunk_y)
	solid.resize(S * S)
	var at := Vector2i(cx * S + S / 2, cy * S + S / 2)
	_z = maxi(World.Z_MAGMA + 8, _lie.height(at.x, at.y, _lie.corners(at.x, at.y)) - DEEP)
	_near = world.veins().around(Vector2i(cx, cy), _z, _z + HIGH)
	_halls = world.layout.halls_near(Vector2i(cx, cy))
	_seed = world.seeded(["caves"])
	_mouths = world.caves().around(at, Caves.REACH + S)
	for s: Dictionary in Tables.of("flora"):
		if "cavern1" in s.habitats:
			_mushrooms.append(s)


## How much rock lies above a column, in heights.
func roof(i: int) -> int:
	return raw[i] - _z


func work(budget: int = 1 << 60) -> bool:
	var until := Time.get_ticks_usec() + budget
	var around := _world.voxels()
	while _row < S and Time.get_ticks_usec() < until:
		var ly := _row
		_row += 1
		for lx in range(S):
			var i := ly * S + lx
			var gx := cx * S + lx
			var gy := cy * S + ly
			var what := -1
			var wild := false
			var built := false
			for h: Halls in _halls:
				var at := Vector2i(h.corner.x + posmod(gx - h.corner.x + around / 2, around) - around / 2, gy)
				what = maxi(what, h.cell(at))
				built = built or _taken(h, at)
				wild = wild or Rect2i(h.corner, Vector2i(h.side, h.side)).grow(WILD).has_point(at)
			if what <= Halls.ROCK and (_mouths and _world.caves().open(Vector2i(gx, gy), _mouths) or wild and Caves.hollow(gx, gy, _seed)):
				what = Halls.FLOOR if what != Halls.ROCK or not built else what
			tiles[i] = _lie.owner(gx, gy)
			if not _columns.has(tiles[i]):
				_columns[tiles[i]] = Geology.column(_world, tiles[i] % _world.w, tiles[i] / _world.w)
			var col: Dictionary = _columns[tiles[i]]
			var surf := maxi(_z + DEEP / 2, _lie.height(gx, gy, _lie.corners(gx, gy)))
			var rock := Ground._stuff(col, surf + col.thick, _z, gx / _strata[0], gy / _strata[0], _strata_seed, _strata[1])
			top[i] = rock
			raw[i] = surf
			surface[i] = 0
			if what == Halls.WATER:
				wet[i] = 1
			elif what == Halls.PAVED:
				top[i] = "paved"
			elif what == Halls.FLOOR:
				var u := Lattice.point(gx, gy, 0, _plant_seed)
				if u < 0.035 and not built and _mushrooms:
					var kinds := _mushrooms.filter(func(s: Dictionary) -> bool: return s.tree == (u < 0.008))
					var grows: Dictionary = kinds[int(Lattice.point(gx, gy, 1, _species_seed) * kinds.size())]
					if not Herbs.missing(grows, gx, gy, _species_seed):
						plants[Vector2i(lx, ly)] = grows
			elif not dug.has(Vector2i(lx, ly)):
				solid[i] = 1
				surface[i] = HIGH
				for z in range(_z, _z + HIGH + 1):
					top[i] = Veins.mineral(_near, gx, gy, z, surf, rock)
					if top[i] != rock:
						break
			level[i] = surface[i]
	return _row == S


## Whether something stands there, so that nothing grows through its roof.
func _taken(h: Halls, at: Vector2i) -> bool:
	for box: Rect2i in _world.layout.boxes_of(h.site):
		if box.has_point(at):
			return true
	return false


## Takes the rock from a column.
func dig(spot: Vector2i) -> void:
	dug[spot] = true
	var i := spot.y * S + spot.x
	if solid[i]:
		solid[i] = 0
		surface[i] = 0
		level[i] = 0
		var col: Dictionary = _columns[tiles[i]]
		var at := Vector2i(cx * S + spot.x, cy * S + spot.y)
		top[i] = Ground._stuff(col, raw[i] + col.thick, _z, at.x / _strata[0], at.y / _strata[0], _strata_seed, _strata[1])
