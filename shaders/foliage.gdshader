shader_type spatial;
render_mode cull_disabled, depth_draw_opaque;
// Alpha-tested leaves, palm fronds and banana leaves with a light tropical breeze.

uniform sampler2D albedo_tex : source_color, filter_linear_mipmap_anisotropic, repeat_disable;
uniform float alpha_scissor = 0.42;
uniform float wind = 0.055;
uniform float rough = 0.86;

varying vec3 wpos;

void vertex() {
	vec3 wp = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
	float sway = sin(TIME * 1.6 + wp.x * 0.22 + wp.z * 0.19) * wind + sin(TIME * 3.1 + wp.z * 0.55) * wind * 0.35;
	VERTEX.x += sway;
	VERTEX.z += sway * 0.6;
	wpos = wp;
}

void fragment() {
	vec4 t = texture(albedo_tex, UV);
	if (t.a < alpha_scissor) {
		discard;
	}
	ALBEDO = t.rgb * COLOR.rgb;
	ROUGHNESS = rough;
	SPECULAR = 0.2;
	BACKLIGHT = vec3(0.22, 0.3, 0.1);
}
