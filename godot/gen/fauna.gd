class_name Fauna
extends RefCounted
## Which creatures live where. See ``worldgen/stages/fauna.py``.


## How wild the land is before the danger zones: high in savage, evil and strongly arcane country.
static func wildness(w: World) -> PackedFloat64Array:
	var rough := w.fbm("wild_level", 9, 3)
	for i in range(rough.size()):
		rough[i] = (3.0 + 4.0 * w.f.savagery[i] / 100.0 + 3.0 * w.f.arcane_flux[i] / 100.0 + 2.0 * int(w.f.alignment[i] == -1)
			- 0.5 * int(w.f.alignment[i] == 1) + 2.0 * (rough[i] - 0.5))
	var out := Grid.blur(rough, w.h, w.w, 1, w.wrap)
	for i in range(out.size()):
		out[i] = clampf(out[i], 1.0, 20.0)
	return out
