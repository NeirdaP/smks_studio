'''
scene = VRScene()

#--- Declaration
VRSceneObject(scene, 'BRDFBlinn', 'base_vr_Mtl@blinn')
VRSceneObject(scene, 'TexAColorOp', 'base_vr_Mtl@blinn_transparency_tex@tex_with_amount')
VRSceneObject(scene, 'BRDFLayered', 'base_vr_Mtl@brdflayered')
VRSceneObject(scene, 'BRDFDiffuse', 'base_vr_Mtl@diffuse')
VRSceneObject(scene, 'MtlSingleBRDF', 'base_vr_Mtl@material')

#--- Configuration
scene['base_vr_Mtl@blinn'].set(
    affect_alpha=0,
    anisotropy=0.0,
    anisotropy_rotation=0.0,
    anisotropy_uvwgen=None,
    back_side=0,
    color=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_tex=None,
    color_tex_mult=1.0,
    cutoff=0.0099999997764825821,
    fix_dark_edges=0,
    glossyAsGI=1,
    hilightGlossiness=0.80000001192092896,
    hilightGlossiness_tex=0.99900001287460327,
    hilightGlossiness_tex_mult=1.0,
    imap_color_thresh=0.25,
    imap_max_rate=1,
    imap_min_rate=-1,
    imap_norm_thresh=0.40000000596046448,
    imap_samples=20,
    interpolation_on=0,
    reflect_dim_distance=100.0,
    reflect_dim_distance_falloff=0.0,
    reflect_dim_distance_on=0,
    reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    reflectionGlossiness=0.80000001192092896,
    reflectionGlossiness_tex=0.99900001287460327,
    reflectionGlossiness_tex_mult=1.0,
    soften_edge=0.0,
    subdivs=8,
    trace_depth=5,
    trace_reflections=1,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=scene['base_vr_Mtl@blinn_transparency_tex@tex_with_amount']['difference'],
    transparency_tex_mult=1.0,
)
scene['base_vr_Mtl@blinn_transparency_tex@tex_with_amount'].set(
    alpha=None,
    blue=None,
    color_a=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
    color_b=vray.color.Color(0.001000, 0.001000, 0.001000),
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=0.99900001287460327,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=None,
    result_b=None,
    sum=None,
)
scene['base_vr_Mtl@brdflayered'].set(
    additive_mode=None,
    brdfs=[scene['base_vr_Mtl@blinn'], scene['base_vr_Mtl@diffuse']],
    channels=[],
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=None,
    transparency_tex_mult=1.0,
    weights=None,
)
scene['base_vr_Mtl@diffuse'].set(
    color=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_tex=vray.color.Color(0.382986, 0.382986, 0.382986),
    color_tex_mult=1.0,
    roughness=0.0,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex_mult=1.0,
    use_irradiance_map=1,
)
scene['base_vr_Mtl@material'].set(
    allow_negative_colors=1,
    brdf=scene['base_vr_Mtl@brdflayered'],
    double_sided=1,
    filter=vray.color.Color(1.000000, 1.000000, 1.000000),
)
'''


from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class BaseShader(Shader):

    def get_report(self, app):
        ret = super(BaseShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>BaseShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Simple grey basic material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Just a diffuse grey and soft blinn.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No parameters.</span></p>
<p style="padding-left: 30px;">&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Not very useful...</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'BRDFBlinn', 'base_vr_Mtl@blinn')
        VRSceneObject(scene, 'TexAColorOp', 'base_vr_Mtl@blinn_transparency_tex@tex_with_amount')
        VRSceneObject(scene, 'BRDFLayered', 'base_vr_Mtl@brdflayered')
        VRSceneObject(scene, 'BRDFDiffuse', 'base_vr_Mtl@diffuse')
        VRSceneObject(scene, 'MtlSingleBRDF', 'base_vr_Mtl@material')

        #--- Configuration
        scene['base_vr_Mtl@blinn'].set(
            affect_alpha=0,
            anisotropy=0.0,
            anisotropy_rotation=0.0,
            anisotropy_uvwgen=None,
            back_side=0,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.0099999997764825821,
            fix_dark_edges=0,
            glossyAsGI=1,
            hilightGlossiness=0.80000001192092896,
            hilightGlossiness_tex=0.99900001287460327,
            hilightGlossiness_tex_mult=1.0,
            imap_color_thresh=0.25,
            imap_max_rate=1,
            imap_min_rate=-1,
            imap_norm_thresh=0.40000000596046448,
            imap_samples=20,
            interpolation_on=0,
            reflect_dim_distance=100.0,
            reflect_dim_distance_falloff=0.0,
            reflect_dim_distance_on=0,
            reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            reflectionGlossiness=0.80000001192092896,
            reflectionGlossiness_tex=0.99900001287460327,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=8,
            trace_depth=5,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['base_vr_Mtl@blinn_transparency_tex@tex_with_amount']['difference'],
            transparency_tex_mult=1.0,
        )
        scene['base_vr_Mtl@blinn_transparency_tex@tex_with_amount'].set(
            alpha=None,
            blue=None,
            color_a=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_b=vray.color.Color(0.001000, 0.001000, 0.001000),
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=0.99900001287460327,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['base_vr_Mtl@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['base_vr_Mtl@blinn'], scene['base_vr_Mtl@diffuse']],
            channels=[],
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['base_vr_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=vray.color.Color(0.184, 0.184, 0.184),
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['base_vr_Mtl@material'].set(
            allow_negative_colors=1,
            brdf=scene['base_vr_Mtl@brdflayered'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        
        return scene
    
    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            with cook_context.log_section('Create Python VRay Scene %r', self.eid):
                self._vrscene = self._create_vrscene(cook_context.get_vray())
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r'%(name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'base_vr_Mtl@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'base_vr_Mtl@blinn_transparency_tex@tex_with_amount')