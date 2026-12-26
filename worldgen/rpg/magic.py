"""Casting spells: cost, the risk of a misspoken spell, resistance, effects.

``cast`` is used by combat and, through ``cast_outside_combat``, by the game
layer for healing in camp or utility spells. It never chooses targets; the
caller passes the actors the spell falls on.
"""
from __future__ import annotations

from dataclasses import dataclass, field

from . import rules as R
from .actor import Actor, Condition
from .legends import BOOK_POWER, ITEM_POWER, RESIST_LESS
from .rules import DEFAULT_RULES, Dice, Rules, clamp
from .spells import RANDOM_MALADIES, Spell


REBIRTH = (0, 10, 33, 66)          # percent of the hit points a Phoenix comes back with, by stage


@dataclass
class Event:
    """One thing that happened. ``kind`` is machine-readable, ``text`` is for a log."""
    kind: str
    actor: Actor | None = None
    target: Actor | None = None
    amount: int = 0
    text: str = ""
    detail: str = ""
    round: int = 0

    def to_dict(self) -> dict:
        return {"round": self.round, "kind": self.kind, "actor": self.actor.name if self.actor else None,
                "target": self.target.name if self.target else None, "amount": self.amount,
                "detail": self.detail, "text": self.text}

    def __str__(self) -> str:
        return self.text


def fizzle_chance(caster: Actor, spell: Spell, power: int) -> int:
    """Percent chance that the spell is misspoken. Alchemy is mixed, not spoken."""
    if not caster.is_character or caster.mixes(spell):
        return 0
    if caster.legend("oratory"):
        return 0
    v = spell.level * 6 + power * 4 - caster.skill("oratory") // 2 - caster.skill(spell.family) // 4 - caster.level * 2
    return clamp(v, 0, 60)


def resist_chance(target: Actor, caster: Actor, spell: Spell, power: int, base: int = 0) -> int:
    if spell.realm == "mental" and target.level < caster.level and caster.higher_dao == "still_water":
        return 0
    v = base + _resistance(target, caster, spell) + 2 * (target.level - caster.level) - 4 * power
    v -= RESIST_LESS * (_family_legend(caster, spell) > 0)
    return clamp(v, 0, 95)


def _family_legend(caster: Actor, spell: Spell) -> int:
    return caster.legend(spell.family)


def _resistance(target: Actor, caster: Actor, spell: Spell) -> int:
    r = target.resist(spell.realm)
    return r // 2 if r > 0 and spell.realm == "fire" and caster.higher_dao == "sun" else r


def kill(target: Actor, caster: Actor, ev: list, why: str, rng, rules: Rules = DEFAULT_RULES):
    """Death by magic. A boss or unique monster takes a grievous wound instead."""
    if target.deathless:
        return grievous_wound(target, max(1, round(target.max_hp * rules.wound_share)), caster, ev, rng, rules)
    if rebirth(target, caster, ev):
        return
    target.die()
    ev.append(Event("death", caster, target, text=f"{target.name} {why}."))


def rebirth(target: Actor, actor: Actor | None, ev: list) -> bool:
    """The gift of the Phoenix: once a fight what should have killed it leaves it with new strength."""
    stage = target.gift("rebirth")
    if not stage or target.has("reborn") or not target.alive:
        return False
    target.hp = max(1, target.max_hp * REBIRTH[stage] // 100)
    target.conditions["reborn"] = Condition(R.PERMANENT)
    ev.append(Event("cheat_death", actor, target, text=f"{target.name} rises from the flames!"))
    return True


def grievous_wound(target: Actor, amount: int, actor: Actor, ev: list, rng, rules: Rules = DEFAULT_RULES) -> None:
    """What a killing blow does to a foe too mighty to die of it: heavy damage and a harm that hampers it."""
    ev.append(Event("wound", actor, target, amount, f"{actor.name} wounds {target.name} grievously for {amount} more!"))
    apply_damage(target, amount, actor, ev, rng)
    harm = next((c for c in (actor.wound, R.WEAKENED) if c not in target.immune), None)
    if target.alive and harm:
        inflict(target, harm, rules.wound_turns + actor.skill("kirijutsu") // 25, 1 + actor.level // 5, actor, ev)


def apply_damage(target: Actor, amount: int, actor: Actor | None, ev: list, rng, what: str = "") -> int:
    """Damage with the death checks (a Valkyrie may cheat death once per fight)."""
    if amount <= 0 or not target.alive:
        return 0
    if amount >= target.hp and "cheat_death" in target.abilities and not target.has("cheated_death") \
            and rng.random() < 0.35:
        target.hp = 1
        target.conditions["cheated_death"] = Condition(R.PERMANENT)
        ev.append(Event("cheat_death", actor, target, text=f"{target.name} cheats death!"))
        return amount
    if amount >= target.hp and rebirth(target, actor, ev):
        return amount
    target.take_damage(amount)
    if not target.alive:
        ev.append(Event("death", actor, target, text=f"{target.name} {'is destroyed' if 'undead' in target.kinds or 'construct' in target.kinds else 'dies'}."))
    return amount


def inflict(target: Actor, cond: str, turns: int, strength: int, actor, ev: list) -> bool:
    if cond == R.STONED:
        turns = R.PERMANENT
    if cond == R.STONED and target.deathless or not target.add_condition(cond, turns, strength):       # no boss ends as a statue
        ev.append(Event("immune", actor, target, detail=cond, text=f"{target.name} is immune."))
        return False
    ev.append(Event("condition", actor, target, amount=turns, detail=cond, text=f"{target.name} is {_COND_TEXT.get(cond, cond)}."))
    return True


_COND_TEXT = {"armormelt": "left with softened armour", "antimagic": "wrapped in anti-magic", R.STONED: "turned to stone",
              R.ASLEEP: "asleep", R.CHARMED: "charmed"}


def cast(caster: Actor, spell: Spell, power: int, targets: list[Actor], rng, rules: Rules = DEFAULT_RULES,
         free: bool = False, encounter=None, check: bool = True, splash: tuple = ()) -> list[Event]:
    """Cast ``spell`` at ``power`` on ``targets``. ``free`` for items: no cost, no fizzle.
    ``splash``: further foes a damage spell reaches when the caster knows how to spread it.

    Returns the events. Spell points are spent even when the spell fizzles.
    """
    ev: list[Event] = []
    p = spell.params
    if not free:
        if power < 1 or power > caster.max_power(spell):
            raise ValueError(f"{caster.name} cannot cast {spell.name} at power {power}")
        caster.pay(spell, power)
        caster.spend_stamina(rules.cast_stamina)
        fail = fizzle_chance(caster, spell, power) if check else 0
        fail = max(fail, 12 * caster.strength("antimagic"))
        if rng.randint(1, 100) <= fail:
            if spell.hostile and rng.random() < 0.25:
                dmg = Dice(power, 4, 0).roll(rng)
                ev.append(Event("backfire", caster, caster, dmg, f"{caster.name}'s {spell.name} backfires for {dmg}!", spell.key))
                apply_damage(caster, dmg, caster, ev, rng)
            else:
                ev.append(Event("fizzle", caster, None, 0, f"{caster.name}'s {spell.name} fizzles.", spell.key))
            return ev
        # words spoken outside a fight, or against weaklings, teach nothing
        worthy = encounter is not None and encounter.is_worthy_fight(caster)
        if worthy:
            if caster.use_skill(spell.family, rng, rules, lessons=rules.lessons_spell):
                ev.append(Event("skill", caster, None, 1, f"{caster.name} improves in {spell.realm} magic.", spell.family))
        if worthy and caster.use_skill("oratory", rng, rules):
            ev.append(Event("skill", caster, None, 1, f"{caster.name} improves in Oratory.", "oratory"))
    ev.append(Event("cast", caster, None, power, f"{caster.name} casts {spell.name}" + (f" (power {power})" if power > 1 else "") + ".", spell.key))
    kind = spell.kind
    mods = caster.spell_mods(spell)
    worn = 1 + caster.worn_mod("spell_power") / 100 if caster.is_character and not free else 1.0      # runes of Power

    if kind in ("damage", "drain"):
        dice = Dice.parse(p["dice"])
        strength = mods.get("damage", 1) * (mods.get("single", 1) if spell.target == "one" else 1)
        strength *= worn * BOOK_POWER if not free and _family_legend(caster, spell) > 1 else 1
        pierce = mods.get("pierce", 1) if spell.target == "one" or "damage" in mods else 1
        for t in list(targets) + list(splash):
            if not t.alive:
                continue
            if p.get("kinds") and not (set(p["kinds"]) & t.kinds):
                ev.append(Event("no_effect", caster, t, text=f"{spell.name} does nothing to {t.name}."))
                continue
            dmg = max(1, round(dice.roll(rng, power) * strength * (mods.get("splash", 1) if t in splash else 1)))
            r = _resistance(t, caster, spell)
            if r >= 100:
                ev.append(Event("resist", caster, t, text=f"{t.name} is unharmed.", detail=spell.key))
                continue
            if r < 0:
                dmg = dmg * (100 - r) // 100
            elif rng.randint(1, 100) <= resist_chance(t, caster, spell, power) * pierce:
                dmg = (dmg + 1) // 2
            ev.append(Event("spell_damage", caster, t, dmg, f"{t.name} takes {dmg} {spell.realm} damage.", spell.key))
            apply_damage(t, dmg, caster, ev, rng)
            if kind == "drain":
                healed = caster.heal(dmg // 2)
                if healed:
                    ev.append(Event("heal", caster, caster, healed, f"{caster.name} drains {healed} hit points."))
            cond = p.get("condition")
            if cond and t.alive and rng.randint(1, 100) <= p.get("chance", 100) + mods.get("chance", 0):
                if cond == "random":
                    cond = rng.choice(RANDOM_MALADIES)
                if rng.randint(1, 100) > resist_chance(t, caster, spell, power, 15):
                    inflict(t, cond, Dice.parse("1d4+1").roll(rng), power, caster, ev)
            left, chance = mods.get("leaves", (None, 0))            # what the caster's way with the family adds
            if left and t.alive and rng.randint(1, 100) <= chance and rng.randint(1, 100) > resist_chance(t, caster, spell, power, 15):
                inflict(t, left, Dice.parse("1d4+1").roll(rng), power, caster, ev)

    elif kind == "condition":
        for t in targets:
            if not t.alive:
                continue
            cond = p["condition"]
            if cond == "random":
                cond = rng.choice(RANDOM_MALADIES)
            if rng.randint(1, 100) <= resist_chance(t, caster, spell, power, 15 - mods.get("condition", 0)):
                ev.append(Event("resist", caster, t, text=f"{t.name} resists.", detail=spell.key))
                continue
            inflict(t, cond, Dice.parse(p["turns"]).roll(rng) + power // 2 + mods.get("turns", 0), power, caster, ev)

    elif kind == "kill":
        for t in targets:
            if not t.alive:
                continue
            if p.get("kinds") and not (set(p["kinds"]) & t.kinds) or set(p.get("immune", ())) & t.kinds:
                ev.append(Event("no_effect", caster, t, text=f"{spell.name} does nothing to {t.name}."))
                continue
            base = 45 + p.get("penalty", 0) - p.get("bonus", 0) - mods.get("kill", 0)
            if rng.randint(1, 100) <= resist_chance(t, caster, spell, power, base):
                ev.append(Event("resist", caster, t, text=f"{t.name} resists.", detail=spell.key))
                if p.get("otherwise"):
                    inflict(t, p["otherwise"], 6, power + 1, caster, ev)
                continue
            kill(t, caster, ev, "is banished" if p.get("kinds") else "is slain by magic", rng, rules)

    elif kind == "heal":
        dice = Dice.parse(p["dice"])
        strength = worn * mods.get("heal", 1) * (BOOK_POWER if not free and _family_legend(caster, spell) > 1 else 1)
        for t in targets:
            n = t.heal(round(dice.roll(rng, power) * strength))
            if t.alive:
                ev.append(Event("heal", caster, t, n, f"{t.name} recovers {n} hit points.", spell.key))
                harm = next((c for c in t.conditions if c in R.AILMENTS), None) if caster.higher_dao == "dawn" else None
                if harm and t.cure(harm):
                    ev.append(Event("cure", caster, t, text=f"{t.name} is no longer {harm}.", detail=harm))

    elif kind == "stamina":
        dice = Dice.parse(p["dice"])
        for t in targets:
            if t.alive:
                n = t.restore_stamina(dice.roll(rng, power))
                if t.has(R.ASLEEP) and t.stamina > t.max_stamina // 4:
                    t.cure(R.ASLEEP)
                ev.append(Event("stamina", caster, t, n, f"{t.name} recovers {n} stamina.", spell.key))

    elif kind == "cure":
        for t in targets:
            if not t.alive:
                continue
            for cond in p["conditions"]:
                c = t.conditions.get(cond)
                if not c:
                    continue
                # stubborn afflictions need power: strength above the cure's power may hold
                if c.strength > power and rng.random() < 0.2 * (c.strength - power):
                    ev.append(Event("cure_failed", caster, t, text=f"{t.name} is still {cond}.", detail=cond))
                    continue
                t.cure(cond)
                if cond == R.STONED and t.is_character:        # manual: stoning costs a point of vitality
                    t.attributes["vit"] = max(1, t.attributes["vit"] - 1)
                ev.append(Event("cure", caster, t, text=f"{t.name} is no longer {cond}.", detail=cond))

    elif kind == "buff":
        turns = Dice.parse(p["turns"]).roll(rng) + power + mods.get("buff_turns", 0)
        for t in targets:
            if t.alive:
                t.add_condition(p["condition"], turns, p.get("per_power", 1) * power + mods.get("buff", 0))
                if p["condition"] == R.HASTED:
                    t.cure(R.SLOWED)
                ev.append(Event("buff", caster, t, turns, f"{t.name} is {p['condition'].replace('_', ' ')}.", p["condition"]))

    elif kind == "ward":
        turns = 4 + 2 * power
        for t in targets:
            if t.alive:
                t.add_condition("ward:" + p["against"], turns, 10 * power)
        ev.append(Event("buff", caster, None, turns, f"A shield against {p['against']} magic surrounds the party.", "ward:" + p["against"]))

    elif kind == "resurrect":
        for t in targets:
            if t.alive:
                continue
            chance = 40 + 8 * power + 2 * t.attr("vit") if t.is_character else 0
            if rng.randint(1, 100) <= chance:
                t.revive(1 + power * 2) if hasattr(t, "revive") else None
                ev.append(Event("resurrect", caster, t, text=f"{t.name} returns to life."))
            else:
                ev.append(Event("resurrect_failed", caster, t, text=f"{t.name} does not answer the call."))

    elif kind in ("cloud", "summon", "purify"):
        if encounter is None:
            ev.append(Event("no_effect", caster, None, text=f"{spell.name} needs a battle."))
        else:
            encounter._spell_hook(caster, spell, power, targets, ev)

    else:   # utility
        ev.append(Event("utility", caster, None, power, p.get("what", ""), spell.key))
        if spell.key == "remove_curse":
            ev += lift_curses(caster, targets)
    return ev


def cast_outside_combat(caster, spell: Spell, power: int = 1, target: Actor | None = None, party=None, rng=None,
                        rules: Rules = DEFAULT_RULES) -> list[Event]:
    """Cast in camp or while exploring. Hostile spells need a battle.

    ``target`` for single-target spells, ``party`` (a ``Party`` or a list) for party spells.
    Utility spells return an event of kind ``utility`` for the game layer to act on.
    """
    from ..core import py_rng
    rng = rng or py_rng("cast", caster.name, spell.key, caster.spell_points(spell.realm), caster.hp)
    if spell.hostile:
        raise ValueError(f"{spell.name} can only be cast in battle")
    members = list(party.members if hasattr(party, "members") else party or [caster])
    if spell.target == "party":
        targets = members
    elif spell.target == "ally":
        targets = [target or caster]
    else:
        targets = [caster]
    return cast(caster, spell, power, targets, rng, rules, check=False)


def use_item_outside_combat(user, item, target: Actor | None = None, party=None, rng=None,
                            rules: Rules = DEFAULT_RULES) -> list[Event]:
    """Drink a potion, read a scroll, wave a wand or play an instrument in camp. Costs no spell points.

    ``item``: an ``Item`` from the user's inventory, or its key. Consumables are used up.
    A scroll can be misread (Scribe) and an instrument misplayed (Music), as in a fight.
    Items that only work in battle (bombs, attack scrolls) raise ValueError and are kept.
    """
    from ..core import py_rng
    from .spells import spell as get_spell
    inv = user.inventory
    it = next((i for i in inv if i.key == item), None) if isinstance(item, str) else item
    if it is None or it not in inv:
        raise ValueError(f"{user.name} does not carry that item")
    if not it.usable:
        raise ValueError(f"{it.name} cannot be used")
    sp = get_spell(it.spell) if it.spell else None
    if sp is not None and sp.hostile:
        raise ValueError(f"{it.name} can only be used in battle")
    if not user.can_act:
        raise ValueError(f"{user.name} is in no state to use anything")
    rng = rng or py_rng("use", user.name, it.key, len(inv), user.hp, user.stamina)
    ev: list[Event] = []
    if it.kind == "instrument":
        if "songs" not in user.abilities:
            raise ValueError(f"{user.name} cannot play the {it.name}")
        ok = rng.randint(1, 100) <= play_chance(user)
        if not ok:
            return [Event("fizzle", user, None, text=f"{user.name} plays a sour note.", detail=it.key)]
    elif it.kind == "scroll" and sp is not None:
        if rng.randint(1, 100) > read_chance(user, sp):
            inv.remove(it)
            return [Event("fizzle", user, None, text=f"{user.name} misreads the {it.name}.", detail=it.key)]
    ev.append(Event("use", user, target, text=f"{user.name} uses {it.name}.", detail=it.key))
    if it.kind == "treasure":                       # refused by most: then it stays whole
        ev += item_effect(user, it, [target or user])
        wear_out(user, it, rng, ev)
        return ev
    wear_out(user, it, rng, ev)
    if sp is None:
        return ev + item_effect(user, it, [target or user])
    members = list(party.members if hasattr(party, "members") else party or [user])
    targets = members if sp.target == "party" else [target or user] if sp.target == "ally" else [user]
    return ev + cast(user, sp, item_power(user, it, rules), targets, rng, rules, free=True)


use_item = use_item_outside_combat


def play_chance(user) -> int:
    return 100 if user.legend("music") else clamp(40 + user.skill("music") + user.level * 2, 5, 97)


def read_chance(user, spell: Spell) -> int:
    return 100 if user.legend("scribe") else clamp(50 + user.skill("scribe") + user.level * 3 - spell.level * 5, 5, 97)


def item_power(user, it, rules: Rules = DEFAULT_RULES) -> int:
    """The power level of an item's spell; a Divine reader, player or invoker draws more from it."""
    skill = {"scroll": "scribe", "instrument": "music", "wand": "artifacts"}.get(it.kind, "")
    return max(it.power, min(rules.max_power, it.power + ITEM_POWER)) if user.legend(skill) > 1 else it.power


def wear_out(user, it, rng, ev: list) -> None:
    """Take a used item out of the pack: consumables always, wands with their ``breaks`` chance."""
    if it.consumable:
        user.inventory.remove(it)
    elif it.breaks and not user.legend("artifacts") and user.higher_dao != "living_metal" and rng.randint(1, 100) <= it.breaks:
        user.inventory.remove(it)
        ev.append(Event("item_broke", user, None, text=f"The {it.name} crumbles to dust.", detail=it.key))


def item_effect(user, it, targets: list[Actor]) -> list[Event]:
    """Use effects that are not spells. ``mana``: 4 spell points per power level in every realm."""
    ev: list[Event] = []
    if it.effect == "mana":
        for t in targets:
            n = t.restore_spell_points(4 * it.power) if t.alive and hasattr(t, "restore_spell_points") else 0
            ev.append(Event("mana", user, t, n, f"{t.name} recovers {n} spell points." if n
                            else f"{it.name} does nothing for {t.name}.", it.key))
    elif it.effect.startswith("blood:"):
        for t in targets:
            ev.append(Event("blood", user, t, text=f"{t.name} takes in the blood: {t.take_in_blood(it.effect[6:])}.", detail=it.key))
    else:
        raise ValueError(f"unknown item effect {it.effect!r}")
    return ev


def lift_curses(caster, targets: list[Actor]) -> list[Event]:
    """Remove Curse: cursed things the targets wear crumble and are gone."""
    ev: list[Event] = []
    for t in targets:
        for it in (t.remove_curse() if hasattr(t, "remove_curse") else []):
            ev.append(Event("curse_lifted", caster, t, text=f"The {it.name} falls from {t.name} and crumbles.",
                            detail=it.key))
    return ev
