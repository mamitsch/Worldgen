class_name Guide
extends RefCounted
## What the choices of a hero mean, in words: for the scrolls of the character creation and the sheets. Numbers come from the rules.
##
##     scroll.tell(Guide.title("cls", "mage"), Guide.parts("cls", "mage"))

const PEOPLES := {
	"human": "Humans carry no blood of the great beasts, and so no Dao is closed to them. They learn fastest and train the body by technique instead.",
	"dwarf": "Strong and enduring, but neither quick nor deft. The stone of the mountain is in their blood, and they see where there is no light at all.",
	"elf": "Clever and devout, but slight of build. The sap of the forest is in their blood and closes their wounds.",
	"yao": "Descendants of the great beasts. Which beast it is decides nearly everything: their strengths, their roots and the gift of their blood.",
	"half_dwarf": "A human and a dwarf for parents. The stone in their blood sleeps until level 20, but they learn like humans and train the body like humans.",
	"half_elf": "A human and an elf for parents. The sap in their blood sleeps until level 20, but they learn like humans and train the body like humans.",
	"half_yao": "One parent was a Yao. The blood of the beast sleeps until level 20 and never closes a Dao; until then a technique of the body has to do."}
const BLOODS := {
	"dragon": "Lord of storms. Few carry its blood.", "phoenix": "The bird that dies in fire and is born from it. Few carry its blood.",
	"tiger": "King of the hundred beasts, all claw and leap.", "tortoise": "Older than the hills, patient, and hard to break.",
	"qilin": "A gentle herald of good times, and a healer. Few carry its blood.", "peng": "The bird whose wings darken half the sky.",
	"fox": "Charming, clever, and never quite where you strike.", "crow": "The three-legged crow that lives in the sun.",
	"wolf": "Never alone. It strikes where its pack has struck.", "serpent": "Quiet, clever and venomous.",
	"ape": "Strong, nimble and full of mischief.", "crane": "The bird of the immortals, light of foot and rich in breath.",
	"stone": "The ancestry of the dwarves.", "forest": "The ancestry of the elves."}
const TECHNIQUES := {
	"iron_skin": "Sand, salt and iron rods, until blades slide off.", "jade_bones": "Breath led into the bones, until they are dense as jade.",
	"clean_marrow": "The marrow is washed until no poison takes hold.", "open_meridians": "The channels of the body are opened wide for qi.",
	"thunder_tempering": "The nerves are hardened in lightning. Who has them acts first.", "still_heart": "Years of sitting still. Fear and illusions find no hold."}
const CLASSES := {
	"fighter": "The one in front. Lives longest, uses every weapon and any armour, and knows no magic. A good first hero.",
	"mage": "Writes talismans that burn whole groups of foes. Frail, so keep them in the back.",
	"priest": "Heals the party, blesses it and drives out the undead. No party goes far without healing.",
	"thief": "Strikes from hiding, opens locks and finds traps.",
	"ranger": "Shoots from the back, finds the way, and learns some pill arts later.",
	"alchemist": "Brews and throws. The spells are mixed and not spoken, so silence does not stop them.",
	"bard": "Plays the qin: songs that put foes to sleep or give courage cost no mana. Learns talismans later.",
	"psionic": "Fights with the mind: sleep, fear and madness, and healing for a troubled soul.",
	"valkyrie": "Spear and prayer. May cheat death once in a fight.",
	"bishop": "Knows both talismans and temple rites, more than anyone else, but learns them slowly.",
	"lord": "A wandering knight with sword and shield, who later heals as well. Asks for much, and is hard to roll.",
	"samurai": "One stroke, one death. Lightning runs along the blade. Learns talismans later.",
	"monk": "Needs neither weapon nor armour. Fists and feet that can kill with one blow, and a light step that lets many blows meet nothing. Of all weapons it takes only a staff, throwing stars and darts.",
	"ninja": "The deadliest of all: bare hands, shadows and vital strikes. Asks for the most and rises the slowest."}
const ABILITIES := {
	"berserk": "can go berserk: hits harder and guards less", "dispel": "drives out the undead", "hide": "hides and strikes from the shadows", "songs": "plays instruments",
	"cheat_death": "may survive a deadly blow", "critical": "may kill with one blow", "lightning": "strikes with lightning", "unarmed": "fights best with bare hands",
	"ninja_ac": "gets harder to hit with every level when lightly dressed", "ninja_crit": "strikes vital points more often"}
const ATTRIBUTES := {
	"str": "From 15 on every blow does more damage, below 6 less. Each point carries 9 pounds more.",
	"int": "Magic is learned with it. The spell families grow by the better of intelligence and piety.",
	"pie": "Mana. From 15 on every level brings more spell points.",
	"vit": "Life. From 15 on every level brings more hit points, below 8 fewer. It also gives stamina, heals more at night, and is what a return from the dead costs.",
	"dex": "The hand. From 15 on it hits more often and is harder to hit; with experience it brings a second swing.",
	"spd": "Acts earlier in a round. From 15 on harder to hit, and sooner a second attack.",
	"per": "The voice: spells are spoken with it, songs are played with it, and people listen.",
	"kar": "Luck and fate. It is rolled and never bought. Above 12 it helps to resist all magic."}
const GIFTS := {
	"weapon": "A weapon that was waiting for this hero. It is bound to the soul of its hero and takes a twentieth of the hero's experience until it is sated. Then a master can raise it, at levels 8, 16, 24, 32, 40 and 48; nobody can buy its like. If the profession cannot use it, somebody else in the party may.",
	"pearl": "A pearl with a Dao in it. Worn by a hero who follows this Dao, which is chosen at level 4, it gives its bonus once more. It is bound to the hero, feeds on experience, and a master can raise it.",
	"ring": "A ring that is larger inside than outside: more room in the pack, and what lies in it weighs nothing. It is bound to the hero, feeds on experience, and a master can raise it.",
	"beast": "A young spirit beast that goes with the hero. It is bound to the soul of its hero and takes no place in the party. It never attacks by itself: you choose whether it guards its hero, helps to dodge or strikes back. When it is beaten it rests in the soul for some days.",
	"blood": "The rarest of all gifts. It is in the blood itself."}
const BOOKS := {"thaumaturgy": "talisman arts", "theology": "temple rites", "alchemy": "pill arts", "theosophy": "soul arts"}
const TABLES := {"race": "peoples", "blood": "bloods", "element": "elements", "technique": "techniques", "cls": "classes"}


static func title(what: String, key: String) -> String:
	match what:
		"attribute": return Rules.ATTRIBUTE_NAMES[key]
		"sex": return key.capitalize()
		"gift": return Rules.table("gift_words")[key]
	return Hero.titled(Rules.entry(TABLES[what], key).name) if what == "race" else Rules.entry(TABLES[what], key).name


## One sentence, for a pointer that rests on it.
static func short(what: String, key: String) -> String:
	match what:
		"race": return PEOPLES[key].get_slice(". ", 0).trim_suffix(".") + "."
		"blood": return "%s %s." % [BLOODS[key], Words.upper(Rules.entry("bloods", key).texts[0])]
		"element": return Rules.entry("elements", key).text + "."
		"technique": return Words.upper(Rules.entry("techniques", key).texts[0]) + "."
		"cls": return CLASSES[key].get_slice(". ", 0).trim_suffix(".") + "."
		"attribute": return ATTRIBUTES[key].get_slice(". ", 0).trim_suffix(".") + "."
	return ""


## Parts for ``ScrollView.tell``.
static func parts(what: String, key: String) -> Array:
	match what:
		"race": return _people(key)
		"blood": return [BLOODS[key]] + blood(Rules.entry("bloods", key), 3)
		"element": return _element(Rules.entry("elements", key))
		"technique":
			var t := Rules.entry("techniques", key)
			return [TECHNIQUES[key]] + range(t.texts.size()).map(func(i: int) -> Array: return ["Depth %d%s" % [i + 1, ", from the start" if i == 0 else ""], Words.upper(t.texts[i]) + "."]) + [
				["Later", "At levels 20 and 40 a technique can be deepened, or another one begun."]]
		"cls": return _class(Rules.entry("classes", key))
		"attribute": return [ATTRIBUTES[key], ["Skills that grow by it", _skills(func(s: Dictionary) -> bool: return s.attribute == key)]] + (
			[["Professions that live by it", _names("classes", func(c: Dictionary) -> bool: return key in c.primary)]] if key != "kar" else [])
		"gift": return [GIFTS[key]]
		"sex": return ["Women and men have the same values. Only women can become Heavenly Guards."]
	return []


static func _names(table: String, which: Callable) -> String:
	return ", ".join(Rules.table(table).filter(which).map(func(r: Dictionary) -> String: return r.name))


static func _skills(which: Callable) -> String:
	var out := _names("skills", which)
	return out if out else "None."


static func changes(of: Dictionary) -> String:
	return ", ".join(of.keys().map(func(a: String) -> String: return "%s %+d" % [Rules.ATTRIBUTE_NAMES[a], of[a]]))


static func _people(key: String) -> Array:
	var p := Rules.entry("peoples", key)
	var out := [PEOPLES[key]]
	if p.attributes:
		out.append(["Values", changes(p.attributes) + "."])
	if p.blood == "any":
		out.append(["Blood", "One of twelve bloodlines, yours to choose: %d more in two values and %d less in two others." % [p.weight, p.weight]])
	elif p.blood:
		out += blood(Rules.entry("bloods", p.blood), 1, p.half)
	if p.lesson:
		out.append(["Learning", "One more skill point at every level."])
	if p.half or not p.blood:
		out.append(["Body", "Chooses a technique of the body."])
	return out


## Roots, sight and what a blood gives at each stage.
static func blood(b: Dictionary, weight: int = 0, half: bool = false) -> Array:
	var out := []
	var called := func(e: String) -> String: return Rules.entry("elements", e).name
	if b.line and weight:
		out.append(["Values", "Strong in %s, weak in %s: 3 points for a Yao, 1 for a half-Yao." % [Words.listing(b.up.map(func(a: String) -> String: return Rules.ATTRIBUTE_NAMES[a])),
			Words.listing(b.down.map(func(a: String) -> String: return Rules.ATTRIBUTE_NAMES[a]))]])
	out.append(["Roots", "Strong root %s. %s %s." % [" or ".join(b.elements.map(called)), " and ".join(b.opposed.map(called)), "half as easy to learn" if half else "closed to full blood, half as easy to learn for halves" if b.line else "closed"]])
	if b.sight != "day":
		out.append(["Sight", {"night": "Sees by moonlight.", "dark": "Sees in total darkness."}[b.sight]])
	var stages := [[20, 1], [40, 2]] if half else [[1, 1], [20, 2], [40, 3]]
	for st: Array in stages:                                 # resistances grow evenly and are only named once
		var said := Array(Rules.stage_words(b, st[1]).split("; ")).filter(func(w: String) -> bool: return st == stages[0] or not " resistance " in w)
		out.append(["Level %d" % st[0], Words.upper("; ".join(said)) + "."])
	return out


static func _element(e: Dictionary) -> Array:
	var out := ["The Dao a hero may follow from level 4 on. Every hero can choose; a strong root doubles what the element gives.",
		["Gives", e.text + "."], ["Opposed", Rules.entry("elements", e.opposed).name + "."], ["Wound", "A killing blow leaves the foe %s." % e.wound]]
	out.append(["Higher Dao", "; ".join(Rules.table("higher").filter(func(h: Dictionary) -> bool: return h.element == e.key).map(func(h: Dictionary) -> String:
		return "%s with the %s path" % [h.name, Rules.entry("paths", h.path).name])) + "."])
	return out


static func _class(c: Dictionary) -> Array:
	var out := [CLASSES[c.key]]
	out.append(["Needs", ", ".join(c.requirements.keys().map(func(a: String) -> String: return "%s %d" % [Rules.ATTRIBUTE_NAMES[a], c.requirements[a]])) + (". Only women." if c.sex else ".")])
	out.append(["Lives by", ", ".join(c.primary.map(func(s: String) -> String: return Rules.ATTRIBUTE_NAMES[s] if s in Rules.ATTRIBUTES else Rules.entry("skills", s).name)) + "."])
	if c.abilities:
		out.append(["Special", Words.upper(", ".join(c.abilities.map(func(a: String) -> String: return ABILITIES[a]))) + "."])
	out.append(["Magic", "None." if not c.spellbooks else Words.upper(" and ".join(c.spellbooks.map(func(b: String) -> String: return BOOKS[b]))) + (
		", from the start." if c.spell_start == 1 else ", from level %d on." % c.spell_start)])
	out.append(["Life", "%s hit points at first, %s more with every level." % [c.hp_start, c.hp_level]])
	out.append(["Rises", "Level 2 takes %d experience." % c.xp_base])
	out.append(["Weapons", _skills(func(s: Dictionary) -> bool: return s.category == "weaponry" and s.key in c.learns) + "."])
	out.append(["Armour", {"plate": "All, plate too.", "mail": "Up to mail.", "leather": "Up to leather."}.get(_heaviest(c.key), "Cloth.") + (" Shields." if c.key in Rules.table("shield_users") else "")])
	return out


static func _heaviest(cls: String) -> String:
	for a: String in ["plate", "mail", "leather"]:
		if cls in Rules.table("armor_users")[a]:
			return a
	return "cloth"


## What this birth opens in the way of the Dao: rows of [title, text]. ``root``: the strong root, "" for a pure human.
static func dao(race: String, blood: String, root: String, cls: String) -> Array:
	var p := Rules.entry("peoples", race)
	var learns: Array = Rules.entry("classes", cls).learns
	var shut := []
	if p.blood and not p.half:
		shut = Rules.entry("bloods", blood if blood else p.blood).opposed
	var open: Array = Rules.table("elements").filter(func(e: Dictionary) -> bool: return e.key not in shut)
	var name := func(r: Dictionary) -> String: return r.name
	var paths: Array = Rules.table("paths").filter(func(w: Dictionary) -> bool: return w.skills.any(func(s: String) -> bool: return s in learns))
	var near := paths.filter(func(w: Dictionary) -> bool: return w.skills.any(func(s: String) -> bool: return s in Rules.entry("classes", cls).primary))
	var out := []
	if shut:
		out.append(["Elements", "%s. Closed for good: %s." % [", ".join(open.map(name)), " and ".join(shut.map(func(e: String) -> String: return Rules.entry("elements", e).name))]])
	else:
		out.append(["Elements", "All are open, chosen at level %d.%s" % [Hero.ELEMENT_LEVEL, " %s comes easiest." % Rules.entry("elements", root).name if root else ""]])
	out.append(["Paths of the %s" % Rules.entry("classes", cls).name, "%s, from level %d on.%s" % ["All are open" if paths.size() == Rules.table("paths").size() else ", ".join(paths.map(name)), Hero.PATH_LEVEL, " Closest: %s." % ", ".join(near.map(name)) if near else ""]])
	var daos: Array = Rules.table("higher").filter(func(h: Dictionary) -> bool: return open.any(func(e: Dictionary) -> bool: return e.key == h.element) and paths.any(func(w: Dictionary) -> bool: return w.key == h.path))
	var own := daos.filter(func(h: Dictionary) -> bool: return h.element == root)
	out.append(["Higher Daos", ("%d of %d can be reached" % [daos.size(), Rules.table("higher").size()]) + (". With the strong root: %s." % "; ".join(own.map(func(h: Dictionary) -> String: return "%s (%s)" % [h.name, h.text])) if own else ".")])
	if race == "human" and blood == "":
		out.append(["Only for pure humans", "A minor Dao from the first day: one weapon or one spell, to be widened later. At Nascent Soul a second whole Dao."])
	return out
