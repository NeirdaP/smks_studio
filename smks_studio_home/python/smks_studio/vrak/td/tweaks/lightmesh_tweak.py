import fnmatch

from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param


class LightMeshTweak(UtilWithTargets):
    targets = Param()
    invisible = Param(0)

    def get_report(self, app):
        report = super(LightMeshTweak, self).get_report(app)
        return report

    def post_cook(self, cook_context):

        targets = self.targets
        if not targets:
            cook_context.debug_log('No shape set. Aborting...')
            return

        nodes = self.get_nodes_from_pattern(cook_context, targets, '*Light|Light*')

        if nodes:
            for node in nodes:
                cook_context.debug_log('Applying lightmesh tweaks on node %s' % node.name())
                try:
                    node.set('invisible', self.invisible)
                except Exception:
                    pass
        else:
            cook_context.debug_log('No targets found...')
