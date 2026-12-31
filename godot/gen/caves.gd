class_name Caves
extends RefCounted
## Natural caves and where they open to the surface. Only in the Godot game.
##
## Tunnels wind through the rock wherever a slow noise is close to its middle. They are there within some columns of a mouth and around the cities in
## the mountains; elsewhere the rock is whole. A tile of the world has one mouth at most: most often in mountains and hills.

const REACH := 80                       # columns around a mouth in which there are tunnels
const CHANCE := {"mountain": 0.7, "hills": 0.5}
const ELSEWHERE := 0.2                  # and always beside a tile in which a party can start
const NOT_IN := ["wetland", "glacier"]
const ROOMY := 700                      # columns a cave has at least
const HALL := 3.6                       # around the mouth

var _world: World
var _seed: int
var _mouths := {}                       # tile -> Vector2i, or null


func _init(world: World) -> void:
	_world = world
	_seed = world.seeded(["caves"])


## Is there a tunnel in this column, if this is a place with caves?
static func hollow(gx: int, gy: int, seed_: int) -> bool:
	return absf(Lattice.noise3(gx / 23.0, gy / 23.0, 1.5, seed_, 1 << 20) - 0.5) < 0.028 + 0.03 * Lattice.noise3(gx / 9.0, gy / 9.0, 7.5, seed_, 1 << 20)


## The mouth in a tile, or null. ``x`` may be on any lap around the planet.
func mouth(x: int, y: int) -> Variant:
	if y < 0 or y >= _world.h or _world.edition == 0:
		return null
	x = posmod(x, _world.w)
	var tile := y * _world.w + x
	if not _mouths.has(tile):
		_mouths[tile] = _find(tile, Vector2i(x, y))
	return _mouths[tile]


func _find(tile: int, at: Vector2i) -> Variant:
	var kind: String = Biomes.CATEGORY[_world.f.biome[tile]]
	var full := _world.trial != null and _world.trial.holds(at)      # there a cave may lie in the tile of a town
	if _world.f.ocean[tile] or _world.f.water[tile] != World.WATER_NONE or kind in NOT_IN or (not full and (_world.layout.site_in(tile) != null or _world.segments.has(tile))):
		return null
	var rng := Lattice.rng(["cave mouth", _world.seed_value, tile])
	if rng.random() >= CHANCE.get(kind, ELSEWHERE) and not _world.starts.any(func(s: Vector2i) -> bool: return maxi(absi(s.x - at.x), absi(s.y - at.y)) <= 1):
		return null
	var edge := REACH + 20
	var lie := Relief.new(_world)
	for _k in range(60):
		var p := at * World.TILE + Vector2i(rng.randint(edge, World.TILE - edge), rng.randint(edge, World.TILE - edge))
		if full and not _world.trial.clear(p, REACH):
			continue
		if hollow(p.x, p.y, _seed) and not lie.drowned(p.x, p.y) and not (_world.cliffs and _world.cliffs.rough(p)) and _roomy(p) and _dry(p):
			return p
	return null


## The ground itself has the last word, for brooks and ponds are only there.
func _dry(p: Vector2i) -> bool:
	var g := Ground.new(_world, p.x / World.CHUNK, p.y / World.CHUNK)
	g.work()
	for d: Vector2i in [Vector2i.ZERO, Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
		var at := Vector2i(clampi(posmod(p.x, World.CHUNK) + d.x, 0, World.CHUNK - 1), clampi(posmod(p.y, World.CHUNK) + d.y, 0, World.CHUNK - 1))
		var i := at.y * World.CHUNK + at.x
		if g.wet[i] or g.ice[i]:
			return false
	return true


## Do the tunnels lead anywhere from here?
func _roomy(from: Vector2i) -> bool:
	var seen := {from: true}
	var row := [from]
	while row and seen.size() < ROOMY:
		var p: Vector2i = row.pop_back()
		for d: Vector2i in [Vector2i.UP, Vector2i.DOWN, Vector2i.LEFT, Vector2i.RIGHT]:
			var q := p + d
			if not seen.has(q) and Vector2(q - from).length() < REACH and hollow(q.x, q.y, _seed):
				seen[q] = true
				row.append(q)
	return seen.size() >= ROOMY


## All mouths within some columns of a place, on the lap of that place.
func around(at: Vector2i, reach: int) -> Array:
	var out := []
	for y in range(floori(float(at.y - reach) / World.TILE), floori(float(at.y + reach) / World.TILE) + 1):
		for x in range(floori(float(at.x - reach) / World.TILE), floori(float(at.x + reach) / World.TILE) + 1):
			var m: Variant = mouth(x, y)
			if m != null:
				var p: Vector2i = m + Vector2i(floori(float(x) / _world.w) * _world.voxels(), 0)
				if maxi(absi(p.x - at.x), absi(p.y - at.y)) <= reach:
					out.append(p)
	return out


## Is a column part of a cave? ``mouths``: those around it.
func open(at: Vector2i, mouths: Array) -> bool:
	for m: Vector2i in mouths:
		var far := Vector2(at - m).length()
		if far < HALL or (far < REACH and hollow(at.x, at.y, _seed)):
			return true
	return false
