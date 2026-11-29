using System.Collections.Generic;
using Godot;

namespace TheDeep;

/// <summary>
/// The lit air of a room's light shafts (<see cref="Room.Shafts"/>): every spot light among them with a
/// light_volumetric_fog_energy above 0 fills its cone with air glowing in the biome's shaft color, that bright
/// (<see cref="ShaftBeam.Volume"/>, from the light down to what it lands on). There is no beam mesh: the cones go
/// to lib/air's global slots and every world material behind the play plane adds the air in front of it, in a layer just
/// behind the play plane (assets/shaders/lib/air.gdshaderinc), so a beam never veils the pilgrim or the play plane's blocks
/// and never cuts a surface along a line. The beam's profile across is its light's own
/// falloff (spot_angle_attenuation), so the beam and the pool it lights agree. Set by the room's stage when the room is built
/// (<see cref="RoomStage.Build"/>); slots it doesn't use are cleared. Visual only.
/// </summary>
public static class ShaftAir
{
    /// <summary>How far past the light's cone the lit air reaches, for the halo around it (the cone's rim at 1 / this across).</summary>
    private const float Spread = 1.6f;

    /// <summary>
    /// Shows the beams of <paramref name="shafts"/> in a room whose view bottoms out at <paramref name="floorY"/>, each landing on
    /// the first of <paramref name="solids"/> it meets (<see cref="ShaftBeam.Reach"/>).
    /// </summary>
    public static void Show(IEnumerable<Light3D> shafts, float floorY, IReadOnlyList<SolidBox> solids)
    {
        int slot = 0;
        foreach (Light3D light in shafts)
        {
            if (light is not SpotLight3D { LightVolumetricFogEnergy: > 0f } spot)
            {
                continue;
            }

            if (slot == ShaftBeam.Slots)
            {
                GD.PushWarning($"{spot.NameText()}: a room shows at most {ShaftBeam.Slots} beams; this one shows none");
                continue;
            }

            Transform3D at = spot.GlobalTransform;
            BeamVolume beam = ShaftBeam.Volume(
                at.Origin.ToCore(), (-at.Basis.Z).ToCore(), Mathf.DegToRad(spot.SpotAngle), spot.SpotRange, floorY, solids, Spread);
            Vector3 apex = beam.Apex.ToGodot(), axis = beam.Axis.ToGodot();
            RenderingServer.GlobalShaderParameterSet(ShaderGlobals.ShaftAirApex[slot], new Vector4(apex.X, apex.Y, apex.Z, beam.Tan));
            RenderingServer.GlobalShaderParameterSet(ShaderGlobals.ShaftAirAxis[slot], new Vector4(axis.X, axis.Y, axis.Z, beam.Length));
            RenderingServer.GlobalShaderParameterSet(
                ShaderGlobals.ShaftAirLook[slot], new Vector4(spot.LightVolumetricFogEnergy, spot.SpotAngleAttenuation, beam.Spread, 0f));
            slot++;
        }

        for (; slot < ShaftBeam.Slots; slot++)
        {
            RenderingServer.GlobalShaderParameterSet(ShaderGlobals.ShaftAirLook[slot], Vector4.Zero);
        }
    }
}
