'''
#--- Converting Material to python script
    
scene = VRScene()

#--- Declaration
VRSceneObject(scene, 'BRDFWard', 'Metal_vr_Mtl@blinn')
VRSceneObject(scene, 'BRDFLayered', 'Metal_vr_Mtl@brdflayered')
VRSceneObject(scene, 'BRDFDiffuse', 'Metal_vr_Mtl@diffuse')
VRSceneObject(scene, 'TexFresnel', 'Metal_vr_Mtl@fresnel')
VRSceneObject(scene, 'MtlSingleBRDF', 'Metal_vr_Mtl@material')
VRSceneObject(scene, 'MayaGamma', 'gamma_Metal')

#--- Configuration
scene['Metal_vr_Mtl@blinn'].set(
    affect_alpha=0,
    anisotropy=-0.62130177021026611,
    anisotropy_rotation=0.0,
    anisotropy_uvwgen=None,
    back_side=0,
    color=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_tex=None,
    color_tex_mult=1.0,
    cutoff=0.0010000000474974513,
    fix_dark_edges=1,
    glossyAsGI=1,
    gtr_gamma=2.0,
    hilightGlossiness=0.80000001192092896,
    hilightGlossiness_tex=0.94999998807907104,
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
    reflectionGlossiness_tex=0.94999998807907104,
    reflectionGlossiness_tex_mult=1.0,
    soften_edge=0.0,
    subdivs=40,
    trace_depth=3,
    trace_reflections=1,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=scene['Metal_vr_Mtl@fresnel'],
    transparency_tex_mult=1.0,
)
scene['Metal_vr_Mtl@brdflayered'].set(
    additive_mode=None,
    brdfs=[scene['Metal_vr_Mtl@blinn'], scene['Metal_vr_Mtl@diffuse']],
    channels=[],
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=None,
    transparency_tex_mult=1.0,
    weights=None,
)
scene['Metal_vr_Mtl@diffuse'].set(
    color=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_tex=scene['gamma_Metal']['color'],
    color_tex_alpha_as_transparency=None,
    color_tex_mult=1.0,
    roughness=0.0,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex_mult=1.0,
    use_irradiance_map=1,
)
scene['Metal_vr_Mtl@fresnel'].set(
    black_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    fresnel_ior=1.6000000238418579,
    fresnel_ior_tex=None,
    refract_ior=1.6000000238418579,
    refract_ior_tex=None,
    white_color=vray.acolor.AColor(Color(1.000000, 1.000000, 1.000000), 1.000000),
)
scene['Metal_vr_Mtl@material'].set(
    allow_negative_colors=1,
    brdf=scene['Metal_vr_Mtl@brdflayered'],
    double_sided=1,
    filter=vray.color.Color(1.000000, 1.000000, 1.000000),
)
scene['gamma_Metal'].set(
    color=None,
    gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
    input=vray.color.Color(0.137560, 0.137560, 0.137560),
)
'''


from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class metalShader(Shader):

    #diffuse_Color = Param('P:/PROJECTS/BDS/_WORK_/Bank/Paint/Shad/ACTORS/Shared/Theo/Theo-Shad-Maps/Theo-Shad-Maps/CLOTHES_TOP-RGB-4K.jpg')
    diffuse_Color = Param(Color(0.2, 0.2, 0.2))
    specular_Color = Param(Color(1, 1, 1))
    glossiness = Param(0.98)
    subdivs = Param(8)
    ior = Param(2.5)
    anisotropy = Param(0)

    def get_report(self, app):
        ret = super(metalShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>metalShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Basic metal material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No maps.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, ctx):
        vray = ctx.get_vray()

        with ctx.log_section('creating shding network'):
            #--- Converting Material to python script
    
            scene = VRScene()

            #--- Declaration
            VRSceneObject(scene, 'BRDFWard', 'Metal_vr_Mtl@blinn')
            VRSceneObject(scene, 'BRDFLayered', 'Metal_vr_Mtl@brdflayered')
            VRSceneObject(scene, 'BRDFDiffuse', 'Metal_vr_Mtl@diffuse')
            VRSceneObject(scene, 'TexFresnel', 'Metal_vr_Mtl@fresnel')
            VRSceneObject(scene, 'TexAColorOp', 'Metal_vr_Mtl@fresnel_black_color@tex_with_amount')
            VRSceneObject(scene, 'MtlSingleBRDF', 'Metal_vr_Mtl@material')
            VRSceneObject(scene, 'MayaGamma', 'gamma_Metal')

            #--- Configuration
            scene['Metal_vr_Mtl@blinn'].set(
                affect_alpha=0,
                anisotropy=self.anisotropy,
                anisotropy_rotation=0.0,
                anisotropy_uvwgen=None,
                back_side=0,
                color=vray.color.Color(1.000000, 1.000000, 1.000000),
                color_tex=None,
                color_tex_mult=1.0,
                cutoff=0.0010000000474974513,
                fix_dark_edges=1,
                glossyAsGI=1,
                # gtr_gamma=2.0,
                hilightGlossiness=0.8,
                hilightGlossiness_tex=self.glossiness,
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
                reflectionGlossiness=0.8,
                reflectionGlossiness_tex=self.glossiness,
                reflectionGlossiness_tex_mult=1.0,
                soften_edge=0.0,
                subdivs=self.subdivs,
                trace_depth=3,
                trace_reflections=1,
                transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
                transparency_tex=scene['Metal_vr_Mtl@fresnel'],
                transparency_tex_mult=1.0,
            )
            scene['Metal_vr_Mtl@brdflayered'].set(
                additive_mode=None,
                brdfs=[scene['Metal_vr_Mtl@blinn'], scene['Metal_vr_Mtl@diffuse']],
                channels=[],
                transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
                transparency_tex=None,
                transparency_tex_mult=1.0,
                weights=None,
            )
            scene['Metal_vr_Mtl@diffuse'].set(
                color=vray.color.Color(0.000000, 0.000000, 0.000000),
                color_tex=scene['gamma_Metal']['color'],
                color_tex_alpha_as_transparency=None,
                color_tex_mult=1.0,
                roughness=0.0,
                transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
                transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
                transparency_tex_mult=1.0,
                use_irradiance_map=1,
            )
            scene['Metal_vr_Mtl@fresnel'].set(
                black_color=scene['Metal_vr_Mtl@fresnel_black_color@tex_with_amount']['difference'],
                fresnel_ior=self.ior,
                fresnel_ior_tex=None,
                refract_ior=self.ior,
                refract_ior_tex=None,
                white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            )
            scene['Metal_vr_Mtl@fresnel_black_color@tex_with_amount'].set(
                alpha=None,
                blue=None,
                color_a=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
                color_b=self.specular_Color.to_vray(),
                difference=None,
                division=None,
                green=None,
                intensity=None,
                maximum=None,
                minimum=None,
                mode=0,
                mult_a=None,
                mult_b=0.5,
                power=None,
                product=None,
                red=None,
                result_a=None,
                result_alpha=None,
                result_b=None,
                sum=None,
            )
            scene['Metal_vr_Mtl@material'].set(
                allow_negative_colors=1,
                brdf=scene['Metal_vr_Mtl@brdflayered'],
                double_sided=1,
                filter=vray.color.Color(1.000000, 1.000000, 1.000000),
            )
            scene['gamma_Metal'].set(
                color=None,
                gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
                input=self.diffuse_Color.to_vray(),
            )



        
        return scene
    
    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            with cook_context.log_section('Create Python VRay Scene %r', self.eid):
                self._vrscene = self._create_vrscene(cook_context)
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r'%(name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'Metal_vr_Mtl@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'Metal_vr_Mtl@diffuse')