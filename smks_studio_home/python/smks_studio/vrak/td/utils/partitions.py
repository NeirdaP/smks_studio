from vrak.entities.vrak_entities.render import _Render, Param
import os
import fnmatch
import json

class ExportPartitions(_Render):

    shapes = Param(None)
    filename = Param(None)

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

    def cook(self, cook_context):
        if self.filename is None:
            raise ValueError('Please give a filename to export partitions')

        filename = self.filename.replace('\\', '/')
        filename = filename.replace('/_WORK_/', '/System/RVS/Repo/')

        dirname, basename = os.path.split(filename)

        if not os.path.exists(dirname):
            os.makedirs(dirname)

        shapes = self.shapes
        if not shapes:
            cook_context.log('No shape set. Aborting...')
            return

        partitions = {}
        nodes = self.get_nodes(cook_context, shapes)
        nb = len(nodes)
        for i,node in enumerate(nodes):
            cook_context.log('Exporting partitions %s/%s %s'%(i, nb, node.name()))
            node_partitions = dict(face_mtlIDs=None, mtls_list=None, ids_list=None)
            partitions[node.name()] = node_partitions
            geom = node.get('geometry')
            if geom.has('face_mtlIDs'):
                node_partitions['face_mtlIDs'] = geom.get('face_mtlIDs')
            material = node.get('material')
            if material is not None:
                if material.has('mtls_list'):
                    cook_context.log(' Found %s partitions'%len(material.get('mtls_list')))
                    node_partitions['mtls_list'] = [ plugin.name() for plugin in material.get('mtls_list')]
                if material.has('ids_list'):
                    node_partitions['ids_list'] = material.get('ids_list')

        with open(filename, 'w') as f:
            json.dump(partitions, f, sort_keys=True, indent=4, ensure_ascii=True)

        cook_context.log('File saved :%s'%filename)


