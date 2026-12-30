shader_type spatial;
render_mode cull_disabled, unshaded;
// Gulf of Thailand ocean: depth tint from the coast mask, layered rolling waves,
// analytic sky reflection + sun glitter path, shoreline foam bands and sparse whitecaps.

uniform sampler2D coast : filter_linear_mipmap, repeat_disable;
uniform sampler2D wnormal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D wnoise : filter_linear_mipmap, repeat_enable;
uniform vec4 bounds = vec4(-15318.0, -14927.0, 15318.0, 14927.0);
uniform vec3 deep_color : source_color = vec3(0.004, 0.085, 0.21);
uniform vec3 mid_color : source_color = vec3(0.008, 0.26, 0.44);
uniform vec3 shallow_color : source_color = vec3(0.03, 0.56, 0.62);
uniform vec3 foam_color : source_color = vec3(0.94, 0.97, 0.97);
uniform vec3 sky_top : source_color = vec3(0.07, 0.27, 0.66);
uniform vec3 sky_horizon : source_color = vec3(0.78, 0.87, 0.95);
uniform vec3 sun_color : source_color = vec3(1.0, 0.88, 0.72);
uniform vec3 sun_dir = vec3(0.3, 0.6, 0.4);
uniform float night = 0.0;
uniform float sunset = 0.0;

varying vec3 wpos;
varying vec3 wview;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	wview = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

vec3 wave_normal(vec2 xz, float detail) {
	vec2 uv1 = xz * 0.030 + vec2(TIME * 0.015, TIME * 0.009);
	vec2 uv2 = xz * 0.085 + vec2(-TIME * 0.024, TIME * 0.018);
	vec2 uv3 = xz * 0.21 + vec2(TIME * 0.041, -TIME * 0.030);
	vec3 n1 = texture(wnormal, uv1).xyz * 2.0 - 1.0;
	vec3 n2 = texture(wnormal, uv2).xyz * 2.0 - 1.0;
	vec3 n3 = texture(wnormal, uv3).xyz * 2.0 - 1.0;
	vec2 slope = n1.xy * 0.95 + n2.xy * 0.62 * detail + n3.xy * 0.30 * detail * detail;
	// world-space normal: x = tangent along +x, z = tangent along +z
	return normalize(vec3(slope.x * 0.75, 1.0, slope.y * 0.75));
}

void fragment() {
	vec2 muv = vec2((wpos.x - bounds.x) / (bounds.z - bounds.x), (wpos.z - bounds.y) / (bounds.w - bounds.y));
	vec3 cm = texture(coast, muv).rgb;
	float shallow = clamp(cm.g, 0.0, 1.0);
	float foam_mask = clamp(cm.b, 0.0, 1.0);

	vec3 to_cam = (INV_VIEW_MATRIX * vec4(0.0, 0.0, 0.0, 1.0)).xyz - wpos;
	float dist = length(to_cam);
	vec3 V = to_cam / max(dist, 0.001);
	float detail = clamp(1.0 - dist / 5200.0, 0.12, 1.0);

	// ---- water surface normal
	vec3 N = wave_normal(wpos.xz, detail);
	// flatten far away so the horizon stays calm and stable
	N = normalize(mix(vec3(0.0, 1.0, 0.0), N, clamp(1.25 - dist / 9000.0, 0.25, 1.0)));

	// ---- sky reflection (analytic) + sun glitter
	float ndv = clamp(dot(N, V), 0.0, 1.0);
	float fres = 0.02 + 0.40 * pow(1.0 - ndv, 5.0);
	vec3 R = reflect(-V, N);
	R.y = abs(R.y);
	float ry = clamp(R.y, 0.0, 1.0);
	vec3 sdir = normalize(sun_dir);
	float rd = max(dot(R, sdir), 0.0);
	vec3 refl_hor = sky_horizon * vec3(0.58, 0.72, 0.90);
	vec3 skyc = mix(refl_hor, sky_top, pow(ry, 0.35));
	skyc += sun_color * (pow(rd, 10.0) * 0.16 * (0.4 + sunset) + pow(rd, 140.0) * 1.3);

	// ---- water body colour by depth (coast mask green = shallow)
	vec3 body = mix(deep_color, mid_color, smoothstep(0.03, 0.42, shallow));
	body = mix(body, shallow_color, smoothstep(0.40, 0.90, shallow));
	body *= 0.9 + 0.22 * smoothstep(0.2, 0.8, shallow);
	// slow caustic-like brightening that moves with the waves
	float nz = texture(wnoise, wpos.xz * 0.040 + vec2(TIME * 0.030, -TIME * 0.020)).r;
	float nz2 = texture(wnoise, wpos.xz * 0.115 - vec2(TIME * 0.035, TIME * 0.045)).r;
	float nz3 = texture(wnoise, wpos.xz * 0.31 + vec2(-TIME * 0.06, TIME * 0.05)).g;
	body += shallow_color * (smoothstep(0.45, 0.95, nz) * 0.35 + 0.12) * (0.35 + shallow * 0.9);
	body *= 0.86 + 0.28 * nz2;

	// ---- combine: body colour seen through the surface + sky reflection
	vec3 col = mix(body, skyc, clamp(fres + 0.04, 0.0, 0.62));

	// ---- sun glitter (sharp sparkle on wave facets)
	float g1 = pow(max(dot(R, sdir), 0.0), 520.0);
	float g2 = pow(max(dot(normalize(vec3(R.x, R.y + 0.06, R.z)), sdir), 0.0), 110.0);
	col += sun_color * (g1 * 2.6 + g2 * 0.14) * mix(1.0, 0.35, night) * (0.45 + 0.55 * sunset);

	// ---- shoreline foam: soft edge + animated parallel wave bands
	float fm = smoothstep(0.40, 0.84, foam_mask * (0.62 + nz * 0.72) + (nz2 - 0.5) * 0.28);
	float band_src = shallow * 26.0 - TIME * 1.35 + nz3 * 5.0 + nz * 5.0;
	float bands = smoothstep(0.80, 0.97, 0.5 + 0.5 * sin(band_src));
	bands *= smoothstep(0.10, 0.30, shallow) * (1.0 - smoothstep(0.62, 0.92, shallow));
	// sparse whitecaps out at sea
	float caps = smoothstep(0.80, 0.96, nz * 0.55 + nz2 * 0.55) * (1.0 - shallow) * 0.28 * (0.4 + detail * 0.6);
	float foam = clamp(fm + bands * 0.6 + caps, 0.0, 0.92);
	vec3 fcol = foam_color * mix(vec3(1.0, 0.97, 0.92), vec3(0.2, 0.24, 0.34), night);
	col = mix(col, fcol, foam);

	// ---- night: deep indigo water, moon path highlight
	col = mix(col, col * vec3(0.20, 0.26, 0.42), night * 0.85);

	ALBEDO = col;
}
