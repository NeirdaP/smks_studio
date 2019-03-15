from vrak.entities._base_entities import UtilWithTargets
from vrak.entities._base_entities import Param, BoolParam

from vrak.entities.value_types import AColor, Color


class VolumeTweak(UtilWithTargets):
    targets = Param()
    camera_visibility = Param(1)
    reflections_visibility = Param(1)
    refractions_visibility = Param(1)
    shadows_visibility = Param(1)
    delete = BoolParam(False)
    smoke_color = Param(AColor(1,1,1,1))
    scatter_strength = Param(1)
    shadow_strength = Param(1)

    def get_report(self, app):
        report = super(VolumeTweak, self).get_report(app)
        report += '<br>'.join((
            'Allow to access yeti render options.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def cook(self, cook_context):

        targets = self.targets
        if not targets:
            cook_context.log('No target set. Skipping...')
            return

        plugins = self.get_nodes_from_pattern(cook_context, targets, 'PhxShader*')

        nodes = plugins
        base_volume = cook_context.get_vray().utils.findByType('PhxShaderSimVol')[0]
        volume_list = base_volume.get('phoenix_sim')
        if nodes:
            for node in nodes:
                cook_context.log('Applying volume tweaks on node %s'%node.name())
                try:
                    if self.delete is True:
                        if node.type() == 'PhxShaderSimVol':
                            cook_context.log('Ignoring main volume')
                        else:
                            if node in volume_list:
                                volume_list.remove(node)
                            cook_context.get_vray().utils.delete(node)
                    else:
                        if node.type() == 'PhxShaderSim':
                            node.set('camera_visibility', self.camera_visibility)
                            node.set('reflections_visibility', self.reflections_visibility)
                            node.set('refractions_visibility', self.refractions_visibility)
                            node.set('shadows_visibility', self.shadows_visibility)
                            node.set('transfext', self.scatter_strength)
                            node.set('shad_strength', self.shadow_strength)
                            node.set('simple_color', self.smoke_color.to_vray())
                except Exception, e:
                    cook_context.log(e)
        cook_context.log('Looking for volume status')
        base_volume.set('phoenix_sim', volume_list)
        if len(base_volume.get('phoenix_sim')) == 0:
            cook_context.get_vray().utils.delete(base_volume)