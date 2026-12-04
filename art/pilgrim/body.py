"""The pilgrim's sculpted body (docs/art-direction.md#character): a graceful NieR-inspired android pilgrim built from zero.

Every part is sculpted into one unified, smoothly-skinned mesh with clean non-overlapping UV regions in a single
1024x1024 painterly atlas (painted by paint.py), so the whole character renders in a single draw call with baked
ambient occlusion, hand-inked creases, gouache brushwork, and seamless inverted-hull ink outlines:
- Continuous smoothly-skinned torso, slender arms with flared gothic cuffs and sculpted hands, continuous legs in
  knee-high heeled pilgrim boots.
- Sculpted porcelain head with tapered chin, sleek indigo blindfold with a fine orchid-magenta optical slit, and
  14 individual tapered silver-ivory hair locks (5 flowing back/side chains on spring bones).
- High flared standing collar, scalloped shoulder mantle with orchid pilgrim clasp, waist sash, 4 thick beveled split
  coat-tails on 4-bone spring chains, and a long trailing parchment-ivory pilgrim scarf on a 6-bone spring chain.
"""

import math
from collections.abc import Callable
from dataclasses import dataclass

import bmesh
import bpy
import skeleton
from mathutils import Vector

# Non-overlapping atlas rectangles (u0, v0, u1, v1) shared with paint.py.
UV_ZONES: dict[str, tuple[float, float, float, float]] = {
    'coat': (0.01, 0.01, 0.49, 0.33),
    'tails': (0.51, 0.01, 0.99, 0.41),
    'mantle': (0.01, 0.35, 0.45, 0.55),
    'boots': (0.47, 0.43, 0.77, 0.73),
    'suit': (0.79, 0.43, 0.99, 0.73),
    'hair': (0.01, 0.57, 0.45, 0.83),
    'scarf': (0.01, 0.85, 0.61, 0.99),
    'face': (0.63, 0.75, 0.81, 0.89),
    'blindfold': (0.83, 0.75, 0.99, 0.89),
    'accent': (0.63, 0.91, 0.99, 0.99),
}


@dataclass(frozen=True)
class _Builder:
    bm: bmesh.types.BMesh
    deform: object
    uv: object
    uv2: object
    groups: dict[str, int]


def _clamp(x: float, lo: float = 0.0, hi: float = 1.0) -> float:
    return max(lo, min(hi, x))


def _smoothstep(edge0: float, edge1: float, x: float) -> float:
    t = _clamp((x - edge0) / max(edge1 - edge0, 1e-6))
    return t * t * (3.0 - 2.0 * t)


def _normalize_weights(weights: dict[str, float]) -> dict[str, float]:
    positive = sorted(((k, v) for k, v in weights.items() if v > 1e-4), key=lambda kv: kv[1], reverse=True)[:4]
    total = sum(v for _, v in positive)
    if total <= 1e-6:
        return {}
    return {k: v / total for k, v in positive}


def _new_vert(b: _Builder, pos: Vector, weights: dict[str, float]) -> bmesh.types.BMVert:
    v = b.bm.verts.new(pos.to_tuple())
    for name, w in _normalize_weights(weights).items():
        v[b.deform][b.groups[name]] = w  # type: ignore[index]
    return v


def _map_uv(zone: str, u: float, v: float) -> tuple[float, float]:
    u0, v0, u1, v1 = UV_ZONES[zone]
    uu = u0 + (u1 - u0) * _clamp(u)
    vv = v0 + (v1 - v0) * _clamp(v)
    # glTF flips V relative to Blender; store 1 - v so pixel row 0 sits at v = 0 in PNGs and Godot.
    return (uu, 1.0 - vv)


def _cross(a: Vector, b: Vector) -> Vector:
    return Vector((a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x))


def _add_face(
    b: _Builder,
    verts: list[bmesh.types.BMVert],
    uvs: list[tuple[float, float]],
    zone: str,
    metric: list[tuple[float, float]] | None = None,
) -> None:
    try:
        face = b.bm.faces.new(verts)
    except ValueError:
        return
    face.smooth = True
    for idx, loop in enumerate(face.loops):
        loop[b.uv].uv = _map_uv(zone, uvs[idx][0], uvs[idx][1])
        m = metric[idx] if metric is not None else uvs[idx]
        loop[b.uv2].uv = (m[0], 1.0 - m[1])


def _loft_closed(
    b: _Builder,
    rings: list[list[bmesh.types.BMVert]],
    v_coords: list[float],
    zone: str,
    cap_start: bool = False,
    cap_end: bool = False,
    cap_start_weights: dict[str, float] | None = None,
    cap_end_weights: dict[str, float] | None = None,
    cap_push: tuple[float, float] = (0.0, 0.0),
) -> None:
    """Connect closed rings of identical vertex count into smooth quads, optionally capping the ends."""
    n = len(rings[0])
    for i in range(len(rings) - 1):
        v0, v1 = v_coords[i], v_coords[i + 1]
        for j in range(n):
            k = (j + 1) % n
            u0, u1 = j / n, (j + 1) / n
            _add_face(
                b,
                [rings[i][j], rings[i][k], rings[i + 1][k], rings[i + 1][j]],
                [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                zone,
            )
    if cap_start and cap_start_weights is not None:
        center = sum((v.co for v in rings[0]), Vector()) / n
        if cap_push[0] != 0.0:
            axis = (center - sum((v.co for v in rings[1]), Vector()) / n).normalized()
            center = center + axis * cap_push[0]
        pole = _new_vert(b, center, cap_start_weights)
        for j in range(n):
            k = (j + 1) % n
            _add_face(
                b,
                [rings[0][k], rings[0][j], pole],
                [((j + 1) / n, v_coords[0]), (j / n, v_coords[0]), (0.5, v_coords[0])],
                zone,
            )
    if cap_end and cap_end_weights is not None:
        center = sum((v.co for v in rings[-1]), Vector()) / n
        if cap_push[1] != 0.0:
            axis = (center - sum((v.co for v in rings[-2]), Vector()) / n).normalized()
            center = center + axis * cap_push[1]
        pole = _new_vert(b, center, cap_end_weights)
        for j in range(n):
            k = (j + 1) % n
            _add_face(
                b,
                [rings[-1][j], rings[-1][k], pole],
                [(j / n, v_coords[-1]), ((j + 1) / n, v_coords[-1]), (0.5, v_coords[-1])],
                zone,
            )


def _catmull(pts: list[Vector], t: float) -> Vector:
    """Evaluate a Catmull-Rom spline through `pts` at t in [0, 1]."""
    m = len(pts) - 1
    if m <= 0:
        return pts[0].copy()
    s = _clamp(t) * m
    i = min(m - 1, int(s))
    u = s - i
    p0 = pts[max(i - 1, 0)]
    p1 = pts[i]
    p2 = pts[i + 1]
    p3 = pts[min(i + 2, m)]
    return 0.5 * (
        2.0 * p1
        + (-p0 + p2) * u
        + (2.0 * p0 - 5.0 * p1 + 4.0 * p2 - p3) * (u * u)
        + (-p0 + 3.0 * p1 - 3.0 * p2 + p3) * (u**3)
    )


def _spine_weights(z: float) -> dict[str, float]:
    """Smooth overlapping weights along the spinal column from Hips through Neck."""
    # Bone mid-heights: Hips 0.96, Spine 1.11, Chest 1.23, UpperChest 1.35, Neck 1.46
    centers = [
        ('Hips', 0.96, 0.14),
        ('Spine', 1.11, 0.12),
        ('Chest', 1.23, 0.12),
        ('UpperChest', 1.35, 0.12),
        ('Neck', 1.46, 0.08),
    ]
    out: dict[str, float] = {}
    for name, c, sigma in centers:
        d = (z - c) / sigma
        w = math.exp(-0.5 * d * d)
        if w > 0.02:
            out[name] = w
    if z < 0.96:
        out['Hips'] = out.get('Hips', 0.0) + 1.5
    if z > 1.47:
        out['Head'] = _smoothstep(1.47, 1.53, z)
    return _normalize_weights(out)


def _build_torso(b: _Builder) -> None:
    """Continuous sculpted torso: tailored gothic bodice, cinched waist, hips, neck, collar, and waist sash."""
    # Profile slices: (z, half_width_x, half_depth_front, half_depth_back, y_shift, pinch_back, zone_v)
    slices: list[tuple[float, float, float, float, float, float]] = [
        (0.845, 0.072, 0.056, 0.062, 0.005, 0.0),
        (0.895, 0.118, 0.084, 0.095, 0.004, 0.004),
        (0.950, 0.132, 0.092, 0.104, 0.002, 0.006),
        (1.010, 0.116, 0.082, 0.088, 0.000, 0.007),
        (1.075, 0.092, 0.070, 0.072, -0.002, 0.008),  # cinched waist
        (1.145, 0.102, 0.080, 0.078, -0.004, 0.008),
        (1.215, 0.122, 0.102, 0.086, -0.008, 0.009),  # sculpted bust/ribcage
        (1.280, 0.132, 0.104, 0.090, -0.006, 0.008),
        (1.345, 0.146, 0.088, 0.084, -0.002, 0.005),  # upper chest / clavicles
        (1.392, 0.118, 0.068, 0.070, 0.000, 0.002),
        (1.422, 0.054, 0.048, 0.050, -0.003, 0.0),  # neck base
    ]
    n_around = 28
    rings: list[list[bmesh.types.BMVert]] = []
    v_coords: list[float] = []
    z_min, z_max = slices[0][0], slices[-1][0]
    for z, rx, ry_f, ry_b, yc, groove in slices:
        ring: list[bmesh.types.BMVert] = []
        w = _spine_weights(z)
        for j in range(n_around):
            # theta = 0 at back (+Y), pi at front (-Y)
            th = 2.0 * math.pi * j / n_around
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            # Subtle spine groove along back center and slight sternum definition at front
            r_mod = 1.0 - groove * max(0.0, cy) ** 4
            if cy < -0.2 and 1.18 < z < 1.32:
                # Subtle sculpted breast/corset contour
                side_lift = math.exp(-(((abs(sx) - 0.42) / 0.32) ** 2))
                r_mod += 0.07 * side_lift * (-cy)
            x = rx * sx * r_mod
            y = yc + ry * cy * r_mod
            ring.append(_new_vert(b, Vector((x, y, z)), w))
        rings.append(ring)
        v_coords.append((z - z_min) / (z_max - z_min))
    _loft_closed(
        b,
        rings,
        v_coords,
        'coat',
        cap_start=True,
        cap_end=True,
        cap_start_weights={'Hips': 1.0},
        cap_end_weights={'Neck': 1.0},
        cap_push=(0.02, 0.01),
    )

    # Slender porcelain neck rising into the head.
    neck_slices = [
        (1.405, 0.046, 0.045, -0.003),
        (1.455, 0.041, 0.042, -0.005),
        (1.505, 0.042, 0.044, -0.006),
        (1.535, 0.046, 0.048, -0.005),
    ]
    n_neck = 18
    neck_rings: list[list[bmesh.types.BMVert]] = []
    neck_vs: list[float] = []
    for idx, (z, rx, ry, yc) in enumerate(neck_slices):
        w = _spine_weights(z)
        ring = []
        for j in range(n_neck):
            th = 2.0 * math.pi * j / n_neck
            ring.append(_new_vert(b, Vector((rx * math.sin(th), yc + ry * math.cos(th), z)), w))
        neck_rings.append(ring)
        neck_vs.append(idx / (len(neck_slices) - 1))
    _loft_closed(b, neck_rings, neck_vs, 'face')

    # Sculpted waist sash/belt mapped strictly to the left half of `accent` (dark brushed slate-silver, NOT the purple gem!).
    sash_slices = [
        (1.015, 0.116, 0.088, 0.094),
        (1.042, 0.106, 0.082, 0.086),
        (1.072, 0.099, 0.078, 0.080),
        (1.096, 0.100, 0.079, 0.081),
    ]
    sash_rings: list[list[bmesh.types.BMVert]] = []
    for z, rx, ry_f, ry_b in sash_slices:
        w = _spine_weights(z)
        ring = []
        for j in range(n_around):
            th = 2.0 * math.pi * j / n_around
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            z_dip = z - 0.018 * max(0.0, -cy) ** 2
            ring.append(_new_vert(b, Vector((rx * sx, ry * cy - 0.002, z_dip)), w))
        sash_rings.append(ring)
    for i in range(len(sash_rings) - 1):
        v0, v1 = i / (len(sash_rings) - 1), (i + 1) / (len(sash_rings) - 1)
        for j in range(n_around):
            k = (j + 1) % n_around
            # Keep u within [0.02, 0.46] so it stays strictly on the brushed metal/slate belt half of `accent`.
            u0 = 0.02 + 0.44 * (j / n_around)
            u1 = 0.02 + 0.44 * ((j + 1) / n_around)
            _add_face(
                b,
                [sash_rings[i][j], sash_rings[i][k], sash_rings[i + 1][k], sash_rings[i + 1][j]],
                [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                'accent',
            )

    # Tailored peplum hip yoke connecting the waist sash seamlessly into the 4 split coat tails (open in front V!).
    yoke_arc = 144.0
    n_yk = 24
    yk_levels = [
        (1.028, 0.118, 0.090, 0.096),
        (0.975, 0.132, 0.102, 0.108),
        (0.915, 0.144, 0.112, 0.118),
        (0.865, 0.152, 0.116, 0.124),
    ]
    yk_out: list[list[bmesh.types.BMVert]] = []
    yk_in: list[list[bmesh.types.BMVert]] = []
    for idx, (z, rx, ry_f, ry_b) in enumerate(yk_levels):
        tv = idx / (len(yk_levels) - 1)
        w_yk = {'Hips': 1.0}
        o_row: list[bmesh.types.BMVert] = []
        i_row: list[bmesh.types.BMVert] = []
        for j in range(n_yk + 1):
            t = j / n_yk
            # Open gradually wider in front as we descend, framing the slender legs cleanly
            span_deg = yoke_arc - 22.0 * tv
            th = math.radians(-span_deg + 2.0 * span_deg * t)
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            pleat = 0.006 * tv * math.cos(6.0 * th)
            x, y = (rx + pleat) * sx, (ry + pleat) * cy + 0.004 * tv
            o_row.append(_new_vert(b, Vector((x, y, z)), w_yk))
            i_row.append(_new_vert(b, Vector((x * 0.92, y * 0.92, z)), w_yk))
        yk_out.append(o_row)
        yk_in.append(i_row)
    for i in range(len(yk_levels) - 1):
        v0, v1 = i / (len(yk_levels) - 1) * 0.25, (i + 1) / (len(yk_levels) - 1) * 0.25
        for j in range(n_yk):
            u0, u1 = j / n_yk, (j + 1) / n_yk
            _add_face(
                b,
                [yk_out[i][j], yk_out[i + 1][j], yk_out[i + 1][j + 1], yk_out[i][j + 1]],
                [(u0, v0), (u0, v1), (u1, v1), (u1, v0)],
                'tails',
            )
            _add_face(
                b,
                [yk_in[i][j + 1], yk_in[i + 1][j + 1], yk_in[i + 1][j], yk_in[i][j]],
                [(u1, v0), (u1, v1), (u0, v1), (u0, v0)],
                'coat',
            )
    for j in range(n_yk):
        u0, u1 = j / n_yk, (j + 1) / n_yk
        _add_face(
            b,
            [yk_out[-1][j], yk_in[-1][j], yk_in[-1][j + 1], yk_out[-1][j + 1]],
            [(u0, 0.24), (u0, 0.25), (u1, 0.25), (u1, 0.24)],
            'tails',
        )


def _build_collar_and_mantle(b: _Builder) -> None:
    """High flared standing gothic collar + scalloped shoulder mantle/capelet + glowing orchid sternum clasp."""
    # High standing gothic collar (open in a crisp front V under the chin, double-walled thickness).
    n_arc = 20
    arc_deg = 148.0  # -148..+148 deg from back (+Y), leaving front 64 deg open under chin
    outer_rings: list[list[bmesh.types.BMVert]] = []
    inner_rings: list[list[bmesh.types.BMVert]] = []
    collar_levels = [
        # (z_base, rx, ry, flare_front_drop)
        (1.385, 0.072, 0.068, 0.020),
        (1.430, 0.076, 0.074, 0.025),
        (1.475, 0.086, 0.084, 0.032),
        (1.512, 0.095, 0.092, 0.038),
    ]
    thick = 0.011
    for z_b, rx, ry, drop in collar_levels:
        w = _normalize_weights({'UpperChest': 0.78, 'Neck': 0.22})
        o_row: list[bmesh.types.BMVert] = []
        i_row: list[bmesh.types.BMVert] = []
        for j in range(n_arc + 1):
            t = j / n_arc
            th = math.radians(-arc_deg + 2.0 * arc_deg * t)
            sx, cy = math.sin(th), math.cos(th)
            # Collar dips cleanly toward the front lapels
            frontness = max(0.0, -cy)
            z = z_b - drop * frontness * frontness
            o_row.append(_new_vert(b, Vector((rx * sx, ry * cy - 0.002, z)), w))
            i_row.append(_new_vert(b, Vector(((rx - thick) * sx, (ry - thick) * cy - 0.002, z)), w))
        outer_rings.append(o_row)
        inner_rings.append(i_row)

    for i in range(len(collar_levels) - 1):
        v0, v1 = i / (len(collar_levels) - 1), (i + 1) / (len(collar_levels) - 1)
        for j in range(n_arc):
            u0, u1 = j / n_arc, (j + 1) / n_arc
            _add_face(
                b,
                [outer_rings[i][j], outer_rings[i][j + 1], outer_rings[i + 1][j + 1], outer_rings[i + 1][j]],
                [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                'coat',
            )
            # Inner lining uses scarf/ivory region so collar interior catches warm paper contrast!
            _add_face(
                b,
                [inner_rings[i][j + 1], inner_rings[i][j], inner_rings[i + 1][j], inner_rings[i + 1][j + 1]],
                [(u1, 0.15), (u0, 0.15), (u0, 0.25), (u1, 0.25)],
                'scarf',
            )
    # Top rim bevel + side lapel closures (keep u <= 0.45 in accent so collar trim stays silver-slate!)
    for j in range(n_arc):
        u0, u1 = 0.04 + 0.38 * (j / n_arc), 0.04 + 0.38 * ((j + 1) / n_arc)
        _add_face(
            b,
            [outer_rings[-1][j], outer_rings[-1][j + 1], inner_rings[-1][j + 1], inner_rings[-1][j]],
            [(u0, 0.85), (u1, 0.85), (u1, 0.92), (u0, 0.92)],
            'accent',
        )
        _add_face(
            b,
            [inner_rings[0][j], inner_rings[0][j + 1], outer_rings[0][j + 1], outer_rings[0][j]],
            [(u0, 0.05), (u1, 0.05), (u1, 0.08), (u0, 0.08)],
            'coat',
        )
    for i in range(len(collar_levels) - 1):
        _add_face(
            b,
            [inner_rings[i][0], outer_rings[i][0], outer_rings[i + 1][0], inner_rings[i + 1][0]],
            [(0.05, 0.15), (0.15, 0.15), (0.15, 0.85), (0.05, 0.85)],
            'accent',
        )
        _add_face(
            b,
            [outer_rings[i][-1], inner_rings[i][-1], inner_rings[i + 1][-1], outer_rings[i + 1][-1]],
            [(0.30, 0.15), (0.40, 0.15), (0.40, 0.85), (0.30, 0.85)],
            'accent',
        )

    # Draped gothic shoulder mantle / capelet: sleek shoulder drape, longer pointed capelet in back, crisp front bolero.
    n_m = 32
    m_levels = [
        # (t_v, z_base, rx, ry_f, ry_b, pleat_amp)
        (0.0, 1.404, 0.092, 0.074, 0.078, 0.000),
        (0.35, 1.365, 0.168, 0.106, 0.112, 0.004),
        (0.70, 1.300, 0.196, 0.114, 0.130, 0.007),
        (1.0, 1.235, 0.206, 0.118, 0.144, 0.010),
    ]
    m_outer: list[list[bmesh.types.BMVert]] = []
    m_inner: list[list[bmesh.types.BMVert]] = []
    m_thick = 0.009
    for tv, z_b, rx, ry_f, ry_b, pleat in m_levels:
        o_ring: list[bmesh.types.BMVert] = []
        i_ring: list[bmesh.types.BMVert] = []
        for j in range(n_m):
            th = 2.0 * math.pi * j / n_m
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            # Dramatic longer capelet point in back, crisp shorter bolero curve over shoulders & front
            scallop = -0.095 * max(0.0, cy) ** 2 - 0.024 * max(0.0, -cy) ** 3 + 0.036 * (sx * sx)
            ripple = pleat * math.cos(8.0 * th)
            x = (rx + ripple) * sx
            y = (ry + ripple) * cy - 0.002
            z = z_b + scallop * tv
            mw: dict[str, float] = {'UpperChest': 0.72 - 0.22 * tv, 'Chest': 0.28 + 0.12 * tv}
            if abs(sx) > 0.35 and tv > 0.25:
                side = 'Left' if sx > 0.0 else 'Right'
                arm_influence = ((abs(sx) - 0.35) / 0.65) * tv
                mw[f'{side}Shoulder'] = 0.35 * arm_influence
                mw[f'{side}UpperArm'] = 0.18 * arm_influence
            o_ring.append(_new_vert(b, Vector((x, y, z)), mw))
            i_ring.append(
                _new_vert(
                    b, Vector((x * (1.0 - m_thick / max(rx, 0.05)), y * (1.0 - m_thick / max(ry, 0.05)), z + 0.003)), mw
                )
            )
        m_outer.append(o_ring)
        m_inner.append(i_ring)

    for i in range(len(m_levels) - 1):
        v0, v1 = m_levels[i][0], m_levels[i + 1][0]
        for j in range(n_m):
            k = (j + 1) % n_m
            u0, u1 = j / n_m, (j + 1) / n_m
            _add_face(
                b,
                [m_outer[i][j], m_outer[i][k], m_outer[i + 1][k], m_outer[i + 1][j]],
                [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                'mantle',
            )
            _add_face(
                b,
                [m_inner[i][k], m_inner[i][j], m_inner[i + 1][j], m_inner[i + 1][k]],
                [(u1, v0), (u0, v0), (u0, v1), (u1, v1)],
                'coat',
            )
    for j in range(n_m):
        k = (j + 1) % n_m
        u0, u1 = j / n_m, (j + 1) / n_m
        _add_face(
            b,
            [m_outer[-1][j], m_outer[-1][k], m_inner[-1][k], m_inner[-1][j]],
            [(u0, 0.96), (u1, 0.96), (u1, 0.99), (u0, 0.99)],
            'mantle',
        )
        _add_face(
            b,
            [m_inner[0][j], m_inner[0][k], m_outer[0][k], m_outer[0][j]],
            [(u0, 0.02), (u1, 0.02), (u1, 0.05), (u0, 0.05)],
            'mantle',
        )

    # Glowing orchid-magenta pilgrim clasp jewel at the sternum (small signature accent!).
    clasp_c = Vector((0.0, -0.118, 1.325))
    w_clasp = {'UpperChest': 0.8, 'Chest': 0.2}
    pts_clasp = [
        clasp_c + Vector((0.0, -0.012, 0.032)),
        clasp_c + Vector((0.022, -0.008, 0.0)),
        clasp_c + Vector((0.0, -0.012, -0.036)),
        clasp_c + Vector((-0.022, -0.008, 0.0)),
    ]
    front_tip = _new_vert(b, clasp_c + Vector((0.0, -0.022, 0.0)), w_clasp)
    back_tip = _new_vert(b, clasp_c + Vector((0.0, 0.006, 0.0)), w_clasp)
    rim_v = [_new_vert(b, p, w_clasp) for p in pts_clasp]
    for i in range(4):
        j = (i + 1) % 4
        # Upper-right of accent zone holds the glowing orchid gem.
        _add_face(b, [rim_v[i], rim_v[j], front_tip], [(0.65, 0.2), (0.85, 0.2), (0.75, 0.5)], 'accent')
        _add_face(b, [rim_v[j], rim_v[i], back_tip], [(0.15, 0.2), (0.35, 0.2), (0.25, 0.5)], 'accent')


def _build_ribbon_panel(
    b: _Builder,
    chain_prefix: str,
    parent_bone: str,
    n_bones: int,
    width_fn: Callable[[float], float],
    thick_fn: Callable[[float], float],
    pleat_fn: Callable[[float, float], float],
    zone_outer: str,
    zone_inner: str,
    u_slice: tuple[float, float],
    n_len: int = 16,
    n_across: int = 6,
    side_axis: Vector | None = None,
) -> None:
    """Build a thick beveled cloth ribbon/panel smoothly skinned along a spring bone chain."""
    chain_pts: list[Vector] = [Vector(skeleton.BY_NAME[f'{chain_prefix}1'].head)]
    for k in range(1, n_bones + 1):
        chain_pts.append(Vector(skeleton.BY_NAME[f'{chain_prefix}{k}'].tail))

    outer_grid: list[list[bmesh.types.BMVert]] = []
    inner_grid: list[list[bmesh.types.BMVert]] = []
    for i in range(n_len + 1):
        tv = i / n_len
        p = _catmull(chain_pts, tv)
        p_next = _catmull(chain_pts, min(1.0, tv + 0.02))
        p_prev = _catmull(chain_pts, max(0.0, tv - 0.02))
        tang = (p_next - p_prev).normalized()
        if side_axis is not None:
            across = (side_axis - tang * side_axis.dot(tang)).normalized()
            normal = _cross(across, tang).normalized()
        else:
            # Radial outward from body centerline (0, 0, p.z)
            radial = Vector((p.x, p.y, 0.0))
            if radial.length < 1e-4:
                radial = Vector((0.0, 1.0, 0.0))
            else:
                radial.normalize()
            normal = (radial - tang * radial.dot(tang)).normalized()
            across = _cross(tang, normal).normalized()

        # Smooth multi-bone chain weighting along tv
        pos_b = tv * n_bones
        w: dict[str, float] = {}
        if tv < 0.18:
            w[parent_bone] = 1.0 - _smoothstep(0.0, 0.18, tv)
        for k in range(1, n_bones + 1):
            center_k = k - 0.5
            d = (pos_b - center_k) / 0.85
            wk = math.exp(-0.5 * d * d)
            if wk > 0.02:
                w[f'{chain_prefix}{k}'] = wk
        w = _normalize_weights(w)

        half_w = width_fn(tv)
        half_th = thick_fn(tv) * 0.5
        o_row: list[bmesh.types.BMVert] = []
        i_row: list[bmesh.types.BMVert] = []
        for j in range(n_across + 1):
            s = (j / n_across) * 2.0 - 1.0  # -1..+1 across panel
            # Gently curve panel around the body cylinder + sculptural drapery folds
            arch = -0.18 * half_w * (s * s)
            fold = pleat_fn(tv, s)
            # Taper thickness gently at outer edges for clean beveled silhouette
            edge_th = half_th * (0.45 + 0.55 * math.sqrt(max(0.0, 1.0 - 0.75 * s * s)))
            base_pt = p + across * (s * half_w) + normal * (arch + fold)
            # Slight swallowtail dip at the center of the hem
            if tv > 0.75:
                tail_dip = 0.045 * ((tv - 0.75) / 0.25) * (1.0 - s * s)
                base_pt = base_pt + tang * tail_dip
            o_row.append(_new_vert(b, base_pt + normal * edge_th, w))
            i_row.append(_new_vert(b, base_pt - normal * edge_th, w))
        outer_grid.append(o_row)
        inner_grid.append(i_row)

    u0_s, u1_s = u_slice
    for i in range(n_len):
        v0, v1 = i / n_len, (i + 1) / n_len
        for j in range(n_across):
            u0 = u0_s + (u1_s - u0_s) * (j / n_across)
            u1 = u0_s + (u1_s - u0_s) * ((j + 1) / n_across)
            _add_face(
                b,
                [outer_grid[i][j], outer_grid[i + 1][j], outer_grid[i + 1][j + 1], outer_grid[i][j + 1]],
                [(u0, v0), (u0, v1), (u1, v1), (u1, v0)],
                zone_outer,
            )
            _add_face(
                b,
                [inner_grid[i][j + 1], inner_grid[i + 1][j + 1], inner_grid[i + 1][j], inner_grid[i][j]],
                [(u1, v0), (u1, v1), (u0, v1), (u0, v0)],
                zone_inner,
            )
    # Close side edges and hem/top bevels so the cloth is 100% solid manifold.
    for i in range(n_len):
        v0, v1 = i / n_len, (i + 1) / n_len
        _add_face(
            b,
            [inner_grid[i][0], inner_grid[i + 1][0], outer_grid[i + 1][0], outer_grid[i][0]],
            [(u0_s, v0), (u0_s, v1), (u0_s, v1), (u0_s, v0)],
            zone_outer,
        )
        _add_face(
            b,
            [outer_grid[i][-1], outer_grid[i + 1][-1], inner_grid[i + 1][-1], inner_grid[i][-1]],
            [(u1_s, v0), (u1_s, v1), (u1_s, v1), (u1_s, v0)],
            zone_outer,
        )
    for j in range(n_across):
        u0 = u0_s + (u1_s - u0_s) * (j / n_across)
        u1 = u0_s + (u1_s - u0_s) * ((j + 1) / n_across)
        _add_face(
            b,
            [outer_grid[-1][j], inner_grid[-1][j], inner_grid[-1][j + 1], outer_grid[-1][j + 1]],
            [(u0, 0.98), (u0, 1.0), (u1, 1.0), (u1, 0.98)],
            zone_outer,
        )
        _add_face(
            b,
            [inner_grid[0][j], outer_grid[0][j], outer_grid[0][j + 1], inner_grid[0][j + 1]],
            [(u0, 0.0), (u0, 0.02), (u1, 0.02), (u1, 0.0)],
            zone_outer,
        )


def _build_coat_tails_and_scarf(b: _Builder) -> None:
    """Four split flowing gothic coat tails + long warm-ivory pilgrim scarf/stole."""
    # Back-left and back-right long sweeping swallowtails (subtle dark coat lining so legs keep razor-clean contrast!)
    for name, u_slice in (('CoatBackL', (0.02, 0.48)), ('CoatBackR', (0.52, 0.98))):
        _build_ribbon_panel(
            b,
            name,
            'Hips',
            4,
            width_fn=lambda t: 0.068 + 0.044 * t - 0.012 * t * t,
            thick_fn=lambda t: 0.011 - 0.003 * t,
            pleat_fn=lambda t, s: 0.010 * t * math.cos(math.pi * 1.5 * s),
            zone_outer='tails',
            zone_inner='coat',
            u_slice=u_slice,
            n_len=16,
            n_across=6,
        )
    # Side-left and side-right layered hip panels (sleek tailored flare overlapping the back tails)
    for name, u_slice in (('CoatSideL', (0.04, 0.46)), ('CoatSideR', (0.54, 0.96))):
        _build_ribbon_panel(
            b,
            name,
            'Hips',
            4,
            width_fn=lambda t: 0.062 + 0.028 * t - 0.014 * t * t,
            thick_fn=lambda t: 0.010 - 0.003 * t,
            pleat_fn=lambda t, s: 0.008 * t * math.sin(math.pi * s),
            zone_outer='tails',
            zone_inner='coat',
            u_slice=u_slice,
            n_len=14,
            n_across=5,
        )

    # Flowing parchment-ivory pilgrim scarf/stole (sleek tucked collar cowl + long 6-bone trailing ribbon).
    n_wrap = 24
    wrap_rings: list[list[bmesh.types.BMVert]] = []
    wrap_w = {'UpperChest': 0.85, 'Neck': 0.15}
    for z_off, r_off in ((-0.016, 0.0), (-0.005, 0.008), (0.006, 0.008), (0.015, 0.0)):
        ring = []
        for j in range(n_wrap):
            th = 2.0 * math.pi * j / n_wrap
            sx, cy = math.sin(th), math.cos(th)
            rx = 0.080 + r_off
            ry = 0.076 + r_off
            z = 1.412 + z_off - 0.022 * max(0.0, -cy)
            ring.append(_new_vert(b, Vector((rx * sx, ry * cy - 0.003, z)), wrap_w))
        wrap_rings.append(ring)
    _loft_closed(
        b,
        wrap_rings,
        [0.02, 0.08, 0.14, 0.20],
        'scarf',
        cap_start=True,
        cap_end=True,
        cap_start_weights=wrap_w,
        cap_end_weights=wrap_w,
    )

    # Long trailing ribbon following Scarf1..6 (angled slightly so its warm ivory reads brilliantly from the side!).
    _build_ribbon_panel(
        b,
        skeleton.SCARF_CHAIN,
        'UpperChest',
        6,
        width_fn=lambda t: 0.042 + 0.020 * math.sin(math.pi * t) - 0.012 * t * t,
        thick_fn=lambda t: 0.010 - 0.003 * t,
        pleat_fn=lambda t, s: 0.007 * math.sin(t * 4.5 + s * 1.4),
        zone_outer='scarf',
        zone_inner='scarf',
        u_slice=(0.05, 0.95),
        n_len=20,
        n_across=5,
        side_axis=Vector((0.86, 0.28, 0.42)).normalized(),
    )


def _build_head_and_hair(b: _Builder) -> None:
    """Sculpted porcelain head with tapered chin, sleek blindfold visor, crown cap, and 14 sculpted hair locks."""
    w_head = {'Head': 1.0}
    # 1) Sculpted head (tapered jaw & chin, subtle cheekbones, clean cranium).
    head_slices = [
        # (z, rx, ry_f, ry_b, yc, jaw_taper)
        (1.488, 0.026, 0.036, 0.022, -0.020, 0.55),  # delicate chin
        (1.515, 0.052, 0.068, 0.048, -0.014, 0.35),  # lower jaw
        (1.552, 0.066, 0.082, 0.068, -0.008, 0.12),  # cheekbones
        (1.592, 0.072, 0.088, 0.082, -0.004, 0.00),  # brow / eye level
        (1.638, 0.076, 0.088, 0.090, 0.002, 0.00),  # forehead / cranium
        (1.682, 0.068, 0.078, 0.082, 0.004, 0.00),
        (1.712, 0.046, 0.052, 0.054, 0.004, 0.00),
    ]
    n_h = 24
    h_rings: list[list[bmesh.types.BMVert]] = []
    h_vs: list[float] = []
    for idx, (z, rx, ry_f, ry_b, yc, jaw) in enumerate(head_slices):
        ring = []
        for j in range(n_h):
            th = 2.0 * math.pi * j / n_h
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            # Taper chin cleanly into a graceful anime/porcelain jawline
            width_mod = 1.0 - jaw * max(0.0, -cy) * 0.38
            nose = 0.008 * max(0.0, -cy) ** 8 if 1.54 < z < 1.60 else 0.0
            x = rx * sx * width_mod
            y = yc + ry * cy - nose
            ring.append(_new_vert(b, Vector((x, y, z)), w_head))
        h_rings.append(ring)
        h_vs.append(idx / (len(head_slices) - 1))
    _loft_closed(
        b,
        h_rings,
        h_vs,
        'face',
        cap_start=True,
        cap_end=True,
        cap_start_weights=w_head,
        cap_end_weights=w_head,
        cap_push=(0.01, 0.015),
    )

    # 2) Gothic blindfold / visor wrap hugging the eyes & temples (classic NieR android signature!).
    bf_slices = [
        (1.564, 0.074, 0.090, 0.084, -0.006),
        (1.584, 0.076, 0.094, 0.087, -0.005),
        (1.606, 0.076, 0.093, 0.088, -0.004),
        (1.622, 0.074, 0.089, 0.087, -0.003),
    ]
    bf_rings: list[list[bmesh.types.BMVert]] = []
    for z, rx, ry_f, ry_b, yc in bf_slices:
        ring = []
        for j in range(n_h):
            th = 2.0 * math.pi * j / n_h
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            # Slight dynamic diagonal angle across the temples
            z_tilt = z - 0.004 * sx
            ring.append(_new_vert(b, Vector((rx * sx, yc + ry * cy, z_tilt)), w_head))
        bf_rings.append(ring)
    _loft_closed(b, bf_rings, [0.0, 0.35, 0.65, 1.0], 'blindfold')

    # 3) Sculpted hair crown cap (organic layered volume with subtle sculpted ridges).
    crown_slices = [
        (1.592, 0.079, 0.085, 0.095, 0.004),
        (1.630, 0.086, 0.092, 0.102, 0.005),
        (1.668, 0.085, 0.090, 0.099, 0.005),
        (1.702, 0.071, 0.076, 0.082, 0.004),
        (1.724, 0.045, 0.048, 0.052, 0.003),
    ]
    c_rings: list[list[bmesh.types.BMVert]] = []
    for idx, (z, rx, ry_f, ry_b, yc) in enumerate(crown_slices):
        ring = []
        for j in range(n_h):
            th = 2.0 * math.pi * j / n_h
            sx, cy = math.sin(th), math.cos(th)
            ry = ry_b if cy >= 0.0 else ry_f
            # Organic hair volume ridges so paint/light catches sculpted locks
            ridge = 1.0 + 0.045 * math.cos(9.0 * th + 0.4) * (1.0 - idx / len(crown_slices))
            # Pull crown slightly higher over the forehead so bangs sweep out underneath
            z_lift = z + 0.016 * max(0.0, -cy) * (1.0 if idx == 0 else 0.35)
            ring.append(_new_vert(b, Vector((rx * sx * ridge, yc + ry * cy * ridge, z_lift)), w_head))
        c_rings.append(ring)
    _loft_closed(
        b,
        c_rings,
        [0.0, 0.25, 0.5, 0.78, 1.0],
        'hair',
        cap_start=False,
        cap_end=True,
        cap_end_weights=w_head,
        cap_push=(0.0, 0.014),
    )

    # 4) Sculpted tapered hair locks (diamond-ridge 4-sided cross section -> crisp painterly facets & ink grooves!).
    def add_hair_lock(
        pts: list[Vector],
        w_root: float,
        th_root: float,
        chain_name: str | None = None,
        u_slice: tuple[float, float] = (0.1, 0.9),
        n_seg: int = 12,
    ) -> None:
        rings_l: list[list[bmesh.types.BMVert]] = []
        vs_l: list[float] = []
        for i in range(n_seg + 1):
            tv = i / n_seg
            p = _catmull(pts, tv)
            p_next = _catmull(pts, min(1.0, tv + 0.03))
            p_prev = _catmull(pts, max(0.0, tv - 0.03))
            tang = (p_next - p_prev).normalized()
            radial = Vector((p.x, p.y, p.z - 1.60)).normalized()
            normal = (radial - tang * radial.dot(tang)).normalized()
            across = _cross(tang, normal).normalized()
            # Full belly near upper third, tapering smoothly to a crisp anime lock tip
            taper = math.sin(math.pow(1.0 - tv, 0.78) * math.pi * 0.5) * (0.75 + 0.35 * math.sin(tv * math.pi))
            hw = max(0.002, w_root * taper)
            ht = max(0.0015, th_root * taper)

            if chain_name is None:
                w = w_head
            else:
                # Smoothly transition from Head at crown to HairChain1 -> 2 -> 3
                w = {}
                head_w = 1.0 - _smoothstep(0.10, 0.40, tv)
                if head_w > 0.01:
                    w['Head'] = head_w
                pos_b = tv * 3.0
                for k in range(1, 4):
                    d = (pos_b - (k - 0.45)) / 0.75
                    wk = math.exp(-0.5 * d * d) * (1.0 - head_w * 0.8)
                    if wk > 0.01:
                        w[f'{chain_name}{k}'] = wk
                w = _normalize_weights(w)

            # 6-vertex sculpted diamond/faceted ribbon cross-section
            ring = [
                _new_vert(b, p + normal * ht, w),
                _new_vert(b, p + across * (hw * 0.7) + normal * (ht * 0.35), w),
                _new_vert(b, p + across * hw - normal * (ht * 0.25), w),
                _new_vert(b, p - normal * (ht * 0.7), w),
                _new_vert(b, p - across * hw - normal * (ht * 0.25), w),
                _new_vert(b, p - across * (hw * 0.7) + normal * (ht * 0.35), w),
            ]
            rings_l.append(ring)
            vs_l.append(tv)
        # Loft with sub-sliced UVs so each lock shows individual brushstroke strands
        u0_s, u1_s = u_slice
        n_v = 6
        for i in range(n_seg):
            v0, v1 = vs_l[i], vs_l[i + 1]
            for j in range(n_v):
                k = (j + 1) % n_v
                u0 = u0_s + (u1_s - u0_s) * (j / n_v)
                u1 = u0_s + (u1_s - u0_s) * ((j + 1) / n_v)
                _add_face(
                    b,
                    [rings_l[i][j], rings_l[i][k], rings_l[i + 1][k], rings_l[i + 1][j]],
                    [(u0, v0), (u1, v0), (u1, v1), (u0, v1)],
                    'hair',
                )
        # Tip cap
        tip_pt = _catmull(pts, 1.0) + (_catmull(pts, 1.0) - _catmull(pts, 0.92)).normalized() * 0.014
        tip_w = {'Head': 1.0} if chain_name is None else {f'{chain_name}3': 1.0}
        tip_v = _new_vert(b, tip_pt, tip_w)
        for j in range(n_v):
            k = (j + 1) % n_v
            _add_face(b, [rings_l[-1][j], rings_l[-1][k], tip_v], [(0.5, 0.96), (0.6, 0.96), (0.55, 1.0)], 'hair')

    # Five dynamic spring-bone flowing back & side locks rooted smoothly inside the rounded crown (zero square corners!).
    dynamic_locks: list[tuple[str, float, float, float]] = [
        # (chain_name, angle_deg, width, thick)
        ('HairBackC', 0.0, 0.042, 0.020),
        ('HairBackL', 34.0, 0.040, 0.019),
        ('HairBackR', -34.0, 0.040, 0.019),
        ('HairSideL', 74.0, 0.034, 0.017),
        ('HairSideR', -74.0, 0.034, 0.017),
    ]
    for idx, (cname, deg, lw, lth) in enumerate(dynamic_locks):
        a = math.radians(deg)
        sx, sy = math.sin(a), math.cos(a)
        # Anchor cleanly inside the top crown curve so locks flow organically off the skull!
        crown_root = Vector((0.046 * sx, 0.046 * sy + 0.004, 1.702))
        pts = [
            crown_root,
            Vector(skeleton.BY_NAME[f'{cname}1'].head),
            Vector(skeleton.BY_NAME[f'{cname}1'].tail),
            Vector(skeleton.BY_NAME[f'{cname}2'].tail),
            Vector(skeleton.BY_NAME[f'{cname}3'].tail),
        ]
        add_hair_lock(pts, lw, lth, chain_name=cname, u_slice=(idx * 0.18, idx * 0.18 + 0.16), n_seg=14)
        # Secondary sculpted overlap wisp tucked neatly under/beside the crown curve
        a2 = math.radians(deg + (16.0 if deg >= 0 else -16.0))
        s2x, s2y = math.sin(a2), math.cos(a2)
        off = Vector((s2x * 0.012, s2y * 0.012, 0.0))
        pts_sub = [
            Vector((0.042 * s2x, 0.042 * s2y + 0.004, 1.696)),
            pts[1] + off * 0.6,
            pts[2] + off,
            pts[3] + off + Vector((0.0, 0.010, 0.035)),
            pts[4] + off + Vector((0.0, 0.012, 0.070)),
        ]
        add_hair_lock(
            pts_sub, lw * 0.68, lth * 0.72, chain_name=cname, u_slice=(idx * 0.18 + 0.04, idx * 0.18 + 0.18), n_seg=10
        )

    # Asymmetric side-swept front bangs & cheek-framing wisps (gives instant NieR silhouette from side & 3/4!).
    bangs: list[tuple[list[Vector], float, float]] = [
        # Sweeping main front bang across right brow/blindfold
        (
            [
                Vector((0.025, -0.055, 1.715)),
                Vector((-0.008, -0.098, 1.662)),
                Vector((-0.036, -0.102, 1.608)),
                Vector((-0.052, -0.088, 1.552)),
            ],
            0.030,
            0.014,
        ),
        # Center-left delicate wisp over blindfold
        (
            [
                Vector((0.030, -0.058, 1.710)),
                Vector((0.022, -0.099, 1.655)),
                Vector((0.014, -0.103, 1.602)),
                Vector((0.008, -0.095, 1.565)),
            ],
            0.022,
            0.011,
        ),
        # Left temple sweep
        (
            [
                Vector((0.048, -0.042, 1.705)),
                Vector((0.064, -0.084, 1.648)),
                Vector((0.072, -0.080, 1.585)),
                Vector((0.068, -0.062, 1.522)),
            ],
            0.026,
            0.013,
        ),
        # Right cheek-framing lock (curves forward past the jaw — super readable in side view!)
        (
            [
                Vector((-0.052, -0.030, 1.695)),
                Vector((-0.078, -0.060, 1.630)),
                Vector((-0.082, -0.064, 1.560)),
                Vector((-0.066, -0.062, 1.488)),
            ],
            0.028,
            0.014,
        ),
        # Left cheek-framing lock
        (
            [
                Vector((0.052, -0.030, 1.695)),
                Vector((0.078, -0.060, 1.630)),
                Vector((0.082, -0.064, 1.560)),
                Vector((0.066, -0.062, 1.488)),
            ],
            0.028,
            0.014,
        ),
        # Back-crown crest wisp tucked gracefully along the crown curve
        (
            [
                Vector((0.0, 0.012, 1.720)),
                Vector((0.0, 0.056, 1.716)),
                Vector((0.0, 0.092, 1.682)),
                Vector((0.0, 0.104, 1.635)),
            ],
            0.022,
            0.011,
        ),
    ]
    for idx, (pts, lw, lth) in enumerate(bangs):
        add_hair_lock(pts, lw, lth, chain_name=None, u_slice=(0.1 + idx * 0.12, 0.24 + idx * 0.12), n_seg=9)


def _build_arms(b: _Builder) -> None:
    """Continuous smoothly-skinned slender arms + flared gothic cuffs + forearm bracer + sculpted hands."""
    for sign, side in ((1.0, 'Left'), (-1.0, 'Right')):
        # Arm runs along +X (Left) or -X (Right) at Z = SHOULDER_HEIGHT = 1.39.
        # Stations along X distance from center: (x_dist, ry_frontback, rz_updown, y_off, z_off)
        stations: list[tuple[float, float, float, float, float]] = [
            (0.115, 0.052, 0.054, 0.004, -0.004),
            (0.165, 0.046, 0.048, 0.005, 0.000),  # deltoid
            (0.245, 0.039, 0.040, 0.006, 0.000),
            (0.340, 0.035, 0.036, 0.008, 0.000),
            (0.425, 0.033, 0.034, 0.010, -0.001),  # elbow
            (0.500, 0.036, 0.035, 0.008, 0.000),  # upper forearm
            (0.585, 0.031, 0.030, 0.006, 0.000),
            (0.668, 0.024, 0.022, 0.005, 0.000),  # slim wrist
        ]
        n_a = 18
        rings: list[list[bmesh.types.BMVert]] = []
        vs: list[float] = []
        x0, x1 = stations[0][0], stations[-1][0]
        for xd, ry, rz, yo, zo in stations:
            # Smooth overlapping weights: Shoulder(0.10), UpperArm(0.29), LowerArm(0.55), Hand(0.69)
            w: dict[str, float] = {}
            if xd < 0.22:
                w['UpperChest'] = (1.0 - _smoothstep(0.11, 0.20, xd)) * 0.45
                w[f'{side}Shoulder'] = 1.0 - _smoothstep(0.14, 0.23, xd)
            w[f'{side}UpperArm'] = _smoothstep(0.12, 0.20, xd) * (1.0 - _smoothstep(0.38, 0.47, xd))
            w[f'{side}LowerArm'] = _smoothstep(0.38, 0.47, xd) * (1.0 - _smoothstep(0.63, 0.70, xd))
            w[f'{side}Hand'] = _smoothstep(0.63, 0.70, xd)
            ring = []
            for j in range(n_a):
                th = 2.0 * math.pi * j / n_a
                y = yo + ry * math.cos(th)
                z = skeleton.SHOULDER_HEIGHT + zo + rz * math.sin(th)
                ring.append(_new_vert(b, Vector((sign * xd, y, z)), w))
            rings.append(ring)
            vs.append((xd - x0) / (x1 - x0))
        _loft_closed(b, rings, vs, 'suit', cap_start=True, cap_end=False, cap_start_weights={f'{side}Shoulder': 1.0})

        # Sculpted flared gothic sleeve cuff / bracer on the forearm (right forearm slightly more armored for the blade!).
        cuff_len = 0.21 if side == 'Right' else 0.16
        cuff_start = 0.668 - cuff_len
        cuff_stations = [
            (cuff_start, 0.036, 0.035),
            (cuff_start + cuff_len * 0.35, 0.038 if side == 'Right' else 0.034, 0.037 if side == 'Right' else 0.033),
            (cuff_start + cuff_len * 0.78, 0.033, 0.031),
            (0.674, 0.039, 0.036),  # graceful flared cuff edge!
        ]
        c_rings: list[list[bmesh.types.BMVert]] = []
        w_la = {f'{side}LowerArm': 1.0}
        for xd, ry, rz in cuff_stations:
            ring = []
            for j in range(n_a):
                th = 2.0 * math.pi * j / n_a
                # Slight ridge along top/outer forearm for the blade housing on the right arm
                ridge = 0.005 * max(0.0, math.sin(th)) ** 3 if side == 'Right' else 0.0
                ring.append(
                    _new_vert(
                        b,
                        Vector(
                            (
                                sign * xd,
                                0.006 + ry * math.cos(th),
                                skeleton.SHOULDER_HEIGHT + (rz + ridge) * math.sin(th),
                            )
                        ),
                        w_la,
                    )
                )
            c_rings.append(ring)
        _loft_closed(
            b,
            c_rings,
            [0.0, 0.35, 0.78, 1.0],
            'coat',
            cap_start=True,
            cap_end=True,
            cap_start_weights=w_la,
            cap_end_weights=w_la,
        )

        # Sculpted hand (graceful tapered palm + gently curved finger contour + distinct thumb!).
        w_hand = {f'{side}Hand': 1.0}
        hand_stations = [
            # (x_dist, half_width_y, half_thick_z, y_off, z_drop)
            (0.668, 0.024, 0.017, 0.005, 0.000),
            (0.708, 0.033, 0.015, 0.004, -0.001),  # knuckles / palm
            (0.742, 0.031, 0.011, 0.003, -0.005),  # proximal fingers (softly curled)
            (0.772, 0.025, 0.008, 0.001, -0.014),  # mid fingers
            (0.794, 0.016, 0.006, 0.000, -0.024),  # graceful tapered fingertips
        ]
        n_hand = 14
        h_rings: list[list[bmesh.types.BMVert]] = []
        for xd, hy, hz, yo, zd in hand_stations:
            ring = []
            for j in range(n_hand):
                th = 2.0 * math.pi * j / n_hand
                ring.append(
                    _new_vert(
                        b,
                        Vector((sign * xd, yo + hy * math.cos(th), skeleton.SHOULDER_HEIGHT + zd + hz * math.sin(th))),
                        w_hand,
                    )
                )
            h_rings.append(ring)
        _loft_closed(
            b,
            h_rings,
            [0.0, 0.3, 0.6, 0.85, 1.0],
            'suit',
            cap_start=True,
            cap_end=True,
            cap_start_weights=w_hand,
            cap_end_weights=w_hand,
            cap_push=(0.0, 0.008),
        )

        # Distinct sculpted thumb angled forward/down from palm
        thumb_pts = [
            Vector((sign * 0.688, -0.018, skeleton.SHOULDER_HEIGHT - 0.005)),
            Vector((sign * 0.715, -0.036, skeleton.SHOULDER_HEIGHT - 0.012)),
            Vector((sign * 0.738, -0.044, skeleton.SHOULDER_HEIGHT - 0.018)),
        ]
        th_rings: list[list[bmesh.types.BMVert]] = []
        for pt, rad in zip(thumb_pts, (0.010, 0.0085, 0.006), strict=True):
            ring = []
            for j in range(8):
                a = 2.0 * math.pi * j / 8
                ring.append(_new_vert(b, pt + Vector((0.0, rad * math.cos(a), rad * math.sin(a))), w_hand))
            th_rings.append(ring)
        _loft_closed(
            b,
            th_rings,
            [0.0, 0.5, 1.0],
            'suit',
            cap_start=True,
            cap_end=True,
            cap_start_weights=w_hand,
            cap_end_weights=w_hand,
            cap_push=(0.0, 0.006),
        )


def _build_legs_and_boots(b: _Builder) -> None:
    """Continuous smoothly-skinned slender legs + sculpted knee-high heeled pilgrim boots."""
    for sign, side in ((1.0, 'Left'), (-1.0, 'Right')):
        # 1) Continuous thigh & upper knee (smoothly skinned Hips -> UpperLeg -> LowerLeg).
        thigh_slices: list[tuple[float, float, float, float, float]] = [
            # (z, rx, ry, x_center, y_center)
            (0.955, 0.068, 0.072, sign * 0.082, 0.002),
            (0.865, 0.069, 0.073, sign * 0.086, 0.000),
            (0.750, 0.061, 0.064, sign * 0.085, -0.005),
            (0.630, 0.052, 0.054, sign * 0.084, -0.011),
            (0.525, 0.046, 0.048, sign * 0.084, -0.015),  # knee
            (0.455, 0.047, 0.050, sign * 0.083, -0.008),  # overlaps smoothly into boot cuff
        ]
        n_l = 20
        t_rings: list[list[bmesh.types.BMVert]] = []
        t_vs: list[float] = []
        for idx, (z, rx, ry, xc, yc) in enumerate(thigh_slices):
            w: dict[str, float] = {}
            if z > 0.84:
                w['Hips'] = _smoothstep(0.84, 0.96, z) * 0.65
            w[f'{side}UpperLeg'] = _smoothstep(0.46, 0.56, z)
            w[f'{side}LowerLeg'] = 1.0 - _smoothstep(0.46, 0.56, z)
            ring = []
            for j in range(n_l):
                th = 2.0 * math.pi * j / n_l
                ring.append(_new_vert(b, Vector((xc + rx * math.sin(th), yc + ry * math.cos(th), z)), w))
            t_rings.append(ring)
            t_vs.append(idx / (len(thigh_slices) - 1))
        _loft_closed(
            b,
            t_rings,
            t_vs,
            'suit',
            cap_start=True,
            cap_end=False,
            cap_start_weights={'Hips': 0.5, f'{side}UpperLeg': 0.5},
        )

        # 2) Sculpted knee-high pilgrim boot shaft (angled gothic knee cuff -> contoured calf -> slim ankle).
        boot_slices: list[tuple[float, float, float, float, float, float]] = [
            # (z, rx, ry_f, ry_b, xc, yc)
            (0.555, 0.054, 0.058, 0.052, sign * 0.084, -0.014),  # flared angled knee-cuff
            (0.495, 0.050, 0.052, 0.050, sign * 0.084, -0.012),
            (0.400, 0.050, 0.048, 0.058, sign * 0.083, -0.002),  # sculpted calf curve
            (0.285, 0.042, 0.042, 0.048, sign * 0.083, 0.003),
            (0.175, 0.034, 0.036, 0.038, sign * 0.082, 0.006),
            (0.088, 0.032, 0.035, 0.035, sign * 0.082, 0.007),  # slim ankle joint
            (0.055, 0.030, 0.034, 0.032, sign * 0.082, 0.006),  # tucked smoothly into boot foot
        ]
        b_rings: list[list[bmesh.types.BMVert]] = []
        b_vs: list[float] = []
        for idx, (z, rx, ry_f, ry_b, xc, yc) in enumerate(boot_slices):
            w = {}
            w[f'{side}UpperLeg'] = _smoothstep(0.48, 0.56, z) * 0.55
            foot_w = 1.0 - _smoothstep(0.055, 0.135, z)
            w[f'{side}Foot'] = foot_w
            w[f'{side}LowerLeg'] = max(0.0, 1.0 - foot_w - w[f'{side}UpperLeg'])
            ring = []
            for j in range(n_l):
                th = 2.0 * math.pi * j / n_l
                sx, cy = math.sin(th), math.cos(th)
                ry = ry_b if cy >= 0.0 else ry_f
                # Angled gothic knee-guard peak at the front of the boot cuff
                z_mod = z + (0.036 * max(0.0, -cy) ** 2 - 0.018 * max(0.0, cy)) * (
                    1.0 if idx == 0 else (0.45 if idx == 1 else 0.0)
                )
                shin_ridge = 0.005 * max(0.0, -cy) ** 4
                ring.append(_new_vert(b, Vector((xc + rx * sx, yc + (ry + shin_ridge) * cy, z_mod)), w))
            b_rings.append(ring)
            b_vs.append(idx / (len(boot_slices) - 1))
        _loft_closed(
            b,
            b_rings,
            b_vs,
            'boots',
            cap_start=True,
            cap_end=False,
            cap_start_weights={f'{side}UpperLeg': 0.5, f'{side}LowerLeg': 0.5},
        )

        # 3) Sleek sculpted boot foot & tapered toe + integrated athletic heel (rigid Foot -> smooth Toes bend!).
        foot_stations: list[tuple[float, float, float, float]] = [
            # (y, half_width_x, z_bottom, z_top)
            (0.044, 0.027, 0.012, 0.084),  # heel back
            (0.014, 0.032, 0.000, 0.092),  # heel base (touches Z = 0!)
            (-0.035, 0.031, 0.016, 0.078),  # sleek arch cut
            (-0.088, 0.036, 0.000, 0.062),  # ball of foot (touches Z = 0!)
            (-0.145, 0.034, 0.000, 0.044),  # forefoot
            (-0.192, 0.022, 0.004, 0.030),  # sleek tapered toe
            (-0.216, 0.011, 0.010, 0.022),  # pointed boot tip
        ]
        n_f = 16
        f_rings: list[list[bmesh.types.BMVert]] = []
        f_vs: list[float] = []
        xc = sign * 0.082
        for idx, (y, rx, zb, zt) in enumerate(foot_stations):
            w = {}
            toe_w = _smoothstep(-0.105, -0.155, y)
            w[f'{side}Toes'] = toe_w
            w[f'{side}Foot'] = 1.0 - toe_w
            zc = 0.5 * (zb + zt)
            rz = 0.5 * (zt - zb)
            ring = []
            for j in range(n_f):
                th = 2.0 * math.pi * j / n_f
                sx, cz = math.sin(th), math.cos(th)
                z = zc + rz * (cz if cz > 0.0 else -math.pow(-cz, 0.55))
                x = xc + rx * sx
                ring.append(_new_vert(b, Vector((x, y, z)), w))
            f_rings.append(ring)
            f_vs.append(idx / (len(foot_stations) - 1))
        _loft_closed(
            b,
            f_rings,
            f_vs,
            'boots',
            cap_start=True,
            cap_end=True,
            cap_start_weights={f'{side}Foot': 1.0},
            cap_end_weights={f'{side}Toes': 1.0},
            cap_push=(0.006, 0.006),
        )

        # Integrated boot heel block (deeply rooted into Foot so it never separates under extreme ankle bend).
        hw_heel = {f'{side}Foot': 1.0}
        heel_rings: list[list[bmesh.types.BMVert]] = []
        for z, rx, ry, yc in ((0.000, 0.016, 0.019, 0.016), (0.020, 0.019, 0.022, 0.015), (0.048, 0.024, 0.026, 0.014)):
            ring = []
            for j in range(10):
                th = 2.0 * math.pi * j / 10
                ring.append(_new_vert(b, Vector((xc + rx * math.sin(th), yc + ry * math.cos(th), z)), hw_heel))
            heel_rings.append(ring)
        _loft_closed(
            b,
            heel_rings,
            [0.85, 0.92, 0.98],
            'boots',
            cap_start=True,
            cap_end=True,
            cap_start_weights=hw_heel,
            cap_end_weights=hw_heel,
        )


def material(
    name: str,
    color: tuple[float, float, float],
    roughness: float,
    metallic: float,
    image_path: str | None = None,
) -> bpy.types.Material:
    """Create a Principled BSDF material (optionally wired to a baked painted PNG for Blender previews)."""
    made = bpy.data.materials.new(name)
    made.use_nodes = True
    tree = made.node_tree
    assert tree is not None
    shader = tree.nodes['Principled BSDF']
    shader.inputs['Base Color'].default_value = (*color, 1.0)  # type: ignore[attr-defined]
    shader.inputs['Roughness'].default_value = roughness  # type: ignore[attr-defined]
    shader.inputs['Metallic'].default_value = metallic  # type: ignore[attr-defined]
    if image_path is not None:
        tex = tree.nodes.new('ShaderNodeTexImage')
        tex.image = bpy.data.images.load(image_path, check_existing=True)  # type: ignore[attr-defined]
        tree.links.new(tex.outputs['Color'], shader.inputs['Base Color'])
    return made


def build(rig: bpy.types.Object, albedo_path: str | None = None) -> bpy.types.Object:
    """Build the unified sculpted pilgrim mesh and bind it smoothly to `rig`."""
    mesh = bpy.data.meshes.new('Body')
    obj = bpy.data.objects.new('Body', mesh)
    scene = bpy.context.scene
    assert scene is not None
    scene.collection.objects.link(obj)
    obj.parent = rig
    groups = {bone.name: obj.vertex_groups.new(name=bone.name).index for bone in skeleton.BONES}

    bm = bmesh.new()
    deform = bm.verts.layers.deform.verify()
    uv = bm.loops.layers.uv.new('UVMap')
    uv2 = bm.loops.layers.uv.new('UV2')
    builder = _Builder(bm, deform, uv, uv2, groups)

    _build_torso(builder)
    _build_collar_and_mantle(builder)
    _build_coat_tails_and_scarf(builder)
    _build_head_and_hair(builder)
    _build_arms(builder)
    _build_legs_and_boots(builder)

    # Ensure consistent outward-facing normals across all sculpted shells & panels.
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    bm.normal_update()
    bm.to_mesh(mesh)
    bm.free()

    mesh.materials.append(material('PilgrimBody', (0.14, 0.16, 0.24), 0.72, 0.0, albedo_path))

    modifier = obj.modifiers.new('Skeleton', 'ARMATURE')
    assert isinstance(modifier, bpy.types.ArmatureModifier)
    modifier.object = rig
    return obj
