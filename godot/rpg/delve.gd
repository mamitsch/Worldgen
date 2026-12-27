class_name Delve
extends RefCounted
## A party in a dungeon: moving, searching, traps, chests, fountains, fights. See ``worldgen/dungeon/delve.py``.
##
## It holds all that changes; the ``Dungeon`` itself never does. Every call returns notes, {kind, text, ...}, that tell what happened. When
## ``fight`` is set, that encounter comes first, then ``after_fight``. ``over`` is "left" or "defeat" once the party is out.

const STEP_MINUTES := 1
const SEARCH_MINUTES := 10
const LOCK_MINUTES := 5
const HUNT_LEAD := 6                    # steps between the party and hunters it has just got away from ...
const HUNT_LOST := 40                   # ... and at which they lose it
const HUNT_PACE := 0.06
const SEARCH_RADIUS := 2
const SEARCH_BONUS := 20                # looking on purpose is easier than noticing in passing
const WANDER_CHANCE := 0.012            # per step
const WANDER_UNLIT := 0.6               # ... times this without a light
const DARK_SIGHT := 4                   # tiles along a passage that dark vision sees
const FULL_PARTY := 6
const BOSS_HP := 1.5
const TITAN_HP := 2.5
const TITAN_ACTIONS := [0, 8]           # a titan acts twice a round, and a third time from the later level
const TITAN_AIM := 1.5
const TITAN_RESOLVE := 60
const LEADER_RESOLVE := 25
const REFILL_HOURS := 1                 # so many hours per danger of the land after its monsters were slain a room has new ones
const BOSS_RETURN_DAYS := 7
const POISON_STEPS := 40
const POISON_BITE := 5
const APTITUDE_PRIMARY := 25
const NEW_GROUND := 12                  # tiles seen at once from which a mapper learns
const NEXT_ROOM := 5                    # tiles between a room and the next one
const FEELS := 12.0                     # tiles
const APTITUDE_CLASS := 12
const FUMBLE_MARGIN := 40               # a disarming that fails by more than this sets the trap off
const FINDER_BONUS := 15
const FINDER_FLOOR := 90
const ANCESTOR_TIER := 35
const SPIRIT_LEVELS_ABOVE := 3
const SPELLS_BELOW := ["knock_knock", "divine_trap", "detect_secret", "levitate"]
const LEVITATE_STEPS := 30
const WAYS: Array[Vector2i] = [Vector2i(0, -1), Vector2i(0, 1), Vector2i(1, 0), Vector2i(-1, 0)]
const WITH_SOMEBODY := ["drink", "inspect chest", "disarm chest", "pick lock", "force lock", "disarm trap", "pick door", "force door"]
const DAY := 1440


## What the party has seen and done on a floor.
class Known:
	const SETS := ["seen", "secrets", "unlocked", "known_traps", "spent_traps", "cleared", "opened", "safe_chests", "open_locks", "tasted", "divined", "passed", "warned"]
	const TABLES := ["inspected", "sips", "worked", "slain_at"]
	var seen := {}
	var secrets := {}                   # secret doors found
	var unlocked := {}                  # doors
	var known_traps := {}
	var spent_traps := {}               # sprung or disarmed
	var cleared := {}                   # rooms whose monsters are slain
	var opened := {}                    # chests
	var safe_chests := {}               # trap gone
	var open_locks := {}
	var tasted := {}                    # fountains whose effect is known
	var divined := {}                   # chests whose trap a spell has named
	var passed := {}                    # secret doors already walked past
	var warned := {}                    # rooms at whose door the party has stopped for a warning
	var inspected := {}                 # chest -> what the party believes
	var sips := {}                      # fountain -> sips taken
	var worked := {}                    # node -> minute at which it was gathered
	var slain_at := {}                  # room -> minute at which its monsters died

	func to_dict() -> Dictionary:
		var out := {}
		for k: String in SETS:
			if get(k):
				out[k] = get(k).keys().map(func(v: Variant) -> int: return v.y * 100 + v.x if v is Vector2i else v)
		for k: String in TABLES:
			if get(k):
				out[k] = get(k)
		return out

	func load_from(d: Dictionary) -> void:
		for k: String in SETS:
			var of := {}
			for v: float in d.get(k, []):
				of[Vector2i(int(v) % 100, int(v) / 100) if k in ["seen", "secrets", "unlocked", "known_traps", "spent_traps", "passed"] else int(v)] = true
			set(k, of)
		for k: String in TABLES:
			var of := {}
			for v: Variant in d.get(k, {}):
				of[int(v)] = d[k][v] if k == "inspected" else int(d[k][v])
			set(k, of)


var dungeon: Dungeon
var party: Party
var rng: PyRandom
var minutes := 0                        # the clock; whoever owns it sets it before and reads it after a call
var fed := 0.0
var quiet := 0
var depth := 1
var pos: Vector2i
const BOSS_BEYOND := 4                  # levels a boss is worth more than its own
## [level of the floor, how hard the second floor of a block is, the third, its boss]
static var HARD := [[3, 2.0, 1.6, 0.47], [7, 1.9, 1.7, 0.47], [11, 2.2, 2.2, 0.77], [16, 1.6, 1.85, 0.87], [22, 1.7, 1.75, 1.05],
	[30, 2.4, 2.45, 1.25], [38, 2.45, 2.45, 1.22], [46, 2.5, 2.6, 1.25]]

var prev: Vector2i
var state := {}                         # floor -> Known
var fight: Encounter = null
var fight_pack: Dungeon.Pack = null
var over := ""
var beaten := 0                         # floor of the last boss the party has slain here
var closed := 0                         # the floors down to this one stay behind on this visit
var steps := 0
var floating := 0                       # steps left of a Levitate spell
var embers := []                        # what the light had to say
var trial := []                         # [hero, tier, skill] at stake in the fight with a spirit
var fight_depth := 0                    # floor the monsters of the fight come from, if not this one
var hunt := {}                          # hunters on the trail of the party
var _nodes := {}


func _init(of: Dungeon, party_: Party, now: int = 0, seed_: int = 0) -> void:
	dungeon = of
	party = party_
	minutes = now
	rng = Lattice.rng(["delve", dungeon.seed_value, seed_])
	pos = dungeon.floors[0].up
	prev = pos
	for f in dungeon.floors:
		state[f.depth] = Known.new()
	_look()


static func note(kind: String, text: String, more: Dictionary = {}) -> Dictionary:
	return {"kind": kind, "text": text}.merged(more)


# ------------------------------------------------------------ monsters ----
static func _scaled(t: Dictionary, hp: float, damage: float) -> void:
	t.hp = Monster._times(t.hp, hp)
	for b: Dictionary in t.attacks:
		b.dice = Monster._times(b.dice, damage)


## A species at the level the floor asks for. ``solo`` makes it as tough as one that always fights alone.
static func monster_template(key: String, level: int, solo: bool = false, called: String = "", boss: Dungeon.Pack = null, might: float = 1.0) -> Dictionary:
	var base := Monster.template_of(Dungeon.species(key), level)
	if not solo:
		return base
	var t := Monster.derive(base.key, called if called else base.name, level, base.kinds, base.size, [1, 1], -1.0, base.nature)
	t.deathless = true
	if might != 1.0:
		_scaled(t, might, might)
	if boss == null:
		return t
	var titan := boss.variant == "titan"
	_scaled(t, TITAN_HP if titan else BOSS_HP, 1.0)
	t.xp *= 3
	t.rally = boss.gifts
	if boss.variant:                                        # half of what sets a dragon and a goblin apart is taken back
		var even: float = pow(Monster.SIZE_MIGHT[Monster.SIZES.find(t.size)], -0.5)
		_scaled(t, even, even)
		t.ac += Rules.rounded((10 - t.level * 0.55 - t.ac) / 2)
	if titan:
		t.actions = 1 + TITAN_ACTIONS.filter(func(x: int) -> bool: return level >= x).size()
		t.resolve = TITAN_RESOLVE
		for b: Dictionary in t.attacks:
			b.to_hit += Rules.rounded(TITAN_AIM * level)
	elif boss.variant:                                      # it strikes over the heads of its followers
		t.resolve = LEADER_RESOLVE
		for b: Dictionary in t.attacks:
			b.reach = Rules.LONG
	return t


## What part of a full pack comes for a party.
static func pack_scale(living: int, members: int) -> float:
	living = clampi(living, 1, FULL_PARTY)
	members = clampi(members, living, FULL_PARTY)
	return (pow(members / float(FULL_PARTY), 0.5) if members > 1 else 1.0 / FULL_PARTY) * living / members


## How much tougher than in the open those who dwell on a floor are: three floors make a block, the first as it was, the second like dire animals, the
## third harder still, and above all its boss. Only in the Godot game; measured by ``tests/blocks.gd``.
static func hardness(depth_: int, level: int, boss: bool) -> float:
	if not Ranks.on or (depth_ % Dungeon.BOSS_EVERY == 1 and not boss):
		return 1.0
	var col := 3 if boss else 1 if depth_ % Dungeon.BOSS_EVERY == 2 else 2
	for k in range(1, HARD.size()):
		if level <= HARD[k][0]:
			return clampf(remap(level, HARD[k - 1][0], HARD[k][0], HARD[k - 1][col], HARD[k][col]), minf(HARD[k - 1][col], HARD[k][col]), maxf(HARD[k - 1][col], HARD[k][col]))
	return HARD[-1][col]


## The monsters of an encounter in groups, the nearest first. A boss with followers stands behind them. ``hard``: see ``hardness``.
static func spawn_pack(pack: Dungeon.Pack, dice: PyRandom, living: int, members: int, share: float, seed_: int, called: String, hard: float = 1.0) -> Array:
	var scale := share * pack_scale(living, members)
	var groups := []
	var names := ([pack.name] if pack.kind in ["unique", "boss"] else []) + pack.lieutenants
	for i in range(pack.groups.size()):
		var g: Array = pack.groups[i]
		var t := {}
		var n := 1
		if i < names.size():
			t = monster_template(g[0], g[1], true, names[i].get_slice(",", 0), pack if pack.kind == "boss" and i == 0 else null, pack.might)
		else:
			t = Monster.varied(monster_template(g[0], g[1]), Life.aspect_for(seed_, called, Dungeon.species(g[0]), g[1]))
			n = maxi(3 if pack.kind == "horde" else 1, Rules.rounded(g[2] * scale))
		if hard != 1.0:
			_scaled(t, hard, hard)
			t.xp = Rules.rounded(t.xp * maxf(1.0, hard))
		if Ranks.on:
			t.beyond = maxi(0, roundi(4 * log(hard))) + (BOSS_BEYOND if pack.kind == "boss" and i == 0 else 0)
		groups.append(range(n).map(func(k: int) -> Monster: return Monster.spawn(t, dice, "%s %d" % [t.name, k + 1] if n > 1 else t.name)))
	return groups.slice(1) + groups.slice(0, 1) if pack.variant else groups


static func _entourage(pack: Dungeon.Pack) -> String:
	match pack.variant:
		"titan": return " It needs no guards."
		"warlord": return " " + " and ".join(pack.lieutenants.map(func(n: String) -> String: return n.get_slice(",", 0))) + (
			" stand at its side." if pack.lieutenants.size() > 1 else " and its guards stand before it.")
		"queen": return " The floor before it crawls with its brood."
	return ""


# ------------------------------------------------------- what there is ----
func floor_() -> Dungeon.Floor:
	return dungeon.floor_at(depth)


func here() -> Known:
	return state[depth]


func alive() -> Array:
	return party.members.filter(func(m: Hero) -> bool: return m.alive())


## What can be gathered on this floor right now, by place.
func nodes() -> Dictionary:
	if not _nodes.has(depth):
		_nodes[depth] = Gather.nodes(dungeon.seed_value, floor_())
	var worked := here().worked
	var out := {}
	for at: Vector2i in _nodes[depth]:
		var n: Dictionary = _nodes[depth][at]
		if not worked.has(n.id) or minutes - worked[n.id] >= Gather.NODE_DAYS * DAY:
			out[at] = n
	return out


func harvest() -> Array:
	var b := _blocked()
	if b:
		return b
	var node: Dictionary = nodes().get(pos, {})
	if not node:
		return [note("nothing", "There is nothing to gather here.")]
	var take := Gather.work_node(party, node, rng)
	if take.used:
		here().worked[node.id] = minutes
		_tick(take.minutes)
	return [note("gather", take.text, {"items": take.items})]


func passable(at: Vector2i) -> bool:
	var t := floor_().tile(at)
	return t == Dungeon.FLOOR or t == Dungeon.DOOR or (t == Dungeon.SECRET and here().secrets.has(at)) or (t == Dungeon.LOCKED and here().unlocked.has(at))


## What the party knows of a tile: 0 unseen, else the tile; a secret door nobody has found is wall.
func shown(at: Vector2i) -> int:
	if not here().seen.has(at):
		return 0
	var t := floor_().tile(at)
	if t == Dungeon.SECRET and not here().secrets.has(at):
		return Dungeon.WALL
	return Dungeon.DOOR if t == Dungeon.LOCKED and here().unlocked.has(at) else t


## The things the party knows of on this floor: {kind, at, ...}.
func features() -> Array:
	var f := floor_()
	var st := here()
	var out := []
	for at: Vector2i in f.chests:
		if st.seen.has(at):
			out.append({"kind": "chest", "at": at, "open": st.opened.has(f.chests[at].id)})
	for at: Vector2i in f.fountains:
		if st.seen.has(at):
			var w: Dungeon.Fountain = f.fountains[at]
			out.append({"kind": "fountain", "at": at, "dry": st.sips.get(w.id, 0) >= w.sips, "effect": w.kind if st.tasted.has(w.id) else ""})
	for at: Vector2i in st.known_traps:
		if not st.spent_traps.has(at) and f.traps.has(at):
			out.append({"kind": "trap", "at": at, "name": Dungeon.table().floor_traps[f.traps[at].kind][0]})
	var grown := nodes()
	for at: Vector2i in grown:
		if st.seen.has(at):
			out.append({"kind": "node", "at": at, "what": grown[at].kind, "name": grown[at].name})
	if st.seen.has(f.up) and (depth == 1 or depth - 1 > closed):
		out.append({"kind": "stair_up", "at": f.up, "way": stair_way(f, f.up)})
	if f.down != null and st.seen.has(f.down):
		out.append({"kind": "stair_down", "at": f.down, "way": stair_way(f, f.down)})
	var gate: Variant = portal()
	if gate != null and st.seen.has(gate):
		out.append({"kind": "portal", "at": gate})
	return out


## The step with which one walks onto a stair: from the open floor towards the wall behind it.
static func stair_way(f: Dungeon.Floor, at: Vector2i) -> Vector2i:
	var wall := func(d: Vector2i) -> int: return int(f.tile(at + d) in [Dungeon.WALL, Dungeon.SECRET])
	return Records.largest([Vector2i(0, -1), Vector2i(1, 0), Vector2i(0, 1), Vector2i(-1, 0)], func(d: Vector2i) -> int:
		return 4 * (1 - wall.call(-d)) + 2 * wall.call(d) + wall.call(Vector2i(d.y, d.x)) * wall.call(-Vector2i(d.y, d.x)))


# ------------------------------------------------------------- portals ----
## Where on this floor the portal of a slain boss stands: behind its hall, or on the last floor in the hall itself. Null for none.
func portal() -> Variant:
	if beaten < 1:
		return null
	if depth == beaten and depth == dungeon.depth():
		return floor_().gate
	return floor_().gate if depth <= beaten + 1 and depth % Dungeon.BOSS_EVERY == 1 and depth > 1 else null


func _at_portal() -> bool:
	var gate: Variant = portal()
	return gate != null and gate == pos


func _at_down() -> bool:
	var f := floor_()
	return f.down != null and f.down == pos


func leave() -> Array:
	var b := _blocked()
	if b:
		return b
	if not _at_portal():
		return [note("nothing", "There is no portal here.")]
	_tick(STEP_MINUTES)
	over = "left"
	return [note("exit", "The portal lets the party out of %s. It stays open." % dungeon.name)]


## What waits below the stair down of this floor.
func sign_below() -> Dictionary:
	if floor_().down == null:
		return {}
	var below := depth + 1
	var boss := dungeon.floor_at(below).boss
	var guard = boss >= 0 and not state[below].cleared.has(boss)
	return {"depth": below, "level": dungeon.recommended(below), "ready": party.level() >= dungeon.recommended(below), "boss": guard,
		"text": "Floor %d%s: recommended from level %s.%s" % [below, ", home of a boss" if guard else "", dungeon.recommended_text(below),
			" Magic light is smothered down there." if dungeon.smothers(below) else ""]}


# ------------------------------------------------------------- actions ----
func actions() -> Array:
	if fight or over:
		return []
	var f := floor_()
	var st := here()
	var out := ["search", "camp"]
	var c := _chest()
	if c:
		out += ["inspect chest", "open chest"]
		if not st.safe_chests.has(c.id):                     # offered for every chest: only inspecting tells a trap apart
			out.append("disarm chest")
		if c.locked and not st.open_locks.has(c.id):
			out += ["pick lock", "force lock"]
	var w: Dungeon.Fountain = f.fountains.get(pos)
	if w and st.sips.get(w.id, 0) < w.sips:
		out.append("drink")
	if nodes().has(pos):
		out.append("harvest")
	if _known_near():
		out.append("disarm trap")
	if _doors():
		out += ["pick door", "force door"]
	if _seekers():
		out.append("meditate")
	if _at_portal():
		out.append("portal")
	if pos == f.up and (depth == 1 or depth - 1 > closed):
		out.append("ascend")
	if _at_down():
		out.append("descend")
	return out


func do(action: String, who: Hero = null) -> Array:
	if action in WITH_SOMEBODY:
		return call(action.replace(" ", "_"), who)
	return leave() if action == "portal" else call(action.replace(" ", "_"))


func _near(test: Callable, radius: int = 1) -> Array:
	var out := []
	for dy in range(-radius, radius + 1):
		for dx in range(-radius, radius + 1):
			if (dx or dy) and test.call(pos + Vector2i(dx, dy)):
				out.append(pos + Vector2i(dx, dy))
	return out


func _known_near() -> Array:
	return _near(func(p: Vector2i) -> bool: return here().known_traps.has(p) and not here().spent_traps.has(p))


func _doors() -> Array:
	return _near(func(p: Vector2i) -> bool: return floor_().tile(p) == Dungeon.LOCKED and not here().unlocked.has(p))


func _chest() -> Dungeon.Chest:
	var c: Dungeon.Chest = floor_().chests.get(pos)
	return c if c and not here().opened.has(c.id) else null


# -------------------------------------------------------------- hunted ----
## Hunters do not wait in their room when the party has got away: they come after it.
func _hunted(f: Encounter, pack: Dungeon.Pack) -> Array:
	var left := []
	var theirs := []
	for g: Array in f.monsters.groups:
		var part := []
		for m: Monster in g:
			if m.alive() and not m.fled and m.template.nature == "hunter":
				theirs.append(m.attr("spd"))
				if not m.summoned and not f.foes_stay:
					part.append(m.hp / float(m.max_hp))
		left.append(part)
	if left.all(func(p: Array) -> bool: return p.is_empty()):
		return []
	var mine := alive().filter(func(m: Hero) -> bool: return m.can_act()).map(func(m: Hero) -> int: return m.attr("spd"))
	hunt = {"pack": pack.id, "depth": fight_depth if fight_depth else depth, "lead": float(HUNT_LEAD), "pace": clampf(1 + HUNT_PACE * (_mean(theirs) - (_mean(mine) if mine else 1.0)), 0.6, 1.6), "left": left}
	return [note("hunted", "They are hunters, and they are on your trail. Standing still or camping lets them catch up.")]


static func _mean(of: Array) -> float:
	return of.reduce(func(a: float, b: float) -> float: return a + b, 0.0) / of.size()


## The fight with the hunters, once they have reached the party.
func _catch_up(camping: bool = false) -> Array:
	if not hunt:
		return []
	if hunt.lead > HUNT_LOST:
		hunt = {}
		return [note("hunted", "The hunters have lost your trail.")]
	if hunt.lead > 0 and not camping:
		return []
	var f := dungeon.floor_at(int(hunt.depth))
	prev = pos                                              # there is nowhere to fall back to
	for p: Dungeon.Pack in f.packs.values() + f.wandering:
		if p.id == int(hunt.pack):
			return [note("hunted", "The hunters find the camp!" if camping else "The hunters have caught up!")] + _start_fight(p, 1.0, hunt)
	return []


func _tick(n: int) -> void:
	if hunt:
		hunt.lead -= n / float(STEP_MINUTES) * hunt.pace
	minutes += n
	embers += Light.burn(party, n, smothered())


## What the light had to say since it was last asked.
func glow() -> Array:
	var said := embers
	embers = []
	return said.map(func(t: String) -> Dictionary: return note("light", t))


func smothered() -> bool:
	return dungeon.smothers(depth)


func _air() -> Array:
	return [note("smothered", "Something on this floor smothers magic light. Only the flame of a torch burns bright here.")] if smothered() else []


## A step counts like a round for spells, sleep and poison.
func _wear_off() -> void:
	floating = maxi(0, floating - 1)
	for m: Hero in alive():
		if m.has("poisoned") and steps % POISON_BITE == 0 and m.hp > 1:
			m.hp -= 1
		m.tick_conditions()


# -------------------------------------------------------------- chances ----
## [percent, skill used]. ``rating`` is the difficulty of a trap or lock, about 35 to 100.
func _chance(m: Hero, task: String, rating: int, bonus: int = 0) -> Array:
	var skills: Array = Dungeon.table().skills[task]
	if Ranks.on:
		skills = SkillList.task(task, skills)
	var best := [-999, skills[0]]
	for s: String in skills:
		var learns := m.may_learn(s)
		if not learns and s != skills[0]:
			continue
		var v := (APTITUDE_PRIMARY if s in m.cls().primary else APTITUDE_CLASS if learns else 0) + m.skill(s) + m.attr(Rules.entry("skills", s).attribute) + 2 * m.level
		var row := [v + FINDER_BONUS * int(m.legend(s) > 0), s]
		if best < row:
			best = row
	return [clampi(Rules.rounded(best[0] + bonus - 0.7 * (rating - 35)), FINDER_FLOOR if m.legend(best[1]) > 1 else 2, 98), best[1]]


## Margin of an attempt: 0 or more is a success, from which the skill used may improve.
func _roll(m: Hero, task: String, rating: int, bonus: int = 0) -> int:
	var c := _chance(m, task, rating, bonus)
	var margin: int = c[0] - rng.randint(1, 100)
	if margin >= 0:
		m.use_skill(c[1], rng, Rules.rule("lessons_exploring"))
	return margin


func _ablest(task: String) -> Hero:
	var able := alive().filter(func(m: Hero) -> bool: return m.can_act())
	return Records.largest(Party.handy(able if able else alive()), func(m: Hero) -> int: return _chance(m, task, 35)[0])


func _strongest() -> Hero:
	return Records.largest(alive(), func(m: Hero) -> int: return m.attr("str"))


## [hero, percent, skill] of every living member for an action, the best first; empty for actions without a skill.
func odds(action: String) -> Array:
	var rating := _rating(action)
	if rating < 0:
		return []
	var rows := []
	if action in ["force lock", "force door"]:
		rows = alive().map(func(m: Hero) -> Array: return [m, _force_chance(m), "strength"])
	else:
		rows = Party.handy(alive()).map(func(m: Hero) -> Array: return [m] + _chance(m, action, rating, SEARCH_BONUS if action == "inspect chest" else 0))
	return Records.ordered(rows, func(r: Array) -> int: return -r[1])


func _rating(action: String) -> int:
	var c := _chest()
	match action:
		"inspect chest", "disarm chest", "pick lock", "force lock": return c.difficulty if c else -1
		"pick door", "force door": return _door_rating() if _doors() else -1
		"disarm trap":
			var near := _known_near()
			return floor_().traps[near[0]].difficulty if near else -1
	return -1


func _door_rating() -> int:
	return 38 + 4 * floor_().tier


func _force_chance(m: Hero) -> int:
	return clampi(4 * m.attr("str") - 3 * floor_().tier - 15, 5, 85)


func _save(m: Hero, what: Variant, tier: int, difficulty: int) -> bool:
	if what == null:
		return false
	if what == "climbing" and Ranks.on:                      # quick feet are what counts
		what = "spd"
	if what == "climbing":
		return m.skill_check("climbing", rng, difficulty)
	return rng.randint(1, 100) <= clampi(25 + 3 * m.attr(what) + m.level - 3 * tier, 5, 90)


# --------------------------------------------------------------- sight ----
## Marks what the party sees: the whole room it is in, or the tiles around and as far along the passages as its light reaches.
func _look() -> void:
	var f := floor_()
	var seen := here().seen
	var knew := seen.size()
	var room := f.room_of(pos)
	var light := reach()
	if room and light > Light.GLIMMER:
		var b := room.box.grow(1)
		for y in range(b.position.y, b.end.y):
			for x in range(b.position.x, b.end.x):
				seen[Vector2i(x, y)] = true
	for dy in range(-1, 2):
		for dx in range(-1, 2):
			seen[pos + Vector2i(dx, dy)] = true
	for d in WAYS:
		var side := Vector2i(d.y, d.x)
		for k in range(1, light + 1):
			var t := pos + d * k
			seen[t] = true
			seen[t + side] = true
			seen[t - side] = true
			if f.tile(t) != Dungeon.FLOOR:
				break
	if Ranks.on and knew and seen.size() > knew + NEW_GROUND:         # drawing maps is learnt by drawing them
		var by := SkillList.best(party, "mapping")
		if by:
			by.use_skill("mapping", rng, Rules.rule("lessons_exploring"))


# ------------------------------------------------ what the map tells ----
## 0 to 4, by the best mapper of the party: 1 notes what stands around, 2 outlines the next rooms, 3 shows the stairs, 4 the whole floor.
func mapping() -> int:
	return SkillList.party_step(party, "mapping") if Ranks.on else 1


## What the map shows of the things on this floor.
func charted() -> Array:
	var skill := mapping()
	var out := features().filter(func(f: Dictionary) -> bool: return skill > 0 or f.has("way") or f.kind == "portal" or f.at == pos)
	var f := floor_()
	if skill > 2 and Ranks.on:
		for s: Array in [["stair_up", f.up], ["stair_down", f.down]]:
			if s[1] != null and not here().seen.has(s[1]) and (s[0] == "stair_down" or depth == 1 or depth - 1 > closed):
				out.append({"kind": s[0], "at": s[1], "way": stair_way(f, s[1])})
	return out


## Rooms the party has not seen, but its mapper can draw: boxes.
func outlined() -> Array:
	var skill := mapping()
	if skill < 2 or not Ranks.on:
		return []
	var f := floor_()
	var seen := here().seen
	return f.rooms.filter(func(r: Dungeon.Room) -> bool:
		if seen.has(r.box.get_center()):
			return false
		return skill > 3 or f.rooms.any(func(o: Dungeon.Room) -> bool: return seen.has(o.box.get_center()) and o.box.grow(NEXT_ROOM).intersects(r.box))).map(func(r: Dungeon.Room) -> Rect2i: return r.box)


## Where the one with the best Spirit Sense feels creatures: from the second step on those near by, from the fourth on all of the floor.
func felt() -> Array:
	var skill := SkillList.party_step(party, "scouting") if Ranks.on else 0
	if skill < 2:
		return []
	var f := floor_()
	return f.packs.keys().filter(func(id: int) -> bool: return not here().cleared.has(id)).map(func(id: int) -> Vector2i: return f.rooms[id].box.get_center()).filter(func(at: Vector2i) -> bool:
		return skill > 3 or (at - pos).length() <= FEELS)


## Sees again from the same spot, when the light has changed.
func look() -> void:
	_look()


## Tiles the party sees along a passage: by its light, or because somebody who sees in total darkness leads the way.
func reach() -> int:
	var own := Light.reach(party, smothered())
	return maxi(own, DARK_SIGHT) if alive().any(func(m: Hero) -> bool: return Encounter.BLINDNESS[m.sight()][2] == 0) else own


func _wander_chance() -> float:
	return WANDER_CHANCE if party.lit else WANDER_CHANCE * WANDER_UNLIT


func _blocked() -> Array:
	if over:
		return [note("over", "The delve is over.")]
	if fight:
		return after_fight() if fight.winner else [note("fight", "There is a fight to finish first.")]
	if alive().is_empty():
		over = "defeat"
		return [note("defeat", "Nobody is left standing.")]
	return []


# -------------------------------------------------------------- moving ----
## One step. It stops at walls, locked doors and at a trap somebody has just noticed.
func move(d: Vector2i) -> Array:
	var b := _blocked()
	if b:
		return b
	var f := floor_()
	var st := here()
	var to := pos + d
	if f.tile(to) == Dungeon.LOCKED and not st.unlocked.has(to):
		st.seen[to] = true
		return [note("locked", "The door is locked.", {"at": to})]
	if not passable(to):
		return [note("wall", "A wall.")]
	if depth <= closed and not f.rooms[f.boss].box.has_point(to):
		return [note("sealed", "The way back has closed behind the party. Only the portal leads out.")]
	var traps: Dictionary = Dungeon.table().floor_traps
	var trap: Dungeon.Trap = f.traps.get(to)
	var armed := trap != null and not st.spent_traps.has(to)
	if armed and not st.known_traps.has(to):
		var scout := _ablest("notice trap")
		if scout and _roll(scout, "notice trap", trap.difficulty) >= 0:
			st.known_traps[to] = true
			return [note("trap_found", "%s stops the party: %s ahead." % [scout.name, Words.a(traps[trap.kind][0])], {"at": to})]
	var warning := _boss_door(to)
	if warning:
		return [warning]
	prev = pos
	pos = to
	steps += 1
	_tick(STEP_MINUTES)
	if hunt:
		hunt.lead += 1
	_wear_off()
	_look()
	var notes := glow()
	if armed and trap.kind == "pit" and floating > 0:
		st.known_traps[to] = true
		notes.append(note("floated", "The party floats over a pit."))
	elif armed:
		notes += _spring(trap.kind, traps, trap.difficulty, to)
		if fight or over:
			return notes
	notes += _notice_secrets()
	if pos != to:                                           # a teleporter took the party elsewhere
		return notes + _enter_room()
	var met := _enter_room()
	notes += met if met else _catch_up()
	if fight:
		return notes
	if f.fountains.has(to):
		notes.append(note("fountain", "A fountain bubbles here."))
	var grown := nodes()
	if grown.has(to):
		notes.append(note("node", "The party finds %s." % grown[to].name))
	if _chest():
		notes.append(note("chest", "A chest stands here."))
	if _at_down():
		notes.append(note("stairs", "Stairs lead down into the dark. %s" % sign_below().text))
	elif to == f.up:
		notes.append(note("stairs", "Stairs lead up." if depth > 1 else "The stairs lead back to daylight."))
	if f.room_of(to) == null and rng.random() < _wander_chance():
		notes += _wanderers(0.6)
	return notes


## The party stops once before it enters the hall of a living boss, and learns what level it takes.
func _boss_door(to: Vector2i) -> Dictionary:
	var f := floor_()
	var st := here()
	if f.boss < 0 or not f.rooms[f.boss].box.has_point(to) or f.rooms[f.boss].box.has_point(pos) or st.cleared.has(f.boss) or st.warned.has(f.boss):
		return {}
	st.warned[f.boss] = true
	var ready := party.level() >= dungeon.recommended(depth)
	return note("boss_door", "The hall of a boss lies ahead: recommended from level %s. %s" % [dungeon.recommended_text(depth),
		"One more step wakes it." if ready else "The party is only level %d. One more step wakes it." % int(party.level())], {"at": to, "ready": ready})


func _enter_room() -> Array:
	var f := floor_()
	var room := f.room_at(pos)
	if room == null or here().cleared.has(room.id) or not f.packs.has(room.id):
		return []
	var ours: bool = hunt and int(hunt.depth) == depth and int(hunt.pack) == f.packs[room.id].id
	return _start_fight(f.packs[room.id], 1.0, hunt if ours else {})        # its hunters are out, and near


## ``after``: the pack comes after the party, it does not wait in its room.
func _start_fight(pack: Dungeon.Pack, share: float = 1.0, after: Dictionary = {}) -> Array:
	var groups := spawn_pack(pack, rng, alive().size(), party.members.size(), share, dungeon.seed_value, "%d:%d:%d" % [depth, pack.room, pack.id], hardness(depth, floor_().tier, pack.kind == "boss"))
	fight_depth = 0
	if after:                                               # those who are left, with their wounds
		fight_depth = int(after.depth)
		for i in range(mini(groups.size(), after.left.size())):
			groups[i] = groups[i].slice(0, after.left[i].size())
			for k in range(groups[i].size()):
				groups[i][k].hp = maxi(1, Rules.rounded(groups[i][k].max_hp * after.left[i][k]))
		groups = groups.filter(func(g: Array) -> bool: return not g.is_empty())
		hunt = {}
	fight = Encounter.new(party.members, groups, 0, {"rng": PyRandom.new(rng.seed48()), "dark": 0 if pack.kind == "boss" else 2, "unlit": not party.lit,
		"faint": Light.faint(party, smothered())})             # the hall of a boss is lit
	fight.foes_stay = pack.kind == "boss"
	fight_pack = pack
	var count := 0
	for g: Array in groups:
		count += g.size()
	var one: String = groups[0][0].template.name
	var text := "Monsters! %d x %s." % [count, one]
	match pack.kind:
		"boss": text = "%s rises to defend its hall!%s" % [pack.name, _entourage(pack)]
		"unique": text = pack.name + " bars the way!"
		"horde": text = "A horde: %d %s swarm from the dark!" % [count, Words.plural(one.to_lower())]
	return [note("encounter", text, {"pack": pack.kind})]


func _wanderers(share: float) -> Array:
	var packs := floor_().wandering
	return _start_fight(rng.choice(packs), share) if packs else []


## Call when the fight is decided. Slain monsters stay slain; after a flight the party is back where it came from.
func after_fight() -> Array:
	var f := fight
	var pack := fight_pack
	if f == null:
		return []
	if f.winner == "":
		return [note("fight", "The fight is not over.")]
	fight = null
	fight_pack = null
	var sought := trial
	trial = []
	if sought and f.winner == "party":
		var out := [note("victory", "The spirit bows and fades.")]
		for s: Array in sought:
			if s[0].alive():
				out.append(_insight(s[0], s[1], s[2]))
		return out
	if f.winner == "party":
		var notes := [note("victory", "The way is clear.")]
		if pack.room >= 0:
			var home: Known = state[fight_depth if fight_depth else depth]
			home.cleared[pack.room] = true
			home.slain_at[pack.room] = minutes
		if pack.kind == "boss":
			var last := depth == dungeon.depth()
			var fresh := depth > beaten
			beaten = maxi(beaten, depth)
			notes.append(note("boss_slain", "%s is dead. %s" % [pack.name.get_slice(",", 0), "Its hoard is yours." if last else "The stair down lies open."]))
			if fresh and Ranks.on:
				notes += _treasure()
				var luck := Lattice.rng(["pill", dungeon.seed_value, depth])
				var pill := Realms.found(party, pack.level(), luck) if luck.random() < Realms.BOSS_PILL else {}
				if pill:
					alive()[0].give(pill)
					notes.append(note("pill", "In a jade box lies a %s. %s takes it." % [pill.name, alive()[0].name]))
			if fresh:
				notes.append(note("portal", ("A portal opens in the hall and leads out." if last else "Beside the foot of the stair a portal opens and leads out.")
					+ " Whoever leaves comes back in there, and the floors above are closed for good."))
			var skills := {}
			for held: Array in dungeon.trials.values() if last else []:
				for s: String in held:
					skills[Rules.entry("skills", s).name] = true
			var names := skills.keys()
			names.sort()
			if names:
				notes.append(note("trial", "The hall is full of old mastery. Here legends are made in %s." % ", ".join(names)))
			if last and has_ancestor() and alive().any(func(m: Hero) -> bool: return m._seeks_ancestor()):
				notes.append(note("trial", "Something as old as the blood of your party watches in this hall. Meditate, and it will answer."))
		return notes
	if f.winner == "monsters" or alive().is_empty():
		over = "defeat"
		return [note("defeat", "The party has fallen in the dark.")]
	pos = prev
	return [note("fled", "The party runs back the way it came.")] + _hunted(f, pack)


## Now and then a boss has slept on a treasure of fate. It is one that somebody in the party can bind.
func _treasure() -> Array:
	var luck := Lattice.rng(["treasure", dungeon.seed_value, depth])
	var it := Treasure.found(party, luck) if luck.random() < Treasure.FOUND else {}
	if it.is_empty():
		return []
	var whose: Hero = alive().filter(func(h: Hero) -> bool: return Treasure.unfit(h, it) == "")[0]
	it = Unknown.veil(it)
	whose.give(it)
	return [note("treasure", "Among the bones lies something with a soul of its own: %s. %s picks it up. Somebody has to find out what it is before it can bind itself to a hero." % [Rules.a(it.name), whose.name])]


# -------------------------------------------------------------- trials ----
## [hero, tier, skill] of everybody whom this hall can raise above Grandmaster.
func _seekers() -> Array:
	var f := floor_()
	if depth != dungeon.depth() or f.boss < 0 or (not here().cleared.has(f.boss) and beaten < depth):
		return []
	var room := f.room_at(pos)
	if room == null or room.id != f.boss:
		return []
	var out := []
	var able := alive().filter(func(m: Hero) -> bool: return m.can_act())
	for m: Hero in able:
		for s: String in m.skills:
			var t := m.trial_open(s)
			if t and s in dungeon.trials.get(t.key, []):
				out.append([m, t, s])
	for m: Hero in able:
		if m._seeks_ancestor() and has_ancestor():
			out.append([m, {}, "ancestor"])
	return out


## Is the hall of the last boss old enough for the trial of the ancestor?
func has_ancestor() -> bool:
	return dungeon.floors[-1].tier >= ANCESTOR_TIER or dungeon.trials.has("divine")


func _insight(m: Hero, tier: Dictionary, skill: String) -> Dictionary:
	if not tier:
		m.insights["ancestor"] = true
		return note("insight", "%s has stood before the ancestor: the blood can become ancestral." % m.name)
	m.insights["%s:%s" % [tier.key, skill]] = true
	return note("insight", "%s sees what lies beyond mastery: %s can become %s." % [m.name, Rules.entry("skills", skill).name, tier.name])


## Seeks insight in the hall of the last boss. Legends and those who seek their ancestor must face its spirit.
func meditate() -> Array:
	var found := _seekers()
	if found.is_empty():
		return [note("nothing", "The hall is silent.")]
	_tick(60)
	var calm := found.filter(func(s: Array) -> bool: return s[1].get("key", "") == "legendary")
	if calm:
		return calm.map(func(s: Array) -> Dictionary: return _insight(s[0], s[1], s[2]))
	trial = found
	var boss: Dungeon.Pack = floor_().packs[floor_().boss]
	var top: int = found.map(func(s: Array) -> int: return s[0].level).max()
	var name := boss.name.get_slice(",", 0)
	var spirit: Array = Dungeon.table().spirits[dungeon.theme]
	var key: String = boss.groups[0][0]
	var pack := Dungeon.Pack.new(-1, -1, "boss", [[key, maxi(floor_().tier + Dungeon.BOSS_LEVELS_ABOVE, SPIRIT_LEVELS_ABOVE + top), 1], [key, top, int(spirit[0])]], "Spirit of " + name)
	pack.variant = "titan"
	pack.might = spirit[1]
	return [note("trial", "The spirit of %s answers." % name)] + _start_fight(pack)


# ----------------------------------------------------------- searching ----
func _find(p: Vector2i, secret: bool) -> void:
	(here().secrets if secret else here().known_traps)[p] = true
	here().seen[p] = true


## Walking past a secret door: one chance to notice it.
func _notice_secrets() -> Array:
	var st := here()
	var notes := []
	for p: Vector2i in _near(func(q: Vector2i) -> bool: return floor_().tile(q) == Dungeon.SECRET and not st.secrets.has(q) and not st.passed.has(q)):
		st.passed[p] = true
		var scout := _ablest("find secret")
		if scout and _roll(scout, "find secret", 45 + 4 * floor_().tier) >= 0:
			_find(p, true)
			notes.append(note("secret_found", scout.name + " notices a draught: a secret door!", {"at": p}))
	return notes


func _hidden_doors(radius: int) -> Array:
	return _near(func(p: Vector2i) -> bool: return floor_().tile(p) == Dungeon.SECRET and not here().secrets.has(p), radius)


func _hidden_traps(radius: int) -> Array:
	return _near(func(p: Vector2i) -> bool: return floor_().traps.has(p) and not here().known_traps.has(p) and not here().spent_traps.has(p), radius)


## Searches the walls and the floor around the party.
func search() -> Array:
	var b := _blocked()
	if b:
		return b
	var f := floor_()
	var notes := []
	_tick(SEARCH_MINUTES)
	var scout := _ablest("find secret")
	var eyes := _ablest("notice trap")
	for p: Vector2i in _hidden_doors(SEARCH_RADIUS):
		if _roll(scout, "find secret", 35 + 4 * f.tier, SEARCH_BONUS) >= 0:
			_find(p, true)
			notes.append(note("secret_found", scout.name + " finds a secret door!", {"at": p}))
	for p: Vector2i in _hidden_traps(SEARCH_RADIUS):
		if _roll(eyes, "notice trap", f.traps[p].difficulty, SEARCH_BONUS) >= 0:
			_find(p, false)
			notes.append(note("trap_found", "%s spots %s." % [eyes.name, Words.a(Dungeon.table().floor_traps[f.traps[p].kind][0])], {"at": p}))
	if rng.random() < _wander_chance() * SEARCH_MINUTES / 2:
		return notes + _wanderers(0.6)
	return notes if notes else [note("nothing", "The search turns up nothing.")]


# --------------------------------------------------------------- traps ----
func _spring(kind: String, table: Dictionary, difficulty: int, at: Variant = null, opener: Hero = null) -> Array:
	var row: Array = table[kind]                             # name, who is hit, sides of the dice, condition, what saves
	var f := floor_()
	if at != null:
		here().spent_traps[at] = true
		here().known_traps[at] = true
	var notes := [note("trap", Words.upper(Words.a(row[0])) + "!", {"at": at})]
	var up := alive()
	var targets := []
	var unlucky := [rng.choice(up)] if up else []           # always drawn, like in the Python game
	match row[1]:
		"one": targets = unlucky
		"front": targets = up.slice(0, 3)
		"all": targets = up
		"opener": targets = [opener if opener else up[0]] if up else []
	for m: Hero in targets:
		if not m.alive():
			continue
		var saved := _save(m, row[4], f.tier, difficulty)
		if row[2]:
			var dmg := 0
			for _k in range(1 + f.tier / 3):
				dmg += rng.randint(1, int(row[2]))
			dmg = m.take_damage(mini(dmg / 2 if saved else dmg, maxi(1, m.max_hp / 2)))        # no trap fells a healthy adventurer at once
			if dmg:
				notes.append(note("damage", "%s takes %d damage%s" % [m.name, dmg, "." if m.alive() else " and dies."], {"who": m}))
		if row[3] and not saved and m.alive():
			if m.add_condition(row[3], POISON_STEPS if row[3] == "poisoned" else rng.randint(3, 6)):
				notes.append(note("condition", "%s is %s." % [m.name, row[3]], {"who": m}))
	match kind:
		"drain":
			for m: Hero in up:
				for r: String in m.sp:
					m.sp[r][0] /= 2
			notes.append(note("drain", "A cold light pulls the magic out of the party."))
		"teleporter":
			pos = rng.choice(f.rooms.filter(func(r: Dungeon.Room) -> bool: return r.kind in ["room", "entry"])).center()
			prev = pos
			_look()
			notes.append(note("teleport", "The world lurches. The party stands somewhere else."))
		"alarm":
			notes.append(note("alarm", "The noise rolls through the halls."))
			notes += _wanderers(1.0)
	if alive().is_empty():
		over = "defeat"
		notes.append(note("defeat", "Nobody is left standing."))
	return notes


func disarm_trap(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var near := _known_near()
	if near.is_empty():
		return [note("nothing", "There is no trap in reach.")]
	var trap: Dungeon.Trap = floor_().traps[near[0]]
	var traps: Dictionary = Dungeon.table().floor_traps
	who = who if who else _ablest("disarm trap")
	_tick(LOCK_MINUTES)
	var margin := _roll(who, "disarm trap", trap.difficulty)
	if margin >= 0:
		here().spent_traps[near[0]] = true
		return [note("disarmed", "%s disarms the %s." % [who.name, traps[trap.kind][0]])]
	if margin < -FUMBLE_MARGIN:
		return [note("fumble", who.name + " slips!")] + _spring(trap.kind, traps, trap.difficulty, near[0])
	return [note("failed", who.name + " cannot work out the mechanism.")]


# --------------------------------------------------------------- doors ----
func pick_door(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var near := _doors()
	if near.is_empty():
		return [note("nothing", "There is no locked door in reach.")]
	who = who if who else _ablest("pick door")
	_tick(LOCK_MINUTES)
	if _roll(who, "pick door", _door_rating()) >= 0:
		here().unlocked[near[0]] = true
		return [note("unlocked", who.name + " picks the lock.", {"at": near[0]})]
	return [note("failed", who.name + " cannot open the lock.")]


func force_door(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var near := _doors()
	if near.is_empty():
		return [note("nothing", "There is no locked door in reach.")]
	who = who if who else _strongest()
	_tick(STEP_MINUTES)
	who.spend_stamina(4)
	var notes := []
	if rng.randint(1, 100) <= _force_chance(who):
		here().unlocked[near[0]] = true
		notes = [note("unlocked", who.name + " breaks the door open.", {"at": near[0]})]
	else:
		notes = [note("failed", who.name + " throws a shoulder against the door. It holds.")]
	if rng.random() < 0.15:                                 # the noise carries
		notes += _wanderers(0.6)
	return notes


# -------------------------------------------------------------- chests ----
func _shut(c: Dungeon.Chest) -> bool:
	return c.locked and not here().open_locks.has(c.id)


## Looks for a trap. The answer is only as good as the one who looks.
func inspect_chest(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var c := _chest()
	if c == null:
		return [note("nothing", "There is no closed chest here.")]
	who = who if who else _ablest("inspect chest")
	_tick(STEP_MINUTES)
	var armed := "" if here().safe_chests.has(c.id) else c.trap
	var guess := armed
	var kinds: Dictionary = Dungeon.table().chest_traps
	if not here().divined.has(c.id) and _roll(who, "inspect chest", c.difficulty, SEARCH_BONUS) < 0:
		guess = rng.choice([""] + kinds.keys().filter(func(k: String) -> bool: return k != armed))
	here().inspected[c.id] = guess
	return [note("inspected", "%s thinks: %s%s" % [who.name, Words.a(kinds[guess][0]) + "." if guess else "no trap.", " The chest is locked." if _shut(c) else ""], {"guess": guess})]


func disarm_chest(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var c := _chest()
	if c == null:
		return [note("nothing", "There is no closed chest here.")]
	who = who if who else _ablest("disarm chest")
	_tick(LOCK_MINUTES)
	if here().safe_chests.has(c.id):
		return [note("nothing", who.name + " finds nothing to disarm.")]
	var margin := _roll(who, "disarm chest", c.difficulty)
	if margin >= 0:
		here().safe_chests[c.id] = true
		return [note("disarmed", "%s disarms the %s." % [who.name, Dungeon.table().chest_traps[c.trap][0]]) if c.trap else note("nothing", who.name + " is sure: there is no trap.")]
	if c.trap and margin < -FUMBLE_MARGIN:
		return [note("fumble", who.name + " sets it off!")] + _chest_trap(c, who)
	return [note("failed", who.name + " cannot disarm it.")]


func _chest_trap(c: Dungeon.Chest, who: Hero) -> Array:
	here().safe_chests[c.id] = true
	return _spring(c.trap, Dungeon.table().chest_traps, c.difficulty, null, who)


func pick_lock(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var c := _chest()
	if c == null or not _shut(c):
		return [note("nothing", "There is no lock to pick here.")]
	who = who if who else _ablest("pick lock")
	_tick(LOCK_MINUTES)
	if _roll(who, "pick lock", c.difficulty) >= 0:
		here().open_locks[c.id] = true
		return [note("unlocked", who.name + " picks the lock of the chest.")]
	return [note("failed", who.name + " cannot open the lock.")]


## Breaks the chest open. It works more often than picking, but a trap inside goes off.
func force_lock(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var c := _chest()
	if c == null or not _shut(c):
		return [note("nothing", "There is no lock to force here.")]
	who = who if who else _strongest()
	_tick(STEP_MINUTES)
	who.spend_stamina(4)
	if rng.randint(1, 100) > _force_chance(who):
		return [note("failed", who.name + " hammers at the lock. It holds.")]
	here().open_locks[c.id] = true
	var notes := [note("unlocked", who.name + " breaks the lock.")]
	if c.trap and not here().safe_chests.has(c.id):
		notes += _chest_trap(c, who)
	return notes


func open_chest() -> Array:
	var b := _blocked()
	if b:
		return b
	var c := _chest()
	if c == null:
		return [note("nothing", "There is no closed chest here.")]
	if _shut(c):
		return [note("locked", "The chest is locked.")]
	var notes := []
	var at := pos
	if c.trap and not here().safe_chests.has(c.id):
		notes += _chest_trap(c, _ablest("disarm chest"))
		if fight or over or pos != at:                       # alarm, death or teleporter: the chest stays shut
			return notes
	here().opened[c.id] = true
	var loot := Loot.treasure_chest(c.level, rng, c.rich)
	var takers := Party.handy(alive())
	for i in range(takers.size()):
		takers[i].gold += loot.gold / takers.size() + int(i < loot.gold % takers.size())
	var got := []
	for t: Array in loot.items:
		for part: Array in Loot.hand_out(takers, t[0], t[1]):
			got.append([t[0], part[1], part[0]])
	notes.append(note("loot", "In the chest: %s." % Loot.describe(loot.gold, loot.items), {"gold": loot.gold, "items": got}))
	for g: Array in got:
		notes.append(note("item", "%s takes %s." % [g[2].name, Words.stack(g[0], g[1])] if g[2] else "There is no room for %s." % Words.stack(g[0], g[1])))
	return notes


# --------------------------------------------------------------- magic ----
## [hero, spell, most power, whether it helps here] of the spells made for dungeons.
func spells() -> Array:
	var out := []
	for m: Hero in alive() if not fight and not over else []:
		for s: Dictionary in m.castable() if m.can_act() else []:
			if s.key in SPELLS_BELOW and m.max_power(s) > 0:
				out.append([m, s, m.max_power(s), _spell_helps(s.key)])
	return out


func _spell_helps(key: String) -> bool:
	var c := _chest()
	match key:
		"knock_knock": return not _doors().is_empty() or (c != null and _shut(c))
		"divine_trap": return c != null and not here().safe_chests.has(c.id) and not here().divined.has(c.id)
	return key == "detect_secret" or floating == 0


func cast(who: Hero, spell: Dictionary, power: int = 1, target: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	_tick(STEP_MINUTES)
	return magic(Magic.cast_in_camp(who, spell, power, target if target else who, party, rng), who)


func use_item(who: Hero, it: Dictionary, target: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	_tick(STEP_MINUTES)
	return magic(Magic.use_in_camp(who, it, target if target else who, party, rng), who)


## What the events of a spell or a thing do down here.
func magic(events: Array, who: Hero) -> Array:
	var notes := []
	for e: FightEvent in events:
		if e.kind == "utility" and e.detail in SPELLS_BELOW:
			notes += call("_" + e.detail, who, e.amount)
		elif e.text:
			notes.append(note("magic", e.text))
	return notes


func _knock_knock(who: Hero, power: int) -> Array:
	var c := _chest()
	var near := _doors()
	var chest := c != null and _shut(c)
	if not chest and near.is_empty():
		return [note("nothing", "There is no lock in reach.")]
	var rating := c.difficulty if chest else _door_rating()
	if rng.randint(1, 100) > clampi(Rules.rounded(50 + 15 * power + who.level - 0.7 * (rating - 35)), 5, 98):
		return [note("failed", "The lock rattles, but holds.")]
	if chest:
		here().open_locks[c.id] = true
		return [note("unlocked", "The lock of the chest springs open.")]
	here().unlocked[near[0]] = true
	return [note("unlocked", "The door springs open.", {"at": near[0]})]


## Unlike a thief a spell never names a wrong trap.
func _divine_trap(who: Hero, power: int) -> Array:
	var c := _chest()
	if c == null:
		return [note("nothing", "There is no closed chest here.")]
	if rng.randint(1, 100) > clampi(Rules.rounded(60 + 12 * power + who.level - 0.7 * (c.difficulty - 35)), 5, 98):
		return [note("failed", "The vision stays clouded.")]
	var trap := "" if here().safe_chests.has(c.id) else c.trap
	here().divined[c.id] = true
	here().inspected[c.id] = trap
	return [note("inspected", "The spell shows %s." % Words.a(Dungeon.table().chest_traps[trap][0]) if trap else "The spell shows no trap.", {"guess": trap})]


## Shows every secret door and trap within reach.
func _detect_secret(who: Hero, power: int) -> Array:
	var notes := []
	for p: Vector2i in _hidden_doors(3 + 2 * power):
		_find(p, true)
		notes.append(note("secret_found", who.name + " senses a secret door.", {"at": p}))
	for p: Vector2i in _hidden_traps(3 + 2 * power):
		_find(p, false)
		notes.append(note("trap_found", "%s senses %s." % [who.name, Words.a(Dungeon.table().floor_traps[floor_().traps[p].kind][0])], {"at": p}))
	return notes if notes else [note("nothing", "Nothing is hidden near by.")]


func _levitate(_who: Hero, power: int) -> Array:
	floating = maxi(floating, LEVITATE_STEPS * power)
	return [note("floating", "The party rises a hand's breadth off the floor.")]


# ----------------------------------------------------------- fountains ----
static func _points(n: int, what: String) -> String:
	return "%d %s%s" % [n, what, "" if n == 1 else "s"]


## One sip for one member, or for everybody while the fountain lasts.
func drink(who: Hero = null) -> Array:
	var b := _blocked()
	if b:
		return b
	var w: Dungeon.Fountain = floor_().fountains.get(pos)
	var st := here()
	if w == null:
		return [note("nothing", "There is no fountain here.")]
	var notes := []
	var thirsty: Array = [who] if who else alive()
	if st.tasted.has(w.id) and w.kind in ["healing", "mana"] and st.sips.get(w.id, 0) < w.sips:
		thirsty = thirsty.filter(func(m: Hero) -> bool:       # the water is known: no sip is wasted on those who lack nothing
			return m.hp < m.max_hp if w.kind == "healing" else m.sp.values().any(func(p: Array) -> bool: return p[0] < p[1]))
		if thirsty.is_empty():
			var name := who.name if who else "nobody"
			return [note("nothing", "This water closes wounds, but %s %s hurt." % [name, "is not" if who else "is"] if w.kind == "healing"
				else "This water restores spell points, but %s %s any." % [name, "does not need" if who else "needs"])]
	for m: Hero in thirsty:
		if st.sips.get(w.id, 0) >= w.sips:
			notes.append(note("dry", "The fountain has run dry."))
			break
		st.sips[w.id] = st.sips.get(w.id, 0) + 1
		var text := ""
		match w.kind:
			"healing":
				var n := m.heal(m.max_hp)
				text = "%s drinks and regains %s." % [m.name, _points(n, "hit point")] if n else "%s drinks. It is good for wounds, but %s has none." % [m.name, m.name]
			"mana":
				var n := m.restore_spell_points(1000000)
				text = "%s drinks and regains %s." % [m.name, _points(n, "spell point")] if n else "%s drinks. It clears the mind, but %s lacks no spell points." % [m.name, m.name]
			"vigor":
				m.restore_stamina(m.max_stamina)
				for c: String in ["weakened", "slowed", "afraid", "nauseated"]:
					m.cure(c)
				text = m.name + " drinks and feels fresh."
			"purity":
				var cured := ["poisoned", "diseased", "paralyzed", "blinded"].filter(func(c: String) -> bool: return m.cure(c))
				text = m.name + " drinks" + (" and is no longer %s." % ", ".join(cured) if cured else ". Clean water.")
			"poison":                                        # foul water never kills outright
				var dmg := m.take_damage(mini(maxi(0, m.hp - 1), rng.randint(1, 3 + floor_().tier)))
				m.add_condition("poisoned", POISON_STEPS)
				text = "%s drinks, retches and takes %d damage." % [m.name, dmg]
			_:
				m.add_condition("asleep", rng.randint(3, 6))
				m.restore_stamina(m.max_stamina / 2)
				text = m.name + " drinks and sinks to the floor, fast asleep."
		notes.append(note("drink", text))
		if not st.tasted.has(w.id):
			st.tasted[w.id] = true
			notes.append(note("fountain_known", Dungeon.table().fountains[w.kind][0]))
			if w.kind in ["poison", "stupor"] and who == null:      # the others have seen enough
				break
	return notes


# -------------------------------------------------------------- stairs ----
func descend() -> Array:
	var b := _blocked()
	if b:
		return b
	var f := floor_()
	if not _at_down():
		return [note("nothing", "There are no stairs down here.")]
	if f.boss >= 0 and not here().cleared.has(f.boss):
		return [note("guarded", "The boss still guards the stair.")]
	depth += 1
	pos = floor_().up
	prev = pos
	_tick(STEP_MINUTES)
	_look()
	return [note("descend", "Floor %d of %d. The air grows colder." % [depth, dungeon.depth()])] + _air() + _refill()


func ascend() -> Array:
	var b := _blocked()
	if b:
		return b
	if pos != floor_().up:
		return [note("nothing", "There are no stairs up here.")]
	if depth > 1 and depth - 1 <= closed:
		return [note("sealed", "The stair up has closed. Only the portal leads out.")]
	_tick(STEP_MINUTES)
	if depth == 1:
		over = "left"
		return [note("exit", "The party climbs out of %s." % dungeon.name)]
	depth -= 1
	pos = floor_().down
	prev = pos
	_look()
	return [note("ascend", "Back up to floor %d." % depth)] + _air() + _refill()


## Comes into the dungeon, or back into it. A party that has beaten a boss starts at the portal behind it, and the floors above are closed to it;
## otherwise it starts at the top, where cleared rooms stay empty for a while.
func enter() -> Array:
	over = ""
	hunt = {}
	closed = beaten
	depth = mini(closed + 1, dungeon.depth())
	pos = portal() if closed else floor_().up
	prev = pos
	_look()
	var text := "The party enters %s." % dungeon.name
	if closed == dungeon.depth():
		text = "The portal takes the party to the last hall of %s. Nothing is left to fight here." % dungeon.name
	elif closed:
		text = "The portal takes the party to floor %d of %s." % [depth, dungeon.name]
	for d in range(closed + 1, mini(closed + Dungeon.BOSS_EVERY, dungeon.depth()) + 1):
		state[d].warned.clear()
	return [note("enter", text)] + _air() + _refill()


## A boss is back after a week for every danger tier of the land, for those who have not beaten it, and its hoard with it.
func _boss_returns() -> void:
	var f := floor_()
	var st := here()
	if f.boss < 0 or not st.cleared.has(f.boss) or beaten >= depth:
		return
	if minutes - st.slain_at.get_or_add(f.boss, minutes) < BOSS_RETURN_DAYS * dungeon.danger * DAY:
		return
	st.cleared.erase(f.boss)
	st.slain_at.erase(f.boss)
	for at: Vector2i in f.chests:
		if f.rooms[f.boss].box.has_point(at):
			for known: Dictionary in [st.opened, st.safe_chests, st.open_locks, st.divined, st.inspected]:
				known.erase(f.chests[at].id)


## On arrival at a floor: rooms whose monsters died long enough ago have new ones. Chests stay empty.
func _refill() -> Array:
	_boss_returns()
	var f := floor_()
	var st := here()
	var room := f.room_of(pos)
	var back := []
	for r: int in st.cleared:
		var since: int = st.slain_at.get_or_add(r, minutes)
		if r != f.boss and f.packs.has(r) and (room == null or r != room.id) and minutes - since >= REFILL_HOURS * dungeon.danger * 60:
			back.append(r)
	for r: int in back:
		st.cleared.erase(r)
		st.slain_at.erase(r)
	return [note("refilled", "Fresh tracks: new monsters have moved in here.")] if back else []


# ------------------------------------------------------------- resting ----
static func _night(now: int) -> bool:
	return now % DAY < 5 * 60 or now % DAY >= 21 * 60


## Sleeps in the dungeon. A cleared room is the safest place there is, but the wandering monsters of the floor may still find it.
func camp() -> Array:
	var b := _blocked()
	if b:
		return b
	if hunt and hunt.lead <= HUNT_LOST:
		return _catch_up(true)
	var f := floor_()
	var room := f.room_of(pos)
	var danger := maxf(1.0, f.tier * (0.5 if room and (here().cleared.has(room.id) or not f.packs.has(room.id)) else 1.0))
	var night := Camp.new(party, minutes, fed)
	night.rng = rng
	night.fence()
	var found := false
	for _h in range(Camp.HOURS):
		if minutes >= quiet and night.disturbed(danger, _night(minutes), false, false) and _prowlers(danger):
			found = true
			quiet = minutes + Camp.AMBUSH_PAUSE * 60
			break
		minutes += 60
		night.hour(minutes)
	if found:
		night.ambush()
	else:
		night.wake(minutes)
	fed = night.fed_hours
	var notes := night.log.map(func(line: String) -> Dictionary: return note("rest", line))
	if found:
		notes += _wanderers(0.6)
		if fight and night.barrier:
			fight.raise(night.barrier)
	return notes


## Whether one of the wanderers of the floor is of a kind that finds a camp. The dice are those of the Python game.
func _prowlers(danger: float) -> bool:
	var keys := {}
	for p in floor_().wandering:
		for g: Array in p.groups:
			keys[g[0]] = true
	var names := keys.keys()
	names.sort()
	var pool := []
	for k: String in names:
		var s := Dungeon.species(k)
		if not s.benign:
			pool.append([s, 1.0 / names.size() * (3.0 if _night(minutes) and s.kind in Camp.NIGHT_KINDS else 1.0)])
	if pool.is_empty():
		return false
	var sp := Fauna._pick(pool, rng.random())
	rng.randint(int(sp.group[0]), int(sp.group[1]))
	rng.random()
	return danger > 0


# -------------------------------------------------------------- saving ----
func to_dict() -> Dictionary:
	var floors := {}
	for d: int in state:
		var k: Dictionary = state[d].to_dict()
		if k:
			floors[d] = k
	return {"level": dungeon.surface_level, "depth": depth, "x": pos.x, "y": pos.y, "px": prev.x, "py": prev.y, "over": over, "steps": steps, "floating": floating,
		"beaten": beaten, "closed": closed, "hunt": hunt, "floors": floors}


func load_from(d: Dictionary) -> void:
	depth = clampi(int(d.depth), 1, dungeon.depth())
	pos = Vector2i(int(d.x), int(d.y))
	prev = Vector2i(int(d.px), int(d.py))
	over = d.over
	steps = int(d.steps)
	floating = int(d.floating)
	beaten = int(d.beaten)
	closed = int(d.closed)
	hunt = d.hunt
	for k: String in d.floors:
		if state.has(int(k)):
			state[int(k)].load_from(d.floors[k])
	rng = Lattice.rng(["delve", dungeon.seed_value, "loaded", steps])


## Steps along known passable tiles to a place; empty when there is no way.
func path_to(target: Vector2i) -> Array:
	var came := {pos: Vector2i.ZERO}
	var line: Array[Vector2i] = [pos]
	var k := 0
	while k < line.size() and not came.has(target):
		var p := line[k]
		k += 1
		for d in WAYS:
			if not came.has(p + d) and passable(p + d) and here().seen.has(p + d):
				came[p + d] = d
				line.append(p + d)
	var out := []
	while came.has(target) and target != pos:
		out.push_front(came[target])
		target -= came[target]
	return out
