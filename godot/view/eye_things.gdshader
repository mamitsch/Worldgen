shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never, blend_mix;
// Plants, signs and whatever else is a picture of the sheet, standing in the land of ``EyeView`` and always facing the party.
// COLOR.r: the left or the right edge, COLOR.a: how strong. UV2.x: how wide the picture is, in columns.
uniform sampler2D cloth : source_color, filter_linear_mipmap;
uniform vec3 mist = vec3(0.965, 0.955, 0.93);
uniform float far = 44.0;
uniform vec3 gloom = vec3(0.05, 0.06, 0.15);
uniform float night = 0.0;
uniform float glow = 9.0;

void vertex() {
	VERTEX += INV_VIEW_MATRIX[0].xyz * (COLOR.r - 0.5) * UV2.x;
}

void fragment() {
	float z = length(VERTEX);
	vec4 look = texture(cloth, UV);
	vec3 c = mix(look.rgb, pow(mist, vec3(2.2)), smoothstep(far * 0.3, far, z) * 0.85);
	float dark = night * smoothstep(glow * 0.45, glow * 1.3, z);
	c = mix(c, pow(gloom, vec3(2.2)), dark);
	ALBEDO = c;
	ALPHA = look.a * COLOR.a * (1.0 - smoothstep(far * 0.8, far, z)) * (1.0 - 0.7 * dark)
		* mix(0.3, 1.0, smoothstep(0.8, 3.0, z));      // what stands right before the party is thin, for it to see past
}
