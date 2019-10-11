from vrak.entities._base_entities import Geom


class VRsceneDelete(Geom):

    def get_report(self, app):
        report = super(VRsceneDelete, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report


    def cook(self, cook_context):

        with cook_context.log_section('Finding target curves.'):
            nodes = cook_context.get_vray().utils.findByType('VRayScene')
            for node in nodes:
                cook_context.get_vray().utils.delete(node)
