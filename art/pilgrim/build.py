"""Builds the pilgrim from scratch: skeleton, sculpted body, baked painted-riso textures, and every animation clip.

    blender --background --factory-startup --python art/pilgrim/build.py              writes assets/pilgrim/pilgrim.glb + textures
    blender --background --factory-startup --python art/pilgrim/build.py -- --blend X also saves the .blend scene to X

Run from the project root. The exported glTF and baked PNG textures are committed; Blender is never part of tools/check.sh.
"""

import os
import sys

import bpy

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)

import body
import clips
import paint
import rig_anim
import skeleton

ROOT = os.path.dirname(os.path.dirname(HERE))
OUT_DIR = os.path.join(ROOT, 'assets', 'pilgrim')
OUTPUT = os.path.join(OUT_DIR, 'pilgrim.glb')


def main(args: list[str]) -> None:
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = bpy.context.scene
    assert scene is not None
    scene.render.fps = rig_anim.FPS

    rig = skeleton.build('Pilgrim')
    mesh_obj = body.build(rig)
    albedo_path, detail_path = paint.bake(mesh_obj, OUT_DIR)
    print(f'baked {albedo_path} and {detail_path}')

    mocap_root = os.path.join(ROOT, 'art', 'mocap')
    for mc in clips.MOCAP_CLIPS:
        print(f'clip {mc.name} from {mc.source}')
        rig_anim.bake_mocap(rig, mc, mocap_root)
    for kc in clips.KEYED_CLIPS:
        print(f'clip {kc.name} choreographed')
        rig_anim.bake_keyed(rig, kc)

    rig.animation_data_create()
    os.makedirs(OUT_DIR, exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=OUTPUT,
        export_format='GLB',
        export_animations=True,
        export_animation_mode='ACTIONS',
        export_force_sampling=True,
        export_anim_slide_to_zero=True,
        export_reset_pose_bones=True,
        export_def_bones=False,
        export_morph=False,
        export_yup=True,
    )
    print(f'wrote {OUTPUT}')
    if '--blend' in args:
        bpy.ops.wm.save_as_mainfile(filepath=args[args.index('--blend') + 1])


if __name__ == '__main__':
    main(sys.argv[sys.argv.index('--') + 1 :] if '--' in sys.argv else [])
