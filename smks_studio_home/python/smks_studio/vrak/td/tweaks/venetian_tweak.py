'''

Map__98@tex_47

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


class VenetianTweak(Geom):
    skin_glossiness = Param(None)
    skin_reflection_amount = Param(None)
    bones_glossiness = Param(None)

    def get_report(self, app):
        report = super(IgnorePartitions, self).get_report(app)
        report += '<br>'.join((
            'Force SSS to raytrace mode.',
            '',
            '...',
            '',
            '.'
        ))
        return report


    def cook(self, cook_context):

        if self.skin_glossiness is not None:
            cook_context.log('Looking for Map__98@tex_47 to set value %s' % self.skin_glossiness)
            glossicolor = cook_context.get_vray().utils.findByName('*Map__98@tex_47')

            if glossicolor is not None:
                for color in glossicolor:
                    cook_context.log('Tweaking plugin %s' % glossicolor)
                    color.set('texture', cook_context.get_vray().utils.AColor(self.skin_glossiness, self.skin_glossiness, self.skin_glossiness, 1))
                    print color.get('texture')

        if self.skin_reflection_amount is not None:
            cook_context.log('Looking for Map__113@tex_40 to set value %s'%self.skin_reflection_amount)
            speccolor = cook_context.get_vray().utils.findByName('*Map__113@tex_40')

            if speccolor is not None:
                for color in speccolor:
                    cook_context.log('Tweaking plugin %s' %speccolor)
                    color.set('texture', cook_context.get_vray().utils.AColor(self.skin_reflection_amount, self.skin_reflection_amount, self.skin_reflection_amount, 1))

        if self.bones_glossiness is not None:
            cook_context.log('Looking for Map__99@tex_31 to set value %s' % self.bones_glossiness)
            glossicolor = cook_context.get_vray().utils.findByName('*Map__95@tex_53')

            if glossicolor is not None:
                for color in glossicolor:
                    cook_context.log('Tweaking plugin %s' % glossicolor)
                    color.set('texture', cook_context.get_vray().utils.AColor(self.bones_glossiness, self.bones_glossiness, self.bones_glossiness, 1))
                    print color.get('texture')

        if self.bones_glossiness is not None:
            cook_context.log('Looking for Map__99@tex_31 to set value %s' % self.bones_glossiness)
            glossicolor = cook_context.get_vray().utils.findByName('*Map__99@tex_31')

            if glossicolor is not None:
                for color in glossicolor:
                    cook_context.log('Tweaking plugin %s' % glossicolor)
                    color.set('texture', cook_context.get_vray().utils.AColor(self.bones_glossiness, self.bones_glossiness, self.bones_glossiness, 1))
                    print color.get('texture')