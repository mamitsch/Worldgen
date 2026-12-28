shader_type canvas_item;
// Washes for the ground of one chunk, one texel for each column.
uniform sampler2D tints : filter_linear, repeat_disable;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 origin;                    // of the chunk in columns, modulo the 64 columns of the grain

void fragment() {
	vec3 shade = COLOR.rgb;                 // the faces of terraces are darker
	vec3 c = texture(tints, UV).rgb * shade;
	vec2 at = (origin + UV * 48.0) / 64.0;
	float v = texture(grain, at).r + 0.25 * texture(grain, at).g;
	c += (1.0 - c) * smoothstep(0.50, 0.85, v) * 0.75 * mix(0.12, 1.0, smoothstep(0.55, 0.80, c.g))
		* (1.0 - 0.8 * smoothstep(0.08, 0.16, c.b - c.r));       // where the brush has left the paper white
	COLOR = vec4(c, COLOR.a);
}
