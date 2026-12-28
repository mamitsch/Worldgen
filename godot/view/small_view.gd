class_name SmallView
extends Node2D
## Draws the small animals, see ``SmallLife``. Each group has a node of its own that stands where the group is; how they flutter, hop and scurry about is
## worked out from the time while drawing, so only what is in sight costs anything. ``place`` alone knows how the land is laid out on the sheet.

const LEAVING := 1.5                    # seconds in which those that were struck at fall or make off
const SHINES := 20.0                    # columns from which lights are seen in the dark

var life: SmallLife
var pace := 0.75                        # how fast they move about
var _troops := {}                       # Group -> Troop


## Puts a group where its column is on the sheet, among the houses and plants as ``BeastView`` does.
static func place(node: Troop, land: LandView, column: Vector2) -> void:
	node.position = land._put(column - land.shown) - Vector2(0, land.rise(Vector2i(column.round())))
	node.z_index = 4002 if node.group.kind.has("glows") else mini(land._behind(column)[0], 3950) if land.slant else 10 + node.group.at.y / World.CHUNK      # lights shine through the night, see ``LandView._eyes``
	node.cover = land._cover.bind(column, Vector2.ZERO)


func clear() -> void:
	life = null
	for t: Troop in _troops.values():
		t.queue_free()
	_troops.clear()


## Shows who is within ``sight`` columns of the party.
func show_near(land: LandView, sight: float, delta: float) -> void:
	if life == null:
		return
	var there := {}
	for g: SmallLife.Group in life.groups.values():
		if g:
			var gap := life.gap(land.party, g)
			if gap.length() <= (maxf(sight, SHINES) if g.kind.has("glows") else sight) and land.knows(land.party + gap):
				there[g] = true
				if not _troops.has(g):
					_troops[g] = Troop.new(g)
					add_child(_troops[g])
	for g: SmallLife.Group in _troops.keys():
		var t: Troop = _troops[g]
		t.time += delta * pace
		if g.struck():
			t.left += delta
			if t.left == delta:
				t.away = land._put(life.gap(land.party, g)).angle() if g.at != land.party else -PI / 2
		else:
			t.modulate.a = move_toward(t.modulate.a, float(there.has(g)), delta * 2)
		if t.left > LEAVING or (t.modulate.a == 0 and not there.has(g)):
			t.queue_free()
			_troops.erase(g)
			continue
		place(t, land, land.party + life.gap(land.party, g))
		t.queue_redraw()


class Troop extends Node2D:
	var group: SmallLife.Group
	var time := randf() * 50
	var left := 0.0                     # seconds since somebody struck at them
	var away := 0.0                     # which way they flee
	var cover := Callable()             # paints the plants before them once more
	var _own := 0.0

	func _init(g: SmallLife.Group) -> void:
		group = g
		_own = fposmod(g.at.x * 0.731 + g.at.y * 1.317, 100)
		modulate.a = 0.0

	## A number from 0 to 1 that belongs to one of them.
	func _dice(i: int, k: float) -> float:
		return fposmod(sin(i * 12.9898 + k * 78.233 + _own) * 43758.5453, 1.0)

	func _spot(i: int, k: float) -> Vector2:
		var wide := 0.5 + 0.12 * group.many
		return Vector2(_dice(i, k) * 2 - 1, (_dice(i, k + 0.37) * 2 - 1) * 0.7) * wide

	## Where one of them is right now: [place on the ground, how high above it, the way it moves].
	func _now(i: int) -> Array:
		var own := _dice(i, 0.5) * TAU
		match group.kind.move:
			"flutter", "drift":
				var a := time * (0.8 if group.kind.move == "flutter" else 0.55) + own * 3
				return [Vector2(sin(a + own) * 0.9 + sin(a * 0.37) * 0.4, sin(a * 1.31) * 0.6), 0.6 + 0.3 * sin(a * 2.1 + own), Vector2(cos(a + own), 0)]
			"wheel":
				var a := time * 1.1 + i * 0.55 + sin(time * 0.4 + own) * 0.3
				return [Vector2(cos(a) * 2.2, sin(a) * 1.1), 1.2 + 0.3 * sin(a * 2 + own), Vector2(-sin(a), 0)]
		var rate: float = {"scurry": 0.7, "hop": 0.8, "crawl": 0.22, "dart": 0.9}[group.kind.move]
		var t := time * rate + own
		var k := floorf(t)
		var from := _spot(i, k)
		var to := _spot(i, k + 1)
		var s := smoothstep(0.0 if group.kind.move == "crawl" else 0.68, 1.0, t - k)      # they wait, and then they are quick
		return [from.lerp(to, s), 0.6 if group.kind.move == "dart" else sin(PI * s) * 0.35 if group.kind.move == "hop" else 0.0, to - from]

	func _draw() -> void:
		var kind := group.kind
		var size: float = kind.size
		var dots := Studio.pixels(self, size)
		var flies: bool = kind.move in ["flutter", "drift", "dart", "wheel"]
		for i in range(group.many):
			var now := _now(i)
			var at: Vector2 = now[0]
			var up: float = now[1]
			var way: Vector2 = now[2]
			var tint := Color.html(kind.tints[int(_dice(i, 0.9) * kind.tints.size())]) if kind.has("tints") else Color.WHITE
			var look: String = kind.picture
			var stretch := Vector2.ONE
			var wings: bool = kind.has("wings") and kind.move == "wheel"
			var hit := false
			if group.struck():
				hit = group.hits[i]
				if hit:                                      # down it falls, on its back
					up *= maxf(0, 1 - left / 0.25)
					stretch.y = -1
					wings = false
					tint.a = clampf((LEAVING - left) / 0.7, 0, 1)
				else:
					var far := 2.0 * left + 5.0 * left * left
					way = Vector2.from_angle(away + (_dice(i, 0.7) - 0.5) * 2.2)
					at += way * far
					wings = kind.has("wings")
					up += far * 0.5 if wings or flies else 0.0
					tint.a = clampf((1.2 - left) / 0.6, 0, 1)
			if kind.has("glows"):
				tint.a *= 0.25 + 0.75 * maxf(0, sin(time * 1.6 + _dice(i, 0.3) * TAU)) if not hit else 1.0
			elif up > 0.1 and tint.a == 1.0:                 # it is over its shadow
				draw_set_transform(at + Vector2(0, 0.1), 0, Vector2(1, 0.4))
				draw_circle(Vector2.ZERO, size * 0.24, Color(InkMesh.SUMI, 0.13))
			if kind.move == "flutter" and not hit:
				stretch.x = 0.3 + 0.7 * absf(sin(time * 8 + i * 1.7))
			elif way.x > 0:                                  # the pictures look to the left
				stretch.x = -1
			if wings or look == "swallow":
				look += "_up" if sin(time * (22 if group.struck() else 13) + i * 2.1) > 0 else "_down"
			draw_set_transform(at + Vector2(0, 0.1 - up - size * 0.4), 0, stretch)
			var picture := Studio.picture("small/" + look, dots)
			if picture:
				draw_texture_rect(picture, Rect2(-size / 2, -size / 2, size, size), false, tint)
			elif not Studio.paints():                        # only a speck of ink where nothing can be painted
				draw_circle(Vector2.ZERO, size * 0.2, Color(InkMesh.SUMI, 0.7 * tint.a))
		draw_set_transform(Vector2.ZERO)
		if not flies and cover.is_valid():                   # what flies is over the plants
			cover.call(self)
