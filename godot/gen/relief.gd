class_name Relief
extends RefCounted
## The lie of the land for single columns: how high the untouched ground is, and whose stone lies under it.

const WARP := 110.0

var world: World
var _detail: Array
var _detail_seeds: PackedInt64Array
var _broad := PackedInt64Array()
var _warp: Array
var _warp_x: PackedInt64Array
var _warp_y: PackedInt64Array


static func scaled(of: World, scale: float) -> Array:
	var period := maxi(1, int(Grid.rint(of.voxels() / scale)))
	return [float(of.voxels()) / period, period]


func _init(of: World) -> void:
	world = of
	_detail = scaled(world, 96.0)
	_detail_seeds = Lattice.octave_seeds(world.seeded(["detail"]), 5)
	_warp = scaled(world, 220.0)
	_warp_x = Lattice.octave_seeds(world.seeded(["warp_x"]), 3)
	_warp_y = Lattice.octave_seeds(world.seeded(["warp_y"]), 3)


## The four tiles around a column and their shares; the same for every map.
func corners(gx: int, gy: int) -> Array:
	var u := float(gx) / World.TILE - 0.5
	var v := clampf(float(gy) / World.TILE - 0.5, 0, world.h - 1)
	var y0 := mini(int(v), world.h - 2)
	var xf := floorf(u)
	var fx := u - xf
	var fy := v - y0
	var x0 := posmod(int(xf), world.w)
	var x1 := posmod(int(xf) + 1, world.w)
	return [y0 * world.w + x0, y0 * world.w + x1, (y0 + 1) * world.w + x0, (y0 + 1) * world.w + x1,
		(1 - fx) * (1 - fy), fx * (1 - fy), (1 - fx) * fy, fx * fy]


static func between(map: Variant, c: Array) -> float:
	return map[c[0]] * c[4] + map[c[1]] * c[5] + map[c[2]] * c[6] + map[c[3]] * c[7]


func height(gx: int, gy: int, c: Array) -> int:
	var rough := clampf(between(world.f.slope, c) * 0.25, 12.0, 320.0)
	var fine := Lattice.fbm(gx / _detail[0], gy / _detail[0], 0.0, _detail_seeds, _detail[1]) - 0.5
	return clampi(int(World.Z_SEA + floorf((between(world.f.elevation, c) + 2.0 * rough * fine) / World.METERS_PER_Z)), World.Z_MAGMA + 24, World.Z_TOP - 2)


## The height without the finest folds of the land, and not rounded.
func smooth(gx: int, gy: int, c: Array) -> float:
	if _broad.is_empty():
		_broad = _detail_seeds.slice(0, 3)
	var rough := clampf(between(world.f.slope, c) * 0.25, 12.0, 320.0)
	return World.Z_SEA + (between(world.f.elevation, c) + 2.0 * rough * (Lattice.fbm(gx / _detail[0], gy / _detail[0], 0.0, _broad, _detail[1]) - 0.5)) / World.METERS_PER_Z


## The tile whose stone a column has; the borders are bent, so that they do not run straight.
func owner(gx: int, gy: int) -> int:
	var x: float = gx / _warp[0]
	var y: float = gy / _warp[0]
	var wx := (Lattice.fbm(x, y, 3.7, _warp_x, _warp[1]) - 0.5) * 2 * WARP
	var wy := (Lattice.fbm(x, y, 9.1, _warp_y, _warp[1]) - 0.5) * 2 * WARP
	return clampi(floori((gy + wy) / World.TILE), 0, world.h - 1) * world.w + posmod(floori((gx + wx) / World.TILE), world.w)


func drowned(gx: int, gy: int) -> bool:
	return height(gx, gy, corners(gx, gy)) <= World.Z_SEA or world.f.lake[owner(gx, gy)] >= 0
