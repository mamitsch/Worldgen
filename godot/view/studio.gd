class_name Studio
extends Node
## Paints pictures from their strokes on the device, each in the sizes the screen needs and each only once: they are kept in the memory and in
## ``user://paintings``. Ask with ``Studio.picture`` while drawing. As long as a picture is not ready there is another size of it or none at all;
## ``painted`` tells when it is. Anything with a recipe in ``data/strokes`` can be asked for, see ``Strokes``.

signal painted(picture: String)

const SIZES := [48, 64, 96, 128, 192, 256, 384, 512, 768]
const EDITION := 2                      # one more when ``Strokes`` paints in another way: what devices have kept is painted anew
const HOME := "user://paintings"
const SHEET := 1024                     # pixels a side painted at once
const BUSY := 5.0                       # milliseconds a frame may take for this
const MANY := 64                        # pictures that may wait to be written down
const MEMORY := 96 << 20
const REST := 3.0                       # seconds without work before new pictures are written down

static var off := false                 # the fixed pictures of ``art/creatures.png``, ``art/heroes`` and ``art/ink.png`` instead
static var _blind := DisplayServer.get_name() == "headless"
static var _fixed := ResourceLoader.exists("res://art/creatures.png")
static var _me: Studio

var count := 0                          # pictures painted since the start, how long all but the first kept the game waiting and the longest wait, in ms
var spent := 0.0
var worst := 0.0
var first := 0.0                        # for the first one the device had to prepare its brushes
var loaded := 0

var _have := {}                         # picture -> {size: [texture, frame of its last use]}
var _wanted := {}                       # [picture, size] -> true, the latest last
var _ordered := {}                      # [picture, size] -> who gets it as an image; they are painted while nobody waits for another
var _failed := 0
var _sizes := 0                         # bytes in the memory
var _kept := {}                         # "picture@size" -> [file, where in it, how long]
var _new := {}                          # "picture@size" -> what is still to be written down
var _files := 0
var _still := 0.0
var _book: FileAccess                    # what is being written, a little every frame
var _at_work := false
var _sheet := SubViewport.new()
var _dried := SubViewport.new()
var _print := Sprite2D.new()
var _brush := ShaderMaterial.new()


static func me() -> Studio:
	if _me == null:
		_me = Studio.new()
		(Engine.get_main_loop() as SceneTree).root.add_child.call_deferred(_me)
	return _me


static func paints() -> bool:
	return not off and not _blind


## Whether this version of the game has the fixed pictures of creatures and heroes. The one for the web leaves them out.
static func fixed() -> bool:
	return _fixed


## The picture in about ``pixels`` of the screen, or null if there is none yet or none at all.
static func picture(name_: String, pixels: float) -> Texture2D:
	if not paints():
		return null
	return me()._find(name_, pixels)


## How many pixels of the screen ``width`` is where ``on`` draws.
static func pixels(on: CanvasItem, width: float) -> float:
	return absf(width * on.get_global_transform_with_canvas().get_scale().y * on.get_viewport().get_final_transform().get_scale().y)


static func size_for(pixels_: float) -> int:
	for s: int in SIZES:
		if s >= pixels_ * 0.94:
			return s
	return SIZES[-1]


func _init() -> void:
	name = "Studio"
	process_mode = Node.PROCESS_MODE_ALWAYS
	_brush.shader = preload("res://view/strokes.gdshader")
	for v: SubViewport in [_sheet, _dried]:
		v.transparent_bg = true
		v.disable_3d = true
		v.render_target_update_mode = SubViewport.UPDATE_DISABLED
		v.canvas_item_default_texture_filter = Viewport.DEFAULT_CANVAS_ITEM_TEXTURE_FILTER_NEAREST
	add_child(_dried)
	_dried.add_child(_sheet)                               # so it is painted before it dries
	_print.material = ShaderMaterial.new()
	_print.material.shader = preload("res://view/dried.gdshader")
	_print.centered = false
	_dried.add_child(_print)
	_open()


func _exit_tree() -> void:
	_write()
	_me = null


## Paints something small, for the device to prepare its brushes before anyone waits for a picture.
func warm() -> void:
	picture("element/flame", SIZES[0])


## Has a picture painted without hanging it up: ``to`` is called with its image, in one of SIZES.
func order(name_: String, size: int, to: Callable) -> void:
	_ordered[[name_, size]] = to


## How the painting goes on this device, for the help page.
func report() -> String:
	if _blind:
		return "This device does not paint."
	var kept := "%d kept from before" % loaded
	if Sheet.cell:
		kept += "; the sheet of plants and signs has %d pixels for each and took %.0f ms to hang" % [Sheet.cell, Sheet.took]
	return kept if count == 0 else "%d painted, each held the game up for %.1f ms, at most %.0f ms at once, the first for %.0f ms; %s" % [count, spent / maxi(1, count - 1), worst, first, kept]


func _find(name_: String, pixels_: float) -> Texture2D:
	var sizes: Dictionary = _have.get_or_add(name_, {})
	var size := size_for(pixels_)
	if sizes.has(size):
		sizes[size][1] = Engine.get_process_frames()
		return sizes[size][0]
	if not Strokes.has(name_):
		return null
	_wanted[[name_, size]] = true
	var best := 0
	for s: int in sizes:
		if best == 0 or (s > best if best < size else s > size and s < best):
			best = s
	return sizes[best][0] if best else null


func _process(delta: float) -> void:
	if not paints() or _at_work:
		return
	if _wanted.is_empty():
		_still += delta
		if _new.size() > MANY or (_new and _ordered.is_empty() and _still > REST):
			_write(BUSY)
			return
		if _ordered.is_empty():
			return
	else:
		_still = 0
	var began := Time.get_ticks_usec()
	var jobs := []
	var size := 0
	var from := _wanted if _wanted else _ordered
	var names := from.keys()
	names.reverse()
	for job: Array in names:
		if (Time.get_ticks_usec() - began) / 1000.0 > BUSY:
			break
		var key := "%s@%d" % job
		if _new.has(key) or _kept.has(key):
			var image := _read(key, job[1])
			if image:
				loaded += 1
				_hand(job, image)
			continue
		if size and job[1] != size:
			continue
		size = job[1]
		var fine := 2 if size * 2 <= SHEET else 1
		if (jobs.size() + 1) * (size * fine) ** 2 > SHEET ** 2:
			break
		jobs.append([job[0], Strokes.new(Strokes.recipe(job[0]), size, size * fine)])
	if jobs:
		_paint(jobs, size, 2 if size * 2 <= SHEET else 1, (Time.get_ticks_usec() - began) / 1000.0)


func _paint(jobs: Array, size: int, fine: int, took: float) -> void:
	_at_work = true
	var across := mini(jobs.size(), SHEET / (size * fine))
	var cells := Vector2i(across, ceili(jobs.size() / float(across)))
	_sheet.size = cells * size * fine
	_dried.size = cells * size
	_brush.set_shader_parameter("paper", float(size * fine))
	_print.material.set_shader_parameter("shrink", fine)
	_print.texture = _sheet.get_texture()
	_print.scale = Vector2.ONE / fine
	var there := []
	for i in range(jobs.size()):
		var m := MeshInstance2D.new()
		m.mesh = jobs[i][1].mesh
		m.texture = jobs[i][1].table
		m.material = _brush
		m.scale = Vector2.ONE * size * fine
		m.position = Vector2(i % across, i / across) * size * fine
		_sheet.add_child(m)
		there.append(m)
	_sheet.render_target_update_mode = SubViewport.UPDATE_ONCE
	_dried.render_target_update_mode = SubViewport.UPDATE_ONCE
	await RenderingServer.frame_post_draw
	await get_tree().process_frame                          # by now the device has painted it, and reading it is no long wait
	var began := Time.get_ticks_usec()
	var all := _dried.get_texture().get_image()
	for m: Node in there:
		m.queue_free()
	if all == null or all.is_empty() or all.is_invisible():
		_failed += 1                                        # it may only have been busy with something else; they are still wanted
		if _failed > 3:
			push_warning("This device does not paint.")
			_blind = true
			painted.emit("")
		_at_work = false
		return
	_failed = 0
	all.convert(Image.FORMAT_RGBA8)
	for i in range(jobs.size()):
		var image := all.get_region(Rect2i(Vector2i(i % across, i / across) * size, Vector2i(size, size)))
		_new["%s@%d" % [jobs[i][0], size]] = image
		_hand([jobs[i][0], size], image)
	took += (Time.get_ticks_usec() - began) / 1000.0
	if count == 0:
		first = took
	else:
		spent += took
		worst = maxf(worst, took)
	count += jobs.size()
	_at_work = false


## A picture is ready for whoever wants it.
func _hand(job: Array, image: Image) -> void:
	if _ordered.has(job):
		var to: Callable = _ordered[job]
		_ordered.erase(job)
		to.call(image.duplicate())
	if _wanted.erase(job):
		_hang(job[0], job[1], image)


func _hang(name_: String, size: int, image: Image) -> void:
	var shown: Image = image.duplicate()
	shown.generate_mipmaps()
	_have.get_or_add(name_, {})[size] = [ImageTexture.create_from_image(shown), Engine.get_process_frames()]
	_sizes += shown.get_data_size()
	if _sizes > MEMORY:
		_clear()
	painted.emit(name_)


## Takes down what has not been looked at for the longest time.
func _clear() -> void:
	var all := []
	for name_: String in _have:
		for size: int in _have[name_]:
			all.append([_have[name_][size][1], name_, size])
	all.sort()
	for a: Array in all:
		if _sizes < MEMORY * 0.7 or a[0] > Engine.get_process_frames() - 120:
			break
		_have[a[1]].erase(a[2])
		_sizes -= a[2] * a[2] * 4 * 4 / 3


# ------------------------------------------------------- kept on the device ----
## What an earlier start has painted. If the strokes or the way to paint have changed since, it is thrown away.
func _open() -> void:
	if _blind:
		return
	var edition := "%d %d %s" % [EDITION, (_brush.shader.code + _print.material.shader.code).hash(), FileAccess.get_file_as_string("res://data/strokes/edition.json")]
	DirAccess.make_dir_recursive_absolute(HOME)
	if FileAccess.get_file_as_string(HOME + "/edition") != edition:
		for f in DirAccess.get_files_at(HOME):
			DirAccess.remove_absolute(HOME.path_join(f))
		var note := FileAccess.open(HOME + "/edition", FileAccess.WRITE)
		if note:
			note.store_string(edition)
	while FileAccess.file_exists("%s/%d" % [HOME, _files]):
		var f := FileAccess.open("%s/%d" % [HOME, _files], FileAccess.READ)
		while f and f.get_position() < f.get_length():
			var key := f.get_pascal_string()
			var long := f.get_32()
			if key == "" or f.get_position() + long > f.get_length():
				break
			_kept[key] = [_files, f.get_position(), long]
			f.seek(f.get_position() + long)
		_files += 1


func _read(key: String, size: int) -> Image:
	if _new.has(key):
		return _new[key]
	var place: Array = _kept[key]
	if _book and place[0] == _files:
		_book.flush()
	var f := FileAccess.open("%s/%d" % [HOME, place[0]], FileAccess.READ)
	if f:
		f.seek(place[1])
		var raw := f.get_buffer(place[2]).decompress(size * size * 4, FileAccess.COMPRESSION_ZSTD)
		if raw.size() == size * size * 4:
			return Image.create_from_data(size, size, false, Image.FORMAT_RGBA8, raw)
	_kept.erase(key)
	return null


## Writes the new ones down, all of them or for as many milliseconds.
func _write(limit: float = INF) -> void:
	var began := Time.get_ticks_usec()
	if _new and _book == null:
		_book = FileAccess.open("%s/%d" % [HOME, _files], FileAccess.WRITE)
		if _book == null:
			_new.clear()
	for key: String in _new.keys():
		if (Time.get_ticks_usec() - began) / 1000.0 > limit:
			return
		var raw: PackedByteArray = _new[key].get_data().compress(FileAccess.COMPRESSION_ZSTD)
		_book.store_pascal_string(key)
		_book.store_32(raw.size())
		_kept[key] = [_files, _book.get_position(), raw.size()]
		_book.store_buffer(raw)
		_new.erase(key)
	if _book:
		_book.close()
		_book = null
		_files += 1
	_still = 0
