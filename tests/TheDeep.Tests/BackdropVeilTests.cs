using System.Numerics;
using Xunit;

namespace TheDeep.Tests;

public class BackdropVeilTests
{
    [Theory]
    [InlineData(0.15f, 0.125f, 0.11f, 0.145f)] // a haze brighter than the dark basalt's share
    [InlineData(0.29f, 0.32f, 0.42f, 0.5f)] // a haze well under pale rock
    [InlineData(0.9f, 0.9f, 0.95f, 0.4f)] // a white haze
    public void TheVeilIsTheHazeNeverBrighterThanTheRock(float r, float g, float b, float rock)
    {
        var fog = new Vector3(r, g, b);
        Vector3 veil = BackdropVeil.Color(fog, new Vector3(rock));
        Assert.True(BiomeRules.Value(veil) <= BackdropVeil.UnderRock * rock + 1e-4f);
        // The fog's own hue, only dimmed.
        Assert.True(Vector3.Distance(Vector3.Normalize(fog), Vector3.Normalize(veil)) < 1e-3f);
    }

    [Fact]
    public void AHazeDarkerThanTheCapIsLeftAsItIs()
    {
        var fog = new Vector3(0.05f, 0.06f, 0.08f);
        const float rock = 0.5f;
        Assert.True(BiomeRules.Value(fog) <= BackdropVeil.UnderRock * rock);
        Assert.Equal(fog, BackdropVeil.Color(fog, new Vector3(rock)));
    }
}
