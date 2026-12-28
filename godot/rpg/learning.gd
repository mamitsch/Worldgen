class_name Learning
extends RefCounted
## How the skills of knowledge grow: Mythology, Artifacts, Cultivation Knowledge, Herbalism, Mining and Fishing. Only in the Godot game.
##
## They grow slowly by what a hero sees and does, and every 25 points of experience the next ones take twice as long. Skill points add what is written in
## books, but books only help who has seen something of it: the experience sets how far they lead. So a hero who just comes along stays well below the top
## that its realm allows, and one who does it all the time and spends points on it reaches the top about when the next realm is due. ``tests/learning.gd``
## plays both.

const SKILLS := ["mythology", "artifacts", "cultivation", "herbalism", "mining", "fishing"]
const HALF := 25.0                      # points after which the same lesson brings half as much
const POINT := 2                        # what a skill point brings, for every profession
const FREE := {"cultivation": 20}       # how far books lead without any experience ...
const FREE_ELSE := 10
const BOOKS := 3.0                      # ... and for each point of experience


static func fade(points: float) -> float:
	return pow(0.5, points / HALF)


## What the skill would be by experience alone.
static func experience(h: Hero, key: String) -> float:
	var known: float = maxf(0.0, (h.skill(key) - freely(key)) / BOOKS)      # of a journey from before there was this rule
	return h.lore.get("done", {}).get(key, known)


static func freely(key: String) -> int:
	return FREE.get(key, FREE_ELSE)


## A lesson of so many points. Returns by how much the skill rose.
static func grow(h: Hero, key: String, points: float) -> int:
	if points <= 0 or not h.may_learn(key):
		return 0
	var now := experience(h, key)
	h.lore.get_or_add("done", {})[key] = now + points * fade(now)
	var parts: Dictionary = h.lore.get_or_add("parts", {})
	var part: float = parts.get(key, 0.0) + points * fade(h.skill(key))
	var up := clampi(int(part), 0, maxi(0, h.skill_ceiling(key) - h.skill(key)))
	parts[key] = part - int(part)
	if up:
		h.skills[key] = h.skill(key) + up
	return up


## How far skill points can bring the skill now.
static func by_books(h: Hero, key: String) -> int:
	return mini(h.skill_ceiling(key), int(freely(key) + BOOKS * experience(h, key)))


## Knowledge of one kind or family, in a dictionary of ``lore``: the same slow way, up to ``top``. True if it grew.
static func deepen(of: Dictionary, key: String, now: float, points: float, top: float) -> bool:
	of[key] = maxf(now, minf(top, now + points * fade(now)))
	return of[key] > now


## What a page says about a skill that books do not bring any further, or "".
static func words(h: Hero, key: String) -> String:
	if key not in SKILLS or not h.may_learn(key) or h.skill(key) >= h.skill_ceiling(key) or h.skill(key) < by_books(h, key):
		return ""
	return {"mythology": "Books tell no more for now: inspect and defeat creatures first.", "artifacts": "Books tell no more for now: look at unknown magic things first.",
		"cultivation": "Books tell no more for now: be there when somebody breaks through.", "herbalism": "Books tell no more for now: find and gather plants first.",
		"mining": "Books tell no more for now: find and dig up ore first.", "fishing": "Books tell no more for now: go and catch fish first."}[key]
