class_name FightEvent
extends RefCounted
## One thing that happened in a fight. ``kind`` is for the game, ``text`` for the log.

var kind: String
var actor: Actor
var target: Actor
var amount: int
var text: String
var detail: String


func _init(kind_: String, actor_: Actor = null, target_: Actor = null, amount_: int = 0, text_: String = "", detail_: String = "") -> void:
	kind = kind_
	actor = actor_
	target = target_
	amount = amount_
	text = text_
	detail = detail_
