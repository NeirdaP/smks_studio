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
        cook_context.log("Switching VRScene...")

        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return

        with cook_context.log_section('Finding target nodes.'):
            nodes = None  # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)

        if plugins:
            with cook_context.log_section('Switching gpucache on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        if node.get('visible') == 1:
                            geom = node_plugin.get('geometry')
                            if 'GeomMeshFile' in geom.type():
                                file_path = geom.get('file').replace('.abc', '_VRAK.vrscene')
                                cook_context.log('Looking for %s...'%(file_path))
                                prefix = file_path.split('.')[0].split('/')[-1]+'vrscene::'
                                self.get_vrscene(file_path, cook_context, prefix)
                                cook_context.get_vray().utils.delete(node_plugin)

                    except Exception, err:
                        cook_context.log('Warning: could not set object id on %r: %s', node_plugin.name(), err)

