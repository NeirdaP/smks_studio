import os

from vrak.entities._base_entities import Util, Param, BoolParam


class AddVRScene(Util):
    vrscene_path = Param()
    prefix = BoolParam(True)

    def get_vrscene(self, filename, cook_context, prefix):

        split_scene = False
        if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
            split_scene = True
            nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
            geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
            materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
            textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
            bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')

        if split_scene == False:
            cook_context.log('Appending whole scene from %s' % filename)
            cook_context.get_vray().utils.appendSceneContent(filename, prefix)
        if split_scene == True:
            cook_context.log('Appending splitted scene from %s' % filename)
            cook_context.get_vray().utils.appendSceneContent(nodes_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(geometry_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(materials_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(textures_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(bitmaps_to_import, prefix)

    def pre_cook(self, cook_context):
        cook_context.log("Adding VRScene: %r", self.vrscene_path)
        file_path = os.path.normpath(self.vrscene_path).replace('\\', '/')
        cook_context.log('Looking for %s...' % (file_path))
        active_prefix = self.prefix
        if active_prefix is True:
            prefix = file_path.split('.')[0].split('/')[-1] + 'vrscene::'
        else:
            prefix = ''
        self.get_vrscene(file_path, cook_context, prefix)
