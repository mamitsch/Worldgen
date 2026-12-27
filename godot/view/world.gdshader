shader_type canvas_item;
// The planet: bare paper with a wash along the shores for the sea, pale washes for the land.
uniform sampler2D washes : filter_linear, repeat_enable;     // rgb: colour, a: strength
uniform sampler2D lands : filter_linear, repeat_enable;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 tiles;

float land_at(vec2 t) {
	t.y = clamp(t.y, 0.5, tiles.y - 0.5);
	return texture(lands, t / tiles).r + (texture(grain, t / 32.0).g - 0.5) * 0.42;
}

void fragment() {
	vec2 t = UV * tiles;
	vec3 g = texture(grain, t / 32.0).rgb;
	float tooth = 0.80 + 0.40 * (0.6 * g.b + 0.4 * g.r);
	float v = land_at(t);
	float land = smoothstep(0.47, 0.53, v);
	float near = 0.0;
	for (int i = 0; i < 12; i++) {
		float a = float(i) * 2.399;
		vec2 o = t + vec2(cos(a), sin(a)) * 1.7 * sqrt((float(i) + 0.5) / 12.0);
		near += texture(lands, vec2(o.x, clamp(o.y, 0.5, tiles.y - 0.5)) / tiles).r / 12.0;
	}
	vec4 wash = texture(washes, vec2(t.x, clamp(t.y, 0.5, tiles.y - 0.5)) / tiles);
	vec3 c = mix(vec3(1.0), wash.rgb, min(1.0, wash.a * 1.1 * tooth) * land);
	float sea = pow(clamp(near * 1.7, 0.0, 1.0), 1.3) * 0.62 * tooth * (1.0 - land);
	c = mix(c, vec3(0.588, 0.722, 0.839), sea);
	float d = 0.12;
	float inner = min(min(land_at(t + vec2(d, 0.0)), land_at(t - vec2(d, 0.0))), min(land_at(t + vec2(0.0, d)), land_at(t - vec2(0.0, d))));
	float shore = land * (1.0 - smoothstep(0.47, 0.53, inner));
	c = mix(c, vec3(0.133, 0.125, 0.157), shore * clamp(1.7 * tooth - 0.7, 0.2, 1.0) * 0.85);
	COLOR = vec4(c, 1.0);
}
