class_name CatchView
extends GameSheet
## Shows the game of catching small animals, see ``Catching``: a net in the air for what flies, holes for what runs and crawls.
##
## Tap or Space closes the net. A hole is tapped, or has its number on the keyboard; the arrow keys and Space do as well.

signal ended(group: SmallLife.Group, caught: int)      # answered with ``tell``

enum {READY, LIVE, OVER}

const NIGHT := Color8(212, 218, 230)
const DARK := Color8(58, 62, 84)        # so that lights shine
const AIR := Color8(240, 245, 246)
const EARTH := Color8(238, 228, 206)
const GRASS := Color8(120, 138, 98)
const RISE := 0.13                      # seconds to come out of a hole
const DIGITS := [KEY_1, KEY_2, KEY_3, KEY_4, KEY_5, KEY_6, KEY_7, KEY_8, KEY_9]
const PAD := [KEY_KP_7, KEY_KP_8, KEY_KP_9, KEY_KP_4, KEY_KP_5, KEY_KP_6, KEY_KP_1, KEY_KP_2, KEY_KP_3]      # as the holes lie

var game: Catching
var _state_of := OVER
var _ground := AIR
var _tufts: Array[Vector2] = []
var _chosen := -1                       # hole of the arrow keys
var _marks: Array[Dictionary] = []      # {at, text or "", since}: what a try has brought
var _now := 0.0
var _calm := 0.0


func _init() -> void:
	super()
	field.draw.connect(_paint)


func begin(g: SmallLife.Group, who: Hero, pace: float, night: bool) -> void:
	game = Catching.new(g, who, pace)
	_state_of = READY
	_chosen = -1
	_marks.clear()
	_ground = DARK if g.kind.has("glows") else (AIR if game.flies else EARTH) * (NIGHT if night else Color.WHITE)
	_tufts.clear()
	for i in range(26 if game.flies else 34):
		var y := 1 - pow(randf(), 2.2) * 0.4 if game.flies else randf()
		_tufts.append(Vector2(randf(), y))
	_tufts.sort_custom(func(a: Vector2, b: Vector2) -> bool: return a.y < b.y)
	open("%s: %s" % [who.name, SmallLife.words(g)], ("The net goes where it likes. Tap, or press Space, when %s in it." % ("it is" if g.many == 1 else "they are")) if game.flies
		else "They look out of their holes for a moment, and there are more than one sees. Tap the hole, or press its number, before they are gone.", Catching.ROOM * 68)
	buttons([["Begin", _start], ["Leave them", _leave]])
	_show()


func _start() -> void:
	_state_of = LIVE
	buttons([["Let go", _leave]])
	_count()


## What it has brought.
func tell(text: String) -> void:
	say(text)
	buttons([["Go on", close]], true)


func _process(delta: float) -> void:
	super(delta)
	if not visible or game == null:
		return
	delta = minf(delta, 0.1)
	_now += delta
	game.step(delta, _state_of == LIVE)
	if _state_of == LIVE and game.over:
		_calm += delta
		if _calm > 0.5:                                      # the last one is still seen going into the net
			_finish()
	else:
		_calm = 0.0
	_marks = _marks.filter(func(m: Dictionary) -> bool: return _now - m.since < 0.7)
	_show()


func _show() -> void:
	clock(game.time / game.whole)
	tries(game.tries, game.all_tries)
	field.queue_redraw()


func _count() -> void:
	var n := game.caught()
	var head: String = "None" if n == 0 else "One" if n == 1 else Words.upper(SmallLife.NUMBERS[n])
	say("%s%s caught." % [head, " of %s" % SmallLife.NUMBERS[game.quarry.size()] if game.flies and game.quarry.size() > 1 else ""])


func _finish() -> void:
	_state_of = OVER
	pause()
	ended.emit(game.group, game.caught())


## Before it has begun they are left in peace; after that the rest get away.
func _leave() -> void:
	if _state_of == LIVE:
		_finish()
	else:
		close()


func _act(at: Vector2) -> void:
	if _state_of == READY:
		_start()
	elif _state_of == LIVE:
		_chosen = -1
		_try(Catching.hole_near(at / _unit()))


func _try(hole: int) -> void:
	var got := game.reach_for(hole)
	if got < 0:
		return
	Sounds.play("swing_dagger", 0.45, 1.3)
	if got:
		Sounds.play("take", 0.6, 1.2, 0.05)
	_marks.append({"at": game.net if game.flies else Catching.hole_at(hole), "text": "+%d" % got if got else "", "since": _now})
	_count()


func _key(event: InputEventKey) -> bool:
	var goes := event.keycode in [KEY_SPACE, KEY_ENTER, KEY_KP_ENTER]
	if _state_of == READY and goes:
		_start()
		return true
	if _state_of != LIVE:
		return false
	if game.flies:
		if goes:
			_try(-1)
		return goes
	var hole := DIGITS.find(event.keycode)
	if hole < 0:
		hole = PAD.find(event.keycode)
	if hole >= 0:
		_chosen = -1
		_try(hole)
		return true
	var way: Vector2i = {KEY_LEFT: Vector2i.LEFT, KEY_RIGHT: Vector2i.RIGHT, KEY_UP: Vector2i.UP, KEY_DOWN: Vector2i.DOWN}.get(event.keycode, Vector2i.ZERO)
	if way:
		var c := Vector2i(1, 1) if _chosen < 0 else (Vector2i(_chosen % Catching.HOLES.x, _chosen / Catching.HOLES.x) + way).clamp(Vector2i.ZERO, Catching.HOLES - Vector2i.ONE)
		_chosen = c.y * Catching.HOLES.x + c.x
		return true
	if goes and _chosen >= 0:
		_try(_chosen)
	return goes


# ------------------------------------------------------------ drawing ----
func _unit() -> float:
	return field.size.x / Catching.ROOM.x


func _paint() -> void:
	if game == null:
		return
	var u := _unit()
	field.draw_rect(Rect2(Vector2.ZERO, field.size), _ground)
	for t: Vector2 in _tufts:
		var at := t * field.size
		var high := u * (0.35 if game.flies else 0.2) * (0.5 + t.y)
		for k in [-1, 0, 1]:
			field.draw_line(at, at + Vector2(k * high * 0.45, -high * (1.0 if k == 0 else 0.8)), Color(GRASS, 0.5), maxf(1, u * 0.035), true)
	if game.flies:
		_paint_air(u)
	else:
		_paint_holes(u)
	for m: Dictionary in _marks:
		var age: float = _now - m.since
		var at: Vector2 = m.at * u - Vector2(0, u * (0.9 + age))
		if m.text:
			field.draw_string(field.get_theme_default_font(), at - Vector2(100, 0), m.text, HORIZONTAL_ALIGNMENT_CENTER, 200, maxi(18, int(u * 0.55)), Color(InkTheme.RED, 1 - age / 0.7))
	field.draw_rect(Rect2(Vector2.ZERO, field.size), InkMesh.SUMI, false, 2)


func _paint_air(u: float) -> void:
	var kind := game.group.kind
	var side: float = kind.size * 1.7 * u
	var ink := Color.WHITE if _ground == DARK else InkMesh.SUMI
	var r := game.wide * u
	var c := game.net * u
	var shut := game.closed / Catching.CLOSED
	if shut > 0:
		r *= 1 - 0.45 * sin(shut * PI)
	field.draw_circle(c, r, Color(InkTheme.RED, 0.05 + 0.2 * shut))
	for k in range(-3, 4):                                   # the threads
		var h := sqrt(1 - pow(k / 4.0, 2)) * r
		var o := k / 4.0 * r
		for a: float in [PI / 4, -PI / 4]:
			field.draw_line(c + Vector2(o, -h).rotated(a), c + Vector2(o, h).rotated(a), Color(ink, 0.14), 1, true)
	for i in range(game.quarry.size()):
		var q := game.quarry[i]
		var tint := _tint(i)
		var at := q.at * u
		var s := side
		if q.caught >= 0:
			var gone := clampf(q.caught / 0.45, 0, 1)
			if gone == 1:
				continue
			at = at.lerp(c, gone)
			s *= 1 - 0.7 * gone
			tint.a = 1 - gone
		if kind.has("glows"):
			tint.a *= 0.55 + 0.45 * sin(_now * 3 + i * 1.9)
		var look: String = kind.picture
		if kind.has("wings"):
			look += "_up" if sin(_now * 16 + i * 2.1) > 0 else "_down"
		var stretch := 0.3 + 0.7 * absf(sin(_now * 9 + i * 1.7)) if kind.move == "flutter" else -1.0 if q.way.x > 0 else 1.0
		at.y += sin(_now * 5 + i) * 0.08 * u
		field.draw_set_transform(at, 0, Vector2(stretch, 1))
		_stamp(look, Rect2(-s / 2, -s / 2, s, s), 1, tint)
	field.draw_set_transform(Vector2.ZERO)
	field.draw_arc(c, r, 0, TAU, 60, ink, maxf(2, u * 0.07), true)
	field.draw_arc(c + Vector2(1.5, 1), r * 0.97, 0.4, 4.4, 40, Color(ink, 0.4), maxf(1, u * 0.03), true)


func _paint_holes(u: float) -> void:
	var side := maxf(1.1, game.group.kind.size * 1.9) * u
	for i in range(game.holes.size()):
		var at := Catching.hole_at(i) * u
		var flat := Vector2(1, 0.36)
		field.draw_set_transform(at, 0, flat)
		field.draw_circle(Vector2.ZERO, u * 0.98, Color8(196, 176, 140))      # what was dug out
		field.draw_circle(Vector2(0, u * 0.05), u * 0.78, InkMesh.SUMI)
		field.draw_set_transform(Vector2.ZERO)
		var h := game.holes[i]
		if h.who:
			var up := clampf(minf(h.out, h.stays - h.out) / RISE, 0, 1)
			_stamp(game.group.kind.picture, Rect2(at.x - side / 2, at.y + side * 0.18 - side * up, side, side * up), up, _tint(game.quarry.find(h.who)), i % 2 == 1)
		field.draw_set_transform(at, 0, flat)
		field.draw_arc(Vector2(0, u * 0.05), u * 0.86, 0.15, PI - 0.15, 30, Color8(196, 176, 140), u * 0.17, true)      # the near rim is before them
		field.draw_arc(Vector2.ZERO, u * 0.98, 0, TAU, 40, Color(InkMesh.SUMI, 0.8), 2, true)
		field.draw_set_transform(Vector2.ZERO)
		if i == _chosen:
			field.draw_rect(Rect2(at - Vector2(1.5, 1.2) * u, Vector2(3, 1.75) * u), InkTheme.GOLD, false, 4)
		field.draw_string(field.get_theme_default_font(), at + Vector2(u * 1.05, u * 0.42), str(i + 1), HORIZONTAL_ALIGNMENT_LEFT, -1, maxi(12, int(u * 0.28)), Color(InkMesh.SUMI, 0.55))
	for q: Catching.Quarry in game.quarry:                            # up and away into the bag
		if q.caught >= 0 and q.caught < 0.4:
			var s := side * (1 - q.caught)
			_stamp(game.group.kind.picture, Rect2(q.at * u - Vector2(s / 2, s * 0.8 + q.caught * 2.5 * u), Vector2(s, s)), 1, Color(_tint(game.quarry.find(q)), 1 - q.caught / 0.4))


func _tint(i: int) -> Color:
	var tints: Array = game.group.kind.get("tints", ["ffffff"])
	return Color.html(tints[i % tints.size()])


## A picture of a small animal, or only the upper ``share`` of it.
func _stamp(look: String, where: Rect2, share: float, tint: Color, turned: bool = false) -> void:
	var picture := Studio.picture("small/" + look, Studio.pixels(field, where.size.x))
	if picture:
		var part := Rect2(Vector2.ZERO, picture.get_size() * Vector2(1, share))
		field.draw_texture_rect_region(picture, Rect2(where.position, where.size * Vector2(-1 if turned else 1, 1)), part, tint)
	elif not Studio.paints():
		field.draw_circle(where.get_center(), where.size.x * 0.2, Color(InkMesh.SUMI, 0.7 * tint.a))
