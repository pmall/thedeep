// The lit air of the room's light shafts (ShaftAir), as each surface sees it. A beam's air lies in one layer just behind
// the play plane (AIR_FRONT to AIR_BACK), its shape the shaft's cone seen from the front: wherever its light stands, a beam
// reads as one column falling through the room. What stands in front of the layer (the pilgrim, the play plane's blocks) is
// never veiled; what stands behind it takes the whole column, all alike; a surface reaching through the layer takes it
// over the layer's depth, a soft ramp and never a line. Every material behind the play plane adds it, so a beam needs no
// mesh and no pass reading the screen (docs/art-direction.md#stable-image).
// Across a beam, the light is its spot's own falloff (spot_angle_attenuation, the curve the light throws on surfaces), so a
// beam and the pool it lights are one light, inside a fainter halo, with a few broad, still bands of brighter air; along
// it, it eases in below the light, dims with distance and fades out over its last meters; it dies just under a water
// surface. Smooth math only: the one motion is a slow breath.
// Needs lib/palette and lib/water. Usage, in a lit shader at the end of fragment(), before UNDERWATER: `AIR`;
// an unshaded or unfogged one adds `shaft_air(world, CAMERA_POSITION_WORLD, TIME)` to its color.
// Every name here starts with air_: a shader's own uniform of the same name (a material's `rim`) would take a local's place.

#ifndef AIR_INCLUDED
#define AIR_INCLUDED

// Up to four shafts, set per room by ShaftAir: apex (xyz, w the tangent of the light's half angle), axis (xyz unit, w the
// beam's length), look (x its power, 0 for no shaft; y its spot_angle_attenuation; z how far past the cone its halo reaches).
global uniform vec4 shaft_air_apex_0;
global uniform vec4 shaft_air_axis_0;
global uniform vec4 shaft_air_look_0;
global uniform vec4 shaft_air_apex_1;
global uniform vec4 shaft_air_axis_1;
global uniform vec4 shaft_air_look_1;
global uniform vec4 shaft_air_apex_2;
global uniform vec4 shaft_air_axis_2;
global uniform vec4 shaft_air_look_2;
global uniform vec4 shaft_air_apex_3;
global uniform vec4 shaft_air_axis_3;
global uniform vec4 shaft_air_look_3;
global uniform vec4 biome_shaft;
// The room's depth fog and mist as the Environment draws them (BiomeProfile): begin, end, curve, density; the mist's top
// and density per meter.
global uniform vec4 air_fog;
global uniform vec2 air_mist;

// The layer of lit air (Z, meters): it begins behind the play plane's blocks and is whole at AIR_BACK, in front of the
// rooms' back walls.
const float AIR_FRONT = -2.0;
const float AIR_BACK = -4.0;
// Brightness of a beam's core seen through the whole layer, per unit of power.
const float AIR_STRENGTH = 0.035;
// Brightness of the halo around the cone, against its core.
const float AIR_HALO = 0.12;
// How fast a beam dims down its length (1 at the light, 1 / (1 + this) at its end).
const float AIR_FALLOFF = 0.8;
// Meters below the light over which a beam eases in, and over which it fades out at its end.
const float AIR_EASE_IN = 5.0;
const float AIR_FADE_OUT = 3.0;
// Meters under a water surface over which a beam dies out.
const float AIR_WATER_FADE = 0.35;
// Depth of the broad bands across a beam, and the period (seconds) and depth of its slow breath.
const float AIR_BANDS = 0.22;
const float AIR_BREATH = 0.06;
const float AIR_BREATH_PERIOD = 9.0;
// The least of a surface's color the fog may keep before the air stops being brought out of it (AIR).
const float AIR_FOG_KEEP_MIN = 0.15;

// One shaft's light in the air at `q` (a point of the layer), in units of its power: its cone seen from the front.
float air_one(vec2 air_q, vec4 air_apex_cone, vec4 air_axis_reach, vec4 air_look, float air_time) {
	vec2 air_flat_axis = air_axis_reach.xy;
	float air_lean = length(air_flat_axis);
	if (air_lean < 1e-3) {
		return 0.0;
	}
	air_flat_axis /= air_lean;
	float air_cone = air_apex_cone.w;
	float air_reach = air_axis_reach.w;
	float air_spread = air_look.z;
	vec2 air_rel = air_q - air_apex_cone.xy;
	// How far down the beam (meters along its axis) and how far off it, across.
	float air_s = dot(air_rel, air_flat_axis) / air_lean;
	if (air_s <= 0.0) {
		return 0.0;
	}
	float air_off = dot(air_rel, vec2(-air_flat_axis.y, air_flat_axis.x));
	float air_radius = max(air_s * air_cone, 0.05);
	float air_c = abs(air_off) / air_radius;
	// Across: the spot's own falloff inside its cone (Godot's: 1 - rim^attenuation), the halo fading out at its edge.
	float air_cos_angle = inversesqrt(1.0 + air_c * air_c * air_cone * air_cone);
	float air_cos_rim = inversesqrt(1.0 + air_cone * air_cone);
	float air_rim = clamp((1.0 - air_cos_angle) / (1.0 - air_cos_rim), 0.0, 1.0);
	float air_edge = max(1.0 - (air_c / air_spread) * (air_c / air_spread), 0.0);
	float air_across = 1.0 - pow(air_rim, air_look.y) + AIR_HALO * exp(-1.6 * air_c * air_c) * air_edge * air_edge;
	// Broad bands of brighter air, a few per beam, drifting across by a hair over a minute.
	float air_x = air_off / (air_radius * air_spread);
	float air_drift = air_time * 0.015;
	air_across *= 1.0 + AIR_BANDS * sin(air_x * 5.3 + 1.7 + air_drift) * sin(air_x * 2.9 - 0.6 - air_drift * 0.7);
	// Along: eased in below the light, dimming with distance, faded out over its last meters.
	float air_along = smoothstep(0.0, AIR_EASE_IN, air_s) / (1.0 + AIR_FALLOFF * air_s / air_reach);
	air_along *= 1.0 - smoothstep(max(air_reach - AIR_FADE_OUT, 0.0), air_reach, air_s);
	// A slow breath, each shaft on its own phase (where its light is).
	float air_pulse = 1.0 + AIR_BREATH * sin(air_time * TAU / AIR_BREATH_PERIOD + air_apex_cone.x * 0.37 + air_apex_cone.y * 0.11);
	return air_across * air_along * air_pulse * air_look.x;
}

// The light (linear) the shafts' air adds in front of the surface at world point `p` seen from `eye`, at `time` (TIME).
vec3 shaft_air(vec3 air_p, vec3 air_eye, float air_time) {
	// How much of the layer lies in front of the surface: none in front of it, all behind it.
	float air_share = clamp((AIR_FRONT - air_p.z) / (AIR_FRONT - AIR_BACK), 0.0, 1.0);
	if (air_share <= 0.0) {
		return vec3(0.0);
	}
	// Where the view crosses the layer (its middle, or the surface itself inside it).
	vec3 air_to = air_p - air_eye;
	float air_mid = max(0.5 * (AIR_FRONT + AIR_BACK), air_p.z);
	vec3 air_q = air_eye + air_to * clamp((air_mid - air_eye.z) / min(air_to.z, -1e-4), 0.0, 1.0);
	float air = 0.0;
	if (shaft_air_look_0.x > 0.0) {
		air += air_one(air_q.xy, shaft_air_apex_0, shaft_air_axis_0, shaft_air_look_0, air_time);
	}
	if (shaft_air_look_1.x > 0.0) {
		air += air_one(air_q.xy, shaft_air_apex_1, shaft_air_axis_1, shaft_air_look_1, air_time);
	}
	if (shaft_air_look_2.x > 0.0) {
		air += air_one(air_q.xy, shaft_air_apex_2, shaft_air_axis_2, shaft_air_look_2, air_time);
	}
	if (shaft_air_look_3.x > 0.0) {
		air += air_one(air_q.xy, shaft_air_apex_3, shaft_air_axis_3, shaft_air_look_3, air_time);
	}
	// Lit air only: the beam dies just under the water surface where the layer crosses the water.
	float air_over_water = smoothstep(water_area.x - 0.5, water_area.x, air_q.x) * (1.0 - smoothstep(water_area.z, water_area.z + 0.5, air_q.x))
			* smoothstep(water_area.y - 0.5, water_area.y, air_q.z);
	float air_in_air = 1.0 - air_over_water * smoothstep(0.0, AIR_WATER_FADE, water_level - air_q.y);
	return srgb_to_linear(biome_shaft.rgb) * air * air_share * air_in_air * AIR_STRENGTH;
}

// The share of a surface's color the Environment's fog keeps at world point `p`, `dist` meters from the eye: Godot's own
// depth and height fog, so a lit surface's air can be brought out of it (AIR).
float air_fog_keep(vec3 air_p, float air_dist) {
	float air_depth_fog = pow(smoothstep(air_fog.x, air_fog.y, air_dist), air_fog.z) * air_fog.w;
	float air_low = abs(air_mist.y) >= 0.0001 ? 1.0 - exp(min(0.0, (air_p.y - air_mist.x) * air_mist.y)) : 0.0;
	return 1.0 - max(air_depth_fog, air_low);
}

// How much of the layer's one air (biome_haze, its murk) veils the point `p` seen `dist` meters away: what the Environment's
// fog gives a fogged surface there, for the shaders that fog themselves (the skylines, the open water).
float air_murk(vec3 air_p, float air_dist) {
	return 1.0 - air_fog_keep(air_p, air_dist);
}

// The shafts' air for a lit surface: added to its emission, which the Environment's fog then veils as it veils the surface;
// divided by what the fog keeps, so the air in front of every surface reaches the eye alike, near or far.
#define AIR \
	{ \
		vec3 air_p = (INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz; \
		EMISSION += shaft_air(air_p, CAMERA_POSITION_WORLD, TIME) / max(air_fog_keep(air_p, length(VERTEX)), AIR_FOG_KEEP_MIN); \
	}

#endif
