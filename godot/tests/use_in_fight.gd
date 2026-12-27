extends SceneTree
## Things are used in a fight by the orders of the screen: godot --headless --path godot -s tests/use_in_fight.gd


func _init() -> void:
	var bad := 0
	for row: Array in [["heal_potion", "ally"], ["fire_bomb", "group"], ["mana_potion", "ally"], ["scroll_bless", "none"]]:
		var party := Party.new()
		for k in range(2):
			var h := Hero.create("H%d" % k, "human", "mage", {"seed": k + 1})
			h.give(Rules.item(row[0]))
			h.hp = 3
			party.add(h)
		var b := Battle.new(party, [Battle.Shape.new({"key": "giant_rat", "level": 1, "aspect": ""}), Battle.Shape.new({"key": "troglodyte", "level": 1, "aspect": ""})], 5)
		var said: Variant = b.choose("use", row[0])
		var asked: String = b.pending.ask if b.pending else "none"
		if asked == "ally":
			b.ally(1)
		elif asked == "group":
			b.target(b.pending.groups[0])
		var ok: bool = said is Array and asked == row[1] and b.orders.size() == 1
		var told: Variant = b.choose("parry") if ok else null       # the round plays
		ok = ok and told is Array and "\n".join(told).contains(Rules.item(row[0]).name) and party.members[0].count(row[0]) == 0
		bad += int(not ok)
		print("ok    " if ok else "WRONG ", row[0], ": asks for ", asked, ", ", told)
	print("all well" if bad == 0 else "%d WRONG" % bad)
	quit(int(bad > 0))
