class_name Guards
extends RefCounted
## The guards of settlements, who meet the packs that follow the party into them, and what each place holds against or for it.
## See ``worldgen/play/guards.py``.
##
## A village has a squad of five, a town two, a city three, a capital one more. They come one after the other. Every guard who dies or is badly
## wounded lowers the standing of the party there, because it has brought the monsters. The fallen are replaced over days, and anger fades.

const SQUAD := 5
const LEVELS := [0, 1, 3, 5]                # above the monsters of the land, by the tier of the place
const TOUGHNESS := 1.2
const ROUNDS := 40                          # a squad that has not won by then is relieved
const BADLY := 1 / 3.0                      # share of hit points below which a guard counts as badly wounded
const KILLED := -6
const WOUNDED := -2
const OVERRUN := -10
const HELPED := 10                          # for a quest done for the place
const FORGETS := 1.0                        # a day
const RECRUITS := 2.0                       # guards a day who take the place of the fallen
const SEES := 12                            # columns from the party at which they notice who follows it ...
const WALL_WATCH := 4                       # ... and from the place itself


## What the party has to do with one place.
class Watch:
	var standing := 0.0
	var missing := 0.0
	var seen := 0
	var clashes := 0


class Clash:
	var level := 0
	var squads := 0
	var killed := 0
	var wounded := 0
	var won := false
	var slain := []
	var fled := []
	var left := []
	var change := 0
	var log: Array = []


var w: World
var now := func() -> int: return 0          # the minute it is
var keeps: Keeps = null                     # strongholds keep their own standing
var watches := {}                           # site -> Watch, only where something has happened
var regard := func(_site: Records.Site) -> float: return 0.0      # what its people adds to the standing of a place
var heard := func(_site: Records.Site, _by: float) -> void: pass    # called with every change
var renown: Renown = null                   # who has done what, where every hero has a name of their own
var _grounds := {}


func _init(world: World) -> void:
	w = world


# ------------------------------------------------------------- facts ----
static func full(site: Records.Site) -> int:
	var tier := Towns.tier_of(site)
	return SQUAD * (tier + int(site.kind == "capital")) if tier > 0 else 0


func level(site: Records.Site) -> int:
	return maxi(1, Rules.rounded(w.f.wild_level[site.y * w.w + site.x]) + LEVELS[maxi(0, Towns.tier_of(site))])


func ready(site: Records.Site) -> int:
	if keeps and keeps.has(site) and keeps.can_fight(site):
		return 0                                            # under attack or fallen: nobody is free for this
	var r := _now(site)
	return maxi(0, full(site) - (Rules.rounded(r.missing) if r else 0))


func standing(site: Records.Site) -> int:
	if keeps and keeps.has(site):
		return keeps.standing(site)
	return Rules.rounded(clampf(deeds(site) + regard.call(site), -100, 100))


## The part of the standing that the party has earned in this very place.
func deeds(site: Records.Site) -> float:
	if renown:
		return renown.earned(renown.speaker(), "site:%d" % site.id)
	if keeps and keeps.has(site):
		return keeps.deeds(site)
	var r := _now(site)
	return r.standing if r else 0.0


## Why nobody serves the party here, or "".
func refusal(site: Records.Site) -> String:
	if keeps and keeps.has(site):
		return keeps.refusal(site)
	if standing(site) > Towns.CLOSED:
		return ""
	return ("%s does not serve those who led monsters to it." if deeds(site) < 0 else "%s does not serve the party: its people think too badly of it.") % site.name \
		+ " Work from the mission hall or time may mend that."


func text(site: Records.Site) -> String:
	var n := ready(site)
	return "No guards." if full(site) == 0 else "No guards are left." if n == 0 else "%s of level %d in %s." % [Words.count(n, "guard"), level(site), Words.count((n + SQUAD - 1) / SQUAD, "squad")]


## Whether a column of the map lies within a place, ``margin`` columns around it included.
func on_ground(site: Records.Site, at: Vector2i, depth: int, margin: int = 0) -> bool:
	var key := [site.id, depth]
	if not _grounds.has(key):
		var box := Rect2i()
		for st: Layout.Structure in w.layout.of(site):
			if st.kind != Layout.YARD and st.level == -depth:
				box = st.box if box.size == Vector2i.ZERO else box.merge(st.box)
		_grounds[key] = box
	var g: Rect2i = _grounds[key].grow(margin)
	return _grounds[key].size != Vector2i.ZERO and at.y >= g.position.y and at.y < g.end.y and posmod(at.x - g.position.x, w.voxels()) < g.size.x


# ----------------------------------------------------- what happens ----
## The record of a place, with the time since the last look worked in; null where nothing has happened.
func _now(site: Records.Site) -> Watch:
	var r: Watch = watches.get(site.id)
	var t: int = now.call()
	if r and t > r.seen:
		var days := (t - r.seen) / 1440.0
		r.seen = t
		r.missing = maxf(0.0, r.missing - days * RECRUITS)
		if r.standing < 0:
			r.standing = minf(0.0, r.standing + days * FORGETS)
	return r


func _record(site: Records.Site) -> Watch:
	if not watches.has(site.id):
		watches[site.id] = Watch.new()
		watches[site.id].seen = now.call()
	return _now(site)


func change(site: Records.Site, by: float) -> void:
	if renown:
		renown.earn("site:%d" % site.id, by)
		if by < 0 and renown.sects.owner(site):              # its guards are disciples
			renown.change_faction(renown.sects.owner(site), by * Renown.OWNED)
		return
	if keeps and keeps.has(site):
		return keeps.change(site, int(by))
	var r := _record(site)
	var before := r.standing
	r.standing = clampf(before + by, -100, 100)
	heard.call(site, r.standing - before)


func helped(site: Records.Site) -> void:
	if full(site):
		change(site, HELPED)


## The guards attack a pack (of ``Life.Being``) that has followed the party. The fight is played to its end at once. Null if nobody is left to do it.
func meet(site: Records.Site, pack: Array, dark: bool) -> Clash:
	var n := ready(site)
	if n == 0 or pack.is_empty():
		return null
	var r := _record(site)
	r.clashes += 1
	var c := Clash.new()
	c.level = level(site)
	var key := Lattice.mix([w.seed_value, "guards", site.id, r.clashes, now.call()])
	var rng := Lattice.rng([key])
	var foes := _spawn(pack, key & 0x7FFFFFFF)
	var guard := Monster.derive("guard", "Guard", c.level, ["humanoid"], "medium", [SQUAD, SQUAD], TOUGHNESS)
	var kinds := {}
	for b: Variant in pack:
		var called := Lore.called(b)
		kinds[called] = kinds.get(called, 0) + 1
	var first := mini(SQUAD, n)
	c.log.append("%s followed the party into %s. %s" % [", ".join(kinds.keys().map(func(k: String) -> String: return Words.count(kinds[k], k))), site.name,
		"A squad of %d guards of level %d attacks." % [first, c.level] if first > 1 else "The last guard, level %d, attacks." % c.level])
	while n > 0 and foes.any(func(f: Array) -> bool: return f[0].in_fight()):
		var squad := range(mini(SQUAD, n)).map(func(_i: int) -> Monster: return Monster.spawn(guard, rng))
		if squad.size() > 1:
			for i in range(squad.size()):
				squad[i].name = "Guard %d" % (i + 1)
		n -= squad.size()
		c.squads += 1
		var groups := {}
		for f: Array in foes:
			if f[0].in_fight():
				groups.get_or_add(f[0].template.key, []).append(f[0])
		Skirmish.new(squad, groups.values(), Lattice.mix([key, c.squads]), dark).run(ROUNDS)
		for g: Monster in squad:
			c.killed += int(not g.alive())
			c.wounded += int(g.alive() and g.hp < g.max_hp * BADLY)
	for f: Array in foes:
		if f[0].alive():
			f[1].hurt = 1 - f[0].hp / float(f[0].max_hp)
		(c.slain if not f[0].alive() else c.fled if f[0].fled else c.left).append(f[1])
	c.won = c.left.is_empty()
	r.missing += c.killed
	c.change = c.killed * KILLED + c.wounded * WOUNDED + (0 if c.won else OVERRUN)
	var hurt := []
	for h: Array in [[c.killed, "dead"], [c.wounded, "badly wounded"]]:
		if h[0]:
			hurt.append("%s %s %s" % [Words.count(h[0], "guard"), "is" if h[0] == 1 else "are", h[1]])
	var end := ("The monsters are beaten or have run" if c.fled else "The monsters are beaten") if c.won else \
		"The guards are beaten, and %s %s still after the party" % [Words.count(c.left.size(), "monster"), "is" if c.left.size() == 1 else "are"]
	c.log.append("%s: %s." % [end, ", ".join(hurt)] if hurt else end + ". No guard is badly hurt.")
	if c.change:
		var before := refusal(site)
		change(site, c.change)
		c.log.append("%s blames the party for it. The party's reputation there falls to %d.%s" % [site.name, standing(site), " Nobody there serves it now." if before == "" and refusal(site) else ""])
	return c


## [monster, creature] for each of a pack, with the wounds it has.
func _spawn(pack: Array, seed_: int) -> Array:
	var rng := Lattice.rng(["spawn", seed_])
	var made := pack.map(func(b: Variant) -> Monster: return Monster.spawn(Monster.template_of(b.species, b.level, b.aspect), rng))
	var order := []                                          # by kinds, as they stand in a fight
	var waiting := {}
	var groups := {}
	for i in range(pack.size()):
		waiting.get_or_add(pack[i].species.key, []).append(pack[i])
		groups.get_or_add(made[i].template.key + "|" + made[i].template.aspect, []).append(made[i])
	for g: Array in groups.values():
		for i in range(g.size()):
			if g.size() > 1:
				g[i].name += " %d" % (i + 1)
			var b: Variant = waiting[g[i].template.key].pop_front()
			if b.hurt:
				g[i].hp = maxi(1, Rules.rounded(g[i].max_hp * (1 - b.hurt)))
			order.append([g[i], b])
	return order


# -------------------------------------------------------------- save ----
func to_dict() -> Dictionary:
	var out := {}
	for id: int in watches:
		var r: Watch = watches[id]
		out[str(id)] = [r.standing, r.missing, r.seen, r.clashes]
	return out


func load_from(d: Dictionary) -> void:
	for id: String in d:
		var r := Watch.new()
		r.standing = d[id][0]
		r.missing = d[id][1]
		r.seen = int(d[id][2])
		r.clashes = int(d[id][3])
		watches[int(id)] = r
