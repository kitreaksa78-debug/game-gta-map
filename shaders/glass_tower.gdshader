shader_type spatial;
render_mode cull_disabled, specular_schlick_ggx;
// Modern glass curtain-wall towers: analytic sky + sun reflection on the panes,
// mullion/spandrel frame from the texture layout, warm lit windows at night.

uniform sampler2D day_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D night_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D nrm_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float night = 0.0;
uniform float sunset = 0.0;
uniform vec3 sky_top : source_color = vec3(0.07, 0.27, 0.66);
uniform vec3 sky_horizon : source_color = vec3(0.78, 0.87, 0.95);
uniform vec3 sun_color : source_color = vec3(1.0, 0.86, 0.62);
uniform vec3 sun_dir = vec3(0.3, 0.6, 0.4);
uniform vec3 glass_tint : source_color = vec3(0.62, 0.78, 0.92);
uniform vec3 frame_color : source_color = vec3(0.20, 0.23, 0.27);

float hash21(vec2 p) {
	p = fract(p * vec2(123.34, 456.21));
	p += dot(p, p + 45.32);
	return fract(p.x * p.y);
}

void fragment() {
	vec2 uv = UV;
	vec3 d = texture(day_tex, uv).rgb;
	vec3 n = texture(night_tex, uv).rgb;
	vec3 nm = texture(nrm_tex, uv).rgb;

	// world-space view vector and perturbed normal
	vec3 vw = normalize((INV_VIEW_MATRIX * vec4(-VIEW, 0.0)).xyz);
	vec3 nw = normalize((INV_VIEW_MATRIX * vec4(NORMAL, 0.0)).xyz);
	vec3 R = reflect(-vw, nw);
	R.y = abs(R.y) * 0.92 + 0.04;
	float ry = clamp(R.y, 0.0, 1.0);
	vec3 sdir = normalize(sun_dir);
	float rd = max(dot(normalize(R), sdir), 0.0);

	vec3 skyc = mix(sky_horizon, sky_top, pow(ry, 0.55));
	skyc += sun_color * (pow(rd, 6.0) * 0.20 * (0.5 + sunset) + pow(rd, 120.0) * 2.6);

	// texture layout: 2x2 panes per tile, mullions at x<12 / y<14, spandrel band y>=212 (of 256)
	vec2 px = fract(uv) * 512.0;
	float mull = max(step(mod(px.x, 256.0), 12.0), step(mod(px.y, 256.0), 14.0));
	float spand = step(212.0, mod(px.y, 256.0));
	vec2 pid = floor(px / 256.0);
	float pv = hash21(pid + floor(uv) * 3.7);

	float fres = pow(1.0 - clamp(dot(normalize((VIEW_MATRIX * vec4(nw, 0.0)).xyz), VIEW), 0.0, 1.0), 3.0);
	vec3 pane = skyc * glass_tint * (0.80 + 0.34 * pv);
	pane = mix(pane, pane * 1.18 + vec3(0.03), fres * 0.55);
	pane = mix(pane, d * (0.75 + 0.5 * pv), 0.22);

	vec3 frame = frame_color * (0.85 + 0.35 * nm.b);
	vec3 col = mix(pane * COLOR.rgb, frame * COLOR.rgb, max(mull, spand * 0.9));

	// night: dark glass, lit rooms glow
	float lit = clamp(max(n.r, max(n.g, n.b)) * 1.6, 0.0, 1.0);
	vec3 night_col = col * 0.10 + pane * 0.04;
	col = mix(col, night_col, night * 0.92);

	ALBEDO = col;
	EMISSION = n * night * 2.2 * COLOR.rgb + sun_color * pow(rd, 240.0) * 1.6 * (1.0 - night) * (1.0 - max(mull, spand));
	NORMAL_MAP = nm;
	NORMAL_MAP_DEPTH = 0.35;
	ROUGHNESS = mix(0.10, 0.30, night);
	METALLIC = 0.30 * (1.0 - max(mull, spand)) + 0.05;
	SPECULAR = 0.7;
}
