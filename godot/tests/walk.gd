extends SceneTree
## Plays the game by its own keys and saves pictures: godot --path godot -s tests/walk.gd -- OUTPUT_DIRECTORY
## It needs a window, since pictures are drawn.

var out := ""
var game: Node
var bad := 0


func _init() -> void:
	out = OS.get_cmdline_user_args()[0]
	if not clear_saves():
		quit(1)
		return
	Pages.density = 1.0                                      # a desk, whatever screen this is
	_play.call_deferred()


## The play tests begin without a saved journey, and must not take that of somebody who plays on this computer: only where a test has been
## alone before are saves thrown away. Give the tests a HOME of their own.
static func clear_saves() -> bool:
	const MARK := "user://only_tests_play_here"
	var kept := Array(Journeys.BEFORE).filter(FileAccess.file_exists)
	var journeys := Journeys.all()
	if (kept or journeys) and not FileAccess.file_exists(MARK):
		print("WRONG  a journey is kept in %s: run this with a HOME of its own" % OS.get_user_data_dir())
		return false
	kept.map(DirAccess.remove_absolute)
	for h: Dictionary in journeys:
		Journeys.remove(h.id)
	FileAccess.open(MARK, FileAccess.WRITE).close()
	return true


func check(what: String, ok: bool) -> void:
	bad += int(not ok)
	print("ok    " if ok else "WRONG ", what)


func press(key: Key, seconds: float = 0.0) -> void:
	for down: bool in [true, false]:
		var e := InputEventKey.new()
		e.keycode = key
		e.physical_keycode = key
		e.unicode = key if key < 128 else 0
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(maxf(seconds, 0.05)).timeout


func touch(at: Vector2, seconds: float) -> void:
	for down: bool in [true, false]:
		var e := InputEventScreenTouch.new()
		e.position = root.get_final_transform() * at
		e.pressed = down
		Input.parse_input_event(e)
		await create_timer(seconds).timeout


## Where a column of the land is on the screen.
func place_of(column: Vector2) -> Vector2:
	return Vector2(640, 400) + game.land.on_screen(column)


func picture(name: String) -> void:
	await create_timer(1.2).timeout
	await RenderingServer.frame_post_draw
	root.get_texture().get_image().save_png(out.path_join(name + ".png"))


func calm() -> void:
	while game._busy:
		await process_frame
	await create_timer(1.0).timeout


## The nearest place from which twenty steps to the south and to the east lead past nobody's door.
func _open_way(from: Vector2i) -> Vector2i:
	for r in range(0, 90, 3):
		for d: Vector2i in [Vector2i(r, 0), Vector2i(-r, 0), Vector2i(0, r), Vector2i(0, -r), Vector2i(r, r), Vector2i(-r, r)]:
			var free := true
			for k in range(44):
				var at := from + d + (Vector2i(0, k) if k < 22 else Vector2i(k - 22, 0))
				var col: Array = game.land.column(at)
				var st: Layout.Structure = game._stands(at)
				free = free and not col[0].wet[col[1]] and (st == null or st.kind == Layout.YARD)
			if free:
				return from + d
	return from


## The screen on which a party is formed, once it is there; from the main menu a new game leads to it, in world 7 and without the choice of a place.
func forming() -> void:
	if game._front.visible:
		game._begin(7, 33, {})
	while not game._creation.visible:
		await process_frame
	await create_timer(0.3).timeout


## The game is left and started again, and the last journey goes on.
func _once_more() -> void:
	game.queue_free()
	await process_frame
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await process_frame
	check("the menu comes first", game._front.visible)
	await press(KEY_ENTER)                                   # Continue
	await calm()


func _play() -> void:
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await forming()
	await picture("form")
	await press(KEY_ENTER)
	await picture("ready_made")
	await press(KEY_ENTER)
	await calm()
	check("a ready-made party sets out with two keys", game.party.members.size() == 6 and not game._creation.visible)
	await picture("land")
	var at: Vector2i = game.land.party
	await press(KEY_RIGHT)
	await create_timer(0.3).timeout
	check("a tap is one step east", game.land.party == at + game.land.way_of(Vector2.RIGHT) or game._log[-1].begins_with("Deep"))
	at = game.land.party
	for k in range(3):
		await press(KEY_LEFT)
	await create_timer(1.0).timeout
	if game.land.party != at + 3 * game.land.way_of(Vector2.LEFT):
		print("      ", game.land.party - at, " ", game._log[-1], " ", game._fight.battle)
	check("three quick taps are three steps", game.land.party == at + 3 * game.land.way_of(Vector2.LEFT))
	at = game.land.party
	await touch(place_of(Vector2(at) + Vector2(4, 0)), 0.1)
	await create_timer(1.6).timeout
	check("a tap on the ground walks there", game.land.party == at + Vector2i(4, 0))
	at = game.land.party
	await touch(place_of(Vector2(at) + Vector2(3, 0)), 0.8)
	check("a long touch opens a menu, and nobody walked", game._scroll.visible and game.land.party == at)
	await picture("menu")
	await press(KEY_ESCAPE)
	check("Escape closes it", not game._scroll.visible)
	await press(KEY_X)
	await press(KEY_ENTER)
	await picture("told")
	await press(KEY_ESCAPE)
	await press(KEY_H)
	await picture("help")
	check("H opens the help", game._scroll.visible)
	await press(KEY_H)
	check("and closes it", not game._scroll.visible)
	at = _open_way(game.land.party)
	var home: Vector2i = game.land.party
	game.land.enter(game.world, at)
	game._arrive()
	await create_timer(0.5).timeout
	await press(KEY_S, 1.5)
	check("holding S walks south", game.land.party.y >= at.y + 5)
	game.land.enter(game.world, home)
	game._arrive()
	await press(KEY_M)
	check("M opens the map", game.map.visible)
	await picture("map")
	await press(KEY_Z)
	check("Z shows the danger zones", game.map.danger)
	await picture("danger")
	await press(KEY_Z)
	await press(KEY_M)
	check("M closes it", not game.map.visible)
	await press(KEY_L)
	check("L looks around", game._log.slice(-3).any(func(line: String) -> bool: return "The ground is" in line or "people live here" in line or "Nearby" in line))
	await _sheets()
	await _town()
	await _creatures()
	await press(KEY_PLUS)
	await picture("close")
	for k in range(3):
		await press(KEY_MINUS)
	await create_timer(2.0).timeout
	await picture("wide")
	at = game.land.party
	for h: Hero in game.party.members:
		var most := h.max_stamina
		h._refresh()
		check("the stamina of %s is up to date" % h.name, h.max_stamina == most)
	game._save()
	var heroes := JSON.stringify(game.party.to_list())
	await _once_more()
	check("the journey goes on where it ended", game.land.party == at)
	var again := JSON.stringify(game.party.to_list())
	check("with the same heroes", again == heroes)
	if again != heroes:
		var k := 0
		while k < mini(again.length(), heroes.length()) and again[k] == heroes[k]:
			k += 1
		print("      saved ", heroes.substr(maxi(0, k - 80), 200), "\n      now   ", again.substr(maxi(0, k - 80), 200))
	var i := 0
	for tile: Vector2i in _places():
		var site: Records.Site = game.world.layout.site_in(tile.y * game.world.w + tile.x)
		game.land.enter(game.world, game._street(tile) if site == null or site.stands() else Vector2i(site.rx, site.ry) * 48 + Vector2i(24, 24))
		game._arrive()
		game._look()
		game.land.zoom = 20
		await create_timer(2.5).timeout
		await picture("place%d" % i)
		i += 1
	game._toggle_map()
	for k in range(3):
		game._zoom(1)
	await picture("map_near")
	game.map.picked.emit(game.world.start_tile())
	check("the map tells about a town and the way there", game._log.slice(-2).any(func(l: String) -> bool: return "people live here" in l) and (game._plan == null or "on foot" in game._log[-1]))
	await picture("map_story")
	game._toggle_map()
	game._make(3, 65, {"choose": true})
	await _own_party()
	while not game.map.choosing:
		await process_frame
	await picture("choose")
	await press(KEY_RIGHT)
	await press(KEY_RIGHT)
	await press(KEY_ENTER)
	await picture("start_told")
	var begin: Array = game._scroll.find_children("*", "Button", true, false).filter(func(b: Button) -> bool: return b.text == "Begin here")
	check("a place tells about itself before one begins there", game._scroll.visible and begin.size() == 1)
	begin[0].pressed.emit()
	await calm()
	game._scroll.close()                                     # it tells of the luck of the place
	check("the journey begins at the chosen star", game._tile() == game.world.starts[2].y * 65 + game.world.starts[2].x)
	check("it stands at the array stone of its town and knows it", game._stone != null and game._stone.site != null and game._stones.touched.has(game._stone.id))
	await _walls()
	await _mountain()
	await _ore()
	await _fated_journey()
	print("frames per second: ", Engine.get_frames_per_second())
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)


## A mountain, a river, a cold place, a wet one, and one of each kind of settlement.
func _places() -> Array:
	var w: World = game.world
	var found := {}
	for i in range(w.w * w.h):
		var kind := ""
		if w.f.biome[i] == Biomes.MOUNTAIN:
			kind = "mountain"
		elif w.f.water[i] == World.WATER_RIVER:
			kind = "river"
		elif w.f.biome[i] in [Biomes.TAIGA, Biomes.TUNDRA]:
			kind = "cold"
		elif w.f.biome[i] in [Biomes.SWAMP, Biomes.MARSH, Biomes.MANGROVE]:
			kind = "wet"
		if kind and not found.has(kind):
			found[kind] = Vector2i(i % w.w, i / w.w)
	for s in w.sites:
		var kind := "ruin" if not s.stands() and s.civ != Records.NOBODY else "field" if s.kind == "farm" and s.extent > 1 else s.kind
		if kind in ["city", "ruin", "field", "mine", "village"] and not found.has(kind):
			found[kind] = Vector2i(s.x, s.y)
	return found.values()


## A night at the inn, something bought, put on and sold, and somebody called back from the dead.
func _town() -> void:
	var v: ServiceView = game._service
	var money: int = Purse.total(game.party)
	await press(KEY_T)
	check("T leads to the inn", v.visible and v.service == "inn")
	await picture("inn")
	for h: Hero in game.party.members:
		h.hp = 1
		h.gold += 1500
	v.show_page()
	var before: int = game.minutes
	await press(KEY_DOWN)
	await press(KEY_ENTER)
	check("a room is paid and the night begins", not v.visible)
	while game._busy:
		await process_frame
	check("it is morning, and everybody feels better", game.minutes > before and game.minutes / 60 % 24 == 7 and game.party.members.all(func(h: Hero) -> bool: return h.hp > 1))
	print("      ", game._log.slice(-3))
	await press(KEY_T)
	await press(KEY_TAB)
	await create_timer(0.3).timeout
	v._go(v.town.shops[0].id)
	await create_timer(0.3).timeout
	check("the first shop has its page", v.town.shop(v.service) != null)
	await picture("shop")
	money = Purse.total(game.party)
	await press(KEY_ENTER)
	await create_timer(0.2).timeout
	check("Enter buys", Purse.total(game.party) < money)
	await press(KEY_RIGHT)
	check("right is the next hero", v.at == 1)
	for s: Shop in v.town.shops:
		v._go(s.id)
		await picture("shop_" + s.kind)
		for r: Dictionary in s.listing(v._hero(), game.party):
			if v._bought.is_empty() and r.item.slot and r.usable and r.affordable and r.item.kind != "ammo":
				v._done(s.buy(game.party, v._hero(), r.item.key, r.used), r.item)
				await picture("bought")
				v._put_on()
				check("what is bought can be put on: " + v._note.text, v._hero().equipment.values().any(func(it: Variant) -> bool: return it != null and it.key == r.item.key))
				v._inspect(r.item, "")
				await picture("inspected")
				game._scroll.close()
				break
	await press(KEY_S)
	await create_timer(0.3).timeout
	check("S turns to selling", v.selling)
	await picture("selling")
	if v.town.temple:
		game.party.members[2].die()
		v._go("temple")
		await create_timer(0.3).timeout
		await picture("temple")
		await press(KEY_ENTER)
		check("the priests raise the dead", game.party.members[2].alive())
	if v.town.masters:
		v._go("school")
		await picture("masters")
	await press(KEY_ESCAPE)
	check("Escape leaves", not v.visible and game._heroes.visible)
	var kept := Towns.new(game.world)
	kept.load_from(JSON.parse_string(JSON.stringify(game._towns.to_dict())))
	var id: String = v.town.shops[0].id
	check("the shelves stay as they were left", kept.at(v.town.site, game.party, game.minutes).shop(id).stock == v.town.shop(id).stock)
	for st: Layout.Structure in game.world.layout.of(v.town.site):
		if st.role == "inn" and game._serves(st) and st.level == 0:
			var door: Vector2i = st.box.get_center() + Vector2i(0, st.box.size.y / 2 + 2)
			game.land.enter(game.world, door)
			game._bring_to_life()
			game._life.remove(game._life.beings.duplicate())
			game._arrive()
			await create_timer(1.0).timeout
			var on_screen: Vector2 = place_of(Vector2(st.box.get_center()))
			var move := InputEventMouseMotion.new()
			move.position = root.get_final_transform() * on_screen
			Input.parse_input_event(move)
			await create_timer(0.3).timeout
			check("the pointer shows a door", game._hint.sign_ == "enter")
			await picture("hint_enter")
			await touch(on_screen, 0.1)
			await create_timer(2.5).timeout
			check("a tap on the inn goes in", v.visible and v.service == "inn")
			await press(KEY_T)
			check("T leaves again", not v.visible)
			return
	print("      this town has no door to its inn")


## A town wall holds the party up, its gate lets it in.
func _walls() -> void:
	var layout: Layout = game.world.layout
	for s: Records.Site in game.world.sites:
		if s.style != "walled" or not s.defenses or not s.stands():
			continue
		for st: Layout.Structure in layout.of(s):
			if st.kind == Layout.GATE and st.box.size.x == 2:
				var gate := st.box.position
				var out_ := Vector2i.UP if layout.at(gate.x, gate.y + 1).kind == Layout.YARD else Vector2i.DOWN
				game.land.enter(game.world, gate + out_ + Vector2i(6, 0))
				check("a wall blocks the way", not game._step(-out_) and "nearest gate" in game._log[-1])
				game.land.enter(game.world, gate + out_)
				check("a gate lets through", game._step(-out_) and game._step(-out_))
				game.land.zoom = 20
				await create_timer(2.5).timeout
				await picture("walled")
				return
	print("      no walled town in this world")


## Through the gate into a city below the mountain, to its inn, and into the rock.
func _mountain() -> void:
	game._make(8, 65, {"party": game.party.to_list(), "fed": 0})
	await calm()
	var w: World = game.world
	for rank: String in ["city", "town", "village"]:
		var fits := w.sites.filter(func(s: Records.Site) -> bool: return Halls.has(w, s) and s.rank == rank)
		if fits.is_empty():
			continue
		var s: Records.Site = fits[0]
		print("      ", s.name, ", ", s.rank, " of ", s.population)
		var gate := Halls.gate_of(s)
		game.land.enter(w, gate + Vector2i(0, 6))
		game._bring_to_life()
		game._life.remove(game._life.beings.duplicate())
		game._arrive()
		game.land.zoom = 28
		await create_timer(2.0).timeout
		await picture("gate_" + rank)
		check("the sign at the gate says down", game._deed(gate) == "down")
		game._visit()
		check("the way to the gate is told", "lies in the mountain" in game._log[-1])
		for k in range(6):
			if game.land.depth == 0 and not game._busy:
				game._step(Vector2i.UP)
				await create_timer(0.1).timeout
		await calm()
		check("walking into the gate leads down", game.land.depth == 1)
		await picture("halls_" + rank)
		game.land.zoom = 10
		game.land.enter(w, game.land.party + Vector2i(0, 25 - Halls.frame(s).size.y), 1)
		await create_timer(4.0).timeout
		await picture("halls_wide_" + rank)
		game.land.enter(w, gate, 1)
		game.land.zoom = 28
		var inns := w.layout.of(s).filter(func(st: Layout.Structure) -> bool: return st.role == "inn")
		game._go_in(inns[0])
		for k in range(200):
			await create_timer(0.1).timeout
			if game._service.visible:
				break
		check("a tap leads through the streets into the inn", game._service.visible)
		game._service.close()
		await picture("street_" + rank)
		if rank == fits[0].rank and game.party.members[0].skill("mining") >= 0:
			for d in range(1, 80):
				if game.land.is_solid(gate + Vector2i(d, 0)):
					game.land.enter(w, gate + Vector2i(d - 1, 0), 1)
					await create_timer(1.5).timeout
					var before: int = game.minutes
					var rock := gate + Vector2i(d, 0)
					check("rock shows the pick", game._deed(rock) == "mine" and not game._step(Vector2i.RIGHT))
					game._tap(rock)
					await create_timer(0.8).timeout
					check("a tap digs it away: " + game._log[-1], not game.land.is_solid(rock) and game.minutes >= before + 20 and game._step(Vector2i.RIGHT))
					await picture("dug")
					game._save()
					check("the save keeps it", [posmod(rock.x, w.voxels()), rock.y] in game._load().dug.map(func(p: Array) -> Array: return [int(p[0]), int(p[1])]))
					break
		game.land.enter(w, gate + Vector2i(0, -2), 1)
		game._house = null
		game._go_in(game._stands(gate))
		await create_timer(1.5).timeout
		await calm()
		check("the stair leads up again", game.land.depth == 0 and game.land.party == gate)
	game._save()
	await _once_more()
	check("the same world after loading", game.world.edition == World.EDITION and game.world.sites.size() == w.sites.size())


## A search shows ore, a tap digs for it, and what nobody can carry is taken up later.
func _ore() -> void:
	var rng := RandomNumberGenerator.new()
	rng.seed = 5
	var w: World = game.world
	for m: Hero in game.party.members:
		m.skills.mining = 60
	for k in range(60):
		var tile := Vector2i(rng.randi() % w.w, rng.randi() % w.h)
		if w.f.ocean[tile.y * w.w + tile.x] or w.f.lake[tile.y * w.w + tile.x] >= 0:
			continue
		var at: Vector2i = game._dry_ground(tile)
		if w.veins().seams(at, Gather.reach(game.party), 2, {}, game.land.ground_of).is_empty():
			continue
		game.land.enter(w, at)
		game._bring_to_life()
		game._life.remove(game._life.beings.duplicate())
		await create_timer(2.0).timeout
		await press(KEY_E)
		await picture("ore_signs")
		check("the search shows ore", game._seams.size() > 0)
		print("      ", game._log)
		var to: Vector2i = game._seams.values()[0]
		var n: int = game._seams.size()
		check("the sign for it is a pick", game._deed(to) == "mine" or game._being_near(to) != null)
		game._life.remove(game._life.beings.duplicate())     # nobody shall come between
		game._go_mine(to)
		for i in range(60):
			await create_timer(0.1).timeout
			if game._seams.size() < n:
				break
		check("a tap digs it out: " + game._log[-1], game._seams.size() < n and game._mined.size() > 0)
		var here: Vector2i = game.land.party
		game._piles.lay(game._spot(here + Vector2i(3, 0)), "iron_ore", 2, game.minutes)
		game._show_finds()
		await picture("bundle")
		check("things on the ground show a hand", game._deed(here + Vector2i(3, 0)) == "take")
		await press(KEY_P)
		await create_timer(1.5).timeout
		check("they are picked up: " + game._log[-1], game._piles.places().is_empty())
		return
	check("there is ore somewhere", false)


## Creatures live around the party, move with the minutes, come for it and flee from it.
func _creatures() -> void:
	game.land.enter(game.world, _open_way(game.land.party))
	game._bring_to_life()
	game._arrive()
	while game._life.awake().is_empty() or not game.land.ahead.is_empty():
		await process_frame
	print("      ", game._life.beings.size(), " creatures in ", game._life.awake().size(), " cells")
	var before := {}
	for b: Life.Being in game._life.beings:
		before[b.uid] = Vector2i(b.x, b.y)
	await press(KEY_D, 3.0)
	await create_timer(1.0).timeout
	check("they move", game._life.beings.any(func(b: Life.Being) -> bool: return before.has(b.uid) and before[b.uid] != Vector2i(b.x, b.y)))
	for b: Life.Being in game._life.beings:
		if (Vector2i(b.x, b.y) - game.land.party).length() < 40:
			game._tell_being(b)
			await picture("being")
			check("a scroll tells about a creature", game._scroll.visible)
			await press(KEY_ESCAPE)
			break
	await _gathering()
	await _knowing()
	check("every step was a minute for them", game._life.time == game.minutes and game._lived == 0)
	for kind: String in ["hostile", "shy"]:
		for b: Life.Being in game._life.beings:
			if b.domain == Life.LAND and b.species.temper == kind and game._life.attacks(b) == (kind == "hostile"):
				game.land.enter(game.world, Vector2i(b.x + 5, b.y))
				game._bring_to_life()
				var start: float = game._life.time
				game.land.zoom = 28
				await create_timer(2.5).timeout
				await picture(kind)
				var log_: Array = game._log
				for k in range(16):
					game._lived += 1
					game._life.time = maxf(game._life.time, start)
					await create_timer(0.15).timeout
					if game._log != log_ or game._fight.battle:
						break
				print("      ", kind, " ", b.species.key, ": ", game._log[-1])
				if kind == "hostile":
					check("a hostile one comes", game._fight.battle != null)
					await _fights()
				break


## A herb by a tap, a tree by the menu, a search, and what is gathered stays gathered.
func _gathering() -> void:
	game._life.remove(game._life.beings.duplicate())
	var spot: Variant = null                                 # a place with a herb two or three steps away and a tree not far
	var who := Gather.best(game.party, "herbalism")
	for r in range(1, 9):
		for c: Vector2i in [Vector2i(r, 0), Vector2i(-r, 0), Vector2i(0, r), Vector2i(0, -r), Vector2i(r, r), Vector2i(-r, -r)]:
			var g: Ground = game.land.ground(LandView.chunk_of(game.land.party) + c)
			if g == null or spot != null:
				continue
			for p: Vector2i in g.plants:
				var at: Vector2i = (LandView.chunk_of(game.land.party) + c) * 48 + p
				if spot == null and Gather.use(g.plants[p]) == "herb" and not Gather.too_hard(who, "herbalism", Rules.item(g.plants[p].gives).level) and game._deed(at + Vector2i(2, 0)) != "no":
					spot = at
	if spot == null:
		print("      no herb around here")
		return
	game.land.enter(game.world, spot + Vector2i(2, 0))
	game._bring_to_life()
	game._life.remove(game._life.beings.duplicate())
	game.land.zoom = 28
	while not game.land.ready_here():
		await process_frame
	game._arrive()
	await create_timer(1.0).timeout
	game.land.found = [{}, {}]
	check("a healing plant or root does not show by itself", not Herbs.hides(game.land.column(spot)[0].plants[Vector2i(posmod(spot.x, 48), posmod(spot.y, 48))]) or (game._plant_at(spot) == null and game._short_name(spot, null) != "Rock"))
	who.skills.herbalism = 75
	who.lore = {"plants": {}, "herbs": {}}
	for p: Dictionary in Tables.of("flora"):
		who.lore.plants[p.key] = 75.0
	game._look_for_plants(true)
	print("      ", game._log.slice(-4))
	game.land.reveal([spot])
	check("once noticed it does", game._plant_at(spot) != null and game.land.found_places().size() > 0)
	var on_screen := place_of(Vector2(game.land.party) + Vector2(-2, 0))
	var move := InputEventMouseMotion.new()
	move.position = root.get_final_transform() * on_screen
	Input.parse_input_event(move)
	await create_timer(0.3).timeout
	check("the pointer shows a sprig over a herb", game._hint.sign_ == "gather")
	await picture("hint_gather")
	var before: int = game.minutes
	await touch(on_screen, 0.1)
	await create_timer(0.4).timeout
	check("a tap gathers it", game._plant_at(spot) == null and game.minutes > before and "gathers" in game._log[-1])
	print("      ", game._log[-1])
	await picture("gathered")
	for need: Array in [["healing_herb", 5], ["mana_root", 2]]:
		game.party.members[0].give(Rules.item(need[0]), need[1])
	game._heroes.page = 0
	game._heroes.open(0)
	for k in range(6):
		await process_frame
	await picture("remedies")
	game._heroes._make_simple(game.party.members[0], "simple_paste")
	check("a healing paste from the pack page", game.party.members[0].count("simple_paste") == 1 and "Healing Paste" in game._log[-1])
	game._heroes._herbs(who)
	for k in range(6):
		await process_frame
	await picture("plants_page")
	game._heroes.scroll.close()
	game._heroes.close()
	await create_timer(0.3).timeout
	await touch(on_screen + Vector2(0, 28), 0.7)
	check("a long touch opens a menu there", game._scroll.visible)
	await press(KEY_ESCAPE)
	before = game.minutes
	await press(KEY_E)
	check("a search takes ten minutes", game.minutes == before + 10)
	await picture("searched")
	var tree: Variant = null
	for t: Array in game._plants_near(14):
		if Gather.use(t[1]) == "wood" and tree == null:
			tree = t[0]
	if tree != null:
		game._menu(place_of(Vector2(tree)))
		await picture("menu_tree")
		await press(KEY_ESCAPE)
		game._go_gather(tree)
		for k in range(60):
			await create_timer(0.1).timeout
			if game._plant_at(tree) == null or not game._work.is_valid():
				break
		check("the party goes to a tree and fells it", game._plant_at(tree) == null)
		print("      ", game._log[-1])
	var saved: Dictionary = game._load()
	check("what is gathered is saved", saved.gathered.size() == game.land.gathered_places().size() and saved.gathered.size() > 0)
	game._bring_to_life()


## A creature put near the party: a mouse shows what a click does, a tap looks at or attacks it, and experience shows more.
func _knowing() -> void:
	game._life.remove(game._life.beings.duplicate())
	var made := func(key: String, level: int, away: Vector2i) -> Life.Being:
		var b := Life.Being.new()
		for s: Dictionary in Tables.of("fauna").species:
			if s.key == key:
				b.species = s
		b.level = level
		b.aspect = "flame"
		b.uid = 900000000 + level
		b.x = posmod(game.land.party.x + away.x, game.world.voxels())
		b.y = game.land.party.y + away.y
		game._life.beings.append(b)
		game._life.spots[Vector2i(b.x, b.y)] = b
		return b
	game.land.zoom = 28
	var elk: Life.Being = made.call("elk", 8, Vector2i(6, 0))
	check("a stranger at first sight", game._facts(elk).is_empty() and Lore.called(elk) == "flame elk")
	var move := InputEventMouseMotion.new()
	move.position = root.get_final_transform() * place_of(Vector2(game.land.party) + Vector2(6, 0))
	Input.parse_input_event(move)
	await create_timer(0.2).timeout
	check("the pointer shows an eye", game._hint.sign_ == "look")
	await picture("hint_look")
	await touch(place_of(Vector2(game.land.party) + Vector2(6, 0)), 0.1)
	check("a tap looks", game._scroll.visible)
	await picture("look")
	await press(KEY_ESCAPE)
	var heroes: Array = game.party.members.map(func(h: Hero) -> int: return h.level)
	for h: Hero in game.party.members:
		h.level = 18
		h.highest_level = 18
		h.skills.mythology = 40
	check("the experienced inspect it from here", game._close(Vector2i(6, 0)) and not game._facts(elk).has("special"))
	for k in range(4):
		game._tell_being(elk)
		await picture("inspect%d" % k)
		await press(KEY_ESCAPE)
	var scout: Hero = Records.largest(game.party.members, func(h: Hero) -> float: return Knowing.of_kind(h, "elk"))
	var knows: Array = game.party.members.map(func(h: Hero) -> float: return Knowing.of_kind(h, "elk"))
	check("only %s knows it better now: %s" % [scout.name, knows], Knowing.of_kind(scout, "elk") > 1 and knows.filter(func(n: float) -> bool: return n > 0).size() == 1 and elk.lessons[scout] == Knowing.LESSONS)
	Knowing.teach(game.party.members[2], "elk", ["animal"], Knowing.STUDIED, 9.0)
	check("the one who knows it best looks", game._scout(elk) == game.party.members[2])
	game._heroes.page = 1
	game._heroes._creatures(scout)
	await picture("creatures")
	await press(KEY_ESCAPE)
	for k in range(heroes.size()):
		game.party.members[k].level = heroes[k]
		game.party.members[k].highest_level = heroes[k]
		game.party.members[k].skills.mythology = 0
	game._life.remove([elk])
	var wolf: Life.Being = made.call("orc", 1, Vector2i(-4, 0))
	move.position = root.get_final_transform() * place_of(Vector2(game.land.party) + Vector2(-4, 0))
	Input.parse_input_event(move)
	await create_timer(0.2).timeout
	check("the pointer shows swords", game._hint.sign_ == "attack")
	await picture("hint_attack")
	await touch(place_of(Vector2(game.land.party) + Vector2(-4, 0)), 0.1)
	for k in range(30):
		await create_timer(0.1).timeout
		if game._fight.battle:
			break
	check("a tap goes there and attacks", game._fight.battle != null)
	var view: FightView = game._fight
	if view.battle:
		check("they know nothing special of it", not view.battle.facts(0).has("special"))
		var orc: Monster = view.battle.enc.monsters.groups[0][0]
		orc.hp = 90                                            # so that it lasts a round
		orc.max_hp = 90
		await press(KEY_I)
		check("I is an order to inspect", view.battle.orders.size() == 1 and "Inspect" in view.battle.orders[0][0])
		await picture("fight_inspect")
		await press(KEY_ENTER)
		orc.hp = mini(orc.hp, 1)
		if view.battle.state() == Battle.ONGOING:
			check("then somebody knows more", game.party.members.filter(func(h: Hero) -> bool: return Knowing.of_kind(h, "orc") > 1).size() == 1 and game._scroll.visible)
			await picture("studied")
			await press(KEY_ESCAPE)
		else:
			print("      it did not last a round")
		for k in range(30):
			if view.battle.state() != Battle.ONGOING:
				break
			await press(KEY_ENTER)
		await press(KEY_ENTER)
	game._life.remove([wolf])
	game._bring_to_life()


## The fight that has just begun by the keys, a new level, a large one with magic, a night, and a defeat.
func _fights() -> void:
	var view: FightView = game._fight
	await picture("fight")
	var fighters := view.battle.party.members.filter(func(h: Hero) -> bool: return h.can_act()).size()
	await press(KEY_P)
	check("P is an order for the first hero", view.battle.orders.size() == 1)
	await press(KEY_BACKSPACE)
	check("Backspace takes it back", view.battle.orders.is_empty())
	await press(KEY_ENTER)
	check("Enter plays a round", view.battle.enc.round_no == 1 and fighters > 0)
	await picture("fight_round")
	for k in range(40):
		if view.battle.state() != Battle.ONGOING:
			break
		await press(KEY_ENTER)
	check("the first fight is won", view.battle.state() == Battle.WON)
	await picture("won")
	await press(KEY_ENTER)
	check("Enter goes on", view.battle == null and game._heroes.visible)
	var aldous: Hero = game.party.members.filter(func(h: Hero) -> bool: return h.name == "Aldous")[0]
	check("they have experience", aldous.xp > 0 or not aldous.alive())
	aldous.gain_xp(aldous.xp_for(2), false)
	game._heroes.refresh()
	await press(KEY_V)
	check("V opens the page of growth", game._heroes.is_open() and game._heroes.page == PartyView.GROWTH and game._heroes.at == game.party.members.find(aldous))
	await picture("growth")
	await press(KEY_ENTER)
	check("Enter takes the level", aldous.level == 2)
	await picture("growth_points")
	await press(KEY_ENTER)
	check("and then the hero decides", not game._heroes.owes(aldous))
	await press(KEY_ESCAPE)

	for h: Hero in game.party.members:
		h.rise_to(12)
	game._heroes_changed()
	var foes := []
	for key: Array in [["orc", 5], ["giant_bat", 3], ["skeleton", 4], ["wolf", 2]]:
		for s: Dictionary in Tables.of("fauna").species:
			if s.key == key[0]:
				for k in range(key[1]):
					var b := Life.Being.new()
					b.species = s
					b.level = 5
					foes.append(b)
	game._begin_fight(foes, "A test!")
	await picture("fight_groups")
	while not "spell" in view.battle.verbs():
		await press(KEY_P)
	await press(KEY_S)
	await picture("fight_spells")
	await press(KEY_DOWN)
	await press(KEY_ENTER)
	check("a spell from the list", view._list == "" and (view.battle.pending != null or view.battle.orders.size() > 0))
	await picture("fight_power")
	for k in range(3):
		if view.battle.pending:
			await press(KEY_1)
	for k in range(60):
		if view.battle.state() != Battle.ONGOING:
			break
		await press(KEY_ENTER)
		if k == 1:
			await picture("fight_groups2")
	print("      the large fight: ", view.battle.state(), " after ", view.battle.enc.round_no, " rounds")
	await picture("spoils")
	await press(KEY_ENTER)
	for h: Hero in game.party.members:
		if not h.alive():
			h.revive()
	game._save()

	game._life.remove(game._life.beings.filter(func(b: Life.Being) -> bool: return b.stalker))      # nobody to follow the party
	game._quiet = 1 << 40
	var from: int = game.minutes
	var lived: float = game._life.time + game._lived + int(game._life.busy())
	var clock := Time.get_ticks_msec()
	await press(KEY_R)
	while game._busy:
		await process_frame
	check("a night passes", game.minutes == from + 60 * Camp.HOURS and view.battle == null and game._life.time == lived + 60 * Camp.HOURS)
	print("      in %d ms" % (Time.get_ticks_msec() - clock))
	print("      ", game._log)
	await picture("morning")
	for k in range(60):
		if view.battle == null:
			break
		await press(KEY_ENTER)
	for h: Hero in game.party.members:
		h.hp = 1
	game._begin_fight(foes.filter(func(b: Life.Being) -> bool: return b.species.key == "orc").map(func(b: Life.Being) -> Life.Being:
		b.level = 45
		return b), "The end!")
	for k in range(60):
		if view.battle == null:
			break
		await press(KEY_ENTER)
	await picture("fallen")
	check("the party has fallen", game._end.visible)
	await press(KEY_ENTER)
	await calm()
	check("and is back where it was saved", game.party.members.all(func(h: Hero) -> bool: return h.alive()) and not game._end.visible)


## The sheets of the heroes: from one to the next, page by page, gear off and on again.
func _sheets() -> void:
	var at: Vector2i = game.land.party
	await press(KEY_C)
	check("C opens a sheet", game._heroes.is_open())
	await picture("gear")
	var h: Hero = game.party.members[0]
	var held: Dictionary = h.equipment.weapon
	await press(KEY_ENTER)
	check("Enter takes the weapon off", h.equipment.weapon == null and h.inventory.has(held))
	h.equip(held)
	for name: String in ["skills", "spells", "body"]:
		await press(KEY_TAB)
		if name == "spells":
			await press(KEY_5)
		await picture(name)
	check("5 is the fifth hero", game._heroes.at == 4)
	await press(KEY_RIGHT)
	check("right is the next one", game._heroes.at == 5)
	var last: Hero = game.party.members[5]
	game._heroes._places(Vector2(500, 300), 5)
	await picture("places")
	var other: Array = game._heroes.scroll._rows.get_children().filter(func(c: Node) -> bool: return c is Button)
	other[4].pressed.emit()
	await create_timer(0.1).timeout
	check("the last changes places with the fifth", game._heroes.at == 4 and game.party.members[4] == last)
	await press(KEY_ESCAPE)
	check("Escape closes it, and nobody walked", not game._heroes.is_open() and game.land.party == at)


## Scrolls that explain, and a hero rolled by fate who brings a spirit beast.
func _fated() -> void:
	await forming()
	var c: CreationView = game._creation
	var f: FateView = c._fate
	for b: Array in [["race", "human", "people"], ["blood", "fox", "blood"], ["cls", "samurai", "class"]]:
		c._tell(b[0], b[1])
		await picture("about_" + b[2])
		c.scroll.close()
	var dwarf: Button = c._choices.race.dwarf
	await touch(dwarf.get_global_rect().get_center(), 0.7)
	check("a long touch explains a choice and does not take it", c.scroll.visible and c.race != "dwarf")
	await press(KEY_ESCAPE)
	dwarf.grab_focus()
	await press(KEY_I)
	check("the key I explains it as well", c.scroll.visible)
	await press(KEY_ESCAPE)
	check("and Escape closes the scroll", not c.scroll.visible and c.visible)
	for table: String in Guide.TABLES.values():
		for row: Dictionary in Rules.table(table):
			var what: String = Guide.TABLES.find_key(table)
			if Guide.parts(what, row.key).size() < 2 or Guide.short(what, row.key).length() < 8:
				check("a scroll for %s" % row.key, false)
	c._ways[true].pressed.emit()
	await create_timer(0.2).timeout
	check("fate has rolled", f.visible and f.rolls.size() == 1)
	await press(KEY_R)
	await press(KEY_R)
	await press(KEY_B)
	check("two more rolls and one back", f.rolls.size() == 3 and f.at == 1)
	await press(KEY_K)
	check("one is kept", f.kept.size() == 1)
	while f.fate().gift.is_empty() or f.fate().gift.kind != "beast":
		f.roll()
	await picture("fate")
	f._tell_gift()
	await picture("fate_gift")
	c.scroll.close()
	f.tell("cls", f.cls())
	await picture("fate_class")
	c.scroll.close()
	var before := f.order().duplicate()
	f.swap("int")
	f.swap("pie")
	check("two values change places", f.order().int == before.pie and f.order().pie == before.int)
	f.set_class(f.cls())
	c.join_party()
	check("a hero and a spirit beast join", c.party.members.size() == 1 and c.party.members[0].companions.size() > 0)
	c._dismiss(c.party.members[0])
	check("and leave together", c.party.members.is_empty())
	while f.fate().gift.is_empty() or f.fate().gift.kind != "beast":
		f.roll()
	c.join_party()
	while f.fate().gift.is_empty() or f.fate().gift.kind != "weapon":
		f.roll()
	await picture("fate_weapon")
	c.join_party()
	await picture("fate_party")
	c._set_out()
	await calm()
	check("two set out", game.party.members.size() == 2)
	var place: int = game.party.members.find_custom(func(h: Hero) -> bool: return h.companions.size() > 0)
	var b: Beast = game.party.members[place].companions[0]
	game._heroes.open(place)
	await picture("beast_master")
	game._show_beasts(game.party.members[place])
	await picture("beast")
	b.follow_instinct()
	check("a beast has learned an art", b.arts.size() == 1)
	await press(KEY_ESCAPE)
	await press(KEY_ESCAPE)
	var again := Party.from_list(JSON.parse_string(JSON.stringify(game.party.to_list())))
	check("a beast is still a beast when it was saved", again.members[place].companions[0] is Beast and again.members[place].companions[0].arts == b.arts and again.members[place].companions[0].look() == b.look())


## The game once more from the beginning, with a party rolled by fate that meets a pack.
func _fated_journey() -> void:
	game.queue_free()
	await process_frame
	await process_frame
	game = load("res://main.tscn").instantiate()
	root.add_child(game)
	await _fated()
	var foe := Life.Being.new()
	foe.species = Tables.of("fauna").species.filter(func(s: Dictionary) -> bool: return s.key == "orc")[0]
	foe.level = 1
	game._begin_fight([foe], "A test!")
	game._fight.battle.enc.monsters.groups[0][0].hp = 1
	await picture("beast_fight")
	var view: FightView = game._fight
	for k in range(40):
		if view.battle == null:
			break
		await press(KEY_ESCAPE if game._scroll.visible else KEY_ENTER)
	check("the fight is over", view.battle == null)


## A party of two, made by hand.
func _own_party() -> void:
	await forming()
	var c: CreationView = game._creation
	c._choose("race", "half_yao")
	c._choose("blood", "fox")
	while not c.eligible("samurai"):
		c.reroll()
	c._choose("cls", "samurai")
	c._name.text = "Mei"
	await picture("own")
	c.join_party()
	c._choose("race", "elf")
	c.join_party()
	await picture("two")
	check("two heroes of my own", c.party.members.size() == 2 and c.party.members[0].cls_key == "samurai" and c.party.members[0].people_name() == "Fox Half-Yao")
	c._set_out()
