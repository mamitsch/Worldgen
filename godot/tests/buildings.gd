extends SceneTree
## Every kind of building side by side, without a world around it: godot --path godot -s tests/buildings.gd -- OUTPUT_DIRECTORY [zoom] [sheet ...]
## It needs a window, since pictures are drawn. It also tells how long each takes to paint.

const SHEETS := {
	"human": [["human", "city", "house", "", 6, 4], ["human", "city", "house", "", 5, 5], ["human", "city", "house", "", 6, 5], ["human", "city", "house", "", 5, 4], ["human", "city", "house", "", 6, 6], ["human", "city", "house", "", 5, 6],
		["human", "village", "house", "", 6, 4], ["human", "village", "farmhouse", "", 5, 6]],
	"trade": [["human", "city", "house", "shop_general", 6, 4], ["human", "city", "house", "shop_weapons", 5, 5], ["human", "city", "house", "shop_alchemist", 5, 6], ["human", "village", "house", "shop_general", 6, 4], ["human", "city", "house", "inn", 6, 6],
		["human", "city", "house", "inn", 5, 4], ["human", "city", "temple", "temple", 6, 4], ["human", "city", "temple", "temple", 5, 6]],
	"rest": [["human", "city", "well", "", 5, 4], ["human", "city", "library", "", 6, 5], ["human", "city", "storehouse", "", 6, 4], ["human", "hamlet", "barn", "", 6, 6], ["human", "hamlet", "granary", "", 6, 4], ["human", "city", "forge", "", 6, 5],
		["human", "city", "shrine", "", 5, 5], ["human", "city", "crypt", "", 5, 4]],
	"great": [["human", "city", "market", "", 14, 14], ["human", "city", "meeting hall", "", 14, 13], ["human", "city", "throne hall", "", 13, 14], ["human", "village", "keep", "", 14, 12]],
	"dwarf": [["dwarf", "city", "quarters", "", 6, 5], ["dwarf", "city", "quarters", "", 6, 5], ["dwarf", "city", "quarters", "shop_weapons", 6, 5], ["dwarf", "city", "quarters", "inn", 6, 5], ["dwarf", "city", "temple", "temple", 6, 5],
		["dwarf", "city", "forge", "", 6, 5], ["dwarf", "city", "well", "", 6, 5], ["gnome", "city", "quarters", "", 6, 5]],
	"elf": [["elf", "city", "tree dwelling", "", 6, 5], ["elf", "city", "tree dwelling", "", 5, 5], ["elf", "city", "tree dwelling", "shop_magic", 6, 6], ["elf", "city", "tree dwelling", "inn", 6, 6], ["elf", "city", "temple", "temple", 6, 5],
		["elf", "city", "well", "", 6, 5], ["faerie", "city", "tree dwelling", "", 6, 5], ["trynnie", "city", "tree dwelling", "", 5, 5]],
	"others": [["goblin", "city", "chamber", "", 6, 5], ["goblin", "city", "chamber", "shop_weapons", 5, 5], ["kobold", "city", "burrow", "", 5, 5], ["hobbit", "city", "burrow", "inn", 6, 5], ["dane", "city", "chamber", "", 6, 5],
		["rawulf", "city", "house", "", 6, 5], ["felpurr", "city", "house", "", 6, 5], ["dracon", "city", "dwelling", "", 6, 5], ["helazoid", "city", "chamber", "", 5, 5]],
}


func _init() -> void:
	_play.call_deferred()


static func made(row: Array, at: Vector2i, around: int = 0) -> Layout.Structure:
	var st := Layout.Structure.new()
	st.site = Records.Site.new()
	st.site.race = row[0]
	st.site.rank = row[1]
	st.site.kind = "town"
	st.site.quarter = "low"
	st.kind = Layout.BUILDING
	st.label = row[2]
	st.role = row[3]
	st.box = Rect2i(at, Vector2i(row[4], row[5]))
	st.face = around
	st.door = Layout.before(st.box, around)
	return st


func _play() -> void:
	var args := OS.get_cmdline_user_args()
	var zoom := float(args[1]) if args.size() > 1 else 40.0
	var brush := ShaderMaterial.new()
	brush.shader = preload("res://view/ink.gdshader")
	brush.set_shader_parameter("grain", Pictures.GRAIN)
	root.size = Vector2i(1600, 1000)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	for sheet: String in (args.slice(2) if args.size() > 2 else SHEETS.keys() + ["stone", "wall"]):
		var page := Node2D.new()
		root.add_child(page)
		var back := ColorRect.new()
		back.size = Vector2(1600, 1000)
		back.color = Color8(247, 240, 226)
		back.z_index = -4000
		page.add_child(back)
		var from := Time.get_ticks_usec()
		var n := 0
		if sheet == "stone":
			for awake: bool in [false, true]:
				var node := MeshInstance2D.new()
				node.mesh = SlantTown.stone(awake)
				node.material = brush
				node.position = Vector2(500 + 600 * int(awake), 700)
				node.scale = Vector2.ONE * zoom * 2.5
				page.add_child(node)
		elif sheet == "wall":
			for row: Array in [["human", 0], ["goblin", 1]]:
				for part: Array in [[Rect2i(0, 0, 6, 1), "curtain wall"], [Rect2i(6, 0, 2, 2), "gate tower"], [Rect2i(10, 0, 2, 2), "gate tower"], [Rect2i(12, 0, 6, 1), "curtain wall"]]:
					var st := made([row[0], "city", part[1], "", part[0].size.x, part[0].size.y], part[0].position)
					st.kind = Layout.WALL
					if part[1] == "gate tower":
						st.passage = Rect2i(8, 0, 2, 1)
					var node := SlantTown.paint(st, brush)
					node.scale = Vector2.ONE * zoom
					node.position = Vector2(250 + 500 * row[1], 250) + SlantTown.at(st.box.position.x, st.box.position.y) * zoom
					node.z_index = 2 * (st.box.end.x + st.box.end.y)
					page.add_child(node)
		else:
			var rows: Array = SHEETS[sheet]
			var across := 2 if sheet == "great" else 4 if rows.size() < 9 else 5
			for row: Array in rows:
				var st := made(row, Vector2i(n * 37 + 11, n * 91 + 5), 1 if n % 4 == 3 else 0)
				var node := SlantTown.paint(st, brush)
				node.scale = Vector2.ONE * zoom
				var cell := Vector2(1600.0 / across, 1000.0 / ceili(float(rows.size()) / across))
				var c := Vector2(n % across + 0.5, n / across + 0.68) * cell
				node.position = c - SlantTown.at(row[4] / 2.0, row[5] / 2.0) * zoom
				node.z_index = 100
				page.add_child(node)
				n += 1
		print("%-8s %5.1f ms for each" % [sheet, (Time.get_ticks_usec() - from) / 1000.0 / maxi(1, n)])
		await create_timer(0.3).timeout
		await RenderingServer.frame_post_draw
		root.get_texture().get_image().save_png(args[0].path_join("buildings-%s.png" % sheet))
		page.queue_free()
		await process_frame
	quit()
