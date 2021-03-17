# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.json_file import JsonFile

from . import AssetDescriptionJson
from ..maya import MakeMayaProductJob


class MayaAssetDescription(AssetDescriptionJson):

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
        meshList = utils.cmds.listRelatives(utils.get_shapes(utils.ls(utils.list_set_content(bksn_name))),
                                            parent=True, fullPath=True)
        return dict(
            (mesh, dict()) for mesh in meshList
        )

    def get_asset_materials(self, meshes):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.utils.maya import shaders

        materials = dict()
        shapes = utils.get_shapes(list(meshes))
        for shape in shapes:
            shape_materials = shaders.get_assigned_shaders(shape)
            for material in shape_materials:
                materials[str(material)] = dict(type=material.nodeType())
        return materials
