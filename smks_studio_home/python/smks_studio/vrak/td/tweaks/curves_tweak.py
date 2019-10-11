from vrak.entities._base_entities import Geom


class CurveDelete(Geom):

    def get_report(self, app):
        report = super(CurveDelete, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def cook(self, cook_context):
        curves = cook_context.get_vray().utils.findByName('*NurbsCurveMaterial*')

        for curve in curves:
            cook_context.debug_log('Deleting %r' % curve.name())
            cook_context.get_vray().utils.delete(curve)
