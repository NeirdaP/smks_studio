
import bpy
from smks_studio.flow.common.dcc_scripts.blender import utils



def get_emitters():
    return [obj for obj in bpy.data.objects if obj.particle_systems]


def bake_particles(objects=[]):

    if not objects:
        objects = get_emitters()

    utils.unselect_all()
    for ob in objects:
        bpy.context.view_layer.objects.active = ob
        bpy.context.view_layer.update()
        bpy.context.object.select_set(True)

    bpy.ops.nla.bake(frame_start=bpy.data.scenes[0].frame_start, frame_end=bpy.data.scenes[0].frame_end,
                     only_selected=False, visual_keying=True, clear_constraints=True, clear_parents=True,
                     bake_types={'OBJECT'})


def set_attributes_on_particles(ctrl, objects=None):

    if not objects:
        objects = get_emitters()

    for obj in objects:
        part_settings = obj.particle_systems[0].settings

        part_settings.frame_start = ctrl["Ubi_Flow_Start_Frame"]
        part_settings.frame_end = ctrl["Ubi_Flow_End_Frame"]
        part_settings.count = (ctrl["Ubi_Flow_End_Frame"] - ctrl["Ubi_Flow_Start_Frame"]) * 13