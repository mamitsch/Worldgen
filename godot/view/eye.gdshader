shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The land, its houses and the rock of the caves through the eyes of the party, see ``EyeView``: washes that thin out into the mist of the
// paper, and the lines a brush draws along the edges of what people built.
// UV: the size of a face in columns, for its lines; (0, 0) is ground, which gets the grain of the paper; below 0 neither. UV2: the place on the face.
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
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
		vec3 up = normalize(cross(dFdx(place), dFdy(place)));
		c *= mix(vec3(0.60, 0.59, 0.66), vec3(1.0), smoothstep(0.62, 0.93, abs(up.y)));      // slopes lie in shadow
		vec2 at = place.xz / 64.0;
		float v = texture(grain, at).r + 0.25 * texture(grain, at).g;
		c += (1.0 - c) * smoothstep(0.50, 0.85, v) * 0.6 * mix(0.12, 1.0, smoothstep(0.55, 0.80, c.g))
			* (1.0 - 0.8 * smoothstep(0.08, 0.16, c.b - c.r));       // where the brush has left the paper white
	} else if (UV.x > 0.0) {
		float shake = (sin(UV2.y * 9.0 + UV2.x * 3.0) + sin(UV2.x * 13.0 + UV2.y * 5.0)) * 0.012;
		float wide = 0.045 + 0.004 * z;
		float away = min(min(UV2.x, UV.x - UV2.x), min(UV2.y, UV.y - UV2.y)) + shake;
		c = mix(c, vec3(0.13, 0.125, 0.16), line(away, wide) * 0.88);
	}
	c = mix(c, mist, smoothstep(far * 0.3, far, z));
	c = mix(c, gloom, night * smoothstep(glow * 0.45, glow * 1.3, z));
	ALBEDO = pow(c, vec3(2.2));
}
