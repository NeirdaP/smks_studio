# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.json_file import JsonFile

from . import AssetDescriptionJson
from ..maya import MakeMayaProductJob


class MayaAssetDescription(AssetDescriptionJson):
    FAMILY = 'MayaAssetDescription'

    def get_make_product_job_type(self):
        return MakeMayaProductJob

    def open_scene(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import open_scene
        source = self.main_source.get()
        open_scene(source.get_direct_read_path())

    def get_asset_meshes(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name

        bksn_name = get_bksn_name(self._asset.name())
        bksn_content = utils.get_shapes(utils.ls(utils.list_set_content(bksn_name)))
        if not bksn_content:
            return dict()
        meshes = utils.cmds.listRelatives(bksn_content, parent=True, fullPath=True)
        meshes_dict = dict()
        for mesh in meshes:
            mesh_parent, mesh_name = mesh.rsplit('|', 1)
            user_attributes = dict()

            for attr in (utils.cmds.listAttr(mesh, userDefined=True) or []):
                try:
                    user_attributes[attr] = utils.cmds.getAttr("%s.%s" % (mesh, attr))
                except RuntimeError:
                    pass
            meshes_dict[mesh_name] = dict(parent=mesh_parent,
                                          user_attributes=user_attributes,
                                          shape=utils.cmds.listRelatives(mesh, shapes=True)[-1])
        return meshes_dict

    def get_asset_materials(self, meshes):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.utils.maya import shaders

        materials = dict()
        shapes = utils.get_shapes(utils.ls(list(meshes), l=True))
        for shape in shapes:
            shape_materials = shaders.get_assigned_shaders(shape)
            for material in shape_materials:
                materials[str(material)] = dict(type=material.nodeType())
        return materials

    def get_extra_description(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        extra_info = dict(controllers=dict())
        for c_rig_add in utils.ls(["c_rigAdd", "*:c_rigAdd"], long=True):
            mesh_parent, mesh_name = c_rig_add.rsplit('|', 1)
            user_attributes = dict()

            for attr in (utils.cmds.listAttr(c_rig_add, userDefined=True) or []):
                try:
                    user_attributes[attr] = utils.cmds.getAttr("%s.%s" % (c_rig_add, attr))
                except RuntimeError:
                    pass
            extra_info["controllers"][mesh_name] = \
                dict(parent=mesh_parent, user_attributes=user_attributes)

        return extra_info
