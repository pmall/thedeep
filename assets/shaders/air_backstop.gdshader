// The back of a room's air (RoomStage): a sheet far behind everything that adds the shafts' lit air (lib/air) where the view
// reaches the void, so a beam shows over the empty dark between the skylines as over any surface. Additive and
// depth-tested: whatever stands in front of it hides it and adds its own air; a skyline blends over it.
shader_type spatial;
render_mode blend_add, unshaded, depth_draw_never, cull_disabled, shadows_disabled, fog_disabled;

#include "res://assets/shaders/lib/noise.gdshaderinc"
#include "res://assets/shaders/lib/palette.gdshaderinc"
#include "res://assets/shaders/lib/water.gdshaderinc"
#include "res://assets/shaders/lib/air.gdshaderinc"

void fragment() {
	ALBEDO = shaft_air((INV_VIEW_MATRIX * vec4(VERTEX, 1.0)).xyz, CAMERA_POSITION_WORLD, TIME);
}
