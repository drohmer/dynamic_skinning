# Side-by-side comparison on spot.blend (Blender 5.3, both extensions installed in BLENDER_USER_RESOURCES):
#   mode "wiggle": Wiggle Bones on the existing rig (tail of the head and neck bones), dynamic skinning off
#   mode "ds":     dynamic skinning (our add-on), no wiggle
#   mode "lbs":    standard skinning only
# Usage: BLENDER_USER_RESOURCES=<profile with both extensions> Blender -b blender_addon/examples/spot.blend \
#            --python blender_addon/tools/render_wiggle_compare.py -- <mode> <out_dir> [probe]
#        (env FRAMES=80,95 renders only these frames; WIGGLE_STIFF / WIGGLE_DAMP set the springs, default 200 / 0.5)
# Frames are then put side by side with ffmpeg hstack (wiggle | ds). Used for the video of velocityskinning.com.
# Progress written to <out_dir>.log
import sys, os, time
import bpy
import numpy as np

args = sys.argv[sys.argv.index("--") + 1:]
mode, out = args[0], args[1]
probe = len(args) > 2 and args[2] == "probe"
os.makedirs(out, exist_ok=True)
log = open(out + ".log", "a")
def say(*a):
    log.write(time.strftime("%H:%M:%S ") + " ".join(str(x) for x in a) + "\n"); log.flush()

from bl_ext.user_default.dynamic_skinning import blender_link

scene = bpy.context.scene
spot = scene.objects["Spot"]
rig = scene.objects["SpotRig"]
fps = scene.render.fps

if mode == "wiggle":
    blender_link.disable(spot)
    for name in ("neck", "head"):
        pb = rig.pose.bones[name]
        pb.wiggle.tail = True
        pb.wiggle.gravity = 0.0
        pb.wiggle.stiff = float(os.environ.get("WIGGLE_STIFF", "200"))
        pb.wiggle.damp = float(os.environ.get("WIGGLE_DAMP", "0.5"))
    scene.wiggle.enable = True
    rig.wiggle.enable = True
    from bl_ext.user_default.wiggle_bones import wiggle_core
    wiggle_core.build_list()
    say("wiggle list", [(w.name, [b.name for b in w.list]) for w in scene.wiggle.list])
    # the simulation is skipped during renders: bake it into keyframes first (as a user would before rendering)
    scene.wiggle.loop = False
    scene.wiggle.preroll = 0
    for o in scene.objects: o.select_set(False)
    bpy.context.view_layer.objects.active = rig
    rig.select_set(True)
    bpy.ops.object.mode_set(mode='POSE')
    say("bake", bpy.ops.wiggle.bake())
    bpy.ops.object.mode_set(mode='OBJECT')
    scene.wiggle.enable = False
elif mode == "lbs":
    blender_link.disable(spot)
else:
    spot.dynamic_skinning.enabled = True
    spot.dynamic_skinning.oscillation = 'ON'

scene.render.engine = 'BLENDER_WORKBENCH'
scene.display.shading.light = 'STUDIO'
scene.display.shading.color_type = 'TEXTURE'
scene.render.resolution_x, scene.render.resolution_y = 720, 720
scene.render.resolution_percentage = 100
scene.render.film_transparent = False
scene.render.image_settings.file_format = 'PNG'

def head_tip():
    dg = bpy.context.evaluated_depsgraph_get()
    m = spot.evaluated_get(dg).to_mesh()
    p = np.array([v.co[:] for v in m.vertices])
    spot.evaluated_get(dg).to_mesh_clear()
    return p

params = blender_link.parameters(spot) if mode == "ds" else None
reference = None
for f in range(scene.frame_start, scene.frame_end + 1):
    scene.frame_set(f)
    if mode == "ds":
        blender_link.update_all((f - scene.frame_start) / fps)
        bpy.context.view_layer.update()
    if probe:
        if f % 15 == 0:
            p = head_tip()
            if reference is None:
                reference = p
            say("frame", f, "head bone tail", tuple(round(x, 3) for x in rig.pose.bones["head"].tail))
        continue
    only = os.environ.get("FRAMES")
    if only and str(f) not in only.split(","):
        continue
    scene.render.filepath = os.path.join(out, "f_%04d.png" % f)
    bpy.ops.render.render(write_still=True)
    if f % 30 == 0:
        say(mode, "frame", f, "/", scene.frame_end)
say(mode, "done")
