shader_type canvas_item;
// Blank paper over the land nobody has seen, and a thin veil where the party has been but does not look now. Lengths are in columns.
uniform sampler2D known : filter_linear, repeat_disable;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec4 window;                                     // where the picture of what is known begins, seen from the party, and how large it is
uniform vec2 place;                                      // of the party in the grain of the paper
uniform float sight = 15.0;
varying vec2 at;

void vertex() {
	at = VERTEX;
}

void fragment() {
	vec3 g = texture(grain, (at + place) / 32.0).rgb;
	float rough = g.g - 0.5;
	float near = 1.0 - smoothstep(sight - 1.6, sight + 1.0, length(at) + rough * 3.5);
	float seen = max(near, smoothstep(0.3, 0.7, texture(known, (at - window.xy) / window.zw).r + rough * 0.6));
	float rim = seen * (1.0 - seen) * 4.0;               // the wash dries darker at its edge
	vec3 paper = mix(vec3(1.0), vec3(0.55, 0.57, 0.64), rim * 0.45 * (0.6 + 0.8 * g.b));
	COLOR = vec4(paper, max(1.0 - seen, max(rim * 0.55, 0.30 * (1.0 - near))));
}
