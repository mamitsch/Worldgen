class_name Camp
extends RefCounted
## A night in the open: what it gives back, what it costs in supplies, and who comes. See ``worldgen/play/rest.py`` and ``supplies.py``.
##
##     var c := Camp.new(party, minutes, fed)
##     for _n in range(Camp.HOURS):
##         if c.disturbed(level, dark, near, settled): ...      # c.raid(pack, level), then c.ambush() and a fight
##         minutes += 60                                        # an hour passes for the world
##         c.hour(minutes)
##     c.wake(minutes)

const HOURS := 8
const STAMINA_HOURS := 4.0
const FULL_MANA_QUALITY := 4.0          # so good a bed gives back all spell points
const MANA_VITALITY := 16
const HP_SHARE := 0.25
const SLEPT_OFF_AFTER := 6
const POISON_MINUTES := 6
const HUNGRY_RATE := 0.5                # without supplies: healing by the hour, and up to which share it goes
const HUNGRY_HP := 0.5
const HUNGRY_SP := 0.25
const AMBUSH_BASE := 2.0
const AMBUSH_MAX := 12.0
const AMBUSH_NIGHT := 1.5
const AMBUSH_NEAR := 10.0
const AMBUSH_SETTLED := 0.25
const AMBUSH_PER_NIGHT := 40.0
const AMBUSH_PAUSE := 12                # hours without another one
const NEAR := 24                        # columns: who is this close may stumble on the camp
const MAX_PACK := 8
const PACK_BUDGET := 0.6
const NIGHT_KINDS := ["undead", "demon", "slime"]
const SLEPT_OFF := ["asleep", "afraid", "nauseated", "irritated", "blinded", "silenced", "slowed", "weakened", "hasted", "blessed", "hidden", "defending", "charmed",
	"armored", "armormelt", "antimagic", "missile_shield", "berserk"]
const START_NIGHTS := 2


class Sleeper:
	var who: Hero
	var hp: int
	var stamina: int
	var sp := {}
	var healing := 0                    # hours free of poison and disease: only these close wounds
	var hp_rate: float
	var sp_rate := {}
	var hp_top: int
	var sp_top := {}


var party: Party
var rng: PyRandom
var log: Array = []
var fed := 1.0                          # share of the supplies the sleepers needed that they had
var fed_hours: float                    # paid for, but not slept yet
var slept := 0
var _sleepers: Array = []
var barrier := 0                        # of the formation around the camp: what it stops


func _init(of: Party, minutes: int, paid: float, quality: float = 1.0, supplied: bool = false) -> void:
	party = of
	fed_hours = paid
	var all := 0
	for m in party.members:
		all += m.hp
	rng = Lattice.rng(["rest", minutes, party.members.size(), all])
	var living := party.members.filter(func(m: Hero) -> bool: return m.alive())
	if not supplied and living:
		_supper(living.size())
	for m: Hero in living:
		_sleepers.append(_bed(m, quality))


func _supper(eaters: int) -> void:
	var owed := minf(HOURS, fed_hours)
	var due := ceili(eaters * (HOURS - owed) / HOURS - 1e-9)
	var eaten := eat(party, due)
	fed_hours -= owed
	fed = (owed + (HOURS - owed) * (eaten / float(due) if due else 1.0)) / HOURS
	var left := portions(party)
	if eaten:
		log.append("The party uses %d portion%s of supplies, %s left." % [eaten, "" if eaten == 1 else "s", str(left) if left else "none"])
	if fed < 0.999:
		log.append(("Too few supplies" if fed > 0 else "No supplies") + ": hungry and cold, the party can recover only in part.")


## Spell points an hour of rest gives back in each realm.
static func mana(m: Hero) -> Dictionary:
	var first: String = m.past_classes[0][0] if m.past_classes else m.cls_key
	var by_class: Dictionary = Rules.table("mana_regen")
	var out := {}
	for i in range(Rules.REALMS.size()):
		out[Rules.REALMS[i]] = maxi(1, (by_class[first][i] if by_class.has(first) else 1) + int(m.attributes.vit >= MANA_VITALITY))
	return out


func _bed(m: Hero, quality: float) -> Sleeper:
	var s := Sleeper.new()
	s.who = m
	s.hp = m.hp
	s.stamina = m.stamina
	var rate := HUNGRY_RATE + (1 - HUNGRY_RATE) * fed
	s.hp_rate = maxf(1, m.max_hp * HP_SHARE + m.attr("vit") / 3.0) * quality / HOURS * rate
	s.hp_top = ceili(m.max_hp * (HUNGRY_HP + (1 - HUNGRY_HP) * fed))
	var by_hour := mana(m)
	for r: String in m.sp:
		s.sp[r] = m.sp[r][0]
		s.sp_rate[r] = (m.sp[r][1] / float(HOURS) if quality >= FULL_MANA_QUALITY else float(by_hour[r])) * rate
		s.sp_top[r] = ceili(m.sp[r][1] * (HUNGRY_SP + (1 - HUNGRY_SP) * fed))
	return s


## Percent chance per hour that something finds the camp, for a place of a monster level.
static func danger(level: float, dark: bool, near: bool, settled: bool) -> float:
	var p := clampf(AMBUSH_BASE + maxf(0, level), 0, AMBUSH_MAX)
	if dark:
		p *= AMBUSH_NIGHT
	if near:
		p += AMBUSH_NEAR
	if settled:
		p *= AMBUSH_SETTLED
	return minf(Grid.dec(p, 2), 100 * (1 - (1 - AMBUSH_PER_NIGHT / 100) ** (1.0 / HOURS)))


func disturbed(level: float, dark: bool, near: bool, settled: bool) -> bool:
	return rng.random() * 100 < danger(level, dark, near, settled) * calm(party) * (Talismans.FOUND if barrier else 1.0)


## Lays a formation around the camp, if the party wants it and somebody can.
func fence() -> void:
	var by := Talismans.warden(party) if Ranks.on and party.fencing else null
	if by:
		Crafts._spend(party, Talismans.STONES, 1)
		barrier = Talismans.strength(by)
		log.append("%s lays a formation around the camp, %d array stones left." % [by.name, Talismans.stones(party)])


## A good Spirit Sense keeps the camp out of the way of others: up to half as many come.
static func calm(of: Party) -> float:
	var by := SkillList.best(of, "scouting") if Ranks.on else null
	return 1 - by.skill("scouting") / 200.0 if by else 1.0


## The first of a pack that a raid on this camp brings; the wilder the land and the larger the party, the more.
func raid(pack: Array, level: float) -> Array:
	return within(pack, level, _sleepers.size())


## The first of a pack that so many meet.
static func within(pack: Array, level: float, heads: int) -> Array:
	var most := maxf(1, level) * maxi(1, heads) * PACK_BUDGET
	var out := []
	var total := 0
	for c: Variant in pack.slice(0, MAX_PACK):
		if out and total + c.level > most:
			break
		out.append(c)
		total += c.level
	return out


## An hour of sleep has passed; ``now`` is the time after it.
func hour(now: int) -> void:
	slept += 1
	for s: Sleeper in _sleepers:
		var m := s.who
		if not m.alive():
			continue
		m.stamina = mini(m.max_stamina, maxi(m.stamina, s.stamina + int(m.max_stamina / STAMINA_HOURS * slept + 0.999)))
		for r: String in s.sp:
			m.sp[r][0] = maxi(m.sp[r][0], mini(s.sp_top[r], s.sp[r] + int(s.sp_rate[r] * slept + 0.999)))
		if not m.has("poisoned") and not m.has("diseased"):
			s.healing += 1
			m.hp = maxi(m.hp, mini(s.hp_top, s.hp + int(s.hp_rate * s.healing + 0.999)))
	var cured := fade_poison(party, now - 60, now)
	if cured:
		log.append("The poison has left %s." % ", ".join(cured))


## Everybody wakes in the morning.
func wake(minutes: int) -> void:
	if slept >= SLEPT_OFF_AFTER:
		for s: Sleeper in _sleepers:
			for c: String in s.who.conditions.keys():
				if c in SLEPT_OFF or c.begins_with("ward:"):
					s.who.conditions.erase(c)
	var hp := 0
	var sp := 0
	for s: Sleeper in _sleepers:
		hp += s.who.hp - s.hp
		for r: String in s.sp:
			sp += s.who.sp[r][0] - s.sp[r]
	log.append("The party sleeps for %d hour%s and wakes at %02d:%02d on day %d (%d hit points and %d spell points restored)." % [
		slept, "" if slept == 1 else "s", minutes / 60 % 24, minutes % 60, minutes / 1440 + 1, hp, sp])
	log.append_array(ailing(party))


## A line for each wounded hero whom poison or disease keeps from healing in their sleep.
static func ailing(of: Party) -> Array:
	var out := []
	for m in of.members:
		if m.alive() and m.hp < m.max_hp:
			for c: String in ["poisoned", "diseased"]:
				if m.has(c):
					out.append("%s is %s: %s." % [m.name, c, "wounds heal only once the poison is gone" if c == "poisoned" else "no wound heals until that is cured"])
	return out


## Something falls upon the camp, and not everybody wakes in time.
func ambush() -> void:
	fed_hours += fed * maxi(0, HOURS - slept)
	var late := []
	var wary := barrier > 0 or (Ranks.on and SkillList.party_step(party, "scouting") > 2)
	for s: Sleeper in _sleepers:
		s.who.conditions.erase("asleep")
		if not wary and rng.randint(1, 100) > clampi(55 + 2 * s.who.attr("spd"), 20, 95) and s.who.add_condition("asleep", rng.randint(1, 3)):
			late.append(s.who.name)
	log.append("After %d hour%s of sleep the watch cries out." % [slept, "" if slept == 1 else "s"])
	if barrier:
		log.append("They run into the formation, and everybody is awake.")
	elif wary:
		log.append("%s has felt them coming, and everybody is awake." % SkillList.best(party, "scouting").name)
	if late:
		log.append(", ".join(late) + " still asleep.")


## Poison wears off with time, a turn in six minutes. Returns the names of those who are rid of it.
static func fade_poison(of: Party, before: int, now: int) -> Array:
	var turns := now / POISON_MINUTES - before / POISON_MINUTES
	var cured := []
	for m in of.members if turns > 0 else []:
		if m.alive() and m.has("poisoned") and m.conditions.poisoned[0] != Rules.PERMANENT:
			m.conditions.poisoned[0] -= turns
			if m.conditions.poisoned[0] <= 0:
				m.cure("poisoned")
				cured.append(m.name)
	return cured


# ----------------------------------------------------------- supplies ----
static func _packed(m: Hero) -> Array:
	return Records.ordered(Bags.carried(m).values().filter(func(t: Array) -> bool: return t[0].kind == "supply"), func(t: Array) -> float: return -t[0].weight)


static func portions(of: Party) -> int:
	var n := 0
	for m in of.members:
		for t: Array in _packed(m):
			n += t[1]
	return n


static func supplies_text(of: Party) -> String:
	var n := portions(of)
	var nights := n / maxi(1, of.members.filter(func(m: Hero) -> bool: return m.alive()).size())
	return "none" if n == 0 else "%d portion%s, %s night%s" % [n, "" if n == 1 else "s", str(nights) if nights else "not a full", "s" if nights > 1 else ""]


## Uses up portions, always from the pack that is the most loaded. Returns how many were there.
static func eat(of: Party, count: int) -> int:
	for eaten in range(count):
		var full := of.members.filter(func(m: Hero) -> bool: return not _packed(m).is_empty())
		if full.is_empty():
			return eaten
		var m: Hero = Records.largest(full, func(h: Hero) -> float: return h.load_felt() / maxf(1, h.carrying_capacity()))
		m.take(_packed(m)[0][0].key)
	return count


## Spreads portions over the packs, each to the one with the lightest burden. Returns how many fitted.
static func stow(of: Party, it: Dictionary, count: int) -> int:
	for done in range(count):
		var free := of.members.filter(func(m: Hero) -> bool: return m.alive() and Bags.room_for(m, it) > 0)
		if free.is_empty():
			return done
		Records.smallest(free, func(m: Hero) -> float: return (m.load_felt() + it.weight) / maxf(1, m.carrying_capacity())).give(it)
	return count


## What a new party sets out with.
static func outfit(of: Party) -> void:
	stow(of, Rules.item("supplies"), START_NIGHTS * of.members.size())
