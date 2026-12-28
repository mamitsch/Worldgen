extends SceneTree
## Parties that grow up inside the Godot game, from the first level to the last, for ``blocks.gd``:
## godot --headless --path godot -s tests/career.gd -- OUT.json [SEED] [BONDS] [UNTIL]
## Again and again a party goes down three floors that begin a level below its own, to their packs, chests and boss, and home when it has to run. Experience, gold and things are what the game gives. It sells what
## nobody needs, buys better gear in a city, pays for rituals, medicines and for the dead, and feeds and raises its bonds as soon as it can and has the
## gold. BONDS: "none", "one" (a beast or familiar each), "beasts", "treasures" or "mix" (a beast, a treasure, a beast), bound as soon as there is a
## place. After these come options: "swap=monk" lets two monks stand where a warrior and a thief stood; "size=3" lets only three of the six set out, another three for each seed; "wild" lets them hunt in the open instead of
## in dungeons: three fights a day, at the level they can just manage, and a quest every other day, so that parties of different size can be compared by
## the day; "wild=9" lets the land around them grow no harder than that; "days=40" ends it then. The party of every level is written down. Each time a quest is paid as well. Not played: sects, crafts and lessons, so a real party has a little more.

const GEAR := ["weapon", "armor", "shield", "accessory"]
const SPEND := 0.5                      # of its gold for one piece of gear, at most
const RUN_BELOW := 0.4
const PACK := "career"

var p: Party
var rng: PyRandom
var bonds := "mix"
var fights := 0
var trips := 0
var lost := 0
var deaths := 0
var earned := 0
var paid := {"gear": 0, "realms": 0, "bonds": 0, "dead": 0}
var week := 0
var size := 6
var most := 2000                        # days or journeys
var wild := false
var cap := 99.0                         # level of the land around, at most
var aim := 1.0                          # what the party dares to hunt
var fauna: Fauna
var lands := []                         # tiles
var days := {}                          # level -> the day it was reached


func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	var seed_ := int(args[1]) if args.size() > 1 else 1
	bonds = args[2] if args.size() > 2 else "mix"
	var until := int(args[3]) if args.size() > 3 else 50
	for a: String in args:
		if a.begins_with("size="):
			size = int(a.substr(5))
		if a.begins_with("few="):                           # to find the right share
			Rules.FEW[size] = float(a.substr(4))
		if a.begins_with("days="):
			most = int(a.substr(5))
		if a.begins_with("wild"):
			wild = true
			cap = float(a.substr(5)) if "=" in a else 99.0
	rng = Lattice.rng(["career", seed_])
	p = Party.ready_made(seed_)
	for a: String in args:                                  # "swap=monk": two of this profession instead of the warrior and the thief, for ``fighters.gd``
		if a.begins_with("swap="):
			for i: int in [0, 2]:
				var cls := a.get_slice("=", 1)
				p.members[i] = Hero.create("%s %d" % [cls.capitalize(), i / 2 + 1], "human", cls, {"sex": "female" if cls == "valkyrie" else "male", "seed": seed_ * 10 + i})
			p.settle()
			Ranks.arrange(p)
	if size < 6:                                            # one who holds the front, one who heals or helps, one with magic or a bow
		var who: Array = [[0, 3, 4], [1, 3, 5], [0, 2, 3], [1, 4, 3], [0, 5, 3], [1, 2, 4]][seed_ % 6].slice(0, size)
		p.members.assign(range(6).filter(func(i: int) -> bool: return i in who).map(func(i: int) -> Hero: return p.members[i]))
	if wild:
		var w := World.new([3, 7, 11, 23][seed_ % 4], 65)
		w.generate()
		var start: Vector2i = w.starts[seed_ % w.starts.size()]
		fauna = Fauna.new(w, start * World.TILE, Callable())
		for i in range(w.w * w.h):
			if not w.f.ocean[i] and absi(i / w.w - start.y) < 9 and absf(Grid.wrap_delta(i % w.w - start.x, w.w, w.wrap)) < 9:
				lands.append(i)
	for h: Hero in p.members:
		h.companions = []
		h.bounds = {}
		Minor.decide(h)
	Camp.outfit(p)
	Ranks.arrange(p)
	var out := {}
	var seen := 1
	while p.level() < until and trips < most:
		if wild:
			_day()
		else:
			_outing()
			_quest()
		_town()
		var now := int(p.level())
		if now > seen:
			seen = now
			days[now] = trips
			out[str(now)] = JSON.parse_string(JSON.stringify(p.to_list()))
			if now in [2, 5, 9, 12, 14, 20, 28, 36, 40, 44, 48, 50]:
				_tell(now)
	FileAccess.open(args[0], FileAccess.WRITE).store_string(JSON.stringify([out]))
	print("days ", JSON.stringify(days))
	quit(0)


func _tell(now: int) -> void:
	var deep := p.members.map(func(h: Hero) -> String:
		return "/".join(h.companions.map(func(c: Beast) -> String: return "b%d" % c.soul) + h.bounds.values().map(func(n: int) -> String: return "t%d" % n)))
	print("%-6s level %2d after %3d trips, %4d fights, %3d lost, %3d deaths; earned %7d each, for gear %7d, realms %6d, bonds %6d, the dead %6d, has %6d; bonds %s" % [bonds, now, trips, fights, lost, deaths,
		earned / size, paid.gear / size, paid.realms / size, paid.bonds / size, paid.dead / size, Purse.total(p) / size, " ".join(deep)])
	if "why" in OS.get_cmdline_user_args():
		for h: Hero in p.members:
			for c: Beast in h.companions:
				print("      %s, %s: %s" % [h.name, c.words(), Companion.obstacle(c, h, p)])
			for t: Crafts.Target in Crafts.targets(p):
				if t.owner == h and Treasure.is_bound(h, t.item):
					print("      %s, %s: %s, fed %s" % [h.name, t.item.name, Treasure.obstacle(p, h, t.item), h.fed])


# ------------------------------------------------------------- fights ----
## Three floors and their boss, as deep as the party can take. It turns back when it had to run or when two have fallen.
func _outing() -> void:
	var level := int(p.level())
	trips += 1
	var d := Dungeon.generate(rng.below(1 << 30), maxi(1, level - 1), 3, rng.choice(Dungeon.table().themes.map(func(t: Dictionary) -> String: return t.key)))
	for n in range(1, 4):
		var f := d.floor_at(n)
		var chests := f.chests.values()
		var packs := f.packs.values()
		packs.sort_custom(func(a: Dungeon.Pack, b: Dungeon.Pack) -> bool: return int(a.kind == "boss") < int(b.kind == "boss"))
		for i in range(packs.size()):
			var boss: bool = packs[i].kind == "boss"
			if boss and level < 5:
				return
			_rest(1.0 if boss or i == 0 else 0.5)
			fights += 1
			if not _fight(packs[i], Delve.hardness(n, f.tier, boss), boss):
				return
			if i < chests.size():
				var c: Dungeon.Chest = chests[i]
				var chest := Loot.treasure_chest(c.level, rng, c.rich)
				earned += chest.gold
				Purse.give(p, chest.gold)
				for t: Array in chest.items:
					Loot.hand_out(p.members, t[0], t[1])
			_sort_out()
			if p.members.filter(func(h: Hero) -> bool: return not h.alive()).size() > 1:
				return


## A day in the open: a pack like those that live there, three times. It dares more after a clean fight, and less after a bad one.
func _day() -> void:
	trips += 1
	for i in range(3):
		_rest(1.0 if i == 0 else 0.5)
		fights += 1
		var level := clampf(aim, 1.0, minf(cap, Fauna.MAX_LEVEL))
		var weak := maxf(1.0, cap - Fauna.STRAY_BELOW) if cap < 99 else 0.0      # a stray of the land around, while packs as strong as that are too much
		var alone := Fauna.STRAYS > 0 and aim < weak and weak <= p.level() + 2
		if alone:
			level = weak
		var tile: int = rng.choice(lands)
		var fierce := fauna.strays(tile, level) if alone else fauna.shares(tile, level, "land").filter(func(r: Array) -> bool: return not r[0].benign)
		if fierce.is_empty():
			continue
		var kind: Dictionary = rng.weighted(fierce.map(func(r: Array) -> Dictionary: return r[0]), fierce.map(func(r: Array) -> float: return r[1]))
		var foes := []
		var at := maxi(1, Rules.rounded(weak if alone else clampf(aim, 1.0, cap)))
		for _k in range(1 if alone else mini(rng.randint(kind.group[0], kind.group[1]), 8)):
			foes.append([kind, at, ""])
		var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
		var won := _play(Encounter.against(p, foes, rng.below(1 << 30)), up)
		var fell := up - p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
		aim = clampf(aim + (0.5 if won and not fell else -0.5 if won else -1.5), 1.0, minf(cap, p.level() + 6))
		_sort_out()
		if not won or fell:
			break
	if trips % 2 == 0:
		_quest(int(minf(aim, cap)))


func _rest(mana: float) -> void:
	for h: Hero in p.members:
		if h.alive():
			h.conditions.clear()
			h.hp = h.max_hp
			h.stamina = h.max_stamina
			for r: String in h.sp:
				h.sp[r][0] = mini(h.sp[r][1], h.sp[r][0] + ceili((h.sp[r][1] - h.sp[r][0]) * mana))
			for c: Beast in h.companions if mana == 1.0 else []:
				c.rests = 0
				c.hp = c.max_hp


func _fight(pack: Dungeon.Pack, hard: float, boss: bool) -> bool:
	var seed_ := rng.below(1 << 30)
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	var e := Encounter.new(p.members, Delve.spawn_pack(pack, Lattice.rng(["pack", seed_]), up, size, 1.0, seed_, PACK, hard), seed_, {"dark": 0 if boss else 2})
	e.home = p
	e.foes_stay = boss
	return _play(e, up)


func _play(e: Encounter, up: int) -> bool:
	while e.winner == "" and e.round_no < 60:
		var standing := p.members.filter(func(h: Hero) -> bool: return h.in_fight())
		var orders := {}
		if Encounter._fitness(p.members) < RUN_BELOW or up - standing.size() >= 2:
			for h: Hero in standing:
				orders[h] = Order.of(Order.FLEE)
		e.play(orders)
	if e.winner != "party":
		lost += 1
		return false
	earned += e.gold
	return true


func _quest(level := 0) -> void:
	var q := QuestBook.Quest.new()
	q.level = maxi(1, level if level else int(p.level()))
	q.xp = QuestBook.MONSTERS.cull * Monster.derive("quest", "quest", q.level, [], "medium", [2, 3]).xp
	var all := QuestBook.shares(q, p)
	for h: Hero in all:
		var gold := int((QuestBook.GOLD.cull[0] + QuestBook.GOLD.cull[1] * q.level) / all.size())
		h.gold += gold
		earned += gold
		h.gain_xp(all[h], false)


# --------------------------------------------------------------- town ----
func _pay(what: String, cost: int, h: Hero) -> void:
	Purse.pay(p, cost, h)
	paid[what] += cost


func _town() -> void:
	for h: Hero in p.members:
		if not h.alive():
			deaths += 1
			_pay("dead", mini(Purse.total(p), 40 * mini(5, h.level) + 100 * maxi(0, h.level - 5)), h)
			h.conditions.clear()
			h.hp = 1
			h.tally()
		h.conditions.clear()
		h.hp = h.max_hp
		h.stamina = h.max_stamina
		for r: String in h.sp:
			h.sp[r][0] = h.sp[r][1]
		while h.can_level_up():
			h.level_up(rng)
		for c: Beast in h.companions:
			c.rests = 0
			c.hp = c.max_hp
	_sort_out()
	_rise()
	_bond()
	_shop()
	Ranks.arrange(p)


## What a piece is worth to a hero in a slot; 0 when it is of no use.
static func worth(h: Hero, it: Dictionary) -> float:
	if not h.can_use(it) or it.cursed or Treasure.shape(it):
		return 0
	if it.kind == "weapon":
		var best: int = h.skills.values().max() if h.skills else 0
		return (Rules.mean(Rules.dice(it.damage)) + it.bonus * 1.5 + it.to_hit * 0.15) * (0.5 + h.skill(it.skill) / float(maxi(10, best))) * (1.0 if it.ammo == null else 0.9)
	return it.ac * 2.0 + it.bonus + it.mods.size() + it.level * 0.02


## Wears what is better, and sells the rest but for materials, medicines and ammunition.
func _sort_out() -> void:
	for h: Hero in p.members:
		for it: Dictionary in h.inventory.duplicate():
			if it not in h.inventory:
				continue
			var real := Unknown.real(it) if Unknown.hides(it) else it
			if real.kind in GEAR and real.slot and not Treasure.shape(real):
				var by: Hero = Records.largest(p.members, func(m: Hero) -> float: return _gain(m, real))
				if _gain(by, real) > 0.3:
					h.inventory.erase(it)
					by.inventory.append(real)
					by.equip(real)
					continue
			if Treasure.shape(real) or Realms.is_pill(real) or real.kind == "bag" or real.kind in ["material", "supply", "light"]:
				continue
			var got := int(real.value * 0.4)
			h.inventory.erase(it)
			h.gold += got
			earned += got
		for key: String in h.ammo.keys():
			var it := Rules.item(key)
			if it.kind in ["trophy", "material"]:           # of materials a hero keeps what its own bonds could need
				var over: int = h.ammo[key] - (8 if it.kind == "material" and bonds != "none" and it.level > h.level - 12 and Crafts.held(p, key) <= 24 else 0)
				if over > 0:
					h.take(key, over)
					h.gold += int(it.value * 0.4) * over
					earned += int(it.value * 0.4) * over
		for w: String in ["weapon", "offhand"]:
			var held: Variant = h.equipment[w]
			if held and held.ammo:
				for it: Dictionary in Rules.items():
					if it.kind == "ammo" and it.ammo == held.ammo and it.level <= 5 and h.ammo.get(it.key, 0) < 40:
						h.give(it, 40)
						break
		if h.equipment.weapon and _fists(h) > worth(h, h.equipment.weapon) and not Treasure.is_bound(h, h.equipment.weapon):
			h.unequip("weapon")
		h.tally()


func _gain(h: Hero, it: Dictionary) -> float:
	var good := worth(h, it)
	if good == 0 or (it.slot == "offhand" and h.equipment.weapon and h.equipment.weapon.hands == 2):
		return 0
	var had: Variant = h.equipment[it.slot]
	if had and had.kind == "weapon" and had.ammo and not it.ammo and Ranks.of(h.place) > 1:
		return 0
	return good - (worth(h, had) if had else _fists(h) if it.kind == "weapon" and it.slot == "weapon" else 0.0)


## Monks and assassins fight as well with bare hands.
static func _fists(h: Hero) -> float:
	if "unarmed" not in h.abilities:
		return 0.0
	return (Rules.mean(h._unarmed_profile().dice) - h.damage_bonus()) * (0.5 + h.skill("hands_feet") / float(maxi(10, h.skills.values().max())))


func _shop() -> void:
	week += 7
	for kind: String in ["weapons", "fletcher", "armor", "magic"]:
		var s := Shop.new("c", kind, "Shop", 3, 7, week)
		s.open(week)
		for h: Hero in p.members:
			for row: Dictionary in s.listing(h, p):
				if not row.item.slot or row.item.kind not in GEAR or row.price > SPEND * (Purse.total(p) - _saved(h)):
					continue
				if _gain(h, row.item) > 0.6 and s.buy(p, h, row.item.key, false).ok:
					paid.gear += row.price
					h.equip(row.item)


## Gold that is kept for the next ritual when it is near.
func _saved(h: Hero) -> int:
	var next := h.realm + 1
	return size * Realms.price(next) if next <= Realms.TOP and Realms.level(next) - h.level <= 2 else 0


func _rise() -> void:
	for h: Hero in p.members:
		while h.realm < Realms.TOP and h.level >= Realms.level(h.realm + 1) and Purse.total(p) >= Realms.price(h.realm + 1):
			var to := h.realm + 1
			var it := {}
			var could := Realms.nature(h)
			for grade in range(Realms.top_grade(to), 0, -1):
				var pill := Realms.pill(Realms.key(could[-1], grade))
				if grade <= 4 and pill.value <= (Purse.total(p) - Realms.price(to)) / size:
					it = pill
					break
			if it:
				_pay("realms", it.value, h)
				h.give(it)
			var had := Purse.total(p)
			if Realms.ritual(h, to, it, p) == "":
				break
			paid.realms += had - Purse.total(p)


# -------------------------------------------------------------- bonds ----
func _bond() -> void:
	for row: Dictionary in p.raising.duplicate():
		var got := Treasure.fetch(p, row, 1 << 40)
		for h: Hero in p.members if not got.ok else []:    # the pack is full: materials go first
			for key: String in h.ammo.keys():
				if h.name == row.owner and Rules.item(key).kind == "material":
					h.gold += int(Rules.item(key).value * 0.4) * h.take(key, h.ammo[key])
		if not got.ok and not Treasure.fetch(p, row, 1 << 40).ok:
			print("      ", got.text)
	for i in range(p.members.size()):
		var h := p.members[i]
		if bonds == "none":
			continue
		while Bonds.room(h) and not (bonds == "one" and Bonds.taken(h)):
			var n := Bonds.taken(h)
			var reached: int = Rules.table("growth").filter(func(need: int) -> bool: return h.level >= need).size()
			if bonds == "treasures" or (bonds == "mix" and n == 1):
				var fits: Array = Rules.table("fated").filter(func(it: Dictionary) -> bool:
					return Treasure.shape(it) == maxi(1, reached - 1) and it.kind in ["weapon", "treasure"] and not h.bounds.has(Treasure.stem(it)) and Treasure.unsuited(h, it) == "" and (it.kind != "weapon" or _suits(h, it)))
				if fits.is_empty():
					break
				var it: Dictionary = rng.choice(fits)
				Treasure.bind(h, it)
				h.inventory.append(it)
				h.tally()
			else:
				var kinds := Familiar.callable(h).map(func(c: Array) -> String: return c[0])
				var c: Beast = Familiar.summon(_nearest(h, kinds), h, fights + n) if Familiar.is_mage(h) and kinds else Beast.make(rng.choice(["tortoise", "wolf", "peng", "tiger", "ape", "fox"]), h.name, fights + n)
				Companion.give(h, c)
		for it: Dictionary in h.inventory.duplicate():      # worn where it is at least as good as what was there
			if Treasure.is_bound(h, it) and it.slot:
				var had: Variant = h.equipment[it.slot]
				if had == null or it.kind != "weapon" or (_suits(h, it) and it.hands <= had.hands and Rules.mean(Treasure._dice(it)) + it.to_hit * 0.15 >= Rules.mean(Treasure._dice(had)) + had.to_hit * 0.15):
					h.equip(it)
		Treasure.release(h)
		for c: Beast in h.companions:
			if not c is Familiar:
				c.follow_instinct()
			var cost := Bonds.ritual(h, c.soul)
			_lend(Companion.essence(c).key, Rules.table("core_pieces"), c.soul < Companion.TOP and Companion.sated(c, h))
			if Companion.obstacle(c, h, p) == "" and Purse.total(p) - _saved(h) >= cost:
				Companion.raise(c, h, p)
				paid.bonds += cost
		for t: Crafts.Target in Crafts.targets(p):
			if t.owner != h or not Treasure.is_bound(h, t.item):
				continue
			var cost := Bonds.ritual(h, Treasure.shape(t.item)) + Treasure.price(t.item) if Treasure.shape(t.item) < Treasure.TOP else 0
			for n: Array in Treasure.needs(t.item) if cost else []:
				_lend(n[0], n[1], Treasure.sated(h, t.item))
			if cost and Treasure.obstacle(p, h, t.item) == "" and Purse.total(p) - _saved(h) >= cost:
				Treasure.leave(p, t, 0, "", 0, null)
				paid.bonds += cost
				break


## Is it the kind of weapon this hero fights with?
func _suits(h: Hero, it: Dictionary) -> bool:
	var had: Variant = h.equipment.weapon
	return had == null or (it.skill == had.skill and it.reach >= had.reach)


## The familiar whose magic this mage knows best.
func _nearest(h: Hero, kinds: Array) -> String:
	return Records.largest(kinds, func(kind: String) -> int: return h.skill(Familiar.summon(kind, h, 1).family()))


## What a party lacks of a material it could have gathered: it pays what it is worth.
func _lend(key: String, n: int, now: bool) -> void:
	var lacks := n - Crafts.held(p, key)
	if now and lacks > 0 and Purse.total(p) > Rules.item(key).value * lacks * 2:
		_pay("bonds", Rules.item(key).value * lacks, p.members[0])
		p.members[0].give(Rules.item(key), lacks)
