shader_type spatial;
render_mode cull_disabled;
// Gulf of Thailand ocean: depth tint from coast mask, scrolling waves, animated shoreline foam.

uniform sampler2D coast : filter_linear_mipmap, repeat_disable;
uniform sampler2D wnormal : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D wnoise : filter_linear_mipmap, repeat_enable;
uniform vec4 bounds = vec4(-15318.0, -14927.0, 15318.0, 14927.0);
uniform vec3 deep_color : source_color = vec3(0.012, 0.10, 0.20);
uniform vec3 shallow_color : source_color = vec3(0.045, 0.40, 0.44);
uniform vec3 sky_tint : source_color = vec3(0.62, 0.78, 0.92);
uniform vec3 foam_color : source_color = vec3(0.93, 0.97, 0.97);
uniform float night = 0.0;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 muv = vec2((wpos.x - bounds.x) / (bounds.z - bounds.x), (wpos.z - bounds.y) / (bounds.w - bounds.y));
	vec3 cm = texture(coast, muv).rgb;
	float shallow = cm.g;
	float foam_mask = cm.b;

	vec2 uv1 = wpos.xz * 0.032 + vec2(TIME * 0.012, TIME * 0.008);
	vec2 uv2 = wpos.xz * 0.10 + vec2(-TIME * 0.020, TIME * 0.015);
	vec3 n1 = texture(wnormal, uv1).rgb;
	vec3 n2 = texture(wnormal, uv2).rgb;
	vec3 nm = normalize(vec3((n1.xy + n2.xy - 1.0) * 1.7, 1.0));

	vec3 base = mix(deep_color, shallow_color, smoothstep(0.04, 0.85, shallow));
	float glint = pow(max(n1.x, 0.0), 5.0) * 0.22;
	base += vec3(0.05, 0.07, 0.07) * glint;

	float nz = texture(wnoise, wpos.xz * 0.045 + vec2(TIME * 0.035, -TIME * 0.022)).r;
	float nz2 = texture(wnoise, wpos.xz * 0.11 - vec2(TIME * 0.03, TIME * 0.04)).r;
	float fm = smoothstep(0.42, 0.86, foam_mask * (0.62 + nz * 0.75) + (nz2 - 0.5) * 0.25);
	float fres = pow(1.0 - clamp(dot(NORMAL, VIEW), 0.0, 1.0), 4.0);

	ALBEDO = mix(base, sky_tint * mix(1.0, 0.25, night), clamp(fres * 0.58 + shallow * 0.12, 0.0, 0.7));
	ALBEDO = mix(ALBEDO, foam_color * mix(1.0, 0.35, night), clamp(fm, 0.0, 0.82));
	NORMAL_MAP = nm;
	NORMAL_MAP_DEPTH = 0.7;
	ROUGHNESS = mix(0.07, 0.34, fm);
	METALLIC = 0.04;
	SPECULAR = 0.72;
}
