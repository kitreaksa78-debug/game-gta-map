shader_type spatial;
render_mode cull_disabled;
// Modern glass curtain-wall towers with lit windows at night.

uniform sampler2D day_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D night_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D nrm_tex : hint_normal, filter_linear_mipmap, repeat_enable;
uniform float night = 0.0;

void fragment() {
	vec2 uv = UV;
	vec3 d = texture(day_tex, uv).rgb;
	vec3 n = texture(night_tex, uv).rgb;
	vec3 tint = COLOR.rgb;
	ALBEDO = mix(d, d * 0.22 + n * 0.45, night) * tint;
	EMISSION = n * night * 1.5 * tint;
	NORMAL_MAP = texture(nrm_tex, uv).rgb;
	NORMAL_MAP_DEPTH = 0.45;
	ROUGHNESS = mix(0.08, 0.34, night);
	METALLIC = 0.35;
	SPECULAR = 0.85;
}
