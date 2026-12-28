class_name Portrait
extends TextureRect
## A hero, a spirit beast or a familiar on a page, painted for the size it is shown in, see ``Hero.look``.

var look := "":
	set(v):
		look = v
		texture = null
		_show()
var _studio: Studio
var _layer: TextureRect                 # its element, behind it
var _signs: MeshInstance2D              # the signs of its element on the fixed picture


func _init(who: String, size_: int) -> void:
	expand_mode = TextureRect.EXPAND_IGNORE_SIZE
	stretch_mode = TextureRect.STRETCH_KEEP_ASPECT_CENTERED
	texture_filter = CanvasItem.TEXTURE_FILTER_LINEAR_WITH_MIPMAPS
	custom_minimum_size = Vector2(size_, size_)
	mouse_filter = Control.MOUSE_FILTER_IGNORE
	look = who


func _enter_tree() -> void:
	_studio = Studio.me()
	_studio.painted.connect(_painted)
	_show.call_deferred()


func _exit_tree() -> void:
	if is_instance_valid(_studio):
		_studio.painted.disconnect(_painted)


func _notification(what: int) -> void:
	if what == NOTIFICATION_RESIZED or what == NOTIFICATION_VISIBILITY_CHANGED:
		_show()


func _painted(name_: String) -> void:
	if name_ == "" or name_ == Pictures.strokes(look) or name_ == "element/" + _element():
		_show()


func _element() -> String:
	var steeped := Pictures.steeped(look)
	return steeped[1] if steeped else ""


func _show() -> void:
	if look == "" or not is_visible_in_tree():
		return
	var side := minf(size.x, size.y)
	var much := Studio.pixels(self, side)
	var new := Studio.picture(Pictures.strokes(look), much)
	var old := null if new else Pictures.hero(look)
	texture = new if new else old if old else Signs.soft()     # a blot of ink as long as there is neither
	self_modulate = Pictures.tint(look) if new or old else Color(InkMesh.SUMI, 0.2)
	var element := _element()
	var behind := Studio.picture("element/" + element, much) if new and element else null
	if behind and _layer == null:
		_layer = TextureRect.new()
		_layer.show_behind_parent = true
		_layer.expand_mode = expand_mode
		_layer.stretch_mode = stretch_mode
		_layer.mouse_filter = mouse_filter
		_layer.set_anchors_preset(PRESET_FULL_RECT)
		add_child(_layer)
	if _layer:
		_layer.texture = behind
	var on := Signs.of(Pictures.steeped(look)[0], element) if element and old else []
	if on and on[1] and _signs == null:
		_signs = MeshInstance2D.new()
		_signs.texture = Signs.soft()
		add_child(_signs)
	if _signs:
		_signs.mesh = on[1] if on else null
		_signs.scale = Vector2(side, side)
		_signs.position = (size - _signs.scale) / 2
