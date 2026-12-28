extends SceneTree
## How hard is a dungeon? Parties of the level at which a block of three floors begins go down to its boss and fight by themselves:
## godot --headless --path godot -s tests/blocks.gd -- PARTIES.json [RUNS] [COMPANIONS] [HARD] [ABOVE] [BONDS] [LEVELS]
## The parties come from ``parties_export.py``. A party meets PACKS packs a floor, rests on every floor and before the boss, wins back half of
## its mana between fights, and runs when it goes badly. For every floor and for the boss: how many of those who began it got through, how many
## had to run, how many never came back, and how many heroes fell. BONDS: how every place for a bond is filled: "mix", or one kind of help for all
## of them, such as "guard", "dodge", "counter" (mages: "ward", "focus", "spring"), "swords" or "pearls"; "one": one companion each and no more; "one sword" and "one pearl": a treasure each.
## Parties of ``career.gd`` bring the bonds they really have when BONDS is left out.

const PACKS := 3
const RUN_BELOW := 0.4                  # share of its hit points at which a party runs, or with this many down
const RUN_FALLEN := 2
var LEVELS := [2, 5, 9, 14, 20, 28, 36, 44]

var careers: Array
var hard := 1.0
var probe := false                      # every floor is begun by a fresh party, whatever happened before
var above := 0                          # levels the party has more than the block asks for
var bonds := ""                         # see above
var companions := 0                     # how many of the heroes have a spirit beast or a familiar


func _init() -> void:
	Tables.warm()
	var args := OS.get_cmdline_user_args()
	careers = JSON.parse_string(FileAccess.get_file_as_string(args[0]))
	var runs := int(args[1]) if args.size() > 1 else 40
	companions = int(args[2]) if args.size() > 2 else 0
	if args.size() > 3 and args[3] != "-":                  # the same hardness everywhere, to find the right one
		Delve.HARD = [[1] + Array(args[3].split_floats(",")), [60] + Array(args[3].split_floats(","))]
		probe = true
	above = int(args[4]) if args.size() > 4 else 0
	bonds = args[5] if args.size() > 5 else ""
	if args.size() > 6:
		LEVELS = Array(args[6].split(",")).map(func(l: String) -> int: return int(l))
	print("level   floor 1           floor 2           floor 3           boss              the block")
	print("        through/ran/lost, heroes fallen each")
	var all := [0, 0, 0]
	for level: int in LEVELS:
		var rows := [[0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0], [0, 0, 0, 0]]
		for k in range(runs):
			var end := _run(level, k, rows)
			all[end] += 1
		var line := "%-6d" % level
		for r: Array in rows:
			var n := maxi(1, r[0] + r[1] + r[2])
			line += "%5d/%2d/%2d %4.1f   " % [100 * r[0] / n, 100 * r[1] / n, 100 * r[2] / n, r[3] / float(n)]
		print(line, "%3d of %d" % [rows[3][0], runs])
	var n: int = all[0] + all[1] + all[2]
	print("all blocks: %d %% cleared, %d %% ran, %d %% never came back" % [100 * all[0] / n, 100 * all[1] / n, 100 * all[2] / n])
	quit(0)


func party_at(k: int, level: int) -> Party:
	var by: Dictionary = careers[k % careers.size()]
	var at: String = Records.smallest(by.keys(), func(l: String) -> int: return absi(int(l) - level))
	var p := Party.from_list(by[at])
	for h: Hero in p.members:
		h.rise_to(level)
		Minor.decide(h)
	Ranks.arrange(p)
	if bonds:
		for i in range(p.members.size()):
			_fill(p.members[i], i, k, level)
		return p
	for i in range(mini(companions, p.members.size())):
		var h := p.members[i]
		var kinds := Familiar.callable(h).map(func(c: Array) -> String: return c[0])
		var c: Beast
		if Familiar.is_mage(h) and kinds:
			c = Familiar.summon(kinds[k % kinds.size()], h, k)
		else:
			c = Beast.make(["tortoise", "wolf", "peng", "tiger", "ape", "fox"][(i + k) % 6], h.name, k)
		Companion.give(h, c)
		c.soul = Rules.table("growth").filter(func(need: int) -> bool: return level >= need).size()
		c.core = c.soul - 1
		if not c is Familiar:
			c.follow_instinct()
		c._refresh()
		c._settle_body()
		c.hp = c.max_hp
	return p


const HELP := {"guard": "ward", "dodge": "focus", "counter": "spring"}      # what a familiar does where others have a beast


## Fills the places a hero has for bonds.
func _fill(h: Hero, i: int, k: int, level: int) -> void:
	h.bounds = {}
	var soul: int = mini(h.realm, Rules.table("growth").filter(func(need: int) -> bool: return level >= need).size())
	for n in range(1 if bonds.begins_with("one") else Bonds.places(h)):
		if bonds in ["swords", "pearls", "one sword", "one pearl"] or (bonds == "mix" and n == 1):
			var it := Rules.item("fate_%s_%s_%d" % ["sword" if "sword" in bonds else "pearl", ["fire", "water", "metal"][n], soul])
			Treasure.bind(h, it)
			h.give(it)
			if it.kind != "weapon":
				h.equip(it)
			Treasure.release(h)
			continue
		var kinds := Familiar.callable(h).map(func(c: Array) -> String: return c[0])
		var c: Beast = Familiar.summon(kinds[(k + n) % kinds.size()], h, k + n) if Familiar.is_mage(h) and kinds else Beast.make(["tortoise", "wolf", "peng", "tiger", "ape", "fox"][(i + k + n) % 6], h.name, k + n)
		Companion.give(h, c)
		if HELP.has(bonds):
			c.task = HELP[bonds] if c is Familiar else bonds
		c.soul = soul
		c.core = soul - 1
		if not c is Familiar:
			c.follow_instinct()
		c._refresh()
		c._settle_body()
		c.hp = c.max_hp


## 0 cleared, 1 ran, 2 never came back
func _run(level: int, k: int, rows: Array) -> int:
	var p := party_at(k, level + above)
	var rng := Lattice.rng(["blocks", level, k])
	var themes: Array = Dungeon.table().themes.map(func(t: Dictionary) -> String: return t.key)
	var theme: String = themes[k % themes.size()]
	for f in range(4):
		_rest(p, 1.0)
		var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
		var end := 0
		for i in range(1 if f == 3 else PACKS):
			var tier := level + mini(f, 2)
			hard = Delve.hardness(mini(f, 2) + 1, tier, f == 3)
			var pack := Dungeon.make_boss(rng, 0, 0, tier, theme) if f == 3 else Dungeon.make_pack(rng, 0, 0, rng.weighted(Dungeon.KINDS.keys(), Dungeon.KINDS.values()), tier, theme, Dungeon.FIRST_FLOOR_PACKS if level == 1 and f == 0 else 1.0)
			end = _fight(p, pack, rng, f == 3)
			if end:
				break
			_rest(p, 0.5)
		rows[f][end] += 1
		rows[f][3] += up - p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
		if end and not probe:
			return end
		if end:
			p = party_at(k, level + above)
	return 0


func _rest(p: Party, mana: float) -> void:
	for h: Hero in p.members:
		if h.alive():
			h.hp = h.max_hp
			h.conditions.clear()
			h.stamina = h.max_stamina
			for c: Beast in h.companions if mana == 1.0 else []:
				if c.rests == 0:
					c.hp = c.max_hp
			for r: String in h.sp:
				h.sp[r][0] = mini(h.sp[r][1], h.sp[r][0] + ceili((h.sp[r][1] - h.sp[r][0]) * mana))


func _fight(p: Party, pack: Dungeon.Pack, rng: PyRandom, boss: bool) -> int:
	var seed_ := rng.below(1 << 30)
	var up := p.members.filter(func(h: Hero) -> bool: return h.alive()).size()
	var groups := Delve.spawn_pack(pack, Lattice.rng(["pack", seed_]), up, p.members.size(), 1.0, seed_, theme_name(), hard)
	var e := Encounter.new(p.members, groups, seed_, {"dark": 0 if boss else 2})
	e.home = p
	e.award_xp = false
	e.foes_stay = boss
	while e.winner == "" and e.round_no < 60:
		var standing := p.members.filter(func(h: Hero) -> bool: return h.in_fight())
		var orders := {}
		if Encounter._fitness(p.members) < RUN_BELOW or up - standing.size() >= RUN_FALLEN:
			for h: Hero in standing:
				orders[h] = Order.of(Order.FLEE)
		e.play(orders)
	return 0 if e.winner == "party" else 2 if e.winner == "monsters" else 1


func theme_name() -> String:
	return "measured"
