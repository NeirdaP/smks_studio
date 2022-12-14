# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from kabaret import flow

from smks_studio.flow.common.file.json_file import JsonFile

from . import AssetDescriptionJson
from ..maya import MakeMayaProductJob


class MayaAssetDescription(AssetDescriptionJson):
    TYPENAME = 'MayaAssetDescription'

    def get_make_product_job_type(self, for_source):
        return MakeMayaProductJob

    def open_scene(self):
        from smks_studio.flow.common.dcc_scripts.maya.utils import open_scene
        source = self.main_source.get()
        open_scene(source.get_direct_read_path())

    def get_asset_meshes(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_studio.flow.common.dcc_scripts.maya.bake import get_bksn_name
        from smks_core.utils.maya.texturing.shading import get_shaders_from_objects

        bksn_name = get_bksn_name(self._asset.name())
        bksn_content = utils.get_shapes(utils.ls(utils.filter_set_content(bksn_name)))
        if not bksn_content:
            return dict()
        meshes = utils.cmds.listRelatives(list(bksn_content), parent=True, fullPath=True)
        meshes_dict = dict()
        for mesh in meshes:
            mesh_parent, mesh_name = mesh.rsplit('|', 1)
            user_attributes = dict()

            for attr in (utils.cmds.listAttr(mesh, userDefined=True) or []):
                try:
                    user_attributes[attr] = utils.cmds.getAttr("%s.%s" % (mesh, attr))
                except (RuntimeError, ValueError):
                    pass
            shapes = list(utils.get_shapes(utils.ls(mesh, l=True)))
            materials = get_shaders_from_objects(shapes)
            meshes_dict[mesh_name] = dict(
                parent=mesh_parent,
                user_attributes=user_attributes,
                shape=shapes[-1],
                material=materials[0] if materials else ''
            )
        return meshes_dict

    def get_asset_materials(self, meshes):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        from smks_core.utils.maya.texturing.shading import get_shaders_from_objects

        asset_materials = dict()
        materials = get_shaders_from_objects(utils.ls(list(meshes.keys()), long=True))
        for material in materials:
            asset_materials[material] = dict(type=utils.cmds.nodeType(material))
        return asset_materials

    def get_asset_textures(self, materials):
        from smks_studio.flow.common.dcc_scripts.maya import utils

        textures = set()
        for material in materials:
            connections = utils.cmds.listConnections(material, d=False, s=True)
            i = 0
            while connections and i < 5:
                i += 1
                for connection in connections:
                    if utils.cmds.nodeType(connection) == 'file':
                        textures.add(utils.cmds.getAttr("%s.fileTextureName" % connection))
                connections = utils.cmds.listConnections(connections, d=False, s=True)
        return list(textures)

    def get_asset_libraries(self):
        return []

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
