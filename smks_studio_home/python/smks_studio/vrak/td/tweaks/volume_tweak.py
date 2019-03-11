'''



'''
import fnmatch
import hashlib
import random
import json

from slop.app.input import Input

from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class VolumeTweak(Geom):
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

        with cook_context.log_section('Finding target PhxShaderSim.'):
            nodes = None  # cache of node plugins
            plugins = []
            patterns = self._get_patterns(targets)
            for pattern in patterns:
                matching_nodes = []
                with cook_context.log_section('Target: %r', pattern):
                    if pattern.startswith('@'):
                        # The target is a selector
                        selector = self.get_entity_from_path(cook_context.app, pattern[1:])
                        matching_nodes = selector.get_selected_nodes(cook_context)
                    else:
                        if nodes is None:
                            nodes = cook_context.get_vray().utils.findByType('PhxShader*')
                        matching_nodes = [node for node in nodes if fnmatch.fnmatch(node.name(), pattern)]
                    if cook_context.verbose():
                        for node in matching_nodes:
                            cook_context.debug_log(node.name())
                plugins.extend(matching_nodes)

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