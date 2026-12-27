shader_type canvas_item;
render_mode unshaded, blend_disabled;
// Takes the painted sheet, twice as large as the picture, together to its size. What lies on it is still multiplied with how much it covers;
// here the colours come out, and where nothing is there is thin ink, for no light seam to show around the picture.
uniform int shrink = 2;

void fragment() {
	ivec2 p = ivec2(UV / TEXTURE_PIXEL_SIZE / float(shrink)) * shrink;
	vec4 sum = vec4(0.0);
	for (int y = 0; y < shrink; y++) {
		for (int x = 0; x < shrink; x++) {
			sum += texelFetch(TEXTURE, p + ivec2(x, y), 0);
		}
	}
	sum /= float(shrink * shrink);
	COLOR = sum.a > 0.004 ? vec4(sum.rgb / sum.a, sum.a) : vec4(34.0 / 255.0, 32.0 / 255.0, 40.0 / 255.0, 0.0);
}
