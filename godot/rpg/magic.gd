class_name Magic
extends RefCounted
## Casting spells: cost, the risk of a misspoken spell, resistance, effects. See ``worldgen/rpg/magic.py``.
##
## ``ev`` is the list of ``FightEvent`` that grows with what happens.

const BOOK_POWER := 1.4                                     # Divine: damage and healing of a family
const RESIST_LESS := 15                                     # Legendary: its spells are harder to resist
const ITEM_POWER := 2
const REBIRTH := [0, 10, 33, 66]                            # percent of the hit points a Phoenix comes back with, by stage
const CONDITION_TEXT := {"armormelt": "left with softened armour", "antimagic": "wrapped in anti-magic", "stoned": "turned to stone"}


static func _note(ev: Array, kind: String, actor: Actor, target: Actor, text: String, amount: int = 0, detail: String = "") -> void:
	ev.append(FightEvent.new(kind, actor, target, amount, text, detail))


static func hostile(spell: Dictionary) -> bool:
	return spell.target in ["one", "group", "groupN", "all", "cloud"]


## Percent chance that a spell is misspoken. Alchemy is mixed, not spoken.
static func fizzle_chance(caster: Actor, spell: Dictionary, power: int) -> int:
	if not caster is Hero or caster.mixes(spell) or caster.legend("oratory"):
		return 0
	return clampi(spell.level * 6 + power * 4 - caster.skill("oratory") / 2 - caster.skill(spell.family) / 4 - caster.level * 2, 0, 60)


static func _resistance(target: Actor, caster: Actor, spell: Dictionary) -> int:
	var r := target.resist(spell.realm)
	return r / 2 if r > 0 and spell.realm == "fire" and caster.higher_dao() == "sun" else r


static func resist_chance(target: Actor, caster: Actor, spell: Dictionary, power: int, base: int = 0) -> int:
	if spell.realm == "mental" and target.level < caster.level and caster.higher_dao() == "still_water":
		return 0
	var v := base + _resistance(target, caster, spell) + 2 * (target.level - caster.level) - 4 * power
	return clampi(v - RESIST_LESS * int(caster.legend(spell.family) > 0), 0, 95)


## Death by magic. A boss or unique monster takes a grievous wound instead.
static func kill(target: Actor, caster: Actor, ev: Array, why: String, rng: PyRandom) -> void:
	if target.deathless():
		grievous_wound(target, maxi(1, Rules.rounded(target.max_hp * Rules.rule("wound_share"))), caster, ev, rng)
	elif not rebirth(target, caster, ev):
		target.die()
		_note(ev, "death", caster, target, "%s %s." % [target.name, why])


## The gift of the Phoenix: once a fight, what should have killed it leaves it with new strength.
static func rebirth(target: Actor, actor: Actor, ev: Array) -> bool:
	var stage := target.gift("rebirth")
	if stage == 0 or target.has("reborn") or not target.alive():
		return false
	target.hp = maxi(1, target.max_hp * REBIRTH[stage] / 100)
	target.conditions["reborn"] = [Rules.PERMANENT, 1]
	_note(ev, "cheat_death", actor, target, "%s rises from the flames!" % target.name)
	return true


## What a killing blow does to a foe too mighty to die of it: heavy damage and a harm that hampers it.
static func grievous_wound(target: Actor, amount: int, actor: Actor, ev: Array, rng: PyRandom) -> void:
	_note(ev, "wound", actor, target, "%s wounds %s grievously for %d more!" % [actor.name, target.name, amount], amount)
	apply_damage(target, amount, actor, ev, rng)
	var harm := ""
	for c: String in ["weakened", actor.wound()]:
		if c not in target.immune:
			harm = c
	if target.alive() and harm:
		inflict(target, harm, Rules.rule("wound_turns") + actor.skill("kirijutsu") / 25, 1 + actor.level / 5, actor, ev)


## Damage with the checks for death: a Valkyrie may cheat it once a fight.
static func apply_damage(target: Actor, amount: int, actor: Actor, ev: Array, rng: PyRandom) -> void:
	if amount <= 0 or not target.alive():
		return
	if amount >= target.hp and "cheat_death" in target.abilities and not target.has("cheated_death") and rng.random() < 0.35:
		target.hp = 1
		target.conditions["cheated_death"] = [Rules.PERMANENT, 1]
		_note(ev, "cheat_death", actor, target, "%s cheats death!" % target.name)
		return
	if amount >= target.hp and rebirth(target, actor, ev):
		return
	target.take_damage(amount)
	if not target.alive():
		_note(ev, "death", actor, target, "%s %s." % [target.name, "is destroyed" if "undead" in target.kinds or "construct" in target.kinds else "dies"])


static func inflict(target: Actor, cond: String, turns: int, power: int, actor: Actor, ev: Array) -> bool:
	if cond == "stoned":
		turns = Rules.PERMANENT
	if (cond == "stoned" and target.deathless()) or not target.add_condition(cond, turns, power):      # no boss ends as a statue
		_note(ev, "immune", actor, target, "%s is immune." % target.name, 0, cond)
		return false
	_note(ev, "condition", actor, target, "%s is %s." % [target.name, CONDITION_TEXT.get(cond, cond)], turns, cond)
	return true


static func _touches(spell: Dictionary, t: Actor) -> bool:
	return not spell.params.has("kinds") or spell.params.kinds.any(func(k: String) -> bool: return k in t.kinds)


## Casts a spell on the given targets. ``free`` for items: no cost, and it never fails. ``fight``: null in camp.
## ``splash``: further foes a damage spell reaches when the caster knows how to spread it.
static func cast(caster: Actor, spell: Dictionary, power: int, targets: Array, rng: PyRandom, free: bool = false, fight: Encounter = null, splash: Array = []) -> Array:
	var ev := []
	var p: Dictionary = spell.params
	var evil := hostile(spell)
	if not free:
		caster.pay(spell, power)
		Companion.refund(caster, spell.realm, spell.cost * power, ev)
		caster.spend_stamina(Rules.rule("cast_stamina"))
		var fail := maxi(fizzle_chance(caster, spell, power) if fight else 0, 12 * caster.strength("antimagic"))
		if rng.randint(1, 100) <= fail:
			if evil and rng.random() < 0.25:
				var hurt := Rules.roll([power, 4, 0], rng)
				_note(ev, "backfire", caster, caster, "%s's %s backfires for %d!" % [caster.name, spell.name, hurt], hurt, spell.key)
				apply_damage(caster, hurt, caster, ev, rng)
			else:
				_note(ev, "fizzle", caster, null, "%s's %s fizzles." % [caster.name, spell.name], 0, spell.key)
			return ev
		if fight and fight.is_worthy_fight(caster):         # words spoken outside a fight, or against weaklings, teach nothing
			if caster.use_skill(spell.family, rng, Rules.rule("lessons_spell")):
				_note(ev, "skill", caster, null, "%s improves in %s magic." % [caster.name, spell.realm], 1, spell.family)
			if caster.use_skill("oratory", rng):
				_note(ev, "skill", caster, null, "%s improves in %s." % [caster.name, Rules.entry("skills", "oratory").name], 1, "oratory")
	if Ranks.on and not free:
		power = mini(maxi(power, Rules.rule("max_power")), power + Minor.power(caster, spell))
	_note(ev, "cast", caster, null, "%s casts %s%s." % [caster.name, spell.name, " (power %d)" % power if power > 1 else ""], power, spell.key)
	var mods := caster.spell_mods(spell)
	var worn: float = 1 + caster.worn_mod("spell_power") / 100.0 if not free else 1.0
	var divine: bool = not free and caster.legend(spell.family) > 1
	if not free and spell.kind in ["damage", "drain", "heal"]:
		worn *= Companion.focus(caster, ev)
	match spell.kind:
		"damage", "drain":
			_harm(caster, spell, power, targets, splash, mods, (worn * BOOK_POWER if divine else 1.0) * (Ranks.PALM if fight and fight.ranks and caster is Hero and not free and Ranks.TOUCH.has(spell.key) else 1.0), rng, ev)
		"condition":
			for t: Actor in targets:
				if not t.alive():
					continue
				var cond: String = p.condition if p.condition != "random" else rng.choice(Rules.table("maladies"))
				if rng.randint(1, 100) <= resist_chance(t, caster, spell, power, 15 - mods.get("condition", 0)):
					_note(ev, "resist", caster, t, "%s resists." % t.name, 0, spell.key)
				else:
					inflict(t, cond, Rules.roll(p.turns, rng) + power / 2 + mods.get("turns", 0), power, caster, ev)
		"kill":
			for t: Actor in targets:
				if not t.alive():
					continue
				if not _touches(spell, t) or p.get("immune", []).any(func(k: String) -> bool: return k in t.kinds):
					_note(ev, "no_effect", caster, t, "%s does nothing to %s." % [spell.name, t.name])
				elif rng.randint(1, 100) <= resist_chance(t, caster, spell, power, 45 + p.get("penalty", 0) - p.get("bonus", 0) - mods.get("kill", 0)):
					_note(ev, "resist", caster, t, "%s resists." % t.name, 0, spell.key)
					if p.get("otherwise"):
						inflict(t, p.otherwise, 6, power + 1, caster, ev)
				else:
					kill(t, caster, ev, "is banished" if p.has("kinds") else "is slain by magic", rng)
		"heal":
			var strength: float = worn * mods.get("heal", 1) * (BOOK_POWER if divine else 1.0)
			for t: Actor in targets:
				var n := t.heal(Rules.rounded(Rules.roll(p.dice, rng, power) * strength))
				if t.alive():
					_note(ev, "heal", caster, t, "%s recovers %d hit points." % [t.name, n], n, spell.key)
					if caster.higher_dao() == "dawn":
						for c: String in t.conditions.keys():
							if c in Rules.AILMENTS:
								t.cure(c)
								_note(ev, "cure", caster, t, "%s is no longer %s." % [t.name, c], 0, c)
								break
		"stamina":
			for t: Actor in targets:
				if t.alive():
					var n := t.restore_stamina(Rules.roll(p.dice, rng, power))
					if t.has("asleep") and t.stamina > t.max_stamina / 4:
						t.cure("asleep")
					_note(ev, "stamina", caster, t, "%s recovers %d stamina." % [t.name, n], n, spell.key)
		"cure":
			for t: Actor in targets:
				for cond: String in p.conditions if t.alive() else []:
					if not t.has(cond):
						continue
					var held := t.strength(cond)            # a stubborn affliction may hold against a weaker cure
					if held > power and rng.random() < 0.2 * (held - power):
						_note(ev, "cure_failed", caster, t, "%s is still %s." % [t.name, cond], 0, cond)
						continue
					t.cure(cond)
					if cond == "stoned" and t is Hero:      # stoning costs a point of vitality
						t.attributes.vit = maxi(1, t.attributes.vit - 1)
						t.tally()
					_note(ev, "cure", caster, t, "%s is no longer %s." % [t.name, cond], 0, cond)
		"buff":
			var turns: int = Rules.roll(p.turns, rng) + power + mods.get("buff_turns", 0)
			for t: Actor in targets:
				if t.alive():
					t.add_condition(p.condition, turns, p.get("per_power", 1) * power + mods.get("buff", 0))
					if p.condition == "hasted":
						t.cure("slowed")
					_note(ev, "buff", caster, t, "%s is %s." % [t.name, p.condition.replace("_", " ")], turns, p.condition)
		"ward":
			for t: Actor in targets:
				if t.alive():
					t.add_condition("ward:" + p.against, 4 + 2 * power, 10 * power)
			_note(ev, "buff", caster, null, "A shield against %s magic surrounds the party." % p.against, 4 + 2 * power, "ward:" + p.against)
		"resurrect":
			for t: Actor in targets:
				if t.alive():
					continue
				if rng.randint(1, 100) <= (40 + 8 * power + 2 * t.attr("vit") if t is Hero else 0):
					t.revive(1 + power * 2)
					_note(ev, "resurrect", caster, t, "%s returns to life." % t.name)
				else:
					_note(ev, "resurrect_failed", caster, t, "%s does not answer the call." % t.name)
		"cloud", "summon", "purify":
			if fight:
				fight.spell_hook(caster, spell, power, targets, ev)
			else:
				_note(ev, "no_effect", caster, null, "%s needs a battle." % spell.name)
		_:
			_note(ev, "utility", caster, null, p.get("what", ""), power, spell.key)
			if spell.key == "remove_curse":
				for t: Actor in targets:
					for it: Dictionary in t.remove_curse() if t is Hero else []:
						_note(ev, "curse_lifted", caster, t, "The %s falls from %s and crumbles." % [it.name, t.name], 0, it.key)
	return ev


static func _harm(caster: Actor, spell: Dictionary, power: int, targets: Array, splash: Array, mods: Dictionary, more: float, rng: PyRandom, ev: Array) -> void:
	var p: Dictionary = spell.params
	var single: bool = spell.target == "one"
	var strength: float = mods.get("damage", 1) * (mods.get("single", 1) if single else 1) * more
	var pierce: float = mods.get("pierce", 1) if single or mods.has("damage") else 1
	for t: Actor in targets + splash:
		if not t.alive():
			continue
		if not _touches(spell, t):
			_note(ev, "no_effect", caster, t, "%s does nothing to %s." % [spell.name, t.name])
			continue
		var dmg := maxi(1, Rules.rounded(Rules.roll(p.dice, rng, power) * strength * (mods.get("splash", 1) if t in splash else 1)))
		var r := _resistance(t, caster, spell)
		if r >= 100:
			_note(ev, "resist", caster, t, "%s is unharmed." % t.name, 0, spell.key)
			continue
		if r < 0:
			dmg = dmg * (100 - r) / 100
		elif rng.randint(1, 100) <= resist_chance(t, caster, spell, power) * pierce:
			dmg = (dmg + 1) / 2
		dmg = Companion.share(t, dmg, "ward", ev)
		_note(ev, "spell_damage", caster, t, "%s takes %d %s damage." % [t.name, dmg, spell.realm], dmg, spell.key)
		apply_damage(t, dmg, caster, ev, rng)
		if spell.kind == "drain":
			var healed := caster.heal(dmg / 2)
			if healed:
				_note(ev, "heal", caster, caster, "%s drains %d hit points." % [caster.name, healed], healed)
		if p.get("condition") and t.alive() and rng.randint(1, 100) <= p.get("chance", 100) + mods.get("chance", 0):
			var cond: String = p.condition if p.condition != "random" else rng.choice(Rules.table("maladies"))
			if rng.randint(1, 100) > resist_chance(t, caster, spell, power, 15):
				inflict(t, cond, Rules.roll("1d4+1", rng), power, caster, ev)
		var left: Array = mods.get("leaves", [null, 0])      # what the caster's way with the family adds
		if left[0] and t.alive() and rng.randint(1, 100) <= left[1] and rng.randint(1, 100) > resist_chance(t, caster, spell, power, 15):
			inflict(t, left[0], Rules.roll("1d4+1", rng), power, caster, ev)


# --------------------------------------------------------------- items ----
static func play_chance(user: Actor) -> int:
	return 100 if user.legend("music") else clampi(40 + user.skill("music") + user.level * 2, 5, 97)


static func read_chance(user: Actor, spell: Dictionary) -> int:
	return 100 if Ranks.on or user.legend("scribe") else clampi(50 + user.skill("scribe") + user.level * 3 - spell.level * 5, 5, 97)


## The power of an item's spell. A Divine reader, player or invoker draws more from it.
static func item_power(user: Actor, it: Dictionary) -> int:
	var with: String = {"scroll": "scribe", "instrument": "music", "wand": "artifacts"}.get(it.kind, "")
	return maxi(it.power, mini(Rules.rule("max_power"), it.power + ITEM_POWER)) if user.legend(with) > 1 else it.power


## Takes a used thing out of the pack: consumables always, wands now and then.
static func wear_out(user: Hero, it: Dictionary, rng: PyRandom, ev: Array) -> void:
	if it.consumable:
		user.take(it.key)
	elif it.breaks and not user.legend("artifacts") and user.higher_dao() != "living_metal" and rng.randint(1, 100) <= it.breaks:
		user.take(it.key)
		_note(ev, "item_broke", user, null, "The %s crumbles to dust." % it.name, 0, it.key)


## The uses that are no spells: spell points, four in every realm for each power, and what simple remedies do.
static func item_effect(user: Hero, it: Dictionary, t: Actor, ev: Array) -> void:
	if it.effect == "paste":
		var healed := t.heal(it.power)
		return _note(ev, "heal", user, t, "%s recovers %d hit points." % [t.name, healed] if healed else "%s does nothing for %s." % [it.name, t.name], healed, it.key)
	if it.effect == "antidote":
		var left := t.strength("poisoned") - int(it.power)
		if not t.has("poisoned"):
			return _note(ev, "cure_failed", user, t, "%s does nothing for %s." % [it.name, t.name], 0, it.key)
		if left > 0:
			t.conditions.poisoned[1] = left
			return _note(ev, "cure_failed", user, t, "The poison in %s grows weaker." % t.name, 0, "poisoned")
		t.cure("poisoned")
		return _note(ev, "cure", user, t, "%s is no longer poisoned." % t.name, 0, "poisoned")
	var n: int = t.restore_spell_points((1 if Herbs.is_simple(it.key) else 4) * it.power) if t.alive() and t is Hero else 0
	_note(ev, "mana", user, t, "%s recovers %d spell points." % [t.name, n] if n else "%s does nothing for %s." % [it.name, t.name], n, it.key)


## A spell in camp or on the road. Hostile ones need a fight.
static func cast_in_camp(caster: Hero, spell: Dictionary, power: int, target: Hero, party: Party, rng: PyRandom = null) -> Array:
	if rng == null:
		rng = Lattice.rng(["cast", caster.name, spell.key, caster.spell_points(spell.realm), caster.hp])
	return cast(caster, spell, power, party.members if spell.target == "party" else [target] if spell.target == "ally" else [caster], rng)


## Drinks, reads, waves or plays a thing in camp. Returns why it cannot be done, or what happened.
static func use_in_camp(user: Hero, it: Dictionary, target: Hero, party: Party, rng: PyRandom = null) -> Array:
	var ev := []
	if rng == null:
		rng = Lattice.rng(["use", user.name, it.key, user.inventory.size(), user.hp, user.stamina])
	var spell := Rules.entry("spells", it.spell) if it.spell else {}
	if it.kind == "instrument" and rng.randint(1, 100) > play_chance(user):
		_note(ev, "fizzle", user, null, "%s plays a sour note." % user.name)
		return ev
	if user is Hero and not Talismans.handles(user, it):
		_note(ev, "lost", user, null, "%s cannot handle the %s." % [user.name, it.name])
		return ev
	if it.kind == "scroll" and spell and rng.randint(1, 100) > read_chance(user, spell):
		user.take(it.key)
		_note(ev, "fizzle", user, null, "%s misreads the %s." % [user.name, it.name])
		return ev
	_note(ev, "use", user, target, "%s uses %s." % [user.name, it.name], 0, it.key)
	wear_out(user, it, rng, ev)
	if not spell:
		item_effect(user, it, target, ev)
		return ev
	return ev + cast(user, spell, item_power(user, it), party.members if spell.target == "party" else [target] if spell.target == "ally" else [user], rng, true)
