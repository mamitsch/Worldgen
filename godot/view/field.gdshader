shader_type canvas_item;
// A ploughed field: furrows, and a row of crops along each. One unit is one column.
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec3 tint : source_color;
uniform vec3 crop : source_color;
uniform vec3 ink : source_color;
uniform vec2 size;
uniform vec2 origin;

const float ROW = 0.667;
const float BLADE = 0.333;

float band(float d, float wide) {
	return 1.0 - smoothstep(wide - max(fwidth(d), 0.02), wide + max(fwidth(d), 0.02), abs(d));
}

void fragment() {
	vec2 at = UV * size;
	vec2 g = texture(grain, (origin + at) / 64.0).rg;
	vec3 c = tint + (1.0 - tint) * smoothstep(0.50, 0.85, g.r + 0.25 * g.g) * 0.75;
	float row = floor((at.y - 0.15) / ROW);
	float up = (row + 1.0) * ROW + 0.12 - at.y;             // height above the furrow the plants stand in
	float dry = texture(grain, vec2(at.x * 0.06 + row * 0.37, row * 0.23)).r;
	c = mix(c, ink, band(up, 0.035) * 0.5 * smoothstep(0.30, 0.50, dry));
	float k = floor(at.x / BLADE);
	float lean = texture(grain, vec2(k * 0.137, row * 0.291)).g - 0.5;
	float across = at.x - (k + 0.5 + lean * 0.5 * up) * BLADE;
	c = mix(c, crop, band(across, 0.055) * step(0.03, up) * (1.0 - smoothstep(0.26, 0.34, up + lean * 0.12)) * 0.92);
	COLOR = vec4(c, COLOR.a);
}
