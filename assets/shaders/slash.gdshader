shader_type spatial;
// The slash a strike's blade leaves (SlashTrail): a crisp calligraphic crescent arc — warm paper-white razor leading
// edge, luminous orchid-magenta inner sweep, and a whisper of deep indigo ink along the inner rim so strikes belong
// directly inside the painted-riso illustration.
render_mode unshaded, blend_mix, cull_disabled, depth_draw_never, shadows_disabled;

#include "res://assets/shaders/lib/palette.gdshaderinc"

uniform vec3 color : source_color = vec3(0.95, 0.92, 0.88);
uniform float edge : hint_range(0.5, 4.0) = 1.6;
uniform float veil : hint_range(0.0, 1.0) = 0.52;
uniform float energy : hint_range(0.0, 4.0) = 1.55;

void fragment() {
	float y = clamp(UV.y, 0.0, 1.0);
	float u = clamp(UV.x, 0.0, 1.0);
	float life = clamp(COLOR.a, 0.0, 1.0);
	float core = smoothstep(0.74, 0.91, y) * (1.0 - smoothstep(0.96, 1.0, y) * 0.55);
	float inner_ink = smoothstep(0.05, 0.22, y) * (1.0 - smoothstep(0.28, 0.48, y));
	float across = max(veil * pow(y, edge), core);
	vec3 accent = srgb_to_linear(biome_accent.rgb);
	vec3 ink = vec3(0.07, 0.05, 0.14);
	vec3 sweep = mix(mix(accent, vec3(0.95, 0.9, 0.86), 0.35), color, smoothstep(0.45, 0.94, y));
	sweep = mix(sweep, ink, inner_ink * 0.38 * (1.0 - u * 0.5));
	ALBEDO = sweep * mix(1.0, energy, core);
	ALPHA = clamp(across * life * sqrt(life), 0.0, 1.0);
}
