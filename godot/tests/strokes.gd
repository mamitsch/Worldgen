extends SceneTree
## Creatures painted from their strokes beside the fixed pictures, and how long that takes:
## godot --path . -s tests/strokes.gd -- FOLDER [SIZE] [PICTURE ...]


func _init() -> void:
	await process_frame
	var args := OS.get_cmdline_user_args()
	var size := int(args[1]) if args.size() > 1 else 256
	var who: Array = args.slice(2) if args.size() > 2 else ["creature/tiger"]
	for f in DirAccess.get_files_at(Studio.HOME):
		DirAccess.remove_absolute(Studio.HOME.path_join(f))
	var across := mini(who.size(), 1500 / size)
	root.content_scale_mode = Window.CONTENT_SCALE_MODE_DISABLED
	root.size = Vector2i(across * size, ceili(who.size() / float(across)) * size * 2)
	var back := ColorRect.new()
	back.color = Color8(241, 233, 214)
	back.size = root.size
	root.add_child(back)
	var sheet := Control.new()
	sheet.texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	root.add_child(sheet)
	sheet.draw.connect(func() -> void:
		for i in range(who.size()):
			var at := Vector2(i % across, i / across * 2) * size
			var new := Studio.picture(who[i], size)
			if new:
				sheet.draw_texture_rect(new, Rect2(at, Vector2(size, size)), false)
			var key: String = who[i].get_slice("/", 1)
			if who[i].begins_with("ink/"):
				var part := Pictures.part(who[i].trim_prefix("ink/"))
				var whole := Vector2(Pictures.ATLAS.get_size())
				sheet.draw_texture_rect_region(Pictures.ATLAS, Rect2(at + Vector2(0, size), Vector2(size, size)), Rect2(part.position * whole, part.size * whole))
			if who[i].begins_with("creature/"):
				sheet.draw_texture_rect_region(BeastView.atlas(), Rect2(at + Vector2(0, size), Vector2(size, size)), BeastView.place(key))
			elif who[i].begins_with("hero"):
				Studio.off = true
				var old := Pictures.hero("%s/%s/%s" % [who[i].get_slice("/", 0).trim_prefix("hero_"), key, who[i].get_slice("/", 2)])
				Studio.off = false
				sheet.draw_texture_rect(old, Rect2(at + Vector2(0, size), Vector2(size, size)), false))
	var studio := Studio.me()
	await process_frame
	var began := Time.get_ticks_msec()
	while studio.count < who.size() and not Studio.off and Time.get_ticks_msec() - began < 60000:
		sheet.queue_redraw()
		await process_frame
	print("%d painted in %d ms; %s" % [studio.count, Time.get_ticks_msec() - began, studio.report()])
	for _k in range(4):
		sheet.queue_redraw()
		await process_frame
	root.get_texture().get_image().save_png(args[0].path_join("strokes.png"))
	var painted := studio.count
	studio._write()                                         # as if the game had been left and begun again
	studio.free()
	studio = Studio.me()
	await process_frame
	began = Time.get_ticks_msec()
	while studio.loaded < who.size() and Time.get_ticks_msec() - began < 10000:
		for w: String in who:
			Studio.picture(w, size)
		await process_frame
	print("%d taken from what was kept, in %d ms" % [studio.loaded, Time.get_ticks_msec() - began])
	print("all well" if painted >= who.size() and studio.loaded == who.size() and studio.count == 0 else "WRONG: not all painted or kept")
	quit()
