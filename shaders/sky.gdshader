shader_type sky;
// Kampong Som tropical sky: blue gradient, sun glow, drifting cumulus clouds, stars at night.

uniform vec3 sky_top : source_color = vec3(0.10, 0.36, 0.72);
uniform vec3 sky_horizon : source_color = vec3(0.72, 0.84, 0.95);
uniform vec3 horizon_haze : source_color = vec3(0.9, 0.82, 0.68);
uniform vec3 sun_color : source_color = vec3(1.0, 0.92, 0.76);
uniform vec3 cloud_shadow : source_color = vec3(0.52, 0.6, 0.72);
uniform vec3 cloud_light : source_color = vec3(1.0, 0.98, 0.94);
uniform float cloud_cover = 0.58;
uniform float cloud_speed = 0.012;
uniform vec3 sun_dir = vec3(0.32, 0.72, 0.55);
uniform float night = 0.0;

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

float vnoise(vec2 p) {
	vec2 i = floor(p);
	vec2 f = fract(p);
	f = f * f * (3.0 - 2.0 * f);
	float a = hash21(i);
	float b = hash21(i + vec2(1.0, 0.0));
	float c = hash21(i + vec2(0.0, 1.0));
	float d = hash21(i + vec2(1.0, 1.0));
	return mix(mix(a, b, f.x), mix(c, d, f.x), f.y);
}

float fbm(vec2 p) {
	float v = 0.0;
	float amp = 0.5;
	for (int i = 0; i < 5; i++) {
		v += amp * vnoise(p);
		p = p * 2.03 + vec2(13.7, 7.1);
		amp *= 0.5;
	}
	return v;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float up = clamp(dir.y, 0.0, 1.0);
	vec3 sdir = normalize(sun_dir);
	float sd = max(dot(dir, sdir), 0.0);
	float sun_hi = smoothstep(-0.08, 0.22, sdir.y);

	vec3 top_col = mix(vec3(0.012, 0.02, 0.06), sky_top, 1.0 - night);
	vec3 hor_col = mix(vec3(0.05, 0.075, 0.13), sky_horizon, 1.0 - night);
	vec3 col = mix(hor_col, top_col, pow(up, 0.55));

	// stars
	if (night > 0.02 && dir.y > 0.02) {
		vec2 sp = dir.xz / (dir.y + 0.35) * 90.0;
		vec2 cell = floor(sp);
		float h = hash21(cell);
		vec2 fp = fract(sp) - 0.5;
		float star = smoothstep(0.16, 0.0, length(fp + (vec2(hash21(cell + 3.1), hash21(cell + 7.7)) - 0.5) * 0.5));
		float twinkle = 0.65 + 0.35 * sin(TIME * 2.0 + h * 40.0);
		float vis = step(0.955, h) * smoothstep(0.02, 0.2, dir.y);
		col += vec3(0.85, 0.9, 1.0) * star * twinkle * vis * night * 1.6;
	}

	// moon at night / sun at day
	vec3 orb_col = mix(sun_color, vec3(0.82, 0.88, 1.0), night);
	col += orb_col * (pow(sd, 900.0) * 8.0 + pow(sd, 24.0) * 0.30 + pow(sd, 4.0) * 0.07) * mix(0.35, 1.0, sun_hi);

	// clouds
	if (dir.y > 0.012) {
		vec2 uv = dir.xz / (dir.y + 0.14) * 1.15;
		uv += vec2(TIME * cloud_speed, TIME * cloud_speed * 0.45);
		float n = fbm(uv * 1.6);
		float detail = fbm(uv * 4.2 + vec2(3.1, 9.7));
		float c = smoothstep(1.0 - cloud_cover, 1.0 - cloud_cover + 0.22, n + detail * 0.16);
		c *= smoothstep(0.012, 0.16, dir.y);
		float lit = clamp(detail * 0.8 + 0.35 + pow(sd, 4.0) * 0.35, 0.0, 1.0);
		vec3 c_sh = mix(vec3(0.035, 0.045, 0.08), cloud_shadow * mix(vec3(1.0, 0.86, 0.74), vec3(1.0), 0.5), 1.0 - night);
		vec3 c_li = mix(vec3(0.13, 0.16, 0.24), cloud_light * mix(vec3(1.0, 0.88, 0.74), vec3(1.0), 0.55), 1.0 - night);
		vec3 cloud_col = mix(c_sh, c_li, lit);
		col = mix(col, cloud_col, c * 0.92);
	}

	// warm haze near the horizon
	vec3 haze = mix(vec3(0.06, 0.08, 0.14), horizon_haze, 1.0 - night);
	col = mix(col, haze, pow(1.0 - up, 7.0) * 0.5);
	COLOR = col;
}
