using System;

namespace TheDeep;

/// <summary>
/// A depth layer's one air: how much of the layer's murk veils what stands <c>depth</c> meters behind the play plane, the
/// Environment's depth fog as Godot draws it for a camera at any distance (its start and end are set that far behind the
/// play plane: <c>BiomeProfile.ApplyDepthFog</c>). Every shader that does its own fog mirrors the same curve
/// (assets/shaders/lib/air.gdshaderinc), so all that stands behind the play plane sinks alike into one color.
/// </summary>
public readonly record struct LayerAir(float Begin, float End, float Curve, float Density)
{
    /// <summary>The share of murk, 0–1, over what stands <paramref name="depth"/> meters behind the play plane.</summary>
    public float Amount(float depth)
    {
        float t = Math.Clamp((depth - Begin) / MathF.Max(End - Begin, 1e-4f), 0f, 1f);
        return MathF.Pow(t * t * (3f - 2f * t), Curve) * Density;
    }
}
