using System;
using System.Collections.Generic;
using System.Numerics;

namespace TheDeep;

/// <summary>
/// The visible beam of a room's light shaft (a spot light shining in from above), Godot-free: the cone of lit air it fills
/// (<see cref="Volume"/>), from the light down to the first solid it lands on (<see cref="Reach"/>). Each surface's material
/// adds the cone's air, seen from the front in a layer just behind the play plane, by how much of that layer lies in front
/// of it (assets/shaders/lib/air.gdshaderinc).
/// </summary>
public static class ShaftBeam
{
    /// <summary>The most beams a room shows at once (lib/air's slots).</summary>
    public const int Slots = 4;

    /// <summary>
    /// The cone of a beam from <paramref name="origin"/> along <paramref name="direction"/>, its light's cone
    /// <paramref name="halfAngle"/> wide (radians), with a halo out to <paramref name="spread"/> times it, as long as
    /// <see cref="Reach"/> says over <paramref name="solids"/>.
    /// </summary>
    public static BeamVolume Volume(
        Vector3 origin, Vector3 direction, float halfAngle, float range, float floorY, IReadOnlyList<SolidBox> solids, float spread)
    {
        Vector3 axis = Vector3.Normalize(direction);
        return new BeamVolume(origin, axis, Reach(origin, axis, range, floorY, solids), MathF.Tan(halfAngle), spread);
    }

    /// <summary>
    /// How far along its axis (meters) a beam from <paramref name="origin"/> along <paramref name="direction"/> falls before it meets
    /// one of <paramref name="solids"/> or sinks under <paramref name="floorY"/> (the bottom of the room's view), at most
    /// <paramref name="range"/>. A solid stops the beam from its back face toward the camera, as the room's dressing and dark
    /// foreground carry it on in front: a beam passing behind a solid goes on, one crossing in front of it lands there. A solid the
    /// light starts inside doesn't stop it.
    /// </summary>
    public static float Reach(Vector3 origin, Vector3 direction, float range, float floorY, IReadOnlyList<SolidBox> solids)
    {
        Vector3 axis = Vector3.Normalize(direction);
        float reach = axis.Y < 0f && origin.Y > floorY ? MathF.Min(range, (floorY - origin.Y) / axis.Y) : range;
        foreach (SolidBox solid in solids)
        {
            var box = new SolidBox(solid.Min, new Vector3(solid.Max.X, solid.Max.Y, float.PositiveInfinity));
            if (box.Contains(origin))
            {
                continue;
            }

            if (Enters(origin, axis, box) is float t && t < reach)
            {
                reach = t;
            }
        }

        return reach;
    }

    private static float? Enters(Vector3 o, Vector3 d, SolidBox box)
    {
        (float nearX, float farX) = Slab(o.X, d.X, box.Min.X, box.Max.X);
        (float nearY, float farY) = Slab(o.Y, d.Y, box.Min.Y, box.Max.Y);
        (float nearZ, float farZ) = Slab(o.Z, d.Z, box.Min.Z, box.Max.Z);
        float near = MathF.Max(nearX, MathF.Max(nearY, nearZ)), far = MathF.Min(farX, MathF.Min(farY, farZ));
        return near <= far && near > 0f ? near : null;
    }
    private static (float Near, float Far) Slab(float o, float d, float min, float max)
    {
        if (MathF.Abs(d) < 1e-6f)
        {
            return o >= min && o <= max ? (float.NegativeInfinity, float.PositiveInfinity) : (float.PositiveInfinity, float.NegativeInfinity);
        }

        float a = (min - o) / d, b = (max - o) / d;
        return a < b ? (a, b) : (b, a);
    }
}
