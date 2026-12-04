# The Deep

A 2.5D side-scrolling metroidvania, made with Godot .NET (C#), about an android pilgrim descending toward a planet's core. The game is built by a coding agent; the owner plays it and gives feedback.

## Play

Requires Godot .NET and the .NET SDK (`instructions/toolchain.md`). Build once after cloning, then launch:

```bash
dotnet build TheDeep.sln
godot --path . -- --new --look painted-riso
```

Use `godot --path . -- --look painted-riso` to resume from the last shrine. Other launch options and controls: `instructions/testing.md#playtest`.

### Jump straight into each biome (all abilities unlocked)

- **Flooded** (drowned cathedral, mist, light shafts, water):
  `godot --path . -- --room DrownedHall --abilities all --look painted-riso`
- **Frozen** (ice galleries, frost, high contrast):
  `godot --path . -- --room Coldstacks --abilities all --look painted-riso`
- **Volcanic** (basalt, molten slag, ember light):
  `godot --path . -- --room Slag --abilities all --look painted-riso`
- **Core** (turning orrery rings, molten glass, deep glow):
  `godot --path . -- --room Orrery --abilities all --look painted-riso`
- **Brine** (sea-green iced sea-wall, from the sequel test world):
  `godot --path . -- --world sequel --room Quay --abilities all --look painted-riso`

## Docs

- **What the game is:** [docs/vision.md](docs/vision.md).
- **Where it stands, and the plan:** [docs/roadmap.md](docs/roadmap.md).
- **How the work is done:** [AGENTS.md](AGENTS.md), the instructions every agent session follows, with its parts in [instructions/](instructions/); the shared understanding of the project is in [docs/](docs/).
