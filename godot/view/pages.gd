class_name Pages
extends Node
## The size of all text, and pages that can be longer than the screen.
##
## The screen is measured in units: a normal letter is 16 to 18 of them. How large a unit is depends on the device, so that text is as easy to
## read on a phone as on a desk, and on the choice of the player. A small screen therefore has few units, and the views fold: ``slim`` when there
## is no room for columns side by side, ``low`` when there is little height.
##
## Every ``ScrollContainer`` in the game is looked after from here: a finger drags it, even when it comes down on a button; the wheel, Page up,
## Page down, Home, End and, where no other choice is near, the arrow keys move it; and an ink mark shows at which end there is more.

signal folded                        # the units of the screen are others now

const DESK := Vector2(1280, 800)
const SIZES := {"Small": 0.85, "Normal": 1.0, "Large": 1.2, "Very large": 1.45}
const LEAST_PHONE := 1.0             # points of the device per unit ...
const LEAST := 0.95                  # ... and on tablets and desks
const PHONE := 500.0                 # the shorter side of a phone is less than this
const ROOM := Vector2(372, 270)      # units a screen has at least, however large the letters
const SLIM := 760.0
const LOW := 560.0
const CLOSE := 1100.0
const STEP := 70                     # units an arrow key scrolls

static var slim := false
static var low := false
static var close := false            # too narrow for what is told beside what it is called
static var density := 0.0            # pixels per point of the device; 0: ask it

var text_size := "Normal"
var _marks := {}                     # roll -> its two marks


func _init() -> void:
	name = "Pages"


func _enter_tree() -> void:
	get_tree().node_added.connect(_dress)
	get_window().size_changed.connect(measure)
	measure()


func set_size(which: String) -> void:
	text_size = which if SIZES.has(which) else "Normal"
	measure()


## Units of the screen for a window: how much to magnify what the project would show by itself.
static func factor(window: Vector2, dots: float, choice: float) -> float:
	var points := window / dots
	var natural := minf(points.x / DESK.x, points.y / DESK.y)
	var unit := maxf(natural, LEAST_PHONE if minf(points.x, points.y) < PHONE else LEAST) * choice
	unit = minf(unit, minf(points.x / ROOM.x, points.y / ROOM.y))
	return maxf(unit, natural * 0.5) / natural


func measure() -> void:
	var w := get_window()
	var size := Vector2(w.size)
	if size.x < 2 or size.y < 2:
		return
	w.content_scale_factor = factor(size, density if density else maxf(1, DisplayServer.screen_get_scale(w.current_screen)), SIZES[text_size])
	var units := w.get_visible_rect().size
	slim = units.x < SLIM
	low = units.y < LOW
	close = units.x < CLOSE
	folded.emit()


# --------------------------------------------------------------- rolls ----
## Shows a page from its beginning, though the keys are on a choice farther down. What is new on it knows its height only two frames later.
static func to_top(roll: ScrollContainer) -> void:
	for _k in range(3):
		roll.scroll_vertical = 0
		if not roll.is_inside_tree():
			return
		await roll.get_tree().process_frame
	roll.scroll_vertical = 0


func _dress(n: Node) -> void:
	if n is ScrollContainer:
		n.scroll_deadzone = 12
		if not n.has_meta("marks"):
			n.set_meta("marks", true)
			var marks := Marks.new()
			marks.roll = n
			n.add_child.call_deferred(marks, false, Node.INTERNAL_MODE_BACK)
	elif n is Control and not n is ScrollBar and not n is LineEdit and n.mouse_filter == Control.MOUSE_FILTER_STOP and _roll_of(n):
		n.mouse_filter = Control.MOUSE_FILTER_PASS           # a finger on a button may be about to drag the page


static func _roll_of(n: Node) -> ScrollContainer:
	n = n.get_parent()
	while n:
		if n is ScrollContainer:
			return n
		n = n.get_parent()
	return null


static func _most(roll: ScrollContainer) -> float:
	var bar := roll.get_v_scroll_bar()
	return maxf(0, bar.max_value - bar.page) if roll.vertical_scroll_mode != ScrollContainer.SCROLL_MODE_DISABLED else 0.0


## The roll on top that has more than it shows.
func _top() -> ScrollContainer:
	var held := get_viewport().gui_get_focus_owner()
	if held and held.is_visible_in_tree():
		var own := _roll_of(held)
		while own:
			if _most(own) > 1:
				return own
			own = _roll_of(own)
	var out: ScrollContainer = null
	for m: Node in get_tree().get_nodes_in_group("marks"):
		if m.roll.is_visible_in_tree() and _most(m.roll) > 1:
			out = m.roll
	return out


func _input(event: InputEvent) -> void:
	if not event is InputEventKey or not event.pressed or get_viewport().gui_get_focus_owner() is LineEdit:
		return
	if event.keycode not in [KEY_PAGEUP, KEY_PAGEDOWN, KEY_HOME, KEY_END, KEY_UP, KEY_DOWN]:
		return
	var roll := _top()
	if roll == null:
		return
	var by := 0.0
	match event.keycode:
		KEY_PAGEUP: by = -roll.size.y * 0.85
		KEY_PAGEDOWN: by = roll.size.y * 0.85
		KEY_HOME: by = -_most(roll)
		KEY_END: by = _most(roll)
		_:
			by = STEP if event.keycode == KEY_DOWN else -STEP
			var held := get_viewport().gui_get_focus_owner()
			if held:                                         # the next choice, if it is near enough to be seen
				var next := held.find_valid_focus_neighbor(SIDE_BOTTOM if by > 0 else SIDE_TOP)
				if next and next != held and roll.is_ancestor_of(next) and roll.get_global_rect().grow(STEP).intersects(next.get_global_rect()):
					return
	var before := roll.scroll_vertical
	roll.scroll_vertical = int(before + by)
	if roll.scroll_vertical != before or event.keycode not in [KEY_UP, KEY_DOWN]:
		get_viewport().set_input_as_handled()


## Ink at the upper and the lower edge of a roll: there is more.
class Marks extends Control:
	const PALE := Color(1, 1, 1, 0.9)
	var roll: ScrollContainer
	var _up := false
	var _down := false

	func _ready() -> void:
		add_to_group("marks")
		top_level = true
		mouse_filter = MOUSE_FILTER_IGNORE

	func _process(_delta: float) -> void:
		if not is_visible_in_tree():
			return
		var most := Pages._most(roll)
		var up := most > 1 and roll.scroll_vertical > 3
		var down := most > 1 and roll.scroll_vertical < most - 3
		var where := roll.get_global_rect()
		var tall := roll.get_global_transform_with_canvas().get_scale().y
		if tall < 0.99:                                      # the paper is still unrolling
			up = false
			down = false
		if up != _up or down != _down or where != Rect2(global_position, size):
			_up = up
			_down = down
			global_position = where.position
			size = where.size
			queue_redraw()

	func _draw() -> void:
		for m: Array in [[_up, 13.0, -1.0], [_down, size.y - 13, 1.0]]:
			if m[0]:
				var at := Vector2(size.x / 2, m[1])
				draw_circle(at, 13, PALE)
				draw_arc(at, 13, 0, TAU, 32, InkMesh.SUMI, 1.5, true)
				draw_polyline(PackedVector2Array([at + Vector2(-6, -3 * m[2]), at + Vector2(0, 3.5 * m[2]), at + Vector2(6, -3 * m[2])]), InkMesh.SUMI, 2.5, true)


## A page whose parts lie side by side, each with its own rolls, as long as there is room; else it becomes one long roll, on a slim screen with
## the parts below each other.
class Leaf extends ScrollContainer:
	var need := Vector2.ZERO             # units it takes to lie flat
	var rows: Array[BoxContainer] = []   # these stand upright on a slim page
	var rolls: Array[ScrollContainer] = []

	func _init(need_: Vector2) -> void:
		need = need_
		horizontal_scroll_mode = SCROLL_MODE_DISABLED
		follow_focus = true
		size_flags_vertical = SIZE_EXPAND_FILL
		size_flags_horizontal = SIZE_EXPAND_FILL
		resized.connect(fold)

	## Is it one long roll now?
	func long() -> bool:
		return is_inside_tree() and (get_viewport_rect().size.x < need.x or get_viewport_rect().size.y < need.y)

	func fold() -> void:
		if not is_inside_tree():
			return
		var slim_ := get_viewport_rect().size.x < need.x
		vertical_scroll_mode = SCROLL_MODE_AUTO if long() else SCROLL_MODE_DISABLED
		for r in rolls:
			r.vertical_scroll_mode = SCROLL_MODE_DISABLED if long() else SCROLL_MODE_AUTO
		for b in rows:
			b.vertical = slim_
