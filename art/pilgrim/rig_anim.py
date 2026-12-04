"""Animation baking engine for the pilgrim: real mocap retargeting + stylization, plus smooth IK/spline choreographed clips.

Two complementary ways to author clips onto skeleton.py:
1. Motion capture (`MocapClip`, `bake_mocap`): imports a real 120 fps CMU BVH file, retargets every bone's world
   rotation delta from the actor's T-pose onto our skeleton, extracts clean root motion onto `Root` (so the game
   matches playback rate to speed with zero foot sliding), finds the tightest loop seam, and applies measured
   stylization (posture offsets like athletic forward sprint lean, plus per-bone angular exaggeration multipliers).
2. Choreographed spline/IK clips (`KeyedClip`, `bake_keyed`): for stylized acrobatic, aerial, ability, and sword
   moves with smooth Hermite splines, two-bone analytical leg IK (planted feet stay locked), whole-body somersaults
   and barrel rolls, and natural follow-through drag down the spine and arms.
"""

import math
import os
from collections.abc import Callable
from dataclasses import dataclass, field, replace
from typing import Literal, Self

import bpy
import skeleton
from bpy_extras import anim_utils
from mathutils import Quaternion, Vector

FPS = 60
"""Baked keyframe rate exported into glTF."""

type Turn = tuple[float, float, float]
"""Pitch (forward+), yaw (left+), roll (tilt left+), in degrees."""

type Place = tuple[float, float]
"""Forward and up position in the side plane, meters."""

type Ease = Literal['smooth', 'stop', 'linear']

ANKLE = skeleton.ANKLE_HEIGHT
HANG = 82.0
"""Degrees the neutral stance lowers the arms from the T-pose."""

PIVOT = 0.14
"""Height above Hips head that whole-body flips/rolls pivot around, meters."""

SIDES = ('Left', 'Right')

SOURCE_OF: dict[str, str] = {
    'Hips': 'Hips',
    'Spine': 'LowerBack',
    'Chest': 'Spine',
    'UpperChest': 'Spine1',
    'Neck': 'Neck1',
    'Head': 'Head',
    **{
        side + ours: side + theirs
        for side in SIDES
        for ours, theirs in (
            ('Shoulder', 'Shoulder'),
            ('UpperArm', 'Arm'),
            ('LowerArm', 'ForeArm'),
            ('Hand', 'Hand'),
            ('UpperLeg', 'UpLeg'),
            ('LowerLeg', 'Leg'),
            ('Foot', 'Foot'),
            ('Toes', 'ToeBase'),
        )
    },
}

LAG: dict[str, float] = {
    'Chest': 0.010,
    'UpperChest': 0.018,
    'Neck': 0.028,
    'Head': 0.044,
    **{
        f'{side}{bone}': lag
        for side in SIDES
        for bone, lag in (
            ('Shoulder', 0.014),
            ('UpperArm', 0.012),
            ('LowerArm', 0.032),
            ('Hand', 0.055),
            ('Toes', 0.025),
        )
    },
}


# ---------------------------------------------------------------------------
# Shared math & Blender action writer
# ---------------------------------------------------------------------------


def turn(t: Turn) -> Quaternion:
    """Rotation of a Turn (roll, then pitch, then yaw)."""
    pitch, yaw, roll = (math.radians(a) for a in t)
    return Quaternion((0.0, 0.0, 1.0), yaw) @ Quaternion((1.0, 0.0, 0.0), pitch) @ Quaternion((0.0, 1.0, 0.0), roll)


def _as_turn(q: Quaternion) -> Turn:
    e = q.to_euler('YXZ')
    return (math.degrees(e.x), math.degrees(e.z), math.degrees(e.y))


def forward(degrees: float) -> Turn:
    """Swing an arm or thigh `degrees` forward from hanging down."""
    return (-degrees, 0.0, 0.0)


def bend(degrees: float) -> Turn:
    """Bend a forearm forward at the elbow by `degrees`."""
    return (-degrees, 0.0, 0.0)


def knee(degrees: float) -> Turn:
    """Bend a shin back at the knee by `degrees`."""
    return (degrees, 0.0, 0.0)


def trunk(lean: float, twist: float = 0.0, roll: float = 0.0) -> dict[str, Turn]:
    """Distribute trunk lean, twist (right shoulder forward+), and lateral tilt smoothly across Spine/Chest/UpperChest."""
    return {
        'Spine': (lean * 0.35, -twist * 0.30, roll * 0.35),
        'Chest': (lean * 0.40, -twist * 0.45, roll * 0.40),
        'UpperChest': (lean * 0.25, -twist * 0.25, roll * 0.25),
    }


def arm(ahead: float, out: float, side: str, twist: float = 0.0) -> Turn:
    """Swing an upper arm `ahead` deg forward, `out` deg out to its side, with optional axial twist."""
    s = 1.0 if side == 'Right' else -1.0
    return (-ahead, twist * s, out * s)


def rest_turns(rig: bpy.types.Object) -> dict[str, Quaternion]:
    """Each bone's rest orientation in armature space."""
    armature = rig.data
    assert isinstance(armature, bpy.types.Armature)
    return {b.name: b.matrix_local.to_quaternion() for b in armature.bones}


def local_turns(rest: dict[str, Quaternion], deltas: dict[str, Quaternion]) -> dict[str, Quaternion]:
    """Convert desired world rotation deltas (from rest) into parent-relative pose bone quaternions."""
    world: dict[str, Quaternion] = {}
    local: dict[str, Quaternion] = {}
    for bone in skeleton.BONES:
        parent_world = world[bone.parent] if bone.parent else Quaternion()
        parent_rest = rest[bone.parent] if bone.parent else Quaternion()
        if bone.name in deltas:
            world[bone.name] = deltas[bone.name] @ rest[bone.name]
            local[bone.name] = rest[bone.name].inverted() @ parent_rest @ parent_world.inverted() @ world[bone.name]
        else:
            world[bone.name] = parent_world @ parent_rest.inverted() @ rest[bone.name]
    return local


def _curve(curve: bpy.types.FCurve, values: list[float]) -> None:
    curve.keyframe_points.add(len(values))
    coords: list[float] = []
    for k, v in enumerate(values):
        coords += (float(k), v)
    curve.keyframe_points.foreach_set('co', coords)
    for point in curve.keyframe_points:
        point.interpolation = 'LINEAR'
    curve.update()


def write_action(
    rig: bpy.types.Object,
    name: str,
    turns: dict[str, list[Quaternion]],
    locations: dict[str, list[Vector]],
) -> bpy.types.Action:
    """Write an Action with quaternion rotation curves and Hips/Root translation curves."""
    action = bpy.data.actions.new(name)
    action.use_fake_user = True
    slot = action.slots.new(id_type='OBJECT', name=rig.name)
    bag = anim_utils.action_ensure_channelbag_for_slot(action, slot)
    for bone, keys in turns.items():
        path = f'pose.bones["{bone}"].rotation_quaternion'
        previous = Quaternion()
        values: list[list[float]] = [[], [], [], []]
        for q in keys:
            if q.dot(previous) < 0.0:
                q = Quaternion((-q.w, -q.x, -q.y, -q.z))
            previous = q
            for i in range(4):
                values[i].append(q[i])
        for i in range(4):
            _curve(bag.fcurves.new(path, index=i, group_name=bone), values[i])
    for bone, offsets in locations.items():
        path = f'pose.bones["{bone}"].location'
        for i in range(3):
            _curve(bag.fcurves.new(path, index=i, group_name=bone), [o[i] for o in offsets])
    return action


# ---------------------------------------------------------------------------
# 1) Motion capture retargeter + stylizer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class MocapClip:
    """A clip retargeted from a CMU BVH capture and artistically stylized.

    - `adjust`: additive posture offsets (pitch, yaw, roll deg) applied hierarchically in world space.
    - `exaggerate`: per-bone angular exaggeration scale around the clip's mean pose (e.g., 1.25 on UpperLeg/LowerLeg
      for a longer, sleeker NieR sprint stride; 0.7 on Head to keep gaze steady).
    - `travel_scale`: multiplier on extracted root-motion speed (keeps feet locked when stride is exaggerated).
    - `hip_offset`: additive (forward, up) meters offset on hips (e.g., slightly lower athletic center of gravity).
    - `speed_scale`: time-scale factor (>1 makes the baked cycle faster and snappier).
    """

    name: str
    source: str
    start: float
    end: float
    cycle: tuple[float, float] | None = None
    airborne: bool = False
    adjust: dict[str, Turn] = field(default_factory=dict)
    exaggerate: dict[str, float] = field(default_factory=dict)
    travel_scale: float = 1.0
    hip_offset: Place = (0.0, 0.0)
    speed_scale: float = 1.0


@dataclass(frozen=True)
class _MocapPose:
    turns: dict[str, Quaternion]
    hips: Vector
    across: Vector
    ankle: float

    def front(self) -> Vector:
        return Vector((-self.across.y, self.across.x, 0.0)).normalized()


class _BVHSource:
    def __init__(self, path: str) -> None:
        self.fps = _frame_rate(path)
        before = set(bpy.data.objects)
        bpy.ops.import_anim.bvh(filepath=path, global_scale=1.0, update_scene_fps=False, update_scene_duration=False)
        imported = [o for o in bpy.data.objects if o not in before]
        assert len(imported) == 1 and imported[0].type == 'ARMATURE', path
        self.rig = imported[0]
        self.tpose = self.at_frame(1.0)
        pose = self.rig.pose
        assert pose is not None
        bones = pose.bones
        self.leg_length = float((bones['LeftUpLeg'].head - bones['LeftFoot'].head).length)
        self.ankle_height = float(bones['LeftFoot'].head.z - bones['LeftToeBase'].head.z)
        action = self.rig.animation_data.action if self.rig.animation_data else None
        last = action.frame_range[1] if action else 2.0
        self.duration = (float(last) - 2.0) / self.fps

    def at(self, seconds: float) -> _MocapPose:
        return self.at_frame(2.0 + seconds * self.fps)

    def at_frame(self, frame: float) -> _MocapPose:
        scene = bpy.context.scene
        assert scene is not None
        whole = math.floor(frame)
        scene.frame_set(whole, subframe=frame - whole)
        pose = self.rig.pose
        assert pose is not None
        world = self.rig.matrix_world
        turns = {ours: (world @ pose.bones[theirs].matrix).to_quaternion() for ours, theirs in SOURCE_OF.items()}
        left, right = (world @ pose.bones[f'{side}UpLeg'].head for side in SIDES)
        ankle = min((world @ pose.bones[f'{side}Foot'].head).z for side in SIDES)
        return _MocapPose(turns, (left + right) / 2.0, right - left, ankle)

    def remove(self) -> None:
        data = self.rig.data
        motion = self.rig.animation_data.action if self.rig.animation_data else None
        bpy.data.objects.remove(self.rig)
        if motion is not None:
            bpy.data.actions.remove(motion)
        if isinstance(data, bpy.types.Armature):
            bpy.data.armatures.remove(data)


def _frame_rate(path: str) -> float:
    with open(path, encoding='ascii') as bvh:
        for line in bvh:
            if line.strip().startswith('Frame Time:'):
                return 1.0 / float(line.split(':')[1])
    raise ValueError(f'{path}: no Frame Time')


def _yaw_to_front(direction: Vector) -> Quaternion:
    return Quaternion((0.0, 0.0, 1.0), -math.atan2(direction.x, -direction.y))


def _heading(source: _BVHSource, start: float, end: float) -> Quaternion:
    travel = source.at(end).hips - source.at(start).hips
    travel.z = 0.0
    if travel.length < 0.2 * source.leg_length:
        return _yaw_to_front(source.at(start).front())
    return _yaw_to_front(travel)


def _pose_distance(a: _MocapPose, b: _MocapPose, units: float) -> float:
    angles = sum(
        a.turns[n].rotation_difference(b.turns[n]).angle
        for n in (
            'Hips',
            'Spine',
            'LeftUpperLeg',
            'RightUpperLeg',
            'LeftLowerLeg',
            'RightLowerLeg',
            'LeftUpperArm',
            'RightUpperArm',
            'LeftLowerArm',
            'RightLowerArm',
        )
    )
    return float(angles + 4.0 * abs(a.hips.z - b.hips.z) / units)


def _loop_span(source: _BVHSource, clip: MocapClip) -> tuple[float, float]:
    if clip.cycle is None:
        return clip.start, clip.end
    units = source.leg_length
    step = 1.0 / source.fps
    shortest, longest = clip.cycle
    best = (math.inf, clip.start, min(clip.start + shortest, clip.end))
    for s in range(-8, 9):
        start = clip.start + 2 * s * step
        if start < 0.0 or start + shortest > clip.end:
            continue
        first, after = source.at(start), source.at(start + 4 * step)
        end = start + shortest
        while end <= min(start + longest, clip.end - 4 * step):
            cost = _pose_distance(first, source.at(end), units) + _pose_distance(
                after, source.at(end + 4 * step), units
            )
            if cost < best[0]:
                best = (cost, start, end)
            end += step
    print(f'  {clip.name}: loop {best[1]:.3f}..{best[2]:.3f} s (mismatch {best[0]:.3f})')
    return best[1], best[2]


def _corrections(adjust: dict[str, Turn]) -> dict[str, Quaternion]:
    out: dict[str, Quaternion] = {}
    for bone in skeleton.BONES:
        parent = out[bone.parent] if bone.parent else Quaternion()
        own = turn(adjust.get(bone.name, (0.0, 0.0, 0.0)))
        out[bone.name] = parent @ own
    return out


def _scale_quaternion_around_mean(keys: list[Quaternion], factor: float) -> list[Quaternion]:
    """Scale each bone's angular deviation around its clip-average orientation by `factor`."""
    if abs(factor - 1.0) < 1e-4 or not keys:
        return keys
    # Compute sign-aligned average quaternion
    ref = keys[0]
    acc = Quaternion((0.0, 0.0, 0.0, 0.0))
    for q in keys:
        qq = q if q.dot(ref) >= 0.0 else Quaternion((-q.w, -q.x, -q.y, -q.z))
        acc.w += qq.w
        acc.x += qq.x
        acc.y += qq.y
        acc.z += qq.z
    mean = acc.normalized()
    out: list[Quaternion] = []
    for q in keys:
        diff = mean.inverted() @ q
        axis, angle = diff.to_axis_angle()
        if angle > math.pi:
            angle -= 2.0 * math.pi
        scaled = Quaternion(axis, angle * factor)
        out.append((mean @ scaled).normalized())
    return out


def _ground_track(hips: list[Vector], looping: bool) -> list[Vector]:
    n = len(hips) - 1
    if looping:
        return [hips[0].lerp(hips[n], k / n) for k in range(n + 1)]
    reach = max(1, round(0.25 * FPS))
    track = []
    for k in range(n + 1):
        window = hips[max(0, k - reach) : min(n, k + reach) + 1]
        mean = sum(window, Vector()) / len(window)
        track.append(Vector((mean.x, mean.y, hips[k].z)))
    return track


def _close_loop(turns: dict[str, list[Quaternion]], hips: list[Vector]) -> None:
    n = len(hips) - 1
    for keys in turns.values():
        error = keys[0] @ keys[n].inverted()
        for k in range(n + 1):
            keys[k] = Quaternion().slerp(error, k / n) @ keys[k]
    error_v = hips[0] - hips[n]
    for k in range(n + 1):
        hips[k] = hips[k] + error_v * (k / n)


def bake_mocap(rig: bpy.types.Object, clip: MocapClip, mocap_root: str) -> bpy.types.Action:
    """Retarget, stylize, and bake `clip` onto `rig`."""
    source = _BVHSource(os.path.join(mocap_root, clip.source))
    clip = replace(clip, end=min(clip.end, source.duration))
    start, end = _loop_span(source, clip)
    heading = _heading(source, start, end)
    upright = _yaw_to_front(source.tpose.front())
    scale = (skeleton.HIP_HEIGHT - skeleton.ANKLE_HEIGHT) / source.leg_length
    baked_dur = (end - start) / max(clip.speed_scale, 0.1)
    frames = max(2, round(baked_dur * FPS))
    poses = [source.at(start + (end - start) * k / frames) for k in range(frames + 1)]

    rest = rest_turns(rig)
    tpose = source.tpose
    tracks = _ground_track([p.hips for p in poses], looping=clip.cycle is not None)
    ankle = source.ankle_height
    ground = min(p.ankle for p in poses) - ankle
    reach = max(p.hips.z - p.ankle for p in poses)

    corrections = _corrections(clip.adjust)
    turns: dict[str, list[Quaternion]] = {b.name: [] for b in skeleton.BONES if b.name in SOURCE_OF}
    hips: list[Vector] = []
    travel: list[Vector] = []
    for k, pose in enumerate(poses):
        deltas = {
            name: corrections[name] @ heading @ pose.turns[name] @ tpose.turns[name].inverted() @ upright.inverted()
            for name in SOURCE_OF
        }
        for name, local in local_turns(rest, deltas).items():
            turns[name].append(local)
        track = tracks[k]
        ground_track = heading @ ((track - tracks[0]) * scale * clip.travel_scale)
        travel.append(Vector((ground_track.x, ground_track.y, 0.0)))
        sway = heading @ ((pose.hips - track) * scale)
        if clip.airborne:
            height = skeleton.ANKLE_HEIGHT + reach * scale
        else:
            height = skeleton.ANKLE_HEIGHT + (pose.hips.z - ground - ankle) * scale
        hips.append(Vector((sway.x, sway.y - clip.hip_offset[0], height - skeleton.HIP_HEIGHT + clip.hip_offset[1])))

    # Apply per-bone angular stylization/exaggeration around each bone's mean pose.
    for bone_name, factor in clip.exaggerate.items():
        if bone_name in turns:
            turns[bone_name] = _scale_quaternion_around_mean(turns[bone_name], factor)

    if clip.cycle is not None:
        _close_loop(turns, hips)
    source.remove()
    speed = travel[-1].length / max(baked_dur, 1e-4)
    print(f'  {clip.name}: {baked_dur:.2f}s, travel {travel[-1].length:.2f}m ({speed:.2f} m/s)')
    locations = {
        'Hips': [rest['Hips'].inverted() @ h for h in hips],
        'Root': [rest['Root'].inverted() @ t for t in travel],
    }
    return write_action(rig, clip.name, turns, locations)


# ---------------------------------------------------------------------------
# 2) Choreographed spline + IK keyer
# ---------------------------------------------------------------------------


@dataclass(frozen=True)
class Pose:
    """One choreographed key pose: bone turns, hip offset, optional IK ankle placements, sole angles, whole-body flip/roll."""

    turns: dict[str, Turn] = field(default_factory=dict)
    hips: Place = (0.0, 0.0)
    feet: dict[str, Place] = field(default_factory=dict)
    soles: dict[str, float] = field(default_factory=dict)
    body: tuple[float, float] = (0.0, 0.0)

    def but(
        self,
        turns: dict[str, Turn] | None = None,
        hips: Place | None = None,
        feet: dict[str, Place] | None = None,
        soles: dict[str, float] | None = None,
        body: tuple[float, float] | None = None,
    ) -> Self:
        return replace(
            self,
            turns={**self.turns, **(turns or {})},
            hips=self.hips if hips is None else hips,
            feet={**self.feet, **(feet or {})},
            soles={**self.soles, **(soles or {})},
            body=self.body if body is None else body,
        )


@dataclass(frozen=True)
class Key:
    at: float
    pose: Pose
    ease: Ease = 'smooth'


@dataclass(frozen=True)
class KeyedClip:
    name: str
    keys: list[Key]
    travel: float = 0.0
    drag: float = 1.0

    @property
    def looping(self) -> bool:
        return self.name.endswith('_loop')


def cycle(
    name: str,
    length: float,
    travel: float,
    pose_at: Callable[[float], Pose],
    samples: int = 16,
    drag: float = 1.0,
) -> KeyedClip:
    keys = [Key(length * k / samples, pose_at(k / samples), 'linear') for k in range(samples + 1)]
    return KeyedClip(name, keys, travel, drag)


def _neutral() -> dict[str, Quaternion]:
    down = {'Left': HANG, 'Right': -HANG}
    neutral: dict[str, Quaternion] = {}
    for bone in skeleton.BONES:
        side = next((s for s in SIDES if bone.name.startswith(s)), None)
        hanging = side is not None and ('Arm' in bone.name or bone.name == f'{side}Hand')
        neutral[bone.name] = turn((0.0, 0.0, down[side])) if side is not None and hanging else Quaternion()
    return neutral


NEUTRAL = _neutral()


def _leg_ik(hips: Vector, ankle: Place, side: str) -> tuple[float, float]:
    upper = skeleton.BY_NAME[f'{side}UpperLeg']
    lower = skeleton.BY_NAME[f'{side}LowerLeg']
    thigh = (Vector(upper.tail) - Vector(upper.head)).length
    shin = (Vector(lower.tail) - Vector(lower.head)).length
    ahead, up = ankle[0] - (-hips.y), ankle[1] - hips.z
    reach = min(math.hypot(ahead, up), thigh + shin - 1e-4)
    toward = math.atan2(ahead, -up)
    at_hip = math.acos(max(-1.0, min(1.0, (thigh * thigh + reach * reach - shin * shin) / (2.0 * thigh * reach))))
    at_knee = math.acos(max(-1.0, min(1.0, (thigh * thigh + shin * shin - reach * reach) / (2.0 * thigh * shin))))
    upper_angle = toward + at_hip
    return upper_angle, upper_angle - (math.pi - at_knee)


def _hips_head(pose: Pose) -> Vector:
    return Vector(skeleton.BY_NAME['Hips'].head) + Vector((0.0, -pose.hips[0], pose.hips[1]))


def _placed_legs(pose: Pose) -> dict[str, Quaternion]:
    world: dict[str, Quaternion] = {}
    for side, ankle in pose.feet.items():
        thigh, shin = _leg_ik(_hips_head(pose), ankle, side)
        world[f'{side}UpperLeg'] = turn((-math.degrees(thigh), 0.0, 0.0))
        world[f'{side}LowerLeg'] = turn((-math.degrees(shin), 0.0, 0.0))
        sole = pose.soles.get(side, 0.0)
        world[f'{side}Foot'] = turn((sole, 0.0, 0.0))
        grounded = ankle[1] < ANKLE + 0.1
        world[f'{side}Toes'] = turn((min(sole, 0.0) if grounded else sole, 0.0, 0.0))
    return world


def _unplaced(pose: Pose, sides: set[str]) -> Pose:
    if not sides & pose.feet.keys():
        return pose
    hips = turn(pose.turns.get('Hips', (0.0, 0.0, 0.0)))
    placed = _placed_legs(pose)
    turns = dict(pose.turns)
    for side in sides & pose.feet.keys():
        chain = [f'{side}UpperLeg', f'{side}LowerLeg', f'{side}Foot', f'{side}Toes']
        parent = hips
        for bone in chain:
            turns[bone] = _as_turn(parent.inverted() @ placed[bone])
            parent = placed[bone]
    keep = {s: a for s, a in pose.feet.items() if s not in sides}
    return replace(pose, turns=turns, feet=keep, soles={s: a for s, a in pose.soles.items() if s in keep})


def _deltas(pose: Pose) -> tuple[dict[str, Quaternion], Vector]:
    flip, roll = (math.radians(a) for a in pose.body)
    spin = Quaternion((0.0, 1.0, 0.0), roll) @ Quaternion((1.0, 0.0, 0.0), flip)
    head = _hips_head(pose)
    middle = head + Vector((0.0, 0.0, PIVOT))
    offset = Vector((0.0, -pose.hips[0], pose.hips[1])) + (middle + spin @ (head - middle)) - head
    world: dict[str, Quaternion] = {}
    for bone in skeleton.HUMANOID_BONES:
        parent = world[bone.parent] @ NEUTRAL[bone.parent].inverted() if bone.parent else Quaternion()
        world[bone.name] = parent @ turn(pose.turns.get(bone.name, (0.0, 0.0, 0.0))) @ NEUTRAL[bone.name]
        if bone.name == 'Hips':
            world[bone.name] = spin @ world[bone.name]
    world.update(_placed_legs(pose))
    return world, offset


class _Channels:
    def __init__(self, clip: KeyedClip) -> None:
        self.loop = clip.looping
        self.length = clip.keys[-1].at
        self.placed = sorted(s for s in SIDES if all(s in k.pose.feet for k in clip.keys))
        poses = [_unplaced(k.pose, set(SIDES) - set(self.placed)) for k in clip.keys]
        self.bones = sorted({b for p in poses for b in p.turns})
        self.times = [k.at for k in clip.keys]
        self.eases = [k.ease for k in clip.keys]
        self.rows = [self._row(p) for p in poses]
        self.slopes = [self._slope(i) for i in range(len(self.rows))]

    def _row(self, pose: Pose) -> list[float]:
        row: list[float] = []
        for bone in self.bones:
            row += pose.turns.get(bone, (0.0, 0.0, 0.0))
        row += pose.hips
        for side in self.placed:
            row += (*pose.feet[side], pose.soles.get(side, 0.0))
        row += pose.body
        return row

    def pose(self, row: list[float]) -> Pose:
        turns = {b: (row[3 * i], row[3 * i + 1], row[3 * i + 2]) for i, b in enumerate(self.bones)}
        at = 3 * len(self.bones)
        hips = (row[at], row[at + 1])
        at += 2
        feet: dict[str, Place] = {}
        soles: dict[str, float] = {}
        for side in self.placed:
            feet[side] = (row[at], row[at + 1])
            soles[side] = row[at + 2]
            at += 3
        return Pose(turns, hips, feet, soles, (row[at], row[at + 1]))

    def _slope(self, i: int) -> list[float]:
        n = len(self.rows)
        width = len(self.rows[0])
        if self.eases[i] == 'stop' or (n < 3 and not self.loop):
            return [0.0] * width
        if i in (0, n - 1):
            if not self.loop:
                return [0.0] * width
            before, after = n - 2, 1
            dt_before, dt_after = self.times[n - 1] - self.times[n - 2], self.times[1] - self.times[0]
        else:
            before, after = i - 1, i + 1
            dt_before, dt_after = self.times[i] - self.times[i - 1], self.times[i + 1] - self.times[i]
        here = self.rows[i]
        slope: list[float] = []
        for c in range(width):
            back = (here[c] - self.rows[before][c]) / max(dt_before, 1e-6)
            ahead = (self.rows[after][c] - here[c]) / max(dt_after, 1e-6)
            if back * ahead <= 0.0:
                slope.append(0.0)
                continue
            m = (back * dt_after + ahead * dt_before) / max(dt_before + dt_after, 1e-6)
            bound = 3.0 * min(abs(back), abs(ahead))
            slope.append(max(-bound, min(bound, m)))
        return slope

    def at(self, seconds: float) -> list[float]:
        if self.loop and self.length > 0.0:
            seconds %= self.length
        seconds = max(0.0, min(self.length, seconds))
        i = max(0, next((k for k, t in enumerate(self.times) if t > seconds), len(self.times)) - 1)
        if i >= len(self.times) - 1:
            return list(self.rows[-1])
        t0, t1 = self.times[i], self.times[i + 1]
        h = max(t1 - t0, 1e-6)
        s = (seconds - t0) / h
        a, b = self.rows[i], self.rows[i + 1]
        if self.eases[i + 1] == 'linear':
            return [p + (q - p) * s for p, q in zip(a, b, strict=True)]
        ma, mb = self.slopes[i], self.slopes[i + 1]
        h00, h10, h01, h11 = 2 * s**3 - 3 * s**2 + 1, s**3 - 2 * s**2 + s, -2 * s**3 + 3 * s**2, s**3 - s**2
        return [h00 * p + h10 * h * u + h01 * q + h11 * h * v for p, q, u, v in zip(a, b, ma, mb, strict=True)]


def _sampled(channels: _Channels, clip: KeyedClip, seconds: float) -> Pose:
    now = channels.pose(channels.at(seconds))
    turns = dict(now.turns)
    late: dict[float, Pose] = {}
    for bone in channels.bones:
        lag = LAG.get(bone, 0.0) * clip.drag
        if lag <= 0.0:
            continue
        if lag not in late:
            late[lag] = channels.pose(channels.at(seconds - lag))
        turns[bone] = late[lag].turns[bone]
    return replace(now, turns=turns)


def bake_keyed(rig: bpy.types.Object, clip: KeyedClip) -> bpy.types.Action:
    """Bake a choreographed spline/IK clip onto `rig` (leaving spring chains free for Godot's simulator)."""
    rest = rest_turns(rig)
    channels = _Channels(clip)
    frames = max(1, round(channels.length * FPS))
    # Only key humanoid bones so SpringBoneSimulator3D owns Hair/Coat/Scarf cleanly with zero conflict!
    turns: dict[str, list[Quaternion]] = {b.name: [] for b in skeleton.HUMANOID_BONES}
    hips: list[Vector] = []
    for k in range(frames + 1):
        deltas, offset = _deltas(_sampled(channels, clip, k / FPS))
        for name, local in local_turns(rest, deltas).items():
            if name in turns:
                turns[name].append(local)
        hips.append(rest['Hips'].inverted() @ offset)
    root = [rest['Root'].inverted() @ Vector((0.0, -clip.travel * k / FPS, 0.0)) for k in range(frames + 1)]
    return write_action(rig, clip.name, turns, {'Hips': hips, 'Root': root})
