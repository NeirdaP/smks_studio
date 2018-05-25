'''

BRDFLight AO_ss@light_brdf {
  color=AO_ss@light_brdf@color;
  transparency=AColor(0, 0, 0, 1);
  doubleSided=1;
  channels=List(
  );
}

TexAColorOp AO_ss@light_brdf@color {
  color_a=AO_VRayDirt;
  result_alpha=1;
}

TexDirt AO_VRayDirt {
  white_color=AColor(1, 1, 1, 1);
  black_color=AColor(0, 0, 0, 1);
  radius=20;
  distribution=1;
  falloff=1;
  subdivs=32;
  bias_x=0;
  bias_y=0;
  bias_z=0;
  ignore_for_gi=1;
  consider_same_object_only=0;
  invert_normal=0;
  double_sided=0;
  work_with_transparency=0;
  ignore_self_occlusion=0;
  render_nodes_inclusive=0;
  affect_result_nodes_inclusive=1;
  mode=0;
  environment_occlusion=0;
  affect_reflection_elements=0;
  glossiness=1;
}

MtlSingleBRDF AO_ss@material {
  brdf=AO_ss@light_brdf;
  allow_negative_colors=1;
}

MayaMtlMatte AO_ss@matte {
  mode=3;
  base_mtl=AO_ss@material;
  matte_opacity=AO_ss@matte_color::intensity;
  alpha_transparency=AO_ss@matte_transp::intensity;
}

TexAColorOp AO_ss@matte_color {
  color_a=AColor(1, 1, 1, 1);
}

TexAColorOp AO_ss@matte_transp {
  color_a=AColor(0, 0, 0, 1);
}

'''



from ._vray_shading_network import VrayShadingNetwork

from ...value_types import AColor
from ..._base_entities import Param, ChoiceParam
from ..factory import VRAKShadersFactory

@VRAKShadersFactory.register
class AmbiantOcclusionSurfaceShader(VrayShadingNetwork):
    _PLUGINS = {
        'light_brdf': 'BRDFLight',
        'texture': 'TexAColorOp',
        'dirt': 'TexDirt',
        'material': 'MtlSingleBRDF',
        'matte': 'MayaMtlMatte',
        'matte_color': 'TexAColorOp',
        'matte_transp': 'TexAColorOp',
    }
    _QUALITY_NAMES = ['Fast&Dirty', 'Fast', 'Ok', 'Good', 'Clean&Slow']
    _QUALITY_VALUES = [4, 8, 16, 32, 64]
    
    _RADIUS_NAMES = ['Tiny', 'Small', 'Normal', 'Wide', 'Your Sister']
    _RADIUS_VALUES = [2, 10, 20, 80, 180]
    
    quality = ChoiceParam(_QUALITY_NAMES, _QUALITY_NAMES[3])
    radius = ChoiceParam(_RADIUS_NAMES, _RADIUS_NAMES[2])
    
    def _get_quality(self):
        q_name = self.quality
        return dict(zip(self._QUALITY_NAMES, self._QUALITY_VALUES))[q_name]
        
    def _get_radius(self):
        r_name = self.radius
        return dict(zip(self._RADIUS_NAMES, self._RADIUS_VALUES))[r_name]
    
    def _create_texture(self, cook_context):
        vray = cook_context.get_vray()
        
        quality = self._get_quality()
        radius = self._get_radius()
        
        dirt = self._create(
            vray, 'dirt',
            white_color=AColor(1, 1, 1, 1),
            black_color=AColor(0, 0, 0, 1),
            radius=radius,
            distribution=1,
            falloff=1,
            subdivs=quality,
            bias_x=0,
            bias_y=0,
            bias_z=0,
            ignore_for_gi=1,
            consider_same_object_only=0,
            invert_normal=0,
            double_sided=0,
            work_with_transparency=0,
            ignore_self_occlusion=0,
            render_nodes_inclusive=0,
            affect_result_nodes_inclusive=1,
            mode=0,
            environment_occlusion=0,
            affect_reflection_elements=0,
            glossiness=1,
        )
        
        self._create(
            vray, 'texture',
            color_a=dirt,
            result_alpha=1,
        )

    def _create_plugins(self, cook_context):
        if 'texture' not in self._plugins:
            self._create_texture(cook_context)
        
        vray = cook_context.get_vray()

        light_brdf = self._create(
            vray, 'light_brdf',
            color=self._plugins['texture'],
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
            color_a=AColor(1,1,1,1)
        )
        
        matte_transp = self._create(
            vray, 'matte_transp',
            color_a=AColor(0,0,0,1)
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
        # Let's not creat all if not requested yet:
        if not 'AO_VRayDirt' in self._plugins:
            self._create_texture(cook_context)
        return self._get_plugin(cook_context, 'texture')
    
