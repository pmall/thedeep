using System.Linq;
using System.Numerics;
using Xunit;

namespace TheDeep.Tests;

public class BiomeRulesTests
{
    private static readonly BiomePalette Good = new()
    {
        Rock = new Vector3(0.3f, 0.3f, 0.32f),
        Metal = new Vector3(0.6f, 0.64f, 0.7f),
        Rust = new Vector3(0.4f, 0.32f, 0.28f),
        MoltenCool = new Vector3(0.5f, 0.06f, 0.02f),
        Molten = new Vector3(1f, 0.4f, 0.08f),
        MoltenHot = new Vector3(1f, 0.85f, 0.55f),
        Light = [("FogColor", new Vector3(0.2f, 0.18f, 0.17f)), ("LampColor", new Vector3(1f, 0.8f, 0.6f))],
        Key = 2.5f,
        Air = new LayerAir(2f, 60f, 0.35f, 0.8f),
        Fill = 0.5f,
        Shares = [("Frost", 0f), ("Vignette", 0.7f)],
    };

    [Fact]
    public void AirTooThinToStepTheRowsBackIsAProblem()
    {
        var problems = BiomeRules.Problems(Good with { Air = new LayerAir(2f, 60f, 0.35f, 0.15f) }).ToList();
        Assert.NotEmpty(problems);
        Assert.All(problems, p => Assert.Contains("clear step", p));
    }

    [Fact]
    public void AirThatSwallowsTheFarthestRowIsAProblem() =>
        Assert.Contains("lost in the air", Assert.Single(BiomeRules.Problems(Good with { Air = new LayerAir(0f, 40f, 0.5f, 1f) })));

    [Fact]
    public void TheAirIsGodotsDepthFog()
    {
        var air = new LayerAir(5f, 68f, 0.3f, 0.6f);
        Assert.Equal(0f, air.Amount(5f));
        Assert.Equal(0.6f, air.Amount(68f), 4);
        Assert.Equal(0.6f, air.Amount(200f), 4);
        Assert.True(air.Amount(15f) < air.Amount(24f) && air.Amount(24f) < air.Amount(36f));
    }

    [Fact]
    public void LightOnOrOffIsAProblem()
    {
        Assert.Contains("times the fill", Assert.Single(BiomeRules.Problems(Good with { Fill = 0.15f })));
        Assert.Contains("times the fill", Assert.Single(BiomeRules.Problems(Good with { Fill = 1.2f })));
    }

    [Fact]
    public void AKeptPaletteHasNoProblem() => Assert.Empty(BiomeRules.Problems(Good));

    [Fact]
    public void MetalTooCloseToRockInValueIsAProblem()
    {
        string problem = Assert.Single(BiomeRules.Problems(Good with { Metal = new Vector3(0.38f, 0.4f, 0.44f) }));
        Assert.Contains("metal", problem);
    }

    [Fact]
    public void SaturatedRustIsAProblem() => Assert.Single(BiomeRules.Problems(Good with { Rust = new Vector3(0.6f, 0.2f, 0.1f) }));

    [Fact]
    public void MoltenColorsOutOfOrderAreAProblem() => Assert.Single(BiomeRules.Problems(Good with { MoltenHot = new Vector3(0.6f, 0.2f, 0.05f) }));

    [Fact]
    public void MoltenCoolPaleThanMoltenIsAProblem() => Assert.Single(BiomeRules.Problems(Good with { MoltenCool = new Vector3(1f, 0.5f, 0.2f) }));

    [Fact]
    public void LightAsSaturatedAsTheHazardIsAProblemNamingIt()
    {
        BiomePalette washed = Good with { Light = [.. Good.Light, ("HazeColor", new Vector3(0.7f, 0.12f, 0.06f))] };
        Assert.Contains("HazeColor", Assert.Single(BiomeRules.Problems(washed)));
    }

    [Theory]
    [InlineData(1.2f)]
    [InlineData(-0.1f)]
    public void AShareOutsideZeroToOneIsAProblem(float share) => Assert.Single(BiomeRules.Problems(Good with { Shares = [("Frost", share)] }));

    [Fact]
    public void ValueWeighsGreenMostAndChromaIsTheSpreadOfChannels()
    {
        Assert.True(BiomeRules.Value(Vector3.UnitY) > BiomeRules.Value(Vector3.UnitX));
        Assert.Equal(1f, BiomeRules.Value(Vector3.One), 4);
        Assert.Equal(0f, BiomeRules.Chroma(new Vector3(0.4f, 0.4f, 0.4f)));
        Assert.Equal(1f, BiomeRules.Chroma(Vector3.UnitX));
    }
}
