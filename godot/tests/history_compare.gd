extends SceneTree
## Compares the history and the settled land of a seed with that of the Python game: godot --headless --path godot -s tests/history_compare.gd -- REFERENCE.json
## The reference comes from ``history_reference.py``.

var bad := 0


func _init() -> void:
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var world := World.new(int(ref.seed), int(ref.side))
	for stage: Array in World.STAGES:
		world.do_stage(stage)
		if stage[1] == History.run:
			_compare(lists(world), ref.history)
		elif stage[1] == Settlements.run:
			_compare(towns(world), ref.towns)
	print("seed ", ref.seed, ", ", ref.side, " tiles, milliseconds: ", world.timings)
	_compare(zones(world), ref.zones)
	print("all the same" if bad == 0 else "%d lists WRONG" % bad)
	quit(1 if bad else 0)


func _compare(mine: Dictionary, theirs: Dictionary) -> void:
	for key: String in theirs:
		var a: Array = mine[key]
		var b: Array = theirs[key]
		var off := absi(a.size() - b.size())
		var first := ""
		for i in range(mini(a.size(), b.size())):
			if not _same(a[i], b[i]):
				off += 1
				if first == "":
					first = "\n      %d here:   %s\n      %d Python: %s" % [i, _part(a[i], b[i]), i, _part(b[i], a[i])]
		bad += int(off > 0)
		print("  ", "WRONG " if off else "ok   ", key, "  ", a.size(), " of ", b.size(), "" if off == 0 else ", %d differ, the first:%s" % [off, first])


func _same(a: Variant, b: Variant) -> bool:
	if b == null:
		return a == null or a == Records.NEVER or a == Records.NOBODY
	if b is bool:
		return bool(a) == b
	if b is Array:
		if a.size() != b.size():
			return false
		for i in range(b.size()):
			if not _same(a[i], b[i]):
				return false
		return true
	return str(a) == b if b is String else absf(float(a) - float(b)) < 1e-9


static func lists(w: World) -> Dictionary:
	var pairs := func(d: Dictionary) -> Array:
		var out := []
		for k: int in d:
			out.append([k, d[k]])
		out.sort()
		return out
	return {
		"events": w.events.map(func(e: Records.Event) -> Array: return [e.year, e.kind, e.text, e.cause]),
		"sites": w.sites.map(func(s: Records.Site) -> Array: return [s.name, s.meaning, s.kind, s.original_kind, s.x, s.y, s.civ, s.founded, s.ruined, s.population,
			s.peak_population, s.race, s.style, s.defenses, s.resources, s.religion, s.notes, s.owners.size()]),
		"realms": w.civilizations.map(func(c: Records.Realm) -> Array: return [c.name, c.meaning, c.race, c.founded, c.fallen, c.capital, c.population, c.peak_population,
			c.wealth, c.religion, c.techs, c.domains, c.ruler, pairs.call(c.relations)]),
		"figures": w.figures.map(func(f: Records.Figure) -> Array: return [f.name, f.meaning, f.role, f.born, f.died, f.death_cause, f.traits, f.skill, f.renown, f.buried_at,
			f.titles, f.site]),
		"artifacts": w.artifacts.map(func(a: Records.Artifact) -> Array: return [a.name, a.kind, a.material, a.made, a.powers, a.holder, a.site, a.lost, a.depicts, a.history]),
		"books": w.books.map(func(b: Records.Book) -> Array: return [b.title, b.native_title, b.form, b.year, b.copies, b.lost]),
		"routes": w.trade_routes.map(func(r: Records.Route) -> Array: return [r.a, r.b, r.opened, r.closed, r.mode, r.cost, r.goods_ab, r.goods_ba, Array(r.path)]),
		"wars": w.wars.map(func(x: Records.War) -> Array: return [x.name, x.attacker, x.defender, x.start, x.end, x.cause, x.outcome, x.battles]),
		"faiths": w.religions.map(func(r: Records.Religion) -> Array: return [r.name, r.deities, r.founded, r.tenets, r.sites]),
		"gods": w.deities.map(func(d: Records.Deity) -> Array: return [d.name, d.epithet, d.spheres, d.kind]),
		"houses": w.dynasties.map(func(d: Records.Dynasty) -> Array: return [d.name, d.meaning, d.founded, d.ended, d.end_cause, d.rulers, d.members])}


## The first entry of a list that differs from the other one.
func _part(a: Variant, b: Variant) -> Variant:
	if a is Array and b is Array and a.size() == b.size() and a.size() > 0 and a.any(func(v: Variant) -> bool: return v is Array):
		for i in range(a.size()):
			if not _same(a[i], b[i]) and not _same(b[i], a[i]):
				return [i, a[i]]
	return a


static func towns(w: World) -> Dictionary:
	var plans := w.sites.filter(func(s: Records.Site) -> bool: return s.kind != "lair").map(func(s: Records.Site) -> SitePlan: return SitePlan.new(w, s))
	var residents := func(d: Dictionary) -> Array: return d.keys().map(func(k: String) -> Array: return [k, d[k]])
	return {
		"places": w.sites.map(func(s: Records.Site) -> Array: return [s.name, s.kind, s.subtype, s.rank, s.x, s.y, s.rx, s.ry, s.extent, s.civ, s.founded, s.population,
			s.parent, s.resources, residents.call(s.residents), s.mixed, s.quarter]),
		"borders": range(w.h).map(func(y: int) -> Array: return Array(w.f.territory.slice(y * w.w, (y + 1) * w.w))),
		"rooms": plans.map(func(p: SitePlan) -> Array: return p.rooms.map(func(r: SitePlan.Room) -> Array:
			return [r.kind, r.level, r.x, r.y, r.w, r.h, r.condition, r.features, r.artifacts, r.books, r.tombs, r.links]) + [p.features]),
		"structures": w.sites.map(func(s: Records.Site) -> Array: return w.layout.of(s).map(func(st: Layout.Structure) -> Array:
			return [Layout.WORDS[st.kind], st.label, st.box.position.x, st.box.position.y, st.box.size.x, st.box.size.y, st.level, st.condition, st.room, st.ruined,
				st.role, st.quarter]))}


static func zones(w: World) -> Dictionary:
	var out := towns(w)
	out.merge({
		"danger": range(w.h).map(func(y: int) -> Array: return Array(w.f.danger.slice(y * w.w, (y + 1) * w.w))),
		"hearts": w.hearts.map(func(v: Vector3i) -> Array: return [v.x, v.y, v.z]), "starts": w.starts.map(func(v: Vector2i) -> Array: return [v.x, v.y]),
		"realms": w.civilizations.map(func(c: Records.Realm) -> Array: return [c.population, c.peak_population, c.sites.size()]),
		"faiths": w.religions.map(func(r: Records.Religion) -> int: return r.sites)})
	return out
