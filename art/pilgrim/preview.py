"""Renders turnarounds, close-ups, and animation contact sheets directly from assets/pilgrim/pilgrim.glb.

    blender --background --factory-startup --python art/pilgrim/preview.py -- OUT_DIR [--glb FILE] [--frames N] [CLIP ...]
    blender ... preview.py -- OUT_DIR --turnaround [CLIP]

Outputs under OUT_DIR (place in lookdev/, emptied before finishing: instructions/testing.md#lookdev-clear).
"""

import array
import math
import os
import sys

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import body

GLB = os.path.join(os.path.dirname(os.path.dirname(HERE)), 'assets', 'pilgrim', 'pilgrim.glb')
WIDTH, HEIGHT = 260, 340
VIEWS = (
    (Vector((-6.0, 0.0, 0.95)), True, Vector((-0.82, 1.0, -2.0)), 0.13),
    (Vector((-3.6, -4.8, 1.3)), False, Vector((-0.50, 0.62, -2.0)), 0.08),
)


def _scene() -> bpy.types.Scene:
    scene = bpy.context.scene
    assert scene is not None
    return scene


def _add(obj: bpy.types.Object) -> bpy.types.Object:
    _scene().collection.objects.link(obj)
    return obj


def _box(
    name: str, at: tuple[float, float, float], size: tuple[float, float, float], surface: bpy.types.Material
) -> None:
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=at)
    box = bpy.context.object
    assert box is not None and isinstance(box.data, bpy.types.Mesh)
    box.name = name
    box.scale = size
    box.data.materials.append(surface)


def _setup(glb: str) -> tuple[bpy.types.Object, bpy.types.Object]:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    _scene().render.fps = 60
    bpy.ops.import_scene.gltf(filepath=glb)
    rigs = [o for o in bpy.data.objects if o.type == 'ARMATURE']
    assert len(rigs) == 1, 'one armature expected in export'
    albedo_path = os.path.join(os.path.dirname(glb), 'pilgrim_albedo.png')
    if os.path.exists(albedo_path):
        mat = bpy.data.materials.get('PilgrimBody')
        if mat is not None and mat.node_tree is not None:
            tex = mat.node_tree.nodes.new('ShaderNodeTexImage')
            tex.image = bpy.data.images.load(albedo_path, check_existing=True)
            mat.node_tree.links.new(tex.outputs['Color'], mat.node_tree.nodes['Principled BSDF'].inputs['Base Color'])
    scene = _scene()
    scene.render.resolution_x, scene.render.resolution_y = WIDTH, HEIGHT
    eevee = scene.eevee
    assert eevee is not None
    eevee.taa_render_samples = 16

    world = bpy.data.worlds.new('Preview')
    world.use_nodes = True
    tree = world.node_tree
    assert tree is not None
    tree.nodes['Background'].inputs['Color'].default_value = (0.58, 0.56, 0.68, 1.0)  # type: ignore[attr-defined]
    scene.world = world
    sun = _add(bpy.data.objects.new('Sun', bpy.data.lights.new('Sun', 'SUN')))
    sun.rotation_euler = (math.radians(48.0), math.radians(12.0), math.radians(-38.0))
    assert isinstance(sun.data, bpy.types.SunLight)
    sun.data.energy = 2.6

    fill = _add(bpy.data.objects.new('Fill', bpy.data.lights.new('Fill', 'SUN')))
    fill.rotation_euler = (math.radians(110.0), math.radians(-20.0), math.radians(140.0))
    assert isinstance(fill.data, bpy.types.SunLight)
    fill.data.energy = 0.7

    _box('Ground', (0.0, 0.0, -0.05), (80.0, 80.0, 0.1), body.material('Ground', (0.48, 0.47, 0.56), 0.85, 0.0))
    mark = body.material('Mark', (0.14, 0.13, 0.22), 0.85, 0.0)
    for i in range(-60, 61):
        _box(f'Mark{i}', (0.0, i * 0.5, 0.0), (80.0, 0.012, 0.004), mark)

    camera = _add(bpy.data.objects.new('Camera', bpy.data.cameras.new('Camera')))
    scene.camera = camera
    label = _add(bpy.data.objects.new('Label', bpy.data.curves.new('Label', 'FONT')))
    label.parent = camera
    assert isinstance(label.data, bpy.types.TextCurve)
    label.data.materials.append(mark)
    return rigs[0], camera


def _label(text: str, at: Vector, size: float) -> None:
    label = bpy.data.objects['Label']
    assert isinstance(label.data, bpy.types.TextCurve)
    label.data.body = text
    label.data.size = size
    label.location = at


def _aim(
    camera: bpy.types.Object, at: Vector, orthographic: bool, follow: Vector, target_z: float = 0.9, scale: float = 2.3
) -> None:
    camera.location = at + follow
    camera.rotation_euler = (Vector((0.0, 0.0, target_z)) - at).to_track_quat('-Z', 'Y').to_euler()
    data = camera.data
    assert isinstance(data, bpy.types.Camera)
    data.type = 'ORTHO' if orthographic else 'PERSP'
    data.ortho_scale = scale
    data.lens = 50.0


def _render(path: str) -> array.array[float]:
    scene = _scene()
    scene.render.filepath = path
    bpy.ops.render.render(write_still=True)
    image = bpy.data.images.load(path)
    pixels: array.array[float] = array.array('f', bytes(4 * scene.render.resolution_x * scene.render.resolution_y * 4))
    image.pixels.foreach_get(pixels)
    bpy.data.images.remove(image)
    os.remove(path)
    return pixels


def _sheet(rows: list[list[array.array[float]]], width: int = WIDTH, height: int = HEIGHT) -> array.array[float]:
    sheet = array.array('f')
    for tiles in reversed(rows):
        for y in range(height):
            for tile in tiles:
                sheet.extend(tile[y * width * 4 : (y + 1) * width * 4])
    return sheet


def main(out: str, glb: str, frames: int, only: list[str]) -> None:
    rig, camera = _setup(glb)
    os.makedirs(out, exist_ok=True)
    scene = _scene()
    for action in [a for a in bpy.data.actions if not only or a.name in only]:
        data = rig.animation_data or rig.animation_data_create()
        assert data is not None
        data.action = action
        if action.slots:
            data.action_slot = action.slots[0]
        first, last = float(action.frame_range[0]), float(action.frame_range[1])
        rows: list[list[array.array[float]]] = []
        for at, orthographic, label_at, label_size in VIEWS:
            tiles = []
            for k in range(frames):
                frame = first + (last - first) * k / frames
                whole = math.floor(frame)
                scene.frame_set(whole, subframe=frame - whole)
                pose = rig.pose
                assert pose is not None
                root = rig.matrix_world @ pose.bones['Root'].head
                _aim(camera, at, orthographic, Vector((root.x, root.y, 0.0)))
                _label(f'{(frame - first) / scene.render.fps:.2f}', label_at, label_size)
                tiles.append(_render(os.path.join(out, '_tile.png')))
            rows.append(tiles)
        image = bpy.data.images.new(action.name, WIDTH * frames, HEIGHT * len(VIEWS), alpha=True)
        image.pixels.foreach_set(_sheet(rows))
        image.filepath_raw = os.path.join(out, f'{action.name}.png')
        image.file_format = 'PNG'
        image.save()
        print(f'sheet {image.filepath_raw}')


TURNAROUND = (
    (Vector((0.0, -3.4, 0.95)), 0.92, 2.0),  # Front
    (Vector((-2.4, -2.4, 0.95)), 0.92, 2.0),  # 3/4 front
    (Vector((-3.4, 0.0, 0.95)), 0.92, 2.0),  # Side (gameplay view)
    (Vector((0.0, 3.4, 0.95)), 0.92, 2.0),  # Back
    (Vector((-1.5, -1.6, 1.48)), 1.45, 0.78),  # Bust / head close-up!
)


def turnaround(out: str, glb: str, clip: str | None) -> None:
    rig, camera = _setup(glb)
    os.makedirs(out, exist_ok=True)
    scene = _scene()
    if clip is not None and clip in bpy.data.actions:
        data = rig.animation_data or rig.animation_data_create()
        assert data is not None
        action = bpy.data.actions[clip]
        data.action = action
        if action.slots:
            data.action_slot = action.slots[0]
        scene.frame_set(int(action.frame_range[0]))
    _label('', Vector(), 0.01)
    w, h = 2 * WIDTH, 2 * HEIGHT
    scene.render.resolution_x, scene.render.resolution_y = w, h
    tiles = []
    for at, tz, ortho in TURNAROUND:
        _aim(camera, at, True, Vector(), target_z=tz, scale=ortho)
        tiles.append(_render(os.path.join(out, '_tile.png')))
    image = bpy.data.images.new('turnaround', w * len(tiles), h, alpha=True)
    image.pixels.foreach_set(_sheet([tiles], w, h))
    image.filepath_raw = os.path.join(out, 'turnaround.png')
    image.file_format = 'PNG'
    image.save()
    print(f'sheet {image.filepath_raw}')


if __name__ == '__main__':
    arguments = sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else []
    glb_path, frame_count = GLB, 10
    if '--glb' in arguments:
        glb_path = arguments.pop(arguments.index('--glb') + 1)
        arguments.remove('--glb')
    if '--frames' in arguments:
        frame_count = int(arguments.pop(arguments.index('--frames') + 1))
        arguments.remove('--frames')
    if '--turnaround' in arguments:
        idx = arguments.index('--turnaround')
        clip_name = arguments[idx + 1] if idx + 1 < len(arguments) else None
        turnaround(arguments[0], glb_path, clip_name)
    else:
        main(arguments[0], glb_path, frame_count, arguments[1:])
