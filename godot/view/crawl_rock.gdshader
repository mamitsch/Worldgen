shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The walls of a dungeon, and what hangs on them, by the light of the party. One instance is one face of a tile; see ``CrawlView._wall``.
// INSTANCE_CUSTOM: what its left and its right end meet (``rock.gdshaderinc``), how bright it is, and which part of the cloth it shows.
// ``CrawlView`` lets the line with ALPHA in for what hangs on the walls.
#include "res://view/rock.gdshaderinc"
uniform sampler2D cloth : source_color, repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 dusk : source_color = vec3(0.18, 0.19, 0.25);
uniform vec3 flame : source_color = vec3(1.0);     // the colour of the light
uniform float sight = 8.3;
uniform float lean = 0.0;                           // how far the walls lean inwards at their top, in tiles; 0 for what somebody has built
uniform vec2 parts = vec2(4.0, 1.0);                // of the cloth
uniform float lift = 0.0;                           // before the wall

varying vec2 at;
varying vec4 own;
varying float lit;

// Where the corner of a wall stands at its foot and at its top: every corner a little otherwise, and all of them lean inwards.
vec2 corner(vec2 q) {
	return vec2(0.15 + 0.15 * sin(q.x * 2.7 + q.y * 1.9), 0.8 + 0.3 * sin(q.x * 1.3 - q.y * 2.3 + 1.0));
}

// The faces stay straight: only their corners move, and all between them lies on straight lines.
vec3 moved(vec3 p, vec2 uv, vec3 n, vec3 u, vec4 c) {
	vec3 a = p - u * uv.x;
	vec2 left = corner(a.xz) * (1.0 - 0.95 * still_of(c.x));
	vec2 right = corner(a.xz + u.xz) * (1.0 - 0.95 * still_of(c.y));
	vec3 from = (n + u * turn_of(c.x)) * mix(left.x, left.y, uv.y);
	vec3 to = (n - u * turn_of(c.y)) * mix(right.x, right.y, uv.y);
	return p + mix(from, to, uv.x) * lean + n * lift;
}

void vertex() {
	vec3 p = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	vec3 u = normalize(MODEL_MATRIX[0].xyz);
	vec3 n = normalize(MODEL_MATRIX[2].xyz);
	own = INSTANCE_CUSTOM;
	at = vec2(UV.x, 1.0 - UV.y);
	vec3 to = moved(p, at, n, u, own);
	lit = 1.0;
	if (lean > 0.0) {
		vec3 side = moved(p + u * 0.04, at + vec2(0.04, 0.0), n, u, own) - to;
		vec3 up = moved(p + vec3(0.0, 0.04, 0.0), at + vec2(0.0, 0.04), n, u, own) - to;
		vec3 face = normalize(cross(side, up));
		lit = 1.0 + 0.85 * (dot(face, normalize(n * 0.8 + vec3(0.0, 0.5, 0.0) - u * 0.25)) - 0.81);
	}
	VERTEX = (inverse(MODEL_MATRIX) * vec4(to, 1.0)).xyz;
}

float line(float away, float wide) {
	float soft = fwidth(away) + 0.0008;
	return 1.0 - smoothstep(wide - soft, wide + soft, away);
}

void fragment() {
	float z = length(VERTEX);
	float part = round(own.w);
	vec2 uv = vec2((mod(part, parts.x) + at.x) / parts.x, (floor(part / parts.x + 0.01) + 1.0 - at.y) / parts.y);
	vec4 look = texture(cloth, uv);
	float light = clamp(1.20 / (1.0 + 0.075 * z * z), 0.0, 1.0) * clamp((sight + 1.0 - z) / 3.5, 0.0, 1.0) * own.z * lit;
	light *= 1.0 - 0.34 * exp(-at.x * 9.0) * step(0.5, turn_of(own.x)) - 0.34 * exp((at.x - 1.0) * 9.0) * step(0.5, turn_of(own.y));      // corners are dim
	vec3 paint = look.rgb * mix(vec3(1.0), flame, 0.20);
	if (parts.y < 1.5) {
		float shake = (sin(at.y * 23.0 + at.x * 5.0) + sin(at.x * 31.0 + at.y * 7.0)) * 0.0022;
		float wide = 0.009 + 0.0032 * z;
		float ink = max(line(at.y + shake, wide), line(1.0 - at.y + shake, wide * 0.8));
		if (abs(turn_of(own.x)) > 0.5) { ink = max(ink, line(at.x + shake, wide * 0.8)); }
		if (abs(turn_of(own.y)) > 0.5) { ink = max(ink, line(1.0 - at.x + shake, wide * 0.8)); }
		paint = mix(paint, vec3(0.012, 0.011, 0.014), ink * 0.9);
	}
	ALBEDO = mix(dusk, paint, clamp(light, 0.0, 1.0)) * max(1.0, min(light, 1.25));
	//ALPHA = look.a;
}
