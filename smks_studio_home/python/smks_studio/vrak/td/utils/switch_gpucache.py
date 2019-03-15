import os

from vrak.entities._base_entities import UtilWithTargets, Param
import fnmatch


class SwitchGPUCache(UtilWithTargets):
    targets = Param('')

    def get_vrscene(self, filename, cook_context, prefix):

        split_scene = False
        if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
            split_scene = True
            nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
            geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
            materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
            textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
            bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')

        if not split_scene:
            cook_context.get_vray().utils.appendSceneContent(filename, prefix)
        else:
            cook_context.get_vray().utils.appendSceneContent(nodes_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(geometry_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(materials_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(textures_to_import, prefix)
            cook_context.get_vray().utils.appendSceneContent(bitmaps_to_import, prefix)

    def pre_cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)

        if plugins:
            with cook_context.log_section('Switching gpucache on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        if node_plugin.get('visible') == 1:
                            geom = node_plugin.get('geometry')
                            if 'GeomMeshFile' in geom.type():
                                file_path = geom.get('file').replace('.abc', '_VRAK.vrscene')
                                prefix = file_path.split('.')[0].split('/')[-1]+'vrscene::'
                                self.get_vrscene(file_path, cook_context, prefix)
                                cook_context.get_vray().utils.delete(node_plugin)

                    except Exception, err:
                        cook_context.log('Warning: could not set object id on %r: %s', node_plugin.name(), err)

