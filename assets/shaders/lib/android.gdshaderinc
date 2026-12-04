// The pilgrim's surfaces, shared by android.gdshader (plain look) and android_toon.gdshader (drawn look,
// ANDROID_TOON defined before include). Supports the baked 1024x1024 painterly atlas (`use_maps = true`, painted by
// art/pilgrim/paint.py: albedo + roughness/AO/emission/ink-line detail) as well as untextured accessories like the
// blade (`use_maps = false`). Zero per-pixel flicker (docs/art-direction.md#stable-image).

#include "res://assets/shaders/lib/noise.gdshaderinc"
#include "res://assets/shaders/lib/surface.gdshaderinc"
#include "res://assets/shaders/lib/look.gdshaderinc"

uniform bool use_maps = false;
uniform sampler2D albedo_map : source_color, filter_linear_mipmap, repeat_disable;
uniform sampler2D detail_map : filter_linear_mipmap, repeat_disable;

uniform vec3 base_color : source_color = vec3(0.12, 0.14, 0.22);
uniform float roughness : hint_range(0.0, 1.0) = 0.65;
uniform float metallic : hint_range(0.0, 1.0) = 0.0;
uniform float clearcoat : hint_range(0.0, 1.0) = 0.0;
uniform float clearcoat_roughness : hint_range(0.0, 1.0) = 0.2;
uniform float rim : hint_range(0.0, 1.0) = 0.0;
uniform float rim_tint : hint_range(0.0, 1.0) = 0.3;
uniform float edge_light : hint_range(0.0, 2.0) = 0.0;
uniform vec3 edge_color : source_color = vec3(0.72, 0.78, 0.9);
uniform float edge_power : hint_range(1.0, 8.0) = 3.0;
uniform float edge_far_power : hint_range(1.0, 8.0) = 3.0;
uniform float edge_far_pixel : hint_range(0.005, 0.2) = 0.04;

group_uniforms glow;
uniform int glow_pattern : hint_enum("None", "Whole", "Mask") = 0;
uniform vec3 glow_color : source_color = vec3(0.84, 0.52, 1.0);
uniform float glow_energy : hint_range(0.0, 16.0) = 1.6;
uniform float pulse : hint_range(0.0, 1.0) = 0.0;
group_uniforms;

#ifdef ANDROID_TOON
#include "res://assets/shaders/lib/palette.gdshaderinc"
#include "res://assets/shaders/lib/dirt.gdshaderinc"
varying vec2 toon_uv;
varying float toon_rough;
varying float toon_height;
varying float toon_ao;
varying vec3 toon_world;
uniform float toon_world_bands : hint_range(0.0, 1.0) = 0.0;
uniform float toon_lift : hint_range(0.0, 0.2) = 0.032;
uniform float toon_dust : hint_range(0.0, 1.0) = 0.55;
uniform float toon_chips : hint_range(0.0, 0.03) = 0.004;
uniform float toon_grain : hint_range(0.0, 0.5) = 0.14;
uniform float toon_grain_size : hint_range(0.005, 0.2) = 0.035;
uniform float toon_edge : hint_range(0.0, 1.0) = 0.0;
uniform float toon_scratch : hint_range(0.0, 2.0) = 0.0;
uniform float toon_ink_body : hint_range(0.0, 1.0) = 0.7;

float toon_noise(vec2 uv) {
	return value_noise2(uv / toon_grain_size) - 0.5;
}
#endif

// White flash when hurt (grace shimmer), 0 to 1.
instance uniform float hurt : hint_range(0.0, 1.0) = 0.0;

void vertex() {
	SURFACE_VERTEX
#ifdef ANDROID_TOON
	toon_height = VERTEX.y;
	toon_world = (MODEL_MATRIX * vec4(VERTEX, 1.0)).xyz;
#endif
}

void fragment() {
	Surface f = SURFACE;

	vec3 albedo = base_color;
	float rough = roughness;
	float metal = metallic;
	float coat = clearcoat;
	float ao = 1.0;
	float mask_glow = 0.0;
	float ink_seam = 0.0;

	if (use_maps) {
		albedo = texture(albedo_map, UV).rgb;
		vec4 det = texture(detail_map, UV);
		rough = det.r;
		ao = det.g;
		mask_glow = det.b;
		ink_seam = det.a;
	}

	float glow = 0.0;
	if (glow_pattern == 1) {
		glow = 1.0;
	} else if (glow_pattern == 2) {
		glow = mask_glow;
	}
	glow *= 1.0 - pulse * (0.5 + 0.5 * sin(TIME * 1.4));

	// Metric surface coordinates for stable paper grain & brushwork (derived from local height/UV).
	vec2 metric_uv = use_maps ? UV * 2.2 : f.uv;

#ifdef ANDROID_TOON
	vec3 silt = srgb_to_linear(biome_silt.rgb);
	vec3 rock = srgb_to_linear(biome_rock.rgb);
	float luma = dot(albedo, vec3(0.2126, 0.7152, 0.0722));
	float dark_part = 1.0 - smoothstep(0.08, 0.34, luma);

	if (toon_world_bands > 0.5 && use_maps) {
		// Harmonize the hand-painted figure with the room's painted-riso pigments and paper while keeping clear
		// painterly value separation even inside deep cast shadows:
		vec3 rock_hue = rock / max(max(rock.r, max(rock.g, rock.b)), 1e-4);
		vec3 harmonized_dark = mix(albedo, albedo * mix(vec3(1.0), rock_hue * 1.18, 0.22) + rock * 0.035, 0.32);
		albedo = mix(albedo, harmonized_dark, dark_part * toon_ink_body);
		// Pale hair, scarf, porcelain & trims share the luminous warm riso-paper tone of the sunlit world.
		vec3 paper = vec3(0.98, 0.94, 0.88);
		vec3 warm_paper = mix(paper, silt, 0.12);
		float pale_part = smoothstep(0.28, 0.62, luma);
		albedo = mix(albedo, albedo * mix(vec3(1.0), warm_paper, 0.35), pale_part);
		// Crisp hand-inked garment seams & hair partings (never double-darkening AO).
		albedo = mix(albedo, look_ink_color.rgb * 1.25, ink_seam * 0.28 * (1.0 - glow));
		// Figure-scale gouache brushwork & gentle boot grounding.
		float px = look_pixel(metric_uv);
		float dab = look_stroke_dab(metric_uv, px, 0.48) * look_brush;
		albedo *= 1.0 + dab * mix(0.18, 0.34, dark_part);
		float foot_wash = 1.0 - smoothstep(0.0, 0.28, toon_height);
		albedo = mix(albedo, mix(look_ink_color.rgb, silt * 0.25, 0.45), foot_wash * 0.25 * look_wash * dark_part);
		// Subtle ink hatching in deep undersides / boot crevices.
		float hatch = look_hatch_lines(metric_uv, 0.785, 0.055, clamp((1.0 - ao) * 0.42 + foot_wash * 0.28, 0.0, 0.42), px);
		albedo = mix(albedo, look_ink_color.rgb * 0.8, hatch * min(look_hatch, 1.0) * 0.34 * (1.0 - glow));
		// Riso paper grain shared with the world.
		albedo *= look_paper(metric_uv, px);
		rough = mix(rough, 0.84, 0.55 * look_brush);
	} else {
		albedo = mix(albedo, look_ink_color.rgb, toon_ink_body * 0.30 * dark_part);
		albedo *= look_paper(metric_uv, look_pixel(metric_uv));
	}
	toon_ao = ao;
#else
	albedo = look_drawn(albedo, metric_uv, 1e3);
#endif

	look_mark_at(metric_uv);
	ALBEDO = mix(mix(albedo, glow_color, glow * 0.45), vec3(1.0), hurt * 0.55);
	ROUGHNESS = rough;
	METALLIC = metal;
	AO = mix(0.66, 1.0, ao);
	CLEARCOAT = coat;
	CLEARCOAT_ROUGHNESS = clearcoat_roughness;
	RIM = rim;
	RIM_TINT = rim_tint;
	EMISSION = glow_color * glow * glow_energy + vec3(0.95, 0.92, 1.0) * hurt * 0.8;

	if (edge_light > 0.0) {
		float facing = clamp(dot(normalize(NORMAL), normalize(VIEW)), 0.0, 1.0);
		float pixel = -VERTEX.z * 2.0 / (PROJECTION_MATRIX[1][1] * VIEWPORT_SIZE.y);
		float tight = mix(edge_power, edge_far_power, smoothstep(edge_far_pixel / 3.0, edge_far_pixel, pixel));
		float edge = pow(1.0 - facing, tight);
#ifdef ANDROID_TOON
		edge = smoothstep(0.3, 0.36, edge + toon_noise(metric_uv) * toon_grain) * toon_edge;
#endif
		EMISSION += edge_color * edge_light * edge;
	}

#ifdef ANDROID_TOON
	METALLIC = 0.0;
	SPECULAR = 0.0;
	CLEARCOAT = 0.0;
	toon_uv = metric_uv;
	toon_rough = rough;
#endif
}
