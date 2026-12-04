"""Every animation clip for the pilgrim: real CMU mocap stylized for Ori x NieR dynamism, plus choreographed moves.

Real human motion capture (CMU Graphics Lab Motion Capture Database, commercial use allowed with credit):
- `run_loop`: 09_01.bvh (120 fps athletic sprint), stylized with sleek NieR forward lean, extended stride, relaxed
  graceful elbows, and matched root-motion travel so feet plant cleanly at 7 m/s without sliding.
- `rest`: 23_03.bvh (kneeling vigil at a shrine).
- `death`: 90_16.bvh (dramatic weightless collapse).

Choreographed spline/IK clips (all 22 clips expected by PilgrimClips):
- `idle_loop`: poised 3/4 NieR contrapposto breathing stance.
- `jump` & `leap`: arc-scrubbed standing tuck-jump and sweeping wide-stride running leap.
- `land` & `hard_land`: crisp elastic absorption and iconic three-point kneel touchdown.
- `dash` & `air_dash`: low samurai forward surge and streamlined 360-degree aerial corkscrew dart.
- `vault`: fluid parkour one-hand ledge vault (no midair squat).
- `strike_swing`, `strike_second`, `strike_finisher`, `strike_down`, `strike_dash`: choreographed NieR sword dance.
- `grip_loop`, `throw`, `zip`, `swim_loop`, `tread_loop`, `sink_loop`, `rise`, `dive`, `bore`, `hurt`, `relic`.
"""

import math

from rig_anim import ANKLE, Key, KeyedClip, MocapClip, Place, Pose, Turn, arm, bend, cycle, forward, knee, trunk

# ---------------------------------------------------------------------------
# 1) Motion-captured & stylized clips (CMU BVH)
# ---------------------------------------------------------------------------

MOCAP_CLIPS: list[MocapClip] = [
    # Real 120 fps athletic sprint (09_01.bvh, steady full-stride window) stylized into a sleek, leaning NieR sprint!
    MocapClip(
        name='run_loop',
        source='cmu/09_01.bvh',
        start=0.32,
        end=1.20,
        cycle=(0.56, 0.78),
        adjust={
            'Hips': (4.0, 0.0, 0.0),
            'Spine': (8.0, 0.0, 0.0),
            'Chest': (10.0, 0.0, 0.0),
            'UpperChest': (4.0, 0.0, 0.0),
            'Neck': (-10.0, 0.0, 0.0),
            'Head': (-12.0, 0.0, 0.0),
            # Relax stiff jogger elbows into a sleek, flowing athletic arm sweep.
            'LeftUpperArm': (14.0, 0.0, -8.0),
            'RightUpperArm': (14.0, 0.0, 8.0),
            'LeftLowerArm': (26.0, 0.0, 0.0),
            'RightLowerArm': (26.0, 0.0, 0.0),
        },
        exaggerate={
            'LeftUpperLeg': 1.18,
            'RightUpperLeg': 1.18,
            'LeftLowerLeg': 1.08,
            'RightLowerLeg': 1.08,
            'LeftUpperArm': 1.12,
            'RightUpperArm': 1.12,
            'Head': 0.55,
        },
        travel_scale=1.18,
        hip_offset=(0.04, -0.045),
        speed_scale=1.08,
    ),
    # Shrine vigil: down on one knee, head gently bowed.
    MocapClip(
        name='rest',
        source='cmu/23_03.bvh',
        start=0.4,
        end=2.6,
        adjust={'Chest': (4.0, 0.0, 0.0), 'Head': (8.0, 0.0, 0.0)},
    ),
    # Dramatic weightless collapse on death.
    MocapClip(
        name='death',
        source='cmu/90_16.bvh',
        start=3.6,
        end=4.7,
    ),
]


# ---------------------------------------------------------------------------
# 2) Poised NieR contrapposto idle & standing reference
# ---------------------------------------------------------------------------

STAND: Pose = Pose(
    turns={
        'Hips': (2.0, -14.0, -2.5),
        **trunk(4.0, 8.0, 2.0),
        'Neck': (-2.0, 4.0, -1.0),
        'Head': (-2.0, 4.0, 0.0),
        'RightShoulder': (0.0, 0.0, -3.0),
        'RightUpperArm': arm(6.0, 10.0, 'Right', twist=-8.0),
        'RightLowerArm': bend(18.0),
        'RightHand': (-6.0, 0.0, -8.0),
        'LeftShoulder': (0.0, 0.0, 3.0),
        'LeftUpperArm': arm(-6.0, 12.0, 'Left', twist=6.0),
        'LeftLowerArm': bend(14.0),
        'LeftHand': (-4.0, 0.0, 8.0),
    },
    hips=(0.0, -0.025),
    feet={'Right': (0.14, ANKLE), 'Left': (-0.12, ANKLE)},
    soles={'Right': 0.0, 'Left': 0.0},
)
"""Graceful NieR contrapposto stance: slight 3/4 chest poise, soft knees, delicate arm drape."""


def _idle(phase: float) -> Pose:
    """Serene, alive breathing idle (3.2 s cycle): gentle chest rise, soft shoulder sway, delicate wrist poise."""
    s = math.sin(2.0 * math.pi * phase)
    c = math.cos(2.0 * math.pi * phase)
    # Slow secondary weight drift (half-harmonic feel over the breath)
    drift = math.sin(2.0 * math.pi * (phase - 0.15))
    return STAND.but(
        turns={
            'Hips': (2.0 + 0.8 * s, -14.0 + 2.0 * drift, -2.5 + 1.2 * s),
            **trunk(4.0 - 2.2 * s, 8.0 - 2.5 * drift, 2.0 - 0.8 * s),
            'Neck': (-2.0 + 1.0 * s, 4.0 + 1.5 * drift, -1.0),
            'Head': (-2.0 + 1.4 * c, 4.0 + 2.0 * drift, 0.8 * s),
            'RightUpperArm': arm(6.0 + 2.5 * s, 10.0 + 2.0 * s, 'Right', twist=-8.0),
            'RightLowerArm': bend(18.0 + 4.0 * c),
            'LeftUpperArm': arm(-6.0 - 2.0 * s, 12.0 + 2.0 * s, 'Left', twist=6.0),
            'LeftLowerArm': bend(14.0 + 3.5 * c),
        },
        hips=(0.008 * drift, -0.025 + 0.010 * s),
    )


# ---------------------------------------------------------------------------
# 3) Aerial arcs (jump & leap, scrubbed 0..1 by climb), dashes, landings, vault
# ---------------------------------------------------------------------------


def _air(
    lean: float,
    twist: float,
    arms: tuple[Turn, Turn, float, float],
    right: Place,
    left: Place,
    soles: tuple[float, float],
    hips: Place = (0.0, 0.0),
) -> Pose:
    ra, la, re, le = arms
    return Pose(
        turns={
            'Hips': (lean * 0.2, -twist * 0.4, 0.0),
            **trunk(lean, twist),
            'Neck': (-lean * 0.35, twist * 0.2, 0.0),
            'Head': (-lean * 0.35 - 3.0, twist * 0.25, 0.0),
            'RightUpperArm': ra,
            'LeftUpperArm': la,
            'RightLowerArm': bend(re),
            'LeftLowerArm': bend(le),
        },
        hips=hips,
        feet={'Right': right, 'Left': left},
        soles={'Right': soles[0], 'Left': soles[1]},
    )


# Standing jump: balletic upward stretch -> graceful tucked apex -> poised descending reach (never arms straight up!).
JUMP_KEYS = [
    Key(
        0.0,
        _air(
            -4.0,
            -12.0,
            (arm(135.0, 22.0, 'Right'), arm(-25.0, 22.0, 'Left'), 16.0, 28.0),
            (0.06, 0.10),
            (-0.08, 0.14),
            (58.0, 62.0),
        ),
    ),
    Key(
        0.22,
        _air(
            10.0,
            -8.0,
            (arm(85.0, 32.0, 'Right'), arm(-15.0, 28.0, 'Left'), 42.0, 48.0),
            (0.18, 0.46),
            (-0.08, 0.20),
            (45.0, 58.0),
        ),
    ),
    Key(
        0.5,
        _air(
            24.0,
            -6.0,
            (arm(20.0, 38.0, 'Right'), arm(-20.0, 36.0, 'Left'), 68.0, 62.0),
            (0.24, 0.58),
            (0.02, 0.48),
            (42.0, 48.0),
        ),
    ),
    Key(
        0.78,
        _air(
            14.0,
            -10.0,
            (arm(-18.0, 48.0, 'Right'), arm(-35.0, 44.0, 'Left'), 34.0, 38.0),
            (0.20, 0.24),
            (-0.14, 0.36),
            (32.0, 45.0),
        ),
    ),
    Key(
        1.0,
        _air(
            10.0,
            -12.0,
            (arm(-32.0, 56.0, 'Right'), arm(-45.0, 52.0, 'Left'), 24.0, 28.0),
            (0.16, 0.12),
            (-0.18, 0.28),
            (24.0, 42.0),
        ),
    ),
]

# Running leap: iconic Ori x NieR sweeping aerial split-stride!
LEAP_KEYS = [
    Key(
        0.0,
        _air(
            24.0,
            18.0,
            (arm(-55.0, 22.0, 'Right'), arm(82.0, 22.0, 'Left'), 28.0, 42.0),
            (0.32, 0.48),
            (-0.52, 0.18),
            (8.0, 65.0),
        ),
    ),
    Key(
        0.32,
        _air(
            20.0,
            12.0,
            (arm(-48.0, 38.0, 'Right'), arm(72.0, 32.0, 'Left'), 24.0, 32.0),
            (0.56, 0.42),
            (-0.62, 0.34),
            (10.0, 68.0),
        ),
    ),
    Key(
        0.65,
        _air(
            14.0,
            -6.0,
            (arm(-24.0, 48.0, 'Right'), arm(25.0, 44.0, 'Left'), 36.0, 36.0),
            (0.36, 0.34),
            (-0.34, 0.38),
            (18.0, 52.0),
        ),
    ),
    Key(
        1.0,
        _air(
            12.0,
            -10.0,
            (arm(-38.0, 56.0, 'Right'), arm(-15.0, 50.0, 'Left'), 26.0, 30.0),
            (0.28, 0.14),
            (-0.20, 0.30),
            (12.0, 42.0),
        ),
    ),
]

# Ground dash: razor-low samurai horizontal surge with arms swept back like wings!
DASH = Pose(
    turns={
        'Hips': (12.0, -14.0, 0.0),
        **trunk(38.0, 16.0),
        'Neck': (-18.0, 0.0, 0.0),
        'Head': (-20.0, 0.0, 0.0),
        'RightUpperArm': arm(-72.0, 24.0, 'Right'),
        'LeftUpperArm': arm(-62.0, 22.0, 'Left'),
        'RightLowerArm': bend(12.0),
        'LeftLowerArm': bend(16.0),
        'RightHand': (-18.0, 0.0, 0.0),
        'LeftHand': (-18.0, 0.0, 0.0),
    },
    hips=(0.14, -0.26),
    feet={'Right': (0.58, ANKLE + 0.02), 'Left': (-0.60, 0.22)},
    soles={'Right': 0.0, 'Left': 68.0},
)
DASH_RECOVER = DASH.but(
    turns={**trunk(26.0, 8.0), 'Neck': (-12.0, 0.0, 0.0), 'Head': (-14.0, 0.0, 0.0)},
    hips=(0.10, -0.18),
    feet={'Right': (0.48, ANKLE), 'Left': (-0.48, 0.16)},
)

# Air dash: sleek streamlined 360-degree aerial corkscrew dart (scissored legs + swept arms, NOT a stiff plank!).
AIR_DASH = Pose(
    turns={
        **trunk(8.0),
        'Neck': (-22.0, 0.0, 0.0),
        'Head': (-26.0, 0.0, 0.0),
        'RightUpperArm': arm(-36.0, 14.0, 'Right'),
        'LeftUpperArm': arm(-42.0, 14.0, 'Left'),
        'RightLowerArm': bend(12.0),
        'LeftLowerArm': bend(16.0),
        'RightUpperLeg': (-12.0, 0.0, 0.0),
        'LeftUpperLeg': (10.0, 0.0, 0.0),
        'RightLowerLeg': (22.0, 0.0, 0.0),
        'LeftLowerLeg': (36.0, 0.0, 0.0),
        'RightFoot': (55.0, 0.0, 0.0),
        'LeftFoot': (55.0, 0.0, 0.0),
    },
    hips=(0.0, -0.06),
)


def _crouch(depth: float, lean: float, arm_back: float) -> Pose:
    return STAND.but(
        turns={
            'Hips': (8.0, -10.0, 0.0),
            **trunk(lean, 12.0),
            'Neck': (-lean * 0.45, 0.0, 0.0),
            'Head': (-lean * 0.45, 0.0, 0.0),
            'RightUpperArm': arm(-arm_back, 26.0, 'Right'),
            'LeftUpperArm': arm(arm_back * 0.7, 22.0, 'Left'),
            'RightLowerArm': bend(26.0),
            'LeftLowerArm': bend(24.0),
        },
        hips=(0.04, -depth),
        feet={'Right': (0.20, ANKLE), 'Left': (-0.18, ANKLE)},
    )


# Hard landing: iconic three-point NieR kneel-touchdown!
HARD_LAND = STAND.but(
    turns={
        'Hips': (12.0, -14.0, 0.0),
        **trunk(38.0, 22.0),
        'Neck': (-20.0, 0.0, 0.0),
        'Head': (-22.0, 0.0, 0.0),
        'RightUpperArm': arm(-55.0, 32.0, 'Right'),
        'RightLowerArm': bend(18.0),
        'LeftUpperArm': arm(72.0, 12.0, 'Left'),
        'LeftLowerArm': bend(10.0),
        'LeftHand': (42.0, 0.0, 0.0),
    },
    hips=(0.04, -0.50),
    feet={'Right': (-0.22, 0.12), 'Left': (0.36, ANKLE)},
    soles={'Right': 62.0, 'Left': 0.0},
)

# Fluid parkour one-hand ledge vault (completely replaces the awkward frozen chair squat!).
VAULT_PLANT = Pose(
    turns={
        'Hips': (18.0, -18.0, -8.0),
        **trunk(42.0, 24.0),
        'Neck': (-18.0, 0.0, 0.0),
        'Head': (-20.0, 0.0, 0.0),
        'RightUpperArm': arm(48.0, 14.0, 'Right'),
        'RightLowerArm': bend(14.0),
        'LeftUpperArm': arm(-45.0, 36.0, 'Left'),
        'LeftLowerArm': bend(24.0),
    },
    hips=(0.06, -0.14),
    feet={'Right': (0.14, 0.42), 'Left': (-0.34, 0.24)},
    soles={'Right': 30.0, 'Left': 55.0},
)
VAULT_SWEEP = Pose(
    turns={
        'Hips': (10.0, 14.0, 10.0),
        **trunk(32.0, -18.0),
        'Neck': (-14.0, 0.0, 0.0),
        'Head': (-14.0, 0.0, 0.0),
        'RightUpperArm': arm(-32.0, 28.0, 'Right'),
        'RightLowerArm': bend(20.0),
        'LeftUpperArm': arm(42.0, 24.0, 'Left'),
        'LeftLowerArm': bend(30.0),
    },
    hips=(0.12, -0.16),
    feet={'Right': (0.42, ANKLE + 0.04), 'Left': (-0.22, 0.28)},
    soles={'Right': 0.0, 'Left': 45.0},
)


# ---------------------------------------------------------------------------
# 4) Choreographed NieR: Automata sword strikes (scrubbed 0..1 by strike progress)
# ---------------------------------------------------------------------------

COIL = 0.14
CUT = 0.30
THROUGH = 0.50
STRIKE_DRAG = 2.4


def _stance(
    turns: dict[str, Turn],
    hips: Place,
    front: float,
    back: Place,
    back_sole: float = 0.0,
    front_sole: float = 0.0,
) -> Pose:
    return Pose(
        turns=turns,
        hips=hips,
        feet={'Right': (front, ANKLE), 'Left': back},
        soles={'Right': front_sole, 'Left': back_sole},
    )


GUARD = _stance(
    {
        'Hips': (4.0, -18.0, 0.0),
        **trunk(10.0, -12.0),
        'Head': (-8.0, 6.0, 0.0),
        'RightUpperArm': forward(44.0),
        'RightLowerArm': bend(62.0),
        'LeftUpperArm': arm(12.0, 16.0, 'Left'),
        'LeftLowerArm': bend(36.0),
    },
    (0.02, -0.09),
    0.22,
    (-0.20, ANKLE),
)

# Hit 1: Tight back-coil -> explosive lunging overhead-to-low diagonal cleave!
SWING_COIL = _stance(
    {
        'Hips': (2.0, -32.0, 0.0),
        **trunk(-10.0, -48.0),
        'Head': (-6.0, 14.0, 0.0),
        'RightUpperArm': forward(218.0),
        'RightLowerArm': bend(96.0),
        'LeftUpperArm': arm(72.0, 16.0, 'Left'),
        'LeftLowerArm': bend(18.0),
    },
    (0.02, -0.05),
    0.26,
    (-0.22, ANKLE),
)
SWING_CUT = _stance(
    {
        'Hips': (8.0, 18.0, 0.0),
        **trunk(32.0, 44.0),
        'Head': (-20.0, -12.0, 0.0),
        'RightUpperArm': forward(58.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-56.0, 28.0, 'Left'),
        'LeftLowerArm': bend(22.0),
    },
    (0.24, -0.22),
    0.64,
    (-0.34, ANKLE + 0.04),
    45.0,
)
SWING_THROUGH = _stance(
    {
        'Hips': (10.0, 28.0, 0.0),
        **trunk(38.0, 60.0),
        'Head': (-24.0, -16.0, 0.0),
        'RightUpperArm': forward(-48.0),
        'RightLowerArm': bend(10.0),
        'LeftUpperArm': arm(-34.0, 48.0, 'Left'),
        'LeftLowerArm': bend(26.0),
    },
    (0.28, -0.26),
    0.66,
    (-0.36, ANKLE + 0.05),
    48.0,
)
SWING_END = SWING_THROUGH.but(
    turns={**trunk(32.0, 50.0), 'RightUpperArm': forward(-30.0), 'RightLowerArm': bend(22.0)},
    hips=(0.25, -0.23),
)

# Hit 2: Rising reverse crescent cleave into a poised balletic NieR arabesque!
SECOND_COIL = SWING_END.but(
    turns={**trunk(40.0, 64.0), 'RightUpperArm': forward(-66.0), 'RightLowerArm': bend(18.0)},
    hips=(0.24, -0.30),
)
SECOND_CUT = _stance(
    {
        'Hips': (0.0, -6.0, 0.0),
        **trunk(4.0, -14.0),
        'Head': (-12.0, 0.0, 0.0),
        'RightUpperArm': forward(118.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-46.0, 42.0, 'Left'),
        'LeftLowerArm': bend(16.0),
    },
    (0.32, -0.05),
    0.62,
    (-0.42, 0.42),
    54.0,
)
SECOND_THROUGH = _stance(
    {
        'Hips': (-6.0, -18.0, 0.0),
        **trunk(-18.0, -38.0),
        'Neck': (-8.0, 0.0, 0.0),
        'Head': (-16.0, 8.0, 0.0),
        'RightUpperArm': forward(234.0),
        'RightLowerArm': bend(18.0),
        'LeftUpperArm': arm(-64.0, 56.0, 'Left'),
        'LeftLowerArm': bend(12.0),
    },
    (0.34, 0.02),
    0.60,
    (-0.64, 0.72),
    58.0,
    30.0,
)
SECOND_END = SECOND_THROUGH.but(
    turns={**trunk(-12.0, -28.0), 'RightUpperArm': forward(216.0), 'RightLowerArm': bend(32.0)},
    hips=(0.32, 0.0),
    feet={'Left': (-0.54, 0.58)},
)

# Hit 3 (Finisher): Coiled crouch -> full acrobatic forward somersault cleave -> devastating low slam!
FINISHER_COIL = _stance(
    {
        'Hips': (8.0, -16.0, 0.0),
        **trunk(24.0, -22.0),
        'Head': (-24.0, 0.0, 0.0),
        'RightUpperArm': forward(204.0),
        'RightLowerArm': bend(58.0),
        'LeftUpperArm': arm(-44.0, 32.0, 'Left'),
        'LeftLowerArm': bend(28.0),
    },
    (0.30, -0.32),
    0.58,
    (0.0, ANKLE),
)


def _finisher_flip(flip: float, hips: Place, blade_arm: float) -> Pose:
    return Pose(
        turns={
            **trunk(18.0),
            'Head': (6.0, 0.0, 0.0),
            'RightUpperArm': forward(blade_arm),
            'RightLowerArm': bend(0.0),
            'LeftUpperArm': arm(42.0, 32.0, 'Left'),
            'LeftLowerArm': bend(88.0),
            'RightUpperLeg': forward(104.0),
            'LeftUpperLeg': forward(92.0),
            'RightLowerLeg': knee(114.0),
            'LeftLowerLeg': knee(118.0),
            'RightFoot': (44.0, 0.0, 0.0),
            'LeftFoot': (44.0, 0.0, 0.0),
        },
        hips=hips,
        body=(flip, 0.0),
    )


FINISHER_SLAM = _stance(
    {
        'Hips': (12.0, 16.0, 0.0),
        **trunk(44.0, 34.0),
        'Neck': (-16.0, 0.0, 0.0),
        'Head': (-24.0, -10.0, 0.0),
        'RightUpperArm': forward(74.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-74.0, 42.0, 'Left'),
        'LeftLowerArm': bend(12.0),
    },
    (0.34, -0.44),
    0.84,
    (-0.04, 0.12),
    58.0,
)
FINISHER_END = FINISHER_SLAM.but(
    turns={**trunk(38.0, 28.0), 'RightUpperArm': forward(58.0), 'RightLowerArm': bend(10.0)},
    hips=(0.32, -0.41),
)

# Down strike (in air): graceful overhead-to-underfoot diving crescent cleave.
AIR_GUARD = Pose(
    turns={
        **trunk(12.0),
        'RightUpperArm': forward(42.0),
        'RightLowerArm': bend(48.0),
        'LeftUpperArm': arm(10.0, 32.0, 'Left'),
        'LeftLowerArm': bend(28.0),
        'RightUpperLeg': forward(58.0),
        'LeftUpperLeg': forward(34.0),
        'RightLowerLeg': knee(78.0),
        'LeftLowerLeg': knee(68.0),
        'RightFoot': (34.0, 0.0, 0.0),
        'LeftFoot': (34.0, 0.0, 0.0),
    },
)
DOWN_COIL = AIR_GUARD.but(
    turns={
        **trunk(-12.0),
        'Head': (-10.0, 0.0, 0.0),
        'RightUpperArm': forward(212.0),
        'RightLowerArm': bend(78.0),
        'LeftUpperArm': arm(58.0, 32.0, 'Left'),
    },
    body=(-16.0, 0.0),
)
DOWN_CUT = AIR_GUARD.but(
    turns={
        **trunk(22.0),
        'Head': (10.0, 0.0, 0.0),
        'RightUpperArm': forward(34.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-44.0, 42.0, 'Left'),
        'RightUpperLeg': forward(94.0),
        'LeftUpperLeg': forward(78.0),
        'RightLowerLeg': knee(118.0),
        'LeftLowerLeg': knee(112.0),
    },
    body=(46.0, 0.0),
)
DOWN_THROUGH = DOWN_CUT.but(
    turns={'RightUpperArm': forward(-52.0), 'RightLowerArm': bend(10.0), 'LeftUpperArm': arm(-22.0, 50.0, 'Left')},
    body=(58.0, 0.0),
)
DOWN_END = DOWN_THROUGH.but(turns={'RightUpperArm': forward(-30.0), 'RightLowerArm': bend(24.0)}, body=(34.0, 0.0))

# Dash strike: blistering low iaijutsu horizontal draw-cut!
DASH_COIL = _stance(
    {
        'Hips': (8.0, -24.0, 0.0),
        **trunk(24.0, -52.0),
        'Head': (-20.0, 12.0, 0.0),
        'RightUpperArm': forward(-82.0),
        'RightLowerArm': bend(28.0),
        'LeftUpperArm': arm(72.0, 12.0, 'Left'),
        'LeftLowerArm': bend(18.0),
    },
    (0.12, -0.24),
    0.44,
    (-0.46, ANKLE + 0.03),
    42.0,
)
DASH_CUT = _stance(
    {
        'Hips': (10.0, 20.0, 0.0),
        **trunk(36.0, 34.0),
        'Neck': (-10.0, 0.0, 0.0),
        'Head': (-22.0, -10.0, 0.0),
        'RightUpperArm': forward(82.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-68.0, 32.0, 'Left'),
        'LeftLowerArm': bend(10.0),
    },
    (0.32, -0.32),
    0.86,
    (-0.52, 0.14),
    66.0,
)
DASH_THROUGH = DASH_CUT.but(
    turns={**trunk(32.0, 48.0), 'RightUpperArm': forward(122.0), 'RightLowerArm': bend(6.0)},
    hips=(0.34, -0.30),
)


def _strike_clip(name: str, start: Pose, coil: Pose, cut: Pose, through: Pose, end: Pose) -> KeyedClip:
    return KeyedClip(
        name,
        [Key(0.0, start), Key(COIL, coil, 'stop'), Key(CUT, cut), Key(THROUGH, through), Key(1.0, end, 'stop')],
        drag=STRIKE_DRAG,
    )


# ---------------------------------------------------------------------------
# 5) Abilities & moments (Mag-grip, Harpoon, Swim, Drill, Hurt, Relic)
# ---------------------------------------------------------------------------

CRAWL_CYCLE = 0.52
CRAWL_STRIDE = 1.10


def _grip_foot(phase: float) -> Place:
    half = CRAWL_STRIDE * 0.5
    if phase < 0.5:
        return (half - CRAWL_STRIDE * phase / 0.5, ANKLE)
    q = (phase - 0.5) / 0.5
    eased = q * q * (3.0 - 2.0 * q)
    return (-half + CRAWL_STRIDE * eased, ANKLE + 0.18 * math.sin(math.pi * q))


def _grip(phase: float) -> Pose:
    """Agile low-slung metallic wall-run/stalk (sleek predator poise, never hunched)."""
    sw = math.cos(2.0 * math.pi * phase)
    return Pose(
        turns={
            'Hips': (10.0, 10.0 * sw, 0.0),
            **trunk(36.0, -14.0 * sw),
            'Neck': (-16.0, 0.0, 0.0),
            'Head': (-16.0, 0.0, 0.0),
            'RightUpperArm': arm(28.0 - 42.0 * sw, 20.0, 'Right'),
            'RightLowerArm': bend(28.0 + 18.0 * sw),
            'LeftUpperArm': arm(28.0 + 42.0 * sw, 20.0, 'Left'),
            'LeftLowerArm': bend(28.0 - 18.0 * sw),
        },
        hips=(0.08, -0.26 - 0.03 * math.cos(4.0 * math.pi * phase)),
        feet={'Right': _grip_foot(phase), 'Left': _grip_foot((phase + 0.5) % 1.0)},
    )


STROKE_CYCLE = 0.88
STROKE_TRAVEL = 4.5
PULL = 0.55


def _stroke_arm(phase: float) -> tuple[float, float]:
    if phase < PULL:
        q = phase / PULL
        eased = q * q * (3.0 - 2.0 * q)
        return 180.0 - 180.0 * eased, 12.0 + 68.0 * math.sin(math.pi * q)
    q = (phase - PULL) / (1.0 - PULL)
    return -180.0 * q, 18.0 + 82.0 * math.sin(math.pi * q)


def _swim(phase: float) -> Pose:
    right, re = _stroke_arm(phase)
    left, le = _stroke_arm((phase + 0.5) % 1.0)
    left -= 360.0 if phase >= 0.5 else 0.0
    roll = 36.0 * math.sin(2.0 * math.pi * (phase - 0.15))
    breathe = 40.0 * max(0.0, math.sin(2.0 * math.pi * (phase - 0.6))) ** 2
    kick = math.sin(6.0 * math.pi * phase)
    return Pose(
        turns={
            'Hips': (78.0, 0.0, 0.0),
            **trunk(6.0, roll),
            'Neck': (-26.0, -0.3 * roll, 0.0),
            'Head': (-24.0, -breathe, 0.0),
            'RightUpperArm': (-right, 0.0, 14.0),
            'RightLowerArm': bend(re),
            'LeftUpperArm': (-left, 0.0, -14.0),
            'LeftLowerArm': bend(le),
            'RightUpperLeg': (6.0 + 16.0 * kick, 0.0, 0.0),
            'RightLowerLeg': (14.0 + 12.0 * kick, 0.0, 0.0),
            'LeftUpperLeg': (6.0 - 16.0 * kick, 0.0, 0.0),
            'LeftLowerLeg': (14.0 - 12.0 * kick, 0.0, 0.0),
            'RightFoot': (54.0, 0.0, 0.0),
            'LeftFoot': (54.0, 0.0, 0.0),
        },
        hips=(-0.10, -0.02),
    )


def _tread(phase: float) -> Pose:
    a = 2.0 * math.pi * phase
    scull = math.sin(2.0 * a)
    return Pose(
        turns={
            **trunk(8.0, 6.0 * math.sin(a)),
            'Neck': (-6.0, 0.0, 0.0),
            'Head': (-6.0, 0.0, 0.0),
            'RightUpperArm': (-12.0, 0.0, 58.0),
            'RightLowerArm': (-28.0 - 18.0 * scull, 22.0 * scull, 0.0),
            'LeftUpperArm': (-12.0, 0.0, -58.0),
            'LeftLowerArm': (-28.0 - 18.0 * scull, -22.0 * scull, 0.0),
            'RightUpperLeg': (-(32.0 + 18.0 * math.sin(a)), 0.0, 6.0 * math.cos(a)),
            'RightLowerLeg': (66.0 + 22.0 * math.cos(a), 0.0, 0.0),
            'LeftUpperLeg': (-(32.0 - 18.0 * math.sin(a)), 0.0, -6.0 * math.cos(a)),
            'LeftLowerLeg': (66.0 - 22.0 * math.cos(a), 0.0, 0.0),
            'RightFoot': (16.0, 0.0, 0.0),
            'LeftFoot': (16.0, 0.0, 0.0),
        },
        hips=(0.0, 0.03 * math.sin(2.0 * a)),
    )


def _sink(phase: float) -> Pose:
    sw = math.sin(2.0 * math.pi * phase)
    return Pose(
        turns={
            **trunk(-6.0),
            'Head': (-10.0, 0.0, 0.0),
            'RightUpperArm': arm(132.0 + 8.0 * sw, 22.0, 'Right'),
            'LeftUpperArm': arm(124.0 - 8.0 * sw, 22.0, 'Left'),
            'RightLowerArm': bend(24.0 + 6.0 * sw),
            'LeftLowerArm': bend(24.0 - 6.0 * sw),
            'RightFoot': (38.0, 0.0, 0.0),
            'LeftFoot': (38.0, 0.0, 0.0),
        },
    )


RISE_GATHERED = Pose(
    turns={
        **trunk(-6.0),
        'Head': (-18.0, 0.0, 0.0),
        'RightUpperArm': arm(14.0, 155.0, 'Right'),
        'LeftUpperArm': arm(14.0, 155.0, 'Left'),
    }
)
RISE_PUSHED = Pose(
    turns={
        **trunk(-8.0),
        'Head': (-22.0, 0.0, 0.0),
        'RightUpperArm': arm(-12.0, 14.0, 'Right'),
        'LeftUpperArm': arm(-12.0, 14.0, 'Left'),
        'RightUpperLeg': (12.0, 0.0, 0.0),
        'LeftUpperLeg': (-6.0, 0.0, 0.0),
        'RightLowerLeg': (24.0, 0.0, 0.0),
        'LeftLowerLeg': (16.0, 0.0, 0.0),
        'RightFoot': (42.0, 0.0, 0.0),
        'LeftFoot': (42.0, 0.0, 0.0),
    }
)

DIVE = Pose(
    turns={
        'RightUpperArm': forward(178.0),
        'LeftUpperArm': forward(178.0),
        'RightFoot': (60.0, 0.0, 0.0),
        'LeftFoot': (60.0, 0.0, 0.0),
        'Head': (8.0, 0.0, 0.0),
    },
)
BORE = Pose(
    turns={
        **trunk(72.0),
        'Neck': (-30.0, 0.0, 0.0),
        'Head': (-30.0, 0.0, 0.0),
        'RightUpperArm': forward(104.0),
        'LeftUpperArm': forward(104.0),
        'RightUpperLeg': (34.0, 0.0, 0.0),
        'LeftUpperLeg': (44.0, 0.0, 0.0),
        'RightLowerLeg': (20.0, 0.0, 0.0),
        'LeftLowerLeg': (12.0, 0.0, 0.0),
        'RightFoot': (50.0, 0.0, 0.0),
        'LeftFoot': (50.0, 0.0, 0.0),
    },
)

THROW_COCKED = Pose(
    turns={
        **trunk(-10.0, -36.0),
        'Head': (-6.0, 0.0, 0.0),
        'RightUpperArm': forward(206.0),
        'RightLowerArm': bend(94.0),
        'LeftUpperArm': arm(58.0, 18.0, 'Left'),
    },
)
THROW_CAST = Pose(
    turns={
        **trunk(20.0, 32.0),
        'Head': (-10.0, 0.0, 0.0),
        'RightUpperArm': forward(116.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-34.0, 26.0, 'Left'),
    },
)
ZIP = Pose(
    turns={
        **trunk(-6.0, 22.0),
        'Head': (-12.0, 0.0, 0.0),
        'RightUpperArm': forward(132.0),
        'RightLowerArm': bend(0.0),
        'LeftUpperArm': arm(-42.0, 22.0, 'Left'),
        'LeftLowerArm': bend(18.0),
        'RightUpperLeg': (22.0, 0.0, 0.0),
        'LeftUpperLeg': (38.0, 0.0, 0.0),
        'RightLowerLeg': (42.0, 0.0, 0.0),
        'LeftLowerLeg': (26.0, 0.0, 0.0),
        'RightFoot': (42.0, 0.0, 0.0),
        'LeftFoot': (42.0, 0.0, 0.0),
    },
)

RECOIL = Pose(
    turns={
        **trunk(-36.0, -22.0),
        'Hips': (-8.0, 0.0, 0.0),
        'Neck': (-14.0, 0.0, 0.0),
        'Head': (-28.0, 10.0, 0.0),
        'RightUpperArm': arm(88.0, 42.0, 'Right'),
        'RightLowerArm': bend(26.0),
        'LeftUpperArm': arm(72.0, 36.0, 'Left'),
        'LeftLowerArm': bend(34.0),
    },
    hips=(-0.12, -0.10),
    feet={'Right': (0.30, 0.28), 'Left': (-0.22, ANKLE)},
    soles={'Right': 24.0},
)
DOUBLED = Pose(
    turns={
        **trunk(26.0, 10.0),
        'Head': (-10.0, 0.0, 0.0),
        'RightUpperArm': arm(22.0, 16.0, 'Right'),
        'RightLowerArm': bend(48.0),
        'LeftUpperArm': arm(28.0, 16.0, 'Left'),
        'LeftLowerArm': bend(56.0),
    },
    hips=(-0.05, -0.16),
    feet={'Right': (0.16, ANKLE), 'Left': (-0.20, ANKLE)},
)

RELIC = Pose(
    turns={
        'Hips': (-4.0, -10.0, 0.0),
        **trunk(-18.0, 6.0),
        'Neck': (-14.0, 0.0, 0.0),
        'Head': (-24.0, 0.0, 0.0),
        'RightUpperArm': arm(98.0, 38.0, 'Right'),
        'LeftUpperArm': arm(92.0, 38.0, 'Left'),
        'RightLowerArm': bend(16.0),
        'LeftLowerArm': bend(16.0),
    },
    hips=(0.0, 0.02),
    feet={'Right': (0.12, ANKLE), 'Left': (-0.12, ANKLE)},
)

KEYED_CLIPS: list[KeyedClip] = [
    cycle('idle_loop', 3.2, 0.0, _idle, samples=24),
    KeyedClip('jump', JUMP_KEYS),
    KeyedClip('leap', LEAP_KEYS),
    KeyedClip('dash', [Key(0.0, DASH), Key(0.16, DASH_RECOVER), Key(0.30, DASH_RECOVER)]),
    KeyedClip(
        'air_dash',
        [
            Key(0.0, AIR_DASH.but(body=(68.0, 0.0))),
            Key(0.06, AIR_DASH.but(body=(84.0, 130.0))),
            Key(0.16, AIR_DASH.but(body=(84.0, 360.0)), 'stop'),
            Key(0.30, AIR_DASH.but(body=(72.0, 360.0))),
        ],
    ),
    KeyedClip(
        'land',
        [
            Key(0.0, _crouch(0.12, 16.0, 24.0)),
            Key(0.07, _crouch(0.24, 26.0, 36.0), 'stop'),
            Key(0.22, _crouch(0.01, 4.0, 8.0)),
            Key(0.34, STAND, 'stop'),
        ],
    ),
    KeyedClip(
        'hard_land',
        [
            Key(0.0, HARD_LAND.but(hips=(0.02, -0.32))),
            Key(0.06, HARD_LAND, 'stop'),
            Key(0.28, HARD_LAND.but(hips=(0.04, -0.46)), 'stop'),
            Key(0.46, _crouch(0.02, 8.0, 12.0)),
            Key(0.60, STAND, 'stop'),
        ],
    ),
    KeyedClip(
        'vault',
        [
            Key(0.0, STAND),
            Key(0.08, VAULT_PLANT),
            Key(0.22, VAULT_SWEEP),
            Key(0.36, STAND, 'stop'),
        ],
    ),
    _strike_clip('strike_swing', GUARD, SWING_COIL, SWING_CUT, SWING_THROUGH, SWING_END),
    _strike_clip('strike_second', SWING_END, SECOND_COIL, SECOND_CUT, SECOND_THROUGH, SECOND_END),
    KeyedClip(
        'strike_finisher',
        [
            Key(0.0, SECOND_END),
            Key(COIL, FINISHER_COIL, 'stop'),
            Key(0.22, _finisher_flip(110.0, (0.26, 0.32), 178.0)),
            Key(0.32, _finisher_flip(250.0, (0.30, 0.38), 172.0)),
            Key(0.42, FINISHER_SLAM.but(body=(360.0, 0.0), hips=(0.34, -0.30))),
            Key(THROUGH, FINISHER_SLAM.but(body=(360.0, 0.0))),
            Key(1.0, FINISHER_END.but(body=(360.0, 0.0)), 'stop'),
        ],
        drag=STRIKE_DRAG,
    ),
    _strike_clip('strike_down', AIR_GUARD, DOWN_COIL, DOWN_CUT, DOWN_THROUGH, DOWN_END),
    _strike_clip('strike_dash', GUARD, DASH_COIL, DASH_CUT, DASH_THROUGH, DASH_THROUGH),
    cycle('grip_loop', CRAWL_CYCLE, CRAWL_STRIDE / (CRAWL_CYCLE * 0.5), _grip, samples=16),
    cycle('swim_loop', STROKE_CYCLE, STROKE_TRAVEL, _swim, samples=32),
    cycle('tread_loop', 1.4, 0.0, _tread, samples=16),
    cycle('sink_loop', 2.4, 0.0, _sink, samples=8),
    KeyedClip('rise', [Key(0.0, RISE_GATHERED), Key(0.35, RISE_PUSHED)]),
    KeyedClip('dive', [Key(0.0, DIVE)]),
    KeyedClip('bore', [Key(0.0, BORE)]),
    KeyedClip('throw', [Key(0.0, THROW_COCKED), Key(0.12, THROW_COCKED), Key(0.26, THROW_CAST)]),
    KeyedClip('zip', [Key(0.0, ZIP)]),
    KeyedClip(
        'hurt',
        [
            Key(0.0, STAND),
            Key(0.05, RECOIL),
            Key(0.16, RECOIL.but(hips=(-0.14, -0.12))),
            Key(0.30, DOUBLED),
            Key(0.54, STAND, 'stop'),
        ],
    ),
    KeyedClip('relic', [Key(0.0, STAND), Key(0.80, RELIC)]),
]
