shader_type sky;
// Kampong Som tropical sky: deep blue zenith, warm horizon glow, sun-lit cumulus + high cirrus,
// sun disc with corona, moon and stars at night.

uniform vec3 sky_top : source_color = vec3(0.07, 0.27, 0.66);
uniform vec3 sky_mid : source_color = vec3(0.30, 0.58, 0.90);
uniform vec3 sky_horizon : source_color = vec3(0.78, 0.87, 0.95);
uniform vec3 horizon_haze : source_color = vec3(1.0, 0.66, 0.38);
uniform vec3 sun_color : source_color = vec3(1.0, 0.86, 0.62);
uniform vec3 cloud_shadow : source_color = vec3(0.38, 0.46, 0.62);
uniform vec3 cloud_light : source_color = vec3(1.0, 0.96, 0.9);
uniform vec3 ground_color : source_color = vec3(0.05, 0.12, 0.16);
uniform float cloud_cover = 0.52;
uniform float cloud_speed = 0.010;
uniform vec3 sun_dir = vec3(0.32, 0.72, 0.55);
uniform float night = 0.0;
uniform float sunset = 0.0;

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

float cloud_field(vec2 uv) {
	float n = fbm(uv * 1.35);
	float detail = fbm(uv * 4.6 + vec2(3.1, 9.7));
	return n + detail * 0.17;
}

void sky() {
	vec3 dir = normalize(EYEDIR);
	float up = clamp(dir.y, 0.0, 1.0);
	vec3 sdir = normalize(sun_dir);
	float sd = max(dot(dir, sdir), 0.0);

	// ---- gradient: horizon -> mid sky -> zenith
	vec3 col = mix(sky_horizon, sky_mid, smoothstep(0.0, 0.30, up));
	col = mix(col, sky_top, smoothstep(0.12, 0.88, up));

	// ---- warm scattering band around the sun near the horizon
	float low = pow(1.0 - up, 4.0);
	float sun_band = pow(sd, 3.0) * (0.45 + 0.55 * sunset);
	col = mix(col, horizon_haze, clamp(low * sun_band * (0.55 + 0.45 * sunset), 0.0, 0.85));

	// ---- stars
	if (night > 0.02 && dir.y > 0.02) {
		vec2 sp = dir.xz / (dir.y + 0.35) * 110.0;
		vec2 cell = floor(sp);
		float h = hash21(cell);
		vec2 fp = fract(sp) - 0.5;
		float star = smoothstep(0.16, 0.0, length(fp + (vec2(hash21(cell + 3.1), hash21(cell + 7.7)) - 0.5) * 0.5));
		float twinkle = 0.65 + 0.35 * sin(TIME * 2.0 + h * 40.0);
		float vis = step(0.948, h) * smoothstep(0.02, 0.22, dir.y);
		vec3 sc = mix(vec3(0.8, 0.86, 1.0), vec3(1.0, 0.9, 0.75), hash21(cell + 1.7));
		col += sc * star * twinkle * vis * night * (0.9 + 0.8 * h);
	}

	// ---- sun / moon disc + corona
	float orb_small = pow(sd, 1800.0);
	float corona = pow(sd, 90.0) * 0.55 + pow(sd, 12.0) * 0.22 + pow(sd, 3.0) * 0.08;
	vec3 orb_col = mix(sun_color, vec3(0.86, 0.92, 1.0), night);
	float orb_vis = mix(1.0, 0.75, night);
	col += orb_col * (orb_small * 14.0 * orb_vis + corona * mix(0.55, 0.28, night));

	// ---- high thin cirrus streaks
	if (dir.y > 0.03) {
		vec2 cuv = dir.xz / (dir.y + 0.28);
		cuv = vec2(cuv.x * 0.55 + cuv.y * 0.18, -cuv.x * 0.18 + cuv.y * 1.55);
		cuv += vec2(TIME * cloud_speed * 1.6, TIME * cloud_speed * 0.5);
		float ci = fbm(cuv * 1.7 + vec2(5.3, 1.9));
		float cirrus = smoothstep(0.52, 0.86, ci) * 0.42;
		vec3 ci_col = mix(cloud_light, sun_color, 0.25 + 0.45 * sunset);
		col = mix(col, ci_col * mix(1.0, 0.16, night), cirrus * smoothstep(0.03, 0.2, dir.y));
	}

	// ---- cumulus layer with pseudo self-shadowing (lit rim toward the sun)
	if (dir.y > 0.012) {
		vec2 uv = dir.xz / (dir.y + 0.13) * 1.05;
		uv += vec2(TIME * cloud_speed, TIME * cloud_speed * 0.45);
		float f = cloud_field(uv);
		float thr = 1.0 - cloud_cover * 0.82;
		float c = smoothstep(thr, thr + 0.20, f);
		c *= smoothstep(0.012, 0.14, dir.y);

		// density sampled a little toward the sun -> sun-facing side is brighter
		vec2 sun_off = sdir.xz / (sdir.y + 0.35) * 0.085;
		float f_sun = cloud_field(uv + sun_off);
		float f_shade = cloud_field(uv - sun_off * 0.6);
		float thick = clamp((f - f_sun) * 3.6 + 0.55, 0.0, 1.0);
		float under = clamp((f - f_shade) * 2.4, 0.0, 1.0);
		float lit = clamp(0.62 - thick * 0.72 - (1.0 - under) * 0.18 + pow(sd, 5.0) * 0.35, 0.0, 1.0);
		float rim = pow(sd, 6.0) * (1.0 - c) * c * 6.0;

		vec3 c_sh = cloud_shadow * mix(vec3(1.0, 0.86, 0.8), vec3(1.0), 0.35);
		vec3 c_li = cloud_light * mix(vec3(1.0, 0.86, 0.72), vec3(1.0), 0.5);
		c_sh = mix(c_sh, c_sh * vec3(1.0, 0.55, 0.45), sunset * 0.7);
		c_li = mix(c_li, c_li * vec3(1.0, 0.72, 0.5), sunset * 0.75);
		c_sh = mix(c_sh, vec3(0.045, 0.055, 0.09), night);
		c_li = mix(c_li, vec3(0.14, 0.17, 0.26), night);
		vec3 cloud_col = mix(c_sh, c_li, lit) + sun_color * rim * 0.55;
		col = mix(col, cloud_col, c * 0.94);
	}

	// ---- horizon haze + below-horizon ground tone
	vec3 haze = mix(horizon_haze, ground_color, night);
	col = mix(col, haze, pow(1.0 - up, 9.0) * (0.35 + 0.4 * sunset));
	if (dir.y < 0.0) {
		col = mix(col, ground_color * mix(1.0, 0.45, night), clamp(-dir.y * 6.0, 0.0, 1.0));
	}
	COLOR = col;
}
