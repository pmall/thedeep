# Light diagnostic

Why the light reads as an opaque pale curtain that cuts surfaces in two (`docs/roadmap.md#graphic-flaws`), found on the owner's screenshot `captures/2026-11-29_11-47-53.png` (DrownedHall, x 53, painted-riso) and agreed with the owner before any change.

## Method

The DrownedHall `Ledges` photo spot is the owner's camera exactly (55, 3.9, 22). It was rendered in `painted-riso` six times, each run removing one part of the light, and the runs were differenced pixel by pixel:

| Run | Removed | Mean brightness of the frame (0–255) |
| -- | -- | -- |
| base | nothing | 87.6 |
| A | the visible beams (`LightShaft`) | 72.9 |
| B | the shaft spot lights, beams and surface light | 71.9 |
| C | the key light | 54.0 |
| D | the depth fog and the mist | 86.4 |
| E | the drawn look (plain) | the curtain and the cut are still there |

## Findings

### 1. The beam is a flat sheet of added light (the main cause)

`LightShaft` / `ShaftBeam` drew each visible shaft as one flat strip, added over whatever lies behind it: not lit air.

- **A uniform pale wash.** It adds the same light to everything behind its plane, however much air lies between: the backdrop, the racks, the pilgrim. On the `Ledges` frame it covers about half the screen and is **17% of the frame's mean brightness**. Removing it (run A) brings back the dark, crisp hall.
- **The cut.** Every shaft of both worlds (43) leans toward the camera, and the strip followed that lean in depth: in DrownedHall it falls through z −0.5 to +0.6 at the play plane's height, the middle of the 4 m deep blocks. The depth test then split each block along the line where the strip crosses it (its back half washed, its front half not) and the floor into a lit back strip and a dark front strip. The pilgrim, at z = 0, stood behind the strip and was washed too, against the rule that it is the frame's strongest contrast.
- This is why tuning the shafts' energy, rim and shadow blur never touched it: those change the spot light on surfaces, and the curtain is the strip.

### 2. The light is on or off

- The key light is 2.8; the ambient 0.3, times 0.8 under the drawn look (0.24). A face turned from the key gets about **8%** of a lit face's light. Run C: the key is nearly all the light on the play plane.
- **The dark right ends of the left platforms are not the beam**: they stay in runs A and B. They are faces turned from the key (which comes from the upper left), near black for lack of ambient, which reads as a slice cut out of the platform.

### 3. The shafts barely light what they fall on

The spots add **under 1%** to the frame (A against B): on surfaces, a small hard-edged pool on the floor. `spot_angle_attenuation = 2` on every shaft gives a flat top with a steep rim, which the drawn look's bands step into one line. The beam (a fake strip) and the light on surfaces (a weak spot) disagree: a bright beam lands on a floor it barely lights.

### 4. The air is veiled five times

Godot's depth fog, the height mist, the per-material `lib/haze` (added as emission, so it ignores light), `BackdropVeil` and the skylines' own haze, each with its own color and depth falloff. Because `lib/haze` ignores light, the backdrop stays pale lavender with the key light off (run C) while the play plane goes black: the background's value comes from constants, not from the room's light. The fog's own share is small (run D), but together the veils flatten the backdrop into a wash.

### 5. Leftovers

Volumetric fog is off: `light_volumetric_fog_energy` only sets a beam's brightness. The `Tracery` mesh and DrownedHall's comment "seen in the volumetric fog" describe a system that no longer exists.

## The fix: one light model, in order

1. **Beams as lit air.** A beam's air lies in a layer just behind the play plane (z −2 to −4), shaped as its cone seen from the front, and every world material adds the part of that layer in front of it (`lib/air`, fed by `ShaftAir`). The pilgrim and the play plane's blocks stand in front of it and are never veiled; everything behind takes the whole column alike, so the backdrop's rows don't break it into a lattice; a surface reaching through the layer takes it as a soft ramp over 2 m, never a line. Computed in each material, not by reading the depth buffer: no shader reads the screen (`docs/art-direction.md#stable-image`). The air is kept out of Godot's depth fog, so it reaches the eye alike over near and far surfaces.
2. **Beam and pool from one source.** The beam's profile across is the spot's own falloff, and every spot's rim is soft (`spot_angle_attenuation` 1 instead of 2: a bright core fading to its edge, no flat disc with a hard rim), so the beam and the pool it lights agree.
3. **A painted light ratio.** Shade as a color, not black: every layer keeps its key between 3.5 and 6 times its fill (`BiomeRules.LightRatio`); Flooded was 15:1.
4. **One air.** One color per layer (its haze kept darker than its rock: `BiomeProfile.Murk`) and one function of depth and height (Godot's depth fog and mist, `LayerAir`), mirrored by the shaders that fog themselves (the skylines, open water: `lib/air`'s `air_murk`). The rows' second veil, `lib/haze` and the skylines' own haze share are gone; `BiomeRules` keeps each row of architecture a clear step deeper into the air. The shafts' air is kept out of the fog, so it reads alike over near and far surfaces.
