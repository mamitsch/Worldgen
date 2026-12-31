shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled, depth_draw_never, blend_mix;
// Plants, signs and whatever else is a picture of the sheet, standing in the land of ``EyeView`` and always facing the party.
// COLOR.r: the left or the right edge, COLOR.g: the foot or the top, COLOR.b: a plant, whose foot is soft, COLOR.a: how strong. UV2.x: how wide the picture is, in columns.
// CUSTOM0.x: 0 for a picture of the sheet, or one more than the place of a clump among ``leaves``. CUSTOM0.y: how far the
// picture is moved to the right of where it stands, in columns.
uniform sampler2D cloth : source_color, filter_linear_mipmap;
uniform sampler2DArray leaves : source_color, filter_linear_mipmap, repeat_disable;
varying float leaf;
uniform vec3 mist = vec3(0.965, 0.955, 0.93);
uniform float far = 44.0;
uniform vec3 gloom = vec3(0.05, 0.06, 0.15);
uniform float night = 0.0;
uniform float glow = 9.0;

void vertex() {
	VERTEX += INV_VIEW_MATRIX[0].xyz * ((COLOR.r - 0.5) * UV2.x + CUSTOM0.y);
	leaf = CUSTOM0.x;
}

void fragment() {
	float z = length(VERTEX);
	vec4 sheet = texture(cloth, UV);
	vec4 clump = texture(leaves, vec3(UV, max(0.0, round(leaf) - 1.0)));
	vec4 look = leaf > 0.5 ? clump : sheet;
	vec3 c = mix(look.rgb, pow(mist, vec3(2.2)), smoothstep(far * 0.3, far, z) * 0.85);
	float dark = night * smoothstep(glow * 0.45, glow * 1.3, z);
	c = mix(c, pow(gloom, vec3(2.2)), dark);
	ALBEDO = c;
	ALPHA = look.a * COLOR.a * (1.0 - smoothstep(far * 0.8, far, z)) * (1.0 - 0.7 * dark)
		* smoothstep(0.9, 2.8, z)                      // what the party stands in or right before is not in its way
		* mix(1.0, smoothstep(0.095, 0.16, COLOR.g), COLOR.b);      // and a plant runs out into the ground where its picture ends
}
