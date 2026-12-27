extends "res://tests/fight_compare.gd"
## Explores the dungeons of ``delve_reference.py`` in the same way: godot --headless --path godot -s tests/delve_compare.gd -- REFERENCE.json

var _log := []


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var from := Time.get_ticks_msec()
	for r: Dictionary in ref.rows:
		_explore(r, int(ref.seed))
	print("all the same: " if bad == 0 else "%d are different of " % bad, ref.rows.size(), " dungeons, ", Time.get_ticks_msec() - from, " ms")
	quit(int(bad > 0))


func _explore(r: Dictionary, seed_: int) -> void:
	var what := "delve %d (%s, level %d)" % [int(r.seed), r.theme, int(r.level)]
	var party := Party.new()
	for i in range(r.party.size()):
		var who: Array = r.party[i]
		var h := Hero.create(who[0], who[1], who[2], {"sex": "female" if Rules.entry("classes", who[2]).sex == "female" else "male", "seed": seed_})
		h.rise_to(int(r.rise))
		h.inventory = r.gear[i][0].map(Rules.item)
		h.ammo = Rules.whole(r.gear[i][1])
		for s: String in h.equipment:
			h.equipment[s] = Rules.item(r.gear[i][2][s]) if r.gear[i][2].has(s) else null
		party.add(h)
	party.lamp = Light.TORCH
	party.fuel = int(r.fuel)
	party.lit = r.lit
	var d := Dungeon.generate(int(r.seed), int(r.level), int(r.floors), r.theme, "The Test")
	d.danger = int(r.danger)
	var run := Delve.new(d, party, 480, 5)
	_log = run.enter()
	autoplay(run, 1500)
	if run.over != "defeat":
		_log += run.enter()
		autoplay(run, 700)
	# the Python game names a pack that finds the camp and then lets another one attack: here only the one that comes is named
	r.log = r.log.filter(func(t: String) -> bool: return not t.begins_with("Ambush! ") or not t.ends_with(" upon the camp."))
	var mine := _log.map(func(n: Dictionary) -> String: return n.text)
	for k in range(maxi(mine.size(), r.log.size())):
		if k >= mine.size() or k >= r.log.size() or mine[k] != r.log[k]:
			bad += 1
			print(what, ", line ", k, " of ", r.log.size(), ":\n   after ", mine.slice(maxi(0, k - 3), k), "\n   mine  ", mine[k] if k < mine.size() else "-", "\n   there ", r.log[k] if k < r.log.size() else "-")
			return
	var seen := 0
	for s: Delve.Known in run.state.values():
		seen += s.seen.size()
	check(what, {"over": run.over, "minutes": run.minutes, "steps": run.steps, "depth": run.depth, "pos": [run.pos.x, run.pos.y], "beaten": run.beaten, "light": Light.text(party), "seen": seen,
		"heroes": party.members.map(state)}, r.end)
	var copy := Delve.new(d, party, run.minutes, 5)              # a journey that is saved and loaded is the same
	copy.load_from(JSON.parse_string(JSON.stringify(run.to_dict())))
	check(what + " saved", JSON.stringify(copy.to_dict()), JSON.stringify(run.to_dict()))


static func _hurt(d: Delve) -> float:
	var now := 0.0
	var most := 0.0
	for m: Hero in d.alive():
		now += m.hp
		most += m.max_hp
	return 1.0 - now / maxf(1, most)


func _act(d: Delve, notes: Array) -> void:
	_log += notes
	while d.fight:
		d.fight.run()
		_log += d.after_fight()


static func _count(of: Dictionary, key: Variant) -> int:
	of[key] = of.get(key, 0) + 1
	return of[key]


## ``autoplay`` of ``worldgen/dungeon/auto.py``.
func autoplay(d: Delve, most: int) -> void:
	var goal := d.dungeon.depth()
	var visited := {}
	var searched := {}
	for k: int in d.state:
		visited[k] = {}
		searched[k] = {}
	var tries := {}
	var heading := {}
	var leaving := false
	for _k in range(most):
		if d.over:
			break
		var f := d.floor_()
		var st := d.here()
		var pos := d.pos
		var been: Dictionary = visited[d.depth]
		been[pos] = true
		var acts := d.actions()
		var key := [d.depth, pos]
		if d.party.members.size() - d.alive().size() >= 2:
			leaving = true
		if _hurt(d) > (0.35 if Camp.portions(d.party) else 1.0 - Camp.HUNGRY_HP + 0.05) and tries.get("camp", 0) < 12 * goal:
			_count(tries, "camp")
			_act(d, d.camp())
			continue
		if "portal" in acts and (leaving or d.beaten == d.dungeon.depth()):
			_act(d, d.leave())
			continue
		if "drink" in acts:
			var w: Dungeon.Fountain = f.fountains[pos]
			if (_hurt(d) > 0.2 or not st.tasted.has(w.id)) and not (st.tasted.has(w.id) and w.kind in ["poison", "stupor"]) and tries.get(["drink", key], 0) < 2:
				_count(tries, ["drink", key])
				_act(d, d.drink())
				continue
		if "open chest" in acts and tries.get(["chest", key], 0) < 8:
			var n := _count(tries, ["chest", key])
			var c: Dungeon.Chest = f.chests[pos]
			if not st.inspected.has(c.id):
				_act(d, d.inspect_chest())
			elif "disarm chest" in acts and st.inspected[c.id] and n <= 3:
				_act(d, d.disarm_chest())
			elif "pick lock" in acts:
				_act(d, d.pick_lock() if n <= 5 else d.force_lock())
			else:
				_act(d, d.open_chest())
			continue
		var did := false
		for a: Array in [["disarm trap", 3], ["pick door", 3], ["force door", 6]]:
			if a[0] in acts and tries.get([a[0], key], 0) < a[1]:
				_count(tries, [a[0], key])
				_act(d, d.do(a[0]))
				did = true
				break
		if did:
			continue
		if not searched[d.depth].has(pos) and (pos.x + pos.y) % 3 == 0 and not leaving:
			searched[d.depth][pos] = true
			_act(d, d.search())
			continue
		var known := st.seen.keys().filter(func(p: Vector2i) -> bool: return d.passable(p) and not been.has(p))
		var open := f.boss < 0 or st.cleared.has(f.boss)
		var gate: Variant = d.portal()
		var lost: bool = leaving and pos != f.up and (gate == null or pos != gate) and d.path_to(f.up).is_empty()
		var path := []
		if known and (lost or not leaving):
			if heading.get(d.depth) not in known:
				heading[d.depth] = Records.smallest(known, func(p: Vector2i) -> Array: return [absi(p.x - pos.x) + absi(p.y - pos.y), p.x, p.y])
			path = d.path_to(heading[d.depth])
			if path.is_empty():
				been[heading[d.depth]] = true
				continue
		elif not leaving and d.depth < goal and f.down != null and open and (pos == f.down or d.path_to(f.down)):
			if pos == f.down:
				_act(d, d.descend())
				continue
			path = d.path_to(f.down)
		else:
			leaving = true
			path = d.path_to(gate if gate != null and d.path_to(gate) else f.up)
			if path.is_empty():
				if pos != f.up:
					break
				_act(d, d.ascend())
				continue
		var before := d.pos
		_act(d, d.move(path[0]))
		if d.pos == before and not d.over and d.actions().is_empty():
			been[before + path[0]] = true
