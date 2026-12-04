// The pilgrim in the drawn look (ToonLook): shares the world's stepped painted light bands (lib/look), gently wrapped
// around sculpted cloth, hair, and limbs, with rich cool-indigo painted shadow bounce (modulated by baked 3D AO) so
// the dark coat and flowing ivory scarf/hair read with genuine graphic-novel volume and blend seamlessly into
// painted-riso across every biome without any emissive halo.
shader_type spatial;

#define ANDROID_TOON
#include "res://assets/shaders/lib/android.gdshaderinc"

group_uniforms toon;
uniform float toon_threshold : hint_range(-1.0, 1.0) = 0.1;
uniform float toon_softness : hint_range(0.0, 0.5) = 0.2;
uniform float toon_shade : hint_range(0.0, 1.0) = 0.42;
uniform float toon_gloss : hint_range(0.0, 4.0) = 0.18;
uniform float toon_gloss_smooth : hint_range(0.5, 1.0) = 0.97;
uniform float toon_gloss_rough : hint_range(0.5, 1.0) = 0.86;
uniform float toon_gloss_tint : hint_range(0.0, 1.0) = 0.25;
uniform float toon_rim : hint_range(0.0, 4.0) = 0.0;
uniform float toon_light_cap : hint_range(0.1, 4.0) = 0.85;
group_uniforms;

void light() {
	float rag = toon_noise(toon_uv) * toon_grain;
	if (toon_world_bands > 0.5) {
		float raw_ndl = dot(NORMAL, LIGHT);
		// Gentle painterly wrap around curved hair locks, shoulders, and coat folds; modulated by baked 3D AO.
		float wrapped = clamp((raw_ndl + 0.32) / 1.32, 0.0, 1.0) * mix(0.65, 1.0, toon_ao);
		float ragged = clamp(wrapped + rag * 0.26 * smoothstep(0.0, 0.25, wrapped), 0.0, 1.0);
		float amount = ragged * ATTENUATION;
		float shade_floor = max(look_band_shade, toon_shade * 0.52) * ATTENUATION * mix(0.62, 1.0, toon_ao);
		float banded = max(look_band(amount), shade_floor);
		float drawn = look_mark > 0.0 ? mix(banded, look_marked(amount, look_uv, look_px, 0.35, 0.0), look_mark) : banded;
		vec3 color = LIGHT_COLOR;
		float peak = max(color.r, max(color.g, color.b));
		color *= min(1.0, (toon_light_cap * 1.35) / max(peak * max(drawn, 0.01), 1e-4));
		// Subtle warm-light / cool-indigo shadow split like painted gouache (never muddy black!).
		vec3 shadow_bounce = mix(vec3(1.0), vec3(0.76, 0.78, 1.12), (1.0 - smoothstep(0.15, 0.65, drawn)) * 0.45);
		DIFFUSE_LIGHT += (color * shadow_bounce) / PI * drawn;

		float ndh = dot(NORMAL, normalize(VIEW + LIGHT));
		float gloss = look_band_highlight(ndh, toon_rough, amount);
		vec3 shine = mix(vec3(max(color.r, max(color.g, color.b))), color, toon_gloss_tint);
		SPECULAR_LIGHT += shine * gloss * toon_gloss * look_band_gloss;

		if (toon_rim > 0.0) {
			float behind = smoothstep(-0.1, 0.3, -dot(LIGHT, VIEW));
			float back_rim = smoothstep(0.7, 0.74, 1.0 - dot(NORMAL, VIEW) + rag) * behind * clamp(raw_ndl + 0.5, 0.0, 1.0);
			SPECULAR_LIGHT += color * ATTENUATION * back_rim * toon_rim;
		}
	} else {
		vec3 light = LIGHT_COLOR * ATTENUATION;
		float peak = max(light.r, max(light.g, light.b));
		light *= min(1.0, toon_light_cap / max(peak, 1e-4));
		float ndl = dot(NORMAL, LIGHT);
		float lit = smoothstep(toon_threshold - toon_softness, toon_threshold + toon_softness, ndl + rag) * mix(0.65, 1.0, toon_ao);
		DIFFUSE_LIGHT += light * mix(toon_shade, 1.0, lit) / PI;

		float ndh = dot(NORMAL, normalize(VIEW + LIGHT));
		float at = mix(toon_gloss_smooth, toon_gloss_rough, toon_rough);
		float gloss = smoothstep(at - toon_softness * 0.5, at + toon_softness * 0.5, ndh + rag * 0.15) * lit;
		vec3 shine = mix(vec3(max(light.r, max(light.g, light.b))), light, toon_gloss_tint);
		SPECULAR_LIGHT += shine * gloss * toon_gloss * (1.0 - 0.6 * toon_rough);
	}
}
