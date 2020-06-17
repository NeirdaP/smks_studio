from vrak.entities._base_entities import Util


class AllLightsDelete(Util):

    def get_report(self, app):
        report = super(AllLightsDelete, self).get_report(app)
        report += '<br>'.join((
            'Delete all lights except default light.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report


    def post_cook(self, cook_context):

        with cook_context.log_section('Finding target lights.'):
            lights = cook_context.get_vray().utils.findByType('*Light|Light*|MayaLight*')
            sun = cook_context.get_vray().utils.findByType('SunLight')
            direct = cook_context.get_vray().utils.findByType('MayaLightDirect')
            nodes = sun+lights+direct

        if nodes:
            with cook_context.log_section('Working on %s lights.'%(len(nodes),)):
                for node in nodes:
                    if 'defaultLighting' in node.name():
                        cook_context.debug_log('Keeping %s'%(node.name(),))
                    else:
                        cook_context.debug_log('Deleting %s' % (node.name(),))
                        node.set('enabled', 0)
                        # cook_context.get_vray().utils.delete(node)