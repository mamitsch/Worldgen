class_name Sheet
extends RefCounted
## The one picture that plants, marks on the ground, signs, things and places on the map are taken from, see ``Pictures.part``. Meshes of whole
## stretches of land draw with it, so it is one sheet and not many pictures. At first it is ``art/ink.png``. ``need`` has the same pictures painted
## from their strokes, as large as the screen shows them, and changes the sheet once all are there.

const CELLS := [128, 192, 256]          # pixels a side of one picture

static var texture: Texture2D = Pictures.ATLAS
static var cell := 0                    # as it hangs now; 0 for ``art/ink.png``
static var took := 0.0                  # milliseconds the game was held up when it was hung

static var _asked := 0
static var _missing := 0
static var _levels: Array[Image] = []   # the sheet, half as large, a quarter ...
static var _hung: Array[WeakRef] = []   # what draws with it


## Lets a mesh or a material draw with the sheet, also with a later one.
static func hang(on: Object) -> void:
	_give(on)
	_hung.append(weakref(on))
	if _hung.size() % 256 == 0:
		_hung = _hung.filter(func(w: WeakRef) -> bool: return w.get_ref() != null)


## Draws one of its pictures.
static func draw(on: CanvasItem, name: String, box: Rect2, tint: Color = Color.WHITE) -> void:
	var part := Pictures.part(name)
	var whole := texture.get_size()
	on.draw_texture_rect_region(texture, box, Rect2(part.position * whole, part.size * whole), tint)


## Its pictures are going to be shown ``pixels`` of the screen wide. It only ever gets finer.
static func need(pixels: float) -> void:
	var size: int = CELLS[-1]
	for c: int in CELLS:
		if c >= pixels * 0.94:
			size = c
			break
	if size <= _asked or not Studio.paints():
		return
	_asked = size
	var places: Dictionary = Tables.of("ink").places
	_missing = places.size()
	_levels.clear()
	var whole := Vector2i(Pictures.ATLAS.get_size()) / int(Tables.of("ink").cell)
	var s := size
	while s:
		_levels.append(Image.create_empty(whole.x * s, whole.y * s, false, Image.FORMAT_RGBA8))
		s = s / 2 if s % 2 == 0 else 0
	for name: String in places:
		Studio.me().order("ink/" + name, size, _lay.bind(int(places[name]), size))


## Back to ``art/ink.png``.
static func plain() -> void:
	_asked = 0
	_levels.clear()
	cell = 0
	_change(Pictures.ATLAS)


static func _lay(picture: Image, place: int, size: int) -> void:
	if size != _asked:                                      # a finer one has been asked for since
		return
	picture.generate_mipmaps()
	var across := int(Tables.of("ink").columns)
	for i in range(_levels.size()):
		var s := size >> i
		var from := picture.get_mipmap_offset(i)
		var small := Image.create_from_data(s, s, false, Image.FORMAT_RGBA8, picture.get_data().slice(from, from + s * s * 4))
		_levels[i].blit_rect(small, Rect2i(0, 0, s, s), Vector2i(place % across, place / across) * s)
	_missing -= 1
	if _missing == 0:
		_finish(size)


static func _finish(size: int) -> void:
	var began := Time.get_ticks_usec()
	var whole := _levels[0].get_size()
	var last: Image = _levels[-1]
	while last.get_width() > 1 or last.get_height() > 1:    # pictures smaller than a pixel or two
		last = last.duplicate()
		last.resize(maxi(1, last.get_width() / 2), maxi(1, last.get_height() / 2), Image.INTERPOLATE_BILINEAR)
		_levels.append(last)
	var bytes := PackedByteArray()
	for i in range(_levels.size()):
		bytes.append_array(_levels[i].get_data())
		_levels[i] = null
	_levels.clear()
	cell = size
	_change(ImageTexture.create_from_image(Image.create_from_data(whole.x, whole.y, true, Image.FORMAT_RGBA8, bytes)))
	took = (Time.get_ticks_usec() - began) / 1000.0


static func _change(to: Texture2D) -> void:
	texture = to
	_hung = _hung.filter(func(w: WeakRef) -> bool: return w.get_ref() != null)
	for w in _hung:
		_give(w.get_ref())
	Studio.me().painted.emit("ink")


static func _give(on: Object) -> void:
	if on is ShaderMaterial:
		on.set_shader_parameter("cloth", texture)
	else:
		on.texture = texture
