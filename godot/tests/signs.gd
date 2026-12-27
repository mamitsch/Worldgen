extends SceneTree
## A sheet with creatures steeped in every element, to look at: godot --path . -s tests/signs.gd -- FOLDER


func _init() -> void:
	await process_frame
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = Vector2i(1500, 1000)
	var on := Control.new()
	root.add_child(on)
	var back := ColorRect.new()
	back.color = Color8(236, 232, 222)
	back.size = Vector2(1500, 1000)
	on.add_child(back)
	var sheet := Control.new()
	on.add_child(sheet)
	var who: Array = Tables.of("edges").keys()
	var wrong := who.filter(func(k: String) -> bool: return Signs.of(k, "flame").is_empty()).size()
	var aspects: Array = Tables.of("fauna").aspects
	sheet.draw.connect(func() -> void:
		for y in range(aspects.size()):
			for x in range(12):
				var key: String = who[(x * 7 + y * 3) % who.size()]
				var a: String = aspects[y].key
				Signs.draw(sheet, key, a, Rect2(x * 124, y * 124, 120, 120), BeastView.tint(a), BeastView.place(key), 120))
	for _k in range(90):
		await process_frame
		sheet.queue_redraw()
	root.get_texture().get_image().save_png(OS.get_cmdline_user_args()[0].path_join("signs.png"))
	print("all well" if wrong == 0 else "WRONG: %d without signs" % wrong)
	quit()
