"""The pilgrim's skeleton: Godot humanoid bones plus multi-bone spring chains for hair, split coat-tails, and scarf.

Rest pose is a T-pose facing -Y (Blender front), left at +X, Z up, meters, feet resting at Z = 0.
Secondary chains (hair locks, coat panels, flowing scarf) are driven in Godot by SpringBoneSimulator3D
with body colliders so they trail and billow dynamically behind every move.
"""

import math
from dataclasses import dataclass

import bpy
from mathutils import Vector

type Vec3 = tuple[float, float, float]


@dataclass(frozen=True)
class Bone:
    """One bone: its parent (None for Root), head and tail positions in meters."""

    name: str
    parent: str | None
    head: Vec3
    tail: Vec3


HIP_HEIGHT = 0.94
"""Height of the hip joints and Hips bone head at rest, meters."""

ANKLE_HEIGHT = 0.088
"""Height of the ankle joint over the sole at rest, meters (includes the boot's slight athletic heel)."""

BALL_HEIGHT = 0.024
"""Height of the ball of the foot over the sole at rest, meters."""

SHOULDER_HEIGHT = 1.39
"""Height of the arm line in the T-pose, meters."""


def _side(name: str, parent: str, head: Vec3, tail: Vec3) -> list[Bone]:
    """Left (+X) and mirrored right (-X) bones."""
    mirror_head = (-head[0], head[1], head[2])
    mirror_tail = (-tail[0], tail[1], tail[2])
    right_parent = parent.replace('Left', 'Right')
    return [
        Bone('Left' + name, parent, head, tail),
        Bone('Right' + name, right_parent, mirror_head, mirror_tail),
    ]


def _chain(prefix: str, parent: str, points: list[Vec3]) -> list[Bone]:
    """A connected chain of bones following `points` (N+1 points -> N bones named prefix1..prefixN)."""
    return [
        Bone(f'{prefix}{i + 1}', parent if i == 0 else f'{prefix}{i}', points[i], points[i + 1])
        for i in range(len(points) - 1)
    ]


def _hair_chains() -> list[Bone]:
    """Five layered hair-lock spring chains hanging gracefully from the crown past the nape and shoulders."""
    specs: list[tuple[str, float, float, float]] = [
        # (name, angle_deg_from_back, radius_base, tip_z)
        ('HairBackC', 0.0, 0.082, 1.38),
        ('HairBackL', 34.0, 0.080, 1.40),
        ('HairBackR', -34.0, 0.080, 1.40),
        ('HairSideL', 74.0, 0.076, 1.44),
        ('HairSideR', -74.0, 0.076, 1.44),
    ]
    bones: list[Bone] = []
    for name, deg, r0, tip_z in specs:
        a = math.radians(deg)
        sx, sy = math.sin(a), math.cos(a)
        z0 = 1.645
        pts: list[Vec3] = []
        for k in range(4):
            t = k / 3.0
            # Gentle rounded bob swell then sleek inward taper toward the nape/shoulders
            r = r0 + 0.016 * math.sin(t * math.pi) + 0.004 * t
            z = z0 + (tip_z - z0) * t
            y_back = 0.014 * t * t
            pts.append((r * sx, r * sy + y_back, z))
        bones.extend(_chain(name, 'Head', pts))
    return bones


def _coat_chains() -> list[Bone]:
    """Four split pilgrim coat-tail chains (back-left, back-right, side-left, side-right) from hip to mid-calf."""
    specs: list[tuple[str, float, float, float, float]] = [
        # (name, angle_deg_from_back, top_radius_x, top_radius_y, hem_z)
        ('CoatBackL', 25.0, 0.105, 0.098, 0.34),
        ('CoatBackR', -25.0, 0.105, 0.098, 0.34),
        ('CoatSideL', 76.0, 0.122, 0.096, 0.48),
        ('CoatSideR', -76.0, 0.122, 0.096, 0.48),
    ]
    bones: list[Bone] = []
    z_top = 0.96
    for name, deg, rx, ry, z_hem in specs:
        a = math.radians(deg)
        sx, sy = math.sin(a), math.cos(a)
        pts: list[Vec3] = []
        for k in range(5):
            t = k / 4.0
            # Sleek tailored A-line drape (subtle flare, close enough to read razor-elegant)
            flare = 1.0 + 0.24 * t + 0.14 * t * t
            z = z_top + (z_hem - z_top) * t
            y_sweep = 0.042 * t * t
            pts.append((rx * flare * sx, ry * flare * sy + y_sweep, z))
        bones.extend(_chain(name, 'Hips', pts))
    return bones


def _scarf_chain() -> list[Bone]:
    """A 6-bone flowing pilgrim scarf/stole hanging naturally down the back-left shoulder at rest."""
    pts: list[Vec3] = [
        (0.052, 0.075, 1.40),
        (0.068, 0.128, 1.30),
        (0.064, 0.172, 1.18),
        (0.054, 0.205, 1.04),
        (0.044, 0.232, 0.90),
        (0.036, 0.252, 0.76),
        (0.030, 0.268, 0.62),
    ]
    return _chain('Scarf', 'UpperChest', pts)


HUMANOID_BONES: list[Bone] = [
    Bone('Root', None, (0.0, 0.0, 0.0), (0.0, -0.15, 0.0)),
    Bone('Hips', 'Root', (0.0, 0.0, HIP_HEIGHT), (0.0, 0.0, 1.05)),
    Bone('Spine', 'Hips', (0.0, 0.0, 1.05), (0.0, 0.0, 1.17)),
    Bone('Chest', 'Spine', (0.0, 0.0, 1.17), (0.0, 0.0, 1.29)),
    Bone('UpperChest', 'Chest', (0.0, 0.0, 1.29), (0.0, 0.0, 1.41)),
    Bone('Neck', 'UpperChest', (0.0, 0.0, 1.41), (0.0, -0.005, 1.50)),
    Bone('Head', 'Neck', (0.0, -0.005, 1.50), (0.0, -0.005, 1.71)),
    *_side('Shoulder', 'UpperChest', (0.03, 0.005, 1.38), (0.155, 0.005, SHOULDER_HEIGHT)),
    *_side('UpperArm', 'LeftShoulder', (0.155, 0.005, SHOULDER_HEIGHT), (0.425, 0.01, SHOULDER_HEIGHT)),
    *_side('LowerArm', 'LeftUpperArm', (0.425, 0.01, SHOULDER_HEIGHT), (0.675, 0.005, SHOULDER_HEIGHT)),
    *_side('Hand', 'LeftLowerArm', (0.675, 0.005, SHOULDER_HEIGHT), (0.765, 0.005, SHOULDER_HEIGHT)),
    # Knee slightly forward (-Y) so leg IK always bends naturally forward.
    *_side('UpperLeg', 'Hips', (0.086, 0.0, HIP_HEIGHT), (0.084, -0.016, 0.51)),
    *_side('LowerLeg', 'LeftUpperLeg', (0.084, -0.016, 0.51), (0.082, 0.008, ANKLE_HEIGHT)),
    *_side('Foot', 'LeftLowerLeg', (0.082, 0.008, ANKLE_HEIGHT), (0.082, -0.125, BALL_HEIGHT)),
    *_side('Toes', 'LeftFoot', (0.082, -0.125, BALL_HEIGHT), (0.082, -0.198, BALL_HEIGHT)),
]

HAIR_CHAINS: tuple[str, ...] = ('HairBackC', 'HairBackL', 'HairBackR', 'HairSideL', 'HairSideR')
COAT_CHAINS: tuple[str, ...] = ('CoatBackL', 'CoatBackR', 'CoatSideL', 'CoatSideR')
SCARF_CHAIN: str = 'Scarf'

BONES: list[Bone] = HUMANOID_BONES + _hair_chains() + _coat_chains() + _scarf_chain()
BY_NAME: dict[str, Bone] = {bone.name: bone for bone in BONES}


def build(name: str) -> bpy.types.Object:
    """Build the armature object in its rest pose, linked to the active scene."""
    data = bpy.data.armatures.new(name)
    rig = bpy.data.objects.new(name, data)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(rig)
    view_layer = bpy.context.view_layer
    assert view_layer is not None
    view_layer.objects.active = rig
    bpy.ops.object.mode_set(mode='EDIT')
    for bone in BONES:
        edit = data.edit_bones.new(bone.name)
        edit.head = Vector(bone.head)
        edit.tail = Vector(bone.tail)
        edit.roll = 0.0
        if bone.parent is not None:
            edit.parent = data.edit_bones[bone.parent]
            edit.use_connect = False
    bpy.ops.object.mode_set(mode='OBJECT')
    return rig
