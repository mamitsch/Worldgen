shader_type canvas_item;
render_mode unshaded;
// Paints the pieces of a recipe, see strokes.gd, which lays them down as boxes from back to front. TEXTURE holds numbers, not colours:
// UV.x says where a piece begins in it. Places are parts of the picture from 0 to 1, y down; the light comes from the upper left.
//
// A piece begins with four texels: [kind, brush, how many limbs or prints follow, where the piece begins whose body it lies on or -1],
// [colour, how thick it lies], [colour of the belly, how strong the contour is], [melt, fur, width of the contour, seed].
// A limb is [its box], [prints, -, -, -] and its prints; a print is [from, to], [radius there, radius here, how far along the
// stroke it begins, and ends]. A drop is [its place, radius, chance], [how flat, -, -, -].
uniform float paper = 256.0;                     // pixels a side of the sheet that is painted on

const int WASH = 0;
const int CONTOUR = 1;
const int STROKE = 2;
const int DROP = 3;
const int PATCH = 4;
const int MIST = 5;
const int DRY = 1;                               // a brush, see ``Strokes.BRUSHES``
const vec3 SUMI = vec3(34.0, 32.0, 40.0) / 255.0;

varying flat int piece;
varying vec2 at;

void vertex() {
	piece = int(UV.x + 0.5);
	at = VERTEX;
}

float hash(ivec2 p, int seed) {
	int h = (p.x * 374761393) ^ (p.y * 668265263) ^ ((seed + 1) * 1442695041);
	h = (h ^ int(uint(h) >> 13u)) * 1274126177;
	return float(uint(h ^ int(uint(h) >> 16u)) >> 8u) / 16777216.0;
}

float noise(vec2 p, int seed) {
	ivec2 i = ivec2(floor(p));
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	return mix(mix(hash(i, seed), hash(i + ivec2(1, 0), seed), f.x), mix(hash(i + ivec2(0, 1), seed), hash(i + ivec2(1, 1), seed), f.x), f.y);
}

// The tooth of the paper: ink takes on it here more, there less.
float tooth(vec2 p, int seed) {
	return clamp(0.6 + 0.8 * noise(p * min(160.0, paper / 2.4), seed * 31), 0.6, 1.0);
}

vec4 number(sampler2D book, int i) {
	return texelFetch(book, ivec2(i & 255, i >> 8), 0);
}

// How far it is to a line that is ra thick at one end and rb at the other, and the way from its middle to here.
vec3 to_line(vec2 p, vec4 ends, vec2 radii) {
	vec2 way = ends.zw - ends.xy;
	float t = clamp(dot(p - ends.xy, way) / max(1e-9, dot(way, way)), 0.0, 1.0);
	vec2 off = p - ends.xy - way * t;
	return vec3(length(off) - mix(radii.x, radii.y, t), off);
}

// How much a patch covers that is closed by straight lines.
float filled(sampler2D book, int start, int corners, vec2 p) {
	float near = 1e4;
	bool inside = false;
	for (int i = 0; i < corners; i++) {
		vec4 ends = number(book, start + 2 * i);
		near = min(near, to_line(p, ends, vec2(0.0)).x);
		if ((ends.y > p.y) != (ends.w > p.y) && p.x < ends.x + (ends.z - ends.x) * (p.y - ends.y) / (ends.w - ends.y)) {
			inside = !inside;
		}
	}
	return clamp(0.5 + (inside ? near : -near) * paper, 0.0, 1.0);
}

// The body of a piece: x is the distance to its edge (below 0: inside), y how far it faces away from the light, z how far it faces up.
// The limbs melt into each other.
vec3 body(sampler2D book, int start, vec2 p) {
	int limbs = int(number(book, start).z);
	vec4 look = number(book, start + 3);
	float d = 1e4;
	vec2 lean = vec2(0.0);                       // the slope of the surface; softened, for the shade to have no seam along the middle of a limb
	vec2 broad = vec2(0.0);
	int k = start + 4;
	for (int l = 0; l < limbs; l++) {
		vec4 box = number(book, k);
		int prints = int(number(book, k + 1).x);
		k += 2;
		if (all(greaterThan(p, box.xy)) && all(lessThan(p, box.zw))) {
			vec3 one = vec3(1e4, 0.0, 0.0);
			for (int i = 0; i < prints; i++) {
				vec3 to = to_line(p, number(book, k + 2 * i), number(book, k + 2 * i + 1).xy);
				if (to.x < one.x) {
					one = to;
				}
			}
			float mine = clamp(0.5 + 0.5 * (d - one.x) / look.x, 0.0, 1.0);
			float wide = clamp(0.5 + 0.5 * (d - one.x) / max(look.x, 0.05), 0.0, 1.0);
			d = mix(d, one.x, mine) - (d < 9e3 ? look.x * mine * (1.0 - mine) : 0.0);
			float len2 = dot(one.yz, one.yz);
			lean = mix(lean, one.yz / sqrt(len2 + 0.00015), mine);
			broad = mix(broad, one.yz / sqrt(len2 + 0.0012), wide);
		}
		k += 2 * prints;
	}
	int seed = int(look.w);
	d += (noise(p * 8.0, seed * 53) - 0.5) * 0.016 + (noise(p * 52.0, seed * 17) - 0.5) * look.y * 0.8;
	return vec3(d, 0.5 + 0.5 * (lean.x + lean.y) / 1.42, 0.5 - 0.5 * broad.y);
}

float solid(float d) {
	return smoothstep(-0.8, 0.8, -d * paper);
}

// How much a stroke covers here. A new brush is a new case at the end. ``much``: how dry the brush is, from 0 to 1.
float covered(sampler2D book, int start, int brush, int prints, vec2 p, float much, int seed) {
	float most = 0.0;
	float along = 0.0, across = 0.0;             // where on the stroke this is: from its beginning, and from the middle (0) to a rim (-1, 1)
	for (int i = 0; i < prints; i++) {
		vec4 ends = number(book, start + 2 * i);
		vec4 radii = number(book, start + 2 * i + 1);
		vec3 to = to_line(p, ends, radii.xy);
		float here = clamp(0.5 - to.x * paper, 0.0, 1.0) * min(1.0, max(radii.x, radii.y) * paper / 0.5);
		if (here > most) {
			most = here;
			vec2 way = ends.zw - ends.xy;
			float len = max(1e-6, length(way));
			along = mix(radii.z, radii.w, clamp(dot(p - ends.xy, way) / (len * len), 0.0, 1.0));
			across = (way.x * to.z - way.y * to.y) / len / max(1e-6, max(radii.x, radii.y));
		}
	}
	if (brush == DRY) {                          // its hairs leave streaks, more of them towards the end
		float hair = noise(vec2(along * 9.0, across * 3.5 + 20.0), seed * 13 + start) * 0.65 + noise(vec2(along * 60.0, across * 5.0 + 40.0), seed * 19 + start) * 0.35;
		most *= smoothstep(-0.10, 0.10, hair - 0.22 - much * 0.75 * (0.4 + along));
	}
	return most;
}

void fragment() {
	vec4 head = number(TEXTURE, piece);
	vec4 colour = number(TEXTURE, piece + 1);
	vec4 second = number(TEXTURE, piece + 2);
	vec4 look = number(TEXTURE, piece + 3);
	int kind = int(head.x), seed = int(look.w), host = int(head.w);
	vec4 c = vec4(0.0);
	if (kind == WASH) {
		vec3 b = body(TEXTURE, piece, at);
		c.a = solid(b.x) * colour.a;
		if (c.a > 0.0) {
			float shade = b.y;
			float dry = smoothstep(0.44, 0.74, noise(at * 4.0, seed * 71 + 90) * 0.75 + noise(at * 16.0, seed * 41) * 0.25) * 0.55 * (1.0 - 0.5 * shade);
			float pool = exp(min(b.x, 0.0) / 0.035) * 0.14 + 0.16 * shade * shade;        // pigment gathers at the rim and in the shade
			c.rgb = mix(second.rgb, colour.rgb, smoothstep(0.15, 0.75, b.z));
			c.rgb = mix(mix(c.rgb, vec3(14.0 / 255.0), pool), vec3(1.0), dry);
		}
	} else if (kind == CONTOUR) {
		vec3 b = body(TEXTURE, host, at);
		float width = look.z * (0.55 + 0.75 * b.y + 0.9 * (noise(at * 8.0, seed * 53) - 0.5));
		c = vec4(SUMI, smoothstep(-0.7, 0.8, (width - abs(b.x + width * 0.35)) * paper) * min(1.0, tooth(at, seed) + 0.02) * 0.95 * second.a);
	} else {
		if (kind == STROKE) {
			c.a = covered(TEXTURE, piece + 4, int(head.y), int(head.z), at, second.a, seed);
		} else if (kind == PATCH) {
			c.a = filled(TEXTURE, piece + 4, int(head.z), at);
		} else if (kind == MIST) {
			vec4 drop = number(TEXTURE, piece + 4);
			vec2 off = (at - drop.xy) / vec2(drop.z, drop.z * number(TEXTURE, piece + 5).x);
			c.a = smoothstep(0.0, 0.8, 1.0 - dot(off, off));
		} else {                                 // a drop of thinned colour, ragged at its rim, where the pigment gathers
			vec4 drop = number(TEXTURE, piece + 4);
			vec2 off = (at - drop.xy) / vec2(drop.z, drop.z * number(TEXTURE, piece + 5).x);
			float d = length(off) + (noise(off * 2.6 + 50.0, int(drop.w)) - 0.5) * 0.7;
			c.a = smoothstep(0.0, 0.16, 1.0 - d) * (0.80 + 0.32 * smoothstep(0.55, 0.95, d));
		}
		c.rgb = colour.rgb;
		c.a *= colour.a;
		if (c.a > 0.0) {
			c.a *= tooth(at, seed) * (host >= 0 ? solid(body(TEXTURE, host, at).x) : 1.0);
		}
	}
	COLOR = c;
}
