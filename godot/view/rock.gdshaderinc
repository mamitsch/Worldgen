// How the rock of the caves swells and sinks, and what the ends of a wall meet, also in the dungeons. Two faces that meet work it out from the same place in the
// world and the same direction, so nothing gapes between them.

float swell(vec3 p) {
	return (sin(p.x * 5.1 + sin(p.y * 4.3 + p.z * 2.0) * 1.3) + sin(p.z * 5.7 + sin(p.x * 3.1 + p.y * 3.7) * 1.4) + sin(p.y * 6.3 + p.x * 2.2 - p.z * 1.7)) * 0.3
		+ sin(p.x * 13.0 + p.y * 11.0 + 1.0) * sin(p.z * 12.0 + p.y * 7.0) * 0.28;
}

// What an end of a face meets: -1 a corner that juts out, 0 more of the same wall, 1 a corner to the inside; 3 more if a door or hewn stone
// is there, and the rock lies still.
float turn_of(float code) {
	return code > 1.5 ? code - 3.0 : code;
}

float still_of(float code) {
	return step(1.5, code);
}

// How near a place on a face is to its left and its right end.
vec2 ends(float along) {
	return vec2(1.0 - smoothstep(0.0, 0.5, along), smoothstep(0.5, 1.0, along));
}
