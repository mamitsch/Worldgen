class_name RenownView
extends RefCounted
## The pages of reputation in the Godot game, on a scroll: who speaks, what is thought of them and why, and the sects with their land. See ``Renown``.

signal changed                          # somebody else speaks now
signal lands(sect: String)              # the player wants to see the land of a sect, or "" for that of all

var scroll: ScrollView
var rep: Renown
var here: Records.Site = null           # the place the party stands in
var way := func(_s: Records.Site) -> String: return ""


func _init(on: ScrollView) -> void:
	scroll = on


static func word(v: float) -> String:
	return "%+d, %s" % [roundi(v), Towns.standing_word(roundi(v))] if roundi(v) else "neutral"


## Somebody else steps forward. Every name has the standing of its hero where the party is.
func choose(then: Callable) -> void:
	var parts := ["Everybody has a name of their own. Prices, closed doors and what a sect thinks go by the one who speaks. Diplomacy of the speaker makes prices better, good deeds count more and bad ones less."]
	var now := rep.speaker()
	for h: Hero in rep.heroes():
		rep.speaks = h
		var there := "%s in %s." % [Words.upper(word(rep.guards.standing(here))), here.name] if here and here.race else ""
		parts.append(InkTheme.choice(h.name, "%s Diplomacy %d.%s" % [there, h.skill("diplomacy"), _member(h)], "speaks" if h == now else "choose", func() -> void:
			rep.speaks = h
			scroll.close()
			changed.emit()
			then.call()))
	rep.speaks = now
	scroll.tell("Who speaks for the party?", parts, 600)


func _member(h: Hero) -> String:
	var all := []
	for held: Array in h.renown.get("joined", {}).values():
		all.append("%s of the %s" % [Reputation.rank_name(held[0], rep.rank(held[0], h)), Reputation.about(held[0]).name])
	return " %s." % Words.upper(Words.listing(all)) if all else ""


## What there is to know about the name of the speaker: only the groups it has a name with.
func overview() -> void:
	var h := rep.speaker()
	var parts: Array = [InkTheme.choice("%s speaks" % h.name, "Everybody has a name of their own, and the one who speaks counts.%s" % _member(h), "change ...", choose.bind(overview))]
	if here and here.race:
		parts.append(InkTheme.label("Here", 19))
		parts.append(_site(here))
	var deeds := InkTheme.label("Peoples", 19)
	parts.append(deeds)
	var peoples := rep.known_peoples().filter(func(p: String) -> bool: return absf(rep.heard(h, p)) >= 0.5 or absf(rep.echoed(h, p)) >= 0.5)
	for p: String in peoples:
		parts.append(_line(Words.upper(Reputation.name_of(p)), "", rep.people(p), "people", p))
	if peoples.is_empty():
		parts.append("No people has heard of %s yet." % h.name)
	var known := Reputation.all_factions().filter(func(f: Dictionary) -> bool: return rep.rank(f.key, h) > 0 or absf(rep._own(h, f.key)) >= 0.5)
	if known:
		parts.append(InkTheme.label("Sects and organizations", 19))
	for f: Dictionary in Records.ordered(known, func(f: Dictionary) -> Array: return [-rep.rank(f.key, h), -rep.faction(f.key), f.name]):
		parts.append(_line(f.name, rep.title(f.key), rep.faction(f.key), "faction", f.key))
	var places := rep.places(h).filter(func(s: Records.Site) -> bool: return s != here)
	if places:
		parts.append(InkTheme.label("Places", 19))
	for s: Records.Site in Records.ordered(places, func(s: Records.Site) -> Array: return [-rep.guards.standing(s), s.name]):
		parts.append(_site(s))
	for s: Records.Site in rep.places(h, "quarter:"):
		parts.append(_line("Half people of " + s.name, "", rep.quarter(s), "quarter", s))
	parts.append(InkTheme.label("More", 19))
	parts.append(InkTheme.choice("All sects and organizations", "Where they live, whom they take, and what they teach.", "open", all_sects))
	parts.append(InkTheme.choice("How deeds are forgotten", "Small ones soon, great ones late, some never.", "open", forgetting))
	scroll.tell("The name of %s" % h.name, parts, 660)


func _site(s: Records.Site) -> Button:
	return _line(s.name, "", rep.guards.standing(s), "site", s)


func _line(called: String, about: String, v: float, kind: String, what: Variant) -> Button:
	return InkTheme.choice(called, about, word(v), tell_sum.bind(called, v, kind, what))


## The sum behind a standing.
func tell_sum(called: String, v: float, kind: String, what: Variant) -> void:
	var h := rep.speaker()
	var parts := ["%s stands at %s." % [h.name, word(v)]]
	for p: Array in rep.parts(kind, what):
		parts.append(InkTheme.line(p[0], "", "%+d" % roundi(p[1]), 420))
	var group := "%s:%s" % [kind, str(what.id) if what is Records.Site else what]
	var kept := rep.memory(h, group)
	if kept[1] > 0:
		parts.append("If nothing more happens, %s forgotten in %s." % ["the deeds of %s here are" % h.name if kept[0] == 0 else "all but the %+d that stay for good is" % roundi(kept[0]), Words.count(kept[1], "day")])
	elif kept[0]:
		parts.append("What %s has done here is never forgotten." % h.name)
	if kind == "site":
		var pct := roundi((Towns.factors(roundi(v))[0] - 1) * 100)
		parts.append("Nobody there serves the party while %s speaks." % h.name if v <= Towns.CLOSED else "Prices are %d %% %s." % [absi(pct), "higher" if pct > 0 else "lower"] if pct else "Prices are ordinary.")
	scroll.tell(called, parts, 560, [["Back", overview]])


func forgetting() -> void:
	var parts := ["Every deed fades evenly until nobody speaks of it any more, good ones as well as bad ones. How long that takes depends on its size.",
		"Prices, doors and what a sect thinks follow. A rank in a sect stays all the same, unless the sect thinks ill of its member."]
	var least := 0
	for row: Array in Renown.MEMORY:
		parts.append(["%d to %d points" % [maxi(1, least), row[0] - 1], "%d days, for example %s." % [row[1], {20: "a wounded guard", 60: "a letter, work for a sect, a guard who died", 120: "a hunt, a lost relic, a place that was overrun", 360: "a cleared dungeon, a stronghold defended"}[row[1]]]])
		least = row[0]
	parts.append(["%d points and more" % least, "%d days, for example leaving a sect or a broken promise to a stronghold." % Renown.LONG])
	parts.append(["Never", "Bringing home people who were lost in a dungeon, and taking back a fallen stronghold."])
	scroll.tell("How deeds are forgotten", parts, 600, [["Back", overview]])


# ------------------------------------------------------------- sects ----
func all_sects() -> void:
	var parts := []
	for kind: String in ["sect", "organization"]:
		parts.append(InkTheme.label("Sects" if kind == "sect" else "Organizations", 19))
		for f: Dictionary in Reputation.all_factions().filter(func(f: Dictionary) -> bool: return f.kind == kind):
			parts.append(InkTheme.choice(f.name, f.text, word(rep.faction(f.key)), tell_sect.bind(f.key)))
	parts.append(InkTheme.choice("The lands of the sects", "On the map of the world.", "show", _show_lands.bind("")))
	scroll.tell("Sects and organizations", parts, 660, [["Back", overview]])


func _show_lands(key: String) -> void:
	scroll.close()
	lands.emit(key)


func tell_sect(key: String) -> void:
	var f := Reputation.about(key)
	var h := rep.speaker()
	var parts := [f.text]
	var home: Records.Site = rep.sects.homes.get(key)
	if home:
		var all := rep.sects.territory(key)
		parts.append(["Home", "%s, %s." % [home.name, way.call(home) if way.call(home) else "right here"]])
		parts.append(["Its land", Words.listing(all.map(func(s: Records.Site) -> String: return s.name)) + "." if all else "Nothing beside its home."])
		parts.append(["Visitors", "Only members, and guests of %s or higher." % Words.a(Reputation.rank_name(key, Sects.GUESTS)) if key in Sects.SECLUDED else "Everybody may use its inn and shops."])
		parts.append(["Teaches", Words.listing(Sects.TEACHES[key].map(func(k: String) -> String: return Rules.entry("skills", k).name)) + ", to members, in its home."])
	else:
		var halls := rep.halls_of(key)
		parts.append(["Halls", Words.listing(halls.map(func(s: Records.Site) -> String: return s.name)) + "." if halls else "None in this world."])
	parts.append(["Takes", "Members from level %d on, at a standing of %d." % [Sects.TAKES.get(key, 1), Reputation.JOIN]])
	var ranks := []
	for k in range(Reputation.RANKS.size()):
		ranks.append("%s%s" % [Reputation.rank_name(key, k + 1), " (standing %d, level %d)" % Reputation.RANKS[k] if k else ""])
	parts.append(["Ranks", ", ".join(ranks) + "."])
	parts.append(["Members", Words.upper(rep.benefit(key, 1)) + " while they speak, more with every rank, and a weekly wage."])
	if f.rival:
		parts.append(["Rival", "The %s. Half of what is earned with one is held against you by the other." % Reputation.about(f.rival).name])
	parts.append(InkTheme.choice("%s stands at %s" % [h.name, word(rep.faction(key))], rep.title(key), "why?", tell_sum.bind(f.name, rep.faction(key), "faction", key)))
	if home:
		parts.append(InkTheme.choice("Its land on the map", "", "show", _show_lands.bind(key)))
	scroll.tell(f.name, parts, 640, [["Back", all_sects]])
