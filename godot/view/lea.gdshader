shader_type canvas_item;
// The ground before somebody who stands on it, up to the horizon: one texel for each place looked up by ``Scenery``. Alpha is 0 on water.
uniform sampler2D tints : filter_linear, repeat_disable;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 share;                      // of the texture the picture is wide, and where it begins
uniform vec2 place;                      // of the party in the 64 columns of the grain
uniform float heading;                   // of the left edge, as an angle, and how much the picture spans
uniform float span;
uniform float eye;                       // columns away at the lower edge

void fragment() {
	float down = max(UV.y, 0.004);
	float a = heading + UV.x * span;
	float gap = eye / down;
	vec2 at = (place + vec2(cos(a), sin(a)) * gap) / 64.0;
	float g = textureLod(grain, at * 2.0, clamp(log2(gap * 0.6), 0.0, 6.0)).r;
	float h = texture(grain, vec2(a * 1.7, down * 2.3)).g;
	vec2 rough = vec2(g - 0.5, h - 0.5) * vec2(0.03, 0.10) * (0.3 + down);
	vec4 t = texture(tints, vec2(share.x + UV.x * share.y, down) + rough);
	float land = smoothstep(0.42, 0.58, t.a);
	vec3 soil = t.a > 0.02 ? t.rgb : vec3(0.9);
	soil = mix(soil, soil * soil, 0.45);                                 // a little stronger than on the map, there is more paper here
	float broad = texture(grain, vec2(a * 0.42, down * 0.55) + 0.31).r * 0.65 + textureLod(grain, at * 0.35, clamp(log2(gap * 0.3), 0.0, 5.0)).g * 0.35;
	float free = smoothstep(0.26, 0.70, broad + (g - 0.5) * 0.10);       // where the brush has left the paper white
	soil = mix(soil, vec3(1.0), free * 0.80 + 0.14 * (1.0 - down) * (1.0 - free));
	float wave = smoothstep(0.60, 0.72, texture(grain, vec2(a * 1.3, pow(down, 0.6) * 9.0)).r);
	vec3 water = mix(vec3(0.70, 0.78, 0.88), vec3(0.95, 0.97, 1.0), clamp(wave * 0.8 + h * 0.5, 0.0, 1.0));
	vec3 c = mix(water, soil, land);
	float line = (1.0 - abs(t.a - 0.5) * 2.0);
	c = mix(c, vec3(0.16, 0.16, 0.21), smoothstep(0.72, 0.95, line) * smoothstep(0.35, 0.55, h + 0.12) * 0.55);
	COLOR = vec4(c, smoothstep(0.0, 0.07, UV.y)) * COLOR;
}
