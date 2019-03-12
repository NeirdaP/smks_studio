import os
import json

from vrak.entities._base_entities import GeomWithTargets, Param, BoolParam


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

        with open(json_path) as fh:
            json_content = json.load(fh)

        return json_content

    def _assign_partitions(self, cook_context, plugin, partition, material):
        for i, item in enumerate(partition):
            if item == self.id_mat:
                partition[i] = -1

        if plugin.type() == 'GeomStaticMesh':
            cook_context.log('')
            plugin.set('face_mtlIDs', partition)
            plugin.set('mtls_list', material)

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

    def get_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)
        return plugins
        
    def post_cook(self, cook_context):

        nodes = self.get_nodes(cook_context)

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
                        cook_context.log('Matching node %s, in %s'%(original_node_name, node.name()))
                        for param, param_value in params.iteritems():
                            if param_value is not None:
                                if param == 'face_mtlIDs':
                                    if self.show_part is False:
                                        for i, item in enumerate(param_value):
                                            if item == self.id_mat:
                                                param_value[i] = -1
                                    geom.set('face_mtlIDs', param_value)
