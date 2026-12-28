class_name HintView
extends Control
## Shows what a click or tap would do: a sign in a small disc by the pointer, above the finger on a touch screen, and a ring on the ground
## where the party is going.

const DISC := 19.0
const SIGNS := {"walk": Color8(110, 140, 96), "attack": Color8(168, 32, 38), "look": Color8(92, 124, 160), "inspect": Color8(214, 158, 62), "gather": Color8(78, 130, 72), "mine": Color8(150, 96, 60), "take": Color8(196, 160, 110), "down": Color8(92, 96, 124), "up": Color8(214, 158, 62), "enter": Color8(150, 96, 60), "fish": Color8(92, 140, 176), "no": Color8(150, 140, 130)}

var sign_ := ""                      # one of ``SIGNS``, or nothing
var at := Vector2.ZERO               # of the pointer
var touched := false
var goal: Variant = null             # the place on the screen where the party is going
var goal_sign := "walk"
var zoom := 28.0


func _init() -> void:
	set_anchors_preset(Control.PRESET_FULL_RECT)
	mouse_filter = Control.MOUSE_FILTER_IGNORE


func show_sign(which: String, where: Vector2, by_touch: bool) -> void:
	sign_ = which
	at = where
	touched = by_touch
	queue_redraw()


func _draw() -> void:
	if goal != null:
		draw_set_transform(goal + Vector2(0, zoom * 0.3), 0, Vector2(1, 0.4))
		draw_circle(Vector2.ZERO, zoom * 0.62, Color(InkMesh.SUMI, 0.7), false, zoom * 0.2, true)
		draw_circle(Vector2.ZERO, zoom * 0.62, SIGNS[goal_sign], false, zoom * 0.1, true)
		draw_set_transform(Vector2.ZERO)
	if sign_ == "":
		return
	var big := 1.5 if touched else 1.0
	var middle := at + (Vector2(0, -78) if touched else Vector2(26, -22))
	if middle.y < DISC * big:
		middle.y = at.y + 60
	draw_set_transform(middle, 0, Vector2.ONE * big)
	draw_circle(Vector2(1, 2), DISC, Color(InkMesh.SUMI, 0.25), true, -1, true)
	draw_circle(Vector2.ZERO, DISC, Color8(252, 249, 240), true, -1, true)
	draw_circle(Vector2.ZERO, DISC, SIGNS[sign_], false, 3, true)
	var ink := InkMesh.SUMI
	match sign_:
		"walk":                                                # two footprints
			for f: Array in [[Vector2(-5, 3), -0.25], [Vector2(5, -3), 0.25]]:
				draw_set_transform(middle + f[0] * big, f[1], Vector2(0.62, 1) * big)
				draw_circle(Vector2(0, -2), 4.6, ink, true, -1, true)
				draw_circle(Vector2(0, 5), 3.2, ink, true, -1, true)
		"attack":                                              # crossed swords
			for s: float in [-1.0, 1.0]:
				draw_line(Vector2(-9 * s, -10), Vector2(6 * s, 7), ink, 3, true)
				draw_line(Vector2(7.5 * s, 1.5), Vector2(1.5 * s, 7.5), ink, 2.5, true)
				draw_line(Vector2(6 * s, 6), Vector2(9.5 * s, 10), Color8(112, 74, 52), 3.5, true)
		"look":                                                # an eye
			var lid := PackedVector2Array()
			for k in range(17):
				var a := TAU * k / 16
				lid.append(Vector2(cos(a) * 12, sin(a) * 7 * absf(sin(a))))
			draw_polyline(lid, ink, 2, true)
			draw_circle(Vector2.ZERO, 4, ink, true, -1, true)
		"inspect":                                             # a glass
			draw_circle(Vector2(-2, -3), 7, ink, false, 2.5, true)
			draw_line(Vector2(3.5, 2.5), Vector2(9.5, 9), ink, 4, true)
		"gather":                                              # a sprig with leaves
			draw_line(Vector2(0, 11), Vector2(0, -6), ink, 2.5, true)
			for leaf: Array in [[Vector2(0, -8), 0.0], [Vector2(-5, 0), -0.95], [Vector2(5, 0), 0.95], [Vector2(-4.5, 6), -1.1], [Vector2(4.5, 6), 1.1]]:
				draw_set_transform(middle + leaf[0] * big, leaf[1], Vector2(0.5, 1) * big)
				draw_circle(Vector2.ZERO, 5.4, SIGNS.gather, true, -1, true)
				draw_circle(Vector2.ZERO, 5.4, ink, false, 1.6, true)
		"mine":                                                # a pick
			draw_line(Vector2(-7, 10), Vector2(4, -4), Color8(112, 74, 52), 3.5, true)
			draw_polyline(PackedVector2Array([Vector2(-7, -9), Vector2(0, -9), Vector2(6, -6), Vector2(9.5, 0), Vector2(10, 7)]), ink, 3.2, true)
		"take":                                                # a hand that closes on a bundle
			draw_circle(Vector2(0, 5), 6.5, SIGNS.take, true, -1, true)
			draw_circle(Vector2(0, 5), 6.5, ink, false, 1.8, true)
			for x: float in [-6.0, -2.0, 2.0, 6.0]:
				draw_line(Vector2(x, -11 + absf(x) * 0.5), Vector2(x * 0.7, 0), ink, 2.6, true)
		"down", "up":                                          # steps, and an arrow
			var s := 1.0 if sign_ == "down" else -1.0
			draw_polyline(PackedVector2Array([Vector2(-11, -6 * s), Vector2(-5, -6 * s), Vector2(-5, 0), Vector2(1, 0), Vector2(1, 6 * s), Vector2(8, 6 * s)]), ink, 2.6, true)
			draw_line(Vector2(6, -9 * s), Vector2(6, 0), SIGNS[sign_], 3, true)
			draw_polyline(PackedVector2Array([Vector2(2, -4 * s), Vector2(6, 1 * s), Vector2(10, -4 * s)]), SIGNS[sign_], 3, true)
		"enter":                                               # an open door
			draw_rect(Rect2(-7, -10, 14, 20), ink, false, 2.5)
			draw_colored_polygon(PackedVector2Array([Vector2(-6, -9), Vector2(3, -5), Vector2(3, 13), Vector2(-6, 9)]), SIGNS.enter)
			draw_polyline(PackedVector2Array([Vector2(-6, -9), Vector2(3, -5), Vector2(3, 13), Vector2(-6, 9)]), ink, 1.8, true)
			draw_circle(Vector2(0.5, 4), 1.4, ink, true, -1, true)
		"fish":                                                # a fish
			draw_set_transform(middle, 0, Vector2(1, 0.6) * big)
			draw_circle(Vector2(-2, 0), 9, SIGNS.fish, true, -1, true)
			draw_circle(Vector2(-2, 0), 9, ink, false, 2, true)
			draw_set_transform(middle, 0, Vector2.ONE * big)
			draw_colored_polygon(PackedVector2Array([Vector2(5, 0), Vector2(12, -6), Vector2(12, 6)]), ink)
			draw_circle(Vector2(-7, -1), 1.5, ink, true, -1, true)
		"no":
			for s: float in [-1.0, 1.0]:
				draw_line(Vector2(-7 * s, -7), Vector2(7 * s, 7), ink, 3, true)
	draw_set_transform(Vector2.ZERO)
