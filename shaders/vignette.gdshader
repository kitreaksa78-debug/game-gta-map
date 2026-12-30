shader_type canvas_item;
// Soft cinematic corner vignette for the HUD overlay.

uniform float strength = 0.34;

void fragment() {
	vec2 uv = UV - vec2(0.5);
	float r = length(uv * vec2(1.0, 1.25));
	float v = smoothstep(0.42, 0.92, r) * strength;
	COLOR = vec4(0.0, 0.01, 0.03, v);
}
