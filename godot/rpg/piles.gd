class_name Piles
extends RefCounted
## Things on the ground: finds that no pack had room for. They lie where they fell until somebody else has taken them, after a day.
## See ``worldgen/play/piles.py``; there they lie in a whole tile, here on a column.

const LIES := 24 * 60                   # minutes

var _lying := {}                        # Vector3i(column, row, depth) -> {item key: [count, minute it was laid down]}


func lay(at: Vector3i, key: String, n: int, now: int) -> void:
	var row: Array = _lying.get_or_add(at, {}).get_or_add(key, [0, 0])
	row[0] += n
	row[1] = now


func clear_old(now: int) -> void:
	for at: Vector3i in _lying.keys():
		for key: String in _lying[at].keys():
			if _lying[at][key][0] <= 0 or _lying[at][key][1] <= now - LIES:
				_lying[at].erase(key)
		if _lying[at].is_empty():
			_lying.erase(at)


func places() -> Array:
	return _lying.keys()


## [item, count] of what lies in a place, the dearest first.
func here(at: Vector3i) -> Array:
	return Records.ordered(_lying.get(at, {}).keys().map(func(k: String) -> Array: return [Rules.item(k), _lying[at][k][0]]), func(r: Array) -> Array: return [-r[0].value, r[0].name])


## Hands out what lies in a place, the dearest first. Returns a line for the log.
func take(party: Party, at: Vector3i, now: int) -> String:
	clear_old(now)
	var rows := here(at)
	if rows.is_empty():
		return "Nothing lies here."
	var members := party.members.filter(func(m: Hero) -> bool: return m.alive())
	var taken := []
	for r: Array in rows:
		for part: Array in Loot.hand_out(members, r[0], r[1]):
			if part[0]:
				_lying[at][r[0].key][0] -= part[1]
				taken.append(Loot.handed_text(r[0], part[0], part[1]))
	clear_old(now)
	if taken.is_empty():
		return "The packs are full. Drop something first."
	return " ".join(taken) + (" The rest does not fit." if _lying.has(at) else "")


## item key -> pieces, of everything that lies anywhere.
func counts() -> Dictionary:
	var out := {}
	for at: Vector3i in _lying:
		for key: String in _lying[at]:
			out[key] = out.get(key, 0) + _lying[at][key][0]
	return out


func to_list() -> Array:
	return _lying.keys().map(func(at: Vector3i) -> Array: return [at.x, at.y, at.z, _lying[at]])


func load_from(rows: Array) -> void:
	_lying.clear()
	for r: Array in rows:
		var things := {}
		for key: String in r[3]:
			things[key] = [int(r[3][key][0]), int(r[3][key][1])]
		_lying[Vector3i(int(r[0]), int(r[1]), int(r[2]))] = things
