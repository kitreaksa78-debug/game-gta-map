shader_type spatial;
render_mode cull_disabled;
// Terrain blends sand / grass / rock by vertex colour weights (R,G,B) and forest factor (A).
// Macro noise breaks up repetition, grass gets a warmer tropical tone.

uniform sampler2D sand_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D grass_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D rock_tex : source_color, filter_linear_mipmap_anisotropic, repeat_enable;
uniform sampler2D forest_tex : source_color, filter_linear_mipmap, repeat_enable;
uniform sampler2D noise_tex : filter_linear_mipmap, repeat_enable;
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

	vec3 c_sand = texture(sand_tex, uv).rgb * vec3(1.05, 0.99, 0.90);
	vec3 c_grass = texture(grass_tex, uv).rgb;
	vec3 g2 = texture(grass_tex, uv * 0.27 + vec2(0.41, 0.17)).rgb;
	c_grass = mix(c_grass, c_grass * g2 * 2.1, 0.55);
	c_grass *= vec3(1.14, 1.06, 0.86);
	vec3 c_rock = texture(rock_tex, uv * 0.7 + vec2(0.37, 0.11)).rgb;
	vec3 col = (c_sand * w.r + c_grass * w.g + c_rock * w.b) / tw;

	// macro variation: large soft patches + finer mottling, keeps big fields from looking flat
	float m1 = texture(noise_tex, uv * 0.006 + vec2(0.21, 0.63)).r;
	float m2 = texture(noise_tex, uv * 0.019 + vec2(0.53, 0.29)).g;

	// forest floor: two scales so hills show jungle canopy patches, not one flat green
	vec3 forest = texture(forest_tex, uv * 0.55).rgb;
	vec3 forest2 = texture(forest_tex, uv * 0.21 + vec2(0.37, 0.59)).rgb;
	forest = mix(forest, forest * forest2 * 2.0, 0.5);
	forest *= 0.82 + 0.36 * m1;
	forest = mix(forest, forest * vec3(1.22, 1.14, 0.78), smoothstep(0.55, 0.88, m2) * 0.45);
	col = mix(col, forest * vec3(0.86, 0.94, 0.74), clamp(COLOR.a, 0.0, 1.0) * 0.80);
	float macro = clamp(m1 * 0.6 + m2 * 0.4, 0.0, 1.0);
	col *= mix(0.70, 1.20, macro);
	col = mix(col, col * vec3(1.10, 1.02, 0.82), smoothstep(0.52, 0.88, m1) * 0.55);
	// fine grain so open ground never looks like flat paint
	col *= 0.93 + 0.14 * texture(noise_tex, uv * 0.045).b;

	// cheap darkening on steep rock faces (view-space normal vs. world up)
	vec3 up_view = normalize((VIEW_MATRIX * vec4(0.0, 1.0, 0.0, 0.0)).xyz);
	float steep = 1.0 - clamp(dot(normalize(NORMAL), up_view), 0.0, 1.0);
	col *= 1.0 - steep * 0.25;

	ALBEDO = col;
	vec3 nm = (texture(sand_nrm, uv).rgb * w.r + texture(grass_nrm, uv).rgb * w.g + texture(rock_nrm, uv * 0.7).rgb * w.b) / tw;
	NORMAL_MAP = normalize(nm);
	NORMAL_MAP_DEPTH = 0.6;
	ROUGHNESS = 0.94;
	SPECULAR = 0.2;
}
