class_name Sounds
extends Node
## Plays effects, the sounds of nature and the music that ``Composer`` writes. What is heard where is decided in ``sound/soundscape.gd``.
##
## In the browser every sound is a sample of its own that the browser plays: no effects, no exact time. So the notes bring their room with them,
## and each file begins with a short silence of which as much is skipped as the note comes early, see ``LEAD``. Nothing sounds there before the
## first touch; a piece waits for it.

const DIRECTORY := "res://sound/"
const VOICES := 56                      # notes at once; the oldest goes first
const HITS := 24                        # effects at once
const AHEAD := 0.07                     # seconds that a note is started early: less than the silence of the highest one lasts
const FADE := 1.6                       # seconds in which a piece goes
const BUSES := ["Music", "Effects"]

static var _me: Sounds = null
static var volumes := {"Music": 0.6, "Effects": 0.8}
static var muted := {"Music": false, "Effects": false}

var heard := 0                          # effects so far, for the tests
var struck := 0                         # ... and notes
var piece := ""                         # name of the music that plays or waits, "" for none
var _table: Dictionary
var _lead: float
var _streams := {}                      # path -> stream
var _wanted: Array[String] = []         # paths to fetch, one or two a frame
var _voices: Array[AudioStreamPlayer] = []
var _until := PackedFloat64Array()      # when each of them falls silent
var _peak := PackedFloat32Array()       # its loudness
var _going := {}                        # voice -> seconds left of its fading
var _hits: Array[AudioStreamPlayer] = []
var _score: Composer.Score = null
var _at := 0.0                          # seconds of the piece that have passed
var _next := 0                          # the note that comes next
var _left_at := {}                      # piece -> where it was left, to go on from there
var _loops := {}                        # sound of nature -> [player, loudness now, loudness wanted]
var _later: Array = []                  # [seconds, effect, loudness, pitch]
var _awake := true
var _dice := RandomNumberGenerator.new()


static func me() -> Sounds:
	if _me == null:
		_me = Sounds.new()
		_me._open()
		(Engine.get_main_loop() as SceneTree).root.add_child.call_deferred(_me)
	return _me


## Plays an effect, one of its recordings by chance. ``after``: seconds from now.
static func play(effect: String, loud: float = 1.0, pitch: float = 1.0, after: float = 0.0) -> void:
	me()._later.append([after, effect, loud, pitch])


## A few notes over everything else.
static func sting(what: String) -> void:
	var s := Composer.sting(what)
	for n: Array in s.notes:
		me()._later.append([n[0], n, 1.0, 1.0])


func _open() -> void:
	process_mode = Node.PROCESS_MODE_ALWAYS
	_awake = not OS.has_feature("web")
	_dice.randomize()
	_table = JSON.parse_string(FileAccess.get_file_as_string("res://data/sound.json"))
	_lead = _table.lead
	for name: String in BUSES:
		if AudioServer.get_bus_index(name) < 0:
			AudioServer.add_bus()
			AudioServer.set_bus_name(AudioServer.bus_count - 1, name)
			AudioServer.set_bus_send(AudioServer.bus_count - 1, "Master")
	if Engine.get_main_loop().get_script() != null:          # a test (godot -s ...): nobody wants to hear it
		AudioServer.set_bus_mute(0, true)
	level()
	for _k in range(VOICES):
		_voices.append(_player("Music"))
	_until.resize(VOICES)
	_peak.resize(VOICES)
	for _k in range(HITS):
		_hits.append(_player("Effects"))
	for effect: String in _table.effects:
		for i in range(_table.effects[effect]):
			_wanted.append("effects/%s_%d" % [effect, i])


func _player(bus: String) -> AudioStreamPlayer:
	var p := AudioStreamPlayer.new()
	p.bus = bus
	add_child(p)
	return p


func _ready() -> void:
	get_tree().node_added.connect(func(n: Node) -> void:
		if n is BaseButton and not n.pressed.is_connected(play):       # one that is taken out and put in again
			n.pressed.connect(play.bind("tap")))


# --------------------------------------------------------- how loud ----
## Brings the buses to the volumes that were chosen.
static func level() -> void:
	for name: String in BUSES:
		var i := AudioServer.get_bus_index(name)
		if i >= 0:
			AudioServer.set_bus_volume_db(i, linear_to_db(maxf(pow(volumes[name], 1.6) * 1.6, 0.0001)))
			AudioServer.set_bus_mute(i, muted[name] or volumes[name] <= 0)


static func keep() -> Dictionary:
	return {"volumes": volumes, "muted": muted}


static func recall(kept: Variant) -> void:
	if kept is Dictionary:
		for name: String in BUSES:
			volumes[name] = clampf(float(kept.get("volumes", {}).get(name, volumes[name])), 0, 1)
			muted[name] = bool(kept.get("muted", {}).get(name, false))


static func silent(bus: String) -> bool:
	return muted[bus] or volumes[bus] <= 0


# ----------------------------------------------------------- the music ----
## Lets a piece begin, or go on where it was left; ``writes`` returns its score. The same name again changes nothing, "" ends the music.
func music(name: String, writes: Callable = Callable()) -> void:
	if name == piece:
		return
	if piece:
		_left_at[piece] = _at
	piece = name
	for v in range(VOICES):
		if _voices[v].playing and not _going.has(v):
			_going[v] = FADE
	_score = null
	if name == "":
		return
	_score = writes.call()
	_at = _left_at.get(name, 0.0)
	if _at > _score.length:
		_at = 0.0
	_at -= 0.8                                              # what played before goes first
	_next = 0
	while _next < _score.notes.size() and _score.notes[_next][0] < _at:
		_next += 1
	var needs := {}
	for n: Array in _score.notes:
		needs[_file(n)] = true
	for path: String in needs:
		if not _streams.has(path):
			_wanted.erase(path)
			_wanted.push_front(path)


## The recording that is nearest to a note.
func _file(n: Array) -> String:
	return "notes/" + (n[1] if n[2] == 0 else "%s_%s" % [n[1], _nearest(n[1], n[2])])


func _nearest(name: String, note: float) -> String:
	var best := ""
	for m: String in _table.notes[name]:
		if best == "" or absf(_table.notes[name][m] - note) < absf(_table.notes[name][best] - note):
			best = m
	return best


func _pitch(n: Array) -> float:
	return 1.0 if n[2] == 0 else pow(2.0, (n[2] - _table.notes[n[1]][_nearest(n[1], n[2])]) / 12.0)


## Starts a note that is due in ``early`` seconds.
func _strike(n: Array, early: float, bus: String = "Music") -> void:
	var stream := _fetch(_file(n))
	if stream == null:
		return
	var now := Time.get_ticks_usec() / 1e6
	var v := 0
	for i in range(VOICES):
		if _until[i] < _until[v]:
			v = i
	var p := _voices[v]
	_going.erase(v)
	var pitch := _pitch(n)
	_until[v] = now + early + (stream.get_length() - _lead) / pitch
	_peak[v] = pow(n[3], 1.5)
	p.bus = bus
	p.stream = stream
	p.pitch_scale = pitch
	p.volume_linear = _peak[v]
	p.play(maxf(0.0, _lead - early * pitch))
	struck += 1


func _play_on(delta: float) -> void:
	if _score == null or _wanted.any(func(path: String) -> bool: return path.begins_with("notes/")):
		return
	_at += minf(delta, AHEAD * 0.9)                          # after a long frame the piece waits, rather than to stumble
	while _next < _score.notes.size() and _score.notes[_next][0] <= _at + AHEAD:
		_strike(_score.notes[_next], maxf(0.0, _score.notes[_next][0] - _at))
		_next += 1
	if _at >= _score.length + _score.pause:
		_at -= _score.length + _score.pause
		_next = 0


# ----------------------------------------------------------- the rest ----
## The sounds of nature that are to be heard, with their loudness; all others go.
func nature(all: Dictionary) -> void:
	for name: String in all:
		if not _loops.has(name):
			_loops[name] = [_player("Effects"), 0.0, 0.0]
			_wanted.push_front("nature/" + name)
	for name: String in _loops:
		_loops[name][2] = all.get(name, 0.0)


func _fetch(path: String) -> AudioStream:
	if not _streams.has(path):
		var s: AudioStreamOggVorbis = load(DIRECTORY + path + ".ogg")
		if s and path.begins_with("nature/"):
			s.loop = true
		_streams[path] = s
		if s and OS.has_feature("web"):
			AudioServer.register_stream_as_sample(s)
	return _streams[path]


func _hit(effect: String, loud: float, pitch: float) -> void:
	if silent("Effects") or not _table.effects.has(effect):
		return
	var p := _hits[0]
	for h in _hits:
		if not h.playing:
			p = h
			break
	_hits.erase(p)                                          # to the end of the row: the next one takes another
	_hits.append(p)
	p.stream = _fetch("effects/%s_%d" % [effect, _dice.randi_range(0, int(_table.effects[effect]) - 1)])
	p.pitch_scale = pitch * _dice.randf_range(0.94, 1.07)
	p.volume_linear = loud
	p.play()
	heard += 1


func _process(delta: float) -> void:
	var began := Time.get_ticks_usec()
	while _wanted and Time.get_ticks_usec() - began < 2500:
		_fetch(_wanted.pop_front())
	if not _awake:
		_later.clear()
		return
	for v: int in _going.keys():
		_going[v] -= delta
		if _going[v] <= 0 or not _voices[v].playing:
			_voices[v].stop()
			_until[v] = 0
			_going.erase(v)
		else:
			_voices[v].volume_linear = _peak[v] * pow(_going[v] / FADE, 1.5)
	_play_on(delta)
	var rest := []
	for e: Array in _later:
		e[0] -= delta
		if e[0] > (AHEAD if e[1] is Array else 0.0):
			rest.append(e)
		elif e[1] is Array:
			if not silent("Effects"):
				_strike(e[1], maxf(0.0, e[0]), "Effects")
		else:
			_hit(e[1], e[2], e[3])
	_later = rest
	for name: String in _loops:
		var l: Array = _loops[name]
		if l[1] == l[2] or _wanted.has("nature/" + name):
			continue
		l[1] = move_toward(l[1], l[2], delta / 2.5)
		if l[1] > 0 and not l[0].playing:
			l[0].stream = _fetch("nature/" + name)
			l[0].play(_dice.randf_range(0, 5))
		l[0].volume_linear = l[1]
		if l[1] <= 0:
			l[0].stop()


## The first touch wakes the sound of a browser; the browser needs a moment for it.
func _input(event: InputEvent) -> void:
	if not _awake and (event is InputEventMouseButton or event is InputEventScreenTouch or event is InputEventKey) and event.is_pressed():
		get_tree().create_timer(0.35).timeout.connect(func() -> void: _awake = true)


## Whoever leaves the game on a phone or in a browser does not want to hear it any more.
func _notification(what: int) -> void:
	if what in [NOTIFICATION_APPLICATION_PAUSED, NOTIFICATION_APPLICATION_FOCUS_OUT] and (OS.has_feature("web") or OS.has_feature("mobile")):
		_awake = false
		for p: AudioStreamPlayer in _voices + _hits + _loops.values().map(func(l: Array) -> AudioStreamPlayer: return l[0]):
			p.stop()
		for l: Array in _loops.values():
			l[1] = 0.0
		_going.clear()
		_until.fill(0)
	elif what in [NOTIFICATION_APPLICATION_RESUMED, NOTIFICATION_APPLICATION_FOCUS_IN] and OS.has_feature("mobile"):
		_awake = true
