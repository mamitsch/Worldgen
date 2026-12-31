shader_type canvas_item;
// Strokes of the brush, built by ink_mesh.gd. UV.x runs along the stroke in columns. UV.y holds two things: its whole
// part says how dry the brush is (0 to 9), its fraction the place across the stroke. 20: a flat patch, 21: a dot,
// 23 and more: a wash, UV is its place in the grain.
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;

void fragment() {
	float kind = floor(UV.y + 0.001);
	float across = (fract(UV.y + 0.001) - 0.5) / 0.45;
	vec4 c = COLOR;
	if (kind > 22.5) {
		vec2 g = texture(grain, (UV - vec2(0.0, 23.0)) / 64.0).rg;
		c.rgb += (1.0 - c.rgb) * smoothstep(0.50, 0.85, g.r + 0.25 * g.g) * (UV.y > 600.0 ? 0.42 : 0.75);      // thinner on roofs, see InkMesh.shaded
	} else if (kind > 20.5) {
		float d = length(vec2(UV.x, across));
		c.a *= 1.0 - smoothstep(1.0 - max(fwidth(d), 0.12), 1.0, d);
	} else if (kind < 19.5) {
		float rim = 1.0 - abs(across);
		c.a *= smoothstep(0.0, max(fwidth(across) * 1.3, 0.25), rim);
		float g = texture(grain, vec2(UV.x * 0.37, UV.x * 0.13 + across * 0.02)).r;
		float dry = kind / 10.0;
		c.a *= mix(1.0, smoothstep(dry - 0.12, dry + 0.12, g - 0.18), step(0.05, dry));
	}
	COLOR = c;
}
