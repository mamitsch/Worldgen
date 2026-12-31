shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The land, its houses and the rock of the caves through the eyes of the party, see ``EyeView``: washes that thin out into the mist of the
// paper, and the lines a brush draws along the edges of what people built.
// UV: the size of a face in columns, for its lines; (0, 0) is ground, which gets the grain of the paper; below 0 neither. UV2: the place on the face.
uniform vec3 mist = vec3(0.965, 0.955, 0.93);      // what all turns into far away
uniform float far = 44.0;                           // columns
uniform vec3 gloom = vec3(0.05, 0.06, 0.15);        // the night
uniform float night = 0.0;                          // how thick it lies
uniform float glow = 9.0;                           // columns the party sees in it

varying vec3 place;
varying vec3 own;                                  // within the chunk, for fine lines

void vertex() {
	own = VERTEX;
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float line(float away, float wide) {
	float soft = fwidth(away) + 0.0008;
	return 1.0 - smoothstep(wide - soft, wide + soft, away);
}

// The brush on a rock face: x: lines that run down it, y: how light the stone is there.
vec2 clefts(float along, float up) {
	float bend = along + 0.35 * sin(up * 1.1 + along * 0.9) + 0.12 * sin(up * 3.7 + along * 2.3);
	float n = sin(bend * 2.3) + 0.6 * sin(bend * 5.9 + 1.1 * sin(up * 1.9));
	float shelf = up + 0.3 * sin(along * 1.7) + 0.1 * sin(along * 6.1);      // and now and then across
	float m = sin(shelf * 2.6) + 0.5 * sin(shelf * 6.7 + along * 0.5);
	float soft = fwidth(n) + 0.02;
	float soft2 = fwidth(m) + 0.02;
	float thin = 0.05 + 0.04 * sin(up * 4.0 + along);         // the brush presses and lifts
	float down = (1.0 - smoothstep(thin, thin + soft, abs(n - 0.7))) * (1.0 - smoothstep(0.4, 1.4, soft));
	float across = (1.0 - smoothstep(thin, thin + soft2, abs(m - 1.0))) * (1.0 - smoothstep(0.4, 1.4, soft2)) * smoothstep(0.1, 0.6, sin(along * 1.3 + up * 0.7));
	return vec2(max(down, across * 0.8), n * 0.7 + m * 0.3);
}

void fragment() {
	float z = length(VERTEX);
	vec3 c = COLOR.rgb;
	if (UV.x == 0.0) {
		vec3 face = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));      // as the eye sees it: far from the middle of the world the places are too coarse for this
		float level = abs(dot(face, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz));
		c *= mix(vec3(0.80, 0.79, 0.84), vec3(1.0), smoothstep(0.55, 0.95, level));      // slopes lie in shadow
		float rock = 1.0 - smoothstep(0.30, 0.52, level);        // cliffs: grey stone with clefts running down
		if (rock > 0.0) {
			vec3 out_of = cross(dFdx(own), dFdy(own));
			bool other = out_of.x * out_of.z < -0.25 * (out_of.x * out_of.x + out_of.z * out_of.z);
			float along = other ? own.x + own.z + 7.0 : own.x - own.z;      // whichever runs along the face
			vec3 stone = mix(c, vec3(0.80, 0.79, 0.80), 0.7);
			vec2 wide = clefts(along, own.y);
			vec2 fine = clefts(along * 4.3 + 11.0, own.y * 2.9);      // seen from near by
			float close = 1.0 - smoothstep(3.0, 11.0, z);
			stone *= 0.93 + 0.09 * wide.y + 0.07 * fine.y * close;
			stone = mix(stone, vec3(0.13, 0.125, 0.16), max(wide.x * 0.7, fine.x * 0.45 * close));
			c = mix(c, stone, rock);
		}
		vec2 at = place.xz / 23.0;                               // broad, soft patches where the wash lies thinner
		float v = 0.5 + 0.25 * (sin(at.x * 2.1 + sin(at.y * 1.3) * 1.7) + sin(at.y * 2.7 + sin(at.x * 0.9) * 2.1));
		c += (1.0 - c) * smoothstep(0.45, 0.95, v) * 0.35;
	} else if (UV.x > 0.0) {
		float shake = (sin(UV2.y * 9.0 + UV2.x * 3.0) + sin(UV2.x * 13.0 + UV2.y * 5.0)) * (0.002 + 0.0016 * z);
		float wide = 0.008 + 0.0065 * z;
		float away = min(min(UV2.x, UV.x - UV2.x), min(UV2.y, UV.y - UV2.y)) + shake;
		c = mix(c, vec3(0.13, 0.125, 0.16), line(away, wide) * 0.88);
	}
	c = mix(c, mist, smoothstep(far * 0.3, far, z));
	c = mix(c, gloom, night * smoothstep(glow * 0.45, glow * 1.3, z));
	ALBEDO = pow(c, vec3(2.2));
}
