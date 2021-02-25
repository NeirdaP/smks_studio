# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.json_file import JsonFile

from . import SceneDescriptionJson
from ..maya import MakeMayaProductJob


class MayaSceneDescription(SceneDescriptionJson):

    def get_make_product_job_type(self):
        return MakeMayaProductJob

    def open_scene(self):
        source = self.main_source.get()
        bpy.ops.wm.open_mainfile(filepath=source.get_direct_read_path())

    def get_scene_info(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_range
        first, last = get_range()
        return {
            "frame_in": first,
            "frame_out": last,
        }

    def get_asset_info(self, reference_id, asset_name):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        found_objects = utils.ls("*%s*:WORLD*" % reference_id)
        if not found_objects:
            found_objects = utils.ls("|*%s*:*" % reference_id)
            if not found_objects:
                return dict()

        object = found_objects[0]
        translation, rotation, scale = utils.get_world_transformations(object)

        return {
            'translation': [translation[0], translation[1], translation[2]],
            'rotation': [rotation[0], rotation[1], rotation[2]],
            'scale': [scale[0], scale[1], scale[2]],
            'maya_path': utils.reference_path(reference_id)
        }

    @classmethod
    def apply_scene_info(cls, scene_info):
        # TODO:
        pass

    @classmethod
    def apply_asset_info(cls, reference_id, asset_dict):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils

        print(reference_id, asset_dict)
        try:
            assetRoot = maya_utils.reference_roots(reference_id)
        except RuntimeError as e:
            print("FAILED: %s" % e)
            return
        if not assetRoot:
            return

        assetRoot = assetRoot[0]
        print(assetRoot)
        for rel in maya_utils.get_relatives(assetRoot):
            if rel.endswith('%s:WORLD' % reference_id):
                assetRoot = rel
                break
        print(assetRoot)

        if "translation" in asset_dict:
            print("Move %s !" % assetRoot)
            maya_utils.move_to_matrix_position(
                assetRoot,
                asset_dict['translation'],
                asset_dict['rotation'],
                asset_dict['scale']
            )
