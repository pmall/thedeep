using System.Numerics;

namespace TheDeep;

/// <summary>
/// The cone of lit air of one beam (<see cref="ShaftBeam.Volume"/>): its <see cref="Apex"/> at the light, its unit
/// <see cref="Axis"/>, its <see cref="Length"/> along it, the light's cone (<see cref="Tan"/>, the tangent of its half angle) and
/// the halo around it out to <see cref="Spread"/> times that.
/// </summary>
public sealed record BeamVolume(Vector3 Apex, Vector3 Axis, float Length, float Tan, float Spread)
{
    /// <summary>The halo's radius at the beam's end: the widest the lit air gets.</summary>
    public float EndRadius => Length * Tan * Spread;
}
