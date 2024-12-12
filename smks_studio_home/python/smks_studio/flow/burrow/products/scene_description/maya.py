# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
import logging
from kabaret import flow

from smks_studio.flow.common.file.json_file import JsonFile

from . import SceneDescriptionJson
from ..maya import MakeMayaProductJob


class MayaSceneDescription(SceneDescriptionJson):

    def get_make_product_job_type(self, for_source):
        return MakeMayaProductJob

    def open_scene(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import open_scene
        source = self.main_source.get()
        open_scene(source.get_direct_read_path())

    def get_scene_info(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import get_range
        first, last = get_range()
        return {
            "frame_in": first,
            "frame_out": last,
        }

    def get_asset_info(self, reference_id, asset_name):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        if not utils.ls("%sRN" % reference_id):
            return dict()

        found_objects = utils.ls("*%s:c_fly_anim*" % reference_id)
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
    def apply_asset_info(cls, sd_reference_id, scene_reference_id, asset_dict):
        from smks_studio.flow.common.dcc_scripts.maya import utils as maya_utils
        from smks_studio.flow.common.dcc_scripts.maya.utils import cmds

        logger = logging.getLogger('kabaret.smks_studio.maya')

        try:
            assetRoot = maya_utils.reference_roots(scene_reference_id)
        except RuntimeError as e:
            return
        if not assetRoot:
            return

        try:
            maya_utils.clear_transforms([assetRoot])
        except RuntimeError:
            logger.warning("Cannot reset transform for %s" % scene_reference_id)

        # TODO: use a clean system to take the main position controller
        ctrls = cmds.ls('{}:c_position_anim*'.format(scene_reference_id))
        if not ctrls:
            logger.warning("Cannot find position controller for %s" % scene_reference_id)
            assetRoot = cmds.listRelatives(assetRoot, children=True)[0]
        else:
            assetRoot = ctrls[0]

        try:
            transform = asset_dict['translation'], asset_dict['rotation'], asset_dict['scale']
        except KeyError:
            logger.warning("Cannot find transform for %s" % scene_reference_id)
            return

        for similar_ref in cmds.ls("%s_id*" % asset_dict['name'], rf=True):
            try:
                namespace = cmds.referenceQuery(similar_ref, namespace=True)[1:]
            except RuntimeError:
                continue
            if namespace == scene_reference_id:
                continue
            # TODO: use a clean system to take the main position controller
            world = cmds.ls("%s:c_position_anim*" % namespace)
            if world:
                world = world[0]
                similar_transforms = maya_utils.get_world_transformations(world)
                if maya_utils.transform_is_identity(similar_transforms):
                    continue
                if maya_utils.compare_transformations(similar_transforms, transform):
                    print("FOUND an asset with the same location: {}:{}  -  {}:{}".format(
                        scene_reference_id, transform, namespace, similar_transforms
                    ))
                    maya_utils.unload_reference(scene_reference_id)
                    return

        maya_utils.move_to_matrix_position(
            assetRoot,
            *transform
        )


class MayaShadingSceneDescription(MayaSceneDescription):

    def get_scene_info(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import cmds

        scene_info = super().get_scene_info()        
        mesh_attributes = {}
        # TODO error handling if hierarchy is incorrect
        asset_mesh_grps = cmds.listRelatives("shad_root_grp|msh_grp")

        # TODO handle generics and/or other unexpected hierarchies
        if not asset_mesh_grps:
            print("Unable to find asset meshes under shad_root_grp|msh_grp, scene descriptor will be missing information")
            scene_info["mesh_attributes"] = mesh_attributes
            return scene_info

        for asset_mesh_grp in asset_mesh_grps:   # There should only be one, but just in case  
            mesh_attributes[asset_mesh_grp] = {} 

            # Query subdivision level from each mesh
            meshes = cmds.listRelatives(asset_mesh_grp, allDescendents=True, type="mesh")
            for mesh in meshes:
                try:
                    subdivision_level = cmds.getAttr("{}.subdivision_level".format(mesh))
                except ValueError:
                    print("Attribute doesn't exist on mesh shape {}, defaulting to 0".format(mesh))
                    subdivision_level = 0
                
                mesh_transform = cmds.listRelatives(mesh, parent=True)[0]
                mesh_attributes[asset_mesh_grp][mesh_transform] = subdivision_level

        scene_info["mesh_attributes"] = mesh_attributes
        return scene_info