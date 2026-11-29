using System.Numerics;

namespace TheDeep;

/// <summary>
/// The color of a depth layer's one air (`docs/art-direction.md#midground`): its haze, kept darker than its rock, so all that
/// sinks into it behind the play plane stays darker than the play plane and its silhouette stays the strongest edge in the
/// frame. How much of it veils what (with depth and height) is the layer's <see cref="LayerAir"/>.
/// </summary>
public static class BackdropVeil
{
    /// <summary>The most value the veil may have, as a share of the rock's (<see cref="BiomeRules.Value"/>): a fully veiled
    /// row stays darker than the play plane's rock.</summary>
    public const float UnderRock = 0.75f;

    /// <summary>
    /// The air's color: the layer's <paramref name="haze"/>, dimmed where it would be brighter than
    /// <see cref="UnderRock"/> of its <paramref name="rock"/> (both sRGB, 0–1 a channel).
    /// </summary>
    public static Vector3 Color(Vector3 haze, Vector3 rock)
    {
        float ceiling = UnderRock * BiomeRules.Value(rock);
        float value = BiomeRules.Value(haze);
        return value <= ceiling ? haze : haze * (ceiling / value);
    }
}
