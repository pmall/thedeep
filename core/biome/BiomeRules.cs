using System;
using System.Collections.Generic;
using System.Numerics;

namespace TheDeep;

/// <summary>
/// The rules every depth layer's look keeps (`docs/art-direction.md#look`), read from its <see cref="BiomePalette"/>; the room check
/// holds every profile of a world to them. Metal reads apart from rock by value; rust stays muted; the hazards' heat runs from
/// dull to white-hot and is the most saturated color of the layer's light, so color means gameplay; the light is painted, never
/// on or off (<see cref="LightRatio"/>); each row of architecture behind a room is a clear step deeper into the air
/// (<see cref="RowStep"/>); shares stay within 0–1.
/// </summary>
public static class BiomeRules
{
    /// <summary>How much paler metal is than rock at least (<see cref="Value"/>): grippable metal reads at a glance.</summary>
    public const float MetalOverRock = 0.15f;

    /// <summary>The most chroma rust may have (<see cref="Chroma"/>): corrosion is decor, never a signal.</summary>
    public const float RustChroma = 0.25f;

    /// <summary>The most chroma any color of the layer's light may have, as a share of the molten color's: the hazard is what glows.</summary>
    public const float LightShareOfMolten = 0.6f;

    /// <summary>
    /// The range the key light keeps against the fill (<see cref="BiomePalette.Key"/> over <see cref="BiomePalette.Fill"/>):
    /// a face turned from the key stays a shade of its color, never black, and a lit face still stands out from it.
    /// </summary>
    public static readonly (float Least, float Most) LightRatio = (3.5f, 6f);

    /// <summary>
    /// How much more of the murk each row of architecture behind a room takes than the row in front of it at least
    /// (<see cref="BackdropRowSpec.Defaults"/>, <see cref="LayerAir.Amount"/>), and the most the farthest may take: every row
    /// a clear step behind the one in front, none lost (`docs/art-direction.md#midground`).
    /// </summary>
    public const float RowStep = 0.08f;

    public const float FarthestRow = 0.9f;

    /// <summary>Every rule <paramref name="palette"/> breaks, one line each; none when it keeps them all.</summary>
    public static IEnumerable<string> Problems(BiomePalette palette)
    {
        float gap = Value(palette.Metal) - Value(palette.Rock);
        if (gap < MetalOverRock)
        {
            yield return $"metal is only {gap:0.00} paler than rock in value, under {MetalOverRock:0.00}: grip must read at a glance";
        }

        if (Chroma(palette.Rust) > RustChroma)
        {
            yield return $"rust's chroma {Chroma(palette.Rust):0.00} is over {RustChroma:0.00}: corrosion stays muted";
        }

        if (!(Value(palette.MoltenCool) < Value(palette.Molten) && Value(palette.Molten) < Value(palette.MoltenHot)))
        {
            yield return "the molten colors do not run from dull (MoltenCool) through Molten to white-hot (MoltenHot) in value";
        }

        float most = LightShareOfMolten * Chroma(palette.Molten);
        foreach ((string name, Vector3 color) in palette.Light)
        {
            if (Chroma(color) > most)
            {
                yield return $"{name}'s chroma {Chroma(color):0.00} is over {most:0.00} ({LightShareOfMolten:0.0} of the molten color's): only hazards glow saturated";
            }
        }

        float ratio = palette.Fill > 0f ? palette.Key / palette.Fill : float.PositiveInfinity;
        if (ratio < LightRatio.Least || ratio > LightRatio.Most)
        {
            yield return $"the key is {ratio:0.0} times the fill, outside {LightRatio.Least:0.0}–{LightRatio.Most:0.0}: shade is a color, never black, and light still stands out";
        }

        float previous = 0f;
        foreach (BackdropRowSpec row in BackdropRowSpec.Defaults)
        {
            float amount = palette.Air.Amount(row.Depth);
            if (amount - previous < RowStep)
            {
                yield return $"the row {row.Depth:0} m behind takes {amount:0.00} of the murk, not a clear step ({RowStep:0.00}) past the one in front: the air needs more depth";
            }

            previous = amount;
        }

        if (previous > FarthestRow)
        {
            yield return $"the farthest row takes {previous:0.00} of the murk, over {FarthestRow:0.00}: it is lost in the air";
        }

        foreach ((string name, float value) in palette.Shares)
        {
            if (value is < 0f or > 1f)
            {
                yield return $"{name} is {value}, outside 0–1";
            }
        }
    }

    /// <summary>A color's value as the eye weighs it (Rec. 709 weights on its sRGB channels), 0–1.</summary>
    public static float Value(Vector3 srgb) => 0.2126f * srgb.X + 0.7152f * srgb.Y + 0.0722f * srgb.Z;

    /// <summary>How far a color is from grey: its brightest channel less its dimmest, 0–1.</summary>
    public static float Chroma(Vector3 srgb) => MathF.Max(srgb.X, MathF.Max(srgb.Y, srgb.Z)) - MathF.Min(srgb.X, MathF.Min(srgb.Y, srgb.Z));
}
