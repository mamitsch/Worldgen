class_name ChartSample
extends Control
## The outline of a map for sale: land and water without any detail, and a ring around what it covers.

const LAND := Color8(236, 228, 206)
const WATER := Color8(176, 200, 224)
const MARGIN := 1.6                     # tiles around what has to be seen

var _charts: Charts
var _chart: Charts.Chart
var _home: Vector2                      # all in tiles, as seen from the middle of the map
var _party: Vector2


func _init(charts: Charts, chart: Charts.Chart, site: Records.Site, party: Vector2, wide: Vector2) -> void:
	_charts = charts
	_chart = chart
	_home = charts.gap(chart.middle, Vector2(site.x, site.y) + Vector2(0.5, 0.5))
	_party = charts.gap(chart.middle, party)
	custom_minimum_size = wide
	size_flags_vertical = SIZE_SHRINK_CENTER
	clip_contents = true
	mouse_filter = MOUSE_FILTER_IGNORE


func _draw() -> void:
	var r := _chart.radius()
	var box := Rect2(-r, -r, 2 * r, 2 * r).expand(_home).grow(MARGIN)
	var s := minf(size.x / box.size.x, size.y / box.size.y)
	var zero := size / 2 - box.get_center() * s               # where the middle of the map is
	var w := _charts.w
	var from := Vector2i((_chart.middle - zero / s).floor())
	var to := Vector2i((_chart.middle + (size - zero) / s).floor())
	for y in range(from.y, to.y + 1):
		for x in range(from.x, to.x + 1):
			var t := Vector2i(posmod(x, w.w), y)
			var c := Color.WHITE
			if y >= 0 and y < w.h and (w.wrap or (x >= 0 and x < w.w)):
				c = LAND if _charts._is_land(t) else WATER
				if _charts.atlas.level(t) >= (Atlas.SKETCH if _chart.grade == Charts.SKETCH else Atlas.CHART):
					c = c.darkened(0.2)
					c.s *= 0.4
				if t not in _chart.tiles:
					c = c.lerp(Color.WHITE, 0.55)
			draw_rect(Rect2(zero + (Vector2(x, y) - _chart.middle) * s, Vector2(s, s) + Vector2(0.6, 0.6)), c)
	draw_arc(zero, r * s, 0, TAU, 48, Color.WHITE, 5, true)
	draw_arc(zero, r * s, 0, TAU, 48, InkTheme.RED, 2.5, true)
	var h := zero + _home * s
	var house := PackedVector2Array([Vector2(-5, 5), Vector2(-5, -1), Vector2(0, -7), Vector2(5, -1), Vector2(5, 5)])
	for part: Array in [[1.45, Color.WHITE], [1.0, InkMesh.SUMI]]:
		draw_colored_polygon(PackedVector2Array(Array(house).map(func(p: Vector2) -> Vector2: return h + p * part[0])), part[1])
	if _party.distance_to(_home) > 0.6:                       # else it stands at the house
		draw_circle(zero + _party * s, 5, InkMesh.SUMI)
		draw_circle(zero + _party * s, 3.5, InkTheme.GOLD)
	var font := get_theme_default_font()
	draw_line(Vector2(12, 34), Vector2(12, 20), InkMesh.SUMI, 1.5, true)
	draw_polyline(PackedVector2Array([Vector2(8, 24), Vector2(12, 19), Vector2(16, 24)]), InkMesh.SUMI, 1.5, true)
	draw_string_outline(font, Vector2(7, 15), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, 4, Color.WHITE)
	draw_string(font, Vector2(7, 15), "N", HORIZONTAL_ALIGNMENT_LEFT, -1, 13, InkMesh.SUMI)
	draw_rect(Rect2(Vector2.ZERO, size), InkMesh.SUMI, false, 2)
