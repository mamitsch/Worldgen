shader_type canvas_item;
// Blank paper over the parts of the planet that are not on the map of the party. What it has only heard of is faint.
uniform sampler2D known : filter_linear, repeat_enable;      // 0: blank, 1/3: sketched, 2/3: charted, 1: seen
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 tiles;
const float RIM = 1.0;                                    // tiles it reaches over the edge of the map, as the peaks there do

void fragment() {
	vec2 t = UV * (tiles + 2.0 * RIM) - RIM;
	vec3 g = texture(grain, t / 32.0).rgb;
	float k = texture(known, vec2(t.x, clamp(t.y, 0.5, tiles.y - 0.5)) / tiles).r + (g.g - 0.5) * 0.22;
	float veil = 1.0 - 0.42 * smoothstep(0.12, 0.26, k) - 0.46 * smoothstep(0.42, 0.58, k) - 0.12 * smoothstep(0.75, 0.92, k);
	COLOR = vec4(mix(vec3(1.0), vec3(0.80, 0.80, 0.84), 0.5 * smoothstep(0.05, 0.15, k) * (1.0 - smoothstep(0.15, 0.26, k))), veil);
}
