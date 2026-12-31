shader_type spatial;
render_mode unshaded, cull_disabled, shadows_disabled, fog_disabled;
// The walls of a dungeon by the light of the party, with the lines the brush draws along their edges.
// ``CrawlView`` lets the line with ALPHA in for the pictures; with it in, walls would no longer hide each other.
// COLOR: a line at the left edge, at the right edge, how bright (half is 1), lines at foot and top. UV2: the place on the face from 0 to 1.
uniform sampler2D cloth : source_color, repeat_enable, filter_linear_mipmap;
uniform vec3 dusk : source_color = vec3(0.18, 0.19, 0.25);
uniform vec3 flame : source_color = vec3(1.0);     // the colour of the light
uniform float sight = 8.3;
uniform float things = 0.0;             // pictures: no lines, and a light that never fails them

float line(float away, float wide, float wobble) {
	float soft = fwidth(away) + 0.0008;
	return 1.0 - smoothstep(wide - soft, wide + soft, away + wobble);
}

void vertex() {
	if (things > 0.5) {
		VERTEX += INV_VIEW_MATRIX[0].xyz * (COLOR.r - 0.5) * UV2.x;      // it always faces the party
	}
}

void fragment() {
	float z = length(VERTEX);
	vec4 look = texture(cloth, UV);
	float light = clamp(1.10 / (1.0 + 0.075 * z * z), 0.0, 1.0) * clamp((sight + 1.0 - z) / 3.5, 0.0, 1.0);
	vec3 paint = look.rgb * mix(vec3(1.0), flame, things > 0.5 ? 0.0 : 0.20);
	if (things > 0.5) {
		light = max(light, 0.62) * step(z, sight + 1.0);
		//ALPHA = look.a * COLOR.a * clamp(sight + 1.0 - z, 0.0, 1.0);
	} else {
		light *= COLOR.b * 2.0;
		float shake = (sin(UV2.y * 23.0 + UV2.x * 5.0) + sin(UV2.x * 31.0 + UV2.y * 7.0)) * 0.0022;
		float wide = 0.011 + 0.0035 * z;
		float ink = 0.0;
		if (COLOR.a > 0.5) {
			ink = max(line(UV2.y, wide, shake), line(1.0 - UV2.y, wide, shake));
		}
		if (COLOR.r > 0.5) { ink = max(ink, line(UV2.x, wide, shake)); }
		if (COLOR.g > 0.5) { ink = max(ink, line(1.0 - UV2.x, wide, shake)); }
		paint = mix(paint, vec3(0.012, 0.011, 0.014), ink * 0.9);
	}
	ALBEDO = mix(dusk, paint, clamp(light, 0.0, 1.0)) * max(1.0, min(light, 1.7));
}
