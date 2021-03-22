# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """
from . import AssetDescriptionJson
from ..blender import MakeBlenderProductJob


class BlenderAssetDescription(AssetDescriptionJson):
    FAMILY = 'BlenderAssetDescription'

    def get_make_product_job_type(self):
        return MakeBlenderProductJob

    def open_scene(self):
        import bpy
        source = self.main_source.get()
        bpy.ops.wm.open_mainfile(filepath=source.get_direct_read_path())

    def get_asset_meshes(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils

        cols = blender_utils.get_asset_roots(self._asset.name(), get_type="collection")

        meshes = dict()
        for col in cols:
            for mesh in col.all_objects:
                if mesh.type == "MESH":
                    properties = dict()
                    for key, value in dict(mesh).items():
                        if not isinstance(value, object):
                            properties[key] = str(value)
                    properties['parent'] = mesh.parent.name
                    meshes[mesh.name] = properties
        return meshes

    def get_asset_materials(self, meshes):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import shading

        materials = dict()
        for mesh in meshes:
            mesh_materials = shading.get_object_materials(bpy.data.objects[mesh])
            for material in mesh_materials:
                material_dict = dict()
                try:
                    node, shaders = shading.find_material_output_node(material)
                except RuntimeError:
                    pass
                else:
                    material_dict['type'] = shaders[0].type
                materials[material.name] = material_dict
        return materials
