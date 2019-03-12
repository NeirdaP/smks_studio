from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param


class YetiTweak(UtilWithTargets):
    targets = Param()
    density = Param()
    width = Param()
    cache_file = Param()
    length = Param(None)

    def get_report(self, app):
        report = super(YetiTweak, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def get_nodes(self, cook_context):
        targets = self.targets
        if not targets:
            cook_context.log('No shape set. Aborting...')
            return
        plugins = self.get_nodes_from_pattern(cook_context, targets, 'pgYetiVRay*')
        return plugins

    def cook(self, cook_context):
        nodes = self.get_nodes(cook_context)

        if nodes:
            for node in nodes:
                cook_context.log('Applying yeti tweaks on node %s'%node.name())
                if not self.density:
                    cook_context.log('No density value to set. Skipping...')
                else:
                    node.set('density', self.density)
                if not self.width:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('width', self.width)
                if not self.cache_file:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('file', self.cache_file)
                if self.length is None:
                    cook_context.log('No width value to set. Skipping...')
                else:
                    node.set('length', self.length)