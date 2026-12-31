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

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

float line(float away, float wide) {
	float soft = fwidth(away) + 0.0008;
	return 1.0 - smoothstep(wide - soft, wide + soft, away);
}

void fragment() {
	float z = length(VERTEX);
	vec3 c = COLOR.rgb;
	if (UV.x == 0.0) {
		vec3 face = normalize(cross(dFdx(VERTEX), dFdy(VERTEX)));      // as the eye sees it: far from the middle of the world the places are too coarse for this
		float level = abs(dot(face, (VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz));
		c *= mix(vec3(0.80, 0.79, 0.84), vec3(1.0), smoothstep(0.55, 0.95, level));      // slopes lie in shadow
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
