'''



'''
import fnmatch
import hashlib
import random 
import json
import os

from slop.app.input import Input

from vrak.entities._base_entities import GeomWithTargets, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class IgnorePartitions(GeomWithTargets):
    targets = Param('')

    json_path = Param()
    id_mat = Param(0)
    show_part = BoolParam(False)

    @GeomWithTargets.exec_name
    def _on_create(self, exec_context):
        self.set_json_file(exec_context)
        
    
    @GeomWithTargets.exec_name
    def set_json_file(self, exec_context):
        with exec_context.log_section('Setting json filename from current scene'):
            app = exec_context.app
            path = self.eid

            import maya.cmds
            scenename = maya.cmds.file(q=True, sn=True)
            json_filename = scenename.replace('\\','/').replace('/_WORK_/', '/System/Admin/Repository/').replace('.ma','.json')
                        
            # Set value:
            app.cmds.item.set_properties(path, [], json_path=json_filename)
                

    def get_report(self, app):
        report = super(IgnorePartitions, self).get_report(app)
        report += '<br>'.join((
            'Hide face from json partitions.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report
    

    def _get_geom(self, cook_context, node):

        if node.has('geometry'):
            geom = node.get('geometry')
            if geom.type() == 'GeomStaticMesh':
                return geom

            if geom.type() == 'GeomStaticSmoothedMesh':
                node = geom.get('mesh')
                return node
        else:
            return None


    def _get_material(self, cook_context, node):

        if node.has('material'):
            material = node.get('material')
        else:
            material = None
        return material


    def _get_partitions(self, cook_context):

        json_content = {}
        json_path = self.json_path.replace('\\', '/').replace('/_WORK_/', '/System/Admin/Repository/')
        if not os.path.exists(json_path):
            return cook_context.log('Warning: json path %s does not exists. Aborting...'%json_path)

        cook_context.log('Reading content from file %s'%json_path)
        with open(json_path) as fh:
            json_content = json.load(fh)

        return json_content

    
    def _assign_partitions(self, cook_context, plugin, partition, material):
        with cook_context.log_section('Assigning partitions.'):
            cook_context.log('Found %s partitions on partition'%(str(len(set(partition)))))
            for i, item in enumerate(partition):
                if item == self.id_mat:
                    partition[i] = -1

            if plugin.type() == 'GeomStaticMesh':
                cook_context.log('')
                plugin.set('face_mtlIDs', partition)
                plugin.set('mtls_list', mtls_list)

            if plugin.type() == 'GeomStaticSmoothedMesh':
                node = plugin.get('mesh')
                node.set('face_mtlIDs', partition)

            else:
                raise Exception(
                    'Could not connect partition %r to plugin %r\n    Wrong type %r'%(
                        partition,
                        plugin.name(),
                        plugin.type(),
                    )
                )
    def _create_ignore_material(self, cook_context, name):

        # create color
        ignore_color = cook_context.get_vray().utils.create('TexAColorOp', name+'color')
        ignore_color.set("color_a", cook_context.get_vray().utils.AColor(1, 1, 0, 1))

        # create a diffuse BRDF that will be used for override
        ignore_brdf = cook_context.get_vray().utils.create("BRDFLight", name+'brdf')
        ignore_brdf.set('color', ignore_color)

        # create a material for the BRDF; techically it's possible to
        # assign BRDFs directly to nodes, but going through materials is
        # preferred.
        ignore_mtl = cook_context.get_vray().utils.create("MtlSingleBRDF", name)
        ignore_mtl.set("brdf", ignore_brdf)

        return ignore_mtl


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
            cook_context.log('Found nodes : %r'%plugins)
            return plugins
        
    def post_cook(self, cook_context):

        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        nodes = self.get_nodes(cook_context, targets)

        if nodes:
            for node in nodes:
                geom = self._get_geom(cook_context, node)
                material = self._get_material(cook_context, node)
                partitions = self._get_partitions(cook_context)

                if geom.has('face_mtlIDs'):
                    current_face_mtlIDs = geom.get('face_mtlIDs')
                else:
                    current_face_mtlIDs = None
                if material.has('ids_list'):
                    current_ids_list = material.get('ids_list')
                else:
                    current_ids_list = None
                if material.has('mtls_list'):
                    current_mtls_list = material.get('mtls_list')
                else:
                    current_mtls_list = None

                if geom is None:
                    cook_context.log('No geometry found. Skipping...')
                for original_node_name, params in partitions.iteritems():
                    if original_node_name in node.name():
                        cook_context.log('Looking for %s in %s'%(node.name(), original_node_name))
                        cook_context.log('    %s is connected to material %s and geometry %s'%(node.name(), material, geom))
                        prefix = self.eid.replace('@', '_')+'::'
                        # ignore_material_name = '__ignore_material'
                        # ignore_material = cook_context.get_vray().utils.findByName(ignore_material_name)
                        # if len(ignore_material) > 0:
                        #     ignore_material = ignore_material[0]
                        # else:
                        #     ignore_material = self._create_ignore_material(cook_context, ignore_material_name)
                        # if material.type() != 'MtlMulti':
                        #     mtl_multi = cook_context.get_vray().utils.create('MtlMulti', prefix+'_mtlMulti')
                        #     node.set('material', mtl_multi)
                        # else:
                        #     mtl_multi = material
                        cook_context.log('Matching node %s, in %s'%(original_node_name, node.name()))
                        for param, param_value in params.iteritems():
                            if param_value is not None:
                                cook_context.log('Setting param %s value %s'%(param, param_value))
                                if param == 'face_mtlIDs':
                                    if self.show_part is False:
                                        for i, item in enumerate(param_value):
                                            if item == self.id_mat:
                                                param_value[i] = -1
                                    cook_context.log('Set %s'%param)
                                    geom.set('face_mtlIDs', param_value)
                                # if param == 'ids_list':
                                #     cook_context.log('Material %s'%param)
                                #     mtl_multi.set('ids_list', param_value)
                                # if param == 'mtls_list':
                                #     for i, item in enumerate(param_value):
                                #         if 'ignore_lambert' in item :
                                #             param_value[i] = ignore_material
                                #         else:
                                #             param_value[i] = material
                                #     cook_context.log('Material list for multi : %r'%param_value)
                                #     mtl_multi.set('mtls_list', param_value)