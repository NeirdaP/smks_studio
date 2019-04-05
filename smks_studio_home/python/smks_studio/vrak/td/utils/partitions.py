import os
import json

from vrak.entities._base_entities import Render, Param, EntityWithTargets


class ExportPartitions(Render, EntityWithTargets):

    targets = Param(None)
    filename = Param(None)

    @Render.exec_name
    def create_selector(self, exec_context):
        super(ExportPartitions, self).create_selector(exec_context)

    def get_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets)
        return plugins

    def cook(self, cook_context):
        if self.filename is None:
            raise ValueError('Please give a filename to export partitions')

        filename = self.filename.replace('\\', '/')
        filename = filename.replace('/_WORK_/', '/System/RVS/Repo/')

        dirname, basename = os.path.split(filename)

        if not os.path.exists(dirname):
            os.makedirs(dirname)

        partitions = {}
        nodes = self.get_nodes(cook_context)
        nb = len(nodes)
        for i,node in enumerate(nodes):
            node_partitions = dict(face_mtlIDs=None, mtls_list=None, ids_list=None)
            partitions[node.name()] = node_partitions
            geom = node.get('geometry')
            if geom.has('face_mtlIDs'):
                node_partitions['face_mtlIDs'] = geom.get('face_mtlIDs')
            material = node.get('material')
            if material is not None:
                if material.has('mtls_list'):
                    node_partitions['mtls_list'] = [ plugin.name() for plugin in material.get('mtls_list')]
                if material.has('ids_list'):
                    node_partitions['ids_list'] = material.get('ids_list')

        with open(filename, 'w') as f:
            json.dump(partitions, f, sort_keys=True, indent=4, ensure_ascii=True)

        cook_context.log('File saved :%s'%filename)
