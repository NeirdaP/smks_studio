'''



'''
import fnmatch
import hashlib
import random
import json

from slop.app.input import FormInput

from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class Subdivs_Tweak(Geom):

    activate = BoolParam(True)
    subdivs_value = Param(150)
    light_mode = BoolParam(True)


    def get_report(self, app):
        report = super(IgnorePartitions, self).get_report(app)
        report += '<br>'.join((
            'Force SSS to raytrace mode.',
            'light mode : None, Add, Only',
            '...',
            '',
            '.'
        ))
        return report


    def post_cook(self, cook_context):

        nodes = cook_context.get_vray().utils.findByType('BRDF*')
        if self.activate is False:
            cook_context.debug_log('Switch is off. Activate it if you want it. Aborting...')
        else:
            if nodes:
                for node in nodes:
                    params = cook_context.get_vray().utils.getPluginParams(node)
                    for i in params:
                        if i == 'raytraced_subdivs':
                            node.set('raytraced_subdivs', self.subdivs_value)
                        if i == 'subdivs':
                            node.set('subdivs', self.subdivs_value)

            lights = cook_context.get_vray().utils.findByType('*Light*')
            light_mode = self.light_mode
            if light_mode is True:
                if lights:
                    for light in lights:
                        params = cook_context.get_vray().utils.getPluginParams(light)
                        for i in params:
                            if 'ubdiv' in i:
                                cook_context.debug_log('Setting %s to %d for %s'%(i, self.subdivs_value, light.name()))
                                light.set(i, self.subdivs_value)