class_name Purse
extends RefCounted
## The gold of a party. See ``worldgen/play/shops.py``.


static func total(party: Party) -> int:
	var sum := 0
	for m in party.members:
		sum += m.gold
	return sum


## Takes gold, first from ``payer``, then from the others in marching order. Returns who paid how much. The party has to have it.
static func pay(party: Party, amount: int, payer: Hero = null) -> Dictionary:
	var shares := {}
	for m: Hero in ([payer] if payer else []) + party.members.filter(func(h: Hero) -> bool: return h != payer):
		var part := mini(m.gold, amount)
		if part > 0:
			m.gold -= part
			amount -= part
			shares[m.name] = shares.get(m.name, 0) + part
	return shares


## " (Sil 10, Ol 5 chip in)" when others than the buyer paid.
static func shares_text(shares: Dictionary, buyer: String = "") -> String:
	var others := shares.keys().filter(func(n: String) -> bool: return n != buyer).map(func(n: String) -> String: return "%s %d" % [n, shares[n]])
	if others.is_empty():
		return ""
	return " (%s %s)" % [", ".join(others), "chip in" if others.size() > 1 else "chips in"] if buyer else " (paid by %s)" % ", ".join(others)


## Shares gold the party has received among the living.
static func give(party: Party, amount: int) -> void:
	var up := party.members.filter(func(m: Hero) -> bool: return m.alive())
	var purses := Party.handy(up) if up else []
	for i in range(purses.size()):
		purses[i].gold += amount / purses.size() + int(i < amount % purses.size())
