shader_type spatial;
render_mode cull_disabled;
// Terrain blends sand / grass / rock by vertex colour weights (R,G,B) and forest factor (A).

uniform sampler2D sand_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D sand_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D grass_nrm : hint_normal, filter_linear_mipmap, repeat_enable;
uniform sampler2D rock_nrm : hint_normal, filter_linear_mipmap, repeat_enable;

varying vec3 wpos;

void vertex() {
	wpos = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
}

void fragment() {
	vec2 uv = UV;
	vec3 w = max(vec3(COLOR.r, COLOR.g, COLOR.b), vec3(0.0001));
	float tw = w.r + w.g + w.b;

	vec3 c_sand = texture(sand_tex, uv).rgb;
	vec3 c_grass = texture(grass_tex, uv).rgb;
	vec3 c_rock = texture(rock_tex, uv * 0.7 + vec2(0.37, 0.11)).rgb;
	vec3 col = (c_sand * w.r + c_grass * w.g + c_rock * w.b) / tw;

	vec3 forest = texture(forest_tex, uv * 0.55).rgb;
	col = mix(col, forest * vec3(0.82, 0.9, 0.72), clamp(COLOR.a, 0.0, 1.0) * 0.82);

	float macro = texture(grass_tex, uv * 0.045 + vec2(0.21, 0.63)).g;
	col *= mix(0.86, 1.1, macro);

	ALBEDO = col;
	vec3 nm = (texture(sand_nrm, uv).rgb * w.r + texture(grass_nrm, uv).rgb * w.g + texture(rock_nrm, uv * 0.7).rgb * w.b) / tw;
	NORMAL_MAP = normalize(nm);
	NORMAL_MAP_DEPTH = 0.55;
	ROUGHNESS = 0.93;
	SPECULAR = 0.22;
}
