shader_type canvas_item;
render_mode blend_mul;
// The sheet everything lies on. It is laid over the finished picture, so that map, panels and words share it.
uniform sampler2D paper : repeat_enable, filter_linear_mipmap;

void fragment() {
	vec2 at = FRAGCOORD.xy * 0.5 / 1024.0;
	at = 1.0 - abs(1.0 - mod(at, 2.0));                      // mirrored at its edges, so that no seam shows
	COLOR = vec4(texture(paper, at).rgb, 1.0);
}
