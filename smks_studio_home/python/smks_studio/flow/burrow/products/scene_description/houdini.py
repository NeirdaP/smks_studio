import logging

from smks_studio.flow.burrow.products.scene_description import SceneDescriptionJson


class HoudiniSceneDescription(SceneDescriptionJson):

    @classmethod
    def apply_asset_info(cls, reference_id, scene_reference_id, asset_dict):
        from smks_studio.flow.common.dcc_scripts.houdini import utils

        logger = logging.getLogger('kabaret.smks_studio.houdini')

        asset_transform = utils.get_node("_" + reference_id)
        try:
            asset_dict["maya_path"]
        except KeyError:
            return

        if "ActorLayout" in asset_dict["maya_path"] or "ActorAnim" in asset_dict["maya_path"]:
            return
        try:
            transform = asset_dict['translation'], asset_dict['rotation'], asset_dict['scale']
        except KeyError:
            logger.warning("Cannot find transform for %s" % scene_reference_id)
            return

        for at, transform_list in zip(("t", "r", "s"), transform):
            for axis, tr in zip(("x", "y", "z"), transform_list):
                asset_transform.parm(at + axis).set(tr)

    @classmethod
    def apply_scene_info(cls, scene_info):
        pass

