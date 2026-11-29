using System;
using System.Numerics;
using Xunit;

namespace TheDeep.Tests;

public class ShaftBeamTests
{
    private static readonly Vector3 Down = -Vector3.UnitY;

    [Fact]
    public void ABeamFallsOntoTheFirstSolidUnderIt()
    {
        SolidBox[] solids =
        {
            SolidBox.Around(new Vector3(0f, 0f, 0f), new Vector3(10f, 2f, 4f)), // a floor, top at 1
            SolidBox.Around(new Vector3(0f, -10f, 0f), new Vector3(10f, 2f, 4f)), // a floor under it
        };
        Assert.Equal(19f, ShaftBeam.Reach(new Vector3(0f, 20f, 0f), Down, 80f, -50f, solids), 3);
    }

    [Fact]
    public void ItPassesBehindASolidButNotInFrontOfIt()
    {
        SolidBox[] ceiling = { SolidBox.Around(new Vector3(0f, 10f, 0f), new Vector3(10f, 2f, 4f)) };
        Assert.Equal(80f, ShaftBeam.Reach(new Vector3(0f, 20f, -5f), Down, 80f, -100f, ceiling), 3); // behind its back face
        Assert.Equal(9f, ShaftBeam.Reach(new Vector3(0f, 20f, 6f), Down, 80f, -100f, ceiling), 3); // in front: the solid runs toward the camera
    }

    [Fact]
    public void ItEndsUnderTheRoomsViewAndIgnoresTheSlabItShinesFrom()
    {
        SolidBox[] slab = { SolidBox.Around(new Vector3(0f, 20f, 0f), new Vector3(4f, 4f, 4f)) };
        Assert.Equal(25f, ShaftBeam.Reach(new Vector3(0f, 20f, 0f), Down, 80f, -5f, slab), 3);
    }

    [Fact]
    public void ALeaningBeamMeasuresItsLengthAlongItsAxis()
    {
        var direction = new Vector3(0f, -1f, 1f);
        BeamVolume beam = ShaftBeam.Volume(new Vector3(0f, 10f, -6f), direction, 0.1f, 80f, 0f, [], 1.6f);
        Assert.Equal(10f * MathF.Sqrt(2f), beam.Length, 3);
        Assert.Equal(1f, beam.Axis.Length(), 4);
    }

    [Fact]
    public void TheHaloWidensWithTheCone()
    {
        BeamVolume beam = ShaftBeam.Volume(Vector3.Zero, Down, MathF.PI / 18f, 30f, -100f, [], 1.5f);
        Assert.Equal(30f * MathF.Tan(MathF.PI / 18f) * 1.5f, beam.EndRadius, 3);
    }
}
