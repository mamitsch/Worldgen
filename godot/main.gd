extends Node
## A world is made, and the party walks it from town to town.
##
## Keyboard: see ``HELP``, or press H in the game. By touch: tap where the party should go, or drag the finger to lead it; hold it still, or
## click the right button, for a menu.

const PACES := {"Slow": [0.32, 0.35], "Calm": [0.21, 0.5], "Brisk": [0.115, 1.0]}      # seconds between steps, and how much creatures move about for themselves
const HELP := [["Walking", [["Arrows, W A S D", "walk, two keys at once go diagonally"], ["L", "look around"], ["U", "see the land through the eyes of the party, or from above again"], ["F", "attack a creature next to you, or strike at small animals"], ["G", "gather herbs, food or wood"], ["I", "go fishing, beside water, with a rod and bait"], ["T", "inn, mission hall, shops and temple"], ["J", "workbench: forge, brew, enchant, take apart"], ["Q", "the quests of the party"], ["K", "bonds: treasures, spirit beasts and familiars, and how they help their heroes"], ["O", "what others think of the party"], ["Y", "music and sounds: how loud"], ["F5", "save the journey, at an array stone"], ["Cliffs", "walk around, or go against one twice to climb it: who slips falls. A rope helps, and so does the spell Cloud Step"], ["E", "search the ground for tracks, ore and plants that hide"], ["B", "dig for ore, or into rock"], ["P", "pick up what lies near"], ["R", "camp for the night"], [".", "wait a while, ten minutes"], ["0", "put the light out or kindle it"], ["Enter", "stairs, caves and array stones"], ["M, then T", "travel to a place on the map"],
	["Fog", "what the party has never seen is blank paper, on the land and on the map; walk there, let a quest show the way, or buy a map in a settlement"],
	["X", "menu for where you stand"], ["+  -", "closer, farther"]]],
	["Heroes", [["C or 1 to 6", "sheet of a hero; hold or right click one to change places"], ["V", "take a new level, spend points"], ["left, right", "on a sheet: next hero"], ["Tab", "on a sheet: next page"], ["I", "making a hero: about a choice"], ["Enter", "put on, take off, use, choose"]]],
	["World", [["M", "map of the world"], ["Z", "danger zones on the map"], ["N", "a new game"], ["H", "this page, and the size of the text"], ["Page up, Page down", "scroll a long page"], ["Escape", "close what is open; with nothing open, the main menu"]]],
	["In a shop or an inn", [["Tab", "next door"], ["left, right", "next hero"], ["S", "buy or sell"], ["J", "to the workshops"], ["Hold, right click", "look at a thing closely"]]],
	["In a fight", [["Left  Right", "pick a foe or a friend"], ["Tab", "pick oneself, or the foe"], ["Enter", "everybody as before"], ["F  P  S  U", "fight, parry, spell, use a thing"], ["R", "run, with Shift: all run"], ["W  H", "switch weapon, hide"], ["B  A  X", "berserk, breath, exorcise"], ["D", "dispel a barrier, a formation or a cloud of the foes"],
		["1 to 9", "pick a target or a power"], ["I", "study a group for a turn, to know them better"], ["C", "change places with another hero"], ["T", "tame a beast that is worn down to half its life"], ["O", "command something bound to the hero to help in another way, for a turn"], ["L", "lay a formation of array stones, which stops blows until it is used up"], ["Backspace", "take the last order back"]]],
	["By touch or mouse", [["Drag a page", "scroll it; a small arrow shows that there is more"], ["Tap", "walk there, attack what is hostile and small animals, look at what is not, gather a herb or food nearby, dig where ore shows, take what lies there, fish in water, enter a door or gate"], ["Drag", "lead the party"], ["Hold, or right click", "menu; the world waits meanwhile"]]],
	["In a dungeon", [["Enter", "go down where a stair or a cave is, and up again"], ["Up, down", "walk ahead or back"], ["Left, right", "turn"], ["M", "plan of the floor; tap a place on it to walk there"], ["F", "search for secret doors and traps"], ["0", "put out or kindle the light, also in a cave"],
		["L", "what is around"], ["Tap", "the middle goes ahead, the sides turn, the lower edge goes back"]]]]
const LOSE_SIGHT := 40               # columns at which the party gives up going after a creature
const LIFE_BUDGET := 3500            # microseconds per frame for the creatures
const WAKE_WITHIN := Vector2i(70, 46)      # columns: creatures this near to the party live ...
const SLEEP_BEYOND := Vector2i(130, 110)   # ... and those farther away than this wait
const JOIN_PACKS := 2                # most packs in one fight; the others keep out of it and leave the party alone
const JOIN_FOES := 12
const TOWN_REACH := 30               # steps from the nearest house within which one can go to the inn at once
const SEARCH_MINUTES := 10
const WAIT_MINUTES := 10
const WILD_FROM := 3                 # danger that is worth a warning to those who choose where to begin
const SEARCH_RADIUS := 10            # columns
const GRACE := 6                     # steps after a flight during which nobody pounces
const PAUSES := 20.0                        # seconds between two of them, because a browser or a phone may end the game without a word
const SETTINGS := "user://settings.json"
const KEYS := {KEY_UP: Vector2i(0, -1), KEY_DOWN: Vector2i(0, 1), KEY_LEFT: Vector2i(-1, 0), KEY_RIGHT: Vector2i(1, 0),
	KEY_W: Vector2i(0, -1), KEY_S: Vector2i(0, 1), KEY_A: Vector2i(-1, 0), KEY_D: Vector2i(1, 0),
	KEY_KP_8: Vector2i(0, -1), KEY_KP_2: Vector2i(0, 1), KEY_KP_4: Vector2i(-1, 0), KEY_KP_6: Vector2i(1, 0),
	KEY_KP_7: Vector2i(-1, -1), KEY_KP_9: Vector2i(1, -1), KEY_KP_1: Vector2i(-1, 1), KEY_KP_3: Vector2i(1, 1)}
const TEXT := InkTheme.TEXT

var world: World
var land := LandView.new()
var map := WorldView.new()
var minutes := 8 * 60
var _heading := Vector2i(0, 1)        # which way the party faces
var party: Party
var _held := {}                      # physical key -> true
var _taps: Array[Vector2i] = []      # keys that went down: each is a step, however short it was
var _finger: Variant = null          # where the finger leads the party
var _down := false                   # a finger is on the ground, and may still be a tap or a long touch
var _goal: Variant = null            # the column the party walks to after a tap
var _work := Callable()              # what the party does where it goes after a tap, once within ...
var _work_reach := 0                 # ... so many columns
var _deed_sign := "gather"            # what the work is, a sign of ``HintView``
var _crossings: Crossings = null
var _seeking: Variant = null         # the goal for which the party looks for a way around a cliff
var _walled := false                 # whether a cliff stood in the last way that was looked for
var _brink: Variant = null           # the column beyond the cliff that stopped the last step
var _bumped := []                    # [where the party stood, the column beyond, when]: who goes that way again wants to climb
var _via: Array[Vector3i] = []       # the way over a bridge or a ford to ...
var _led := false                    # whether the last way that was looked for ends at its goal
var _via_to: Variant = null           # ... this goal; also where none was found, so that nobody looks for it twice
var _route: Array[Vector2i] = []     # the way around what bars it, and where it leads
var _route_to := Vector2i.ZERO
var _entering := false               # the work is to walk into a house
var _prey: Life.Being = null         # the creature the party goes for after a tap
var _hint := HintView.new()
var _pace := "Calm"
var _scroll := ScrollView.new()
var _wait := 0.0
var _region := ""                   # the name of where the party is
var _house: Layout.Structure = null  # the one it stands in
var _busy := true
var _log: Array[String] = []
var _ranked := false                 # the party was put into the new order of three ranks
var _start := Vector2i.ZERO          # the tile the journey began in
var _quests: QuestBook
var _quest_land := Vector2i(-1, -1)   # the tile whose quests were told of
var _quest_button: Button
var _rest := 0                       # frames until the quest book may work ahead again
var _hunted: QuestBook.Quest = null  # whose monster the party fights
var _tale: Story = null              # the story this journey tells, see ``Story``
var _tale_fight := ""                # which of its fights is on: "cellar", "hunt", "master"
var _fauna: Fauna
var _small: SmallLife                 # mice, butterflies and the like
var _life: Life                      # of the surface or of the caves, wherever the party is
var _outside: Life
var _caves: CaveLife
var _mouth: Variant = null           # Vector2i of the mouth of a cave the party stands at, on either side
var _lived := 0                      # minutes that passed without the creatures
var _tier := 0                       # danger of the land the party is in

var _place := Label.new()
var _words := Label.new()
var _curtain := ColorRect.new()
var _curtain_text := Label.new()
var _front := MenuView.new()          # the main menu
var _slot := ""                       # the journey that is open, see ``Journeys``; nothing is kept while there is none
var _leaving := false                 # back to the main menu instead of beginning
var _buttons := HFlowContainer.new()
var _extra: Array[Button] = []       # these are behind "More" on a small screen
var _more: Button
var _places: Button                   # only in the test world
var _frame := MarginContainer.new()
var _low := BoxContainer.new()       # the words and the buttons
var _pages := Pages.new()
var _begin_row := HFlowContainer.new()      # what can be done while the place to begin is chosen
var _begin_here: Button
var _end := BoxContainer.new()      # what is left to do once the party has fallen
var _heroes := PartyView.new()
var _bonds: BondView
var _companions_at := 8 * 60           # minute up to which the companions have rested
var _fight := FightView.new()
var _fights := 0                     # so far: no two are the same
var _grace := 0
var _fed := 0.0                      # hours of sleep the party has eaten for, but not slept
var _fence := 0                      # what the formation around a camp by the road stops
var _quiet := 0                      # no camp is disturbed before this minute
var _creation := CreationView.new()
var _towns: Towns
var _service := ServiceView.new()
var _craft := CraftView.new()
var _fish := FishView.new()
var _fishing: Array = []              # where the line goes: [column, patch], see ``Fishing.patch``
var _fished := {}                    # patch of water -> [fish taken there of late, minute of the last]
var _works := 0                       # pieces of work begun so far: no two go the same
var _mined := {}                     # ids of the seams that are dug out
var _seams := {}                     # known signs of ore: id of the seam -> the column to dig at
var _piles := Piles.new()
var _book: DungeonBook               # the dungeons, and what the party did in them
var _delve: Delve = null             # the one it is in
var _below: Records.Site = null      # ... and the place it lies under
var _trod := Vector2i.ZERO           # where it stood there last
var _crawl := CrawlView.new()
var _eye := EyeView.new()             # the land through the eyes of the party, a trial: U or "View"
var _deeds := HFlowContainer.new()   # what can be done in a dungeon, in place of the buttons of the land
var _stair_site: Records.Site = null # the place whose stair the party stands on
var _descend: Button
var _stones: Waystones
var _atlas: Atlas                     # what the party knows of the world: all else is blank paper
var _looked := []                     # from where, how far and at what depth the party saw last
var _paused := 0.0
var _guards: Guards
var _keeps: Keeps
var _siege: Records.Site = null          # the stronghold on whose walls the party fights right now
var _repute: Reputation
var _sects: Sects                    # the homes and lands of the sects of this world
var _names := RenownView.new(_scroll)
var _stone: Waystones.Stone = null    # the array stone the party stands at
var _plan: Journey = null             # the way to the place picked on the map
var _journey: Journey = null          # the one the party is on, also while it halts
var _set_out: Button
var _stop := false                    # the journey is to end where the party is
var _sounds := Soundscape.new(self)


func _ready() -> void:
	Tables.warm()
	land.slant = "above" not in OS.get_cmdline_user_args()  # the land is seen from the south-east; from above only for comparing: godot --path godot -- above
	var kept: Variant = JSON.parse_string(FileAccess.get_file_as_string(SETTINGS)) if FileAccess.file_exists(SETTINGS) else null
	_pace = kept.pace if kept is Dictionary and kept.get("pace") in PACES else "Calm"
	LandView.step_time = PACES[_pace][0]
	_pages.text_size = kept.text if kept is Dictionary and kept.get("text") in Pages.SIZES else "Normal"
	Studio.off = Studio.fixed() and kept is Dictionary and kept.get("fixed", false)
	Sounds.recall(kept.get("sound") if kept is Dictionary else null)
	Studio.me().warm()
	Sounds.me()
	add_child(land)
	var hud := CanvasLayer.new()
	hud.layer = 5
	add_child(hud)
	_eye.land = land
	_eye.scroll = _scroll
	_eye.theme = InkTheme.make()
	_eye.asked.connect(_menu)
	_eye.tapped.connect(func(to: Vector2i) -> void:
		if _busy:
			return
		_still()
		if _deed(to) == "walk" and _reaps(to):               # from above a far herb is a place to walk to; here the party looks right at it
			_go_gather(to)
		else:
			_tap(to))
	_eye.useful = func(to: Vector2i) -> bool: return _reaps(to) or _deed(to) not in ["walk", "no", "inspect", "look"]
	_eye.on = kept is Dictionary and kept.get("eye", false)
	hud.add_child(_eye)                                      # under everything else: the map, the pages and the fights cover it
	map.visible = false
	map.theme = InkTheme.make()
	map.picked.connect(_picked)
	hud.add_child(map)
	add_child(_pages)                                        # the last to come has the keys first; it watches what is built from here on
	_build_hud(hud)
	_pages.folded.connect(_fold)
	_fold()
	Sheet.need(Studio.pixels(map, LandView.TREE * land.zoom))      # while the world is made
	var top := CanvasLayer.new()
	top.layer = 50
	add_child(top)
	var sheet := ColorRect.new()
	sheet.set_anchors_preset(Control.PRESET_FULL_RECT)
	sheet.mouse_filter = Control.MOUSE_FILTER_IGNORE
	var paper := ShaderMaterial.new()
	paper.shader = preload("res://view/paper.gdshader")
	paper.set_shader_parameter("paper", Pictures.PAPER)
	sheet.material = paper
	top.add_child(sheet)
	RenderingServer.set_default_clear_color(Color.WHITE)
	Journeys.adopt()
	_front.open()


func _build_hud(hud: CanvasLayer) -> void:
	_crawl.scroll = _scroll
	_crawl.walked.connect(_below_notes)
	_crawl.asked.connect(_below_menu)
	hud.add_child(_crawl)
	hud.add_child(_hint)
	_frame.set_anchors_preset(Control.PRESET_FULL_RECT)
	_frame.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_frame.theme = InkTheme.make()
	hud.add_child(_frame)
	_low.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_low.size_flags_vertical = Control.SIZE_SHRINK_END
	_place.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
	_words.size_flags_vertical = Control.SIZE_SHRINK_END
	_words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	for l: Label in [_place, _words]:
		l.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	for l: Label in [_place, _words]:                       # readable on any ground: letters with a rim of paper
		l.mouse_filter = Control.MOUSE_FILTER_IGNORE
		l.add_theme_color_override("font_outline_color", Color.WHITE)
		l.add_theme_constant_override("outline_size", 9)
	_frame.add_child(_place)
	_frame.add_child(_low)
	_low.add_child(_words)
	_low.add_child(_buttons)
	_low.add_child(_deeds)
	_deeds.alignment = FlowContainer.ALIGNMENT_END
	_deeds.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_deeds.size_flags_vertical = Control.SIZE_SHRINK_END
	_deeds.visible = false
	_low.add_child(_begin_row)
	_begin_row.alignment = FlowContainer.ALIGNMENT_END
	_begin_row.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_begin_row.size_flags_vertical = Control.SIZE_SHRINK_END
	_begin_row.visible = false
	_begin_here = InkTheme.button("", func() -> void: _chosen.emit())
	_begin_row.add_child(_begin_here)
	for b: Array in [["About this place", _tell_start], ["Another place", _next_start.bind(1)], ["-", _zoom.bind(-1)], ["+", _zoom.bind(1)], ["Main menu", _go_menu]]:
		_begin_row.add_child(InkTheme.button(b[0], b[1]))
	_buttons.alignment = FlowContainer.ALIGNMENT_END
	_buttons.mouse_filter = Control.MOUSE_FILTER_IGNORE
	_buttons.size_flags_vertical = Control.SIZE_SHRINK_END
	for b: Array in [["Look", _look], ["View", _toggle_eye], ["Map", _toggle_map], ["Danger", _toggle_danger], ["Heroes", func() -> void: _open_sheet(_heroes.at)], ["Quests", _show_quests], ["Town", _visit], ["Craft", _open_bench], ["Camp", _camp], ["-", _zoom.bind(-1)], ["+", _zoom.bind(1)], ["Menu", _go_menu], ["Help", _help]]:
		var button := Button.new()
		button.text = b[0]
		button.custom_minimum_size = Vector2(54, 50)
		button.focus_mode = Control.FOCUS_NONE
		button.pressed.connect(b[1])
		_buttons.add_child(button)
		if b[0] in ["Craft", "Danger", "Menu", "Help"]:
			_extra.append(button)
		elif b[0] == "Quests":
			_quest_button = button
	_more = InkTheme.button("More", func() -> void:
		_scroll.menu(null, "More", [["Quests", _show_quests], ["Workbench", _open_bench], ["Reputation", _show_reputation], ["Bonds", _show_beasts], ["Danger zones on the map", _toggle_danger], ["Music and sounds", _sounds.page], ["Size of the text", _choose_size], ["Help", _help], ["Main menu", _go_menu]]))
	_buttons.add_child(_more)
	_places = InkTheme.button("Places", _show_sights)
	_places.visible = false
	_buttons.add_child(_places)
	_descend = InkTheme.button("Go down", func() -> void:
		if _stair_site:
			_ask_stair(_stair_site)
		elif _mouth != null:
			_use_mouth(_mouth)
		else:
			_open_stone(_stone))
	_set_out = InkTheme.button("Travel there", func() -> void:
		if _busy:
			_stop = true
		else:
			_ask_journey())
	_set_out.visible = false
	_buttons.add_child(_set_out)
	_descend.visible = false
	_buttons.add_child(_descend)
	_buttons.move_child(_descend, 0)

	_heroes.scroll = _scroll
	_heroes.visible = false
	_heroes.opened.connect(_still)
	_heroes.changed.connect(_heroes_changed)
	_heroes.spent.connect(func(lines: Array) -> void:
		_pass(1)
		for line: String in lines:
			_say(line)
		if _delve:
			_delve.look()
			_below_shown()
		_heroes_changed())
	_heroes.told.connect(_say)
	_heroes.hint = _way_up
	_heroes.left.connect(func(items: Array) -> void:
		_lay_down(items)
		_save())
	hud.add_child(_heroes)
	hud.add_child(_crawl.whole_plan())
	_service.scroll = _scroll
	_service.now = func() -> int: return minutes
	_service.opened.connect(func() -> void:
		_still()
		_heroes.visible = false)
	_service.visibility_changed.connect(func() -> void:
		if not _service.visible and not _busy:
			_heroes.visible = true
			_heroes.refresh())
	_service.told.connect(_say)
	_names.lands.connect(_show_lands)
	_names.way = func(s: Records.Site) -> String: return _quests.way(_tile_at(), Vector2i(s.x, s.y))
	_service.names = _names
	_service.changed.connect(func() -> void:                 # what was paid moves the reputation before the journey is saved
		if _quests.news:
			_read_news())
	_service.changed.connect(_heroes_changed)
	_service.night.connect(_night_at_inn)
	_service.defend.connect(_defend)
	_service.served.connect(func() -> void:                  # in a stronghold that is a promise
		_keeps.used(_service.town.site)
		_on_time())
	_service.sheet.connect(_open_sheet)
	_service.left_over.connect(_lay_down)
	_heroes.companion.connect(_show_beasts)
	_bonds = BondView.new(_scroll)
	_bonds.told.connect(_say)
	_bonds.changed.connect(func() -> void:
		_heroes.refresh()
		_heroes_changed())
	hud.add_child(_service)
	_craft.scroll = _scroll
	_craft.opened.connect(func() -> void:
		_still()
		_heroes.visible = false)
	_craft.visibility_changed.connect(func() -> void:
		if not _craft.visible and not _busy:
			_heroes.visible = true
			_heroes.refresh())
	_craft.work.connect(_make_piece)
	_craft.now = func() -> int: return minutes
	_craft.raise.connect(func(t: Crafts.Target, by: Hero) -> void: _at_bench(Treasure.leave(party, t, _craft.place.id, _craft.place.name, minutes, by)))
	_craft.fetched.connect(func(row: Dictionary) -> void: _at_bench(Treasure.fetch(party, row, minutes).text))
	_service.bench.connect(_open_bench)
	hud.add_child(_craft)
	_fish.scroll = _scroll
	_fish.opened.connect(_still)
	_fish.cast.connect(_cast_line)
	_fish.landed.connect(_land_fish)
	_fish.lost.connect(_lose_fish)
	_fish.cleaned.connect(_clean_fish)
	hud.add_child(_fish)
	_fight.scroll = _scroll
	_fight.decided.connect(_settle)
	_fight.left.connect(_leave_fight)
	hud.add_child(_fight)

	_curtain.set_anchors_preset(Control.PRESET_FULL_RECT)
	_curtain.color = Color.WHITE
	_curtain_text.set_anchors_preset(Control.PRESET_FULL_RECT)
	_curtain_text.horizontal_alignment = HORIZONTAL_ALIGNMENT_CENTER
	_curtain_text.vertical_alignment = VERTICAL_ALIGNMENT_CENTER
	_curtain_text.add_theme_font_size_override("font_size", 28)
	_curtain_text.autowrap_mode = TextServer.AUTOWRAP_WORD_SMART
	_curtain_text.add_theme_color_override("font_color", TEXT)
	_curtain.add_child(_curtain_text)
	_end.theme = InkTheme.choices()
	_end.visible = false
	_end.set_anchors_and_offsets_preset(Control.PRESET_CENTER)
	_end.offset_top = 90
	_end.grow_horizontal = Control.GROW_DIRECTION_BOTH
	_end.add_theme_constant_override("separation", 12)
	for b: Array in [["Back to the last array stone", _again], ["Main menu", _go_menu]]:
		_end.add_child(InkTheme.button(b[0], b[1], true))
	_curtain.add_child(_end)
	hud.add_child(_curtain)
	_creation.build(_scroll)
	_creation.letters = _choose_size
	_creation.menu = _go_menu
	hud.add_child(_creation)

	_scroll.visibility_changed.connect(_still)

	_front.build(_scroll)
	_front.settings = func(again: Callable) -> Array: return _sounds.rows() + _settings(again)
	_front.opened.connect(_open_journey)
	_front.closed.connect(_resume)
	_front.begun.connect(func(seed_value: int, side: int) -> void: _begin(seed_value, side, {"choose": true}))
	_front.told_story.connect(func() -> void: _begin(Story.SEED, Story.SIDE, {"tale": true}))
	_front.tried.connect(func(level: int, safe: bool) -> void: _begin(TestWorld.SEED, TestWorld.SIDE, {"trial": {"level": level, "safe": safe}}))
	_front.removed.connect(func(id: String) -> void:
		if id == _slot:
			_slot = "")
	hud.add_child(_front)
	hud.add_child(_scroll)


## The screen has another size, or the text has.
func _fold() -> void:
	var small := Pages.slim or Pages.low
	var room := _frame.get_viewport_rect().size
	for side: String in ["left", "right", "top", "bottom"]:
		_frame.add_theme_constant_override("margin_" + side, 8 if small else 22)
	var few := room.x < 1400
	_quest_button.visible = not small
	for b in _extra:
		b.visible = not few
	_more.visible = few
	for b: Button in _buttons.get_children():
		b.custom_minimum_size = Vector2(44, 44) if small else Vector2(54, 50)
	_buttons.add_theme_constant_override("h_separation", 6 if few else 10)
	_buttons.add_theme_constant_override("v_separation", 6)
	_low.vertical = room.x < 1000                            # the words above the buttons, or beside them
	_low.add_theme_constant_override("separation", 6 if _low.vertical else 20)
	var wide := -6.0
	for b: Button in _buttons.get_children():
		wide += b.get_combined_minimum_size().x + (6 if few else 10) if b.visible else 0.0
	_buttons.custom_minimum_size.x = minf(wide + 8, room.x - (16 if small else 44))
	_deeds.add_theme_constant_override("h_separation", 6)
	_deeds.add_theme_constant_override("v_separation", 6)
	_deeds.custom_minimum_size.x = room.x - (16 if Pages.slim or Pages.low else 44) if _low.vertical else room.x * 0.62
	_begin_row.add_theme_constant_override("h_separation", 6)
	_begin_row.add_theme_constant_override("v_separation", 6)
	_begin_row.custom_minimum_size.x = _deeds.custom_minimum_size.x
	_words.size_flags_horizontal = Control.SIZE_EXPAND_FILL
	_end.vertical = Pages.slim
	for view: Control in [_heroes, _service, _craft, _fish, _fight, _creation, _front]:
		view.fold.call_deferred()
	_set_place.call_deferred()
	if _scroll.visible:
		_scroll.close()


## Where the party is stands beside the strip of heroes, or below it.
func _set_place() -> void:
	var strip := _heroes.strip_size()
	var room := _frame.get_viewport_rect().size
	var beside := room.x - strip.x > 300
	_place.add_theme_font_size_override("font_size", 15 if Pages.slim or Pages.low else 18)
	_place.size_flags_horizontal = Control.SIZE_FILL if not beside else Control.SIZE_SHRINK_BEGIN
	_place.custom_minimum_size.x = room.x - strip.x - 40 if beside else 0.0
	_frame.add_theme_constant_override("margin_top", int(strip.y) + 4 if not beside else 8 if Pages.slim or Pages.low else 22)
	_crawl.fold(strip.y + 8)
	_eye.fold(strip.y + 8)


## How large all text is. The page comes again in the new size.
func _choose_size() -> void:
	_still()
	_scroll.tell("Size of the text", ["Everything grows with it: letters, buttons and the land."] + Pages.SIZES.keys().map(func(k: String) -> Button: return _size_button(k, _choose_size)), 330)


func _size_button(which: String, then: Callable) -> Button:
	var b := InkTheme.button(which, func() -> void:
		_pages.set_size(which)
		_keep_settings()
		then.call_deferred(), true)
	b.toggle_mode = true
	b.set_pressed_no_signal(which == _pages.text_size)
	return b


# --------------------------------------------------------- worlds ----
## To the main menu. The party stays where it is, and its place is kept; from the choice of a party or a place to begin there is nothing to keep.
func _go_menu(page: String = "") -> void:
	if map.choosing or _creation.visible:
		_leaving = true
		_scroll.close()
		if map.choosing:
			_chosen.emit()
		else:
			_creation.leave()
		return
	if _end.visible:                                         # what has fallen is not gone on with, only what its stone remembers
		_end.visible = false
		_slot = ""
	elif _busy or _fight.battle or _slot == "":
		return
	else:
		_still()
		_save()
	_busy = true
	_front.running = _slot
	_front.open(page)


## Back from the main menu to the journey that is still open.
func _resume() -> void:
	_front.visible = false
	_curtain.visible = false
	_busy = false


func _open_journey(id: String) -> void:
	var saved := Journeys.read(id)
	if saved.is_empty():
		return _scroll.tell("This journey cannot be opened", ["Its file is damaged. The other journeys are not touched by that."])
	_front.visible = false
	_make(saved.seed, saved.side, saved, id)


## One more journey. Those that are kept stay as they are.
func _begin(seed_value: int, side: int, how: Dictionary) -> void:
	_front.visible = false
	_make(seed_value, side, how, Journeys.fresh())


## ``into``: the journey that is to be kept from now on, if it is another one.
func _make(seed_value: int, side: int, saved: Dictionary, into: String = "") -> void:
	if into == "":
		into = _slot if _slot else Journeys.fresh()
	_slot = ""                                               # until all is there, nothing is written
	_leaving = false
	_busy = true
	_held.clear()
	_curtain.visible = true
	_curtain.modulate.a = 1.0
	map.visible = false
	_heroes.close()
	_service.close()
	_craft.close()
	_fish.break_off()
	_heroes.visible = false
	_fight.close()
	_surface()
	var edition := int(saved.get("edition", World.EDITION if not saved.has("x") else 1))
	var made := TestWorld.make(edition, saved.trial.safe) if saved.has("trial") else World.new(seed_value, side, edition)
	for stage: Array in made.stages():                       # a frame between the stages, so that the words change
		_curtain_text.text = stage[0] + " ..."
		await get_tree().process_frame
		await get_tree().process_frame
		stage[1].call(made)
	world = made
	_crossings = Crossings.new(world)
	_sects = Sects.new(world) if Ranks.on else null
	_atlas = Atlas.new(world)
	_looked = []
	map.atlas = null
	_quests = null
	_quest_land = Vector2i(-1, -1)
	map.show_world(world)
	_towns = Towns.new(world)
	_towns.load_from(saved.get("towns", {}))
	_life = null
	_start = Vector2i(int(saved.get("start_x", -1)), int(saved.get("start_y", -1)))
	_tale = Story.from_dict(saved.story) if saved.has("story") else null
	_tale_fight = ""
	if saved.has("tale"):
		_tale = Story.new()
		if _tale.settle(world):
			var home := _tale.site(world, _tale.village)
			_start = Vector2i(home.x, home.y)
		else:
			_tale = null
	if _start.x < 0 or _start.x >= world.w or _start.y < 0 or _start.y >= world.h:
		_start = world.start_tile()
	if saved.has("party"):
		party = Party.from_list(saved.party)
		for key: String in saved.get("made", {}):
			party.made[key] = saved.made[key]
		_works = int(saved.get("works", 0))
		party.raising = Rules.whole(saved.get("raising", []))
		party.pouch.assign(saved.get("pouch", []).map(Hero.from_dict))
		party.waiting.assign(saved.get("waiting", []).map(Hero.from_dict))
	elif saved.has("x"):                                    # a journey from before there were heroes
		party = Party.ready_made(seed_value)
	elif saved.has("tale") and _tale:
		party = Story.party()
	elif world.trial:
		party = TestWorld.party(int(saved.trial.level))
	else:
		var formed := await _creation.form()
		if formed:
			party = formed
			if saved.has("choose") and world.starts:
				await _choose_start()
		if _leaving:
			_front.running = ""
			return _front.open()
		Ranks.arrange(party)
	if not saved.has("fed"):                                # it sets out, or comes from before anybody had to eat
		Camp.outfit(party)
	if saved.has("party") and not saved.has("knowing"):
		party.members.map(Knowing.catch_up)
	if saved.has("party") and not saved.has("places"):                   # from before there were three ranks of two
		Ranks.arrange(party)
		_ranked = true
	if saved.has("light"):
		party.lit = saved.light[0]
		party.lamp = saved.light[1]
		party.fuel = int(saved.light[2])
		party.fencing = saved.light.size() > 3 and saved.light[3]
	else:                                                   # torches came with the dungeons
		Light.outfit(party)
	_fed = saved.get("fed", 0.0)
	_quiet = int(saved.get("quiet", 0))
	_fights = int(saved.get("fights", 0))
	_grace = 0
	_heroes.show_party(party)
	_set_place.call_deferred()
	land.figure = party.leader().look()
	var at := Vector2i(int(saved.get("x", -1)), int(saved.get("y", -1)))
	minutes = int(saved.get("minutes", 8 * 60))
	_companions_at = minutes
	_log.clear()
	_region = ""
	_house = null
	if at.x < 0:
		at = Vector2i(-1, -1)
		land.enter(world, Vector2i.ZERO)
		at = _first_stone()
	land.gone = [{}, {}]
	land.found = [{}, {}]
	for p: Array in saved.get("noticed", []):
		land.found[1 if p.size() > 2 else 0].get_or_add(Vector2i(int(p[0]), int(p[1])) / Ground.S, {})[Vector2i(int(p[0]), int(p[1])) % Ground.S] = true
	land.dug = {}
	for p: Array in saved.get("dug", []):
		land.dug.get_or_add(Vector2i(int(p[0]), int(p[1])) / Ground.S, {})[Vector2i(int(p[0]), int(p[1])) % Ground.S] = true
	for p: Array in saved.get("gathered", []):
		land.gone[1 if p.size() > 2 else 0].get_or_add(Vector2i(int(p[0]), int(p[1])) / Ground.S, []).append(Vector2i(int(p[0]), int(p[1])) % Ground.S)
	_mined.clear()
	for id: String in saved.get("mined", []):
		_mined[id] = true
	_seams.clear()
	_fished = Rules.whole(saved.get("fished", {}))
	_piles.load_from(saved.get("piles", []))
	land.enter(world, at, int(saved.get("depth", 0)))
	_show_finds()
	var way: Array = saved.get("heading", [0, 1])
	_heading = Vector2i(int(way[0]), int(way[1]))
	_eye.look(_heading)
	if saved.has("zoom") and int(saved.zoom) in LandView.ZOOMS:
		land.zoom = int(saved.zoom)
	_bring_to_life()
	_small.load_from(saved.get("small", []))
	_book = DungeonBook.new(world, land.ground_of, _start)
	_book.load_from(saved.get("dungeons", {}))
	_quests = QuestBook.new(world, _fauna, _book)
	_stones = Waystones.new(world, _book.dungeons)
	_stones.load_from(saved.get("stones", {}))
	_stone = null
	_journey = null
	_clear_plan()
	_guards = Guards.new(world)
	_guards.now = func() -> int: return minutes
	_guards.load_from(saved.get("guards", {}))
	_siege = null
	_keeps = Keeps.new(world, _quests)
	_keeps.now = _guards.now
	_guards.keeps = _keeps
	_quests.keeps = _keeps
	_repute = Renown.new(world, _guards, party) if Ranks.on else Reputation.new(world, _guards, party)
	_repute.now = _guards.now
	_repute.load_from(saved.get("reputation", {}))
	_quests.reputation = _repute
	_towns.reputation = _repute
	_stones.discount = _repute.toll
	_quests.load_from(saved.get("quests", {}))
	_keeps.load_from(saved.get("keeps", {}))
	_quests.minutes = minutes
	_service.quests = _quests
	_service.charts = Charts.new(_atlas, _book, _stones, _quests)
	_service.reputation = _repute
	_quests.atlas = _atlas
	map.atlas = _atlas
	land.atlas = _atlas
	if saved.has("atlas"):
		_atlas.load_from(saved.atlas)
	else:
		_remember_ways()
		if world.trial:
			_chart_trial()
			if _repute is Renown:                           # nobody there turns a party away for its birth
				for s: Records.Site in world.trial.places.filter(func(o: Records.Site) -> bool: return o.lives()):
					_repute.grant("site:%d" % s.id, TestWorld.NAME)
				_repute.grant("quarter:%d" % world.trial.home.id, TestWorld.NAME)
	_places.visible = world.trial != null
	_hunted = null
	for uid: String in saved.get("lost", {}):
		_life.lost[int(uid)] = float(saved.lost[uid])
	_outside.recall(saved.get("marks", {}), party.members)
	_caves.recall(saved.get("cave_marks", {}), party.members)
	if _ranked:
		_say("The party fights in three ranks of two now: %s stand in front. Hold or right-click a hero to change places." % Words.listing(party.members.slice(0, 2).map(func(h: Hero) -> String: return h.name)))
		_ranked = false
	_curtain_text.text = "The brush touches the paper ..."
	land.hurry = true
	while not land.ready_here():
		await get_tree().process_frame
	land.hurry = false
	_arrive()
	_say("The party stands in %s. Walk with the arrow keys, or tap where to go. H or Help shows all keys." % _in_words(_name_here()))
	_busy = false
	_heroes.visible = true
	var under := int(saved.get("below", -1))
	if under >= 0 and under < world.sites.size() and Dungeons.has(world.sites[under]):
		_under(world.sites[under])
	_slot = into
	if saved.has("party"):
		_save()
	else:                                                   # it sets out: even an early defeat has something to go back to
		_save_at_stone()
	if saved.has("tale") and _tale:
		_scroll.tell(Story.TITLE, ["%s, %s and %s grew up in %s, and %s the cat grew up with them. This spring the three are old enough to do what every child here dreams of: to ask the %s to take them in, and to become cultivators." % [
			party.members[0].name, party.members[1].name, party.members[2].name, _tale.site(world, _tale.village).name, Story.CAT, Story.SECT],
			"A story gives its heroes luck: when all three are down in the open, %s leads them away, and the journey goes on." % Story.CAT, _tale.aim(world), "Q shows what to do next."], 560)
	if world.trial and not saved.has("party"):
		_scroll.tell(TestWorld.TITLE, ["All dungeons, a town of every people and all kinds of land lie close together here. Places, or F9, lists them and takes the party there at once.",
			"Every hero has %d gold and good gear. %s" % [TestWorld.GOLD, "A beaten party gets up again where it fell, or at the stair of the dungeon." if world.trial.safe else "The party can fall here, as anywhere."]], 520, [["Show the places", _show_sights]])
	var tween := create_tween()
	tween.tween_property(_curtain, "modulate:a", 0.0, 0.8)
	tween.tween_callback(func() -> void: _curtain.visible = _busy)


## The map with a star on every place where a journey may begin. The best one is suggested; the player takes it or another one.
func _choose_start() -> void:
	var hearsay := Atlas.new(world)                         # what everybody knows: the lie of the land, and the peaceful places
	hearsay.tiles.fill(Atlas.SKETCH)
	for s: Vector2i in world.starts:
		for t in hearsay.around(Vector2(s) + Vector2(0.5, 0.5), 1.5):
			hearsay.raise(t, Atlas.CHART)
	map.atlas = hearsay
	map.choosing = true
	map.visible = true
	land.visible = false
	_curtain.visible = false
	_place.text = "World %d" % world.seed_value
	_log.clear()
	_buttons.visible = false
	_begin_row.visible = true
	_say("Where does the journey begin? Every starred town lies in a peaceful zone. This one is suggested: begin here, or tap another star. With keys: the arrows and Enter.")
	_point_out(world.starts[0])
	await _chosen
	_begin_row.visible = false
	_buttons.visible = true
	map.choosing = false
	map.visible = false
	land.visible = true
	_curtain.visible = true


signal _chosen


func _picked(tile: Vector2i) -> void:
	if not map.choosing:
		if _busy:                                            # on the road
			return
		_say(_describe_tile(tile))
		_plan_to(tile)
		return
	var near: Array = world.starts.filter(func(s: Vector2i) -> bool: return maxi(absi(s.x - tile.x), absi(s.y - tile.y)) <= 1)
	if near.is_empty():
		_say(_describe_tile(tile))
		return
	var best: Vector2i = Records.smallest(near, func(s: Vector2i) -> float: return s.distance_squared_to(tile))
	_point_out(best)
	_tell_start()


func _point_out(start: Vector2i) -> void:
	_start = start
	map.point_at(start)
	var site := world.layout.site_in(start.y * world.w + start.x)
	_begin_here.text = "Begin in %s" % site.name if site else "Begin here"
	_say(_describe_tile(start))


func _next_start(by: int) -> void:
	_point_out(world.starts[posmod(world.starts.find(_start) + by, world.starts.size())])


## What one can know of a place before the journey begins there. A rumour hints at what lives near it, see ``Rumour``.
func _tell_start() -> void:
	var i := _start.y * world.w + _start.x
	var site := world.layout.site_in(i)
	if site == null:
		_chosen.emit()
		return
	var town := _towns.at(site, Party.new(), 480)
	var parts := [_story(site)]
	var land_ := "%s, %d degrees, %d m high" % [_biome(i), roundi(world.f.temperature[i]), world.f.elevation[i]]
	for r in world.rivers:
		if i in r.path:
			land_ += ", on the " + r.name
			break
	parts.append(["Land", Words.upper(land_) + "."])
	var offers := ["an inn"]
	for s: Shop in town.shops:
		var called := Words.a(Rules.entry("shop_kinds", s.kind).name.to_lower())
		if called not in offers:                            # a city may have two of a kind
			offers.append(called)
	offers += ["a temple"] if town.temple else []
	parts.append(["Sky", world.heavens.about()])
	parts.append(["In the place", Words.upper(Words.listing(offers)) + "."])
	if town.masters:
		parts.append(["Masters", Words.upper(Words.listing(town.masters.map(func(k: String) -> String: return Rules.entry("skills", k).name))) + "."])
	var people := Towns.people_of(site.race)
	var likes := [[], []]
	for who: String in Rules.table("people_names"):
		var much: int = Rules.table("regard").get("%s|%s" % [people, who], 10 if who == people else 0)
		if much:
			likes[int(much < 0)].append(Rules.table("people_names")[who])
	parts.append(["Its people", "Think well of %s." % Words.listing(likes[0]) + (" They have little love for %s." % Words.listing(likes[1]) if likes[1] else "")])
	parts.append(["Around it", _around(site)])
	parts.append(["Rumour", Rumour.of(world, Fauna.new(world, _start * World.TILE + Vector2i.ONE * (World.TILE / 2), Callable()), site)])
	_scroll.tell(site.name, parts, 620, [["Begin here", _chosen.emit]])


## The nearest dangerous land, the nearest dungeon and the nearest city.
func _around(site: Records.Site) -> String:
	var here := Vector2i(site.x, site.y)
	var off := func(to: Vector2i) -> Vector2i: return Vector2i(roundi(Grid.wrap_delta(to.x - here.x, world.w, world.wrap)), to.y - here.y)
	var near := func(to: Array) -> Vector2i: return Records.smallest(to, func(t: Vector2i) -> int: return off.call(t).length_squared())
	var way := func(to: Vector2i) -> String:
		var d: Vector2i = off.call(to)
		return "%s to the %s" % [Words.count(maxi(absi(d.x), absi(d.y)), "tile"), QuestBook.COMPASS[posmod(roundi(atan2(d.y, d.x) / (PI / 4)), 8)]]
	var out := []
	var wild := []
	for y in range(maxi(0, here.y - 12), mini(world.h, here.y + 13)):
		for x in range(here.x - 12, here.x + 13):
			var t := Vector2i(posmod(x, world.w), y)
			if world.f.danger[t.y * world.w + t.x] >= WILD_FROM and not world.f.ocean[t.y * world.w + t.x]:
				wild.append(t)
	if wild:
		var t: Vector2i = near.call(wild)
		out.append("%s land begins %s." % [Words.upper(Danger.WORDS[world.f.danger[t.y * world.w + t.x] - 1]), way.call(t)])
	else:
		out.append("The land is quiet far around.")
	var tile := func(s: Records.Site) -> Vector2i: return Vector2i(s.x, s.y)
	var deep := world.sites.filter(func(s: Records.Site) -> bool: return s != site and tile.call(s) != here and Dungeons.has(s) and not s.stands())
	if deep:
		var s: Records.Site = Records.smallest(deep, func(o: Records.Site) -> int: return off.call(tile.call(o)).length_squared())
		out.append("The nearest ruin is %s, %s." % [s.name, way.call(tile.call(s))])
	var big := world.sites.filter(func(s: Records.Site) -> bool: return s.stands() and s.rank == "city" and tile.call(s) != here)
	if big:
		var s: Records.Site = Records.smallest(big, func(o: Records.Site) -> int: return off.call(tile.call(o)).length_squared())
		out.append("The nearest %scity is %s, %s." % ["other " if site.rank == "city" else "", s.name, way.call(tile.call(s))])
	return " ".join(out)


## A journey begins at the array stone of its town, see ``_feel_stones``: the party knows it from the first moment.
func _first_stone() -> Vector2i:
	var s := Waystones.new(world, DungeonBook.new(world, land.ground_of, _start).dungeons).in_tile(_start)
	return s.at if s and s.site else _street(_start)


## The creatures of this world, tamest around the place where the journey began.
func _bring_to_life() -> void:
	var from := _start * World.TILE + Vector2i.ONE * (World.TILE / 2)
	var site := world.layout.site_in(_start.y * world.w + _start.x)
	if site and site.stands():
		for st: Layout.Structure in world.layout.of(site):
			if st.role == "inn" and st.kind == Layout.BUILDING:
				from = st.box.position + st.box.size / 2
	_fauna = Fauna.new(world, from, land.ground_of)
	_outside = Life.new(world, _fauna, land.ground_of)
	_caves = CaveLife.new(world, _fauna, land.ground_of)
	_caves.lost = _outside.lost
	for l: Life in [_outside, _caves]:
		l.time = minutes
		l.leisure = PACES[_pace][1]
		l.party_there = true
	_life = _caves if land.depth else _outside
	_life.party = _on_map(land.party)
	_measure()
	_small = SmallLife.new(world)
	land.small.life = _small
	land.small.pace = (1 + PACES[_pace][1]) / 2
	_lived = 0
	_tier = 0
	land.show_life(_life)


## What the creatures make of the party: its level and its pace.
func _measure() -> void:
	for l: Life in [_outside, _caves]:
		l.party_level = party.level()
		l.party_speed = party.speed()


func _heroes_changed() -> void:
	land.figure = party.leader().look()
	_measure()
	_save()


func _open_sheet(i: int) -> void:
	if _busy or party == null:
		return
	if map.visible:
		_toggle_map()
	_heroes.open(i)


## A sheet lies over the land: nobody walks on.
func _still() -> void:
	_eye.still()
	_held.clear()
	_taps.clear()
	_finger = null
	_down = false
	_goal = null
	_via.clear()
	_via_to = null
	_work = Callable()
	_entering = false
	_prey = null


## The cells around the party live, one more a frame; those far away wait.
func _tend() -> void:
	if land.depth:
		_caves.lit = party.lit
		land.ahead = _caves.tend(land.party, land.has_ground)
		return
	var here := land.party
	var n := World.CELL / Ground.S
	var needed: Array[Vector2i] = []
	for y in range((here.y - WAKE_WITHIN.y) / World.CELL, (here.y + WAKE_WITHIN.y) / World.CELL + 1):
		for x in range(floori(float(here.x - WAKE_WITHIN.x) / World.CELL), floori(float(here.x + WAKE_WITHIN.x) / World.CELL) + 1):
			var cell := Vector2i(posmod(x, world.voxels() / World.CELL), y)
			if y < 0 or y >= world.h * World.TILE / World.CELL or _life.is_awake(cell):
				continue
			var missing := false
			for j in range(n):
				for i in range(n):
					var c := Vector2i(x, y) * n + Vector2i(i, j)
					if not land.has_ground(c):
						needed.append(c)
						missing = true
			if not missing and not _life.busy():
				_life.wake(cell)
				land.ahead = needed
				return
	land.ahead = needed
	if _life.busy():
		return
	for cell: Vector2i in _life.awake():
		var middle := cell * World.CELL + Vector2i.ONE * (World.CELL / 2)
		var gap := Vector2i(absi(posmod(middle.x - here.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2), absi(middle.y - here.y))
		if gap.x > World.CELL / 2 + SLEEP_BEYOND.x or gap.y > World.CELL / 2 + SLEEP_BEYOND.y:
			_life.sleep(cell)
			return


## A minute passes for the creatures, a little of it in every frame.
func _live(budget: int = LIFE_BUDGET) -> void:
	if not _life.busy():
		_tend()
		if _lived == 0:
			return
		_lived -= 1
		_life.party = Vector2i(posmod(land.party.x, world.voxels()), land.party.y)
		_life.night = _is_night()
		_life.begin()
	if _life.work(budget) and _grace == 0:
		for dy in range(-1, 2):
			for dx in range(-1, 2):
				var b := _being_at(land.party + Vector2i(dx, dy))
				if b and _life.attacks(b) and not (b.domain == Life.LAND and _cliff(land.party, land.party + Vector2i(dx, dy))):
					_meet(b)
					return


func _being_at(at: Vector2i) -> Life.Being:
	return _life.spots.get(Vector2i(posmod(at.x, world.voxels()), at.y))


func _called(b: Life.Being) -> String:
	return b.species.name if b.aspect == "" else "%s %s" % [b.aspect, b.species.name]


# ---------------------------------------------------------- fights ----
## Something comes at the party, or the party goes for it: with its pack, and the nearest other hostile pack close by.
func _meet(b: Life.Being, attacked: bool = false) -> void:
	_fish.break_off()
	_life.party = Vector2i(posmod(land.party.x, world.voxels()), land.party.y)
	var near := _life.near(8).filter(func(r: Array) -> bool: return r[1] != b and (r[1].group == b.group or (r[0] <= 3 and _life.attacks(r[1])))).map(
		func(r: Array) -> Life.Being: return r[1])
	if _gap(b):
		_heading = _gap(b)                                   # the party turns to who comes
		_eye.look(_heading)
	var packs := [b.group]
	for o: Life.Being in near:
		if o.group not in packs and packs.size() < JOIN_PACKS:
			packs.append(o.group)
	var foes: Array = Records.ordered(near.filter(func(o: Life.Being) -> bool: return o.group in packs), func(o: Life.Being) -> int: return packs.find(o.group)).slice(0, JOIN_FOES - 1)
	_life.forget(near.filter(func(o: Life.Being) -> bool: return o not in foes))
	_begin_fight([b] + foes, "The party attacks!" if attacked else "An encounter!")


## 0 by day, 1 by moonlight, 2 without a moon.
func _darkness() -> int:
	return int(_daylight() < 0.5) + int(_daylight() < 0.5 and _is_moonless())


func _is_moonless() -> bool:
	return (minutes - 720) / 1440 % 28 in [13, 14, 15]


## From 0.15 at night, 0.05 without a moon, to 1 by day.
func _daylight() -> float:
	var t := minutes % 1440
	if t >= 420 and t < 1140:
		return 1.0
	if t >= 300 and t < 420:
		return 0.15 + 0.85 * (t - 300) / 120.0
	if t >= 1140 and t < 1260:
		return 1.0 - 0.85 * (t - 1140) / 120.0
	return 0.05 if _is_moonless() else 0.15


func _is_night() -> bool:
	return minutes % 1440 < 5 * 60 or minutes % 1440 >= 21 * 60


## The party has come to the den of a monster it hunts, or to an animal it looks for.
func _meet_den(q: QuestBook.Quest) -> void:
	_still()
	if q.kind == "stray" and q.species == "":
		_say("%s sits there, frightened but unhurt, and comes along." % q.name)
		_quests.beaten(q)
		_read_news()
		_save()
		return
	_fights += 1
	_hunted = q
	var seed_ := Lattice.mix([world.seed_value, posmod(land.party.x, world.voxels()), land.party.y, _fights]) & 0x7FFFFFFF
	_heroes.close()
	_heroes.visible = false
	_fight.begin(Battle.of(party, _quests.encounter(q, party, seed_, _darkness())), _scenery(), "%s, %s" % [_name_here(), _clock()],
		"%s comes out of its den!" % q.name if q.kind == "hunt" else "%s is there, and something has cornered it!" % q.name)


## What the party sees where it stands, the way it faces; null below the ground.
func _scenery() -> Scenery:
	return null if land.depth or _delve else Scenery.new(world, land.party, _heading, minutes, _daylight(), func(at: Vector2i) -> Array: return land.column(at) if land.has_ground(LandView.chunk_of(at)) else [])


func _begin_fight(foes: Array, intro: String, surprised: bool = false, barrier: int = 0) -> void:
	_still()
	_save()                                                 # a game that ends in the fight goes on before it
	_fights += 1
	var seed_ := Lattice.mix([world.seed_value, posmod(land.party.x, world.voxels()), land.party.y, _fights]) & 0x7FFFFFFF
	var caved := land.depth > 0 and not _in_city()
	var b := Battle.new(party, foes, seed_, 2 if caved else 0 if land.depth else _darkness(), surprised, {"unlit": not party.lit} if caved or (land.depth == 0 and _darkness()) else {})
	if barrier:                                             # of the formation around the camp
		b.enc.raise(barrier)
	var who := b.groups().map(func(g: Dictionary) -> String: return g.name)
	for o: Variant in foes:
		if o is Life.Being and land.depth == 0:
			_atlas.note(_map_spot(), Atlas.OWN, "%s seen" % Words.plural(o.species.name), Atlas.CREATURE)
	_heroes.close()
	_heroes.visible = false
	_fight.begin(b, _scenery(), "%s, %s" % ["A cave" if caved else _name_here(), _clock()], "%s %s." % [intro, ", ".join(who)])


## The fight is over: time has passed, the dead are gone, and the living remember.
func _settle() -> void:
	var b := _fight.battle
	_life.remove(b.slain())
	var chase := []
	var rest := []
	for s: Array in b.survivors():
		s[0].hurt = clampf(s[1], 0, 1)
		(chase if s[2] else rest).append(s[0])
	var state := b.state()
	var learnt := Knowing.beaten(party, b.fallen()) if state != Battle.LOST else []
	_fight.tell(learnt)
	if _delve == null:
		for q: QuestBook.Quest in _quests.slain(_tile_at(), b.fallen()):
			if not q.done():
				_fight.tell(["%s: %d of %d." % [q.title, q.progress, q.count]])
	if _hunted:
		if state == Battle.WON or b.fallen().any(func(t: Dictionary) -> bool: return t.name == _hunted.name):
			_quests.beaten(_hunted)
		_hunted = null
	_fight.tell(_read_news())
	if b.enc.joined:
		_fight.tell(["Press K to choose how your bonds help their heroes."])
	_pass(b.enc.round_no)
	if _siege and state != Battle.LOST:
		_keeps.after_wave(_siege, party, state == Battle.WON)
	elif state == Battle.WON:                               # that thins out what gathers around a stronghold nearby
		_keeps.beaten(_tile_at(), "land" if _delve == null else "boss" if _delve.fight_pack and _delve.fight_pack.kind == "boss" else "dungeon")
	for line: String in _keeps.read_news():
		_fight.tell([line])
		_say(line)
	_fight.tell(_read_news())
	if state == Battle.FLED:
		_life.forget(rest)
		_life.follow(chase)
		if chase:
			var hunters := chase.filter(func(o: Life.Being) -> bool: return o.stalker)
			var names := {}
			for o: Life.Being in hunters if hunters else chase:
				names[_called(o)] = true
			var said := ("Hunters are on your trail: %s. They will find any camp." if hunters else "Still after you: %s.") % ", ".join(names.keys())
			_fight.tell([said])
			_say(said)
	elif state == Battle.WON:
		var ready := []
		for m: Hero in party.members:
			if m.alive():
				for up: Dictionary in m.gain_xp(b.enc.shares.get(m, 0), false):      # a beast grows by itself
					ready.append("%s reaches %s." % [m.name, Hero.gains_text(up)])
				ready += m.news
				m.news = []
				if m.can_level_up():
					ready.append("%s can reach level %d." % [m.name, m.level + 1])
		_fight.tell(ready)
		_lay_down(b.enc.loot.map(func(l: Array) -> Array: return [l[0], l[1], l[2]]))
		_say("Victory. " + " ".join(b.spoils().slice(0, 1)) + (" %s Press V or tap the hero." % " ".join(ready) if ready else ""))


func _leave_fight() -> void:
	var b := _fight.battle
	var state := b.state()
	_fight.close()
	party.prune_made(_piles.counts())                         # arrows shot and potions drunk
	if _tale and _delve == null and _siege == null and _tale_heard(state):
		_life.forget(b.survivors().map(func(s: Array) -> Life.Being: return s[0]))
		state = Battle.FLED
	if state == Battle.LOST:
		return _fall()
	if _delve:
		_heroes.visible = true
		_heroes_changed()
		_below_notes(_delve.after_fight())
		_save()
		return
	_grace = GRACE if state == Battle.FLED else 0
	_heroes.visible = true
	_heroes_changed()
	_heroes.refresh()
	if _journey:
		_halt()
	if _siege:                                              # back to the yard, where the next wave can be met
		var site := _siege
		_siege = null
		_grace = 0
		_open_town(site, "keep")


## The whole party is beaten: only what was saved at an array stone goes on.
func _fall() -> void:
	if world.trial and world.trial.safe:
		return _get_up()
	_busy = true
	_drop_pause()
	_curtain_text.text = "The party has fallen in %s.\nThe array stone where it was saved last still remembers it." % (_delve.dungeon.name if _delve else _in_words(_name_here()))
	_curtain.visible = true
	_curtain.modulate.a = 1.0
	_end.visible = true
	_end.get_child(0).grab_focus()


## In the test world a beaten party is whole again at once, and what beat it lets go of it.
func _get_up() -> void:
	_still()
	for h: Hero in party.members:
		h.conditions.clear()
		h.hp = h.max_hp
		h.stamina = h.max_stamina
		for r: String in h.sp:
			h.sp[r][0] = h.sp[r][1]
		for c: Beast in h.companions:
			c.conditions.clear()
			c.hp = c.max_hp
	_siege = null
	_hunted = null
	_journey = null
	_drop_pause()
	_life.forget(_life.near(30.0).map(func(r: Array) -> Life.Being: return r[1]))
	_heroes.visible = true
	_heroes_changed()
	if _delve:
		_delve.fight = null
		_delve.fight_pack = null
		_delve.trial = []
		_delve.over = ""
		_climb_out()
	else:
		_grace = GRACE
		_heroes.refresh()
		_arrive()
		_save()
	_say("The party was beaten. In the test world it gets up again, whole and rested.")


func _again() -> void:
	_end.visible = false
	_drop_pause()
	var saved := _load()
	await _make(world.seed_value, world.w, saved)


## Game time passes outside of walking: creatures live through it, and poison wears off.
func _pass(n: int) -> void:
	var cured := Camp.fade_poison(party, minutes, minutes + n)
	minutes += n
	_on_time()
	if _delve:
		_delve.minutes = minutes
		_delve.embers += Light.burn(party, n, _delve.smothered())
	else:
		_lived += n
		if (land.depth and not _in_city()) or (land.depth == 0 and _darkness() and not _among_people()):
			for line: String in Light.burn(party, n):
				_say(line)
		_see()
		_call_guards()
	if cured:
		_say("The poison has left %s." % ", ".join(cured))


## The guards of the place the party stands in attack every pack that has followed it there.
func _call_guards() -> void:
	if _delve or _journey_runs() or _fight.battle:
		return
	var site := _site_here()
	var at := _on_map(land.party)
	if site == null or Guards.full(site) == 0 or not _guards.on_ground(site, at, land.depth):
		return
	_life.party = at
	for pack: Array in _life.followers():
		if pack[0] > Guards.SEES and not pack[1].any(func(b: Life.Being) -> bool: return _guards.on_ground(site, Vector2i(b.x, b.y), land.depth, Guards.WALL_WATCH)):
			continue
		var clash := _guards.meet(site, pack[1], _darkness() > 0)
		if clash == null:
			return                                              # nobody is left to stand up to them
		_life.remove(clash.slain)
		_life.forget(clash.fled)
		if _prey and _prey.dead:
			_prey = null
		for line: String in [" ".join(clash.log)] + _repute.read_news():
			_say(line)


func _journey_runs() -> bool:
	return _journey != null and map.visible


func _attack() -> void:
	if _busy or map.visible:
		return
	_life.party = _on_map(land.party)
	for r: Array in _life.near(1.5):
		if r[0] > 0:
			return _meet(r[1], true)
	var g := _small.near(land.party, 1)
	if g:
		_still()
		return _strike(g)
	_say("No creature within reach. Step next to one first.")


# ------------------------------------------------- inns and shops ----
## A house where the party is served?
func _serves(st: Layout.Structure) -> bool:
	return st != null and st.role != "" and st.kind in [Layout.BUILDING, Layout.ENTRANCE] and not st.ruined and Towns.tier_of(st.site) > 0


## What stands on a column, on the ground or below it, wherever the party is.
func _stands(at: Vector2i) -> Layout.Structure:
	return world.layout.at(at.x, at.y, land.depth)


## A gate into the mountain, or the stair back up?
func _leads(st: Layout.Structure) -> bool:
	return st != null and st.kind == Layout.ENTRANCE and st.role == "" and Halls.has(world, st.site)


## Down into the mountain or up again: both ends of a stair lie above each other.
func _use_stair(st: Layout.Structure) -> void:
	var down := land.depth == 0
	await _pass_through(Halls.gate_of(st.site), "Down into the mountain ..." if down else "Up to the light ...",
		("%s opens before the party: a cave with streets and houses, and halls cut into the rock. T leads to the inn." if st.site.lives() else "The dead halls of %s. No lamp has burned here for a long time, and something else has moved in.") % st.site.name if down else "The party stands before the gate of %s." % st.site.name)


## Between the surface and what lies below it, in the same column.
func _pass_through(gate: Vector2i, text: String, then: String) -> void:
	_still()
	Sounds.play("gate")
	while _life.busy():
		_live(1 << 40)
	_busy = true
	var down := land.depth == 0
	_curtain.visible = true
	_curtain.modulate.a = 0.0
	_curtain_text.text = text
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.3).finished
	_pass(2)
	gate.x += roundi(float(land.party.x - gate.x) / world.voxels()) * world.voxels()
	land.enter(world, gate, int(down))
	_life = _caves if down else _outside
	_life.time = minutes
	_lived = 0
	land.show_life(_life)
	_grace = GRACE
	_house = _stands(gate)
	land.hurry = true
	while not land.ready_here():
		await get_tree().process_frame
	land.hurry = false
	_arrive()
	_say(then)
	_busy = false
	_save()
	var tween := create_tween()
	tween.tween_property(_curtain, "modulate:a", 0.0, 0.4)
	tween.tween_callback(func() -> void: _curtain.visible = _busy)


func _door_name(st: Layout.Structure) -> String:
	if _leads(st):
		return ("the city in the mountain" if st.site.lives() else "the dead halls") if land.depth == 0 else "the stair up to the gate"
	return SERVICES[st.role].replace("The ", "the ")


## Walks to a house and in.
func _go_in(st: Layout.Structure) -> void:
	_still()
	if _stands(land.party) == st or (st.kind == Layout.BUILDING and land.party == _door(st)):
		return _enter(st)
	var way := posmod(st.box.get_center().x - land.party.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2
	_goal = Vector2i(land.party.x + way, st.box.get_center().y)
	if st.kind == Layout.BUILDING:                           # to the column before its door
		_goal = _door(st)
	_work = _enter.bind(st)
	_work_reach = 0
	_entering = true


func _enter(st: Layout.Structure) -> void:
	if _leads(st):
		_use_stair(st)
		return
	_open_town(st.site, st.role if st.role in ["inn", "temple"] else "%d:%s" % [st.site.id, st.role.trim_prefix("shop_")])


## The inn and the shops of the town the party is in, without looking for the door.
func _visit() -> void:
	if _busy or map.visible or _fight.battle or _delve:
		return
	var site := _site_here()
	if site == null or not site.stands():
		_say("There is no town here. The map shows where the next one lies.")
		return
	if Halls.has(world, site) and land.depth == 0:
		var down := Halls.gate_of(site) - land.party
		down.x = posmod(down.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2
		_say("%s lies in the mountain. %s" % [site.name, "Its gate is right here." if maxi(absi(down.x), absi(down.y)) <= 3 else "Its gate is %s." % _where(down)])
		return
	var way: Variant = world.layout.way_to(site, land.party)
	if Towns.tier_of(site) == Towns.NONE:
		_say("%s is %s without inn or shops." % [site.name, Words.a(_kind(site))])
	elif way != null and maxi(absi(way.x), absi(way.y)) > TOWN_REACH:
		_say("%s is too far away: %d steps %s." % [site.name, maxi(absi(way.x), absi(way.y)), _direction(way)])
	else:
		var gate: Variant = world.layout.gate_ahead(site, land.party)
		if gate != null:
			_say("%s lies behind its wall. The nearest gate is %d steps %s." % [site.name, maxi(absi(gate.x), absi(gate.y)), _direction(gate)])
		else:
			_open_town(site, "keep" if _keeps.has(site) else "inn")


func _open_town(site: Records.Site, service: String) -> void:
	_still()
	if not party.members.any(func(h: Hero) -> bool: return h.alive()):
		return
	if _tale and site.id == _tale.home and _tale_scene():
		return
	var town := _towns.at(site, party, minutes)
	var why := _repute.refusal(site, town.shop(service)) if town else ""
	var shut := why != ""
	if shut:
		_say(why)
		if not QuestBook.has_board(site):
			return
	if shut or service in town.services() or service == "keep":
		_service.standing_at = _map_spot()
		_service.open(town, _towns, party, "keep" if _keeps.has(site) and shut else "board" if shut else service)
		if not shut:
			_look_at_board(site)


# -------------------------------------------------------------- story ----
## The party comes to the home of the sect. True when the story has something to say first.
func _tale_scene() -> bool:
	if _tale.step == Story.FREE or (_tale.step == Story.DISCIPLES and _tale.wins < Story.CHORE_FIGHTS):
		return false
	if _tale.step == Story.HUNTED:
		_scroll.tell(Story.SECT, ["Every gate here knows the faces of the three. There is one way in, and it leads to the hall.", _tale.aim(world)], 560,
			[["Face %s" % Story.MASTER_NAME, _tale_play], ["Slip away", func() -> void: pass]])
		return true
	_tale_play()
	return true


func _tale_play() -> void:
	var scene := _tale.at_home(party, minutes, world)
	_heroes_changed()
	if scene.has("fight"):
		_tale_fight = "master" if scene.has("master") else "cellar"
		_scroll.tell(Story.TITLE, scene.text, 560, [["Go on", _begin_tale_fight.bind(scene.fight, scene.intro)]])
		return
	_scroll.tell(Story.TITLE, scene.text, 560)
	_save()


## A fight of the story. ``foes``: templates, see ``Story._templates``.
func _begin_tale_fight(foes: Array, intro: String) -> void:
	_still()
	_save()
	_fights += 1
	var seed_ := Lattice.mix([world.seed_value, posmod(land.party.x, world.voxels()), land.party.y, _fights]) & 0x7FFFFFFF
	_heroes.close()
	_heroes.visible = false
	_fight.begin(Battle.of(party, Encounter.against(party, foes, seed_, {"dark": 0 if land.depth else _darkness(), "surprised": false})), _scenery(),
		"%s, %s" % [_name_here(), _clock()], intro)


## The story hears how a fight in the open went. True when the party was beaten and its cat has led it away.
func _tale_heard(state: String) -> bool:
	var kind := _tale_fight
	_tale_fight = ""
	var lines := []
	var led := state == Battle.LOST
	if led:
		lines += _tale.rescue(party, minutes)
		_pass(Story.RESCUED_MINUTES)
	match kind:
		"cellar":
			lines += _tale.fled_cellar(minutes, state == Battle.WON, party)
		"hunt":
			lines += _tale.hunted(minutes, state == Battle.WON, party)
		"master":
			lines += _tale.met_master(minutes, state == Battle.WON, party)
		_:
			if state == Battle.WON:
				_tale.won_fight()
	for line: String in lines:
		_say(line)
	if lines:
		_scroll.tell.call_deferred(Story.TITLE, lines + [_tale.aim(world)], 560)
	return led


# ---------------------------------------------------------- workshop ----
## The settlement whose forge and craftsmen are at hand: {"name", "tier"}, tier 0 for none.
func _workplace() -> Dictionary:
	var none := {"name": "", "tier": 0, "id": -1}
	var site := _site_here()
	if site == null or not site.stands() or Towns.tier_of(site) == Towns.NONE or (Halls.has(world, site) and land.depth == 0) or (land.depth and not _in_city()):
		return none
	var way: Variant = world.layout.way_to(site, land.party)
	if (way != null and maxi(absi(way.x), absi(way.y)) > TOWN_REACH) or world.layout.gate_ahead(site, land.party) != null or _repute.refusal(site, null):
		return none
	return {"name": site.name, "tier": Towns.tier_of(site), "id": site.id, "people": Towns.people_of(site.race)}


func _open_bench() -> void:
	if _busy or map.visible or _fight.battle or _delve or _journey_runs() or not party.members.any(func(h: Hero) -> bool: return h.alive()):
		return
	_craft.open(party, _workplace())


func _at_bench(line: String) -> void:
	_say(line)
	_heroes_changed()
	_heroes.visible = false
	_craft.say(line)
	_craft.again()


## A piece of work is begun; its hours go by behind the curtain.
func _make_piece(r: Crafts.Recipe, who: Hero, target: Crafts.Target, hired: bool, to: Hero) -> void:
	if _craft.busy:
		return
	if _craft.place.tier == 0 and _hunters():
		return _craft.say("Not now: the party is being hunted.")
	_works += 1
	var rng := world.rng(["craft", minutes, _works, r.key if r else target.item.key])
	var price: int = Crafts.hire(r, _craft.place.tier, _craft.place.get("people", "")).price if hired else 0
	var done := Crafts.craft(party, who, r, rng, target, _craft.place.tier > 0, hired, to) if r else Crafts.salvage(party, who, target, rng)
	if done.minutes == 0:
		return _craft.say(done.text)
	if hired:
		Purse.pay(party, price, who)
		done.text += " It costs %d gold." % price
	if done.over:
		_lay_down([[Rules.item(done.over[0]), done.over[1], null]])
	_busy = true
	for i in range(4):
		Sounds.play(Soundscape.CRAFTS.get(r.craft if r else "", "hammer"), 0.7, 1.0, 0.1 + 0.4 * i)
	_craft.busy = true
	_curtain.visible = true
	_curtain.modulate.a = 0.0
	_curtain_text.text = "%s at work, %s ..." % ["The craftsman is" if hired else who.name + " is", CraftView.hours(done.minutes)]
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.25).finished
	_pass(done.minutes)
	while _lived or _life.busy():
		if _live_on(12000):
			await get_tree().process_frame
	_curtain.visible = false
	_craft.busy = false
	_busy = false
	_say(done.text)
	_heroes_changed()
	_heroes.visible = false
	_craft.say(done.text)
	_craft.again()


## A paid night under a roof: nobody comes, and the world goes on outside.
func _night_at_inn(room: Dictionary, until_morning: bool) -> void:
	_busy = true
	_service.close()
	_curtain.visible = true
	_curtain_text.text = "A quiet night ..."
	_curtain.modulate.a = 0.0
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.4).finished
	var hours := Towns.night(minutes, until_morning)
	for _h in range(hours[0]):
		await _hour("The party sits by the fire")
	var night := Camp.new(party, minutes, 0.0, room.quality, true)
	for _h in range(hours[1]):
		await _hour("The party sleeps")
		night.hour(minutes)
	night.wake(minutes)
	for line: String in night.log:
		_say(line)
	_curtain.visible = false
	_busy = false
	_heroes.visible = true
	_arrive()
	_heroes.refresh()
	_measure()
	_save()


## An hour goes by behind the curtain, for the creatures as well.
func _hour(what: String) -> void:
	minutes += 60
	_on_time()
	_lived += 60
	_call_guards()
	_curtain_text.text = "%s, %02d:%02d ..." % [what, minutes / 60 % 24, minutes % 60]
	await get_tree().process_frame
	while _lived or _life.busy():
		if _live_on(12000):
			await get_tree().process_frame


# ---------------------------------------------------------- quests ----
## The clock has moved: what cannot wait any longer is lost.
func _on_time() -> void:
	for line: String in Companion.pass_time(party, minutes - _companions_at) if minutes > _companions_at else []:
		_say(line)
	_companions_at = minutes
	_quests.minutes = minutes
	_keeps.arrive(_tile_at())
	_keeps.tick()
	_quests.expire()
	for line: String in _keeps.read_news():
		_say(line)
		if _service.visible:
			_service.say_more(line)
	if _quests.news or _repute.news:
		_read_news()


## Climbs the walls of the open stronghold and meets the next wave.
func _defend() -> void:
	var site: Records.Site = _service.town.site
	if _busy or _fight.battle or not _keeps.can_fight(site):
		return
	if not party.members.any(func(h: Hero) -> bool: return h.can_act()):
		return _service.say("Nobody can fight.")
	_service.close()
	_still()
	_save()
	_siege = site
	_fights += 1
	var enc := _keeps.wave(site, party, _darkness())
	_heroes.close()
	_heroes.visible = false
	var said := " ".join(_keeps.read_news())
	_say(said)
	_fight.begin(Battle.of(party, enc), _scenery(), "%s, %s" % [site.name, _clock()], said)


## Tells what became of quests, and moves their marks. Returns the lines.
func _read_news() -> Array:
	var lines := []
	for n: Array in _quests.news:
		var q: QuestBook.Quest = n[0]
		match n[1]:
			"done" when q.kind != "defend": lines.append("%s: done. %s pays for it." % [q.title, Words.upper(_quests.payer_name(q))])
			"found": lines.append("The party finds %s and three friends, starved but alive. Now lead them out." % q.name)
			"taken": _atlas.hint(q, party.level())
			"failed": lines.append("%s: too late. The quest is lost." % q.title)
			"dropped": lines.append("The party gives up a quest: %s." % q.title)
		if n[1] in ["paid", "failed", "dropped"]:
			_atlas.ways.erase(q.id)
		if n[1] == "paid" and q.kind != "defend":               # what a defence is worth the garrison has said itself
			_repute.paid(q)
		elif n[1] in ["failed", "dropped"]:
			_repute.lost(q)
	for m: Hero in party.members:                             # a treasure is sated
		lines += m.news
		m.news = []
	for line: String in _repute.read_news():
		lines.append(line)
		if _service.visible:
			_service.say_more(line)
	_quests.news.clear()
	for line: String in lines:
		_say(line)
	_show_marks()
	return lines


## What peoples, sects, organizations and towns think of the party.
func _show_reputation() -> void:
	if _busy or _fight.battle:
		return
	_still()
	if _repute is Renown:
		_names.rep = _repute
		_names.here = _site_here()
		_names.overview()
		return
	var word := func(v: float) -> String: return "%+d, %s" % [roundi(v), Towns.standing_word(roundi(v))] if roundi(v) else "neutral"
	var parts := ["Everybody judges the party by its birth and by its deeds. Work for a place pleases its people and their friends, and annoys their foes. Prices follow, and at %d nobody serves the party." % Towns.CLOSED,
		InkTheme.label("Peoples", 19)]
	for p: String in _repute.known_peoples():
		var birth := roundi(_repute.blood(p))
		parts.append(InkTheme.line(Words.upper(Reputation.name_of(p)), "Birth %+d, deeds %+d." % [birth, roundi(_repute.people(p) - _repute.blood(p))], word.call(_repute.people(p))))
	for kind: String in ["sect", "organization"]:
		parts.append(InkTheme.label("Sects" if kind == "sect" else "Organizations", 19))
		var all := Reputation.all_factions().filter(func(f: Dictionary) -> bool: return f.kind == kind)
		for f: Dictionary in Records.ordered(all, func(f: Dictionary) -> Array: return [int(_repute.rank(f.key) == 0), -_repute.faction(f.key), f.name]):
			var halls := _repute.halls_of(f.key)
			var near: Records.Site = Records.smallest(halls, func(s: Records.Site) -> int: return _quests.offset(_tile_at(), Vector2i(s.x, s.y)).length_squared()) if halls else null
			var way := _quests.way(_tile_at(), Vector2i(near.x, near.y)) if near else ""
			parts.append(InkTheme.line(f.name + (" (%s)" % _repute.title(f.key) if _repute.rank(f.key) else ""), "%s. %s" % [Words.upper(Reputation.name_of(f.people)),
				"Hall in %s, %s." % [near.name, way if way else "right here"] if near else "No hall in this world."], word.call(_repute.faction(f.key))))
	var towns := {}
	for id: int in _guards.watches.keys() + _keeps.holds.keys():
		if absf(_guards.deeds(world.sites[id])) >= 0.5:
			towns[id] = true
	for s: Waystones.Stone in _stones.known():
		if s.site:
			towns[s.site.id] = true
	if towns:
		parts.append(InkTheme.label("Places", 19))
	for site: Records.Site in Records.ordered(towns.keys().map(func(id: int) -> Records.Site: return world.sites[id]), func(s: Records.Site) -> Array: return [-_guards.standing(s), s.name]):
		parts.append(InkTheme.line(site.name, "Their people %+d, deeds there %+d." % [roundi(_repute.regard_in(site)), roundi(_guards.deeds(site))], word.call(_guards.standing(site))))
	_scroll.tell("Reputation", parts, 720)


func _show_marks() -> void:
	map.marks = []
	map.rings = []
	map.ways = []
	for q: QuestBook.Quest in _quests.open:
		if q.kind != "letter" and _quests.ready(q, party):
			map.marks.append([Vector2i(world.sites[q.payer].x, world.sites[q.payer].y), true])
		elif _atlas.pinned(q):
			map.marks.append([q.tile, false])
		else:
			map.rings.append(Atlas.ring(q) + [q.title])
		if _atlas.ways.has(q.id):
			map.ways.append(_atlas.ways[q.id])
	land.dens = _quests.dens(_tile_at()).filter(func(q: QuestBook.Quest) -> bool: return q.den != null).map(func(q: QuestBook.Quest) -> Vector2i: return q.den) if land.depth == 0 and _delve == null else []


func _look_at_board(site: Records.Site) -> void:
	if not QuestBook.has_board(site):
		return
	var due := _quests.due(site, party)
	if due:
		_service.say("A reward is waiting here: %s." % ", ".join(due.map(func(q: QuestBook.Quest) -> String: return q.title)))
	elif _quests.people(site, party):
		_service.say("Somebody here is looking for help.")


## The quests the party has taken, and where each of them stands.
func _show_quests() -> void:
	if _busy or _fight.battle:
		return
	_still()
	_read_news()                                             # what was bought or sold may have finished something
	var parts := []
	if _tale:
		parts.append(InkTheme.label("%s: %s" % [Story.TITLE, Story.STEPS[_tale.step]], 19, InkTheme.RED, true))
		parts.append(_tale.aim(world))
		for row: Array in _tale.log.slice(-2):
			parts.append(InkTheme.label(row[1], 15, InkTheme.DIM, true))
	elif _quests.open.is_empty():
		parts.append("The party has no quest. Every village, town and city has a mission hall, next to its inn. T leads there.")
	for q in _quests.open:
		parts.append(HSeparator.new())
		var head := HBoxContainer.new()
		head.add_theme_constant_override("separation", 10)
		var title := InkTheme.label(q.title, 19, InkTheme.RED if _quests.ready(q, party) and q.kind != "letter" else InkTheme.TEXT, true)
		title.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		head.add_child(title)
		if not q.done() and q.kind != "defend":
			var b := InkTheme.button("Give up", _ask_drop.bind(q))
			b.size_flags_vertical = Control.SIZE_SHRINK_BEGIN
			head.add_child(b)
		parts.append(head)
		var left := _quests.hours_left(q)
		parts.append(_quests.state(q, party, land.party, _delve != null) + ("" if left < 0 else " %s%s left." % [Words.count(left / 24, "day"), " and " + Words.count(left % 24, "hour") if left % 24 else ""] if left >= 24 else " Only %s left!" % Words.count(left, "hour")))
		parts.append(InkTheme.label("%s\nLevel %d. Reward: %s, paid by %s." % [q.text.replace(" of here", " of " + world.sites[q.giver].name).replace("this town", world.sites[q.giver].name), q.level, QuestBook.reward(q, party), _quests.payer_name(q)], 15, InkTheme.DIM, true))
	if _quests.finished:
		parts.append(InkTheme.label("%s finished so far." % Words.upper(Words.count(_quests.finished, "quest")), 15, InkTheme.DIM, true))
	_scroll.tell("Quests", parts, 640)


func _ask_drop(q: QuestBook.Quest) -> void:
	_scroll.menu(null, "Give up \"%s\"? It does not go back on the board." % q.title, [["Keep it", _show_quests], ["Give it up", func() -> void:
		_quests.drop(q)
		_read_news()
		_save()
		_show_quests()]])


# ------------------------------------------------------ array stones ----
## Touches a stone the party has come close to, or feels the hum of one in the wild.
func _feel_stones() -> void:
	var at := _on_map(land.party)
	var s := _stones.near(at)
	if s and _stones.touch(s, minutes):
		_say("The party touches %s. From now on it can come back here from any array stone." % s.called())
	if s and s != _stone:
		_say("Lay hands on the stone with Enter or a tap to save or to travel.")
	_stone = s
	if s and _stair_site == null and _mouth == null:
		_descend.visible = true
		_descend.text = "Array stone"
	var hum := _stones.hum(at) if s == null else null
	if hum:
		var d := _stones.gap(hum, at)
		_say("A low hum hangs in the air. It comes from the %s." % _direction(d))
	var near := []
	var seen := {}
	for d: Vector2i in [Vector2i(-40, -30), Vector2i(40, -30), Vector2i(-40, 30), Vector2i(40, 30)]:
		var o := _stones.in_tile(_stones._tile_of(at + d))
		if o and not seen.has(o.id) and Waystones.steps(_stones.gap(o, at)) < 90:
			seen[o.id] = true
			near.append([o.at, _stones.touched.has(o.id)])
	land.stones = near


func _go_stone(s: Waystones.Stone) -> void:
	_still()
	if s == _stone:
		return _open_stone(s)
	_goal = land.party + _stones.gap(s, _on_map(land.party))
	_work = _open_stone.bind(s)
	_work_reach = 1
	_deed_sign = "enter"
	_entering = false


## Where the party can go from here.
func _open_stone(s: Waystones.Stone) -> void:
	if _busy or s == null:
		return
	_still()
	var rows := []
	var gold := Purse.total(party)
	var saving := InkTheme.choice("Save the journey", "Here a fallen party finds itself again. It can be saved at array stones only.", "F5", func() -> void:
		_scroll.close()
		_save_here())
	for r: Array in _stones.destinations(s):
		var o: Waystones.Stone = r[0]
		var where := "%s, %s" % [Words.count(roundi(_stones.distance(s, o)), "tile"), _direction(Vector2i(posmod(o.tile.x - s.tile.x + world.w / 2, world.w) - world.w / 2, o.tile.y - s.tile.y))]
		rows.append(InkTheme.choice(o.site.name if o.site else o.name, where + ("." if r[2] else ". Only heard of: twice the toll."), "%d gold" % r[1], func() -> void:
			_scroll.close()
			if r[1] <= Purse.total(party):
				_leap(s, o)
			else:
				_say("The stone stays silent. It asks for %d gold, and the party has %d." % [r[1], Purse.total(party)]), r[1] <= gold))
	if rows.is_empty():
		rows = ["No other stone answers yet. Every village, town and city has one near its inn, and some stand in the wild. The party must find and touch them."]
	_scroll.tell(s.name, ["Its sign shines blue under your hands. The toll is for the whole party, which has %d gold." % gold, saving] + rows, 560)


func _save_here() -> void:
	if _busy or _fight.battle:
		return
	if _stone == null or _delve or land.depth:
		return _say("The journey can only be saved at an array stone. The game remembers this place when you leave it, but not for a party that falls.")
	_save_at_stone()
	_say("The stone will remember the party. The journey is saved.")


func _leap(from: Waystones.Stone, to: Waystones.Stone) -> void:
	var cost := _stones.toll(from, to)
	if _busy or cost > Purse.total(party):
		return
	Purse.pay(party, cost)
	Sounds.sting("stone")
	await _go_far(to.at, "The world turns ...", Waystones.MINUTES)
	_say("The party leaves %d gold at the stone, and the world turns. It stands at %s." % [cost, to.called()])
	_busy = false
	_save()
	_lift()


## To a column far away, behind the curtain. The creatures left behind sleep meanwhile. The party is still busy afterwards.
func _go_far(at: Vector2i, text: String, takes: int) -> void:
	_still()
	while _life.busy():
		_live(1 << 40)
	_busy = true
	_curtain.visible = true
	_curtain.modulate.a = 0.0
	_curtain_text.text = text
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.3).finished
	for cell: Vector2i in _life.awake():
		_life.sleep(cell)
	map.visible = false
	land.visible = true
	_heroes.visible = true
	_set_out.visible = false
	minutes += takes
	_on_time()
	land.enter(world, at)
	_life = _outside
	_life.time = minutes
	_lived = 0
	land.show_life(_life)
	_grace = GRACE
	_house = _stands(at)
	_measure()
	land.hurry = true
	while not land.ready_here():
		await get_tree().process_frame
	land.hurry = false
	_arrive()


## The curtain rises.
## All there is to see in the test world. A tap takes the party there.
func _show_sights() -> void:
	if world == null or world.trial == null or _busy or _delve or _fight.battle:
		return
	_still()
	var parts := ["A tap takes the party there at once."]
	var group := ""
	var here := _on_map(land.party)
	for s: TestWorld.Sight in world.trial.sights:
		if s.group != group:
			group = s.group
			parts.append(InkTheme.label(group, 19, InkTheme.RED, true))
		var off := s.at - here
		var far := maxi(absi(off.x), absi(off.y))
		var where := "Here." if far < 4 else "%d steps %s." % [far, WINDS[posmod(roundi(Vector2(off).angle() / (PI / 4)), 8)]]
		parts.append(InkTheme.tall_choice(s.name, s.about + " " + where, "", _go_to_sight.bind(s)))
	_scroll.tell("Places", parts, 620)
	parts[2].grab_focus.call_deferred()                      # the arrow keys go down from the first place, not from Close


func _go_to_sight(s: TestWorld.Sight) -> void:
	_scroll.close()
	if _busy:
		return
	_journey = null
	await _go_far(s.at, "%s ..." % s.name, 1)
	_busy = false
	_save()
	_lift()


## Whoever tries things out knows the land around already.
func _chart_trial() -> void:
	for y in range(-1, 3):
		for x in range(-1, 3):
			_atlas.visit(TestWorld.CORNER + Vector2i(x, y))
	for s: Records.Site in world.trial.places:
		_atlas.places[s.id] = true
	for id: int in world.trial.dungeons:
		_atlas.places[id] = true


func _lift() -> void:
	var tween := create_tween()
	tween.tween_property(_curtain, "modulate:a", 0.0, 0.4)
	tween.tween_callback(func() -> void: _curtain.visible = _busy)


# ---------------------------------------------------------- journeys ----
func _clear_plan() -> void:
	_plan = null
	map.route = []
	_set_out.visible = false


## The way to a tile of the map, in words and as a line of dots.
func _plan_to(tile: Vector2i) -> void:
	_clear_plan()
	if land.depth or tile == _tile_at():
		return
	if _journey and _journey.path[-1] == tile and _journey.tile() == _tile_at():
		_plan = _journey
	else:
		_plan = Journey.plan(world, _tile_at(), tile, party.level(), _atlas.known())
	if _plan == null:
		return _say(Journey.why)
	map.route = _plan.path
	_set_out.visible = true
	_say("%s. Travel there with T or the button." % Words.upper(_plan.words(minutes)))


func _ask_journey() -> void:
	if _busy or _plan == null:
		return _say("Pick a place on the map first." if land.depth == 0 else "The party has to go up to the surface first.")
	var j := _plan
	var worst := j.worst()
	var i := worst.y * world.w + worst.x
	var lines := [Words.upper(j.words(minutes)) + ".", ["Danger", "At worst %d of %d, %s: monsters around level %d. The party has level %d." % [world.f.danger[i], Danger.TIERS, Danger.WORDS[world.f.danger[i] - 1],
		roundi(world.f.wild_level[i]), roundi(party.level())]]]
	var need := j.nights(minutes) * party.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	if need:
		lines.append(["Supplies", "The nights take %s, the party has %d.%s" % [Words.count(need, "portion"), Camp.portions(party), "" if Camp.portions(party) >= need else " It will go hungry."]])
	_scroll.tell("To %s" % _in_words(_name(j.path[-1].y * world.w + j.path[-1].x)), lines, 460, [["Set out", _begin_journey.bind(j)]])


func _begin_journey(j: Journey) -> void:
	if not party.members.any(func(h: Hero) -> bool: return h.can_act()):
		return _say("Nobody can walk.")
	_life.party = _on_map(land.party)
	for p: Array in _life.followers():                       # the road does not shake off who is as fast as the party
		var fast: Array = p[1].filter(func(b: Life.Being) -> bool: return b.stalker and b.species.pace >= 1)
		if fast:
			if map.visible:
				_toggle_map()
			return _begin_fight(fast.slice(0, JOIN_FOES), "Before the party is on the road, its hunters catch up!")
	if j != _journey:
		j.set_out(minutes)
	_journey = j
	_travel()


## On along the road, until the party arrives or something stops it. The map shows where it is.
func _travel() -> void:
	var j := _journey
	_still()
	_busy = true
	_scroll.close()
	map.visible = true
	land.visible = false
	_heroes.visible = false
	_stop = false
	_set_out.text = "Stop here"
	_set_out.visible = true
	_descend.visible = false
	map.route = j.path
	_log.clear()
	_say("The party is on the road to %s." % _in_words(_name(j.path[-1].y * world.w + j.path[-1].x)))
	var foes := []
	var night := false
	while foes.is_empty() and not j.arrived() and not _stop:
		if j.night_left or j.must_camp(minutes):
			foes = await _night_on_road(j)
			night = not foes.is_empty()
			continue
		var tile := j.tile()
		var danger := j.danger()
		var met := j.hour(minutes < _quiet)
		_road_time(j.took)
		var along := Vector2i(j.path[mini(j.leg + 1, j.path.size() - 1)]) - Vector2i(j.path[mini(j.leg, j.path.size() - 2)])
		_heading = Vector2i(-signi(along.x) if absi(along.x) > 1 else along.x, along.y)      # the map is round
		if met:
			foes = Camp.within(_life.wanderers(tile.y * world.w + tile.x, danger, _darkness() > 0, j.rng), danger, party.members.filter(func(h: Hero) -> bool: return h.alive()).size())
			j.quiet = Journey.QUIET if foes else 0.0
		_come_to(j.tile())
		map.look_at_party(j.place())
		_place.text = "On the road\n%s, %s to go" % [_clock(), Words.count(ceili(j.left()), "hour")]
		await get_tree().create_timer(0.12).timeout
	_set_out.text = "Travel there"
	var at := _street(j.tile())
	await _go_far(at, "The camp is raided!" if night else "Somebody is on the road ..." if foes else "The party arrives ..." if j.arrived() else "The party leaves the road ...", 0)
	if foes.is_empty() and j.arrived():
		_say("The party arrives after %s on the road." % j.since(minutes))
		_journey = null
	elif foes.is_empty():
		_say("The party leaves the road here. The map keeps the way.")
	_busy = false
	_heroes.refresh()
	_save()
	_lift()
	if foes:
		_begin_fight(foes, "Ambush in the night!" if night else "To arms! On the road:", night, _fence if night else 0)


func _road_time(n: int) -> void:
	var cured := Camp.fade_poison(party, minutes, minutes + n)
	minutes += n
	_on_time()
	if cured:
		_say("The poison has left %s." % ", ".join(cured))


## A camp by the road, by the rules of every camp. Returns who falls upon it.
func _night_on_road(j: Journey) -> Array:
	var rest := j.night_left > 0                             # what a raid has left of the night: nobody comes twice
	var hours := j.night_left if rest else Journey.sleep_until_morning(minutes)
	var night := Camp.new(party, minutes, _fed, 1.0, rest)
	if not rest:
		night.fence()
	_fence = night.barrier
	var t := j.tile()
	j.night_left = 0
	var foes := []
	for n in range(hours):
		if not rest and minutes >= _quiet and night.disturbed(j.danger(), _is_night(), false, j.settled()):
			foes = night.raid(_life.wanderers(t.y * world.w + t.x, j.danger(), _is_night(), night.rng), j.danger())
			if foes:
				_quiet = minutes + Camp.AMBUSH_PAUSE * 60
				j.night_left = hours - n
				break
		minutes += 60
		_on_time()
		night.hour(minutes)
		_place.text = "In camp by the road\n%s, %s to go" % [_clock(), Words.count(ceili(j.left()), "hour")]
		await get_tree().create_timer(0.09).timeout
	if foes:
		night.ambush()
	else:
		night.wake(minutes)
	if not rest:
		_fed = night.fed_hours
	j.camped()
	for line: String in night.log:
		_say(line)
	return foes


## After a fight on the road: on, or not.
func _halt() -> void:
	if _journey.tile() != _tile_at() or _journey.arrived():
		_journey = null
		return
	var j := _journey
	_scroll.tell("On the road", ["%s to go to %s. The party can look around here first: the map keeps the way." % [Words.upper(Words.count(ceili(j.left()), "hour")), _in_words(_name(j.path[-1].y * world.w + j.path[-1].x))]],
		460, [["Travel on", _begin_journey.bind(j)]])


# --------------------------------------------------- spirit beasts ----
func _show_beasts(h: Hero = null) -> void:
	if _busy or _fight.battle:
		return
	_still()
	_bonds.party = party
	_bonds.below = _delve != null
	if h:
		_bonds.show_hero(h)
	else:
		_bonds.overview()


# -------------------------------------------------------- dungeons ----
const DEEDS := {"search": ["Search", KEY_F], "camp": ["Camp", KEY_R], "inspect chest": ["Inspect", KEY_I], "open chest": ["Open", KEY_O], "disarm chest": ["Disarm", KEY_X],
	"pick lock": ["Pick lock", KEY_P], "force lock": ["Force lock", KEY_B], "drink": ["Drink", KEY_Q], "disarm trap": ["Clear trap", KEY_Z], "pick door": ["Pick door", KEY_J],
	"force door": ["Force door", KEY_K], "meditate": ["Meditate", KEY_Y], "harvest": ["Gather", KEY_N], "portal": ["Portal out", KEY_G], "ascend": ["Stairs up", KEY_E], "descend": ["Go down", KEY_E]}
const SPELLS := {"detect_secret": ["Detect", KEY_T], "knock_knock": ["Knock", KEY_KP_ADD], "divine_trap": ["Divine", KEY_U], "levitate": ["Levitate", KEY_KP_SUBTRACT]}
const WHO := {"inspect chest": "Who looks for a trap?", "disarm chest": "Who disarms the chest?", "pick lock": "Who picks the lock?", "force lock": "Who breaks the lock?",
	"disarm trap": "Who clears the trap?", "pick door": "Who picks the lock of the door?", "force door": "Who breaks the door?"}


## Is this column below the ground part of a city, or of its stair?
func _in_city() -> bool:
	return CaveLife.city_at(world, land.party)


## How far the party sees where it is: everywhere on the surface and in the cities, by its light in the caves.
func _see() -> void:
	land.sight = 0.0 if land.depth == 0 or _in_city() else 2.5 + 2.0 * Light.reach(party) if party.lit else 9.0 if party.sees_in(2) else 3.5
	land.night = (1.0 - _daylight()) * 0.78 if land.depth == 0 else 0.0
	land.glow = 9.0 if _among_people() else 3.0 + 2.2 * Light.reach(party) if party.lit else 9.0 if party.sees_in(_darkness()) else 3.5
	_chart()


# ------------------------------------------------------ fog of war ----
## Columns the party sees around it on the open land: by day as far as the woods let it, at night by its light.
func _sight() -> float:
	var far := float(Atlas.sight(world.f.biome[_tile()]))
	return minf(far, land.glow) if _darkness() else far


## What comes into sight here goes onto the map of the party.
func _chart() -> void:
	if land.depth or _delve or _journey_runs() or _book == null:
		return
	land.clear = _sight()
	var now := [_on_map(land.party), land.clear]
	if now == _looked:
		return
	_looked = now
	_atlas.see(land.party, land.clear)
	_come_to(_tile_at())
	for s: Records.Site in _book.dungeons.around(now[0], int(land.clear)):
		var e := _book.stair(s)
		if not _atlas.places.has(s.id) and e.z == 0 and _atlas.knows(Vector2i(e.x, e.y)):
			_atlas.places[s.id] = true
	var site := _site_here()
	if site and not _atlas.places.has(site.id):
		var way: Variant = world.layout.way_to(site, now[0])
		if way != null and maxi(absi(way.x), absi(way.y)) <= land.clear:
			_atlas.places[site.id] = true


## The party is in a tile, on foot or on the road. New land teaches whoever draws its map.
func _come_to(tile: Vector2i) -> void:
	if not _atlas.visit(tile, SkillList.party_step(party, "mapping")):
		return
	var by := SkillList.best(party, "mapping")
	if by:
		by.use_skill("mapping", world.rng(["map", tile.x, tile.y]), Rules.rule("lessons_exploring"))


## Where the party must have been: at home, which it knows well, and where a journey from before there was a fog has left its marks.
func _remember_ways() -> void:
	_atlas.visit(_start)
	var home := world.layout.site_in(_start.y * world.w + _start.x)
	if home:
		_atlas.places[home.id] = true
		for st: Layout.Structure in world.layout.of(home):
			if st.level == 0 and st.kind != Layout.FIELD:
				_atlas.uncover(st.box.grow(5))
	for s: Waystones.Stone in _stones.known():
		_atlas.visit(s.tile)
		_atlas.see(s.at, 2.0 * Atlas.SIGHT)
	for c: Vector2i in land.gone[0]:
		for spot: Vector2i in land.gone[0][c]:
			_atlas.see(c * Ground.S + spot, Atlas.SIGHT)
			_atlas.visit(c / 16)
	for s: Records.Site in _book.dungeons.sites:
		if _book.beaten(s.id):
			_atlas.places[s.id] = true
			_atlas.visit(Vector2i(s.x, s.y))
	for q: QuestBook.Quest in _quests.open:
		_atlas.hint(q, party.level())
	if _tale:                                               # the friends have grown up with tales of the sect
		_atlas.lead(_tale.site(world, _tale.village), _tale.site(world, _tale.home), party.level())


## Is the land there blank for the party? Then nobody can say what is there.
func _blank(at: Vector2i) -> bool:
	return not land.knows(at)


## Can the party see a creature on the open land?
func _in_sight(b: Life.Being) -> bool:
	return land.depth > 0 or _gap(b).length() <= land.clear


## Is the party by the houses of a village, town or city, where lanterns burn at night?
func _among_people() -> bool:
	var site := _site_here()
	if site == null or Towns.tier_of(site) <= 0:
		return false
	var way: Variant = Halls.gate_of(site) - _on_map(land.party) if Halls.has(world, site) else world.layout.way_to(site, land.party)
	return way != null and maxi(absi(way.x), absi(way.y)) <= TOWN_REACH


## The mouth of a cave on a column or next to it, or null.
func _mouth_near(at: Vector2i) -> Variant:
	var found := world.caves().around(at, 1)
	return found[0] if found else null


func _go_mouth(at: Vector2i) -> void:
	_still()
	if at == land.party or _mouth == at:
		_use_mouth(at)
		return
	_goal = at
	_work = _use_mouth.bind(at)
	_work_reach = 1
	_deed_sign = "up" if land.depth else "down"
	_entering = false


func _use_mouth(at: Vector2i) -> void:
	if _busy:
		return
	var down := land.depth == 0
	if down and not party.lit and not party.sees_in(2):
		Light.kindle(party)
	await _pass_through(at, "Into the cave ..." if down else "Up to the light ...",
		"A cave. It is dark, and the party has only its light: %s. What lives here is around level %d." % [Light.text(party), roundi(maxf(1, world.f.wild_level[_tile()]) + CaveLife.DEEPER + 0.75)] if down else "Daylight. The party stands at the mouth of the cave." if not _is_night() else "The party stands at the mouth of the cave, under the stars.")


func _cave_light() -> void:
	if land.depth == 0 and _darkness() == 0:
		return _say("It is bright enough. Light: %s." % Light.text(party))
	_say(Light.toggle(party, 2 if land.depth else _darkness()))
	_see()
	_arrive()


## The place whose stair lies on a column or next to it, or null.
func _stair_near(at: Vector2i) -> Records.Site:
	return _book.at(_on_map(at), land.depth) if _book else null


## The stairs around the party, for the land to show.
func _show_stairs() -> void:
	land.stairs = _book.dungeons.around(_on_map(land.party), 60).map(func(s: Records.Site) -> Vector3i: return _book.stair(s))
	land.mouths = world.caves().around(land.party, 60)


## Where the nearest stair into the depths and the nearest cave lie.
func _tell_stairs() -> void:
	if land.depth:
		return
	var mouths := world.caves().around(land.party, World.TILE * 3 / 2).filter(func(p: Vector2i) -> bool: return land.knows(p))
	if mouths:
		var m: Vector2i = Records.smallest(mouths, func(p: Vector2i) -> int: return (p - land.party).length_squared())
		_say("The mouth of a cave lies %s." % _where(m - land.party))
	var site := _book.dungeons.nearest(_on_map(land.party))
	if site == null:
		return
	var e := _book.stair(site)
	var gap := Vector2i(posmod(e.x - land.party.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2, e.y - land.party.y)
	if not land.knows(land.party + gap):
		return
	if e.z == 0 and maxi(absi(gap.x), absi(gap.y)) <= DungeonBook.NEAR:
		_say("A stair into the depths lies %s: %s" % [_where(gap), _book.sign_of(site, party).text])
	elif e.z == 1 and maxi(absi(gap.x), absi(gap.y)) <= DungeonBook.NEAR:
		_say("A stair into the depths lies in the halls of %s, behind the gate in the mountain: %s" % [site.name, _book.sign_of(site, party).text])


func _go_stair(site: Records.Site) -> void:
	_still()
	if site == _stair_site:
		return _ask_stair(site)
	var e := _book.stair(site)
	_goal = Vector2i(land.party.x + posmod(e.x - land.party.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2, e.y)
	_work = _ask_stair.bind(site)
	_work_reach = 0
	_deed_sign = "down"
	_entering = false


## The sign at the stair, and whether the party dares.
func _ask_stair(site: Records.Site) -> void:
	if _busy or site == null:
		return
	_still()
	var sign_ := _book.sign_of(site, party)
	var go := InkTheme.button("Go down", func() -> void:
		_scroll.close()
		_go_below(site), true)
	_scroll.tell(sign_.name, [Words.upper(sign_.text.trim_prefix(sign_.name + ", ")), "The party is ready for it." if sign_.ready else "The party is weaker than that. It may find its death down there.", "Light: %s." % Light.text(party), go])
	go.grab_focus.call_deferred()


func _go_below(site: Records.Site) -> void:
	while _life.busy():
		_live(1 << 40)
	_busy = true
	_curtain_text.text = "Down into the dark ..."
	_curtain.modulate.a = 0.0
	_curtain.visible = true
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.3).finished
	if not party.lit:
		Light.kindle(party)
	_under(site)
	_delve.minutes = minutes
	var notes := _delve.enter()
	_crawl.begin(_delve, _is_night())
	_busy = false
	_below_notes(notes)
	_save()
	var tween := create_tween()
	tween.tween_property(_curtain, "modulate:a", 0.0, 0.4)
	tween.tween_callback(func() -> void: _curtain.visible = _busy)


## Shows the dungeon the party is in.
func _under(site: Records.Site) -> void:
	_still()
	_below = site
	_delve = _book.delve(site, party)
	_delve.minutes = minutes
	_delve.fed = _fed
	_delve.quiet = _quiet
	land.visible = false
	_buttons.visible = false
	_deeds.visible = true
	_log.clear()
	_crawl.begin(_delve, _is_night())
	_below_shown()


## The land again, wherever the party was.
func _surface() -> void:
	_delve = null
	_below = null
	_crawl.close()
	_deeds.visible = false
	_buttons.visible = true
	land.visible = true


func _climb_out() -> void:
	_surface()
	_life.time = minutes
	_region = ""
	_grace = GRACE
	_arrive()
	_heroes.refresh()
	_measure()
	_save()


## What happened below, and what comes of it: a fight, or the way out.
func _below_notes(notes: Array) -> void:
	if _delve == null:
		return
	var was := minutes
	minutes = _delve.minutes
	_sounds.below(notes, _delve.pos != _trod)
	_trod = _delve.pos
	_on_time()
	_fed = _delve.fed
	_quiet = _delve.quiet
	for n: Dictionary in notes + _delve.glow():
		if n.kind == "gather" or n.kind == "loot" or n.kind == "item":
			_lay_down(n.get("items", []))
		if n.kind == "gather":
			_quests.gathered(n.get("items", []))
		if n.text and n.kind != "wall":
			_say(n.text)
	_quests.check(party)
	_read_news()
	if _delve.over == "defeat":
		return _fall()
	if _delve.over == "left":
		return _climb_out()
	if _delve.fight and _fight.battle == null:
		_below_fight(notes)
		return
	_below_shown()
	if minutes / 50 != was / 50 or not notes.is_empty():
		_save()


func _below_fight(notes: Array) -> void:
	_still()
	_crawl.still()
	_busy = true
	_crawl.refresh()
	var ground := await _crawl.backdrop()
	_busy = false
	_fights += 1
	_heroes.close()
	_heroes.visible = false
	var said := notes.filter(func(n: Dictionary) -> bool: return n.kind in ["encounter", "hunted", "alarm"]).map(func(n: Dictionary) -> String: return n.text)
	_fight.begin(Battle.of(party, _delve.fight), null, "%s, floor %d" % [_delve.dungeon.name, _delve.depth], " ".join(said) if said else "An encounter!", ground)


func _below_shown() -> void:
	_crawl.refresh()
	_heroes.refresh()
	_place.text = "%s\nFloor %d of %d, %s\nLight: %s" % [_delve.dungeon.name, _delve.depth, _delve.dungeon.depth(), _clock(), Light.text(party)]
	InkTheme.clear(_deeds)
	var small := Pages.slim or Pages.low
	for row: Array in _below_deeds():
		var b := InkTheme.button(row[0] if small or row[2] == 0 else "%s (%s)" % [row[0], OS.get_keycode_string(row[2])], row[1])
		b.custom_minimum_size = Vector2(44, 44)
		_deeds.add_child(b)


## [words, what it does, key] of all that can be done here, first what belongs to this spot.
func _below_deeds() -> Array:
	var out := []
	var acts := _delve.actions()
	for a: String in ["ascend", "descend", "portal", "inspect chest", "disarm chest", "pick lock", "force lock", "open chest", "drink", "harvest", "disarm trap", "pick door", "force door", "meditate", "search", "camp"]:
		if a in acts:
			out.append([DEEDS[a][0], _below_do.bind(a), DEEDS[a][1]])
	if _piles.here(_spot(_delve.pos)):
		out.append(["Take", _below_take, KEY_COMMA])
	var best := {}
	for s: Array in _delve.spells():
		if s[3] and (not best.has(s[1].key) or s[2] > best[s[1].key][2]):
			best[s[1].key] = s
	for key: String in best:
		out.append([SPELLS[key][0], _below_cast.bind(best[key]), SPELLS[key][1] if SPELLS[key][1] < KEY_SPECIAL else 0])
	out.append(["Light", _below_light, KEY_0])
	out.append(["Plan", func() -> void: _crawl.show_plan(not _crawl.whole_plan().visible), KEY_M])
	out.append(["Heroes", func() -> void: _open_sheet(_heroes.at), KEY_C])
	out.append(["Quests", _show_quests, 0])
	out.append(["Help", _help, KEY_H])
	return out


func _below_do(action: String, sure: bool = false) -> void:
	if _busy or _delve == null or action not in _delve.actions():
		return
	_crawl.still()
	var odds := _delve.odds(action)
	if odds.size() > 1:
		_scroll.menu(null, WHO[action], odds.map(func(r: Array) -> Array: return ["%s, %d %%" % [r[0].name, r[1]], func() -> void: _below_notes(_delve.do(action, r[0]))]))
		return
	if action == "camp" and not sure and (Talismans.warden(party) or Camp.ailing(party)):
		return _make_camp(_below_do.bind("camp", true))
	if action == "camp":
		_curtain_text.text = "The party makes camp ..."
		_curtain.modulate.a = 1.0
		_curtain.visible = true
		create_tween().tween_property(_curtain, "modulate:a", 0.0, 1.2).finished.connect(func() -> void: _curtain.visible = _busy)
	_below_notes(_delve.do(action))


func _below_take() -> void:
	_say(_piles.take(party, _spot(_delve.pos), minutes))
	_pass(1)
	_below_shown()
	_save()


func _below_cast(row: Array) -> void:
	_below_notes(_delve.cast(row[0], row[1]))


func _below_light() -> void:
	var said := Light.toggle(party, 2, _delve.smothered())
	_delve.look()
	_say(said)
	_below_shown()


func _below_key(key: int, event: InputEvent) -> void:
	if _crawl.whole_plan().visible:
		if event.keycode in [KEY_ESCAPE, KEY_M, KEY_ENTER, KEY_SPACE]:
			_crawl.show_plan(false)
		return
	if _crawl.key(key, event.echo) or event.echo:
		return
	if event.keycode >= KEY_1 and event.keycode <= KEY_6 and event.keycode - KEY_1 < party.members.size():
		_open_sheet(event.keycode - KEY_1)
	elif event.keycode == KEY_V:
		_crawl.still()
		_heroes.open_growth()
	elif event.keycode == KEY_L:
		_below_look()
	elif event.keycode == KEY_F1:
		_help()
	elif event.keycode == KEY_ESCAPE:
		_go_menu()
	else:
		for row: Array in _below_deeds():
			if row[2] == event.keycode:
				return row[1].call()


## Everything that can be done here, for a long touch.
func _below_menu(at: Vector2) -> void:
	if _busy:
		return
	_crawl.still()
	_scroll.menu(at, _delve.dungeon.name, [["Look around", _below_look]] + _below_deeds().map(func(r: Array) -> Array: return [r[0], r[1]]))


const SEEN := {"chest": "a chest", "fountain": "a fountain", "portal": "a portal", "stair_up": "a stair up", "stair_down": "a stair down"}


## What the party knows of around it, the nearest first.
func _below_look() -> void:
	var near := Records.ordered(_delve.features().filter(func(f: Dictionary) -> bool: return (f.at - _delve.pos).length_squared() <= 64), func(f: Dictionary) -> int: return (f.at - _delve.pos).length_squared())
	var lines := near.slice(0, 7).map(func(f: Dictionary) -> String:
		var what: String = SEEN.get(f.kind, "") if f.kind in SEEN else f.name if f.kind == "node" else Words.a(f.name)
		if f.kind == "chest" and f.open:
			what = "an empty chest"
		if f.kind == "fountain" and (f.dry or f.effect):
			what = "a dry fountain" if f.dry else "a fountain of %s" % f.effect.replace("_", " ")
		return "%s: %s." % [Words.upper(what), _where(f.at - _delve.pos)])
	if lines.is_empty():
		lines = ["Bare walls, and the dark behind them."]
	var room := _delve.floor_().room_of(_delve.pos)
	lines.push_front("The party stands in %s and looks %s." % ["a hall" if room else "a passage", CrawlView.NAMES[_crawl.facing]])
	var stair := _delve.sign_below()
	if stair and _delve.here().seen.has(_delve.floor_().down):
		lines.append(stair.text)
	_scroll.tell("%s, floor %d" % [_delve.dungeon.name, _delve.depth], lines)


# ------------------------------------------------------------ camp ----
## A night in the open. Whoever is on the trail of the party finds it, and others may stumble on it.
func _camp() -> void:
	if _busy or map.visible:
		return
	_make_camp(_sleep)


## Ten minutes go by.
func _bide() -> void:
	if _busy or map.visible:
		return
	_still()
	_pass(WAIT_MINUTES)
	_arrive()
	_say("The party waits a while. It is %02d:%02d." % [minutes / 60 % 24, minutes % 60])


## Where a hero can take a full skill further: to a master, or through a trial. "" when something else is missing.
func _way_up(h: Hero, skill: String) -> String:
	var tell := func(s: Records.Site) -> String:
		var d := Vector2i(posmod(s.x - _tile_at().x + world.w / 2, world.w) - world.w / 2, s.y - _tile_at().y)
		var far := maxi(absi(d.x), absi(d.y))
		return "%s, %s" % [s.name, "%d tile%s %s on the map" % [far, "" if far == 1 else "s", _direction(d)] if far else "right here"]
	match h.tier_obstacle(skill):
		"needs a trainer":
			var s := _towns.teacher_of(skill, _tile_at())
			return " A master lives in %s." % tell.call(s) if s else " Nobody in this world teaches it."
		"needs a trial":
			var t: String = h.next_tier(skill).key
			var s := _book.dungeons.trial_site(skill, t, _tile_at())
			return " %s. Dungeon of %s." % ["Slay the last boss and meditate in its hall" if t == "legendary" else "Meditate in the hall of the last boss and beat its spirit", tell.call(s)] if s else " This world holds no trial for it."
	return ""


## Asks whether a formation is to be laid around the camp, when somebody could, and warns of what a night does not heal.
func _make_camp(sleep: Callable, sure: bool = false) -> void:
	var ill := Camp.ailing(party)
	if ill and not sure:
		_still()
		return _scroll.menu(null, " ".join(ill), [["Camp all the same", _make_camp.bind(sleep, true)], ["Not now", func() -> void: pass]])
	var by := Talismans.warden(party)
	if by == null:
		await sleep.call()
		return
	_still()
	_scroll.menu(null, "Make camp", [["In a formation, 1 of %d sets of stones" % Talismans.stones(party), func() -> void:
		party.fencing = true
		await sleep.call()], ["Without a formation", func() -> void:
		party.fencing = false
		await sleep.call()]])


func _sleep() -> void:
	_still()
	_busy = true
	_curtain.visible = true
	_curtain_text.text = "The party makes camp ..."
	_curtain.modulate.a = 0.0
	await create_tween().tween_property(_curtain, "modulate:a", 1.0, 0.4).finished
	var foes := []
	var hunted := false
	var early := false
	var trail := _hunters()
	var night: Camp = null
	if trail:                                               # they are there before anybody has eaten or lies down
		foes = trail
		hunted = true
		early = true
	else:
		night = Camp.new(party, minutes, _fed)
		night.fence()
	var place: float = world.f.wild_level[_tile()]
	var settled := _in_city() if land.depth else _site_here() != null and _site_here().stands()
	while foes.is_empty() and night.slept < Camp.HOURS:
		trail = _hunters()
		if trail:
			foes = trail
			hunted = true
			break
		if minutes >= _quiet and not (land.depth and settled):       # the cities in the mountains are guarded
			var close := _life.near(Camp.NEAR).filter(func(r: Array) -> bool: return r[1].trail > _life.time or not r[1].species.benign).map(func(r: Array) -> Life.Being: return r[1])
			if night.disturbed(place, _is_night(), not close.is_empty(), settled):
				var pack := close.filter(func(o: Life.Being) -> bool: return o.group == close[0].group) if close else _life.wanderers(_tile(), place, _is_night(), night.rng)
				foes = night.raid(pack, place)
				if foes:
					_quiet = minutes + Camp.AMBUSH_PAUSE * 60
					break
		await _hour("The party sleeps")
		night.hour(minutes)
	if night:
		if foes:
			night.ambush()
		else:
			night.wake(minutes)
		_fed = night.fed_hours
		for line: String in night.log:
			_say(line)
	_curtain.visible = false
	_busy = false
	_arrive()
	_heroes.refresh()
	if foes.is_empty():
		_measure()
		_save()
		return
	if early:
		_say("Nobody gets to sleep: the pack on the trail of the party finds the camp.")
	_begin_fight(foes, "To arms!" if early else ("Ambush in the night! " if _is_night() else "Ambush! ") + " ".join(night.log.slice(-2)), not early, night.barrier if night else 0)


## The pack on the trail of the party that is close enough to find a camp.
func _hunters() -> Array:
	_life.party = Vector2i(posmod(land.party.x, world.voxels()), land.party.y)
	for p: Array in _life.followers():
		if p[0] <= Camp.NEAR:
			return p[1].slice(0, Camp.MAX_PACK)
	return []


## Works on the minutes that have passed while nobody walks. True when it is time for a frame.
func _live_on(budget: int) -> bool:
	var until := Time.get_ticks_usec() + budget
	while Time.get_ticks_usec() < until and (_lived or _life.busy()):
		if not _life.busy():
			_lived -= 1
			_life.party = Vector2i(posmod(land.party.x, world.voxels()), land.party.y)
			_life.night = _is_night()
			_life.begin()
		_life.work(budget)
	return _lived > 0 or _life.busy()


## Dry ground near the middle of a tile.
func _dry_ground(tile: Vector2i) -> Vector2i:
	var c := tile * World.TILE + Vector2i.ONE * (World.TILE / 2)
	c = c / World.CELL * World.CELL + Vector2i.ONE * (World.CELL / 2)
	for r in range(0, World.TILE / 2, 3):
		for d: Vector2i in [Vector2i(0, 0), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, -1), Vector2i(1, -1), Vector2i(-1, 1)]:
			var col := land.column(c + d * r)
			if col and not col[0].wet[col[1]]:
				return c + d * r
	return c


## In the open before the inn of the place in a tile, or among its houses; dry ground where there is none.
func _street(tile: Vector2i) -> Vector2i:
	var site := world.layout.site_in(tile.y * world.w + tile.x)
	var from := _dry_ground(tile)
	if site == null or not site.stands():
		return from
	var houses := world.layout.of(site).filter(func(st: Layout.Structure) -> bool: return st.kind in [Layout.BUILDING, Layout.ENTRANCE] and st.level == 0)
	if houses.is_empty():
		return from
	var middle := Vector2.ZERO
	for st: Layout.Structure in houses:
		middle += Vector2(st.box.get_center()) / houses.size()
	var best: Layout.Structure = Records.smallest(houses, func(st: Layout.Structure) -> float:
		return -1.0 if st.role == "inn" else middle.distance_squared_to(st.box.get_center()))
	for r in range(4, 40):
		for d: Vector2i in [Vector2i(0, 1), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, -1)]:
			var at := best.box.get_center() + d * r
			var col := land.column(at)
			var st := _stands(at)
			if col and not col[0].wet[col[1]] and (st == null or st.kind == Layout.YARD):
				return at
	return from


## Keeps the place of the party, for when the game is left. This is no save to go back to: it always holds the present, and ends with the party.
func _save(at_stone: bool = false) -> void:
	_paused = 0.0
	if _slot == "":
		return
	Journeys.write(Journeys.stone(_slot) if at_stone else Journeys.here(_slot), _head(), {"rules": Journeys.RULES, "seed": world.seed_value, "side": world.w, "x": posmod(land.party.x, world.voxels()), "y": land.party.y,
		"start_x": _start.x, "start_y": _start.y, "minutes": minutes, "zoom": land.zoom, "heading": [_heading.x, _heading.y], "party": party.to_list(), "made": party.made, "works": _works, "raising": party.raising,
		"fed": _fed, "quiet": _quiet, "fights": _fights, "lost": _life.lost, "marks": _outside.marks(party.members), "cave_marks": _caves.marks(party.members), "gathered": land.gathered_places(), "noticed": land.found_places(), "towns": _towns.to_dict(),
		"edition": world.edition, "depth": land.depth, "dug": land.dug_places(), "mined": _mined.keys(), "piles": _piles.to_list(), "small": _small.gone.keys(), "fished": _fished,
		"light": [party.lit, party.lamp, party.fuel, party.fencing], "dungeons": _book.to_dict(), "below": _below.id if _below else -1, "quests": _quests.to_dict(), "knowing": true, "places": true, "stones": _stones.to_dict(), "atlas": _atlas.to_dict(), "guards": _guards.to_dict(), "keeps": _keeps.to_dict(), "reputation": _repute.to_dict(),
		"pouch": party.pouch.map(func(b: Hero) -> Dictionary: return b.to_dict()), "waiting": party.waiting.map(func(h: Hero) -> Dictionary: return h.to_dict())}.merged({"story": _tale.to_dict()} if _tale else {"trial": {"safe": world.trial.safe}} if world.trial else {}))


## What the main menu tells about this journey.
func _head() -> Dictionary:
	return {"rules": Journeys.RULES, "played": Time.get_unix_time_from_system(), "names": party.members.map(func(h: Hero) -> String: return h.name),
		"looks": party.members.map(func(h: Hero) -> String: return h.look()), "level": party.level(), "minutes": minutes, "world": world.seed_value, "side": world.w,
		"place": _below.name + ", below the ground" if _below else _in_words(_name_here()), "story": Story.TITLE if _tale else TestWorld.TITLE if world.trial else ""}


## The player saves, or the party sets out.
func _save_at_stone() -> void:
	_save(true)
	_save()


func _drop_pause() -> void:
	Journeys.drop_here(_slot)


## What the journey that is open goes on with.
func _load() -> Dictionary:
	return Journeys.read(_slot)


func _notification(what: int) -> void:
	if what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT, NOTIFICATION_WM_CLOSE_REQUEST]:
		_held.clear()
		_finger = null
		if world and not _busy and _fight.battle == null:
			_save()


# --------------------------------------------------------- walking ----
## The sign a key writes; none for Enter, F1 and the like.
func _sign_of(event: InputEvent) -> String:
	return char(event.unicode) if event.unicode else ""


func _unhandled_key_input(event: InputEvent) -> void:
	var key: int = event.physical_keycode if event.physical_keycode else event.keycode
	if not event.pressed:
		_held.erase(key)
		_crawl.let_go(key)
		_eye.let_go(key)
		return
	if map.choosing and not _scroll.visible:
		var way: Vector2i = KEYS.get(key, Vector2i.ZERO)
		if way != Vector2i.ZERO:
			_next_start(1 if way.x + way.y > 0 else -1)
		elif event.keycode in [KEY_ENTER, KEY_KP_ENTER, KEY_SPACE] and not event.echo:
			_tell_start()
		elif _sign_of(event) in ["+", "=", "-"]:
			_zoom(-1 if _sign_of(event) == "-" else 1)
		elif event.keycode == KEY_ESCAPE:
			_go_menu()
		return
	if _busy or _heroes.is_open() or _service.visible or _craft.visible or _fish.visible or _fight.battle or _scroll.visible:
		if event.keycode == KEY_ESCAPE:
			_stop = true
		return
	if _delve:
		_below_key(key, event)
		return
	if _eye.visible and not map.visible and _eye.key(key, event.echo):
		_goal = null
		_work = Callable()
		_prey = null
		return
	if KEYS.has(key):
		_goal = null
		_work = Callable()
		_prey = null
		if not event.echo:
			_held[key] = true
			if _taps.size() < 4:
				_taps.append(KEYS[key])
		return
	var sign := _sign_of(event)
	if event.echo and sign not in ["+", "-"]:
		return
	if event.keycode == KEY_M or (event.keycode == KEY_ESCAPE and map.visible):
		_toggle_map()
	elif sign in ["+", "="] or event.keycode == KEY_KP_ADD:
		_zoom(1)
	elif sign == "-" or event.keycode == KEY_KP_SUBTRACT:
		_zoom(-1)
	elif event.keycode == KEY_L:
		_look()
	elif event.keycode == KEY_Z:
		_toggle_danger()
	elif event.keycode == KEY_U and not map.visible:
		_toggle_eye()
	elif event.keycode == KEY_C:
		_open_sheet(_heroes.at)
	elif event.keycode >= KEY_1 and event.keycode <= KEY_6 and event.keycode - KEY_1 < party.members.size():
		_open_sheet(event.keycode - KEY_1)
	elif event.keycode == KEY_V and not map.visible:
		_still()
		_heroes.open_growth()
	elif event.keycode == KEY_R:
		_camp()
	elif sign == ".":
		_bide()
	elif event.keycode == KEY_F:
		_attack()
	elif event.keycode == KEY_G:
		_gather_near()
	elif event.keycode == KEY_I:
		_fish_near()
	elif event.keycode == KEY_E:
		_search()
	elif event.keycode == KEY_B:
		_mine_here()
	elif event.keycode == KEY_P:
		_take_near()
	elif event.keycode in [KEY_T, KEY_ENTER, KEY_KP_ENTER] and map.visible:
		_ask_journey()
	elif event.keycode == KEY_T:
		_visit()
	elif event.keycode == KEY_J and not map.visible:
		_open_bench()
	elif event.keycode == KEY_Q:
		_show_quests()
	elif event.keycode == KEY_F5:
		_save_here()
	elif event.keycode == KEY_F9:
		_show_sights()
	elif event.keycode == KEY_O:
		_show_reputation()
	elif event.keycode == KEY_Y:
		_sounds.page()
	elif event.keycode == KEY_K:
		_show_beasts()
	elif event.keycode in [KEY_ENTER, KEY_KP_ENTER] and _stair_site and not map.visible:
		_ask_stair(_stair_site)
	elif event.keycode in [KEY_ENTER, KEY_KP_ENTER] and _mouth != null and not map.visible:
		_use_mouth(_mouth)
	elif event.keycode in [KEY_ENTER, KEY_KP_ENTER] and _stone and not map.visible:
		_open_stone(_stone)
	elif event.keycode == KEY_0 and not map.visible:
		_cave_light()
	elif event.keycode == KEY_X and not map.visible:
		_menu(land.get_viewport_rect().size / 2)
	elif event.keycode in [KEY_H, KEY_F1] or sign == "?":
		_help()
	elif event.keycode == KEY_N:
		_go_menu("new")
	elif event.keycode == KEY_ESCAPE:
		_go_menu()


func _unhandled_input(event: InputEvent) -> void:
	if _busy or map.visible or _heroes.is_open() or _service.visible or _craft.visible or _fish.visible or _fight.battle or _scroll.visible or _delve:
		return
	if event is InputEventMouseButton:                      # touches arrive as mouse events too
		if event.button_index == MOUSE_BUTTON_LEFT:
			if event.pressed:
				_still()
				_down = true
				_hint.show_sign(_deed(_column_at(event.position)), event.position, event.device == InputEvent.DEVICE_ID_EMULATION)
				_scroll.hold(event.position, func(at: Vector2) -> void:
					if _down and _finger == null:
						_menu(at))
			else:
				_scroll.let_go()
				var tapped := _down and _finger == null
				_finger = null
				_down = false
				_hint.show_sign("", event.position, false)
				if tapped:
					_tap(_column_at(event.position))
		elif event.pressed and event.button_index == MOUSE_BUTTON_RIGHT:
			_menu(event.position)
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_UP:
			_zoom(1)
		elif event.pressed and event.button_index == MOUSE_BUTTON_WHEEL_DOWN:
			_zoom(-1)
	elif event is InputEventMouseMotion:
		if _down and (_finger != null or _scroll.moved(event.position)):
			_finger = event.position
		var by_touch: bool = event.device == InputEvent.DEVICE_ID_EMULATION
		_hint.show_sign(("walk" if _finger != null else _deed(_column_at(event.position))) if _down or not by_touch else "", event.position, by_touch)


## The column of the world under a place on the screen.
func _column_at(at: Vector2) -> Vector2i:
	if _eye.visible:
		return _eye.column_at(at)
	if land.slant:
		return land.column_at(at)
	return Vector2i(((at - land.get_viewport_rect().size / 2) / land.zoom + Vector2(land.party)).round())


## From the party to a creature, the short way around the planet.
func _gap(b: Life.Being) -> Vector2i:
	return Vector2i(posmod(b.x - land.party.x + world.voxels() / 2, world.voxels()) - world.voxels() / 2, b.y - land.party.y)


## Near enough to inspect?
func _close(gap: Vector2i, b: Life.Being = null) -> bool:
	return maxi(absi(gap.x), absi(gap.y)) <= Lore.reach(_scout(b))


func _facts(b: Life.Being) -> Dictionary:
	return Lore.facts(_scout(b), b.species.key, [b.species.kind], _close(_gap(b), b))


## What a tap on a column does: a sign of ``HintView``.
func _deed(to: Vector2i) -> String:
	if to == land.party:
		var here := _stands(to)
		if _stair_site or _mouth != null:
			return "down" if land.depth == 0 or _stair_site else "up"
		if _stone:
			return "enter"
		return _way_sign(here) if _serves(here) or _leads(here) else "take" if _piles.here(_spot(to)) else "mine" if _seam_at(to) else "inspect"
	if _blank(to):
		return "walk"
	var b := _being_near(to)
	if b:
		return "attack" if b.species.temper == "hostile" or _life.attacks(b) else "inspect" if _close(_gap(b), b) else "look"
	var col := land.column(to)
	var st := _stands(to)
	if not col.is_empty() and land.is_solid(to):
		return "mine"
	var p: Variant = _plant_at(to)                          # trees are only felled from the menu, and what is farther away is a place to walk to
	var gather := p != null and Gather.use(p) in ["herb", "food"] and _far(to) <= Gather.RADIUS
	if not col.is_empty() and col[0].wet[col[1]] and not col[0].over[col[1]]:
		if gather:
			return "gather"
		if Fishing.rod(party):
			return "fish"
	if col.is_empty() or col[0].bars(col[1]) or (st and st.kind == Layout.WALL and not st.ruined):
		return "no"
	if _serves(st) or _leads(st):
		return _way_sign(st)
	if _stair_near(to):
		return "down"
	if _mouth_near(to) != null:
		return "up" if land.depth else "down"
	if land.depth == 0 and _stones.near(to, 1):
		return "enter"
	if _piles.here(_spot(to)):
		return "take"
	if _seam_at(to):
		return "mine"
	return "gather" if gather else "attack" if _small_at(to) else "walk"


func _way_sign(st: Layout.Structure) -> String:
	return ("up" if land.depth else "down") if _leads(st) else "enter"


func _plant_at(at: Vector2i) -> Variant:
	return land.plant_at(at)


## Whether a herb or something to eat grows on a column.
func _reaps(at: Vector2i) -> bool:
	var p: Variant = _plant_at(at)
	return p != null and Gather.use(p) in ["herb", "food"] and _being_near(at) == null


# ------------------------------------------------------ small animals ----
## The mice, birds or butterflies about a column, as far as the party sees them, or null.
func _small_at(at: Vector2i) -> SmallLife.Group:
	var g := _small.near(at, 1)
	return g if g and _small.gap(land.party, g).length() <= land.clear else null


func _go_strike(g: SmallLife.Group) -> void:
	_goal = land.party + _small.gap(land.party, g)
	_deed_sign = "attack"
	_entering = false
	_work_reach = 1
	_work = _strike.bind(g)


## One stroke, without a fight: they are hit, or they get away.
func _strike(g: SmallLife.Group) -> void:
	if _busy:
		return
	if g not in _small.groups.values():                      # night has fallen meanwhile, or it is morning
		return _say("The %s are gone." % g.kind.many)
	var way := _small.gap(land.party, g)
	if way:
		_heading = way
	if (way.x - way.y if land.slant else way.x) != 0:
		land.facing = signi(way.x - way.y if land.slant else way.x)
	var done := _small.strike(party, g, minutes)
	Sounds.play("swing_dagger", 0.6)
	if done.hits:
		Sounds.play("knock", 0.4, 1.4, 0.1)
	if g.kind.has("sound") and done.hits < g.many:
		Sounds.play(g.kind.sound, 0.5, 1.2, 0.15)
	_quests.gathered(done.items)
	_lay_down(done.items)
	_say(done.text)
	_pass(1)
	_arrive()
	_heroes.refresh()
	_save()


func _far(to: Vector2i) -> int:
	return maxi(absi(to.x - land.party.x), absi(to.y - land.party.y))


# ------------------------------------------------- what the land gives ----
## Goes to a plant and takes what it gives.
func _go_gather(to: Vector2i) -> void:
	var p: Variant = _plant_at(to)
	if p == null:
		return
	_goal = to
	_deed_sign = "gather"
	_entering = false
	var col := land.column(to)
	_work_reach = Gather.RADIUS if Gather.use(p) == "herb" else 2 if col[0].wet[col[1]] else 1
	_work = _gather.bind(to)


## The best herbalist of the party looks around for plants that do not show by themselves. ``search``: on hands and knees.
func _look_for_plants(search: bool = false) -> void:
	var h := Herbs.eye(party)
	if h == null or _quests == null:
		return
	var wanted := _quests.open.map(func(q: QuestBook.Quest) -> String: return q.goods if q.kind == "plants" else "")
	var seen := land.hidden_near(mini(int(_sight()), Herbs.reach(h, search or not wanted.all(func(k: String) -> bool: return k == "")))).filter(func(t: Array) -> bool:
		return Herbs.notices(h, t[1], _on_map(t[0]), _far(t[0]), world.seed_value, search, t[1].gives != "" and t[1].gives in wanted))
	if seen.is_empty():
		return
	land.reveal(seen.map(func(t: Array) -> Vector2i: return t[0]))
	var kinds := {}
	for t: Array in Records.ordered(seen, func(t: Array) -> int: return _far(t[0])):
		if not kinds.has(t[1].key):
			kinds[t[1].key] = t
	for t: Array in kinds.values():
		var improved := Herbs.teach(h, t[1].key, Herbs.sort_of(t[1]), Rules.item(t[1].gives).level if t[1].gives else 1, Herbs.NOTICED)
		if t[1].gives and not search:
			_say("%s notices %s %s." % [h.name, Words.a(t[1].key.replace("_", " ")), _where(t[0] - land.party)])
		if improved:
			_say("%s improves in Herbalism." % h.name)


## [place, plant] with a use within some columns of the party, the nearest first.
func _plants_near(r: int) -> Array:
	var out := []
	for dy in range(-r, r + 1):
		for dx in range(-r, r + 1):
			var p: Variant = _plant_at(land.party + Vector2i(dx, dy))
			if p != null and Gather.use(p):
				out.append([land.party + Vector2i(dx, dy), p])
	return Records.ordered(out, func(t: Array) -> int: return (t[0] - land.party).length_squared())


func _gather(to: Vector2i) -> void:
	var p: Variant = _plant_at(to)
	if p == null or _busy:
		return
	var take := {}
	match Gather.use(p):
		"": return _say("The %s is of no use to the party." % p.key.replace("_", " "))
		"wood": take = Gather.fell(party, _on_map(to), p, world.seed_value)
		"food": take = Gather.forage(party, _on_map(to))
		"herb":
			var plants := [[_on_map(to), p]]
			for t: Array in _plants_near(Gather.RADIUS):
				if t[0] != to and Gather.use(t[1]) == "herb":
					plants.append([_on_map(t[0]), t[1]])
			take = Gather.pick(party, plants, world.f.wild_level[_tile()], world.seed_value, minutes)
	land.gather(take.used)
	Sounds.play("gather")
	_quests.gathered(take.items)
	_note_finds(take.items, Atlas.PLANT)
	_lay_down(take.items)
	if take.minutes:
		_pass(take.minutes)
		_arrive()                                            # the clock
		_heroes.refresh()
		_save()
	_say(take.text)


## The party writes on its map where it has gathered or dug up something of value.
func _note_finds(items: Array, kind: int) -> void:
	for t: Array in items:
		if t[0].kind == "material" and t[0].family in ["herb", "ore", "gem"]:
			_atlas.note(_map_spot(), Atlas.OWN, "%s %s" % [t[0].name.to_lower(), "gathered" if kind == Atlas.PLANT else "found"], kind)


## Where the party is on the map, in tiles.
func _map_spot() -> Vector2:
	return Vector2(_on_map(land.party)) / World.TILE


# ---------------------------------------------------------------- fishing ----
## What kind of water a column holds, see ``Fishing.water``; "" for what cannot be fished in.
func _water_at(at: Vector2i) -> String:
	var col := land.column(at)
	return "" if col.is_empty() else Fishing.water(world, col[0], col[1])


## Goes to the bank and casts from there.
func _go_fish(to: Vector2i) -> void:
	_goal = to
	_entering = false
	_work_reach = Fishing.REACH
	_work = _open_fishing.bind(to)
	_deed_sign = "fish"


## Fishes in the nearest water within some steps.
func _fish_near() -> void:
	if _busy or map.visible:
		return
	_still()
	for r in range(1, 9):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1):
				if maxi(absi(x), absi(y)) == r and _water_at(land.party + Vector2i(x, y)):
					return _go_fish(land.party + Vector2i(x, y))
	_say("There is no water near by to fish in.")


func _open_fishing(to: Vector2i) -> void:
	if _busy or Fishing.anglers(party).is_empty():
		return
	_fishing = [to, Fishing.patch(_on_map(to), land.depth)]
	if to != land.party:
		_heading = (to - land.party).sign()
		land.facing = signi(to.x - land.party.x) if to.x != land.party.x else land.facing
	_fish.begin(party, _waters())


## What ``FishView`` has to know of the place.
func _waters() -> Dictionary:
	var tile := _tile()
	return {"water": _water_at(_fishing[0]), "level": world.f.wild_level[tile], "warmth": world.f.temperature[tile], "night": _is_night(), "missed": Fishing.missed(_fished.get(_fishing[1], []), minutes)}


func _cast_line(who: Hero, bait: Dictionary) -> void:
	if _hunters():
		_fish.break_off()
		return _say("Not now: the party is being hunted.")
	_works += 1
	var rng := world.rng(["fish", _fishing[1], minutes, _works])
	_fish.place = _waters()
	var p := _fish.place
	var f := Fishing.cast(who, bait, Fishing.shoal(p.water, p.level, p.warmth, p.night, bait), p.missed, rng, p)
	var rod := Fishing.rod(party)
	if f and not bait.get("lasts", false):
		Fishing.use_up(party, bait)
	_pass(Fishing.MINUTES)
	_arrive()                                                # the clock
	if f:
		_fish.bites(f, Fishing.Struggle.new(who, f, rod, bait, rng))
	else:
		_fish.nothing("Twenty minutes go by, and nothing touches the hook. The bait is still there.")
	_save()


func _land_fish(who: Hero, f: Dictionary) -> void:
	_works += 1
	var take := Fishing.land(who, party, f, world.rng(["land", minutes, _works]))
	_fished[_fishing[1]] = [Fishing.missed(_fished.get(_fishing[1], []), minutes) + 1, minutes]
	_quests.gathered(take.items)
	_lay_down(take.items)
	Sounds.play("take")
	Sounds.play("secret", 0.6)
	_end_fishing(take.text)


func _lose_fish(who: Hero, f: Dictionary, bait: Dictionary) -> void:
	_works += 1
	_end_fishing(Fishing.lose(who, party, f, bait, world.rng(["lose", minutes, _works])))


func _end_fishing(text: String) -> void:
	_heroes.refresh()
	_save()
	_say(text)
	_fish._finish(text)


func _clean_fish(key: String) -> void:
	var text := Fishing.clean(party, key)
	if text:
		Sounds.play("cut", 0.5)
		_pass(5)
		_arrive()
		_heroes.refresh()
		_save()
		_say(text)
	_fish.say(text if text else "The packs are full.")
	_fish.show_page()


# ---------------------------------------------- ore, and what lies about ----
func _spot(at: Vector2i) -> Vector3i:
	if _delve:                                               # every floor of every dungeon has its own number
		return Vector3i(_delve.pos.x, _delve.pos.y, 100 * (_below.id + 1) + _delve.depth)
	return Vector3i(posmod(at.x, world.voxels()), at.y, land.depth)


## Shows what is known of ore and of things on the ground.
func _show_finds() -> void:
	_piles.clear_old(minutes)
	land.piles = _piles.places()
	land.signs = _seams.keys().filter(_tells).map(func(id: String) -> Vector2i: return _seams[id])
	land.doubts = _seams.keys().filter(func(id: String) -> bool: return not _tells(id)).map(func(id: String) -> Vector2i: return _seams[id])


## Does the party know what ore a seam holds?
func _tells(id: String) -> bool:
	return Ores.known(party, id.get_slice(" ", 2), _quests.shown() if _quests else [])


## The name of rock or soil, or only what it looks like.
func _rock(what: String) -> String:
	return Ores.called(party, what, _quests.shown() if _quests else [])


## What no pack had room for stays where the party is.
func _lay_down(items: Array) -> void:
	for t: Array in items:
		if t[2] == null:
			_piles.lay(_spot(land.party), t[0].key, t[1], minutes)
	_show_finds()


## The id of a known seam in the patch of a column, or "".
func _seam_at(at: Vector2i) -> String:
	if land.depth or _seams.is_empty():
		return ""
	var patch := Vector2i(posmod(at.x, world.voxels()), at.y) / Veins.PATCH
	for id: String in _seams:
		if Vector2i(posmod(_seams[id].x, world.voxels()), _seams[id].y) / Veins.PATCH == patch:
			return id
	return ""


## Goes to a place and digs there: into the rock beside the party below the ground, for ore under its feet on the open land.
func _go_mine(to: Vector2i) -> void:
	_goal = to
	_entering = false
	_work_reach = 1 if land.depth else 0
	_work = _mine.bind(to)
	_deed_sign = "mine"


func _mine(to: Vector2i) -> void:
	if _busy:
		return
	var take := {}
	if land.depth:
		if not land.is_solid(to):
			return
		var col := land.column(to)
		take = Gather.dig_wall(party, col[0].top[col[1]], _on_map(to), world.seed_value, minutes, _quests.shown())
		if take.minutes:
			land.dig(to)
			Sounds.play("dig")
	else:
		var st := _stands(land.party)
		if st and st.kind != Layout.FIELD:
			return _say("Nobody digs inside a building or in the street.")
		take = Gather.mine(party, world.veins().seams(_on_map(land.party), Gather.reach(party), 0, _mined, land.ground_of), world.seed_value, minutes, _quests.shown())
		for id: String in take.used:
			_mined[id] = true
			_seams.erase(id)
	if land.depth == 0:
		Sounds.play("dig")
	_quests.gathered(take.items)
	_note_finds(take.items, Atlas.ORE)
	_lay_down(take.items)
	_pass(take.minutes if take.minutes else 5)
	_arrive()
	_heroes.refresh()
	_save()
	_say(take.text)


## Digs where the party stands, or below the ground the way it looks.
func _mine_here() -> void:
	if _busy or map.visible:
		return
	_still()
	if land.depth == 0:
		return _mine(land.party)
	for d: Vector2i in [Vector2i(land.facing, 0), Vector2i(0, -1), Vector2i(0, 1), Vector2i(-land.facing, 0), Vector2i(1, -1), Vector2i(-1, -1), Vector2i(1, 1), Vector2i(-1, 1)]:
		if land.is_solid(land.party + d):
			return _mine(land.party + d)
	_say("There is no rock within reach.")


func _go_take(to: Vector2i) -> void:
	_goal = to
	_entering = false
	_work_reach = 1
	_work = _take.bind(to)
	_deed_sign = "take"


func _take(to: Vector2i) -> void:
	Sounds.play("take")
	_say(_piles.take(party, _spot(to), minutes))
	_show_finds()
	_pass(1)
	_arrive()
	_heroes.refresh()
	_save()


## Takes what lies nearest within a few steps.
func _take_near() -> void:
	if _busy or map.visible:
		return
	_still()
	for r in range(6):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1):
				if maxi(absi(x), absi(y)) == r and _piles.here(_spot(land.party + Vector2i(x, y))):
					return _go_take(land.party + Vector2i(x, y))
	_say("Nothing lies here.")


## A column as the map counts it, whatever lap around the planet the party is on.
func _on_map(at: Vector2i) -> Vector2i:
	return Vector2i(posmod(at.x, world.voxels()), at.y)


## Takes what is nearest: herbs within a few steps, then food, then a tree next to the party.
func _gather_near() -> void:
	if _busy or map.visible:
		return
	_still()
	var near := _plants_near(Gather.RADIUS)
	for want: Array in [["herb", Gather.RADIUS], ["food", Gather.RADIUS], ["wood", 1]]:
		for t: Array in near:
			if Gather.use(t[1]) == want[0] and _far(t[0]) <= want[1]:
				return _go_gather(t[0])
	_say("The party sees nothing here that could be gathered. E searches the ground, and Herbalism finds more.")


## Ten minutes on hands and knees: what grows around that is of use, and who has passed.
func _search() -> void:
	if _busy or map.visible:
		return
	_still()
	_pass(SEARCH_MINUTES)
	_arrive()
	_look_for_plants(true)
	var found := {}
	for t: Array in _plants_near(SEARCH_RADIUS):
		var gives: String = t[1].gives if t[1].gives else "supplies"
		if gives != "wood" and not found.has(gives):
			found[gives] = t
	var tracks := _tracks()
	if tracks:
		_say(tracks)
	for gives: String in found.keys().slice(0, 4):
		var t: Array = found[gives]
		_say("%s grows %s: %s." % [Words.upper(t[1].key.replace("_", " ")), _where(t[0] - land.party), "food" if gives == "supplies" else Rules.item(gives).name])
	var ores := {}
	var lessons := []                                       # what is found anew and known teaches the best miner
	if land.depth == 0:
		for q: Veins.Seam in world.veins().seams(_on_map(land.party), Gather.reach(party), 2, _mined, land.ground_of):
			var fresh := not _seams.has(q.id())
			_seams[q.id()] = land.party + q.way
			if fresh and not ores.has(q.mineral) and _tells(q.id()):
				lessons.append(q.mineral)
			_atlas.see(land.party + q.way, 3)                   # who follows the signs has been there
			if not ores.has(q.mineral):
				ores[q.mineral] = q
		var looks := []
		var told := 0
		for q: Veins.Seam in ores.values():
			var deep := "%d levels down." % q.depth if q.depth > 1 else "close to the surface."
			if told == 5:
				break
			if _tells(q.id()):
				_say("Signs of %s %s, %s" % [Gather.signs_of(q.mineral), _where(q.way), deep])
			elif Ores.look(q.mineral) in looks:
				continue
			else:
				looks.append(Ores.look(q.mineral))
				_say("%s %s, %s" % [Words.upper(looks[-1]), _where(q.way), deep])
			told += 1
		if looks:
			_say("Nobody in the party can tell what %s. Digging there may show it; Mining tells it at sight." % ("that is" if looks.size() == 1 else "these are"))
		var miner := Gather.best(party, Ores.SKILL)
		for m: String in lessons:
			if Ores.teach(miner, m, Ores.SEEN):
				_say("%s improves in Mining." % miner.name)
	_show_finds()
	if found.is_empty() and tracks == "" and ores.is_empty():
		_say("The party searches the ground and finds nothing of value.")


static func _where(d: Vector2i) -> String:
	var n := maxi(absi(d.x), absi(d.y))
	return "right here" if n == 0 else "%d step%s %s" % [n, "" if n == 1 else "s", _direction(d)]


func _tap(to: Vector2i) -> void:
	match _deed(to):
		"walk":
			_walk_to(to)
		"attack":
			_prey = _being_near(to)
			if _prey == null:
				_go_strike(_small_at(to))
		"gather": _go_gather(to)
		"enter", "up", "down":
			var under := _stair_site if to == land.party else _stair_near(to)
			if under and not (_serves(_stands(to)) or _leads(_stands(to))):
				_go_stair(under)
			elif not under and _mouth_near(to) != null:
				_go_mouth(_mouth_near(to))
			elif not (_serves(_stands(to)) or _leads(_stands(to))) and land.depth == 0 and _stones.near(to, 1 if to != land.party else Waystones.REACH):
				_go_stone(_stones.near(to, 1 if to != land.party else Waystones.REACH))
			else:
				_go_in(_stands(to))
		"mine": _go_mine(to)
		"take": _go_take(to)
		"fish": _go_fish(to)
		"no":
			var there := land.column(to)
			_say("The party cannot go there. With a fishing rod from a general store it could fish." + _crossing_near(to) if there and there[0].wet[there[1]] else "The party cannot go there.")
		_:
			if to == land.party:
				_look()
			else:
				_tell_being(_being_near(to))


func _walk_to(to: Vector2i) -> void:
	_goal = to
	_work = Callable()
	_entering = false


## The next step towards a goal: over a bridge or a ford where a river lies between.
func _toward(to: Vector2i) -> Vector2i:
	if _seeking == to and not _all_known():
		return Vector2i.ZERO
	if _via_to != to:
		_via.clear()
		_via_to = null
	while _via and _far(Vector2i(_via[0].x, _via[0].y)) <= _via[0].z:
		_via.pop_front()
	while _via:
		var next := Vector2i(_via[0].x, _via[0].y)
		for k in range(3):                                   # the land up to there has to be known, also beyond the edge of the screen
			land.ground(LandView.chunk_of(land.party + (next - land.party) * k / 2))
		var d := _lead(next, _via[0].z)
		if _led:
			return d
		_via.pop_front()                                     # a house or a pond lies there: on to the next place
	var step := _lead(to, _work_reach if _work.is_valid() else 0)
	if not _led and _walled and land.depth == 0:             # a way around may lie beyond what is seen
		if not _all_known():
			if _seeking != to:
				_say("The party looks for a way around the cliff.")
			_seeking = to
			_route.clear()
			return Vector2i.ZERO
	if _led or land.depth or _via_to == to or _crossings == null or not (_open(to) or _work.is_valid()):
		return step
	_via_to = to
	var way := _crossings.way(land.party, to)
	if way.is_empty() or (way.over.is_empty() and world.cliffs and world.cliffs.rough(to)):      # a ledge that nobody reaches on foot: to its foot, then
		return step
	_via = way.places
	var c: Crossings.Crossing = way.over[0] if way.over else null
	_say("The way there leads around, about %d steps." % way.steps if c == null else "A river lies between. The party makes for %s, about %d steps %s." % [c.called(), way.steps, _direction(Vector2i(c.at) - land.party)])
	return _toward(to)


## Works out the land around the party as far as ``_lead`` looks, a little each time, and tells whether it is all there.
func _all_known() -> bool:
	var from := LandView.chunk_of(land.party - Vector2i.ONE * 64)
	var last := LandView.chunk_of(land.party + Vector2i.ONE * 64)
	for y in range(maxi(0, from.y), mini(world.h * 16 - 1, last.y) + 1):
		for x in range(from.x, last.x + 1):
			if not land.has_ground(Vector2i(x, y)):
				land.prepare(Vector2i(x, y), 30000)
				return false
	return true


## The next step towards a column: straight on where nothing bars the way, else around it as far as the land is known. ``reach``: how near is
## near enough. ``_led`` tells whether the way ends there, and not just as near to it as one can come.
func _lead(to: Vector2i, reach: int) -> Vector2i:
	if _route and _route_to == to and _route[0] == land.party:
		_route.pop_front()
		if _route:
			return _route[0] - land.party
	_led = true
	_route.clear()
	var at := land.party
	var clear := true
	while at != to and clear:
		var next := at + (to - at).sign()
		clear = (next == to or _open(next)) and not _cliff(at, next)
		at = next
	if clear:
		return (to - land.party).sign()
	_led = false
	_walled = false
	var from := {land.party: land.party}
	var line: Array[Vector2i] = [land.party]
	var near := land.party
	var k := 0
	while k < line.size() and line.size() < 17000:
		at = line[k]
		k += 1
		if (at - to).length_squared() < (near - to).length_squared():
			near = at
		if maxi(absi(at.x - to.x), absi(at.y - to.y)) <= reach and (reach > 1 or not _cliff(at, to)):
			near = at
			_led = true
			break
		for d: Vector2i in [Vector2i(1, 0), Vector2i(-1, 0), Vector2i(0, 1), Vector2i(0, -1), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(1, -1), Vector2i(-1, -1)]:
			var next := at + d
			if not from.has(next) and _far(next) <= 64 and _open(next):
				if _cliff(at, next):
					_walled = true
					continue
				from[next] = at
				line.append(next)
	if near == land.party:
		return (to - land.party).sign()
	while near != land.party:
		_route.push_front(near)
		near = from[near]
	_route_to = to
	return _route[0] - land.party


## Whether the party can stand on a column, as far as it is known.
func _open(at: Vector2i) -> bool:
	if not land.has_ground(LandView.chunk_of(at)):
		return false
	var col := land.column(at)
	if col[0].bars(col[1]) or land.is_solid(at):
		return false
	var st := _stands(at) if land.depth > 0 or world.layout.sites_on(_on_map(at) / Ground.S) else null
	return not Layout.solid(st)


## The levels a cliff rises from a column to the next, below 0 where it falls; 0 where one can walk.
func _cliff(a: Vector2i, b: Vector2i) -> int:
	if world.cliffs == null or land.depth > 0:
		return 0
	var from := land.column(a)
	var to := land.column(b)
	return 0 if from.is_empty() or to.is_empty() else Ground.cliff(from[0], from[1], to[0], to[1])


## The column before the door of a house, on the lap around the planet the party is on.
func _door(st: Layout.Structure) -> Vector2i:
	return Vector2i(st.door.x + roundi(float(land.party.x - st.door.x) / world.voxels()) * world.voxels(), st.door.y)


## Out of a house the party cannot be in: after a journey, an array stone or a save from before houses were solid.
func _out_of_houses() -> void:
	if not Layout.solid(_stands(land.party)):
		return
	for r in range(1, 40):
		for y in range(-r, r + 1):
			for x in range(-r, r + 1):
				var at := land.party + Vector2i(x, y)
				if maxi(absi(x), absi(y)) == r and not land.column(at).is_empty() and _open(at):
					land.party = at
					return


## What can be done with what lies under a place on the screen.
func _menu(at: Vector2) -> void:
	if _busy or map.visible or _fight.battle:
		return
	_still()
	_hint.show_sign("", at, false)
	var to := _column_at(at)
	var here := to == land.party
	if _blank(to):
		return _scroll.menu(at, "Unknown land", [["Walk here", _walk_to.bind(to)], ["Map", _toggle_map], ["Help", _help]])
	var b: Life.Being = null if here else _being_near(to)
	var st := _stands(to)
	var close := _close(to - land.party)
	var entries := []
	var title := "The party"
	if b:
		title = Words.upper(Lore.called(b))
		entries.append(["%s: %s" % ["Inspect" if _close(_gap(b), b) else "Look", _scout(b).name], _tell_being.bind(b)])
		entries.append(["Attack", func() -> void: _prey = b])
	elif not here:
		title = _short_name(to, st)
	var little := _small_at(to) if b == null and land.depth == 0 else null
	if little:
		if not here:
			title = Words.upper(SmallLife.words(little))
		entries.append(["Attack", _go_strike.bind(little)])
	if (_serves(st) or _leads(st)) and not b:
		entries.push_front(["%s %s" % ["Take" if _leads(st) and land.depth else "Enter", _door_name(st)], _go_in.bind(st)])
	var under: Records.Site = null if b else _stair_near(to)
	if under:
		entries.push_front(["Go down into the dungeon", _go_stair.bind(under)])
	var hole: Variant = null if b or under else _mouth_near(to)
	if hole != null:
		entries.push_front(["Up to the light" if land.depth else "Go into the cave", _go_mouth.bind(hole)])
	if here and (land.sight if land.depth else float(_darkness())):
		entries.append(["Put out the light" if party.lit else "Kindle a light", _cave_light])
	var stone: Waystones.Stone = null if b or land.depth else _stones.near(to, 60 if here else 1)
	if stone:
		entries.push_front(["Lay hands on the array stone" if stone == _stone else "Go to the array stone", _go_stone.bind(stone)])
	if not here:
		if _far(to) == 1 and _open(to) and _cliff(land.party, to):
			entries.push_front(["Climb %s here" % ("up" if _cliff(land.party, to) > 0 else "down"), _ask_climb.bind(to)])
		entries.append(["Walk here", _walk_to.bind(to)])
	var p: Variant = null if b else _plant_at(to)
	if p != null and Gather.use(p):
		var name_: String = p.key.replace("_", " ")
		entries.push_front([{"herb": "Gather the %s", "food": "Gather food: %s", "wood": "Fell the %s"}[Gather.use(p)] % name_, _go_gather.bind(to)])
	if not b and _piles.here(_spot(to)):
		entries.push_front(["Take what lies here", _go_take.bind(to)])
	if not b and (land.is_solid(to) or _seam_at(to)):
		entries.push_front(["Dig here", _go_mine.bind(to)])
	if not b and not here and _water_at(to):
		entries.push_front(["Fish here", _go_fish.bind(to)])
	if not b:
		entries.append(["Inspect" if close else "Look", func() -> void: _scroll.tell(_name_here() if here else title, _tell_ground(to, close))])
	if st:
		entries.append(["About %s" % st.site.name, func() -> void: _scroll.tell(st.site.name, [_about(st), _story(st.site)])])
	if here:
		entries += [["Gather nearby", _gather_near], ["Go fishing", _fish_near], ["Search the ground", _search], ["Dig for ore", _mine_here], ["Look around", _look], ["Go to the inn and shops", _visit], ["Workbench", _open_bench], ["Quests", _show_quests], ["Reputation", _show_reputation], ["Bonds", _show_beasts], ["Camp for the night", _camp], ["Wait a while", _bide], ["Heroes", func() -> void: _open_sheet(_heroes.at)]]
	entries += [["Map", _toggle_map], ["Help", _help]]
	_scroll.menu(at, title, entries)


## The creature whose picture covers a column.
func _being_near(at: Vector2i) -> Life.Being:
	for d: Vector2i in [Vector2i(0, 0), Vector2i(0, 1), Vector2i(1, 0), Vector2i(-1, 0), Vector2i(1, 1), Vector2i(-1, 1), Vector2i(0, -1)]:
		var b := _being_at(at + d)
		if b and _in_sight(b):
			return b
	return null


func _short_name(at: Vector2i, st: Layout.Structure) -> String:
	if st:
		return CreationView._upper(st.label)
	var col := land.column(at)
	if col and land.is_solid(at):
		return "Rock: " + _rock(col[0].top[col[1]])
	if col.is_empty():
		return "The edge of the world"
	var p: Variant = _plant_at(at)
	if _bridge_at(at):
		return Words.upper(_bridge_at(at).called())
	return _water_name(col[0], col[1]) if p == null and col[0].wet[col[1]] else CreationView._upper(p.key.replace("_", " ") if p != null else _rock(col[0].top[col[1]]))


## The bridge on a column of the open land, or null.
func _bridge_at(at: Vector2i) -> Bridges.Bridge:
	return world.bridges.at(at.x, at.y) if world.bridges and land.depth == 0 else null


static func _water_name(g: Ground, i: int) -> String:
	if g.water[i] == Ground.RIVER and g.shallow[i]:
		return "A ford"
	return {Ground.SEA: "The sea", Ground.LAKE: "A lake", Ground.POND: "A pond", Ground.RIVER: "A river", Ground.CREEK: "A creek"}.get(g.water[i], "Water")


## From afar only what the land is like.
func _tell_ground(at: Vector2i, close: bool) -> Array:
	var col := land.column(at)
	if col.is_empty():
		return ["Nobody has ever come back from there."]
	var g: Ground = col[0]
	var out := ["The ground is %s, about %d m above the sea." % [_rock(g.top[col[1]]), maxi((g.surface[col[1]] - World.Z_SEA) * int(World.METERS_PER_Z), 0)]]
	var p: Variant = _plant_at(at)
	if land.depth:
		var what: String = g.top[col[1]]
		if land.is_solid(at):
			return ["A wall of %s." % _rock(what), "It can be dug away." if not Tables.of("veins").ore_of.has(what) else "It holds %s." % Gather.signs_of(what) if _rock(what) != Ores.look(what) else "Nobody in the party can tell what it holds.", "Tap it to dig, or press B beside it."]
		out = ["The floor is %s, under %d m of rock." % ["paved" if what == "paved" else _rock(what), g.roof(col[1]) * int(World.METERS_PER_Z)]]
	if not close and land.depth == 0:
		out = ["The ground is %s." % _rock(g.top[col[1]])]
	elif p != null:
		out.append(_tell_plant(p))
	var little := _small_at(at) if land.depth == 0 else null
	if little:
		out.push_front("%s. %s" % [Words.upper(SmallLife.words(little)), little.kind.about])
	if _bridge_at(at):
		out = ["%s, %s. It leads across the river, for people and beasts." % [Words.upper(_bridge_at(at).called()), "of stone" if _bridge_at(at).stone() else "of wood"]]
	elif g.wet[col[1]]:
		out = ["%s. %s With a rod and bait the party can fish here." % [_water_name(g, col[1]), "It is shallow: the party can wade through." if g.shallow[col[1]] else "The water is deep, the party cannot cross it."]]
		if p != null and close:
			out.append(_tell_plant(p))
	if land.depth:
		return out
	var tile := at.y / World.TILE * world.w + posmod(at.x, world.voxels()) / World.TILE
	out.append(["The land around", "%s, %s: danger %d of %d, monsters around level %d." % [_biome(tile).capitalize(), Danger.WORDS[world.f.danger[tile] - 1], world.f.danger[tile], Danger.TIERS,
		roundi(world.f.wild_level[tile])]])
	return out


static func _tell_plant(p: Dictionary) -> String:
	var use := Gather.use(p)
	return "Here grows %s. %s" % [Words.a(p.key.replace("_", " ")), {"": "It is of no use to the party.", "food": "It can be eaten."}.get(use, "It gives %s." % Rules.item(p.gives).name if use != "" and use != "food" else "")]


## Who looks at a creature: the hero who knows it best. The skill Inspect decides between equals, and where there is no creature.
func _scout(b: Life.Being = null) -> Hero:
	var able := party.members.filter(func(h: Hero) -> bool: return h.alive() and Knowing.learns(h))
	if able.is_empty():
		return party.members[0]
	var f := Knowing.family_of(b.species.key, [b.species.kind]) if b else {}
	return Records.largest(able, func(h: Hero) -> Array:
		return [Knowing.of_family(h, f) + Knowing.of_kind(h, b.species.key) if b else 0.0, h.skill(Knowing.SKILL), Knowing.pace(h, f) if b else 0.0])


## Close by the hero who knows it best inspects a creature and learns from it, from afar it only looks.
func _tell_being(b: Life.Being) -> void:
	var gap := _gap(b)
	var h := _scout(b)
	var close := _close(gap, b)
	var before: int = b.lessons.get(h, 0)
	if close and before < Knowing.LESSONS:
		var lines: Variant = Knowing.look(h, b.species.key, [b.species.kind], Knowing.SEEN, before)
		for line: String in lines if lines else []:
			_say(line)
		for o: Life.Being in _life.beings:                  # one of a pack is like the other
			if o.group == b.group and o.species.key == b.species.key:
				o.lessons[h] = before + 1
		b.lessons[h] = before + 1
		_heroes_changed()
	var parts := Lore.tells(b, _facts(b), party, h, b.mood)
	parts.push_front(InkTheme.label("%s %s, %d steps %s" % [h.name, "inspects" if close else "looks from afar", maxi(absi(gap.x), absi(gap.y)), _direction(gap)], 15, InkTheme.DIM))
	_scroll.tell(Words.upper(Lore.called(b)), parts)


## All keys, and how fast the world goes.
func _help() -> void:
	if _busy:
		return
	_still()
	var columns := BoxContainer.new()
	columns.vertical = land.get_viewport_rect().size.x < 1100
	columns.add_theme_constant_override("separation", 8 if columns.vertical else 36)
	for part: Array in [[HELP[0], HELP[3]], [HELP[4], HELP[2]], [HELP[5], HELP[1], HELP[6]]]:
		var column := VBoxContainer.new()
		column.size_flags_horizontal = Control.SIZE_EXPAND_FILL
		for group: Array in part:
			column.add_child(InkTheme.label(group[0], 19, InkTheme.RED))
			var grid := GridContainer.new()
			grid.columns = 2
			grid.add_theme_constant_override("h_separation", 12)
			for row: Array in group[1]:
				var key := InkTheme.label(row[0], 15, InkTheme.TEXT, true)
				key.custom_minimum_size.x = 96 if Pages.slim else 128
				key.size_flags_horizontal = Control.SIZE_FILL
				grid.add_child(key)
				var does := InkTheme.label(row[1], 15, InkTheme.DIM, true)
				does.custom_minimum_size.x = 160
				grid.add_child(does)
			column.add_child(grid)
		columns.add_child(column)
	_scroll.tell("Help", _settings(_help) + [InkTheme.button("Music and sounds", _sounds.page), InkTheme.label(Studio.me().report(), 15, InkTheme.DIM, true), columns], 1060)


## What can be set, for the help and the main menu. ``again`` shows the page in its new form.
func _settings(again: Callable) -> Array:
	var pace := InkTheme.flow(8)
	var letters := InkTheme.flow(8)
	letters.add_child(InkTheme.label("Size of the text", 17))
	for k: String in Pages.SIZES:
		letters.add_child(_size_button(k, again))
	pace.add_child(InkTheme.label("Pace of the world", 17))
	var buttons := {}
	for name: String in PACES:
		buttons[name] = InkTheme.button(name, func() -> void:
			_set_pace(name)
			for k: String in buttons:
				buttons[k].set_pressed_no_signal(k == name), true)
		buttons[name].toggle_mode = true
		buttons[name].set_pressed_no_signal(name == _pace)
		pace.add_child(buttons[name])
	var brush := InkTheme.flow(8)
	brush.add_child(InkTheme.label("Pictures", 17))
	for way: Array in [["Painted here", false], ["Fixed pictures", true]] if Studio.fixed() else []:
		var b := InkTheme.button(way[0], func() -> void:
			Studio.off = way[1]
			if Studio.off:
				Sheet.plain()
			_keep_settings()
			again.call(), true)
		b.toggle_mode = true
		b.set_pressed_no_signal(Studio.off == way[1])
		brush.add_child(b)
	return [letters, pace, brush] if Studio.fixed() else [letters, pace]


func _set_pace(name: String) -> void:
	_pace = name
	LandView.step_time = PACES[name][0]
	if _life:
		_outside.leisure = PACES[name][1]
		_caves.leisure = PACES[name][1]
		land.small.pace = (1 + PACES[name][1]) / 2
	_keep_settings()


func _keep_settings() -> void:
	var file := FileAccess.open(SETTINGS, FileAccess.WRITE)
	if file:
		file.store_string(JSON.stringify({"pace": _pace, "text": _pages.text_size, "fixed": Studio.off, "sound": Sounds.keep(), "eye": _eye.on}))


func _way() -> Vector2i:
	var d := Vector2i.ZERO
	for k: int in _held:
		d += KEYS[k]
	d = d.clamp(-Vector2i.ONE, Vector2i.ONE)
	if _taps.size() and (d == Vector2i.ZERO or _taps.size() > _held.size()):      # quick taps wait their turn
		d = _taps.pop_front()
	elif d != Vector2i.ZERO:
		_taps.clear()
	if _eye.visible and not map.visible:                     # up is ahead
		d = _eye.way()
	elif land.slant:                                         # up is up on the screen
		d = land.way_of(Vector2(d))
	if d == Vector2i.ZERO and _finger != null and not map.visible:
		var to: Vector2 = _finger - land.get_viewport_rect().size / 2
		if to.length() > land.zoom * 0.8:
			d = land.way_of(to)
	if d == Vector2i.ZERO and _prey and not map.visible:
		var gap := _gap(_prey)
		if _prey.dead or _prey not in _life.beings or gap.length() > LOSE_SIGHT:
			_say("It got away.")
			_prey = null
		elif maxi(absi(gap.x), absi(gap.y)) <= 1:
			_meet(_prey, true)
		else:
			d = gap.sign()
	if d == Vector2i.ZERO and _goal != null and not map.visible:
		if _work.is_valid() and _far(_goal) <= _work_reach and (_work_reach > 1 or not _cliff(land.party, _goal)):
			var work := _work
			_still()
			work.call()
			return Vector2i.ZERO
		if _goal == land.party:
			_goal = null
		else:
			d = _toward(_goal)
	return d


## The ring where the party is going; no sign where a button lies or nothing can be tapped.
func _point() -> void:
	var middle := land.get_viewport_rect().size / 2
	var to: Variant = Vector2(land.party + _gap(_prey)) if _prey else Vector2(_goal) if _goal != null else null
	_hint.goal = null if to == null else middle + land.on_screen(to)
	_hint.goal_sign = "attack" if _prey else "walk" if not _work.is_valid() else "enter" if _entering else _deed_sign
	_hint.zoom = land.zoom
	if get_viewport().gui_get_hovered_control() != null and not _down:
		_hint.sign_ = ""
	_hint.queue_redraw()


func _process(delta: float) -> void:
	_sounds.tick(delta)
	_paused += delta
	if _paused > PAUSES and world and not _busy and _fight.battle == null and party and not _creation.visible:
		_save()
	_rest = maxi(0, _rest - 1)
	if _quests and _rest == 0 and not _busy and _delve == null and land.depth == 0 and _fight.battle == null:
		var began := Time.get_ticks_usec()
		for q: QuestBook.Quest in _quests.prepare(_site_here(), _tile_at(), party, 2500):
			_say("%s: %s" % [q.title, _quests.state(q, party, land.party, false)])
			_show_marks()
		if Time.get_ticks_usec() - began > 6000:             # a long frame now and then, but never two in a row
			_rest = 10
	_eye.visible = _eye.on and world != null and party != null and _delve == null and not map.choosing
	_hint.visible = not (_eye.visible or _delve or _busy or _heroes.is_open() or _service.visible or _craft.visible or _fish.visible or _fight.battle or _scroll.visible or map.visible)
	if _hint.visible:
		_point()
	if _fish.visible and _fish.state != FishView.PULL and not _busy and not _scroll.visible:      # the world goes on while somebody waits for a bite
		_live()
	if _busy or _heroes.is_open() or _service.visible or _craft.visible or _fish.visible or _fight.battle or _scroll.visible:
		return
	if _delve:
		if not _crawl.whole_plan().visible:
			_crawl.live()
		return
	if not map.visible:
		_live()
		_small.tend(land, minutes)
	_wait -= delta
	if _wait > 0:
		return
	var d := _way()
	if d == Vector2i.ZERO:
		return
	if map.visible:
		map.pan(Vector2(d) * 18)
		_wait = 0.016
		return
	_wait = LandView.step_time
	_brink = null
	var moved := _step(d)
	if not moved and d.x and d.y:                           # along the bank instead of into the water
		moved = _step(Vector2i(d.x, 0), true) or _step(Vector2i(0, d.y), true)
	if not moved:
		if _brink != null:
			_at_brink(_brink)
		_goal = null
		_prey = null


## Where the river in a column can be crossed, as the end of a message.
func _crossing_near(at: Vector2i) -> String:
	var col := land.column(at)
	if land.depth or col.is_empty() or col[0].water[col[1]] != Ground.RIVER:
		return ""
	var c := _crossings.nearest(at)
	if c == null:
		return ""
	var far := Vector2i(c.at) - land.party
	return " The nearest %s is about %d steps %s." % [c.kind() if c.bridge == null else "crossing, %s," % c.called(), maxi(absi(far.x), absi(far.y)), _direction(far)]


# ------------------------------------------------------------- cliffs ----
## A cliff has stopped the party. After a tap it asks at once whether to climb, by the keys when they go that way once more.
func _at_brink(to: Vector2i) -> void:
	var now := Time.get_ticks_msec()
	var same: bool = _bumped.size() == 3 and _bumped[0] == land.party and _bumped[1] == to
	var again: bool = same and now - _bumped[2] > 450         # a key that is held down does not count
	_bumped = [land.party, to, now]
	if again or (_goal != null and _prey == null):
		return _ask_climb(to)
	if not same:
		var h := _cliff(land.party, to)
		_say("A cliff %s here, about %d metres. Go that way once more to climb it, or look for a way around." % ["rises" if h > 0 else "drops", absi(h) * Climb.METRES])


## What a cliff takes, and the ways over it.
func _ask_climb(to: Vector2i) -> void:
	var h := _cliff(land.party, to)
	if h == 0 or not _open(to) or _being_at(to):
		return
	var on := [_goal, _work, _work_reach, _entering]          # where the party was going
	_still()
	var roped := Climb.rope(party)
	var parts: Array = ["It %s about %d metres. %s" % ["rises" if h > 0 else "drops", absi(h) * Climb.METRES,
		"The rope makes climbing safer." if roped else "A climbing rope from a general store would make it safer."]]
	for m: Hero in party.members:
		if m.alive():
			var p := Climb.chance(m, h, roped)
			var harm := Climb.harm(m, absi(h))
			parts.append([m.name, "cannot fall" if Climb.carries(m) else "%s: %d%% without a slip. The whole fall costs %d to %d of %d hit points." % [Words.upper(Climb.word(p)), p, harm[0], harm[1], m.hp]])
	if h > 0 and on[0] != null:
		parts.append("There may be a way around that the party has not found.")
	var does := [["Climb %s" % ("up" if h > 0 else "down"), _climb.bind(to, "climb", on)]]
	var cloud := Climb.cloud(party)
	if cloud:
		does.append(["%s casts %s: nobody can fall" % [cloud[0].name, cloud[1].name], _climb.bind(to, "cloud", on)])
	if h < 0:
		does.append(["Jump down: quicker, and it hurts", _climb.bind(to, "jump", on)])
	_scroll.tell("A cliff", parts, 520, does)


func _climb(to: Vector2i, how: String, on: Array) -> void:
	var h := _cliff(land.party, to)
	if h == 0 or not _open(to) or _being_at(to):
		return
	while _life.busy():
		_live(1 << 40)
	if _fight.battle:                                        # something came while they made ready
		return
	var rng := Lattice.rng(["climb", world.seed_value, minutes, _on_map(land.party).x, land.party.y, to.x - land.party.x, to.y - land.party.y])
	var done := {"falls": [], "minutes": Climb.MINUTES}
	match how:
		"cloud":
			var c := Climb.cloud(party)
			if c.is_empty():
				return
			for e: FightEvent in Magic.cast_in_camp(c[0], c[1], 1, c[0], party, rng):
				if e.kind == "fizzle":
					_say(e.text)
					_pass(1)
					_heroes.refresh()
					return
			Sounds.play("cast_air")
			_say("A cloud carries the party %s the cliff." % ("up" if h > 0 else "down"))
		"jump": done = Climb.jump(party, h, rng)
		_: done = Climb.climb(party, h, rng)
	if how != "cloud":
		for line in Climb.tell(done, h, how == "jump"):
			_say(line)
		Sounds.play("fall" if done.falls else "step_soft")
	var way := to - land.party
	land.party = to
	_heading = way
	_eye.look(way)
	_bumped.clear()
	if land.slant and way.x != way.y:
		land.facing = signi(way.x - way.y)
	_pass(done.minutes)
	_heroes_changed()
	_heroes.refresh()
	if not party.members.any(func(m: Hero) -> bool: return m.alive()):
		return _fall()
	_arrive()
	_save()
	if on[0] != null and on[0] != to and _fight.battle == null:
		_goal = on[0]
		_work = on[1]
		_work_reach = on[2]
		_entering = on[3]


func _step(d: Vector2i, quiet: bool = false) -> bool:
	var to := land.party + d
	var col := land.column(to)
	if col.is_empty():
		_say("The world ends here.")
		return false
	if land.is_solid(to):
		if not quiet:
			_say("Solid rock. Tap it or press B to dig.")
		return false
	if col[0].bars(col[1]):
		if not quiet:
			_say("Deep water blocks the way." + _crossing_near(to))
		return false
	var st := _stands(to)
	if st and st.kind == Layout.BUILDING and Layout.solid(st):      # a house is entered at its door and nowhere else
		if land.party == _door(st):
			if _serves(st):
				_still()
				_enter(st)
			elif not quiet:
				_say("%s. The door is shut: nothing here is for travellers." % _about(st).trim_suffix("."))
		elif not quiet:
			var way := _door(st) - land.party
			_say("A house bars the way. Its door is %s." % ("right beside the party" if maxi(absi(way.x), absi(way.y)) <= 1 else "%d steps %s" % [maxi(absi(way.x), absi(way.y)), _direction(way)]))
		return false
	if st and st.kind == Layout.WALL and not st.ruined:     # the rubble of ruins lets the party through
		if not quiet:
			var gate: Variant = world.layout.gate_ahead(st.site, land.party)
			_say("A wall blocks the way." + ("" if gate == null else " The nearest gate is %d steps %s." % [maxi(absi(gate.x), absi(gate.y)), _direction(gate)]))
		return false
	var other := _being_at(to)
	if other:
		if _life.attacks(other):
			_meet(other)
		elif not quiet:
			var name := Words.a(_called(other))
			_say("%s is in the way." % (name.left(1).to_upper() + name.substr(1)))
		return false
	if _cliff(land.party, to):
		if not quiet:
			_brink = to
		return false
	while _life.busy():                                      # the last minute has to be over before the next one
		_live(1 << 40)
	land.party = to
	_heading = _eye.settle(d) if _eye.visible else d
	if land.slant and d.x != d.y:
		land.facing = signi(d.x - d.y)
	elif d.x and not land.slant:
		land.facing = signi(d.x)
	_pass(1)
	_grace = maxi(0, _grace - 1)
	_sounds.step()
	var was := _house
	_arrive()
	var den: QuestBook.Quest = _quests.near(_on_map(land.party)) if land.depth == 0 and _grace == 0 else null
	if den:
		_meet_den(den)
		return true
	if _tale and land.depth == 0 and _grace == 0 and _delve == null and _tale.hunters_due(minutes) and not _among_people():
		var band := _tale.hunt(party)
		_tale_fight = "hunt"
		_begin_tale_fight(band.fight, band.intro)
		return true
	if _entering and _goal != null and _house != null and _house == _stands(_goal):
		_enter(_house)
	elif _leads(_house) and _goal == null and was != _house:
		_enter(_house)
	elif _serves(_house) and _goal == null and (was == null or was.role != _house.role or was.site != _house.site):
		_enter(_house)                                      # who walks past on the way to somewhere else is not held up
	if minutes % 50 == 0:
		_save()
	return true


func _tile_at() -> Vector2i:
	return _on_map(land.party) / World.TILE


func _tile() -> int:
	return (land.party.y / World.TILE) * world.w + posmod(land.party.x, world.voxels()) / World.TILE


const WINDS := ["east", "south-east", "south", "south-west", "west", "north-west", "north", "north-east"]


static func _direction(d: Vector2i) -> String:
	return WINDS[posmod(roundi(Vector2(d).angle() / (PI / 4)), 8)]


func _arrive() -> void:
	_out_of_houses()
	var tile := _tile()
	var name := _name_here()
	if name != _region:
		if _region:
			_say("The party enters %s." % _in_words(name))
		_region = name
	var st := _stands(land.party)
	if st and st.kind not in [Layout.BUILDING, Layout.ENTRANCE]:
		st = null
	if st != _house and st:
		_say(_about(st))
	_house = st
	var under := _stair_near(land.party) if _book else null
	if under and under != _stair_site:
		_say("%s Go down with Enter or a tap." % _book.sign_of(under, party).text)
	_stair_site = under
	_descend.visible = under != null
	if _book:
		_show_stairs()
		var mouth: Variant = _mouth_near(land.party)
		if mouth != null and _mouth == null:
			_say("The mouth of a cave. %s with Enter or a tap." % ("Up to the light" if land.depth else "Go in"))
		_mouth = mouth
		if _mouth != null and under == null:
			_descend.visible = true
		_descend.text = "Go down" if land.depth == 0 or under else "Go up"
		if land.depth == 0:
			_feel_stones()
	_see()
	_look_for_plants()
	if _quests:
		_show_marks()
		for q: QuestBook.Quest in _quests.open:              # who comes into the land of a quest is told so once
			if q.tile == _tile_at() and _quest_land != q.tile and not _quests.ready(q, party) and (q.den != null or q.kind not in ["hunt", "stray"]):
				_say("%s: %s" % [q.title, _quests.state(q, party, land.party, false)])
		_quest_land = _tile_at()
	var tier: int = world.f.danger[tile]
	if tier != _tier and not world.f.ocean[tile]:
		if _tier:
			_say("The land looks %s here: danger %d of %d, monsters around level %d." % [Danger.WORDS[tier - 1], tier, Danger.TIERS, roundi(world.f.wild_level[tile])])
		_tier = tier
	if land.depth:
		var dead := CaveLife.halls_at(world, land.party)
		_place.text = "%s\nIn the mountain, %s" % [name, _clock()] if land.sight == 0 else "%s\n%s\nLight: %s" % ["The halls of " + dead.name if dead else "A cave below " + world.region_name(tile), _clock(), Light.text(party)]
		return
	_place.text = "%s\n%s, %s (danger %d), %s" % [name, _biome(tile).capitalize(), Danger.WORDS[tier - 1], tier, _clock()]
	if _darkness() and not _among_people():
		_place.text += "\nLight: " + Light.text(party)


func _clock() -> String:
	return "day %d, %02d:%02d" % [minutes / 1440 + 1, minutes / 60 % 24, minutes % 60]


## The name of the place in a tile and of the region around it.
## The place whose ground the party is on or near: the one in the tile.
func _site_here() -> Records.Site:
	return world.layout.place_at(_on_map(land.party))


func _name_here() -> String:
	return _call(_tile(), _site_here())


func _name(tile: int) -> String:
	return _call(tile, world.layout.site_in(tile))


func _call(tile: int, site: Records.Site) -> String:
	return world.region_name(tile) if site == null else "%s (%s), %s" % [site.name, _kind(site), world.region_name(tile)]


func _kind(site: Records.Site) -> String:
	return "vault of the Ancients" if site.kind == "precursor_vault" else site.subtype if site.subtype else site.kind


const SERVICES := {"inn": "The inn", "temple": "The temple", "shop_general": "The general store", "shop_weapons": "The weapon shop", "shop_armor": "The armour shop",
	"shop_alchemist": "The alchemist's shop", "shop_fletcher": "The fletcher's shop", "shop_magic": "The magic shop", "shop_quarter": "The market of the half peoples"}


func _about(st: Layout.Structure) -> String:
	if st.role:
		return "%s of %s." % [SERVICES[st.role], st.site.name] if st.kind == Layout.BUILDING else "A stair leads down to %s of %s." % [
			SERVICES[st.role].replace("The ", "the "), st.site.name]
	if _leads(st):
		return "The %sgate of %s leads into the mountain." % ["" if st.site.lives() else "broken ", st.site.name] if st.level == 0 else "A stair leads up to the gate of %s." % st.site.name
	if st.kind == Layout.ENTRANCE:
		return "A stair leads down to %s of %s." % [Words.a(st.label), st.site.name]
	if st.kind == Layout.GATE:
		return "A %sgate of %s." % ["broken " if st.ruined else "", st.site.name]
	if st.kind == Layout.YARD and st.level < 0:
		return "The %s of %s, cut into the rock." % [st.label, st.site.name]
	if st.kind == Layout.YARD:
		return "A street of %s." % st.site.name if st.label == "streets" else "The %s of %s." % [st.label, st.site.name]
	if st.kind == Layout.FIELD or st.kind == Layout.POND:
		return "%s (%s) of %s." % [st.label.capitalize(), Layout.WORDS[st.kind], st.site.name]
	var text := Words.a(("ruined " if st.ruined else "") + st.label)
	return "%s of %s%s." % [text.left(1).to_upper() + text.substr(1), st.site.name, ", " + st.condition if st.ruined and st.condition != "intact" else ""]


## Who lives in a place, or how it fell, and the last thing the chronicle tells of it.
func _story(site: Records.Site) -> String:
	var text := ""
	if site.kind == "lair":
		text = "%s is a lair, the %s." % [site.name, site.notes]
	elif site.kind == "precursor_vault":
		text = "%s is a vault of the Ancients, silent for %d years." % [site.name, History.YEARS - site.ruined]
	elif not site.stands():
		text = "%s was %s, founded in the year %d and %s in the year %d." % [site.name, Words.a(site.original_kind), site.founded,
			site.notes.get_slice("; ", site.notes.get_slice_count("; ") - 1), site.ruined]
	else:
		var realm := world.civilizations[site.civ]
		text = "%s (\"%s\") is %s of %s, founded in the year %d. %d people live here" % [site.name, site.meaning, "the capital" if site.kind == "capital" else Words.a(_kind(site)), realm.name.replace("The ", "the "),
			site.founded, site.population]
		var others := []
		for r: String in site.residents:
			if r != realm.race:
				others.append(_folk(r))
		text += ", among them " + " and ".join(others) + "." if others else "."
		var sect := _sects.owner(site) if Ranks.on and _sects else ""
		if sect:
			text += " It is the home of the %s." % Reputation.about(sect).name if _sects.home_of(site) else " It belongs to the %s." % Reputation.about(sect).name
	for i in range(world.events.size() - 1, -1, -1):
		var e := world.events[i]
		if e.site == site.id and e.kind not in ["death", "succession", "book", "founding", "settlement", "trade_route"]:
			return text + " Year %d: %s" % [e.year, e.text]
	return text


func _folk(race: String) -> String:
	for r: Dictionary in Tables.of("peoples").races:
		if r.key == race:
			return r.name
	return race


func _biome(tile: int) -> String:
	return Biomes.KEYS[world.f.biome[tile]].replace("_", " ")


## A name within a sentence.
static func _in_words(name: String) -> String:
	return name.replace("The ", "the ")


func _say(text: String) -> void:
	if _log.is_empty() or _log[-1] != text:
		_log.append(text)
	_log = _log.slice(-3)
	_words.text = "\n".join(_log.slice(-2 if Pages.slim or Pages.low else -3))


# --------------------------------------------------------- looking ----
func _toggle_map() -> void:
	if _busy or _delve:
		return
	map.visible = not map.visible
	land.visible = not map.visible
	_heroes.visible = land.visible
	_finger = null
	_clear_plan()
	map.sects = null
	if map.danger:
		map._colour()                                        # there may be more of it now
	map.stones = _stones.known().map(func(s: Waystones.Stone) -> Vector2i: return s.tile)
	if map.visible:
		map.look_at_party(Vector2(posmod(land.party.x, world.voxels()), land.party.y) / World.TILE)
		map.fit()
		_say("World %d. Drag to move, + and - to zoom, tap a place to read its name and to travel there." % world.seed_value)


## The world map with the land of a sect, or of all of them.
func _show_lands(sect: String) -> void:
	if _delve:
		return _say("The map of the world is of no use down here.")
	if not map.visible:
		_toggle_map()
	if not map.visible:
		return
	map.sects = _sects
	map.sect = sect
	if sect and not _atlas.shows(_sects.homes[sect]):
		return _say("The home of the %s is not on the map of the party." % Reputation.about(sect).name)
	if sect:
		map.point_at(Vector2i(_sects.homes[sect].x, _sects.homes[sect].y))
	map.refresh()
	_say("The land of the %s." % Reputation.about(sect).name if sect else "The lands of the sects. Each has its name written at its home.")


## The world map in the colours of danger, or as it was.
func _toggle_danger() -> void:
	if _busy:
		return
	map.sects = null
	if not map.visible:
		_toggle_map()
		map.show_danger(true)
	else:
		map.show_danger(not map.danger)
	if map.danger:
		_say("The paler and greener, the safer; the darkest land is apocalyptic. Each diamond is the heart of a zone with its danger from 1 to 9.")


## The land from the south-east with houses as bodies, as the game shows it, or from above as it once did: only tests still ask for this.
func _toggle_slant() -> void:
	land.slant = not land.slant


## The land through the eyes of the party, or from above again.
func _toggle_eye() -> void:
	if _delve or map.visible or _busy:
		return
	_still()
	_eye.on = not _eye.on
	if _eye.on:
		_eye.look(_heading)
		_say("Through the eyes of the party: up walks ahead, left and right turn. U or View leads back.")
	else:
		_say("The land from above again.")
	_keep_settings()


func _zoom(step: int) -> void:
	if map.visible:
		map.change_zoom(step)
	else:
		land.change_zoom(step)


func _look() -> void:
	if _busy:
		return
	if map.visible:
		_toggle_map()
	var col := land.column(land.party)
	var g: Ground = col[0]
	var seen := {}
	for dy in range(-6, 7):
		for dx in range(-6, 7):
			var at := land.party + Vector2i(dx, dy)
			var c := land.column(at)
			if c:
				var p: Variant = _plant_at(at)
				if p != null:
					seen[p.key.replace("_", " ")] = seen.get(p.key.replace("_", " "), 0) + 1
	var names := seen.keys()
	names.sort_custom(func(a: String, b: String) -> bool: return seen[a] > seen[b])
	var tracks := _tracks()
	var here := _stands(land.party)
	if here:
		_say(_about(here) + " " + _story(here.site))
		if land.depth == 0:
			_tell_sky()
		if tracks:
			_say(tracks)
		_tell_stairs()
		return
	if land.depth:
		_say(" ".join(_tell_ground(land.party, true)))
		return _say(tracks if tracks else "Nothing stirs in the light." if land.sight else "All is quiet.")
	var height := (g.surface[col[1]] - World.Z_SEA) * int(World.METERS_PER_Z)
	_say("The ground is %s, about %d m above the sea. %s" % [_rock(g.top[col[1]]), maxi(height, 0),
		"Around here grow " + ", ".join(names.slice(0, 4)) + "." if names else "Nothing grows here."])
	var little := _small.near(land.party, int(land.clear))
	if little:
		_say("%s %s %s." % [Words.upper(SmallLife.words(little)), "is" if little.many == 1 or little.kind.has("word") else "are", _where(_small.gap(land.party, little))])
	_tell_sky()
	if tracks:
		_say(tracks)
	_tell_stairs()


func _tell_sky() -> void:
	if _daylight() < 1:
		_say(world.heavens.words(minutes, Heavens.latitude(float(land.party.y) / World.TILE - 0.5, world.h)))


## Who is near: the nearest of each kind as far as the party knows it, and what a creature of legend is.
func _tracks() -> String:
	var found := {}
	for b in _life.beings:
		if land.sight and _gap(b).length() > land.sight or not _in_sight(b):
			continue
		var gap := _gap(b)
		var name := Lore.called(b)
		if gap.length() <= 30 and (not found.has(name) or gap.length() < found[name][0].length()):
			found[name] = [gap, b]
	var near := Records.ordered(found.keys(), func(name: String) -> float: return found[name][0].length()).slice(0, 4)
	if near.is_empty():
		return ""
	var told: Array = near.map(func(name: String) -> String:
		var gap: Vector2i = found[name][0]
		var b: Life.Being = found[name][1]
		return "%s (%s), %d steps %s" % [Words.a(name), Lore.level_words(b.level, _facts(b), party.level(), Lore.beyond(b.species)), maxi(absi(gap.x), absi(gap.y)), _direction(gap)])
	var text := "Nearby: %s." % "; ".join(told)
	for name: String in near:
		if found[name][1].species.about:
			return text + " %s: %s." % [found[name][1].species.name.capitalize(), found[name][1].species.about]
	return text


func _describe_tile(t: Vector2i) -> String:
	var i := t.y * world.w + t.x
	var text := ""
	for q: QuestBook.Quest in _quests.open if _quests and not map.choosing else []:
		if q.tile == t and _atlas.pinned(q) or not _atlas.pinned(q) and t in _atlas.around(Atlas.ring(q)[0], Atlas.ROUGH):
			text += "Quest: %s. " % q.title
	var known := map.atlas.level(t) if map.atlas else Atlas.SEEN
	if known == Atlas.BLANK:
		return text + "Blank paper. The party knows nothing of this land."
	if known == Atlas.SKETCH and not map.choosing:
		return text + ("The sea, as far as anybody knows." if world.f.ocean[i] else "Land the party has only heard of or seen from afar: %s, it seems." % _biome(i))
	text += "%s: %s, %d degrees" % [world.region_name(i), _biome(i), roundi(world.f.temperature[i])]
	if world.f.ocean[i]:
		return text + ", %d m deep." % -world.f.elevation[i]
	text += ", %d m high" % world.f.elevation[i]
	for r in world.rivers:
		if i in r.path:
			text += ", on the " + r.name
			break
	var bridge := world.bridges.in_tile(i) if world.bridges else null
	if bridge:
		text += ", with " + bridge.called()
	for v in world.volcanoes:
		if v.x == t.x and v.y == t.y:
			text += ", at the foot of " + v.name
	text += ". Danger %d of %d, %s: monsters around level %d" % [world.f.danger[i], Danger.TIERS, Danger.WORDS[world.f.danger[i] - 1], roundi(world.f.wild_level[i])]
	var noted := map.atlas.noted(t) if map.atlas else []
	if noted:
		text += ". On the map: %s" % Words.listing(noted)
	var site := world.layout.site_in(i)
	if site and (map.atlas == null or map.atlas.shows(site)):
		return text + ". " + _story(site) + (" " + _keeps.text(site) if _keeps and not map.choosing and _keeps.holds.has(site.id) else "")
	for s in world.sites:
		if s.kind == "lair" and s.x == t.x and s.y == t.y and (map.atlas == null or map.atlas.shows(s)):
			return text + ". " + _story(s)
	if world.f.territory[i] >= 0:
		text += ", land of " + _in_words(world.civilizations[world.f.territory[i]].name)
	return text + "."
