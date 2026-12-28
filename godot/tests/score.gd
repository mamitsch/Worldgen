extends SceneTree
## Writes pieces of music as JSON, for ``tools/render_music.py``: godot --headless --path godot -s tests/score.gd -- OUT.json
##
## Before that it looks at many tunes: whether the same seed gives the same piece, whether every note has a sound, and how much they differ.

func _init() -> void:
	var out := {}
	var names := {"human_city": ["human", 3], "human_village": ["human", 1], "elf_town": ["elf", 2], "dwarf_city": ["dwarf", 3], "yao_town": ["yao", 2], "merry_town": ["merry", 2]}
	for name: String in names:
		out[name] = _plain(Composer.town([7, name], names[name][0], names[name][1]))
	out["human_city_night"] = _plain(Composer.town([7, "human_city"], "human", 3, true))
	out["battle"] = _plain(Composer.battle([7, 1]))
	out["battle_boss"] = _plain(Composer.battle([7, 2], 1))
	out["dungeon_crypt"] = _plain(Composer.dungeon([7, 1], "crypt"))
	out["dungeon_dragon"] = _plain(Composer.dungeon([7, 2], "dragon"))
	out["cave"] = _plain(Composer.cave([7]))
	for what: String in ["won", "lost", "fled", "level", "found", "stone"]:
		out["sting_" + what] = _plain(Composer.sting(what))
	var table: Dictionary = JSON.parse_string(FileAccess.get_file_as_string("res://data/sound.json"))
	var seen := {}
	var bad := 0
	var began := Time.get_ticks_msec()
	for style: String in Composer.STYLES:
		for i in range(60):
			var s := Composer.town([i, style], style, 1 + i % 3)
			var lead := s.notes.filter(func(n: Array) -> bool: return n[3] > 0.5).slice(0, 24).map(func(n: Array) -> int: return n[2])
			seen[str(lead)] = true
			if str(s.notes) != str(Composer.town([i, style], style, 1 + i % 3).notes):
				bad += 1
				print("not the same twice: ", style, i)
			for n: Array in s.notes:
				if n[2] == 0 and n[1] not in table.strikes or n[2] and not table.notes.has(n[1]):
					bad += 1
					print("no such sound: ", n)
				elif n[2]:
					var off := 99.0
					for m: String in table.notes[n[1]]:
						off = minf(off, absf(n[2] - table.notes[n[1]][m]))
					if off > 7.5:
						bad += 1
						print("too far from any recording: ", style, " ", i, " ", n)
	print("%d different of %d, %d faults, %.1f ms each" % [seen.size(), Composer.STYLES.size() * 60, bad, (Time.get_ticks_msec() - began) / (Composer.STYLES.size() * 120.0)])
	if OS.get_cmdline_user_args():
		FileAccess.open(OS.get_cmdline_user_args()[0], FileAccess.WRITE).store_string(JSON.stringify(out))
	quit(1 if bad else 0)


func _plain(s: Composer.Score) -> Dictionary:
	return {"notes": s.notes, "length": s.length, "pause": s.pause}
