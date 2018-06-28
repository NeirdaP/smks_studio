'''


'BRDFDiffuse': [{'PLUGIN NAME': 'lambert1@diffuse_brdf',
                          'PLUGIN PARAMS': ['color = Color(0.000000, 0.000000, 0.000000)',
                                            'color_tex-->lambert1@diffuse_brdf_color_tex@tex_with_amount',
                                            'color_tex_mult = 1.0',
                                            'roughness = None',
                                            'transparency = Color(0.000000, 0.000000, 0.000000)',
                                            'transparency_tex = None',
                                            'transparency_tex_mult = 1.0',
                                            'use_irradiance_map = None'],
                          'PLUGIN TYPE': 'BRDFDiffuse'}],


'MtlSingleBRDF': [{'PLUGIN NAME': 'lambert1@material',
                            'PLUGIN PARAMS': ['allow_negative_colors = 1',
                                              'brdf-->lambert1@diffuse_brdf',
                                              'double_sided = None',
                                              'filter = Color(1.000000, 1.000000, 1.000000)'],
                            'PLUGIN TYPE': 'MtlSingleBRDF'}],

'TexAColorOp': [{'PLUGIN NAME': 'lambert1@diffuse_brdf_color_tex@tex_with_amount',
                          'PLUGIN PARAMS': ['alpha = None',
                                            'blue = None',
                                            'color_a = Color(0.500000, 0.500000, 0.500000)',
                                            'color_b = None',
                                            'difference = None',
                                            'division = None',
                                            'green = None',
                                            'intensity = None',
                                            'maximum = None',
                                            'minimum = None',
                                            'mode = 0',
                                            'mult_a = 0.80000001192092896',
                                            'mult_b = None',
                                            'power = None',
                                            'product = None',
                                            'red = None',
                                            'result_a = None',
                                            'result_alpha = None',
                                            'result_b = None',
                                            'sum = None'],
                          'PLUGIN TYPE': 'TexAColorOp'}]}}

'''         

from ._vray_shading_network import VrayShadingNetwork

from ...value_types import Color
from ..._base_entities import Shader, Param
from ..factory import VRAKShadersFactory

@VRAKShadersFactory.register
class BasicShader(VrayShadingNetwork):
    _PLUGINS = {
        'lambert': 'TexAColorOp',
        'diffuse': 'BRDFDiffuse',
        'material': 'MtlSingleBRDF',
    }
    
    color = Param(Color(.5, .25, .0))
    
    def _create_plugins(self, render_context):
        vray = render_context.get_vray()
        
        try:
            color = self.color.to_vray()
        except:
            print('warning: could not use %r as %s.color, using default (RED).'%(self.color, self.eid))
            color = vray.color.Color(1.0, 0.0, 0.0)
            
        lambert = self._create(
            vray, 'lambert',
            alpha=None,
            blue=None,
            color_a=color,
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=0.80000001192092896,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        
        diffuse = self._create(
            vray, 'diffuse',
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=lambert,
            color_tex_mult=1.0,
            roughness=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            use_irradiance_map=None
        )

        material = self._create(
            vray, 'material',
            allow_negative_colors=1,
            brdf=diffuse,
            double_sided=None,
            filter=vray.color.Color(1.000000,1.000000,1.000000)
        )

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'lambert')
    
