import os

from vrak.entities._base_entities import UtilWithTargets, Param
import fnmatch

class SwitchGPUCache(UtilWithTargets):
    targets = Param('')

    def add_vrscene(self, filename, context, prefix):
        vray = context.get_vray()
        print(filename)
        if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
            nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
            geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
            materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
            textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
            bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')

            print("adding" + nodes_to_import + "to the scene")
            vray.utils.appendSceneContent(nodes_to_import, prefix)
            vray.utils.appendSceneContent(geometry_to_import, prefix)
            vray.utils.appendSceneContent(materials_to_import, prefix)
            vray.utils.appendSceneContent(textures_to_import, prefix)
            vray.utils.appendSceneContent(bitmaps_to_import, prefix)
        else:
            vray.utils.appendSceneContent(filename, prefix)

    def pre_cook(self, context):
        targets = self.targets
        vray = context.get_vray()
        plugins = self.get_nodes_from_pattern(context, targets)

        if plugins:
            with context.log_section('Switching gpucache on %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        if node_plugin.get('visible') == 1:
                            geom = node_plugin.get('geometry')
                            if 'GeomMeshFile' in geom.type():
                                alembic_path = geom.get('file')
                                folder = "/".join(alembic_path.split("/")[:-1])
                                asset_name = folder.split("/")[-2]
                                file_path = folder + "/" + asset_name + "-Static_Vray_Scene/" + asset_name + ".vrscene"
                                print(file_path)
                                self.add_vrscene(file_path, context, asset_name + "vrscene::")
                                vray.utils.delete(node_plugin)

                    except Exception as err:
                        context.log('Warning: could not set object id on %r: %s', node_plugin.name(), err)


class OldSwitchGPUCache(UtilWithTargets):
    targets = Param('')

    def get_vrscene(self, filename, cook_context, prefix):
        vray = cook_context.get_vray()
        if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
            nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
            geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
            materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
            textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
            bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')
            vray.utils.appendSceneContent(nodes_to_import, prefix)
            vray.utils.appendSceneContent(geometry_to_import, prefix)
            vray.utils.appendSceneContent(materials_to_import, prefix)
            vray.utils.appendSceneContent(textures_to_import, prefix)
            vray.utils.appendSceneContent(bitmaps_to_import, prefix)
        else:
            vray.utils.appendSceneContent(filename, prefix)

    def pre_cook(self, cook_context):
        targets = self.targets
        vray = cook_context.get_vray()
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
                                vray.utils.delete(node_plugin)

                    except Exception as err:
                        cook_context.log('Warning: could not set object id on %r: %s', node_plugin.name(), err)

