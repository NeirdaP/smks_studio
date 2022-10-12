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
            lights = []
            for light_type in ("*Light", "Light*", "MayaLight*"):
                lights += cook_context.get_vray().utils.findByType(light_type)

        if lights:
            with cook_context.log_section('Working on %s lights.' % len(lights)):
                for node in lights:
                    if 'defaultLighting' in node.name():
                        cook_context.debug_log('Keeping %s' % node.name())
                    else:
                        cook_context.debug_log('Removing %s' % node.name())
                        node.set('enabled', 0)
