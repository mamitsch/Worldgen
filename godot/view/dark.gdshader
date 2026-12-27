shader_type canvas_item;
// The dark of the caves and of the night around the light of the party. Lengths are in columns.
uniform float reach = 10.0;
uniform vec4 night = vec4(0.075, 0.075, 0.105, 0.96);   // its colour, and how thick it is
varying vec2 at;

void vertex() {
	at = VERTEX;
}

void fragment() {
	float a = atan(at.y, at.x);
	float far = length(at) * (1.0 + 0.03 * sin(a * 5.0 + 1.0) + 0.02 * sin(a * 11.0 + TIME * 1.3));
	COLOR = vec4(night.rgb, night.a * smoothstep(reach * 0.55, reach, far));
}
