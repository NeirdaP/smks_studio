from vrak.entities._base_entities import GeomWithTargets, Param, FileParam, BoolParam
import os
import fnmatch
import json


class AssignVRSPartitions(GeomWithTargets):
    targets = Param('')

    filename = FileParam()
    uv_file = FileParam()
    force_uv_channels = Param(None)
    displacement = BoolParam(True)
    material_uvs = BoolParam(False)
    maya_prefix = Param(None)

    def get_nodes(self, cook_context, patterns):
        vray = cook_context.get_vray()
        nodes = None  # cache of node plugins
        plugins = []
        patterns = self._get_patterns(patterns)
        for pattern in patterns:
            matching_nodes = []
            with cook_context.log_section('Target: %r', pattern):
                if pattern.startswith('@'):
                    # The target is a selector
                    selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                    matching_nodes = selector.get_selected_nodes(cook_context)
                else:
                    if nodes is None:
                        nodes = vray.utils.findByType('Node')
                    matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                if cook_context.verbose():
                    for node in matching_nodes:
                        cook_context.debug_log(node.name())
            plugins.extend(matching_nodes)
        return plugins

    def clean_node_name(self, node_name, prefix):

        if self.maya_prefix is not None:
            maya_prefix = self.maya_prefix
            node_name = node_name.split(maya_prefix)[-1]

        # Get clean name to find a match without namespaces from pipe or from maya max bridge
        # Cut vrscene plugin name part @node
        node_name = node_name.split('@')[0]
        # Cut long name part from doublon geometry
        node_name = node_name.split('|')[-1]
        # Cut _mesh from 3dsmax abc
        node_name = node_name.split('_mesh')[0]
        # Cut bake prefix preserving __
        node_name = node_name.split('AnimBake')[-1]
        node_name = node_name.split('Shape')[0]

        if prefix in node_name:
            node_name = '__' + node_name.split(prefix)[-1]
        else:
            if node_name.startswith('__') is False:
                node_name = '__' + node_name

        if len(node_name.split('__')) > 1:
            node_name = '__' + node_name.split('__')[-1]

        return node_name

    def get_vrscene(self, filename, cook_context, prefix):
        vray = cook_context.get_vray()

        split_scene = False
        if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
            split_scene = True
            nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
            geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
            materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
            textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
            bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')

        if not split_scene:
            vray.utils.appendSceneContent(filename, prefix)
        if split_scene:
            vray.utils.appendSceneContent(nodes_to_import, prefix)
            vray.utils.appendSceneContent(geometry_to_import, prefix)
            vray.utils.appendSceneContent(materials_to_import, prefix)
            vray.utils.appendSceneContent(textures_to_import, prefix)
            vray.utils.appendSceneContent(bitmaps_to_import, prefix)

        imported_nodes = [x if prefix in x.name() else None for x in vray.utils.findByType('Node')]
        imported_nodes = filter(lambda a: a is not None, imported_nodes)

        return imported_nodes

    def set_material(self, cook_context, node, material, imported_material):
        node.set('material', imported_material)

    def get_geometry(self, cook_context, plugin):
        geometry_types = ('GeomStaticSmoothedMesh', 'GeomDisplacedMesh', 'GeomStaticMesh')

        if plugin.type() == 'Node':
            connected = plugin.get('geometry')
            if connected and connected.type() in geometry_types:
                return self.get_geometry(cook_context, connected)
        elif plugin.type() == 'GeomStaticSmoothedMesh':
            connected = plugin.get('mesh')
            if connected and connected.type() in geometry_types:
                return self.get_geometry(cook_context, connected)
        elif plugin.type() == 'GeomDisplacedMesh':
            connected = plugin.get('mesh')
            if connected and connected.type() in geometry_types:
                return self.get_geometry(cook_context, connected)
        elif plugin.type() == 'GeomStaticMesh':
            if plugin is not None:
                return plugin
            else:
                return None
        else:
            raise Exception('Error on %r' % plugin)

    def get_vrscene_channels(self, cook_context, prefix):
        vray = cook_context.get_vray()

        nodes = [x if prefix in x.name() else None for x in vray.utils.findByType('Node')]
        nodes = filter(lambda a: a is not None, nodes)
        partitions = {}
        nb = len(nodes)
        for i, node in enumerate(nodes):
            partitions[node.name()] = None
            geom = self.get_geometry(cook_context, node)
            if geom.has('map_channels'):
                map_channels = geom.get('map_channels')

                map_channels_names = geom.get('map_channels_names')
                # print map_channels_names
                if 'map_channels_names' in vray.utils.getPluginParams(geom, onlyExisting=True):
                    if len(map_channels) != len(map_channels_names):
                        raise ValueError('invalid map channel names')

                    for i, channel in enumerate(map_channels):
                        # print ('new channel\n'+map_channels_names[i])
                        tokens = map_channels_names[i].split('UVChannel_')
                        idx = channel[0]  # by default, no redirection
                        try:
                            idx = int(tokens[-1])  # use map channelscoming from 3dsmax to reconnect uv sets
                        except ValueError:
                            pass
                        # print('idx = ' + str(idx))
                        channel[0] = idx
                    partitions[node.name()] = map_channels
                else:
                    for i, channel in enumerate(map_channels):
                        idx = int(channel[0])  # by default, no redirection
                        channel[0] = idx
                    partitions[node.name()] = map_channels

        # Delete everything to get rid of any unwanted geometry
        if 'DELETE' in prefix:
            to_delete = vray.utils.findByName(prefix + '*')
            for i in to_delete:
                vray.utils.delete(i)

        return partitions

    def get_partitions(self, cook_context, prefix):
        vray = cook_context.get_vray()

        uvs = None
        if self.material_uvs is True:
            uvs = self.get_vrscene_channels(cook_context, prefix)
            return uvs

        # This method will return a dict of nodes and their map_channels
        # UV files can be in json files or vrscene files
        elif self.uv_file:
            if self.uv_file.get().split('.')[-1] == 'vrscene':
                # Cleaning vrscene filename
                vrscene_import = self.uv_file.get().replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/')

                # Checking for file
                if not os.path.exists(vrscene_import):
                    cook_context.log('Warning: vrscene %s does not exists. Aborting...' % vrscene_import)
                    return None

                # Appending both scenes node and geometry to get node name and map_channels
                nodes_to_import = vrscene_import.replace('.vrscene', '_nodes.vrscene')
                geometry_to_import = vrscene_import.replace('.vrscene', '_geometry.vrscene')

                prefix = 'DELETE__' + self.eid + '__'
                vray.utils.appendSceneContent(nodes_to_import, prefix)
                vray.utils.appendSceneContent(geometry_to_import, prefix)

                uvs = self.get_vrscene_channels(cook_context, prefix)
                return uvs
            else:
                json_path = self.uv_file.get().replace('\\', '/').replace('/_WORK_/', '/System/RVS/Repo/')
                if not os.path.exists(json_path):
                    cook_context.log('Warning: json path %s does not exists. Aborting...' % json_path)
                    return None

                with open(json_path) as fh:
                    json_content = json.load(fh)

                for k, v in json_content.iteritems():
                    for channel in v:
                        my_list = []
                        for vec in channel[1]:
                            my_list.append(vray.utils.Vector(vec[0], vec[1], vec[2]))
                        channel[1] = my_list

                return json_content
        else:
            return uvs

    def set_face_mtlIDs(self, cook_context, mesh, imported_mesh, node, prefix):
        try:
            imported_face_mtlIDs = imported_mesh.get('face_mtlIDs')
        except Exception, e:
            cook_context('Error : %s' % e)
        else:
            if imported_face_mtlIDs is not None:
                mesh.set('face_mtlIDs', imported_face_mtlIDs)

    def set_uvs_channels(self, cook_context, mesh, imported_mesh, node, prefix, uvs):
        node_name = self.clean_node_name(node.name(), prefix)
        for k, v in uvs.iteritems():
            k_name = self.clean_node_name(k, prefix)
            if node_name in k_name:
                mesh.set('map_channels', v)

    def set_geometry_overrides(self, cook_context, node, imported_node,
                               mesh, imported_mesh, geometry, imported_geometry):
        vray = cook_context.get_vray()
        if imported_geometry.type() is not None and imported_geometry.type() == 'GeomStaticSmoothedMesh':
            try:
                imported_geometry.get('displacement_tex_float')
            except Exception:
                cook_context.log('No displacement on %s' % imported_geometry.name())
            else:
                if geometry.type() is not None and geometry.type() == 'GeomStaticSmoothedMesh':
                    imported_displacement_dict = vray.utils.getPluginParams(imported_geometry, getValues=True)
                    for k, v in imported_displacement_dict.iteritems():
                        if not k == 'mesh':
                            geometry.set(k, v)
                # else:
                #     imported_geometry.set('mesh', mesh)
                #     node.set('geometry', imported_geometry)
        elif imported_geometry.type() is not None and imported_geometry.type() == 'GeomDisplacedMesh' and self.displacement is True:
            imported_geometry.set('mesh', mesh)
            node.set('geometry', imported_geometry)
        else:
            cook_context.log('No subdivisions, setting directly face mtlIDs for %s' % imported_geometry.name())

    def cook(self, cook_context):
        vray = cook_context.get_vray()

        # Check for filename param in entity
        if self.filename is None:
            raise ValueError('Please give a filename to export material')
        # Correct filename to speed process
        filename = self.filename.get().replace('\\', '/')
        filename = filename.replace('/WORK/', '/System/RVS/Repo/')
        # Check for targets param
        shapes = self.targets
        if not shapes:
            cook_context.log('No shape set. Aborting...')
            return
        # Check for targets result
        nodes = self.get_nodes(cook_context, shapes)
        if nodes is not None and len(nodes) > 0:
            dirname, basename = os.path.split(filename)
            prefix = 'import_' + self.eid + '__'

            if not os.path.exists(dirname):
                cook_context.log('No file found to export material')
                return
            imported_nodes = self.get_vrscene(filename, cook_context, prefix)
            nb = len(nodes)
            # Check for uvs file to get a dict of node and their corresponding map_channels and map_names.
            uvs = self.get_partitions(cook_context, prefix)

            for i, node in enumerate(nodes):
                node_name = self.clean_node_name(node.name(), prefix)
                cook_context.log('Looking for %d/%d node ::: %s' % (i, nb, node_name))
                for imported_node in imported_nodes:
                    if imported_node:
                        imported_node_name = self.clean_node_name(imported_node.name(), prefix)
                        if node_name in imported_node_name:
                            try:
                                # get materials
                                material = node.get('material')
                                imported_material = imported_node.get('material')
                                # get geometry
                                geometry = node.get('geometry')
                                imported_geometry = imported_node.get('geometry')
                                mesh = self.get_geometry(cook_context, node)
                                imported_mesh = self.get_geometry(cook_context, imported_node)

                                # Setting material
                                if imported_material is not None:
                                    self.set_material(cook_context, node, material, imported_material)
                                    self.set_face_mtlIDs(cook_context, mesh, imported_mesh, node, prefix)
                                    self.set_geometry_overrides(cook_context, node, imported_node, mesh,
                                                                imported_mesh, geometry, imported_geometry)
                                    if uvs is not None:
                                        self.set_uvs_channels(cook_context, mesh, imported_mesh, node, prefix, uvs)
                            except Exception, e:
                                cook_context.log('Error on %s: %s' % (node_name, e.message))
                if 'proxy' in node_name:
                    try:
                        material = node.get('material')
                        shader_sets_list = material.get('shader_sets_list')
                        mtls_list = material.get('mtls_list')
                        for i, set in enumerate(shader_sets_list):
                            imported_materials = [x if prefix in x.name() else None for x in
                                                  vray.utils.findByType('MtlSingleBRDF')]
                            imported_materials = filter(lambda a: a is not None, imported_materials)
                            for imported_material in imported_materials:
                                if set in imported_material.name():
                                    mtls_list[i] = imported_material
                        print mtls_list
                        material.set('mtls_list', mtls_list)

                    except Exception, e:
                        print e

            if self.force_uv_channels is not None:
                imported_uvgen = [x if prefix in x.name() else None for x in vray.utils.findByType('UVWGenChannel')]
                imported_uvgen = filter(lambda a: a is not None, imported_uvgen)
                for i in imported_uvgen:
                    if i is not None:
                        i.set('uvw_channel', self.force_uv_channels)

            # Clean imported geometry
            imported_geom = [x if prefix in x.name() else None for x in vray.utils.findByType('GeomStatic*')]
            imported_geom = filter(lambda a: a is not None, imported_geom)
            for i in imported_geom:
                if i is not None:
                    try:
                        vray.utils.delete(i)
                    except Exception, e:
                        cook_context.log('Error cleaning geometry : %s' % e)

            for i in imported_nodes:
                if i is not None:
                    vray.utils.delete(i)
