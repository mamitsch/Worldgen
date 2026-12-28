shader_type canvas_item;
// The sky behind a fight: washes of thinned colour on paper, with the sun, stars and moons where they really stand. Lengths are in pixels
// of the picture; ``Vista`` works the places out.
uniform sampler2D grain : repeat_enable, filter_linear_mipmap;
uniform vec2 size;                       // of the sky in pixels, down to the horizon
uniform float rim_at;                     // where the horizon is
uniform float turn;                      // where the middle of the picture looks, in heights of the sky
uniform float drift;                     // of the stars
uniform vec3 day : source_color;
uniform vec3 dusk : source_color;
uniform vec3 night : source_color;
uniform float dark;                      // 0 by day, 1 at night
uniform float glow;                      // how strong dawn or dusk is
uniform float ember;                     // across the picture where the sun stands or has gone, may lie outside
uniform vec4 sun;                        // place, radius, whether it is up
uniform int moons;
uniform vec4 moon[3];                    // place, radius, age
uniform vec3 colour[3];
uniform vec2 sunward[3];

float hash(vec2 p) {
	p = fract(p * vec2(0.1031, 0.1130));
	p += dot(p, p.yx + 33.33);
	return fract((p.x + p.y) * p.x * 57.0);
}

void fragment() {
	vec2 at = UV * size;
	float up = clamp(1.0 - UV.y, 0.0, 1.0);
	vec2 cloth = vec2(at.x / size.y + turn, at.y / size.y);
	// long pulls of a wide brush, drawn from one side to the other
	float pull = texture(grain, cloth * vec2(0.045, 0.21)).r * 0.7 + texture(grain, cloth * vec2(0.11, 0.9) + 0.37).g * 0.3 - 0.5;
	vec3 c = mix(vec3(1.0), day, clamp(-0.08 + 1.0 * up + pull * 0.8, 0.0, 1.0));
	float low = 1.0 - up;
	c = mix(c, night, dark * clamp(0.97 - 0.42 * low * low + pull * 0.35, 0.0, 1.0));
	float near = exp(-pow((at.x - ember) / (size.y * 3.6), 2.0));
	c = mix(c, dusk, glow * clamp((0.22 + 0.75 * near) * (low * 1.15 + 0.12) + pull * 0.5, 0.0, 0.92));
	// stars: drops of white
	vec2 cell = vec2(cloth.x + drift, cloth.y) * 11.0;
	vec2 home = floor(cell);
	float luck = hash(home);
	vec2 spot = vec2(hash(home + 7.7), hash(home + 3.1)) * 0.7 + 0.15;
	float star = (1.0 - smoothstep(0.5, 1.3, length(cell - home - spot) * size.y / 11.0 / (0.5 + size.y * 0.005 * fract(luck * 77.0)))) * step(luck, 0.34);
	c = mix(c, vec3(1.0), star * smoothstep(0.55, 1.0, dark) * (0.35 + 0.6 * fract(luck * 31.0)) * smoothstep(0.0, 0.35, up));
	if (sun.w > 0.0) {
		vec2 p = (at - sun.xy) / sun.z;
		float r = length(p) + (texture(grain, p * 0.21).r - 0.5) * 0.07;
		float rings = texture(grain, vec2(r * 0.9, atan(p.y, p.x) * 0.02)).r - 0.5;
		vec3 red = mix(vec3(0.74, 0.17, 0.18), vec3(0.62, 0.07, 0.11), smoothstep(0.78, 0.97, r)) + rings * 0.12;
		c = mix(c, red, (1.0 - smoothstep(1.0 - 1.6 / sun.z, 1.0, r)) * step(at.y, rim_at));
	}
	for (int i = 0; i < moons; i++) {
		vec2 p = (at - moon[i].xy) / moon[i].z;
		float soft = 1.8 / moon[i].z;
		float d = length(p);
		float lit = (1.0 - cos(moon[i].w * 6.2831853)) * 0.5;
		if (d < 3.2 && at.y <= rim_at) {
			c = mix(c, mix(colour[i], vec3(1.0), 0.25), dark * lit * 0.34 * pow(max(0.0, 1.0 - (d - 0.9) / 2.3), 2.2) * step(0.9, d));      // the wet paper around it shines
			float r = d + (texture(grain, p * 0.17 + float(i) * 0.3).g - 0.5) * 0.035;
			float disc = 1.0 - smoothstep(1.0 - soft, 1.0, r);
			vec2 q = vec2(dot(p, sunward[i]), dot(p, vec2(-sunward[i].y, sunward[i].x)));
			float edge = sqrt(max(0.0, 1.0 - q.y * q.y)) * (1.0 - 2.0 * lit);
			float shine = smoothstep(edge - soft - 0.03, edge + soft + 0.03, q.x + (texture(grain, p * 0.3 + 0.6).r - 0.5) * 0.05);
			float seas = smoothstep(0.50, 0.68, texture(grain, p * 0.055 + vec2(0.13, 0.71) * float(i + 1)).r) * 0.30 + smoothstep(0.75, 1.0, d) * 0.16;
			vec3 face = mix(mix(colour[i], vec3(1.0), 0.18), colour[i] * 0.66, seas);
			vec3 shade = mix(c, mix(night, colour[i], 0.22), dark * 0.85);       // the dark side only just shows at night
			float day_pale = mix(0.62, 1.0, dark);
			c = mix(c, mix(shade, mix(c, face, day_pale), shine), disc);
			float rim = smoothstep(1.0 - soft * 2.4, 1.0 - soft, r) * disc * (1.0 - dark) * shine;
			c = mix(c, vec3(0.36, 0.38, 0.48), rim * 0.55);
		}
	}
	COLOR = vec4(c, 1.0);
}
