shader_type spatial;
render_mode unshaded, cull_back, shadows_disabled, fog_disabled;
// Loose stones at the foot of the walls and what hangs from the roof. One instance is one lump; the brush draws a line around it.
// INSTANCE_CUSTOM.x: how bright it is.
uniform sampler2D cloth : source_color, repeat_enable, filter_linear_mipmap;
uniform vec3 dusk : source_color = vec3(0.18, 0.19, 0.25);
uniform vec3 flame : source_color = vec3(1.0);
uniform float sight = 8.3;
varying vec3 place;
varying float shade;

void vertex() {
	place = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	shade = INSTANCE_CUSTOM.x;
}

void fragment() {
	float z = length(VERTEX);
	vec3 n = normalize(NORMAL);
	vec3 up = (VIEW_MATRIX * vec4(-0.3, 0.9, 0.2, 0.0)).xyz;
	float light = clamp(1.10 / (1.0 + 0.075 * z * z), 0.0, 1.0) * clamp((sight + 1.0 - z) / 3.5, 0.0, 1.0) * shade;
	light *= 0.80 + 0.32 * dot(n, up);
	vec3 paint = texture(cloth, vec2(place.x + place.z, place.y + place.z * 0.3) * 0.5).rgb * mix(vec3(1.0), flame, 0.20);
	float edge = 1.0 - smoothstep(0.16, 0.36, dot(n, normalize(-VERTEX)));
	paint = mix(paint, vec3(0.012, 0.011, 0.014), edge * 0.9);
	ALBEDO = mix(dusk, paint, clamp(light, 0.0, 1.0));
}
