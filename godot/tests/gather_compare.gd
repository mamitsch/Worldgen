extends "res://tests/fight_compare.gd"
## Lets the parties of ``gather_reference.py`` gather again: godot --headless --path godot -s tests/gather_compare.gd -- REFERENCE.json


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var flora := {}
	for p: Dictionary in Tables.of("flora"):
		flora[p.key] = p
	for i in range(ref.rows.size()):
		var r: Dictionary = ref.rows[i]
		var party := Party.new()
		for who: Array in r.who:
			var h := Hero.create(who[0], who[1], who[2], {"sex": who[3], "seed": int(ref.seed)})
			h.rise_to(int(r.level))
			h.skills.herbalism = int(r.skill)
			party.add(h)
		for t: Dictionary in r.takes:
			var plants: Array = t.plants.map(func(p: Array) -> Array: return [Vector2i(int(p[0]), int(p[1])), flora[p[2]]])
			var take := Gather.fell(party, plants[0][0], flora.oak, int(ref.seed)) if t.fell else Gather.pick(party, plants, t.danger, int(ref.seed), int(t.minutes))
			check("party %d" % i, [take.text, take.minutes, take.used.map(func(u: Vector2i) -> Array: return [u.x, u.y])], [t.text, t.took, t.used])
		check("party %d after it" % i, party.members.map(state), r.after)
	print("seed ", ref.seed, ": ", ref.rows.size(), " parties gather, ", "all the same" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
