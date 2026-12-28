class_name Shop
extends RefCounted
## A shop: its shelf, its purse and its prices. See ``worldgen/play/shops.py``.
##
## The shelf follows from the seed, the shop and the week. A trade returns {"ok", "text"}; the text is fit for the log.

const MAX_LEVEL := {1: 4, 2: 10, 3: 20}                    # by the size of the place: 1 village, 2 town, 3 city
const MARKUP := {1: 1.25, 2: 1.1, 3: 1.0}
const PURSE := {1: 300, 2: 800, 3: 1500}                   # gold it has to buy with; no single piece fetches more
const PURSE_PER_DAY := {1: 150, 2: 400, 3: 500}
const PRESENCE := {1: 0.6, 2: 0.75, 3: 0.9}                # chance that a thing that is no staple is there this week
const RARE := 0.3                                          # ... times this for an enchanted one
const BASICS_LEVEL := 2                                    # a general store carries everything up to this level ...
const TRAVEL_LEVEL := 4                                    # ... and potions and ammunition up to this one
const PRICE_CURVE := 200.0                                 # supplies: the price rises faster once level squared nears this
const RANGED := ["bow", "sling", "throwing", "firearms"]

var id: String
var kind: String                                            # general, weapons, armor, alchemist, fletcher, magic
var name: String
var tier: int
var seed_value: int
var keeper: String
var race: String
var site: int
var quarter := ""                                           # name of the quarter whose market this is
var stock := {}                                             # key -> bundles on the shelf
var second_hand := {}                                       # key -> pieces bought from adventurers
var gold: int
var terms := [1.0, 1.0]                                     # factors on its prices and on what it pays, see ``Towns.terms``
var day := 0


func _init(id_: String, kind_: String, name_: String, tier_: int, seed_: int, today: int) -> void:
	id = id_
	kind = kind_
	name = name_
	tier = tier_
	seed_value = seed_
	gold = PURSE[tier]
	_restock(today, true)


func about() -> Dictionary:
	return Rules.entry("shop_kinds", kind)


static func is_magical(it: Dictionary) -> bool:
	return it.bonus != 0 or not it.mods.is_empty() or it.cursed


## Which kind of shop deals in a thing.
static func kind_of(it: Dictionary) -> String:
	if it.kind in ["trophy", "material"]:
		return it.trade if it.trade else "general"
	if is_magical(it) or it.kind in ["scroll", "wand", "accessory", "instrument"] or it.key == "magic_lantern":
		return "magic"
	if it.kind == "ammo" or (it.kind == "weapon" and it.skill in RANGED):
		return "fletcher"
	return {"weapon": "weapons", "armor": "armor", "shield": "armor", "potion": "alchemist", "bomb": "alchemist"}.get(it.kind, "general")


## Staples are always there and are refilled every day.
static func is_staple(it: Dictionary) -> bool:
	if Realms.is_pill(it):
		return it.key == Realms.key(Realms.BODY, 1)
	return it.kind in ["potion", "ammo", "bag", "light"] or it.stackable or it.level <= BASICS_LEVEL


static func _wanted(it: Dictionary) -> bool:
	return not it.cursed and it.value > 0


func carries(it: Dictionary) -> bool:
	if not _wanted(it) or it.kind in ["trophy", "treasure"] or it.level > MAX_LEVEL[tier] or not SmallGame.sold(it.key) or not FishGrowth.sold(it.key):
		return false
	if kind_of(it) == kind:
		return true
	return kind == "general" and not is_magical(it) and it.level <= (TRAVEL_LEVEL if it.kind in ["potion", "ammo"] else BASICS_LEVEL)


func _shelf(week: int) -> Dictionary:
	var rng := Lattice.rng(["shop", seed_value, id, week])
	var out := {}
	for it: Dictionary in Realms.pills() if Ranks.on and kind == "alchemist" else []:      # for the body often, for a root or a blood only now and then
		var grade := Realms.grade_of(it)
		if grade <= Realms.SOLD[tier]:
			if is_staple(it):
				out[it.key] = 3
			elif Lattice.rng(["pills", seed_value, id, week, it.key]).random() < PRESENCE[tier] * (0.8 if Realms.of(it) == Realms.BODY else 0.4) / grade:
				out[it.key] = 1
	for it: Dictionary in Rules.items():
		if not carries(it):
			continue
		if is_staple(it):
			out[it.key] = rng.randint(4, 9) + (4 if it.kind in ["ammo", "supply"] else 0)
		elif is_magical(it):
			if rng.random() < PRESENCE[tier] * RARE:
				out[it.key] = 1
		elif rng.random() < PRESENCE[tier]:
			out[it.key] = rng.randint(1, 2)
	return out


func _restock(today: int, first: bool = false) -> void:
	var shelf := _shelf((today - 1) / 7)
	if first or (today - 1) / 7 != (day - 1) / 7:           # a new week: the caravan came through
		stock = shelf
	else:
		for key: String in shelf:
			if is_staple(Rules.item(key)):
				stock[key] = maxi(stock.get(key, 0), shelf[key])
	if gold < PURSE[tier]:
		gold = mini(PURSE[tier], gold + PURSE_PER_DAY[tier] * maxi(0, today - day))
	day = today


## Has to be called before anybody looks at the shelf.
func open(today: int) -> void:
	if today > day:
		_restock(today)


# ------------------------------------------------------------ prices ----
## From the Personality of who trades: 0.92 (charming) to 1.08.
static func haggle(h: Hero) -> float:
	return 1.0 - clampf((h.attr("per") - 10) * 0.01, -0.08, 0.08)


## What a portion of supplies is worth to a party: seasoned ones eat better and need more salve.
static func supply_value(party: Party) -> int:
	var sum := 0
	for m in party.members:
		sum += m.level
	var level := maxi(1, Rules.rounded(sum / float(maxi(1, party.members.size()))))
	return Rules.rounded(Rules.item("supplies").value * level * (1 + level * level / PRICE_CURVE))


static func bundle(it: Dictionary) -> int:
	return maxi(1, it.bundle)


## Gold for one bundle, or for one piece if it is second hand.
func price(it: Dictionary, buyer: Hero, used: bool, party: Party) -> int:
	var value: float = supply_value(party) if it.kind == "supply" else it.value
	return maxi(1, ceili(value * (1 if used else bundle(it)) * MARKUP[tier] * haggle(buyer) * terms[0] - 1e-9))


## Gold it pays for some pieces; 0 if it does not want them. What the party made itself fetches only the price of the materials, and goes first.
func offer(it: Dictionary, seller: Hero, pieces: int = 1, party: Party = null) -> int:
	var k := about()
	if not _wanted(it) or (k.buys and kind_of(it) not in k.buys):
		return 0
	var rate: float = k.buy_rate * (2.0 - haggle(seller)) * terms[1]
	var each := minf(it.value * rate, PURSE[tier])
	var own := party.made_worth(it.key).slice(0, pieces) if party else []
	if own.is_empty():
		return int(each * pieces)
	var sum := 0.0
	for w: float in own:
		sum += minf(w * rate, each)
	return maxi(1, int(sum + each * (pieces - own.size())))


## The shelf for a buyer: supplies and light first, then bags, then cheapest first within each kind.
func listing(buyer: Hero, party: Party) -> Array:
	var have := Purse.total(party)
	var rows := []
	for used: bool in [false, true]:
		var shelf := second_hand if used else stock
		for key: String in shelf:
			if shelf[key] <= 0:
				continue
			var it := Rules.item(key)
			var cost := price(it, buyer, used, party)
			rows.append({"item": it, "price": cost, "pieces": 1 if used else bundle(it), "stock": shelf[key], "used": used, "usable": buyer.can_use(it),
				"affordable": have >= cost, "needs_pool": have >= cost and cost > buyer.gold})
	return Records.ordered(rows, func(r: Dictionary) -> Array:
		return [int(r.item.kind not in ["supply", "light"]), int(r.item.kind != "bag"), r.item.kind, r.price, r.item.name, int(r.used)])


## What it would pay for each thing a hero carries and does not wear.
func buying(seller: Hero, party: Party = null) -> Array:
	var rows := []
	for t: Array in Bags.carried(seller).values():
		var each := offer(t[0], seller, 1, party)
		if each > 0:
			rows.append({"item": t[0], "held": t[1], "offer": each, "made": party != null and not party.made_worth(t[0].key).is_empty()})
	return Records.ordered(rows, func(r: Dictionary) -> Array: return [r.item.kind, r.item.name])


# ------------------------------------------------------------- trade ----
static func _no(text: String) -> Dictionary:
	return {"ok": false, "text": text}


static func pieces_text(it: Dictionary, n: int) -> String:
	return it.name if n == 1 else "%d x %s" % [n, it.name]


## A hero buys a bundle; the others chip in. Supplies and torches are spread over all packs.
func buy(party: Party, buyer: Hero, key: String, used: bool) -> Dictionary:
	var it := Rules.item(key)
	var shelf := second_hand if used else stock
	if shelf.get(key, 0) < 1:
		return _no("%s has no %s." % [name, it.name])
	var cost := price(it, buyer, used, party)
	if cost > Purse.total(party):
		return _no("%s costs %d gold; the party has %d." % [it.name, cost, Purse.total(party)])
	var pieces := 1 if used else bundle(it)
	var spread: bool = it.kind == "supply" or it.key == "torch"
	if spread:
		var room := 0
		for m in party.members:
			room += Bags.room_for(m, it) if m.alive() else 0
		if room < pieces:
			return _no("The packs are full: no room for %s." % pieces_text(it, pieces))
	elif Bags.room_for(buyer, it) < pieces:
		return _no("%s already uses %d bags. Sell one first." % [buyer.name, Bags.WORN] if it.kind == "bag" else "%s has no room for %s." % [buyer.name, pieces_text(it, pieces)])
	var shares := Purse.pay(party, cost, buyer)
	if spread:
		Camp.stow(party, it, pieces)
	else:
		buyer.give(it, pieces)
	shelf[key] -= 1
	if not shelf[key]:
		shelf.erase(key)
	if it.kind != "bag":                                    # that gold goes to the maker of the bag, not into the till
		gold += cost
	var now := ""
	if it.kind == "supply":
		now = " The party has %s." % Camp.supplies_text(party)
	elif spread:
		var n := 0
		for m in party.members:
			n += m.count("torch")
		now = " The party has %d torch%s." % [n, "" if n == 1 else "es"]
	return {"ok": true, "text": "%s buys %s for %d gold%s.%s" % [buyer.name, pieces_text(it, pieces), cost, Purse.shares_text(shares, buyer.name), now]}


## A hero sells some pieces of a thing carried.
func sell(seller: Hero, key: String, n: int = 1, party: Party = null) -> Dictionary:
	var it := Rules.item(key)
	if seller.count(key) < n:
		return _no("%s does not carry %s." % [seller.name, pieces_text(it, n)])
	if it.cursed:
		return _no("%s will not touch the cursed %s." % [name, it.name])
	if Ranks.on and Treasure.is_bound(seller, it):
		return _no("The %s is bound to the soul of %s." % [it.name, seller.name])
	if it.kind == "bag" and not Bags.can_spare(seller, it):
		return _no("%s needs the %s for what is in it." % [seller.name, it.name])
	var sum := offer(it, seller, n, party)
	if sum <= 0:
		return _no("%s does not deal in %s." % [name, it.name])
	if sum > gold:
		return _no("%s has only %d gold left. It takes in more every day." % [name, gold])
	if party:
		party.forget_made(key, n)
	seller.take(key, n)
	seller.gold += sum
	gold -= sum
	if it.kind != "trophy":                                 # hides and glands go to the workshop, not back on the shelf
		var as_: String = key.trim_prefix(Unknown.VEIL)     # the shop finds out what it has bought
		if not Rules.item(as_).cursed:
			second_hand[as_] = second_hand.get(as_, 0) + n
	return {"ok": true, "text": "%s sells %s for %d gold." % [seller.name, pieces_text(it, n), sum]}


## Everybody sells every trophy the shop wants, dearest first, until its purse is empty. ``keep``: item -> pieces that stay. Returns the lines for the log.
func sell_trophies(party: Party, keep: Dictionary = {}) -> Dictionary:
	var bag := []
	keep = keep.duplicate()
	for m in party.members:
		for t: Array in Bags.carried(m).values() if m.alive() else []:
			if t[0].kind == "trophy" and offer(t[0], m) > 0:
				var stays := mini(t[1], keep.get(t[0].key, 0))
				if stays:
					keep[t[0].key] -= stays
				if t[1] > stays:
					bag.append([offer(t[0], m), m, t[0], t[1] - stays])
	if bag.is_empty():
		return _no("The party has no trophies %s wants." % name)
	var lines := []
	for b: Array in Records.ordered(bag, func(r: Array) -> int: return -r[0]):
		var n: int = b[3]
		while n > 0 and offer(b[2], b[1], n) > gold:
			n -= 1
		if n > 0:
			lines.append(sell(b[1], b[2].key, n).text)
	if lines.is_empty():
		return _no("%s has only %d gold left. It takes in more every day." % [name, gold])
	return {"ok": true, "text": " ".join(lines)}


func uncurse_price(h: Hero) -> int:
	return ceili(100 * h.level * MARKUP[tier] * terms[0] - 1e-9)


## The talisman pavilion lifts curses.
func uncurse(party: Party, h: Hero) -> Dictionary:
	var cost := uncurse_price(h)
	if cost > Purse.total(party):
		return _no("Lifting the curse costs %d gold; the party has %d." % [cost, Purse.total(party)])
	Purse.pay(party, cost, h)
	h.remove_curse()
	gold += cost
	return {"ok": true, "text": "%s lifts the curse from %s for %d gold." % [keeper if keeper else name, h.name, cost]}


# ------------------------------------------------------------ saving ----
func to_dict() -> Dictionary:
	return {"stock": stock, "second_hand": second_hand, "gold": gold, "day": day}


func load_from(d: Dictionary) -> void:
	var known := func(shelf: Dictionary) -> Dictionary:
		var out := {}
		for k: String in shelf:
			if "~" in k or Rules.has_item(k):
				out[k] = int(shelf[k])
		return out
	stock = known.call(d.stock)
	second_hand = known.call(d.second_hand)
	gold = int(d.gold)
	day = int(d.day)
