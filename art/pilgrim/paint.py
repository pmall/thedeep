"""Bakes the pilgrim's hand-painted riso-gouache textures from the sculpted mesh (body.py).

Writes two 1024x1024 mipmapped PNG textures into assets/pilgrim/:
- pilgrim_albedo.png: rich painterly gouache base color harmonized with the painted-riso palette — velvety
  Prussian-indigo/twilight-slate coat & boots, deeper ink-navy undersuit, warm parchment-ivory layered hair &
  flowing scarf with an indigo/orchid hem border, soft warm-porcelain face, and subtle orchid-magenta clasp/visor
  accent, modulated by directional brushwork, watercolor wash, and baked 3D ambient occlusion.
- pilgrim_detail.png:
    R = surface roughness (0.85 cloth/hair, 0.45 boots/porcelain, 0.35 trim)
    G = baked 3D ambient occlusion (0 deep crevice, 1 open)
    B = emission mask (1 on the blindfold's central optical slit and sternum pilgrim clasp jewel, 0 elsewhere)
    A = hand-inked detail mask (garment seams, lapels, hem borders, hair lock grooves, boot straps)

Running directly inside Blender's Python uses numpy and Blender's BVHTree (zero external dependencies) and writes
straight through bpy.data.images.
"""

import math
import os
from typing import Any

import bpy
import numpy as np  # type: ignore[import-not-found]
from body import UV_ZONES
from mathutils import Vector
from mathutils.bvhtree import BVHTree

type Array = Any

SIZE = 1024
"""Texture resolution, pixels (square)."""


def _cross(a: Vector, b: Vector) -> Vector:
    return Vector((a.y * b.z - a.z * b.y, a.z * b.x - a.x * b.z, a.x * b.y - a.y * b.x))


def _hash2(ix: Array, iy: Array, seed: float = 0.0) -> Array:
    n = np.sin(ix * 127.1 + iy * 311.7 + seed * 74.7) * 43758.5453123
    return n - np.floor(n)


def _value_noise(x: Array, y: Array, seed: float = 0.0) -> Array:
    ix = np.floor(x)
    iy = np.floor(y)
    fx = x - ix
    fy = y - iy
    ux = fx * fx * (3.0 - 2.0 * fx)
    uy = fy * fy * (3.0 - 2.0 * fy)
    a = _hash2(ix, iy, seed)
    b = _hash2(ix + 1.0, iy, seed)
    c = _hash2(ix, iy + 1.0, seed)
    d = _hash2(ix + 1.0, iy + 1.0, seed)
    return (a * (1.0 - ux) + b * ux) * (1.0 - uy) + (c * (1.0 - ux) + d * ux) * uy


def _fbm(x: Array, y: Array, octaves: int = 3, seed: float = 0.0) -> Array:
    total = np.zeros_like(x, dtype=np.float32)
    amp = 0.55
    freq = 1.0
    norm = 0.0
    for k in range(octaves):
        total += amp * _value_noise(x * freq, y * freq, seed + k * 19.3)
        norm += amp
        amp *= 0.5
        freq *= 2.13
    return total / max(norm, 1e-6)


def _gouache_dabs(
    u: Array,
    v: Array,
    scale_u: float,
    scale_v: float,
    angle: float = 0.15,
    seed: float = 1.0,
) -> Array:
    """Two-patch organic painterly gouache brushstrokes (no regular grid tiling), returning values in [-0.5, 0.5]."""

    def layer(ang: float, s: float) -> Array:
        ca, sa = math.cos(ang), math.sin(ang)
        drift = (_value_noise(u * 2.2, v * 2.2, s + 1.0) - 0.5) * 0.45
        ru = (ca * u + sa * v + drift * 0.08) * scale_u
        rv = (-sa * u + ca * v - drift * 0.08) * scale_v
        row = np.floor(ru)
        wobble = (_value_noise(ru * 1.4, rv * 0.8, s + 3.0) - 0.5) * 0.9
        col = np.floor(rv + _hash2(row, np.zeros_like(row), s + 7.0) * 7.0 + wobble)
        dab = _hash2(row, col, s + 13.0)
        return np.floor(dab * 4.0) / 3.0 - 0.5

    one = layer(angle + 0.35, seed)
    two = layer(angle - 0.52, seed + 41.0)
    patch = _value_noise(u * 4.5, v * 4.5, seed + 77.0)
    mix_p = np.clip((patch - 0.46) / 0.08, 0.0, 1.0)
    combined = one * (1.0 - mix_p) + two * mix_p
    bristle = (_fbm(u * scale_u * 0.7, v * scale_v * 0.7, 2, seed + 93.0) - 0.5) * 0.35
    return np.clip(combined * 0.72 + bristle, -0.5, 0.5)


def _bake_vertex_ao(mesh_obj: bpy.types.Object, samples: int = 28, max_dist: float = 0.42) -> Array:
    """Compute smooth hemisphere ambient occlusion per mesh vertex via Blender's BVHTree."""
    depsgraph = bpy.context.evaluated_depsgraph_get()
    obj_any: Any = mesh_obj
    bvh = BVHTree.FromObject(obj_any, depsgraph)
    mesh = mesh_obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    n_verts = len(mesh.vertices)
    ao = np.ones(n_verts, dtype=np.float32)

    # Golden-angle Fibonacci hemisphere directions in local tangent space.
    golden = math.pi * (3.0 - math.sqrt(5.0))
    dirs: list[tuple[float, float, float]] = []
    for k in range(samples):
        z = (k + 0.5) / samples
        r = math.sqrt(max(0.0, 1.0 - z * z))
        theta = golden * k
        dirs.append((r * math.cos(theta), r * math.sin(theta), z))

    for i, vert in enumerate(mesh.vertices):
        pos = vert.co
        nrm = vert.normal.normalized()
        if nrm.length < 1e-4:
            continue
        ref = Vector((0.0, 0.0, 1.0)) if abs(nrm.z) < 0.9 else Vector((1.0, 0.0, 0.0))
        tang = _cross(nrm, ref).normalized()
        bitang = _cross(nrm, tang).normalized()
        origin = pos + nrm * 0.004
        occluded = 0.0
        for dx, dy, dz in dirs:
            ray_dir = (tang * dx + bitang * dy + nrm * dz).normalized()
            _, _, _, dist = bvh.ray_cast(origin, ray_dir, max_dist)
            if dist is not None:
                # Closer hits occlude more strongly (soft crease darkening).
                occluded += 1.0 - (dist / max_dist) * 0.65
        ao[i] = max(0.22, 1.0 - (occluded / samples) * 0.92)
    return ao


def _rasterize_ao_to_uv(mesh_obj: bpy.types.Object, vert_ao: Array, size: int) -> Array:
    """Rasterize per-vertex AO onto the UV0 texture atlas with simple dilation along island seams."""
    mesh = mesh_obj.data
    assert isinstance(mesh, bpy.types.Mesh)
    mesh.calc_loop_triangles()
    uv_layer = mesh.uv_layers.active
    assert uv_layer is not None
    uvs = uv_layer.data

    accum = np.zeros((size, size), dtype=np.float32)
    weight = np.zeros((size, size), dtype=np.float32)

    for tri in mesh.loop_triangles:
        tri_any: Any = tri
        ls: tuple[int, int, int] = tuple(tri_any.loops)
        vs: tuple[int, int, int] = tuple(tri_any.vertices)
        # Remember UV v was stored flipped (1 - v) for glTF; pixel row 0 is v_logical = 0 (top).
        pts = [(uvs[ls[k]].uv[0] * (size - 1), (1.0 - uvs[ls[k]].uv[1]) * (size - 1)) for k in range(3)]
        a0, a1, a2 = float(vert_ao[vs[0]]), float(vert_ao[vs[1]]), float(vert_ao[vs[2]])
        x0, y0 = pts[0]
        x1, y1 = pts[1]
        x2, y2 = pts[2]
        min_x = max(0, math.floor(min(x0, x1, x2)))
        max_x = min(size - 1, math.ceil(max(x0, x1, x2)))
        min_y = max(0, math.floor(min(y0, y1, y2)))
        max_y = min(size - 1, math.ceil(max(y0, y1, y2)))
        if min_x > max_x or min_y > max_y:
            continue
        denom = (y1 - y2) * (x0 - x2) + (x2 - x1) * (y0 - y2)
        if abs(denom) < 1e-6:
            continue
        inv_d = 1.0 / denom
        xs = np.arange(min_x, max_x + 1, dtype=np.float32)[None, :]
        ys = np.arange(min_y, max_y + 1, dtype=np.float32)[:, None]
        w0 = ((y1 - y2) * (xs - x2) + (x2 - x1) * (ys - y2)) * inv_d
        w1 = ((y2 - y0) * (xs - x2) + (x0 - x2) * (ys - y2)) * inv_d
        w2 = 1.0 - w0 - w1
        inside = (w0 >= -0.02) & (w1 >= -0.02) & (w2 >= -0.02)
        if not np.any(inside):
            continue
        val = w0 * a0 + w1 * a1 + w2 * a2
        sub_acc = accum[min_y : max_y + 1, min_x : max_x + 1]
        sub_w = weight[min_y : max_y + 1, min_x : max_x + 1]
        sub_acc[inside] += val[inside]
        sub_w[inside] += 1.0

    filled = weight > 0.0
    out = np.ones((size, size), dtype=np.float32)
    out[filled] = accum[filled] / weight[filled]
    # 3-pass dilation into empty margin pixels so mipmaps never bleed white/black seams.
    mask = filled.copy()
    for _ in range(4):
        pad = np.pad(out, 1, mode='edge')
        mpad = np.pad(mask, 1, mode='edge')
        acc_n = np.zeros_like(out)
        cnt_n = np.zeros_like(out)
        for dy, dx in ((-1, 0), (1, 0), (0, -1), (0, 1)):
            nb_m = mpad[1 + dy : 1 + dy + size, 1 + dx : 1 + dx + size]
            nb_v = pad[1 + dy : 1 + dy + size, 1 + dx : 1 + dx + size]
            acc_n += nb_v * nb_m
            cnt_n += nb_m
        fill_now = (~mask) & (cnt_n > 0)
        out[fill_now] = acc_n[fill_now] / cnt_n[fill_now]
        mask[fill_now] = True
    # Soft 3x3 box blur for velvety painterly AO transitions
    p = np.pad(out, 1, mode='edge')
    out = (
        p[:-2, :-2]
        + p[:-2, 1:-1]
        + p[:-2, 2:]
        + p[1:-1, :-2]
        + p[1:-1, 1:-1] * 2.0
        + p[1:-1, 2:]
        + p[2:, :-2]
        + p[2:, 1:-1]
        + p[2:, 2:]
    ) / 10.0
    return np.clip(out, 0.25, 1.0)


def _save_png(path: str, rgba: Array, colorspace: str = 'sRGB') -> None:
    """Save an (H, W, 4) float32 array in [0, 1] (row 0 = top) to a PNG via Blender."""
    h, w, _ = rgba.shape
    img = bpy.data.images.new('_paint_tmp', width=w, height=h, alpha=True, float_buffer=False)
    cs: Any = img.colorspace_settings
    assert cs is not None
    cs.name = colorspace
    # Blender stores image pixels bottom-row-first.
    flipped = np.ascontiguousarray(rgba[::-1, :, :], dtype=np.float32)
    img.pixels.foreach_set(flipped.ravel())
    img.filepath_raw = path
    img.file_format = 'PNG'
    img.save()
    bpy.data.images.remove(img)


def _fill_zone(
    albedo: Array,
    detail: Array,
    zone: str,
    pad: int = 8,
) -> tuple[slice, slice, Array, Array]:
    """Return padded pixel slices and normalized local (u, v) grids in [0, 1] for `zone`."""
    u0, v0, u1, v1 = UV_ZONES[zone]
    x0 = max(0, int(u0 * SIZE) - pad)
    x1 = min(SIZE, int(u1 * SIZE) + pad)
    y0 = max(0, int(v0 * SIZE) - pad)
    y1 = min(SIZE, int(v1 * SIZE) + pad)
    xs = (np.arange(x0, x1, dtype=np.float32) / SIZE - u0) / max(u1 - u0, 1e-6)
    ys = (np.arange(y0, y1, dtype=np.float32) / SIZE - v0) / max(v1 - v0, 1e-6)
    uu, vv = np.meshgrid(np.clip(xs, 0.0, 1.0), np.clip(ys, 0.0, 1.0))
    return slice(y0, y1), slice(x0, x1), uu, vv


def bake(mesh_obj: bpy.types.Object, out_dir: str) -> tuple[str, str]:
    """Bake pilgrim_albedo.png and pilgrim_detail.png into `out_dir` and return their paths."""
    os.makedirs(out_dir, exist_ok=True)
    albedo_path = os.path.join(out_dir, 'pilgrim_albedo.png')
    detail_path = os.path.join(out_dir, 'pilgrim_detail.png')

    # Base canvas: twilight-indigo so any unused margin blends cleanly under mipmapping.
    albedo = np.zeros((SIZE, SIZE, 4), dtype=np.float32)
    albedo[:, :, :3] = np.array([0.14, 0.16, 0.25], dtype=np.float32)
    albedo[:, :, 3] = 1.0

    # Detail channels: R=roughness, G=AO, B=emission, A=ink line mask
    detail = np.zeros((SIZE, SIZE, 4), dtype=np.float32)
    detail[:, :, 0] = 0.78
    detail[:, :, 1] = 1.0
    detail[:, :, 2] = 0.0
    detail[:, :, 3] = 0.0

    # 1) COAT BODICE & COLLAR: velvety painted Prussian-indigo / slate-violet with vertical seam pleats & crisp lapel trim.
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'coat')
    dab = _gouache_dabs(uu, vv, 14.0, 7.0, 0.18, seed=1.1)
    wash = _fbm(uu * 4.0, vv * 4.0, 3, seed=2.2) - 0.5
    dark_col = np.array([0.18, 0.21, 0.34], dtype=np.float32)
    lit_col = np.array([0.36, 0.40, 0.56], dtype=np.float32)
    grad = np.clip(0.30 + 0.52 * vv + dab * 0.42 + wash * 0.28, 0.0, 1.0)
    base = dark_col + (lit_col - dark_col) * grad[:, :, None]
    seam = np.exp(-((((uu * 6.0) % 1.0 - 0.5) / 0.045) ** 2)) * 0.48
    trim = np.clip((vv - 0.90) / 0.04, 0.0, 1.0) * (1.0 - np.clip((vv - 0.97) / 0.03, 0.0, 1.0))
    trim_col = np.array([0.92, 0.89, 0.86], dtype=np.float32)
    base = base * (1.0 - trim[:, :, None] * 0.88) + trim_col * (trim[:, :, None] * 0.88)
    albedo[ys, xs, :3] = np.clip(base, 0.0, 1.0)
    detail[ys, xs, 0] = 0.78 - 0.25 * trim
    detail[ys, xs, 3] = np.clip(seam + np.exp(-(((vv - 0.89) / 0.015) ** 2)) * 0.65, 0.0, 1.0)

    # 2) SPLIT COAT TAILS: deep twilight-indigo wool with sculpted vertical pleat shadows & silver-parchment hem band!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'tails')
    dab = _gouache_dabs(uu, vv, 10.0, 16.0, 0.08, seed=4.3)
    wash = _fbm(uu * 5.0, vv * 6.0, 3, seed=5.4) - 0.5
    pleat = np.cos(uu * math.pi * 6.0) * 0.5 + 0.5
    t_dark = np.array([0.16, 0.19, 0.32], dtype=np.float32)
    t_mid = np.array([0.36, 0.40, 0.56], dtype=np.float32)
    t_mix = np.clip(0.34 + 0.32 * pleat * vv + 0.36 * dab + 0.22 * wash - 0.10 * vv, 0.0, 1.0)
    t_col = t_dark + (t_mid - t_dark) * t_mix[:, :, None]
    hem_silver = np.exp(-(((vv - 0.92) / 0.024) ** 2))
    hem_orchid = np.exp(-(((vv - 0.865) / 0.011) ** 2))
    silver_col = np.array([0.92, 0.89, 0.86], dtype=np.float32)
    orchid_col = np.array([0.84, 0.48, 0.94], dtype=np.float32)
    t_col = t_col * (1.0 - hem_silver[:, :, None] * 0.88) + silver_col * (hem_silver[:, :, None] * 0.88)
    t_col = t_col * (1.0 - hem_orchid[:, :, None] * 0.78) + orchid_col * (hem_orchid[:, :, None] * 0.78)
    t_ink = np.clip((1.0 - pleat) ** 4 * 0.52 * vv + np.exp(-(((vv - 0.955) / 0.012) ** 2)) * 0.68, 0.0, 1.0)
    albedo[ys, xs, :3] = np.clip(t_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.84 - 0.20 * hem_silver
    detail[ys, xs, 3] = t_ink

    # 3) SHOULDER MANTLE / CAPELET: luminous painted slate-indigo so the upper silhouette gleams cleanly even in shade!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'mantle')
    dab = _gouache_dabs(uu, vv, 14.0, 9.0, -0.12, seed=7.1)
    wash = _fbm(uu * 6.0, vv * 4.0, 3, seed=8.2) - 0.5
    pleat = np.cos(uu * math.pi * 16.0) * 0.5 + 0.5
    m_dark = np.array([0.23, 0.26, 0.41], dtype=np.float32)
    m_lit = np.array([0.44, 0.48, 0.65], dtype=np.float32)
    m_mix = np.clip(0.38 + 0.28 * pleat + 0.38 * dab + 0.20 * wash, 0.0, 1.0)
    m_col = m_dark + (m_lit - m_dark) * m_mix[:, :, None]
    m_trim = np.clip((vv - 0.86) / 0.04, 0.0, 1.0) * (1.0 - np.clip((vv - 0.96) / 0.04, 0.0, 1.0))
    m_col = m_col * (1.0 - m_trim[:, :, None] * 0.90) + np.array([0.94, 0.91, 0.87], dtype=np.float32) * (
        m_trim[:, :, None] * 0.90
    )
    m_ink = np.clip((1.0 - pleat) ** 4 * 0.42 * vv + np.exp(-(((vv - 0.84) / 0.018) ** 2)) * 0.70, 0.0, 1.0)
    albedo[ys, xs, :3] = np.clip(m_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.76 - 0.20 * m_trim
    detail[ys, xs, 3] = m_ink

    # 4) KNEE-HIGH PILGRIM BOOTS: sculpted twilight-slate leather with crisp pale silver knee cuff & ankle clasp.
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'boots')
    dab = _gouache_dabs(uu, vv, 11.0, 11.0, 0.22, seed=10.5)
    b_dark = np.array([0.16, 0.18, 0.30], dtype=np.float32)
    b_lit = np.array([0.35, 0.38, 0.54], dtype=np.float32)
    b_mix = np.clip(0.35 + 0.42 * dab + 0.22 * (1.0 - vv), 0.0, 1.0)
    b_col = b_dark + (b_lit - b_dark) * b_mix[:, :, None]
    knee_trim = np.exp(-(((vv - 0.07) / 0.030) ** 2))
    ankle_trim = np.exp(-(((vv - 0.86) / 0.020) ** 2))
    b_trim = np.clip(knee_trim + ankle_trim * 0.85, 0.0, 1.0)
    b_col = b_col * (1.0 - b_trim[:, :, None] * 0.88) + np.array([0.90, 0.88, 0.86], dtype=np.float32) * (
        b_trim[:, :, None] * 0.88
    )
    b_ink = np.clip(
        np.exp(-(((vv - 0.11) / 0.015) ** 2)) * 0.68 + np.exp(-(((vv - 0.82) / 0.015) ** 2)) * 0.50, 0.0, 1.0
    )
    albedo[ys, xs, :3] = np.clip(b_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.44 - 0.10 * b_trim
    detail[ys, xs, 3] = b_ink

    # 5) UNDERSUIT / SLEEVES / STOCKINGS / GLOVES: deeper velvet ink-navy so coat & boots read crisply over them!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'suit')
    dab = _gouache_dabs(uu, vv, 12.0, 12.0, -0.25, seed=14.0)
    s_dark = np.array([0.11, 0.13, 0.23], dtype=np.float32)
    s_lit = np.array([0.25, 0.28, 0.42], dtype=np.float32)
    s_col = s_dark + (s_lit - s_dark) * np.clip(0.38 + 0.45 * dab, 0.0, 1.0)[:, :, None]
    albedo[ys, xs, :3] = np.clip(s_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.72
    detail[ys, xs, 3] = 0.10

    # 6) LAYERED SILVER-IVORY HAIR: bright warm riso-paper cream with soft lavender troughs & clean painted strands!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'hair')
    strand = _fbm(uu * 28.0, vv * 4.0, 3, seed=21.0)
    dab_h = _gouache_dabs(uu, vv, 24.0, 6.0, 0.04, seed=22.4)
    h_shadow = np.array([0.74, 0.72, 0.83], dtype=np.float32)
    h_light = np.array([0.98, 0.95, 0.91], dtype=np.float32)
    sheen = np.exp(-(((vv - 0.34) / 0.20) ** 2)) * 0.28
    h_mix = np.clip(0.54 + 0.30 * strand + 0.20 * dab_h + sheen - 0.12 * vv * vv, 0.0, 1.0)
    h_col = h_shadow + (h_light - h_shadow) * h_mix[:, :, None]
    h_groove = np.clip((0.32 - strand) * 2.3, 0.0, 1.0) ** 2 * 0.36
    albedo[ys, xs, :3] = np.clip(h_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.62
    detail[ys, xs, 3] = h_groove

    # 7) FLOWING PILGRIM SCARF / COLLAR LINING: bright warm parchment-ivory cloth with indigo edges & orchid tip band!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'scarf')
    dab_sc = _gouache_dabs(uu, vv, 10.0, 18.0, 0.10, seed=31.0)
    wash_sc = _fbm(uu * 5.0, vv * 9.0, 3, seed=32.5) - 0.5
    sc_shadow = np.array([0.82, 0.78, 0.82], dtype=np.float32)
    sc_light = np.array([0.99, 0.96, 0.91], dtype=np.float32)
    sc_col = sc_shadow + (sc_light - sc_shadow) * np.clip(0.62 + 0.28 * dab_sc + 0.20 * wash_sc, 0.0, 1.0)[:, :, None]
    edge_band = np.exp(-(((uu - 0.10) / 0.026) ** 2)) + np.exp(-(((uu - 0.90) / 0.026) ** 2))
    edge_band = np.clip(edge_band, 0.0, 1.0)
    sc_col = sc_col * (1.0 - edge_band[:, :, None] * 0.60) + np.array([0.20, 0.21, 0.36], dtype=np.float32) * (
        edge_band[:, :, None] * 0.60
    )
    tip_band = np.exp(-(((vv - 0.85) / 0.032) ** 2))
    tip_line = np.exp(-(((vv - 0.78) / 0.010) ** 2))
    sc_col = sc_col * (1.0 - tip_band[:, :, None] * 0.78) + np.array([0.82, 0.42, 0.94], dtype=np.float32) * (
        tip_band[:, :, None] * 0.78
    )
    sc_col = sc_col * (1.0 - tip_line[:, :, None] * 0.50) + np.array([0.20, 0.20, 0.35], dtype=np.float32) * (
        tip_line[:, :, None] * 0.50
    )
    albedo[ys, xs, :3] = np.clip(sc_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.85
    detail[ys, xs, 3] = np.clip(edge_band * 0.36 + tip_line * 0.45, 0.0, 1.0)

    # 8) PORCELAIN FACE & NECK: luminous warm alabaster ceramic with gentle lavender lower-jaw shading.
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'face')
    wash_f = _fbm(uu * 4.0, vv * 4.0, 2, seed=41.0) - 0.5
    f_shadow = np.array([0.84, 0.80, 0.84], dtype=np.float32)
    f_light = np.array([0.98, 0.94, 0.89], dtype=np.float32)
    f_col = f_shadow + (f_light - f_shadow) * np.clip(0.62 + 0.26 * vv + 0.14 * wash_f, 0.0, 1.0)[:, :, None]
    albedo[ys, xs, :3] = np.clip(f_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.52
    detail[ys, xs, 3] = 0.04

    # 9) BLINDFOLD / VISOR WRAP: sleek deep indigo wrap + razor-fine orchid-magenta optical slit across front!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'blindfold')
    dab_bf = _gouache_dabs(uu, vv, 12.0, 6.0, 0.35, seed=51.0)
    bf_col = (
        np.array([0.13, 0.14, 0.24], dtype=np.float32)
        + np.array([0.10, 0.11, 0.18], dtype=np.float32) * np.clip(0.4 + dab_bf, 0.0, 1.0)[:, :, None]
    )
    front_span = np.clip(1.0 - np.abs(uu - 0.5) / 0.19, 0.0, 1.0)
    slit = np.exp(-(((vv - 0.50) / 0.075) ** 2)) * np.sqrt(front_span)
    glow_col = np.array([0.90, 0.58, 1.00], dtype=np.float32)
    bf_col = bf_col * (1.0 - slit[:, :, None]) + glow_col * slit[:, :, None]
    albedo[ys, xs, :3] = np.clip(bf_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.42
    detail[ys, xs, 2] = slit
    detail[ys, xs, 3] = np.clip(
        np.exp(-(((vv - 0.10) / 0.05) ** 2)) * 0.55 + np.exp(-(((vv - 0.90) / 0.05) ** 2)) * 0.55, 0.0, 1.0
    )

    # 10) ACCENT / SASH / PILGRIM CLASP: left half = brushed aged silver-slate sash & trim, right half = luminous orchid gem!
    ys, xs, uu, vv = _fill_zone(albedo, detail, 'accent')
    dab_ac = _gouache_dabs(uu, vv, 10.0, 6.0, 0.1, seed=61.0)
    gem = np.clip((uu - 0.56) / 0.06, 0.0, 1.0)
    sash_base = (
        np.array([0.36, 0.38, 0.52], dtype=np.float32)
        + np.array([0.18, 0.18, 0.20], dtype=np.float32) * np.clip(0.5 + dab_ac, 0.0, 1.0)[:, :, None]
    )
    sash_trim = np.exp(-(((vv - 0.12) / 0.06) ** 2)) + np.exp(-(((vv - 0.88) / 0.06) ** 2))
    sash_col = sash_base * (1.0 - np.clip(sash_trim, 0.0, 1.0)[:, :, None] * 0.72) + np.array(
        [0.92, 0.90, 0.88], dtype=np.float32
    ) * (np.clip(sash_trim, 0.0, 1.0)[:, :, None] * 0.72)
    gem_col = np.array([0.88, 0.52, 1.00], dtype=np.float32)
    ac_col = sash_col * (1.0 - gem[:, :, None]) + gem_col * gem[:, :, None]
    albedo[ys, xs, :3] = np.clip(ac_col, 0.0, 1.0)
    detail[ys, xs, 0] = 0.36
    detail[ys, xs, 2] = gem * 0.95
    detail[ys, xs, 3] = (1.0 - gem) * 0.26

    # 11) Bake true 3D BVH Ambient Occlusion gently (so hair & scarf stay luminous even inside cast shadows!).
    vert_ao = _bake_vertex_ao(mesh_obj)
    ao_map = _rasterize_ao_to_uv(mesh_obj, vert_ao, SIZE)
    detail[:, :, 1] = ao_map
    luma_px = albedo[:, :, 0] * 0.2126 + albedo[:, :, 1] * 0.7152 + albedo[:, :, 2] * 0.0722
    ao_tint = np.array([0.22, 0.20, 0.38], dtype=np.float32)
    ao_weight = np.where(luma_px > 0.55, 0.20, 0.36)
    ao_strength = (1.0 - ao_map) * ao_weight
    albedo[:, :, :3] = albedo[:, :, :3] * (1.0 - ao_strength[:, :, None]) + ao_tint * ao_strength[:, :, None]

    ink_tint = np.array([0.09, 0.085, 0.18], dtype=np.float32)
    ink_mix = detail[:, :, 3] * 0.30
    albedo[:, :, :3] = albedo[:, :, :3] * (1.0 - ink_mix[:, :, None]) + ink_tint * ink_mix[:, :, None]

    _save_png(albedo_path, np.clip(albedo, 0.0, 1.0), colorspace='sRGB')
    _save_png(detail_path, np.clip(detail, 0.0, 1.0), colorspace='Non-Color')
    return albedo_path, detail_path
