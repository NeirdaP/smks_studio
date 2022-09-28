# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from . import SceneDescriptionJson
from ..blender import MakeBlenderProductJob


class BlenderSceneDescription(SceneDescriptionJson):

    def get_make_product_job_type(self, for_source):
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

            try:
                obj_reference_id = obj['reference_id']
            except KeyError:
                print("Cannot find reference_id for %s" % obj)
            else:
                if obj_reference_id == reference_id:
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
        import bpy
        bpy.context.scene.frame_start = int(scene_info["frame_in"])
        bpy.context.scene.frame_end = int(scene_info["frame_out"])

    @classmethod
    def apply_asset_info(cls, sd_reference_id, scene_reference_id, asset_dict):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender.alembic import have_alembic

        asset_root = blender_utils.get_root_from_reference(scene_reference_id)
        asset_col = blender_utils.get_root_from_reference(scene_reference_id, get_type="collection")

        if "translation" in asset_dict:
            print("Apply asset transforms of {} into {}".format(sd_reference_id, scene_reference_id))
            btransforms = cls.transforms_to_blender(asset_dict.get("translation", (0, 0, 0)),
                                                    asset_dict.get("rotation", (0, 0, 0)),
                                                    asset_dict.get("scale", (0, 0, 0)))
            for similar_col in blender_utils.find_collections("*%s*:MODEL*" % asset_dict['name']):
                root = [object for object in similar_col.children if 'ROOT' in object.name]
                if root:
                    root = root[0]
                    similar_transforms = blender_utils.get_world_transformations(root)
                    print("Compare %s with %s" % (asset_root, root))
                    if blender_utils.compare_transformations(similar_transforms, btransforms):
                        blender_utils.hide_collection(asset_col)
                        return
            if asset_col or asset_root:
                if asset_col:
                    if not have_alembic(asset_col.all_objects):
                        asset_root.location = btransforms["translation"]
                        asset_root.rotation_euler = btransforms["rotation"]
                        asset_root.scale = btransforms["scale"]
                else:
                    asset_root.location = btransforms["translation"]
                    asset_root.rotation_euler = btransforms["rotation"]
                    asset_root.scale = btransforms["scale"]

    def transforms_to_blender(location, rotation, scale):
        import math
        from mathutils import Euler

        degres_to_radian = math.pi / 180.0
        rotation = [rotation[0] * degres_to_radian, -rotation[2] * degres_to_radian, rotation[1] * degres_to_radian]

        return {
            'translation': [location[0] * 0.1, -location[2] * 0.1, location[1] * 0.1],
            'rotation': Euler(rotation, "XZY").to_quaternion().to_euler("XYZ"),
            'scale': [scale[0], scale[2], scale[1]],
        }
