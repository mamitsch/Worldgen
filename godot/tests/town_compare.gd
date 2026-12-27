extends "res://tests/fight_compare.gd"
## Lets the parties of ``town_reference.py`` trade, sleep and learn again: godot --headless --path godot -s tests/town_compare.gd -- REFERENCE.json


func shelf(s: Shop) -> Array:
	return [s.name, s.keeper, s.tier, s.gold, s.stock, s.second_hand]


func said(r: Dictionary) -> Array:
	return [r.ok, r.text]


func visit(world: World, i: int, r: Dictionary) -> void:
	var party := Party.new()
	for k in range(r.who.size()):
		var who: Array = r.who[k]
		var h := Hero.create(who[0], who[1], who[2], {"sex": who[3], "seed": world.seed_value})
		h.rise_to(int(r.level))
		h.gold = int(r.gold)
		for t: Array in r.packs[k]:
			h.give(Rules.item(t[0]), int(t[1]))
		h.hp = maxi(1, h.max_hp / 3)
		party.add(h)
	var towns := Towns.new(world)
	var now := int(r.minutes)
	var t := towns.at(world.sites[int(r.site)], party, now)
	var what := "place %d" % i
	check(what, [t.tier, t.inn, t.inn_keeper, t.priest, t.masters, towns.rooms(t).map(func(room: Dictionary) -> int: return towns.room_price(t, room, party))], r.town)
	for n in range(r.did.size()):
		var d: Dictionary = r.did[n]
		what = "place %d, deed %d, %s" % [i, n, d.what]
		t = towns.at(world.sites[int(r.site)], party, now)
		var s := t.shop(d.shop)
		if s == null:
			check(what + " shop", t.shops.map(func(q: Shop) -> String: return q.id), d.shop)
			return
		var h: Hero = party.members[int(d.hero)]
		var fine := check(what + " shelf", s.listing(h, party).map(func(q: Dictionary) -> Array: return [q.item.key, q.price, q.stock, q.used, q.usable, q.affordable, q.needs_pool]), d.rows)
		fine = check(what + " pays", s.buying(h).map(func(q: Dictionary) -> Array: return [q.item.key, q.held, q.offer]), d.pays) and fine
		match d.what:
			"buy": fine = check(what, said(s.buy(party, h, d.key, d.used)), d.said) and fine
			"sell": fine = check(what, said(s.sell(h, d.key, int(d.n))), d.said) and fine
			"wait": now += int(d.n)
			"trophies": fine = check(what, said(s.sell_trophies(party)), d.said) and fine
			"stay":
				var took := towns.take_room(t, Rules.entry("rooms", d.room), party)
				var log_ := [took.text]
				if took.ok:
					var hours := Towns.night(now, d.late)
					if hours[0]:
						log_.append("The party spends %d hour%s by the fire before it goes to bed." % [hours[0], "" if hours[0] == 1 else "s"])
					now += 60 * int(hours[0])
					var c := Camp.new(party, now, 0.0, Rules.entry("rooms", d.room).quality, true)
					for _k in range(hours[1]):
						now += 60
						c.hour(now)
					c.wake(now)
					log_ += c.log + took.cured
				fine = check(what, [took.ok, log_], d.said) and fine
			"raise":
				h.die()
				fine = check(what, said(towns.raise_dead(t, h, party, now)), d.said) and fine
			"teach":
				fine = check(what + " lessons", t.masters.map(func(k: String) -> Array: return [k, towns.lesson_price(t), Towns.lesson_obstacle(h, k)]), d.lessons) and fine
				fine = check(what, said(towns.teach(t, h, d.key, party)), d.said) and fine
		towns.at(world.sites[int(r.site)], party, now)
		fine = check(what + " time", now, d.minutes) and fine
		fine = check(what + " after", shelf(s), d.shelf) and fine
		fine = check(what + " party", party.members.map(func(m: Hero) -> Dictionary: return state(m).merged({"alive": m.alive()})), d.after) and fine
		if not fine:
			return


func _init() -> void:
	Ranks.on = false
	quit(1)
	var ref: Dictionary = JSON.parse_string(FileAccess.get_file_as_string(OS.get_cmdline_user_args()[0]))
	Tables.warm()
	var world := World.new(int(ref.seed), int(ref.side))
	for stage: Array in World.STAGES:
		world.do_stage(stage)
	for i in range(ref.rows.size()):
		visit(world, i, ref.rows[i])
	print("seed ", ref.seed, ": ", ref.rows.size(), " places, ", "all the same" if bad == 0 else "%d WRONG" % bad)
	quit(1 if bad else 0)
