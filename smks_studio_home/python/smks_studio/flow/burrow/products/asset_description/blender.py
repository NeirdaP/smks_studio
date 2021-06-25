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

    def get_asset_transforms(self, asset_obj):
        from smks_studio.flow.common.dcc_scripts.blender import utils
        import math

        radian_to_degrees = 180.0/math.pi
        btranslation = list(asset_obj.matrix_world.to_translation())
        brotation = [r*radian_to_degrees for r in list(asset_obj.matrix_world.to_euler('XZY'))]
        bscale = list(asset_obj.matrix_world.to_scale())

        return {
            'translation': [btranslation[0], btranslation[1], btranslation[2]],
            'rotation': [brotation[0], brotation[1], brotation[2]],
            'scale': [bscale[0], bscale[1], bscale[2]],
        }

    def get_asset_meshes(self):
        from smks_studio.flow.common.dcc_scripts.blender import utils as blender_utils
        from smks_studio.flow.common.dcc_scripts.blender import shading

        cols = blender_utils.get_asset_roots(self._asset.name(), get_type="collection")

        meshes = dict()
        for col in cols:
            for mesh in col.all_objects:
                if mesh.type == "MESH":
                    properties = dict()
                    user_attributes = dict()
                    for key, value in dict(mesh).items():
                        if type(value) in (int, float, bool, str, list, dict):
                            user_attributes[key] = value
                    properties['user_attributes'] = user_attributes
                    properties['parent'] = mesh.parent.name if mesh.parent else ''
                    mesh_materials = shading.get_object_materials(mesh)
                    properties['materials'] = [material.name for material in mesh_materials]
                    properties['transforms'] = self.get_asset_transforms(mesh)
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
                    if shaders:
                        material_dict['type'] = shaders[0].type
                        materials[material.name] = material_dict
        return materials

    def get_asset_textures(self, materials):
        import bpy
        from smks_studio.flow.common.dcc_scripts.blender import shading

        textures = []
        for material in materials:
            textures += shading.get_material_textures(bpy.data.materials[material])
        return textures

    def get_asset_libraries(self):
        import bpy

        bpy.ops.file.make_paths_absolute()
        libraries = []
        for library in bpy.data.libraries:
            if library.filepath not in libraries:
                libraries.append(library.filepath)
        return libraries

    def get_extra_description(self):
        import logging
        from smks_studio.flow.common.dcc_scripts.blender import utils
        # TODO : Get LinkCollectionInstance for UbiDelivery (fouiller les fonctions de florentin)

        extra_info = dict(controllers=dict(), roots=dict())
        for c_rig_add in utils.find_objects("*%s:CTRL_rigAdd*" % self.asset.name()):
            properties = dict()
            user_attributes = dict()
            for key, value in dict(c_rig_add).items():
                if type(value) in (int, float, bool, str, list, dict):
                    user_attributes[key] = value
            properties['user_attributes'] = user_attributes
            parent = c_rig_add.parent
            if parent:
                properties['parent'] = parent.name
            else:
                logging.getLogger("kabaret.smks_studio.blender").warning("C Rig Add %s has no parent" % c_rig_add.name)
            extra_info["controllers"][c_rig_add.name] = properties

        for root in utils.find_objects("*%s:ROOT.*" % self.asset.name()):
            properties = dict()
            user_attributes = dict()
            for key, value in dict(root).items():
                if type(value) in (int, float, bool, str, list, dict):
                    user_attributes[key] = value
            properties['user_attributes'] = user_attributes
            properties['parent'] = root.parent.name if root.parent else ''
            properties['transforms'] = self.get_asset_transforms(root)

            id = root.name.rsplit('.', 1)[-1]
            try:
                properties['id'] = int(id)
            except (TypeError, ValueError):
                properties['id'] = 0

            extra_info["roots"][root.name] = properties

        return extra_info
