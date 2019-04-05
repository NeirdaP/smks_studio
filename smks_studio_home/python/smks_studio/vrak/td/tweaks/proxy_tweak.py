from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param


class ProxyTweak(UtilWithTargets):

    targets = Param()
    primary_visibility = Param(1)
    proxy_file = Param()

    def get_report(self, app):
        report = super(ProxyTweak, self).get_report(app)
        report += '<br>'.join((
            'Allow to access proxy render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def cook(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return

        targets = self.targets
        if not targets:
            cook_context.debug_log('No shape set. Aborting...')
            return

        nodes = self.get_nodes_from_pattern(cook_context, targets, 'GeomMeshFile')

        if nodes:
            for node in nodes:
                try:
                    if not self.proxy_file:
                        cook_context.log('No file value to set. Skipping...')
                    else:
                        node.set('file', self.proxy_file)
                    node.set('primary_visibility', self.primary_visibility)
                except Exception:
                    pass
        else:
            cook_context.debug_log('No targets found...')
