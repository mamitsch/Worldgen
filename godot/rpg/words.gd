class_name Words
extends RefCounted
## Small words for the texts of the game: articles, plurals and lists. See ``worldgen/words.py``.


## More than one of a creature or thing: "wolves", "harpies", "snowmen".
static func plural(name: String) -> String:
	var at := name.rfind(" ")
	if name.substr(at + 1).to_lower() in Rules.table("same"):
		return name
	if name.to_lower().ends_with("man"):
		return name.left(-2) + "en"
	if name.ends_with("s"):
		return name
	if name.ends_with("x") or name.ends_with("ch") or name.ends_with("sh"):
		return name + "es"
	if name.ends_with("y") and name.substr(name.length() - 2, 1) not in ["a", "e", "i", "o", "u"]:
		return name.left(-1) + "ies"
	return name.left(-1) + "ves" if name.ends_with("lf") or name.ends_with("rf") else name + "s"


## Every word with a capital letter: "Yuki-Onna".
static func title(name: String) -> String:
	var out := ""
	var fresh := true
	for c in name:
		out += c.to_upper() if fresh else c.to_lower()
		fresh = c.to_lower() == c.to_upper()
	return out


## "a wolf", "an elk".
static func a(name: String) -> String:
	return ("an " if name.left(1).to_lower() in ["a", "e", "i", "o", "u"] else "a ") + name


static func upper(text: String) -> String:
	return text.left(1).to_upper() + text.substr(1)


## "Mei", "Mei and Bo", "Mei, Bo and Lan".
static func listing(names: Array) -> String:
	return str(names[0]) if names.size() == 1 else ", ".join(names.slice(0, -1)) + " and " + str(names[-1])


static func stack(it: Dictionary, n: int) -> String:
	return "%d x %s" % [n, it.name] if n != 1 else it.name


## "1 tile", "3 tiles".
static func count(n: int, noun: String) -> String:
	return "%d %s" % [n, noun if n == 1 else plural(noun)]
