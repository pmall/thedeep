// The pilgrim's dash trail: a sleek painterly ribbon of lavender-parchment ink & light tapering smoothly behind a
// dash, harmonizing with painted-riso instead of blowing out into a bright white box.
shader_type spatial;
render_mode unshaded, blend_mix, cull_disabled, shadows_disabled, depth_draw_never;

#include "res://assets/shaders/lib/palette.gdshaderinc"

uniform vec3 color : source_color = vec3(0.84, 0.78, 0.96);
uniform float energy : hint_range(0.0, 8.0) = 0.95;

void fragment() {
	float v = clamp(UV.y, 0.0, 1.0);
	float u = clamp(UV.x, 0.0, 1.0);
	float life = clamp(COLOR.a, 0.0, 1.0);
	// Taper width smoothly toward the tail so the dash reads as a graceful calligraphy brush stroke!
	float half_w = mix(0.12, 0.5, sqrt(u));
	float across = smoothstep(half_w, 0.0, abs(v - 0.5));
	float core = pow(across, 2.2);
	vec3 accent = srgb_to_linear(biome_accent.rgb);
	vec3 ink = vec3(0.08, 0.06, 0.16);
	vec3 col = mix(mix(ink, accent, 0.55), color * energy, core);
	ALBEDO = col;
	ALPHA = clamp(across * life * life * 0.72, 0.0, 1.0);
}
