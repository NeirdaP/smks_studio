from ._vray_shading_network import VrayShadingNetwork

from ...value_types import Color
from ..._base_entities import Param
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

        lambert = self._create(
            vray, 'lambert',
            alpha=None,
            blue=None,
            color_a=vray.color.Color(1.0, 0.0, 0.0),
            color_b=None,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=0.8,
            mult_b=None,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        print lambert
        self.set_vray_param(render_context, lambert, 'color_a', self.color)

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

        self._create(
            vray, 'material',
            allow_negative_colors=1,
            brdf=diffuse,
            double_sided=None,
            filter=vray.color.Color(1.000000,1.000000,1.000000)
        )

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'lambert')
