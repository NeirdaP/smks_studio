from vrak.entities._base_entities import GeomWithTargets, Param
from vrak.entities.value_types import File
import os
import fnmatch


class AssignVRSMaterial(GeomWithTargets):
    targets = Param('')

    filename = Param(File())

    def get_nodes(self, cook_context, patterns):

        with cook_context.log_section('Finding target nodes.'):
            nodes = None # cache of node plugins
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
                            nodes = cook_context.get_vray().utils.findByType('Node')
                        matching_nodes = [ node for node in nodes if fnmatch.fnmatch(node.name(), pattern) ]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)
            return plugins

    def clean_node_name(self, node_name, prefix):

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
            node_name = '__'+node_name.split(prefix)[-1]
        else:
            if node_name.startswith('__') is False:
                node_name = '__'+node_name

        return node_name

    def cook(self, cook_context):
        if not self.filename:
            raise ValueError('Please give a filename to export material')

        filename = self.filename.get().replace('\\', '/')
        filename = filename.replace('/WORK/', '/System/RVS/Repo/')

        dirname, basename = os.path.split(filename)

        if not os.path.exists(dirname):
            cook_context.log('No file found to export material')

        else:
            split_scene = False
            if os.path.exists(filename.replace('.vrscene', '_nodes.vrscene')):
                split_scene = True
                nodes_to_import = filename.replace('.vrscene', '_nodes.vrscene')
                geometry_to_import = filename.replace('.vrscene', '_geometry.vrscene')
                materials_to_import = filename.replace('.vrscene', '_materials.vrscene')
                textures_to_import = filename.replace('.vrscene', '_textures.vrscene')
                bitmaps_to_import = filename.replace('.vrscene', '_bitmaps.vrscene')

            prefix = 'import_'+self.eid+'__'

            shapes = self.targets
            if not shapes:
                cook_context.log('No shape set. Aborting...')
                return

            nodes = self.get_nodes(cook_context, shapes )
            if split_scene == False:
                cook_context.log('Appending whole scene from %s'%filename)
                cook_context.get_vray().utils.appendSceneContent( filename, prefix )
            if split_scene == True:
                cook_context.log('Appending splitted scene from %s'%filename)
                cook_context.get_vray().utils.appendSceneContent( nodes_to_import, prefix )
                cook_context.get_vray().utils.appendSceneContent(geometry_to_import, prefix)
                cook_context.get_vray().utils.appendSceneContent( materials_to_import, prefix )
                cook_context.get_vray().utils.appendSceneContent( textures_to_import, prefix )
                cook_context.get_vray().utils.appendSceneContent( bitmaps_to_import, prefix )

            imported_nodes = [x if prefix in x.name() else None for x in cook_context.get_vray().utils.findByType('Node')]
            imported_nodes = filter(lambda a: a is not None, imported_nodes)

            nb = len(nodes)

            for i, node in enumerate(nodes):

                node_name = self.clean_node_name(node.name(), prefix)

                cook_context.log('\tLooking for %d/%d node ::: %s'%(i,nb,node_name))
                for imported_node in imported_nodes:
                    if imported_node:
                        imported_node_name = self.clean_node_name(imported_node.name(), prefix)
                        if node_name in imported_node_name:
                            cook_context.log('\tFound %s in %s' % (node_name, imported_node_name))
                            cook_context.log('\t\tExporting material %s/%s %s -- %s'%(i, nb, node.name(), imported_node.name()))
                            try:
                                #get materials
                                material = node.get('material')
                                imported_material = imported_node.get('material')
                                #get geometry
                                geometry = node.get('geometry')
                                imported_geometry = imported_node.get('geometry')

                                #Setting material
                                cook_context.log('\t\t\tUsing imported material ::: %s'%imported_material.name())
                                if imported_material:
                                    cook_context.log('\t\t\tcurrent scene material type: %s, imported material type: %s' %(material.type(), imported_material.type()))
                                    if imported_material.type() == 'MtlMulti':
                                        imported_mtls_list = imported_material.get('mtls_list')
                                        if material.type() == 'MtlMulti':
                                            print '0'
                                            cook_context.log('\t\t\t\tSwitching list material to %r'%(imported_mtls_list))
                                            material.set('mtls_list', imported_mtls_list)
                                        else:
                                            print '1'
                                            cook_context.log('\t\t\t\tReplacing material %r to %r even if list' %(material.name(), imported_material.name()))
                                            node.set('material', imported_material)
                                    else:
                                        print '2'
                                        cook_context.log('\t\t\t\tReplacing material %r to %r'%(material.name(), imported_material.name()))
                                        node.set('material', imported_material)
                                else:
                                    cook_context.log('Warning :::: No material assigned to %s during vrscene export'%node.name())

                                #setting geometry displacement
                                if imported_geometry.type() == 'GeomStaticSmoothedMesh':
                                    cook_context.log('\t\t\tImporting geometry displacement for %s from %s' % (geometry.name(), imported_geometry.name()))
                                    imported_geometry.set('mesh', geometry)
                                    if geometry.type() == 'GeomStaticSmoothedMesh':
                                        print '3'
                                        #geomtry type and imported_geometry type are the same, copying params
                                        imported_displacement_dict = cook_context.get_vray().utils.getPluginParams(imported_geometry, getValues = True)
                                        for k, v in imported_displacement_dict.iteritems():
                                            if not k == 'mesh':
                                                geometry.set(k, v)
                                        print cook_context.get_vray().utils.getPluginParams(geometry, getValues = True)
                                    # else:
                                    #     print '4'
                                    #     node.set('geometry', imported_geometry)

                            except Exception, e:
                                print e

            for i in imported_nodes:
                if i is not None:
                    cook_context.get_vray().utils.delete(i)

            # Clean MtlMulti inside shading network
            imported_multi = [x if prefix in x.name() else None for x in cook_context.get_vray().utils.findByType('MtlMulti')]
            imported_multi = filter(lambda a: a is not None, imported_multi)
            for i in imported_multi:
                cook_context.log('Cleaning %r to %r'%(i.name(), range(len(i.get('ids_list')))))
                i.set('ids_list', range(len(i.get('ids_list'))))

            # Clean imported geometry
            imported_geom = [x if prefix in x.name() else None for x in cook_context.get_vray().utils.findByType('GeomStatic*')]
            imported_geom = filter(lambda a: a is not None, imported_geom)
            for i in imported_geom:
                if i:
                    cook_context.get_vray().utils.delete(i)


