class_name Encounter
extends RefCounted
## A fight in rounds, in the manner of Wizardry. See ``worldgen/rpg/combat.py``.
##
## Everybody picks an ``Order``, then all are carried out by initiative. The party stands in two rows, the monsters in groups one behind the other.
## By the rules of the Python game (for the others see ``Ranks``) a short weapon reaches from the front row to the first two groups, an extended one from any row, a thrown one to the third group; bows,
## breath and spells reach everything. Every swing is three rolls: to hit, to penetrate, damage.
##
##     var e := Encounter.against(party, [[species, level, aspect], ...], seed)
##     var events := e.play({hero: Order.of(Order.ATTACK, 0)})      # heroes without an order act on their own

const KEEN_SENSES := ["animal", "undead", "dragon"]         # who finds the hidden
const LIGHT_BEARERS := ["humanoid", "outlaw"]
const BLINDNESS := {"day": [0, 10, 25], "night": [0, 0, 25], "dark": [0, 0, 0]}
const UNSEEN := [30, 15]                                    # percent to surprise foes without a light, those with keen senses less
const FANGS := [0, 30, 40, 50]                              # gifts of the blood by stage: percent of hits that poison ...
const FURY := [0, 10, 20, 30]                               # ... of attacks followed by another
const CLAWS := [0, 1, 2, 3]                                 # ... of killing blows, whatever the level of the foe
const MIRAGE := [0, 10, 15, 20]                             # ... of blows that strike an image
const PACK_HIT := [0, 5, 8, 12]                             # where a companion has struck this round
const PACK_DAMAGE := [0, 10, 25, 40]
const STONE_ROUNDS := [0, 2, 3, 4]
const SUNLIGHT := [0, 30, 45, 60]                           # percent a round to blind
const SHAPE_DAMAGE := 25                                    # percent, of the dragon shape
const SHAPE_HIDE := 15
const BREATH_SLOWS := 35
const BREATHS := {"water": "frost", "earth": "dust and stone", "air": "lightning"}
const SHACKLES := ["asleep", "paralyzed", "afraid", "charmed"]
const RALLY_CHANCE := 0.7                                   # that a leader who could help its followers does so
const SWARM_LIMIT := 9
const FULL_FORCE := [0, 75, 100]
const MERCY_SHARE := 0.25                                   # a boss below this share of its hit points can be killed outright
const STAY_HIDDEN := 50
enum { IN_DARKNESS, BEFORE_COMBAT, IN_COMBAT, HIDE_AND_STRIKE }
const VERBS := {"swing": "swings", "thrust": "thrusts", "bash": "bashes", "melee": "flails", "throw": "throws", "shoot": "shoots", "punch": "punches",
	"kick": "kicks", "lash": "lashes", "bite": "bites", "claw": "claws", "sting": "stings", "touch": "touches"}


class Host:
	var groups: Array = []
	var clouds: Array = []                                  # lying on the groups of this side: {spell, power, caster, group, turns}

	func _init(of: Array) -> void:
		groups = of.filter(func(g: Array) -> bool: return not g.is_empty()).map(func(g: Array) -> Array: return g.duplicate())

	func actors() -> Array:
		var out := []
		for g: Array in groups:
			out.append_array(g)
		return out

	func standing() -> Array:
		return actors().filter(func(a: Actor) -> bool: return a.in_fight())

	func live_groups() -> Array:
		return groups.filter(func(g: Array) -> bool: return g.any(func(a: Actor) -> bool: return a.in_fight()))

	func group_of(a: Actor) -> Array:
		for g: Array in groups:
			if a in g:
				return g
		return []

	func row_of(a: Actor) -> int:
		var live := live_groups()
		for i in range(live.size()):
			if a in live[i]:
				return i
		return 99


var rng: PyRandom
var heroes: Host
var monsters: Host
var members: Array = []
var party_level := 1
var came := 1                         # how many of the party were alive when the fight began
var round_no := 0
var winner := ""                     # "party", "monsters", "fled", or "" while undecided
var award_xp := true
var opening: Array = []              # what happened before the first round
var ambushed := false                # the foes cannot act in the first round
var dark := false
var gloom := 0                       # what the party's own eyes must cope with
var foes_stay := false               # they do not leave their place, so nobody follows a party that runs
var flee_tries := 0
var xp_each := 0                     # of a won fight ...
var gold := 0
var shares := {}                     # hero -> experience
var loot: Array = []                 # [item, count, hero or null for no room]
var _ev: Array = []
var _struck := {}                    # foe -> {who has hit it this round}
var _stoned := {}
var _held := 0                       # the first rank that somebody holds
var _riposted := {}
var _volleyed := {}
var _fled_round := 0
var _runners := 0
var _given := {}                     # leader -> {command: times}
var _rallied := {}                   # leader -> [[follower, condition]] it gave


## A fight against creatures: rows of [species, level, aspect], or [template]. Those of a kind form a group.
static func against(party: Party, creatures: Array, seed_: int, with: Dictionary = {}) -> Encounter:
	var spawning := Lattice.rng(["spawn", seed_])
	var groups := {}
	for c: Array in creatures:
		var t: Dictionary = c[0] if c.size() == 1 else Monster.template_of(c[0], c[1], c[2])
		var kin: String = t.key + "|" + t.aspect
		if not groups.has(kin):
			groups[kin] = []
		groups[kin].append(Monster.spawn(t, spawning))
	for g: Array in groups.values():
		for i in range(g.size() if g.size() > 1 else 0):
			g[i].name += " %d" % (i + 1)
	var e := Encounter.new(party.members, groups.values(), seed_, with)
	e.home = party
	return e


var ranks := false                   # three ranks of two, see ``Ranks``
var barrier := {}                    # what stands around the party: {"left", "most"}, see ``Talismans``
var shield := {}                     # what stands around the foes: {"left", "most", "level"}, see ``Dispel``
var weaving := {}                    # {"by", "strength"} of a formation that a foe is laying this round
var _warded := {}                    # the foes that have raised their barrier
var laying := []                     # [who, how strong] of a formation that is being laid this round
var _answered := false               # has a helper of the hero answered the blow that falls now? only one does
var home: Party = null               # where a tamed beast goes
var tamed := []                      # [who tamed it, the wild beast]
var joined := []                     # the beasts that have come along
var swaps := []                      # [a, b] of all that have changed places in this fight
var studied := {}                    # number of a group of monsters that somebody has inspected -> {who: how often}


## ``with``: dark (1 by moonlight, 2 in total darkness), unlit (the party has no light), faint (its light only glimmers),
## surprised (no moment to hide before the fight), rng (its own dice).
func _init(of: Array, foes: Array, seed_: int, with: Dictionary = {}) -> void:
	rng = with.rng if with.has("rng") else Lattice.rng(["encounter", seed_, of.size()])
	members = Array(of, TYPE_NIL, "", null)
	ranks = Ranks.on
	heroes = Host.new([members.slice(0, Party.FRONT), members.slice(Party.FRONT)])
	if ranks:                                               # empty ranks count too
		var held := {}
		heroes.groups = Ranks.NAMES.map(func(_n: String) -> Array: return [])
		for m: Hero in members:
			var at := m.place if m.place >= 0 and not held.has(m.place) else range(Party.SIZE).filter(func(k: int) -> bool: return not held.has(k) and not members.any(func(o: Hero) -> bool: return o.place == k))[0] as int
			held[at] = true
			m.place = at
			heroes.groups[Ranks.of(at)].append(m)
	monsters = Host.new(foes)
	var levels := 0
	for m: Hero in members:
		m.conditions.erase("reborn")
		levels += m.level
	party_level = Rules.rounded(levels / float(members.size()))
	came = maxi(1, members.filter(func(m: Hero) -> bool: return m.alive()).size())
	var deep: int = with.get("dark", 0)
	dark = deep > 0 and not monsters.actors().any(func(t: Actor) -> bool: return _is_any(t, LIGHT_BEARERS))
	var unlit: bool = with.get("unlit", false)
	gloom = 0 if not dark else deep if unlit else int(with.get("faint", false))
	if not with.get("surprised", false):
		for m: Hero in members:
			if m.can_act() and m.stealth() >= (IN_DARKNESS if dark else BEFORE_COMBAT):
				_hide(m, true)
		_ambush(unlit)
	if ranks:
		_held = maxi(0, heroes.groups.find_custom(func(g: Array) -> bool: return not g.is_empty()))
	opening = _ev


static func _is_any(a: Actor, kinds: Array) -> bool:
	return kinds.any(func(k: String) -> bool: return k in a.kinds)


## A legend of Shadow Arts brings the party close unseen, or the darkness does: the foes miss the first round.
func _ambush(unlit: bool) -> void:
	for m: Hero in members:
		if m.can_act() and m.legend("ninjutsu"):
			ambushed = true
			_say("ambush", m, null, "%s leads the party into an ambush. The foes are taken unawares." % m.name)
			return
	if monsters.actors().any(func(t: Actor) -> bool: return t is Monster and t.template.get("sight", "") == "dark"):
		return                                              # these see without any light
	if unlit and gloom and members.all(func(m: Hero) -> bool: return not m.alive() or BLINDNESS[m.sight()][gloom] == 0):
		if rng.randint(1, 100) <= UNSEEN[int(monsters.actors().any(_is_keen))]:
			ambushed = true
			_say("ambush", null, null, "Without a light the party comes unseen. The foes are taken unawares.")


static func _is_keen(t: Actor) -> bool:
	return t.deathless() or _is_any(t, KEEN_SENSES)


func _say(kind: String, actor: Actor, target: Actor, text: String, amount: int = 0, detail: String = "") -> void:
	_ev.append(FightEvent.new(kind, actor, target, amount, text, detail))


# ----------------------------------------------------------- geometry ----
func side_of(a: Actor) -> Host:
	return heroes if heroes.group_of(a) else monsters


func _other(s: Host) -> Host:
	return monsters if s == heroes else heroes


func foes_of(a: Actor) -> Host:
	return side_of(a) if a.has("charmed") else _other(side_of(a))


func allies_of(a: Actor) -> Host:
	return _other(side_of(a)) if a.has("charmed") else side_of(a)


## The weapon range needed for one to strike the other.
func distance(a: Actor, b: Actor) -> int:
	var mine := side_of(a)
	if mine == side_of(b):
		return Rules.SHORT if b in mine.group_of(a) else Rules.EXTENDED
	var row := monsters.row_of(b if mine == heroes else a)
	if ranks:
		var rank := rank_of(a) if mine == heroes else heroes.row_of(b)       # the foes come up to the first rank that is held
		if rank == 1 and mine == monsters and a is Monster and ("flying" in a.kinds or a.template.size == "huge"):
			rank = 0                                        # it comes over the front, or reaches past it
		return maxi([Rules.SHORT, Rules.EXTENDED, Rules.THROWN][mini(rank, 2)], Rules.SHORT if row < 2 else Rules.THROWN if row == 2 else Rules.LONG)
	if row >= 2:
		return Rules.LONG if row >= 3 else Rules.THROWN
	return Rules.SHORT if heroes.row_of(a if mine == heroes else b) == 0 else Rules.EXTENDED


## The rank somebody of the party stands in, whether the ones before it are held or not.
func rank_of(a: Actor) -> int:
	var g := heroes.group_of(a)
	return heroes.groups.find(g) if g else 99


## Ranks other than its own with room for one more. The fallen hold no place.
func free_ranks(h: Actor) -> Array:
	return range(heroes.groups.size()).filter(func(r: int) -> bool: return ranks and r != rank_of(h) and heroes.groups[r].filter(func(m: Actor) -> bool: return m is Hero and m.in_fight()).size() < Ranks.WIDE)


## Are these two at arm's length?
func contact(a: Actor, b: Actor) -> bool:
	return ranks and not barrier and not shield and side_of(a) != side_of(b) and heroes.row_of(a if side_of(a) == heroes else b) == 0 and monsters.row_of(b if side_of(a) == heroes else a) == 0


## The numbers of the living groups of foes that a spell of this one reaches, the nearest first.
func aims(a: Actor, s: Dictionary) -> Array:
	var groups := foes_of(a).live_groups()
	var all := range(groups.size())
	if not ranks or not a is Hero or s.target not in Ranks.AIMED or a.has("charmed"):
		return all
	return all.filter(func(i: int) -> bool: return _fighting(groups[i]).any(func(t: Actor) -> bool: return distance(a, t) <= Ranks.reach(s)))


func _in_range(a: Actor, s: Dictionary) -> bool:
	return not Magic.hostile(s) or not aims(a, s).is_empty()


func reachable(a: Actor, reach: int) -> Array:
	var out := foes_of(a).standing().filter(func(t: Actor) -> bool: return t != a and distance(a, t) <= reach)
	var seen := out.filter(func(t: Actor) -> bool: return not t.has("hidden"))
	return seen if seen else out


func _group(a: Actor, index: int) -> Array:
	var groups := foes_of(a).live_groups()
	return groups[clampi(index, 0, groups.size() - 1)] if groups else []


## The group a player has aimed at: by one of its creatures, or by its number.
func _group_of(a: Actor, target: Variant) -> Array:
	if not target is Actor:
		return _group(a, target if target != null else 0)
	for g: Array in foes_of(a).groups:
		if target in g:
			return g
	return []


static func _fighting(group: Array) -> Array:
	return group.filter(func(t: Actor) -> bool: return t.in_fight())


# ------------------------------------------------------------ options ----
## What a hero can do this round: {attack_groups, spells: [spell, most power], items, equip, hide, breathe, dispel, berserk}. Groups are numbers in ``live_groups``.
func options(h: Hero) -> Dictionary:
	var reach := 0
	for p: Dictionary in Qi.profiles(h):
		reach = maxi(reach, p.reach)
	var groups := foes_of(h).live_groups()
	var spells := []
	var far := []                                           # those that reach nobody from here
	for s: Dictionary in _spells_now(h):
		(spells if _in_range(h, s) else far).append([s, h.max_power(s)])
	var items := {}
	var barred := {}                                        # talismans beyond its skill
	for it: Dictionary in h.inventory:
		if usable(it):
			(items if Talismans.handles(h, it) else barred)[it.key] = it
	return {"attack_groups": range(groups.size()).filter(func(i: int) -> bool: return _fighting(groups[i]).any(func(t: Actor) -> bool: return distance(h, t) <= reach)),
		"spells": spells, "far": far, "items": items.values(), "barred": barred.values(), "lay": Talismans.can_lay(h, home) and laying.is_empty() and barrier.get("left", 0) < Talismans.strength(h), "equip": _spare_weapons(h) + _spare_shots(h), "hide": h.stealth() >= (HIDE_AND_STRIKE if h.has("hidden") else IN_COMBAT),
		"breathe": _can_breathe(h), "dispel": "dispel" in h.abilities, "berserk": "berserk" in h.abilities,
		"tame": range(groups.size()).filter(func(i: int) -> bool: return not tameable(h, groups[i]).is_empty()),
		"swap": heroes.actors().filter(func(m: Actor) -> bool: return ranks and m is Hero and m.in_fight() and rank_of(m) != rank_of(h)), "step": free_ranks(h), "command": Bonds.commands(h) if ranks else [], "undo": Dispel.open(self, h)}


static func usable(it: Dictionary) -> bool:
	return (it.spell or it.effect) and it.kind != "treasure" and not Realms.is_pill(it)


func _spells_now(a: Actor) -> Array:
	if a.has("silenced") and a.legend("oratory") < 2:
		return []
	return a.castable().filter(func(s: Dictionary) -> bool: return s.kind != "utility" and a.max_power(s) > 0)


# ------------------------------------------------------------ a round ----
## Plays one round. ``orders``: hero -> ``Order``. Returns what happened.
func play(orders: Dictionary = {}) -> Array:
	if winner:
		return []
	round_no += 1
	_ev = []
	for d: Dictionary in [_riposted, _volleyed, _struck]:
		d.clear()
	for m: Actor in members:
		if m is Hero:                                       # a squad of guards fights here, too
			Companion.new_round(m)
	var plan := []
	for a: Actor in heroes.actors() + monsters.actors():
		if not a.in_fight() or (ambushed and round_no == 1 and a not in members):
			continue
		var order: Order = orders[a] if orders.has(a) else auto_order(a)
		var first := 100 * int(round_no == 1 and a.higher_dao() == "silent_lightning")
		plan.append([-a.initiative(rng) - first, rng.random(), a, order])
		if order.kind == Order.DEFEND:
			a.add_condition("defending", 1)
		for _k in range(a.template.actions - 1 if a is Monster else 0):
			var more := auto_order(a)
			if more.kind == Order.RALLY and order.kind == Order.RALLY:
				more = Order.of(Order.ATTACK)               # one command a round
			if more.kind != Order.DEFEND:
				plan.append([-a.initiative(rng), rng.random(), a, more])
	_runners = plan.filter(func(p: Array) -> bool: return p[3].kind == Order.FLEE and p[2] in members).size()
	for p: Array in Records.ordered(plan, func(p: Array) -> Array: return [p[0], p[1]]):
		if winner or _decided():
			break
		_act(p[2], p[3])
	if winner == "":
		_end_of_round()
		_decided()
	return _ev


## Both sides fight it out by themselves. Returns all events.
func run(most: int = 60) -> Array:
	var out := opening.duplicate()
	while winner == "" and round_no < most:
		out.append_array(play())
	return out


func _decided() -> bool:
	if winner:
		return true
	if monsters.standing().is_empty():
		winner = "party"
	elif heroes.standing().is_empty():
		winner = "monsters"
	else:
		return false
	_finish()
	return true


func _finish() -> void:
	heroes.clouds.clear()
	monsters.clouds.clear()
	for m: Hero in members:
		for c: String in ["hidden", "defending", "blinking", "berserk", "cheated_death", "reborn", "beast_shape", "stone_shape", "charmed"]:
			m.conditions.erase(c)
	if winner == "monsters":
		_say("defeat", null, null, "The party has fallen.")
	if winner == "party":
		_share_out()
	_lead_home()


## Experience, gold and what the fallen leave.
func _share_out() -> void:
	for m: Actor in monsters.actors():
		if m is Monster and m.alive() and m.has("stoned"):
			m.die()                                         # what has turned to stone is beaten like the others
	var fallen := monsters.actors().filter(func(m: Actor) -> bool: return m is Monster and (not m.alive() or was_tamed(m)) and not m.summoned)
	var up := members.filter(func(m: Hero) -> bool: return m.alive())
	var total := 0
	for m: Hero in up:
		var sum := 0.0
		for f: Monster in fallen:
			sum += f.template.xp * Rules.xp_share(maxi(m.level, party_level) if ranks else m.level, f.level, members.size())
		sum *= Rules.few(members.size())
		sum /= came if ranks else up.size()                  # who falls does not make the others learn more
		if ranks:                                           # one fight never teaches more than one level
			sum = minf(sum, m.xp_for(m.level + 1) - m.xp_for(m.level))
		shares[m] = int(sum + 1e-6)
		total += shares[m]
	xp_each = Rules.rounded(total / float(maxi(1, up.size())))
	var alike := shares.values().all(func(n: int) -> bool: return n == shares.values()[0])
	_say("victory", null, null, "The party is victorious and gains %s%d experience each." % ["" if alike else "about ", xp_each] if fallen else "The foes are gone.", xp_each)
	var drop := Loot.of_fallen(fallen.filter(func(m: Monster) -> bool: return not was_tamed(m)), rng, up)
	gold = drop.gold
	if gold and up:
		var purses := Party.handy(up)
		for i in range(purses.size()):
			purses[i].gold += gold / purses.size() + int(i < gold % purses.size())
		_say("loot", null, null, "The party finds %d gold." % gold, gold)
	for found: Array in drop.items if up else []:
		for part: Array in Loot.hand_out(up, found[0], found[1]):
			loot.append([found[0], part[1], part[0]])
			_say("loot", null, part[0], Loot.handed_text(found[0], part[0], part[1]), part[1], found[0].key)
	if award_xp:
		for m: Hero in up:
			for u: Dictionary in m.gain_xp(shares[m], true, rng):
				_say("level_up", m, null, "%s reaches %s." % [m.name, Hero.gains_text(u)], u.level)


# --------------------------------------------------------- one action ----
func _act(a: Actor, order: Order) -> void:
	if not a.in_fight():
		return
	if a.has("asleep"):
		if rng.randint(1, 100) <= Rules.rule("wake_chance"):
			a.cure("asleep")
			_say("wake", a, null, "%s wakes up." % a.name)
		return
	if not a.can_act():
		return
	if a.has("nauseated") and rng.random() < 0.4:
		return _say("lost", a, null, "%s retches." % a.name, 0, "nauseated")
	if a.has("afraid") and rng.random() < 0.5:
		if not a is Hero and not a.deathless() and rng.random() < 0.4:              # a boss never leaves its hall
			a.fled = true
			return _say("flee", a, null, "%s runs away." % a.name)
		return _say("lost", a, null, "%s cowers in fear." % a.name, 0, "afraid")
	if a.has("insane"):
		var luck := rng.random()
		if luck < 0.34:
			return _say("lost", a, null, "%s babbles." % a.name, 0, "insane")
		if luck < 0.67:
			var mates := side_of(a).standing().filter(func(o: Actor) -> bool: return o != a and distance(a, o) == 0)
			if mates:
				return _attack(a, Order.of(Order.ATTACK, rng.choice(mates)), true)
	if ranks and a is Hero and order.target is Monster and not order.target.in_fight():
		_turn_to(a, order)
	match order.kind:
		Order.ATTACK:
			_attack(a, order)
			_along(a, order.target)
		Order.CAST:
			_cast(a, order)
			if Magic.hostile(order.spell):
				_along(a, order.target)
		Order.USE: _use(a, order)
		Order.EQUIP: _equip(a, order)
		Order.DEFEND: _say("defend", a, null, "%s parries." % a.name)
		Order.HIDE: _hide(a)
		Order.BREATHE: _breathe(a, order)
		Order.DISPEL: _dispel(a, order)
		Order.RALLY: _rally(a, Rules.entry("commands", order.command))
		Order.FLEE: _flee(a)
		Order.INSPECT: _inspect(a, order)
		Order.SWAP: _swap(a, order.target)
		Order.TAME: _tame(a, order)
		Order.STEP: _step(a, order.target)
		Order.LAY: _lay(a)
		Order.COMMAND: _command(a, order)
		Order.UNDO: _undo(a, order)


## The foe an order was meant for is gone: it goes to the nearest one that it can reach, first to those of the same kind.
func _turn_to(a: Actor, order: Order) -> void:
	if order.kind not in [Order.ATTACK, Order.CAST, Order.USE, Order.BREATHE, Order.DISPEL, Order.INSPECT, Order.TAME]:
		return
	var s: Dictionary = order.spell if order.spell else Rules.entry("spells", order.item.spell) if order.item.get("spell") else {}
	if s and not Magic.hostile(s):
		return
	var reach := Rules.LONG
	if order.kind == Order.ATTACK:
		reach = Qi.profiles(a).map(func(p: Dictionary) -> int: return p.reach).max() if Qi.profiles(a) else 0
	elif order.kind == Order.CAST and s.target in Ranks.AIMED:
		reach = Ranks.reach(s)
	var was: Actor = order.target
	var open := reachable(a, reach)
	if order.kind == Order.DISPEL:
		open = open.filter(func(t: Actor) -> bool: return "undead" in t.kinds)
	if open.is_empty():
		return
	var kin := monsters.group_of(was)
	order.target = Records.smallest(open, func(t: Actor) -> Array: return [int(t not in kin), distance(a, t), monsters.actors().find(t)])
	if s.is_empty() or s.target == "one" or order.target not in kin:
		_say("turn", a, order.target, "%s is gone: %s turns to %s." % [was.name, a.name, order.target.name])


## An independent weapon strikes along with its hero.
func _along(a: Actor, wanted: Variant) -> void:
	if not ranks or not a is Hero or not a.in_fight() or a.has("charmed"):
		return
	for prof: Dictionary in Treasure.blows(a):
		for _k in range(prof.attacks):
			var t := _pick_target(a, wanted, Rules.LONG)
			if t == null:
				t = _pick_target(a, null, Rules.LONG)
			if t == null:
				return
			_extra_blow(a, t, prof, "along", "The %s of %s strikes along." % [prof.name, a.name])


## A hero tells one of its bonds how to help from now on.
func _command(a: Actor, order: Order) -> void:
	for one: Bonds.Helper in Bonds.helpers(a):
		if is_same(one.of, order.target) and Bonds.settle(a, one.of, order.command):
			return _say("command", a, null, "%s commands %s: %s." % [a.name, one.name if one.of is Beast else "the " + one.name, Bonds.called(order.command).to_lower()])
	_say("lost", a, null, "Nobody listens to %s." % a.name)


## Two heroes change places, for the turn of the first.
func _swap(a: Actor, b: Variant) -> void:
	if not b is Hero or not b.in_fight() or rank_of(a) == rank_of(b):
		return _say("lost", a, null, "%s stays in place." % a.name)
	_exchange(a, b)
	swaps.append([a, b])
	_say("swap", a, b, "%s and %s change places. %s stands in %s now." % [a.name, b.name, a.name, _where(a)])


## A hero walks to a free place of another rank, for its turn.
func _step(a: Actor, rank: int) -> void:
	if rank not in free_ranks(a):
		return _say("lost", a, null, "%s stays in place." % a.name)
	var there: Array = heroes.groups[rank]
	var fallen := there.filter(func(m: Actor) -> bool: return m is Hero and not m.in_fight())
	if fallen and there.filter(func(m: Actor) -> bool: return m is Hero).size() >= Ranks.WIDE:
		_exchange(a, fallen[0])
	else:
		heroes.group_of(a).erase(a)
		there.append(a)
		a.place = range(rank * Ranks.WIDE, (rank + 1) * Ranks.WIDE).filter(func(k: int) -> bool: return not there.any(func(m: Actor) -> bool: return m != a and m is Hero and m.place == k))[0]
	swaps.append([a, null])
	_say("swap", a, null, "%s walks to %s." % [a.name, _where(a)])


func _where(a: Actor) -> String:
	return ["front", "the middle", "the back"][mini(rank_of(a), 2)]


func _exchange(a: Actor, b: Actor) -> void:
	var g := heroes.group_of(a)
	var h := heroes.group_of(b)
	var i := g.find(a)
	var k := h.find(b)
	g[i] = b
	h[k] = a
	var at: int = a.place
	a.place = b.place
	b.place = at


## Nobody moves up by itself. When the last hero of the first held rank has fallen, the foes come to the next one.
func _mind_the_gap() -> void:
	var held := heroes.groups.find_custom(func(g: Array) -> bool: return g.any(func(m: Actor) -> bool: return m.in_fight()))
	if held > _held:
		_say("gap", null, null, "Nobody holds %s any more. The foes press on to %s." % [["the front", "the middle"][held - 1], ["", "the middle", "the back"][held]])
	_held = held


## Gives up a turn to learn all about a group. Only in the Godot game, see ``Lore``.
func _inspect(a: Actor, order: Order) -> void:
	for i in range(monsters.groups.size()):
		var g: Array = monsters.groups[i]
		if order.target in g and g.any(func(m: Actor) -> bool: return m.in_fight()):
			var by: Dictionary = studied.get_or_add(i, {})
			by[a] = by.get(a, 0) + 1
			return _say("inspect", a, null, "%s studies the %s." % [a.name, Words.plural(g[0].template.name).to_lower()], i)
	_say("lost", a, null, "%s finds nobody left to study." % a.name)


# ------------------------------------------------------------ leaders ----
func _followers(leader: Actor) -> Array:
	return side_of(leader).standing().filter(func(a: Actor) -> bool: return a != leader and not a.has("charmed"))


## The largest group behind the leader's call: where newcomers join.
func _brood_group(leader: Actor) -> Array:
	var packs := side_of(leader).groups.filter(func(g: Array) -> bool: return leader not in g and not g.any(func(a: Actor) -> bool: return a.deathless()))
	return Records.largest(packs, func(g: Array) -> int: return g.size()) if packs else []


## The command that would help the followers now, "" for none.
func _command_for(leader: Monster) -> String:
	if leader.has("silenced") or leader.has("charmed"):
		return ""
	var mates := _followers(leader)
	var useful := []
	for key: String in leader.template.rally:
		var c := Rules.entry("commands", key)
		if _given.get(leader, {}).get(key, 0) >= c.limit:
			continue
		var good := false
		if c.calls:
			var group := _brood_group(leader)
			good = not group.is_empty() and _fighting(group).size() <= SWARM_LIMIT - 2 * c.calls
		elif c.heal:
			var now := 0
			var full := 0
			for m: Actor in mates:
				now += m.hp
				full += m.max_hp
			good = not mates.is_empty() and now < 0.7 * full
		else:
			good = not mates.is_empty() and 2 * mates.filter(func(m: Actor) -> bool: return m.has(c.condition)).size() < mates.size()
		if good or 3 * mates.filter(func(m: Actor) -> bool: return m.has("asleep") or m.has("afraid")).size() > mates.size():
			useful.append(key)
	return rng.choice(useful) if useful else ""


func _rally(leader: Monster, c: Dictionary) -> void:
	if leader.has("silenced"):
		return _say("lost", leader, null, "%s commands without a voice." % leader.name, 0, "silenced")
	if leader.has("charmed"):
		return
	var mates := _followers(leader)
	if mates.is_empty() and not c.calls:
		return _say("lost", leader, null, "%s calls, but no one is left to answer." % leader.name)
	if not _given.has(leader):
		_given[leader] = {}
	_given[leader][c.key] = _given[leader].get(c.key, 0) + 1
	_say("rally", leader, null, c.text.replace("{leader}", leader.name), mates.size(), c.key)
	if c.calls:
		var group := _brood_group(leader)
		for _k in range(mini(c.calls, SWARM_LIMIT - _fighting(group).size()) if group else 0):
			var m := Monster.spawn(group[0].template, rng, "%s %d" % [group[0].template.name, group.size() + 1])
			m.summoned = true                               # worth neither experience nor loot
			group.append(m)
	for m: Actor in mates:
		m.cure("asleep")                                    # nobody sleeps through this voice
		m.cure("afraid")
		if c.heal:
			m.heal(maxi(1, Rules.rounded(m.max_hp * c.heal)))
		elif c.condition and m.add_condition(c.condition, c.turns, c.strength):
			if not _rallied.has(leader):
				_rallied[leader] = []
			_rallied[leader].append([m, c.condition])


## The gifts of a leader die with it.
func _lose_heart() -> void:
	for leader: Actor in _rallied.keys():
		if leader.in_fight():
			continue
		var touched: Array = _rallied[leader].filter(func(r: Array) -> bool: return r[0].in_fight() and r[0].has(r[1]))
		_rallied.erase(leader)
		for r: Array in touched:
			r[0].cure(r[1])
		if touched:
			_say("lose_heart", leader, null, "With %s gone, its followers lose heart." % leader.name)


# ------------------------------------------------------------- attack ----
func _pick_target(a: Actor, wanted: Variant, reach: int) -> Actor:
	var open := reachable(a, reach)
	if wanted is Actor:
		if wanted.in_fight() and distance(a, wanted) <= reach:
			return wanted
		open = side_of(wanted).group_of(wanted).filter(func(t: Actor) -> bool: return t in open)
	elif wanted is int:
		open = _group(a, wanted).filter(func(t: Actor) -> bool: return t in open)
	elif open:
		var nearest: int = open.map(func(t: Actor) -> int: return distance(a, t)).min()
		open = open.filter(func(t: Actor) -> bool: return distance(a, t) == nearest)
	return rng.choice(open) if open else null


static func _mode(mode: String, part: int) -> int:
	return Rules.table("modes").get(mode, [0, 0, 0])[part]


func to_hit_chance(a: Actor, t: Actor, prof: Dictionary, mode: String) -> int:
	var v: float = a.to_hit_base() + prof.to_hit + Rules.MODE_STEP * _mode(mode, 0)
	v += 5 * a.strength("blessed") + 5 * a.strength("enchanted") + 5 * a.strength("empowered")
	v -= 30 * int(a.has("blinded")) + 15 * int(a.has("irritated")) + 10 * int(a.has("afraid")) + 10 * a.strength("weakened")
	v += 20 * int(a.has("hidden"))
	if gloom and a is Hero:
		v -= BLINDNESS[a.sight()][gloom]
	v -= Rules.rule("to_hit_per_ac") * _armour(a, t)
	if Qi.own(prof) >= Rules.THROWN:
		v -= t.strength("missile_shield")
		if Qi.own(prof) == Rules.LONG and a is Hero and contact(a, t) and not a.legend("eagle_eye") and not Qi.steps_back(a, prof):
			v -= Ranks.CLOSE_SHOT
	elif "flying" in t.kinds or "flying" in t.abilities:
		v -= 5
	var pack := a.gift("pack")
	if pack and _companion_struck(a, t):
		v += PACK_HIT[pack]
	return int(clampf(v, Rules.rule("to_hit_min"), Rules.rule("to_hit_max")))


## How well armoured the target is against this attacker, in points of armour class below 10.
func _armour(a: Actor, t: Actor) -> float:
	var v: float = 10 - t.armor_class()
	var full: int = Rules.rule("armour_full")
	if v > full:
		v = (v + full) / 2
	return v * 2 / 3 if v > 0 and a.higher_dao() == "sharpness" else v


## The second roll of a swing: does the blow get through armour or hide?
func penetrate_chance(a: Actor, t: Actor, prof: Dictionary, mode: String) -> int:
	if a.legend(prof.skill) > 1 or (prof.skill == "firearms" and a.higher_dao() == "living_metal"):
		return 100
	var step := _mode(mode, 1) + a.strength("enchanted")
	return int(clampf(100 - Rules.rule("penetrate_per_ac") * _armour(a, t) + Rules.MODE_STEP * step + a.dao_mod("pierce"), Rules.rule("penetrate_min"), 100))


## ``free``: the blow at a party that failed to run away. It is aimed at one of them, never a breath at all.
func _attack(a: Actor, order: Order, friendly_fire: bool = false, free: bool = false) -> void:
	var profiles := Qi.profiles(a)
	if profiles.is_empty():
		return
	if not a is Hero:                                       # a monster uses one of its attack forms per round
		var usable_ := profiles.filter(func(p: Dictionary) -> bool: return friendly_fire or not reachable(a, p.reach).is_empty())
		if free:
			var aimed := usable_.filter(func(p: Dictionary) -> bool: return not p.area)
			usable_ = aimed if aimed else usable_
		if usable_.is_empty():
			return _say("wait", a, null, "%s cannot reach anyone." % a.name)
		profiles = [rng.choice(usable_)]
	var berserk := order.berserk and "berserk" in a.abilities
	if berserk:
		a.add_condition("berserk", 1)
	var how := {"backstab": a.has("hidden"), "berserk": berserk, "cleaved": false}
	var struck := false
	if a is Hero and a.equipment.weapon != null and a.shots_left() == 0:
		_say("no_ammo", a, null, "%s has nothing left to shoot with the %s." % [a.name, a.equipment.weapon.name])
	for prof: Dictionary in profiles:
		if prof.get("area", false):
			_area_attack(a, prof, order.target)
			struck = true
			continue
		var mode: String = order.mode if a is Hero and order.mode and not prof.offhand and order.mode in a.weapon_modes() else prof.mode
		var attacks: int = prof.attacks
		if "lightning" in a.abilities and not prof.offhand and rng.random() < 0.10 + a.level * 0.01:
			attacks += 1
			_say("lightning", a, null, "%s strikes like lightning!" % a.name)
		var fury := a.gift("fury")
		if fury and rng.randint(1, 100) <= FURY[fury]:
			attacks += 1
			_say("fury", a, null, "%s strikes again in fury." % a.name)
		var target: Actor = null
		var spent := false
		for _k in range(attacks):
			if not a.can_act() or spent:
				break
			if target == null or not target.in_fight():
				target = order.target if friendly_fire else _pick_target(a, order.target, prof.reach)
			if target == null:
				if not struck:
					_say("wait", a, null, "%s cannot reach anyone." % a.name)
				break
			struck = true
			if ranks and distance(a, target) > Qi.own(prof) and not prof.has("qi"):
				var tier := Qi.tier(a, Qi.skill(prof))
				prof.qi = Qi.FORCE[tier]
				_say("qi", a, null, "%s sends qi through the %s." % [a.name, prof.name.to_lower()], Qi.COST[tier])
				a.spend_stamina(Qi.COST[tier])
			for _s in range(prof.swings):
				if not target.in_fight() or not a.can_act():
					break
				if a.spend_stamina(prof.stamina * Rules.rule("swing_stamina")):
					_say("exhausted", a, null, "%s collapses from exhaustion." % a.name)
					break
				if prof.uses:
					if not a.spend_shot(prof.uses):
						spent = true
						break
					if not a.count(prof.uses):
						_say("no_ammo", a, null, "%s has used the last %s." % [a.name, Rules.item(prof.uses).name], 0, prof.uses)
				if _swing(a, target, prof, mode, how):
					break
			if not target.alive() and prof.skill == "sword" and a.branch("sword") == "cleaver" and not how.cleaved:
				how.cleaved = true
				var near := reachable(a, prof.reach).filter(func(t: Actor) -> bool: return t != target)
				if near:
					_extra_blow(a, rng.choice(near), prof, "cleave", "%s's blow carries on." % a.name)
		if target != null and Qi.own(prof) >= Rules.THROWN:
			_second_shot(a, target, prof)
	if how.backstab:
		var night := a.higher_dao() == "night"
		var stay := STAY_HIDDEN * int(night) + STAY_HIDDEN / (2 if night else 1) * int(a.legend("ninjutsu") > 1)
		if stay and rng.randint(1, 100) <= stay:
			_say("hide", a, null, "%s is gone again before the blow is understood." % a.name)
		else:
			a.cure("hidden")


## One swing at a target, and what a spirit beast at its side has to say to it. True when it was a killing blow.
func _swing(a: Actor, t: Actor, prof: Dictionary, mode: String, how: Dictionary) -> bool:
	var had := t.hp
	var killed := _strike(a, t, prof, mode, how)
	if not killed and not _answered and Qi.own(prof) < Rules.THROWN and not prof.has("qi") and t.alive() and a.in_fight() and side_of(a) != side_of(t):
		var c := Companion.ready(t, "counter")
		if c:
			_bite(c, t, a)
			if t.hp < had:
				Companion.hurt(c, t, Rules.rounded((had - t.hp) * Companion.WEAR), _ev)
	return killed


## A spirit beast strikes back for its hero.
func _bite(c: Beast, h: Hero, foe: Actor) -> void:
	var prof: Dictionary = c.attack_profiles()[0]
	if rng.randint(1, 100) > to_hit_chance(c, foe, prof, prof.mode) or rng.randint(1, 100) > penetrate_chance(c, foe, prof, prof.mode):
		return _say("miss", h, foe, "%s leaps at %s and misses." % [c.name, foe.name], 0, prof.mode)
	var dmg := maxi(1, _blow(c, foe, Rules.rounded(Rules.roll(prof.dice, rng) * Companion._of(c, Companion.BITE) / 100.0)))
	_say("hit", h, foe, "%s strikes back at %s for %d." % [c.name, foe.name, dmg], dmg, prof.mode)
	Magic.apply_damage(foe, dmg, h, _ev, rng)
	var fangs := c.gift("fangs")
	if fangs and foe.alive() and rng.randint(1, 100) <= FANGS[fangs]:
		Magic.inflict(foe, "poisoned", 4, 1 + c.level / 3, h, _ev)
	var left := c.dao_strike()
	if left[0] and foe.alive() and rng.randint(1, 100) <= left[1]:
		Magic.inflict(foe, left[0], 3, 1 + c.level / 5, h, _ev)


func _strike(a: Actor, t: Actor, prof: Dictionary, mode: String, how: Dictionary) -> bool:
	var chance := to_hit_chance(a, t, prof, mode)
	_answered = false
	var helpless := t.helpless()
	var mirage := t.gift("mirage")
	if mirage and not helpless and rng.randint(1, 100) <= MIRAGE[mirage]:
		_say("miss", a, t, "%s strikes an image of %s." % [a.name, t.name], 0, "image")
		return false
	if not helpless and rng.randint(1, 100) > chance:
		_say("miss", a, t, "%s %s at %s and misses." % [a.name, _verb(mode), t.name], 0, mode)
		_parried(t, a)
		return false
	if not helpless and rng.randint(1, 100) > penetrate_chance(a, t, prof, mode):
		_say("glance", a, t, "%s's blow glances off %s." % [a.name, t.name], 0, mode)
		_parried(t, a)
		return false
	if Monk.is_one(t) and not helpless and rng.randint(1, 100) <= Monk.dodge(t):
		_say("miss", a, t, "%s steps aside, and the blow of %s meets nothing." % [t.name, a.name], 0, mode)
		return false
	var helper := Companion.ready(t, "dodge")
	if helper:
		_answered = true
		if rng.randint(1, 100) <= Companion.leap(helper):
			_say("miss", a, t, "%s pulls %s out of the way of %s." % [helper.name, t.name, a.name], 0, "pulled")
			return false
	var more := _mode(mode, 2)
	if mode in ["bash", "kick"] and a is Hero:
		more += maxi(0, a.damage_bonus())                   # strength counts twice
	var dmg := Rules.roll(prof.dice, rng) + more
	var force := maxi(a.skill("power_strike") / 2, FULL_FORCE[a.legend("power_strike")])
	if force and rng.randint(1, 100) <= force:
		dmg = prof.dice[0] * prof.dice[1] + prof.dice[2] + more
	dmg = maxi(1, dmg)
	if helpless and not t.has("defending"):
		dmg *= Rules.rule("helpless_damage")
	if mode == "melee":
		dmg *= 2
	if how.backstab:
		dmg *= Rules.rule("backstab_damage") + int(a.branch("ninjutsu") == "assassin")
	if how.berserk:
		dmg *= 2
	if Qi.own(prof) >= Rules.THROWN and a.legend("eagle_eye") > 1 and rng.random() < 0.25:
		dmg *= 2
	dmg = maxi(1, _blow(a, t, dmg) * int(prof.get("qi", 100)) / 100)
	var weak := Knowing.to_crit(a, t)
	if weak and rng.randint(1, 100) <= weak:
		dmg *= 2
		_say("weak_spot", a, t, "A critical hit: %s knows where %s is weak." % [a.name, t.name])
	var through := _stop(a, t, dmg)
	if through == 0:
		return false
	dmg = through
	var guarded := false
	if not _answered:
		guarded = Companion.free_for(t, "guard") != null
		dmg = Companion.share(t, dmg, "guard", _ev) if guarded else Treasure.ward(t, dmg, _ev)
		_answered = dmg < through
	if helper:
		Companion.hurt(helper, t, Rules.rounded(dmg * Companion.WEAR), _ev)
	_say("hit", a, t, "%s %s %s for %d." % [a.name, _verb(mode), t.name, dmg], dmg, mode)
	if prof.skill and is_worthy(a, t) and a.use_skill(prof.skill, rng):
		_say("skill", a, null, "%s improves in %s." % [a.name, Rules.entry("skills", prof.skill).name if ranks else prof.skill.replace("_", " ")], 1, prof.skill)
	var crit: int = prof.crit + a.killing_blow(helpless, how.backstab) - t.level / 2
	if guarded:                                             # what stands between them spoils the aim
		crit = 0
	if crit > 0 and a.branch("kirijutsu") == "headsman" and t.hp < t.max_hp / 2:
		crit += 5
	var claws := a.gift("claws")
	if claws and Qi.own(prof) < Rules.THROWN:
		crit = maxi(0, crit) + CLAWS[claws]
	var sever := a.legend("kirijutsu")
	var luck := rng.randint(1, 100) if crit > 0 and (sever or not t.crit_immune()) else 1000
	var critical := luck <= crit
	if critical and (not t.deathless() or (sever > 1 and t.hp < t.max_hp * MERCY_SHARE)) and not Magic.rebirth(t, a, _ev):
		t.die()
		_say("critical", a, t, "%s kills %s with a single blow!" % [a.name, t.name])
		_say("death", a, t, "%s dies." % t.name)
		return true
	Magic.apply_damage(t, dmg, a, _ev, rng)
	if critical and t.alive():                              # a boss: the blow goes deep, but not deep enough
		Magic.grievous_wound(t, dmg * (Rules.rule("wound_damage") - 1), a, _ev, rng)
	if t.alive() and crit < luck and luck <= crit + 10 and a.branch("kirijutsu") == "nerve_strike" and not t.deathless():
		Magic.inflict(t, "paralyzed", 1, 1, a, _ev)
	var fangs := a.gift("fangs")
	if fangs and t.alive() and rng.randint(1, 100) <= FANGS[fangs]:
		Magic.inflict(t, "poisoned", 4, 1 + a.level / 3, a, _ev)
	var left := a.dao_strike()
	if left[0] and t.alive() and rng.randint(1, 100) <= left[1]:
		Magic.inflict(t, left[0], 3, 1 + a.level / 5, a, _ev)
	if t.alive() and prof.condition and rng.randint(1, 100) <= prof.chance:
		if rng.randint(1, 100) > (clampi(t.resist(prof.realm), 0, 90) if prof.realm else 0):
			var cond: String = prof.condition
			var turns := Rules.PERMANENT if cond in ["stoned", "diseased"] else 6 if cond == "poisoned" else rng.randint(2, 4)
			Magic.inflict(t, cond, turns, 1 + a.level / 5, a, _ev)
	return false


static func _verb(mode: String) -> String:
	return VERBS.get(mode, "attacks")


func _companion_struck(a: Actor, t: Actor) -> bool:
	return _struck.get(t, {}).keys().any(func(o: Actor) -> bool: return o != a)


## Damage of a blow that got through, after the Dao and the blood of both. The target counts as struck from now on.
func _blow(a: Actor, t: Actor, dmg: int) -> int:
	dmg = dmg * (100 + a.dao_mod("damage")) / 100 - t.dao_mod("guard")
	var more := SHAPE_DAMAGE * int(a.has("beast_shape"))
	if a is Hero:
		more += Realms.boon(a, "might")
	var pack := a.gift("pack")
	if pack and _companion_struck(a, t):
		more += PACK_DAMAGE[pack]
	if not _struck.has(t):
		_struck[t] = {}
	_struck[t][a] = true
	var less := 100 - t.body_mod("physical")
	if t.has("beast_shape"):
		less = less * (100 - SHAPE_HIDE) / 100
	var stone := t.gift("stone")
	if stone and not _stoned.has(t) and t.hp - dmg < t.max_hp / 2 and t.alive():
		_stoned[t] = true
		t.add_condition("stone_shape", STONE_ROUNDS[stone])
		_say("gift", t, null, "The skin of %s turns to stone." % t.name, 0, "stone")
	if t.has("stone_shape"):
		less /= 2
	var share := (100 + more) * less
	if share == 10000:
		return dmg
	var exact := dmg * share / 10000.0
	return int(exact) + int(rng.random() < exact - int(exact))                      # small blows count, too


## The Dao of the Storm: once a round another foe is shot at as well.
func _second_shot(a: Actor, t: Actor, prof: Dictionary) -> void:
	if a.higher_dao() != "storm" or _volleyed.has(a) or not a.can_act():
		return
	var others := reachable(a, prof.reach).filter(func(o: Actor) -> bool: return o != t)
	if others and (not prof.uses or a.spend_shot(prof.uses)):
		_volleyed[a] = true
		_extra_blow(a, rng.choice(others), prof, "volley", "%s looses a second shot." % a.name)


## One plain swing outside the order of the round: a riposte, or a blow that carries on.
func _extra_blow(a: Actor, t: Actor, prof: Dictionary, kind: String, text: String) -> void:
	_say(kind, a, t, text)
	if rng.randint(1, 100) > to_hit_chance(a, t, prof, prof.mode) or rng.randint(1, 100) > penetrate_chance(a, t, prof, prof.mode):
		return _say("miss", a, t, "%s misses %s." % [a.name, t.name], 0, prof.mode)
	var dmg := maxi(1, _blow(a, t, Rules.roll(prof.dice, rng)) * int(prof.get("share", 100)) / 100)
	_say("hit", a, t, "%s %s %s for %d." % [a.name, _verb(prof.mode), t.name, dmg], dmg, prof.mode)
	Magic.apply_damage(t, dmg, a, _ev, rng)


func _riposte(a: Actor, attacker: Actor) -> void:
	if a.branch("sword") != "duelist" or _riposted.has(a) or not a.can_act() or not attacker.in_fight():
		return
	for prof: Dictionary in a.attack_profiles():
		if prof.skill == "sword":
			if distance(a, attacker) <= prof.reach:
				_riposted[a] = true
				_extra_blow(a, attacker, prof, "riposte", "%s strikes back." % a.name)
			return


## A blow that did not get through is practice for the shield arm, and an opening for a duelist.
func _parried(t: Actor, attacker: Actor) -> void:
	if side_of(t) != side_of(attacker):
		_riposte(t, attacker)
	if t is Hero and t.can_act() and is_worthy(t, attacker) and t.equipment.offhand and t.equipment.offhand.kind == "shield":
		t.use_skill("shield", rng)


## Is anyone left on the other side the actor can still learn from?
func is_worthy_fight(a: Actor) -> bool:
	return foes_of(a).standing().any(func(t: Actor) -> bool: return is_worthy(a, t))


## Measured by the average level of the party, so who levels fast goes on learning beside slower friends.
func is_worthy(a: Actor, foe: Actor) -> bool:
	return a.is_worthy(foe, party_level if a in members else INF)


## A rank of the party is narrow: what is meant for all of it also gets one of the next.
func _spread(a: Actor, group: Array, struck: Array) -> Array:
	if not ranks or struck.is_empty() or side_of(a) == heroes or group not in heroes.groups:
		return struck
	var live := heroes.live_groups()
	var at := live.find(group)
	var next := _fighting(live[at + 1] if at + 1 < live.size() else live[at - 1] if at > 0 else [])
	return struck + [rng.choice(next)] if next else struck


func _area_attack(a: Actor, prof: Dictionary, wanted: Variant) -> void:
	var group := []
	if wanted is Actor:
		group = side_of(wanted).group_of(wanted)
	else:
		var groups := foes_of(a).live_groups()
		if groups:
			group = groups[clampi(wanted if wanted is int else rng.below(groups.size()), 0, groups.size() - 1)]
	var victims := _spread(a, group, _fighting(group))
	if victims.is_empty():
		return
	if prof.has("cry"):                                     # of a dire animal: no wound, but nobody is the same after it
		_say("breath", a, null, "%s %s!" % [a.name, prof.cry], 0, prof.realm)
		for t: Actor in victims:
			if t.alive() and rng.randint(1, 100) <= prof.chance and rng.randint(1, 100) > clampi(t.resist(prof.realm), 0, 90):
				Magic.inflict(t, prof.condition, 2, 1, a, _ev)
		return
	_say("breath", a, null, "%s breathes %s!" % [a.name, BREATHS.get(prof.realm, prof.realm)], 0, prof.realm)
	for t: Actor in victims:
		var dmg := Rules.roll(prof.dice, rng)
		var r := t.resist(prof.realm)
		if r >= 100:
			continue
		r = clampi(r, 0, 90)
		if rng.randint(1, 100) <= r:
			dmg = (dmg + 1) / 2
		dmg = _stop(a, t, dmg)
		if dmg == 0:
			continue
		dmg = Companion.share(t, dmg, "ward", _ev)
		_say("hit", a, t, "%s takes %d." % [t.name, dmg], dmg, "breath")
		Magic.apply_damage(t, dmg, a, _ev, rng)
		if prof.condition and a is Hero and t.alive() and rng.randint(1, 100) <= prof.chance and rng.randint(1, 100) > r:
			Magic.inflict(t, prof.condition, 3, 1, a, _ev)


# -------------------------------------------------------------- magic ----
static func _worst(of: Array) -> Actor:
	return Records.smallest(of, func(a: Actor) -> float: return a.hp / float(a.max_hp))


func _targets(a: Actor, s: Dictionary, power: int, wanted: Variant) -> Array:
	var allies := allies_of(a)
	match s.target:
		"self", "none":
			return [a]
		"party":
			return allies.actors().filter(func(m: Actor) -> bool: return m.alive() and not m.fled)
		"ally":
			if wanted is Actor:
				return [wanted]
			var pool := allies.actors().filter(func(m: Actor) -> bool: return m.alive() == (s.kind != "resurrect"))
			if pool.is_empty():
				return []
			return [pool[0] if s.kind == "resurrect" else _worst(pool)]
		"all":
			return foes_of(a).standing()
	var group := []
	if wanted is Actor:
		group = side_of(wanted).group_of(wanted)
	else:
		group = _group(a, wanted if wanted is int else 0)
	var live := _fighting(group)
	if live.is_empty():
		return []
	if s.target != "one":
		live = _spread(a, group, live)
	if s.target == "one":
		return [wanted if wanted is Actor and wanted in live else rng.choice(live)]
	if s.target == "groupN":
		rng.shuffle(live)
		if wanted is Actor and wanted in live:
			live.erase(wanted)
			live.push_front(wanted)
		return live.slice(0, 2 + power)
	return live                                             # group, cloud


func _cast(a: Actor, order: Order, free: bool = false) -> void:
	var s := order.spell
	var power := order.power
	var evil := Magic.hostile(s)
	if not free:
		if a.has("silenced") and a.legend("oratory") < 2 and not a.mixes(s):
			return _say("lost", a, null, "%s cannot speak the spell." % a.name, 0, "silenced")
		power = mini(power, a.max_power(s))
		if power < 1:
			return _say("lost", a, null, "%s lacks the power for %s." % [a.name, s.name])
	var wanted: Variant = order.target
	if ranks and evil and not free and a is Hero and s.target in Ranks.AIMED:
		var open := aims(a, s)
		if open.is_empty():
			return _say("wait", a, null, "%s stands too far back for %s." % [a.name, s.name])
		var groups := foes_of(a).live_groups()
		var at: int = wanted if wanted is int else range(groups.size()).filter(func(i: int) -> bool: return wanted in groups[i]).reduce(func(_x: int, i: int) -> int: return i, -1)
		if at not in open and not (wanted is Actor and at < 0):
			wanted = open[0]
	var targets := _targets(a, s, power, wanted)
	if evil and targets.is_empty():
		return _say("wait", a, null, "%s finds no target." % a.name)
	var splash := []
	if not free and s.target in ["group", "groupN"] and a.spell_mods(s).has("splash"):
		var groups := foes_of(a).live_groups()
		for i in range(groups.size() if groups.size() > 1 else 0):
			if targets[0] in groups[i]:
				splash = _fighting(groups[(i + 1) % groups.size()])
	_ev.append_array(Magic.cast(a, s, power, targets, rng, free, self, splash))
	if ranks and not free and a is Hero and a.alive() and s.key in Ranks.BURSTS and targets.any(func(t: Actor) -> bool: return contact(a, t)):
		_backlash(a, s, power)
	if evil:
		a.cure("hidden")


## What bursts at arm's length comes back in part. It never kills.
func _backlash(a: Actor, s: Dictionary, power: int) -> void:
	var dmg := Rules.roll(s.params.get("dice", [1, 6, 0]), rng, power) / Ranks.BACKLASH
	dmg = mini(a.hp - 1, Rules.rounded(dmg * (100 - clampi(a.resist(s.realm), 0, 100)) / 100.0))
	if dmg > 0:
		_say("spell_damage", a, a, "Too close! %s takes %d from the %s." % [a.name, dmg, s.name], dmg, s.key)
		Magic.apply_damage(a, dmg, null, _ev, rng)


## Effects that need the battlefield: clouds, summons, purification.
func spell_hook(caster: Actor, s: Dictionary, power: int, targets: Array, ev: Array) -> void:
	if s.kind == "cloud":
		if targets.is_empty():
			return
		var side := side_of(targets[0])
		var turns: int = 2 + power + caster.spell_mods(s).get("cloud", 0)
		side.clouds.append({"spell": s, "power": power, "caster": caster, "group": side.group_of(targets[0]), "turns": turns})
		ev.append(FightEvent.new("cloud", caster, null, turns, "A cloud of %s settles." % s.name))
		_cloud_tick(side.clouds[-1], ev)
	elif s.kind == "purify":
		var side := allies_of(caster)
		ev.append(FightEvent.new("purify", caster, null, side.clouds.size(), "The air clears." if side.clouds else "The air is already clear."))
		side.clouds.clear()
	else:
		var side := allies_of(caster)
		if side.actors().any(func(m: Actor) -> bool: return m.summoned and m.in_fight()):       # one summoned group at a time
			ev.append(FightEvent.new("no_effect", caster, null, 0, "The summoned ally is still here; nothing more answers."))
			return
		var level := maxi(1, int(s.params.level_per_power * power))
		var kinds: Array = s.params.get("kinds", ["monster"])
		var called: String = {"illusion": "Illusion", "construct": "Homunculus", "elemental": "Elemental"}.get(kinds[0], "Summoned Creature")
		var m := Monster.spawn(Monster.derive("summoned_" + kinds[0], called, level, kinds, "medium", [1, 1], 1.0), rng)
		m.summoned = true
		var groups := side.live_groups()
		(groups if groups else side.groups)[0].append(m)
		ev.append(FightEvent.new("summon", caster, m, level, "%s appears at %s's side." % [m.name, caster.name]))


func _cloud_tick(cloud: Dictionary, ev: Array) -> void:
	var s: Dictionary = cloud.spell
	var p: Dictionary = s.params
	for t: Actor in _fighting(cloud.group):
		if p.get("kill"):
			if rng.randint(1, 100) > clampi(55 + t.resist(s.realm) - 4 * cloud.power, 5, 97):
				Magic.kill(t, cloud.caster, ev, "dies in the %s" % s.name, rng)
			continue
		var dmg := Rules.roll(p.dice, rng, cloud.power)
		var r := t.resist(s.realm)
		if r >= 100:
			continue
		if rng.randint(1, 100) <= clampi(r, 0, 90):
			dmg = (dmg + 1) / 2
		dmg = Companion.share(t, dmg, "ward", ev)
		if dmg:
			ev.append(FightEvent.new("spell_damage", cloud.caster, t, dmg, "%s takes %d from the %s." % [t.name, dmg, s.name], s.key))
			Magic.apply_damage(t, dmg, cloud.caster, ev, rng)
		if p.get("stamina") and t.alive():
			t.spend_stamina(Rules.roll(p.stamina, rng, cloud.power))
		if p.get("condition") and t.alive() and rng.randint(1, 100) <= p.get("chance", 100) and rng.randint(1, 100) > clampi(t.resist(s.realm), 0, 90):
			Magic.inflict(t, p.condition, 4, cloud.power, cloud.caster, ev)


func _use(a: Actor, order: Order) -> void:
	var it := order.item
	if not a is Hero or not it or not a.count(it.key) or not usable(it):
		return _say("lost", a, null, "%s fumbles with the pack." % a.name)
	if not Talismans.handles(a, it):
		return _say("lost", a, null, "%s cannot handle the %s." % [a.name, it.name])
	if ranks and it.kind == "scroll" and is_worthy_fight(a) and a.use_skill(Talismans.SKILL, rng):
		_say("skill", a, null, "%s improves in %s." % [a.name, Rules.entry("skills", Talismans.SKILL).name], 1, Talismans.SKILL)
	if it.effect == "barrier":
		_say("use", a, null, "%s uses %s." % [a.name, it.name], 0, it.key)
		Magic.wear_out(a, it, rng, _ev)
		return raise(it.power)
	if not it.spell:
		var on: Actor = order.target if order.target is Actor else a
		_say("use", a, on, "%s uses %s." % [a.name, it.name], 0, it.key)
		Magic.wear_out(a, it, rng, _ev)
		return Magic.item_effect(a, it, on, _ev)
	var s := Rules.entry("spells", it.spell)
	if it.kind == "instrument":
		if "songs" not in a.abilities:
			return _say("lost", a, null, "%s cannot play the %s." % [a.name, it.name])
		if rng.randint(1, 100) > Magic.play_chance(a):
			return _say("fizzle", a, null, "%s plays a sour note." % a.name)
		if is_worthy_fight(a):
			a.use_skill("music", rng)
	elif it.kind == "scroll" and rng.randint(1, 100) > Magic.read_chance(a, s):
		a.take(it.key)
		return _say("fizzle", a, null, "%s misreads the %s." % [a.name, it.name])
	_say("use", a, null, "%s uses %s." % [a.name, it.name], 0, it.key)
	Magic.wear_out(a, it, rng, _ev)
	_cast(a, Order.cast(s, Magic.item_power(a, it), order.target), true)


## Weapons in the pack the hero could draw now, best first.
func _spare_weapons(h: Hero) -> Array:
	var pool := {}
	for it: Dictionary in h.inventory:
		if it.kind == "weapon" and h.can_use(it) and (not it.ammo or h.shots_left(it)) and not (Ranks.on and (Treasure.loose(h, it) or Treasure.beyond(h, it))):
			pool[it.key] = it
	for k: String in h.ammo:
		var it := Rules.item(k)
		if it.kind == "weapon" and h.can_use(it) and not (h.equipment.weapon and h.equipment.weapon.key == k):
			pool[k] = it
	var near := Rules.SHORT
	var gaps := foes_of(h).standing().map(func(t: Actor) -> int: return distance(h, t))
	if gaps:
		near = gaps.min()
	return Records.ordered(pool.values(), func(it: Dictionary) -> Array: return [int(it.reach < near), -(Rules.mean(Rules.dice(it.damage)) + it.bonus)])


## Other arrows, bolts or stones for the weapon in hand. Only in the Godot game: in the other one they are loaded before the fight.
func _spare_shots(h: Hero) -> Array:
	var w: Variant = h.equipment.weapon
	if not ranks or not w or not w.ammo:
		return []
	var now: Variant = h.ammo_for(w)
	return h.ammo.keys().filter(func(k: String) -> bool: return h.ammo[k] > 0 and now and k != now.key).map(func(k: String) -> Dictionary: return Rules.item(k)).filter(
		func(it: Dictionary) -> bool: return it.kind == "ammo" and it.ammo == w.ammo)


func _equip(a: Hero, order: Order) -> void:
	var it := order.item
	var why := "%s fumbles with the pack." % a.name if not it or not a.count(it.key) else ""
	if why == "" and it.kind == "ammo":
		a.loaded = it.key
	elif why == "":
		why = a.equip(it)
	if why:
		_say("lost", a, null, why)
	else:
		_say("equip", a, null, "%s readies the %s." % [a.name, it.name], 0, it.key)


# --------------------------------------------------------- barriers ----
## Lays the stones for a barrier, which stands once the round is over.
func _lay(a: Actor) -> void:
	if a is Monster:
		return _ward(a)
	if not a is Hero or not Talismans.can_lay(a, home) or laying:
		return _say("lost", a, null, "%s has no stones to lay a formation." % a.name)
	Crafts._spend(home, Talismans.STONES, 1)
	laying = [a, Talismans.strength(a)]
	_say("lay", a, null, "%s lays the array stones." % a.name)
	if a.spend_stamina(Talismans.price(a)):
		_say("exhausted", a, null, "%s collapses from exhaustion." % a.name)
	if is_worthy_fight(a) and a.use_skill(Talismans.SKILL, rng, 2):
		_say("skill", a, null, "%s improves in %s." % [a.name, Rules.entry("skills", Talismans.SKILL).name], 1, Talismans.SKILL)


## A barrier around the party. A stronger one takes the place of a weaker, they do not add up.
func raise(strength: int) -> void:
	if strength > barrier.get("left", 0):
		barrier = {"left": strength, "most": strength}
		_say("barrier", null, null, "A barrier closes around the party. It stops %d damage." % strength, strength)
	else:
		_say("barrier", null, null, "The barrier that stands is stronger.", 0)


## A foe raises its barrier: a talisman works at once, a formation when the round is over.
func _ward(a: Monster) -> void:
	_warded[a] = true
	var much := Dispel.strength(a.level, a.template.ward)
	if a.template.ward == "talisman":
		_say("barrier", a, null, "%s burns a talisman. A barrier closes around the foes and stops %d damage." % [a.name, much], much)
		shield = {"left": much, "most": much, "level": a.level}
	else:
		weaving = {"by": a, "strength": much}
		_say("lay", a, null, "%s lays a formation. It closes at the end of the round." % a.name)


func _undo(a: Actor, order: Order) -> void:
	var there := Dispel.open(self, a as Hero)
	if there.is_empty():
		return _say("lost", a, null, "%s finds nothing left to dispel." % a.name)
	var at := there.find_custom(func(x: Array) -> bool: return is_same(x[0].of, order.item.get("of")))
	var x: Array = there[maxi(0, at)]
	if rng.randint(1, 100) <= x[1]:
		Dispel.undo(self, x[0])
		_say("undo", a, null, "%s dispels %s. It is gone." % [a.name, x[0].name], x[1])
	else:
		_say("lost", a, null, "%s tries to dispel %s, but it holds." % [a.name, x[0].name], x[1])
	if is_worthy_fight(a) and a.use_skill(Talismans.SKILL, rng, 1):
		_say("skill", a, null, "%s improves in %s." % [a.name, Rules.entry("skills", Talismans.SKILL).name], 1, Talismans.SKILL)


func _formation() -> void:
	if weaving:
		if weaving.by.can_act():
			shield = {"left": weaving.strength, "most": weaving.strength, "level": weaving.by.level}
			_say("barrier", weaving.by, null, "The formation of %s closes. A barrier around the foes stops %d damage." % [weaving.by.name, weaving.strength], weaving.strength)
		else:
			_say("lost", weaving.by, null, "Nobody closes the formation of %s." % weaving.by.name)
		weaving = {}
	if laying:
		if laying[0].can_act():
			raise(laying[1])
		else:
			_say("lost", laying[0], null, "Nobody closes the formation of %s." % laying[0].name)
		laying = []


## What the barrier lets through of damage from outside.
func _stop(a: Actor, t: Actor, dmg: int) -> int:
	var wall := barrier if side_of(t) == heroes else shield
	if not wall or side_of(t) == side_of(a):
		return dmg
	var held := mini(dmg, wall.left)
	wall.left -= held
	_say("barrier", a, t, "The barrier stops %s of %s at %s." % ["the blow" if held == dmg else "%d" % held, a.name, t.name], held)
	if wall.left <= 0:
		if is_same(wall, barrier):
			barrier = {}
		else:
			shield = {}
		_say("barrier", null, null, "The barrier is used up.")
	return dmg - held


# ------------------------------------------------------ other actions ----
## As an action or, with ``before``, before the fight begins.
func _hide(a: Actor, before: bool = false) -> void:
	var rung := a.stealth()
	if not before and rung < IN_COMBAT:
		return _say("lost", a, null, "%s finds no cover." % a.name)
	var chance := 25 + a.skill("ninjutsu") / 2 + a.level * 2 + 2 * (a.attr("spd") - 10) + a.dao_mod("hide")
	if not before and rung >= HIDE_AND_STRIKE and _pick_target(a, null, Rules.SHORT):
		_attack(a, Order.of(Order.ATTACK))                  # a grandmaster strikes and is gone in one move, which is harder
		chance = mini(chance, 95) - Rules.rule("vanish_penalty")
		if not a.can_act():
			return
	if rng.randint(1, 100) > clampi(chance, 5, 95):
		if not before:
			_say("lost", a, null, "%s fails to hide." % a.name)
		return
	a.add_condition("hidden", 4)
	_say("hide", a, null, "%s slips into the shadows." % a.name)
	if a.branch("ninjutsu") == "ghost":
		var mates := side_of(a).standing().filter(func(m: Actor) -> bool: return m != a and not m.has("hidden") and m.can_act())
		if mates:
			var mate := _worst(mates)
			mate.add_condition("hidden", 4)
			_say("hide", a, mate, "%s draws %s into the shadows." % [a.name, mate.name])


static func _breath_price(a: Actor) -> int:
	return 8 + a.level / 2


static func _can_breathe(a: Actor) -> bool:
	return a.gift("breath") > 0 and a.stamina > 8


func _breathe(a: Actor, order: Order) -> void:
	var stage := a.gift("breath")
	if stage == 0:
		return _say("lost", a, null, "%s has no breath weapon." % a.name)
	if stage == 3 and not a.has("beast_shape"):
		a.add_condition("beast_shape", Rules.PERMANENT)
		_say("gift", a, null, "%s takes the shape of a dragon!" % a.name, 0, "dragon")
	var exhausted := a.spend_stamina(_breath_price(a))
	_area_attack(a, {"dice": [1 + a.level / 2, 4, 0], "realm": "air", "condition": "slowed" if stage > 1 else null, "chance": BREATH_SLOWS}, order.target)
	if exhausted:
		_say("exhausted", a, null, "%s collapses from exhaustion." % a.name)


func _dispel(a: Actor, order: Order) -> void:
	if "dispel" not in a.abilities:
		return _say("lost", a, null, "%s has no power over the undead." % a.name)
	_say("dispel", a, null, "%s calls on the divine to %s the undead." % [a.name, "banish" if ranks else "dispel"])
	for t: Actor in _fighting(_group_of(a, order.target)):
		if "undead" not in t.kinds:
			continue
		if rng.randint(1, 100) <= clampi(50 + 5 * (a.level - t.level) + a.attr("pie"), 5, 95):
			Magic.kill(t, a, _ev, "crumbles to dust", rng)
		else:
			_say("resist", a, t, "%s resists." % t.name)


# ------------------------------------------------------------- taming ----
## The foes of a group that a hero could win over now, the most willing first.
func tameable(a: Actor, group: Array) -> Array:
	if home == null or not a is Hero or a is Beast or a.has("charmed") or home.beast_room() <= tamed.size():
		return []
	return Records.ordered(group.filter(func(t: Actor) -> bool: return Beast.chance(a, t) > 0), func(t: Actor) -> int: return -Beast.chance(a, t))


func _tame(a: Actor, order: Order) -> void:
	var willing := tameable(a, _group_of(a, order.target))
	if willing.is_empty():
		return _say("lost", a, null, "%s finds no beast that would listen." % a.name)
	var foe: Actor = order.target if ranks and order.target in willing else willing[0]
	if rng.randint(1, 100) > Beast.chance(a, foe):
		return _say("lost", a, foe, "%s speaks to %s, but it bares its teeth." % [a.name, foe.name], 0, "tame")
	foe.fled = true
	tamed.append([a, foe])
	_say("tame", a, foe, "%s lowers its head before %s. It is tamed!" % [foe.name, a.name])


func was_tamed(foe: Actor) -> bool:
	return tamed.any(func(t: Array) -> bool: return t[1] == foe)


## The tamed beasts join the party, unless it has fallen.
func _lead_home() -> void:
	for t: Array in tamed if winner != "monsters" else []:
		var b := Beast.make(Beast.tame_kind(t[1]).key, t[0].name, rng._word(), mini(t[0].level, t[1].level))
		if home.welcome(b, t[0]):
			joined.append(b)
			_say("tamed", t[0], null, "%s, %s." % [b.words(), ("is bound to the soul of %s from now on" % b.master) if Ranks.on and b not in home.pouch else "walks with the party from now on" if b in home.members else "rests in the beast pouch"])


# ------------------------------------------------------------- flight ----
func _flee(a: Actor) -> void:
	if side_of(a) != heroes:
		a.fled = true
		return _say("flee", a, null, "%s runs away." % a.name)
	if _fled_round == round_no:
		return                                              # the party runs together: one try a round
	_fled_round = round_no
	var chance := flee_chance(_runners)
	var chasers := pursuers()
	if rng.randint(1, 100) <= chance:
		winner = "fled"
		_say("flee", a, null, "The party escapes.")
		return _finish()
	flee_tries += 1
	var who: Actor = Records.largest(chasers if chasers else _able_foes(), func(t: Actor) -> int: return t.attr("spd"))
	_say("lost", a, null, "The party runs, but %s %s." % [who.name, "keeps up" if chasers else "bars the way"], 0, "chased")
	if not (ambushed and round_no == 1):
		_attack(who, Order.of(Order.ATTACK), false, true)


func _able_foes() -> Array:
	return monsters.standing().filter(func(t: Actor) -> bool: return t.can_act())


## Share of their hit points these still have, the fallen counted as 0.
static func _fitness(of: Array) -> float:
	var now := 0
	var full := 0
	for a: Actor in of:
		if not a.summoned:
			now += maxi(0, a.hp) if a.alive() else 0
			full += a.max_hp
	return now / float(maxi(1, full))


## Whether a foe goes after the party if it runs now, by its nature.
func would_follow(foe: Actor) -> bool:
	if not foe is Monster or foe.summoned or foes_stay:
		return false
	var nature: String = foe.template.nature
	if nature in ["hunter", "timid"]:
		return nature == "hunter"
	var fit := _fitness(monsters.group_of(foe))
	if nature == "territorial":
		return fit >= Rules.rule("territory_fit")
	return fit >= Rules.rule("follow_fit") and _fitness(members) <= Rules.rule("follow_low")


## The foes who would go after the party if it ran now: the hunters if there are any, else all who follow.
func pursuers() -> Array:
	var able := _able_foes().filter(would_follow)
	var hunters := able.filter(func(t: Monster) -> bool: return t.template.nature == "hunter")
	return hunters if hunters else able


static func _mean(of: Array, value: Callable) -> float:
	var sum := 0
	for a: Actor in of:
		sum += value.call(a)
	return sum / float(of.size())


## Percent chance that the party gets away this round if so many of it run, -1 for everyone who can.
func flee_chance(runners: int = -1) -> int:
	if _able_foes().is_empty():
		return 100
	var able := heroes.standing().filter(func(m: Actor) -> bool: return m.can_act() and not m.summoned)
	var chasers := pursuers()
	var hunted: bool = not chasers.is_empty() and chasers[0].template.nature == "hunter"
	var chance: float = Rules.rule("flee_hunted" if hunted else "flee_followed" if chasers else "flee_let_go") + Rules.rule("flee_again") * flee_tries
	if chasers and able:
		var speed := func(a: Actor) -> int: return a.attr("spd")
		chance += Rules.rule("flee_speed") * (_mean(able, speed) - _mean(chasers, speed))
		chance += Rules.rule("flee_level") * minf(0, party_level - _mean(chasers, func(a: Actor) -> int: return a.level))
		chance -= Rules.rule("flee_outnumbered") * maxi(0, chasers.size() - members.size())
	chance += 20 * int(able.any(func(a: Actor) -> bool: return a.branch("ninjutsu") == "ghost"))
	if runners >= 0:
		chance -= Rules.rule("flee_rearguard") * maxi(0, able.size() - runners)
	return Rules.rounded(clampf(chance, 5, 95))


# ------------------------------------------------------- end of round ----
func _end_of_round() -> void:
	for side: Host in [heroes, monsters]:
		for cloud: Dictionary in side.clouds.duplicate():
			cloud.turns -= 1
			if cloud.turns <= 0:
				side.clouds.remove_at(range(side.clouds.size()).filter(func(i: int) -> bool: return is_same(side.clouds[i], cloud))[0])
				_say("cloud_gone", null, null, "The %s disperses." % cloud.spell.name)
			else:
				_cloud_tick(cloud, _ev)
	_lose_heart()
	for a: Actor in heroes.actors() + monsters.actors():
		if not a.alive() or a.fled:
			continue
		if a is Monster and a.template.resolve:
			for cond: String in SHACKLES:
				if a.has(cond) and rng.randint(1, 100) <= a.template.resolve:
					a.cure(cond)
					_say("recover", a, null, "%s throws it off and is no longer %s." % [a.name, cond], 0, cond)
		if a.has("poisoned"):
			var dmg := Rules.roll(Rules.rule("poison_tick"), rng) + a.strength("poisoned") - 1
			_say("poison", null, a, "%s suffers %d from poison." % [a.name, dmg], dmg)
			Magic.apply_damage(a, dmg, null, _ev, rng)
		var n := a.regen() if a.alive() else 0
		if n > 0 and a.hp < a.max_hp:
			a.heal(n)
		elif n < 0:
			_say("drain", null, a, "%s is drained of %d by a curse." % [a.name, -n], -n)
			Magic.apply_damage(a, -n, null, _ev, rng)
		if a is Hero and a.can_act():
			_gifts(a)
		if a.alive() and a.summoned and "illusion" in a.kinds and rng.random() < 0.15:
			a.fled = true
			_say("vanish", a, null, "%s fades away." % a.name)
		for cond: String in a.tick_conditions():
			if cond in Rules.AILMENTS:
				_say("recover", a, null, "%s is no longer %s." % [a.name, cond], 0, cond)
	_notice()
	if ranks:
		_formation()
		_mind_the_gap()


## What the blood of a hero does by itself at the end of each round.
func _gifts(a: Hero) -> void:
	var grace := a.gift("grace")
	if grace:
		var hurt := allies_of(a).standing().filter(func(m: Actor) -> bool: return m.hp < m.max_hp and not m.summoned)
		if hurt:
			_worst(hurt).heal(1 + a.level / [24, 16, 10][grace - 1])
	var light := a.gift("sunlight")
	var groups := foes_of(a).live_groups()
	if light and groups:
		var foes := _fighting(groups[0])
		var undead := foes.filter(func(t: Actor) -> bool: return "undead" in t.kinds)
		if undead:
			var t: Actor = rng.choice(undead)
			var dmg := Rules.roll([light, 6, a.level / 2], rng)
			_say("spell_damage", a, t, "The light of %s burns %s for %d." % [a.name, t.name, dmg], dmg, "sunlight")
			Magic.apply_damage(t, dmg, a, _ev, rng)
		var seeing := foes.filter(func(t: Actor) -> bool: return t.alive() and not t.has("blinded"))
		if seeing and rng.randint(1, 100) <= SUNLIGHT[light]:
			var t: Actor = rng.choice(seeing)
			if rng.randint(1, 100) > clampi(t.resist("divine"), 0, 90):
				Magic.inflict(t, "blinded", 3, 1, a, _ev)
	var breath := a.gift("breathing")
	if breath:
		a.restore_stamina(breath * (1 + a.level / 10))
		var thirsty := a.sp.values().filter(func(p: Array) -> bool: return p[0] < p[1])
		if thirsty and rng.randint(1, 100) <= [35, 60, 100][breath - 1]:
			var pool: Array = rng.choice(thirsty)
			pool[0] = mini(pool[1], pool[0] + 1 + a.level / 15)


## Beasts with a scent, the undead and bosses may find a hidden hero.
func _notice() -> void:
	var keen := monsters.standing().filter(func(t: Actor) -> bool: return t.can_act() and _is_keen(t))
	if keen.is_empty():
		return
	for m: Actor in heroes.standing():
		if m.has("hidden"):
			var chance := -1000
			for t: Actor in keen:
				chance = maxi(chance, Rules.rule("notice_base") + Rules.rule("notice_boss") * int(t.deathless()) + Rules.rule("notice_per_level") * (t.level - m.level))
			if rng.randint(1, 100) <= clampi(chance - m.skill("ninjutsu") / 5, 0, 75):
				m.cure("hidden")
				_say("noticed", null, m, "%s is noticed." % m.name)


# ------------------------------------------------- acting on their own ----
## A sensible action: for monsters, and for heroes without orders.
func auto_order(a: Actor) -> Order:
	if not a.can_act():
		return Order.of(Order.DEFEND)
	if a is Monster and a.template.nature == "timid" and not a.deathless() and not a.summoned and not a.has("charmed") \
			and rng.randint(1, 100) <= Rules.rule("timid_flight")[int(a.hp < a.max_hp)]:
		return Order.of(Order.FLEE)
	var allies := allies_of(a).actors().filter(func(m: Actor) -> bool: return m.alive() and not m.fled)
	if a is Monster and a.template.rally and rng.random() < RALLY_CHANCE:
		var command := _command_for(a)
		if command:
			var o := Order.of(Order.RALLY)
			o.command = command
			return o
	if ranks:
		var special := _special(a)
		if special:
			return special
	var spells := _spells_now(a).filter(func(s: Dictionary) -> bool: return _in_range(a, s))
	var can_hit := Qi.profiles(a).any(func(p: Dictionary) -> bool: return not reachable(a, p.reach).is_empty())
	var help := _help(a, allies, spells)
	if help:
		return help
	var groups := foes_of(a).live_groups()
	var sizes := groups.map(func(g: Array) -> int: return _fighting(g).size())
	var big := sizes.find(sizes.max()) if sizes else 0
	if a.gift("breath") and groups and a.stamina > maxi(a.max_stamina / 3, _breath_price(a)):
		if (a.gift("breath") == 3 and not a.has("beast_shape")) or (sizes[big] >= 3 and rng.random() < 0.7) or not can_hit:
			return Order.of(Order.BREATHE, big)
	# casters prefer magic, fighters use it only when they cannot reach
	var caster_type: bool = not a is Hero or a.cls().fighting < 0.65
	if spells and (not can_hit or (rng.random() < (0.75 if a is Hero else 0.3) and caster_type)) and groups:
		var spell := _best_spell(a, spells, sizes, big)
		if spell:
			var most := a.max_power(spell)                  # do not empty the realm on one spell
			var thrifty := maxi(1, mini(most, 1 + a.spell_points(spell.realm) / (spell.cost * 3)))
			if ranks and a is Hero and spell.target in Ranks.AIMED:
				var open := aims(a, spell)
				var wide := open.filter(func(i: int) -> bool: return spell.key not in Ranks.BURSTS or not _fighting(groups[i]).any(func(t: Actor) -> bool: return contact(a, t)))
				var at: int = Records.largest(wide if wide else open, func(i: int) -> int: return sizes[i])
				if spell.target == "one":
					var near := []
					for i: int in open:
						near += _fighting(groups[i])
					return Order.cast(spell, thrifty, Records.smallest(near, func(t: Actor) -> int: return t.hp))
				return Order.cast(spell, thrifty, at)
			return Order.cast(spell, thrifty, big if spell.target != "one" else Records.smallest(foes_of(a).standing(), func(t: Actor) -> int: return t.hp))
		if a is Hero and round_no <= 2:
			for s: Dictionary in spells:
				if s.kind in ["buff", "ward"] and s.target == "party":
					var gives: String = s.params.get("condition", "ward:" + s.params.get("against", ""))
					if not allies.any(func(m: Actor) -> bool: return m.has(gives)):
						return Order.cast(s, 1)
	if a is Hero:
		var w: Variant = a.equipment.weapon
		var dry: bool = a.shots_left(w) == 0 if w else "unarmed" not in a.abilities
		if dry or not can_hit:
			for it: Dictionary in _spare_weapons(a):
				if foes_of(a).standing().any(func(t: Actor) -> bool: return distance(a, t) <= it.reach):
					if dry or it.reach > (w.reach if w else Rules.SHORT):
						return Order.equip(it)
					break
		if ranks and not can_hit and spells.is_empty():      # to where its weapon reaches
			var nearer := free_ranks(a).filter(func(k: int) -> bool: return k < rank_of(a) and k >= Ranks.best(a))
			if nearer:
				return Order.of(Order.STEP, nearer[-1])
		if caster_type and spells.is_empty() and a.spells:
			for it: Dictionary in a.inventory:
				if it.effect == "mana":
					if a.sp.values().reduce(func(n: int, p: Array) -> int: return n + p[1] - p[0], 0) >= 4 * it.power:
						return Order.use(it, a)
					break
	if can_hit:
		return Order.of(Order.ATTACK)
	if a is Hero:
		for it: Dictionary in a.inventory:
			if it.spell and it.kind in ["bomb", "wand"] and Magic.hostile(Rules.entry("spells", it.spell)):
				return Order.use(it, 0)
	elif spells and groups:
		return Order.cast(rng.choice(spells), 1, 0)
	return Order.of(Order.DEFEND)


## Barriers and clouds of the foes, and what a hero without orders does against them; or null.
func _special(a: Actor) -> Order:
	if a is Hero:
		var there := Dispel.open(self, a).filter(func(x: Array) -> bool: return x[1] >= 40)
		if there and rng.random() < 0.5:
			var o := Order.of(Order.UNDO)
			o.item = Records.largest(there, func(x: Array) -> int: return x[1])[0]
			return o
		return null
	if not a is Monster or a.summoned or a.has("charmed"):
		return null
	if a.template.has("ward") and not _warded.has(a) and not shield and not weaving and rng.random() < Dispel.WARD:
		return Order.of(Order.LAY)
	if a.template.has("cloud") and not a.has("silenced") and rng.random() < Dispel.CLOUD:
		var s := Rules.entry("spells", a.template.cloud)
		var groups := foes_of(a).live_groups()
		if groups and a.max_power(s) > 0 and not heroes.clouds.any(func(c: Dictionary) -> bool: return c.spell.key == s.key):
			var sizes := groups.map(func(g: Array) -> int: return _fighting(g).size())
			return Order.cast(s, a.max_power(s), sizes.find(sizes.max()))
	return null


## An order that keeps somebody alive or cures them, or null.
func _help(a: Actor, allies: Array, spells: Array) -> Order:
	var hurt := allies.filter(func(m: Actor) -> bool: return m.hp <= m.max_hp * 0.4)
	if hurt:
		var heals := spells.filter(func(s: Dictionary) -> bool: return s.kind == "heal")
		if heals:
			var worst := _worst(hurt)
			var of := func(target: String) -> Array: return heals.filter(func(s: Dictionary) -> bool: return s.target == target)
			var many: Array = of.call("party") if hurt.size() >= 3 else []
			var single: Array = of.call("ally")
			var s: Dictionary = (many if many else single if single else heals)[0]
			return Order.cast(s, mini(a.max_power(s), 1 + (worst.max_hp - worst.hp) / 8), worst)
		if a is Hero and a.hp <= a.max_hp * 0.4:
			var potions: Array = a.inventory.filter(func(i: Dictionary) -> bool: return (i.spell == "heal_wounds" and i.kind == "potion") or i.effect == "paste")
			if potions:                                     # the smallest that closes the wound, else the strongest
				var power := func(i: Dictionary) -> int: return i.power
				var enough: Array = potions.filter(func(i: Dictionary) -> bool: return i.power * 4.5 >= a.max_hp - a.hp and i.effect != "paste")
				return Order.use(Records.smallest(enough, power) if enough else Records.largest(potions, func(i: Dictionary) -> int: return 0 if i.effect == "paste" else i.power), a)
	if a is Hero:
		for cure: Array in [["paralyzed", "cure_paralysis"], ["stoned", "cure_stone"], ["poisoned", "cure_poison"]]:
			for m: Actor in allies:
				if m.has(cure[0]):
					for s: Dictionary in spells:
						if s.key == cure[1]:
							return Order.cast(s, mini(a.max_power(s), maxi(1, m.strength(cure[0]))), m)
					break
	return null


func _best_spell(a: Actor, spells: Array, sizes: Array, big: int) -> Dictionary:
	var foes := foes_of(a).standing()
	var fit := spells.filter(func(s: Dictionary) -> bool:
		return Magic.hostile(s) and s.kind in ["damage", "drain", "condition", "cloud", "kill"] and foes.any(func(t: Actor) -> bool: return Magic._touches(s, t)))
	if fit.is_empty():
		return {}
	var total: int = sizes.reduce(func(x: int, y: int) -> int: return x + y)
	var hits := {"one": 1, "group": sizes[big], "groupN": mini(sizes[big], 3), "cloud": sizes[big] * 1.5, "all": total}
	return Records.largest(fit, func(s: Dictionary) -> float:
		var base: float = Rules.mean(Rules.dice(s.params.dice)) if s.params.has("dice") else 4.0
		return hits[s.target] * base * (0.8 + 0.4 * rng.random()))
