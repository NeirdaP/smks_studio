'''




BRDFLight surfaceShader1@light_brdf {
  color=surfaceShader1@light_brdf@color;
  transparency=AColor(0, 0, 0, 1);
  doubleSided=1;
  channels=List(
  );
}

TexAColorOp surfaceShader1@light_brdf@color {
  color_a=AColor(0, 0, 0, 1);
  result_alpha=1;
}

MtlSingleBRDF surfaceShader1@material {
  brdf=surfaceShader1@light_brdf;
  allow_negative_colors=1;
}

MayaMtlMatte surfaceShader1@matte {
  mode=3;
  base_mtl=surfaceShader1@material;
  matte_opacity=surfaceShader1@matte_color::intensity;
  alpha_transparency=surfaceShader1@matte_transp::intensity;
}

TexAColorOp surfaceShader1@matte_color {
  color_a=AColor(1, 1, 1, 1);
}

TexAColorOp surfaceShader1@matte_transp {
  color_a=AColor(0, 0, 0, 1);
}

Node pCubeShape1@node {
  transform=TransformHex("0000803F0000000000000000000000000000803F0000000000000000000000000000803F000000002E345ADA927C0BC000000000000000000000000000000000");
  geometry=pCubeShape1@mesh2;
  material=surfaceShader1@matte;
  nsamples=1;
  visible=1;
  user_attributes="";
}

'''

from ._vray_shading_network import VrayShadingNetwork

from ...value_types import AColor
from ..._base_entities import Param
from ..factory import VRAKShadersFactory

@VRAKShadersFactory.register
class SurfaceShader(VrayShadingNetwork):
    _PLUGINS = {
        'light_brdf': 'BRDFLight',
        'material': 'MtlSingleBRDF',
        'matte': 'MayaMtlMatte',
        'matte_color': 'TexAColorOp',
        'matte_transp': 'TexAColorOp',
    }
    color = Param(AColor(0.0, 0.0, 0.0, 1.0))
    matte_opacity = Param(AColor(1.0, 1.0, 1.0, 1.0))
    alpha_transparency = Param(AColor(.0, .0, .0, 1.0))
    
    def _get_acolor_param(self, vray, logger, param_name, param_value, default_rgba=(1,0,0,0)):
        try:
            return param_value.to_vray()
        except:
            logger('warning: could not use %r as %s.%s, using default %r.'%(param_value, self.eid, param_name, default_rgba))
            return vray.acolor.AColor(*default_rgba)
    
    def _get_colors(self, vray, logger):
        color = self._get_acolor_param(vray, logger, 'color', self.color)
        matte_opacity = self._get_acolor_param(vray, logger, 'matte_opacity', self.matte_opacity, (1.0, 1.0, 1.0, 1.0))
        alpha_transparency = self._get_acolor_param(vray, logger, 'alpha_transparency', self.alpha_transparency, (.0, .0, .0, 1.0))
        return color, matte_opacity, alpha_transparency
    
    def _create_plugins(self, cook_context):
        vray = cook_context.get_vray()
        logger = cook_context.log
        color, matte_opacity, alpha_transparency = self._get_colors(vray, logger)

        light_brdf = self._create(
            vray, 'light_brdf',
            color=color,
            transparency=AColor(0, 0, 0, 1),
            doubleSided=1,
            channels=[],
        )
        
        material = self._create(
            vray, 'material',
            brdf=light_brdf,
            allow_negative_colors=1,
        )
        
        matte_color = self._create(
            vray, 'matte_color',
            color_a=matte_opacity
        )
        
        matte_transp = self._create(
            vray, 'matte_transp',
            color_a=alpha_transparency
        )
        
        matte = self._create(
            vray, 'matte',
            mode=3,
            base_mtl=material,
            matte_opacity=matte_color.output('intensity'),
            alpha_transparency=matte_transp.output('intensity'),
        )
        
    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'matte')
    
    def get_texture_plugin(self, cook_context):
        raise Exception('SurfaceShader does not have a texture plugin')
    

@VRAKShadersFactory.register
class BlackHole(SurfaceShader):
    
    def _get_colors(self, vray, logger):
        color = vray.acolor.AColor(.0, .0, .0, 1.0)
        matte_opacity = vray.acolor.AColor(.0, .0, .0, 1.0)
        alpha_transparency = vray.acolor.AColor(.0, .0, .0, 1.0)
        return color, matte_opacity, alpha_transparency
        