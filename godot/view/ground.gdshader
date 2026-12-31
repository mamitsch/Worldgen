shader_type canvas_item;
// Washes for the ground of one chunk, one texel for each column.
uniform sampler2D tints : filter_linear, repeat_disable;
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 origin;                    // of the chunk in columns, modulo the 64 columns of the grain

varying vec2 spot;                      // on the flat sheet, in columns

void vertex() {
	spot = VERTEX;
}

void fragment() {
	bool rock = COLOR.g < COLOR.r * 0.7;    // the face of a cliff, marked by ``LandView._terraces``
	vec3 shade = rock ? COLOR.rrr : COLOR.rgb;      // the faces of terraces are darker
	vec3 c = texture(tints, UV).rgb * shade;
	vec2 at = (origin + UV * 48.0) / 64.0;
	float v = texture(grain, at).r + 0.25 * texture(grain, at).g;
	if (rock) {
		vec2 p = origin + spot;
		float along = p.x - p.y;            // the same for all heights of a face, and it goes on around its corners
		float down = p.x + p.y;
		c = mix(c, vec3(0.70, 0.69, 0.71) * shade, 0.55);
		float broad = texture(grain, vec2(along * 6.0, down) / 64.0).r;
		float fine = texture(grain, vec2(along * 13.0 + 21.0, down * 2.0 + 9.0) / 64.0).r;
		c *= mix(0.80, 1.16, smoothstep(0.30, 0.70, broad));                  // buttresses and clefts
		c += (1.0 - c) * smoothstep(0.58, 0.80, fine) * 0.30;                 // dry brush down the stone
		float soft = fwidth(broad) * 1.2 + 0.004;
		float cleft = 1.0 - smoothstep(0.012, 0.012 + soft, abs(broad - 0.44));
		cleft *= smoothstep(0.36, 0.56, fine);                               // the line breaks off
		c = mix(c, vec3(0.13, 0.125, 0.16), cleft * 0.75 * (1.0 - smoothstep(0.05, 0.25, soft)));
	} else {
		c += (1.0 - c) * smoothstep(0.50, 0.85, v) * 0.75 * mix(0.12, 1.0, smoothstep(0.55, 0.80, c.g))
			* (1.0 - 0.8 * smoothstep(0.08, 0.16, c.b - c.r));       // where the brush has left the paper white
	}
	COLOR = vec4(c, COLOR.a);
}
