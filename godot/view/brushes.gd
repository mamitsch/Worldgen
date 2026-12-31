class_name Brushes
extends RefCounted
## What ``Masonry`` paints buildings with. It speaks of points in space, x to the east, y to the south and z up, in columns from the north-west
## corner of the building; a brush lays them onto its sheet: ``Slanted`` for the land, ``Facing`` for a town behind a fight, ``Solid`` for a view
## with a camera in it, which needs all sides of a building and not only those that look at us.


## Seen from the south-east and above, as ``LandView`` has it. What is painted later lies on top.
class Slanted:
	var ink: InkMesh
	var pictures: InkMesh
	var whole := false                    # all sides are wanted, also those nobody sees from here
	var high := 0.0                       # the highest point so far
	var bodies: Array[PackedVector2Array] = []      # outlines on the sheet of what one cannot see through, see ``body``

	func _init(ink_: InkMesh, pictures_: InkMesh) -> void:
		ink = ink_
		pictures = pictures_

	func at(p: Vector3) -> Vector2:
		return SlantTown.at(p.x, p.y, p.z)

	## Whether a face with this normal looks at us.
	func sees(n: Vector3) -> bool:
		return n.x + n.y + 0.818 * n.z > 0.001

	## Notes a box as something that hides who stands behind it.
	func body(box: Rect2, low: float, top: float) -> void:
		var a := box.position
		var e := box.end
		bodies.append(PackedVector2Array([Vector3(a.x, e.y, low), Vector3(e.x, e.y, low), Vector3(e.x, a.y, low), Vector3(e.x, a.y, top), Vector3(a.x, a.y, top), Vector3(a.x, e.y, top)].map(at)))

	## A flat, convex face in one colour or with one for each corner.
	func patch(points: Array, colour: Variant) -> void:
		for p: Vector3 in points:
			high = maxf(high, p.z)
		ink.shaded(points.map(at), colour if colour is Array else points.map(func(_p: Vector3) -> Color: return colour), colour is Array)

	## A pull of the brush over a face that looks along ``_n``.
	func line(points: Array, _n: Vector3, wide: float, thin: float, dry: float = 0.0, colour: Color = InkMesh.SUMI, alpha: float = 0.9) -> void:
		ink.stroke(points.map(at), wide, thin, dry, colour, alpha)

	func dot(p: Vector3, _n: Vector3, r: float, colour: Color) -> void:
		ink.dot(at(p), r, colour)

	## Something round and long: a column, a trunk, a bough.
	func post(points: Array, from: float, to: float, colour: Color) -> void:
		for p: Vector3 in points:
			high = maxf(high, p.z)
		var line_ := points.map(at)
		if from + to > 0.4:                                  # broader than a brush: washed, with a contour
			var left := []
			var right := []
			for k in range(line_.size()):
				var way: Vector2 = (line_[mini(k + 1, line_.size() - 1)] - line_[maxi(k - 1, 0)]).normalized().orthogonal() * lerpf(from, to, float(k) / (line_.size() - 1))
				left.append(line_[k] - way)
				right.append(line_[k] + way)
			var dark := colour.darkened(0.2)
			for k in range(line_.size() - 1):
				var m0: Vector2 = left[k].lerp(right[k], 0.5)
				var m1: Vector2 = left[k + 1].lerp(right[k + 1], 0.5)
				var sun: bool = left[k].x < right[k].x
				ink.shaded([left[k], m0, m1, left[k + 1]], [colour.lightened(0.1), colour, colour, colour.lightened(0.1)] if sun else [dark, colour, colour, dark], true)
				ink.shaded([m0, right[k], right[k + 1], m1], [colour, dark, dark, colour] if sun else [colour, colour.lightened(0.1), colour.lightened(0.1), colour], true)
			ink.stroke(left, 0.1, 0.09)
			ink.stroke(right, 0.1, 0.09)
			return
		ink.stroke(line_, from * 2 + 0.09, to * 2 + 0.09)
		ink.stroke(line_, from * 2, to * 2, 0.0, colour, 1.0)
		var aside := Vector2(from * 0.45, 0)
		ink.stroke(line_.map(func(p: Vector2) -> Vector2: return p + aside), from * 0.8, to * 0.8, 0.0, colour.darkened(0.2), 0.7)

	## A cloud of leaves.
	func puff(p: Vector3, r: float, colour: Color) -> void:
		high = maxf(high, p.z + r * 0.7)
		body(Rect2(p.x - r * 0.5, p.y - r * 0.5, r, r), p.z - r * 0.35, p.z + r * 0.35)
		var c := at(p)
		var rnd := ink.chance
		var rim := []
		var turn := rnd.randf() * TAU
		const N := 30                                        # its rim swells in clumps
		for k in range(N + 1):
			var a := TAU * k / N
			rim.append(c + Vector2(cos(a), sin(a) * 0.74) * r * (0.9 + 0.13 * absf(sin(a * 3.5 + turn)) + 0.04 * sin(a * 2 + turn)))
		rim[N] = rim[0]
		var shades := rim.map(func(q: Vector2) -> Color: return colour.lightened(0.24) if q.y < c.y - r * 0.2 else colour.darkened(0.12) if q.y > c.y + r * 0.2 else colour)
		for k in range(N):                                   # from its middle, so that it may be a little hollow
			ink.shaded([c, rim[k], rim[k + 1]], [colour.lightened(0.08), shades[k], shades[k + 1]], true)
		for k in range(0, N, 5):                             # its rim, not all of it
			if rnd.randf() < 0.85:
				ink.stroke(range(6).map(func(j: int) -> Vector2: return rim[(k + j) % N]), 0.1, 0.05, 0.25, InkMesh.SUMI, 0.7)
		for _k in range(int(r * r * 16) + 3):                # leaves in it
			var a := rnd.randf() * TAU
			var q := c + Vector2(cos(a), sin(a) * 0.68) * r * sqrt(rnd.randf()) * 0.8
			ink.stroke([q, q + Vector2(rnd.randf_range(-0.13, 0.13), rnd.randf_range(0.04, 0.11))], 0.1, 0.04, 0.0, colour.darkened(0.42), 0.6)

	## Light in the air.
	func puff_light(p: Vector3, r: float, colour: Color) -> void:
		var c := at(p)
		for k in range(16):
			var a := TAU * k / 16
			var e := TAU * (k + 1) / 16
			ink.shaded([c, c + Vector2(cos(a) * r, sin(a) * r * 1.3), c + Vector2(cos(e) * r, sin(e) * r * 1.3)], [colour, Color(colour, 0), Color(colour, 0)])

	## A picture of the atlas that hangs upright and looks at us.
	func icon(name: String, p: Vector3, size: float) -> void:
		var c := at(p)
		pictures.picture(name, Rect2(c.x - size / 2, c.y - size / 2, size, size))


## Seen straight from the south.
class Facing extends Slanted:
	func at(p: Vector3) -> Vector2:
		return Vector2(p.x, -p.z)

	func sees(n: Vector3) -> bool:
		return n.y > 0.001


## Faces in space for a mesh with a camera before it: x to the east, y up and z to the south, moved by ``corner``. ``put``: takes four corners and
## a colour. What ``Masonry`` paints on a face already stands a little before it; lines are thin faces that lie on theirs.
class Solid extends Slanted:
	var put: Callable
	var corner: Vector3
	var icons := []                       # [picture, where, how large]

	func _init(put_: Callable, corner_: Vector3, seed_: int = 0) -> void:
		super(InkMesh.new(seed_), InkMesh.new(seed_))
		put = put_
		corner = corner_
		whole = true

	func sees(_n: Vector3) -> bool:
		return true

	func _in(p: Vector3) -> Vector3:
		return corner + Vector3(p.x, p.z, p.y)

	func patch(points: Array, colour: Variant) -> void:
		var c: Color = colour[0].lerp(colour[mini(2, colour.size() - 1)], 0.5) if colour is Array else colour
		if c.a < 0.5:                                        # a shadow; the faces here cover all behind them
			return
		var p := points.map(_in)
		for k in range(1, p.size() - 1, 2):
			put.call(p[0], p[k], p[k + 1], p[mini(k + 2, p.size() - 1)], Color(c, 1))

	func line(points: Array, n: Vector3, wide: float, thin: float, _dry: float = 0.0, colour: Color = InkMesh.SUMI, alpha: float = 0.9) -> void:
		var up := n.normalized()
		var c := Color.WHITE.lerp(colour, 0.35 + 0.65 * alpha)
		c.a = 1
		for k in range(points.size() - 1):
			var a: Vector3 = points[k]
			var b: Vector3 = points[k + 1]
			var side := (b - a).cross(up).normalized() * 0.21      # a brush looks broader on paper than a line before one's eyes
			var from := lerpf(wide, thin, float(k) / (points.size() - 1))
			var to := lerpf(wide, thin, float(k + 1) / (points.size() - 1))
			var off := up * 0.012
			put.call(_in(a - side * from + off), _in(b - side * to + off), _in(b + side * to + off), _in(a + side * from + off), c)

	func dot(p: Vector3, _n: Vector3, r: float, colour: Color) -> void:
		if colour.a > 0.6 and colour != InkMesh.SUMI:         # neither light around a lamp nor the dark rim, which would cover what is in it
			_ball(p, r * 0.9, r * 0.9, colour, 6, 3)

	func post(points: Array, from: float, to: float, colour: Color) -> void:
		for k in range(points.size() - 1):
			var a: Vector3 = points[k]
			var b: Vector3 = points[k + 1]
			var way := (b - a).normalized()
			var u := way.cross(Vector3(0.3, 1, 0.1) if absf(way.y) < 0.9 else Vector3(1, 0, 0)).normalized()
			var v := way.cross(u)
			var r0 := lerpf(from, to, float(k) / (points.size() - 1))
			var r1 := lerpf(from, to, float(k + 1) / (points.size() - 1))
			var n := 8 if from > 0.3 else 5
			for j in range(n):
				var one := u * cos(TAU * j / n) + v * sin(TAU * j / n)
				var two := u * cos(TAU * (j + 1) / n) + v * sin(TAU * (j + 1) / n)
				var light := 0.12 * (1 - (one + two).normalized().dot(Vector3(-0.5, 0.7, 0.5)))
				put.call(_in(a + one * r0), _in(a + two * r0), _in(b + two * r1), _in(b + one * r1), colour.darkened(light))

	func puff_light(_p: Vector3, _r: float, _colour: Color) -> void:
		pass

	func puff(p: Vector3, r: float, colour: Color) -> void:
		_ball(p, r, r * 0.72, colour, 9, 5)

	func _ball(p: Vector3, r: float, tall: float, colour: Color, around: int, rows: int) -> void:
		var spot := func(j: int, i: int) -> Vector3:
			var a := TAU * j / around
			var b := PI * i / rows - PI / 2
			var bump := 1 + 0.07 * sin(j * 2.4 + i * 1.7)
			return _in(p + Vector3(cos(a) * cos(b) * r * bump, sin(a) * cos(b) * r * bump, sin(b) * tall))
		for i in range(rows):
			for j in range(around):
				put.call(spot.call(j, i), spot.call(j + 1, i), spot.call(j + 1, i + 1), spot.call(j, i + 1), colour.darkened(0.22 * (1 - (i + 0.5) / rows)).lightened(0.08 if (i * 7 + j * 5) % 3 == 0 else 0.0))

	func icon(name: String, p: Vector3, size: float) -> void:
		icons.append([name, _in(p), size])
