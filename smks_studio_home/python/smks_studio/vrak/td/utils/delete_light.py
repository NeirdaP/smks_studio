from vrak.entities._base_entities import GeomWithTargets
from vrak.entities._base_entities import Param


class Delete_Light(GeomWithTargets):
    targets = Param('')

    def pre_cook(self, cook_context):

        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets, 'Light*|*Light')

        if plugins:
            with cook_context.log_section('Deleting %d nodes.', len(plugins)):
                for node_plugin in plugins:
                    try:
                        geom = node_plugin.get('geometry')
                        cook_context.get_vray().utils.delete(geom.name())
                    except Exception, err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
                    try:
                        cook_context.get_vray().utils.delete(node_plugin.name())
                    except Exception, err:
                        cook_context.log('Warning: could not delete %r: %s', node_plugin.name(), err)
        else:
            cook_context.log('No target node found to delete.')