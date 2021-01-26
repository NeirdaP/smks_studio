# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from . import SceneDescriptionJson
from ..blender import MakeBlenderProductJob


class BlenderSceneDescription(SceneDescriptionJson):

    def get_make_product_job_type(self):
        return MakeBlenderProductJob

    def open_scene(self):
        import bpy
        source = self.main_source.get()
        bpy.ops.wm.open_mainfile(filepath=source.get_direct_read_path())

    def get_scene_info(self):
        import bpy
        return {
            "frame_in": bpy.context.scene.frame_start,
            "frame_out": bpy.context.scene.frame_end,
        }

    def get_asset_info(self, reference_id, asset_name):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        import math

        found_objects = utils.find_objects("*%s*:MODEL*" % asset_name)

        asset_obj = None
        for obj in found_objects:
            if obj.instance_type != "COLLECTION":
                continue

            if not obj.instance_collection.library:
                continue

            if obj['reference_id'] == reference_id:
                asset_obj = obj
                break

        if not asset_obj:
            return dict()
        radian_to_degrees = 180.0/math.pi
        btranslation = list(asset_obj.matrix_world.to_translation())
        brotation = [r*radian_to_degrees for r in list(asset_obj.matrix_world.to_euler('XZY'))]
        bscale = list(asset_obj.matrix_world.to_scale())

        return {
            'translation': [btranslation[0]*10, btranslation[2]*10, -btranslation[1]*10],
            'rotation': [brotation[0], brotation[2], -brotation[1]],
            'scale': [bscale[0], bscale[2], bscale[1]],
            'blender_path': asset_obj.instance_collection.library.filepath
        }

    @classmethod
    def apply_scene_info(cls, scene_info):
        # TODO:
        pass

    @classmethod
    def apply_asset_info(cls, reference_id, asset_dict):
        # TODO:
        pass
