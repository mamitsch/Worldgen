shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The rock of the caves through the eyes of the party: its walls, the ground, the roof, and stones that lie or hang there. See ``Cavern``.
// COLOR: the tint of the stone. UV.x: 0 ground, 1 paving, 2 the roof, 3 a wall, 4 a stone.
// A wall is one instance for each face of a column. INSTANCE_CUSTOM: what its left and right end meet (``rock.gdshaderinc``), the kind of
// vein that shows in it (0: none), 1 for dressed stone.
#include "res://view/rock.gdshaderinc"
uniform sampler2D rock : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D ground : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D hewn : repeat_enable, filter_linear_mipmap_anisotropic;
uniform sampler2D paving : repeat_enable, filter_linear_mipmap_anisotropic;
uniform vec3 mist = vec3(0.18, 0.19, 0.25);
uniform float far = 44.0;
uniform vec3 flame = vec3(1.0, 0.95, 0.84);
uniform float swelling = 0.17;                      // how far the rock swells, in columns
const vec3 veins[5] = { vec3(1.0), vec3(0.81, 0.54, 0.29), vec3(0.29, 0.69, 0.72), vec3(0.67, 0.41, 0.80), vec3(0.80, 0.74, 0.46) };

varying vec3 place;
varying vec3 look_;                                  // where the face looks, in the world
varying vec4 own;
varying float along;
varying float lit;

vec3 moved(vec3 p, float x, vec3 n, vec3 u, vec4 c) {
	vec2 e = ends(x);
	float l = turn_of(c.x) * e.x;
	float r = turn_of(c.y) * e.y;
	float calm = 1.0 - 0.9 * max(max(still_of(c.x) * e.x, still_of(c.y) * e.y), c.w);
	float s = swell(p * vec3(0.62, 0.55, 0.62));
	float out_ = s * 0.95 * smoothstep(0.0, 0.5, p.y) + 0.75 * exp(-p.y * 2.6) + 1.7 * smoothstep(1.5, 3.8, p.y) - 0.1;
	out_ += (max(l, 0.0) + max(r, 0.0)) * 1.0 + (min(l, 0.0) + min(r, 0.0)) * 1.1 * smoothstep(0.0, 0.5, p.y);
	return p + (n + u * (l - r)) * out_ * swelling * calm;
}

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	look_ = normalize((MODEL_MATRIX * vec4(NORMAL, 0.0)).xyz);
	own = vec4(0.0);
	along = 0.5;
	lit = 1.0;
	if (UV.x > 2.5 && UV.x < 3.5) {
		own = INSTANCE_CUSTOM;
		vec3 u = normalize(MODEL_MATRIX[0].xyz);
		vec3 n = normalize(MODEL_MATRIX[2].xyz);
		along = UV.y;
		vec3 to = moved(place, along, n, u, own);
		vec3 side = moved(place + u * 0.06, along + 0.06, n, u, own) - to;
		vec3 up = moved(place + vec3(0.0, 0.06, 0.0), along, n, u, own) - to;
		vec3 face = normalize(cross(side, up));
		lit = 0.98 + 0.75 * (dot(face, normalize(n * 0.8 + vec3(0.0, 0.5, 0.0) - u * 0.3)) - 0.80);
		look_ = n;
		place = to;
		VERTEX = (inverse(MODEL_MATRIX) * vec4(to, 1.0)).xyz;
	}
}

void fragment() {
	float z = length(VERTEX);
	vec3 c = COLOR.rgb;                         // this picture is shown as it is written, so nothing is turned into linear light
	vec2 wall = vec2(abs(look_.x) > abs(look_.z) ? place.z * sign(look_.x) : -place.x * sign(look_.z), -place.y);
	float v;
	float vein = 0.0;
	if (UV.x < 0.5) {
		v = texture(ground, place.xz / 4.0).r * mix(1.0, texture(ground, place.zx / 1.37).r * 1.35, 0.35);
	} else if (UV.x < 1.5) {
		v = texture(paving, place.xz / 4.0).r * 0.93;
	} else if (UV.x < 2.5) {
		vec3 face = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));
		v = texture(rock, place.xz / 5.0).r * (0.80 + 0.36 * abs(dot(face, (VIEW_MATRIX * vec4(0.3, 0.9, 0.2, 0.0)).xyz)));
	} else if (UV.x < 3.5) {
		v = own.w > 0.5 ? texture(hewn, wall / 4.0).r * 0.88 : texture(rock, wall / 5.0).r * mix(1.0, texture(rock, wall.yx / 1.9 + 0.37).r * 1.35, 0.30);
		v = mix(0.80, v, 0.88) * 1.20 * lit * (1.0 - 0.30 * exp(-place.y * 5.0));
		v *= 1.0 - 0.32 * exp(-along * 7.0) * step(0.5, turn_of(own.x)) - 0.32 * exp((along - 1.0) * 7.0) * step(0.5, turn_of(own.y));
		if (own.z > 0.5) {                          // ore: bands that wind through the rock, with a dark rim
			vec2 q = wall * vec2(1.0, 1.25) + 0.12 * vec2(sin(wall.y * 9.0), sin(wall.x * 11.0));
			float w = abs(sin(q.y * 4.6 + sin(q.x * 3.1) * 1.3 + sin(q.y * 6.3 + q.x * 8.0) * 0.5 + q.x * 1.5)) + 0.16 * (texture(rock, wall * 0.9).r - 0.6);
			float wide = 0.15 * smoothstep(-0.2, 0.5, sin(q.x * 2.3 + q.y * 1.7) + 0.35);      // it swells and runs out
			vein = 1.0 - smoothstep(wide - 0.03, wide, w);
			v *= 1.0 - 0.6 * step(0.02, wide) * (smoothstep(wide - 0.06, wide, w) - smoothstep(wide + 0.02, wide + 0.12, w));
			c = mix(c, mix(veins[int(own.z + 0.5)], c, 0.42) * 1.05, vein * 0.9);
			v = mix(v, 0.42 + 0.5 * texture(rock, wall * 0.8).r, vein);
		}
	} else {
		vec3 n = normalize(NORMAL);
		v = (0.66 + 0.32 * dot(n, (VIEW_MATRIX * vec4(-0.3, 0.9, 0.2, 0.0)).xyz)) * mix(1.0, texture(rock, (place.xy + place.zz) / 2.3).r * 1.35, 0.6);
		v = mix(v, 0.10, (1.0 - smoothstep(0.10, 0.28, abs(dot(n, normalize(-VERTEX))))) * 0.9);
	}
	c *= pow(v * 1.36, 1.15) * 1.04;
	c *= mix(vec3(1.0), flame, 0.5);
	c *= 1.08 / (1.0 + 1.6 * z * z / (far * far));
	ALBEDO = mix(min(c, vec3(1.0)), mist, smoothstep(far * 0.3, far, z));
}
