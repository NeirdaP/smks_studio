'''
#--- Converting Material to python script
    
scene = VRScene()

#--- Declaration
VRSceneObject(scene, 'TexInvert', 'TexInvert_checker1')
VRSceneObject(scene, 'BRDFBlinn', 'VRayMtl2@blinn')
VRSceneObject(scene, 'BRDFLayered', 'VRayMtl2@brdflayered')
VRSceneObject(scene, 'BRDFBump', 'VRayMtl2@bump')
VRSceneObject(scene, 'BRDFDiffuse', 'VRayMtl2@diffuse')
VRSceneObject(scene, 'TexFresnel', 'VRayMtl2@fresnel')
VRSceneObject(scene, 'MtlSingleBRDF', 'VRayMtl2@material')
VRSceneObject(scene, 'TexChecker', 'checker1')
VRSceneObject(scene, 'TexNoise', 'fractal1')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture2')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture3')

#--- Configuration
scene['TexInvert_checker1'].set(
    color=None,
    invert_alpha=None,
    texture=scene['checker1'],
)
scene['VRayMtl2@blinn'].set(
    affect_alpha=0,
    anisotropy=0.0,
    anisotropy_rotation=0.0,
    anisotropy_uvwgen=None,
    back_side=0,
    color=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_tex=None,
    color_tex_mult=1.0,
    cutoff=0.0010000000474974513,
    fix_dark_edges=1,
    glossyAsGI=1,
    hilightGlossiness=0.800000011920929,
    hilightGlossiness_tex=0.5811966061592102,
    hilightGlossiness_tex_mult=1.0,
    imap_color_thresh=0.25,
    imap_max_rate=1,
    imap_min_rate=-1,
    imap_norm_thresh=0.4000000059604645,
    imap_samples=20,
    interpolation_on=0,
    reflect_dim_distance=100.0,
    reflect_dim_distance_falloff=0.0,
    reflect_dim_distance_on=0,
    reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    reflectionGlossiness=0.800000011920929,
    reflectionGlossiness_tex=0.5811966061592102,
    reflectionGlossiness_tex_mult=1.0,
    soften_edge=0.0,
    subdivs=8,
    trace_depth=5,
    trace_reflections=1,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=scene['VRayMtl2@fresnel'],
    transparency_tex_mult=1.0,
)
scene['VRayMtl2@brdflayered'].set(
    additive_mode=None,
    brdfs=[scene['VRayMtl2@blinn'], scene['VRayMtl2@diffuse']],
    channels=None,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=None,
    transparency_tex_mult=1.0,
    weights=None,
)
scene['VRayMtl2@bump'].set(
    additional_bump=None,
    base_brdf=scene['VRayMtl2@brdflayered'],
    bump_delta_scale=1.0,
    bump_map_mult=1.0,
    bump_shadows=0,
    bump_tex=None,
    bump_tex_color=scene['fractal1'],
    bump_tex_float=None,
    bump_tex_mult=1.0,
    bump_tex_mult_tex=0.05000000074505806,
    compute_bump_for_shadows=0,
    map_type=0,
    maya_compatible=1,
    normal_map_mult=1.0,
    normal_uvwgen=None,
)
scene['VRayMtl2@diffuse'].set(
    color=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_tex=vray.color.Color(0.346227, 0.646000, 0.264860),
    color_tex_alpha_as_transparency=None,
    color_tex_mult=1.0,
    roughness=0.0,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
    transparency_tex_mult=1.0,
    use_irradiance_map=1,
)
scene['VRayMtl2@fresnel'].set(
    black_color=scene['TexInvert_checker1'],
    fresnel_ior=1.600000023841858,
    fresnel_ior_tex=None,
    refract_ior=1.600000023841858,
    refract_ior_tex=None,
    white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
)
scene['VRayMtl2@material'].set(
    allow_negative_colors=1,
    brdf=scene['VRayMtl2@bump'],
    double_sided=1,
    filter=vray.color.Color(1.000000, 1.000000, 1.000000),
)
scene['checker1'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    black_color=vray.color.Color(0.000000, 0.000000, 0.000000),
    color=None,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    contrast=1.0,
    h=1.0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    tile_u=None,
    tile_v=None,
    u=0.0,
    un_noise_phase=0.0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['place2dTexture2'],
    v=0.0,
    w=1.0,
    white_color=vray.color.Color(1.000000, 1.000000, 1.000000),
)
scene['fractal1'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    amplitude1=1.0,
    amplitude_mult=10.0,
    amplitude_ratio=0.7070000171661377,
    clamp=None,
    color=None,
    color1=vray.color.Color(0.000000, 0.000000, 0.000000),
    color1_tex=None,
    color1_tex_mult=1.0,
    color2=vray.color.Color(1.000000, 1.000000, 1.000000),
    color2_tex=None,
    color2_tex_mult=1.0,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    dimensions=2,
    frequency1=20.0,
    frequency_mult=1.0,
    frequency_ratio=2.0,
    h=1.0,
    implode=0.0,
    implode_center=None,
    inflection=0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    noiseType=1,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    octaves=9.0,
    origin=None,
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    persistence=1.0,
    placement_type=0,
    scale=None,
    threshold=0.0,
    tile_u=None,
    tile_v=None,
    time=0.0,
    u=0.0,
    un_noise_phase=0.0,
    use_3d_mapping=0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['place2dTexture3'],
    v=0.0,
    w=1.0,
    wrap=None,
)
scene['place2dTexture2'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=4.0,
    repeat_u_tex=1.0,
    repeat_v=4.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
scene['place2dTexture3'].set(
    coverage_u=1.0,
    coverage_u_tex=1.0,
    coverage_v=1.0,
    coverage_v_tex=1.0,
    mirror_u=0,
    mirror_v=0,
    noise_u=0.0,
    noise_u_tex=0.0,
    noise_v=0.0,
    noise_v_tex=0.0,
    nsamples=1,
    offset_u=0.0,
    offset_u_tex=0.0,
    offset_v=0.0,
    offset_v_tex=0.0,
    repeat_u=1.0,
    repeat_u_tex=1.0,
    repeat_v=1.0,
    repeat_v_tex=1.0,
    rotate_frame=0.0,
    rotate_frame_tex=0.0,
    rotate_uv=0.0,
    rotate_uv_tex=0.0,
    stagger=0,
    translate_frame_u=0.0,
    translate_frame_u_tex=0.0,
    translate_frame_v=0.0,
    translate_frame_v_tex=0.0,
    uv_set_name='',
    uvw_channel=0,
    uvw_channel_tex=None,
    uvwgen=None,
    wrap_u=1,
    wrap_v=1,
)
'''


from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class Test01Shader(Shader):

    diffuse_color = Param(Color(1,0.5,0.5))
    fresnel = Param(1.88)
    repeat_v = Param(1)
    repeat_u = Param()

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
        VRSceneObject(scene, 'TexInvert', 'TexInvert_checker1')
        VRSceneObject(scene, 'BRDFBlinn', 'VRayMtl2@blinn')
        VRSceneObject(scene, 'BRDFLayered', 'VRayMtl2@brdflayered')
        VRSceneObject(scene, 'BRDFBump', 'VRayMtl2@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'VRayMtl2@diffuse')
        VRSceneObject(scene, 'TexFresnel', 'VRayMtl2@fresnel')
        VRSceneObject(scene, 'MtlSingleBRDF', 'VRayMtl2@material')
        VRSceneObject(scene, 'TexChecker', 'checker1')
        VRSceneObject(scene, 'TexNoise', 'fractal1')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture2')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture3')

        #--- Configuration
        scene['TexInvert_checker1'].set(
            color=None,
            invert_alpha=None,
            texture=scene['checker1'],
        )
        scene['VRayMtl2@blinn'].set(
            affect_alpha=0,
            anisotropy=0.0,
            anisotropy_rotation=0.0,
            anisotropy_uvwgen=None,
            back_side=0,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.0010000000474974513,
            fix_dark_edges=1,
            glossyAsGI=1,
            hilightGlossiness=0.800000011920929,
            hilightGlossiness_tex=0.5811966061592102,
            hilightGlossiness_tex_mult=1.0,
            imap_color_thresh=0.25,
            imap_max_rate=1,
            imap_min_rate=-1,
            imap_norm_thresh=0.4000000059604645,
            imap_samples=20,
            interpolation_on=0,
            reflect_dim_distance=100.0,
            reflect_dim_distance_falloff=0.0,
            reflect_dim_distance_on=0,
            reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            reflectionGlossiness=0.800000011920929,
            reflectionGlossiness_tex=0.5811966061592102,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=8,
            trace_depth=5,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['VRayMtl2@fresnel'],
            transparency_tex_mult=1.0,
        )
        scene['VRayMtl2@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['VRayMtl2@blinn'], scene['VRayMtl2@diffuse']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['VRayMtl2@bump'].set(
            additional_bump=None,
            base_brdf=scene['VRayMtl2@brdflayered'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['fractal1'],
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=0.05000000074505806,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=None,
        )
        scene['VRayMtl2@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=self.diffuse_color.to_vray(),
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['VRayMtl2@fresnel'].set(
            black_color=scene['TexInvert_checker1'],
            fresnel_ior=self.fresnel,
            fresnel_ior_tex=None,
            refract_ior=self.fresnel,
            refract_ior_tex=None,
            white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )
        scene['VRayMtl2@material'].set(
            allow_negative_colors=1,
            brdf=scene['VRayMtl2@bump'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['checker1'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            black_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            compatibility_with=1,
            contrast=1.0,
            h=1.0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            tile_u=None,
            tile_v=None,
            u=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['place2dTexture2'],
            v=0.0,
            w=1.0,
            white_color=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['fractal1'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude1=1.0,
            amplitude_mult=10.0,
            amplitude_ratio=0.7070000171661377,
            clamp=None,
            color=None,
            color1=vray.color.Color(0.000000, 0.000000, 0.000000),
            color1_tex=None,
            color1_tex_mult=1.0,
            color2=vray.color.Color(1.000000, 1.000000, 1.000000),
            color2_tex=None,
            color2_tex_mult=1.0,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            compatibility_with=1,
            dimensions=2,
            frequency1=20.0,
            frequency_mult=1.0,
            frequency_ratio=2.0,
            h=1.0,
            implode=0.0,
            implode_center=None,
            inflection=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noiseType=1,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            octaves=9.0,
            origin=None,
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            persistence=1.0,
            placement_type=0,
            scale=None,
            threshold=0.0,
            tile_u=None,
            tile_v=None,
            time=0.0,
            u=0.0,
            un_noise_phase=0.0,
            use_3d_mapping=0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['place2dTexture3'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['place2dTexture2'].set(
            coverage_u=1.0,
            coverage_u_tex=1.0,
            coverage_v=1.0,
            coverage_v_tex=1.0,
            mirror_u=0,
            mirror_v=0,
            noise_u=0.0,
            noise_u_tex=0.0,
            noise_v=0.0,
            noise_v_tex=0.0,
            nsamples=1,
            offset_u=0.0,
            offset_u_tex=0.0,
            offset_v=0.0,
            offset_v_tex=0.0,
            repeat_u=self.repeat_u,
            repeat_u_tex=self.repeat_u,
            repeat_v=self.repeat_v,
            repeat_v_tex=self.repeat_v,
            rotate_frame=0.0,
            rotate_frame_tex=0.0,
            rotate_uv=0.0,
            rotate_uv_tex=0.0,
            stagger=0,
            translate_frame_u=0.0,
            translate_frame_u_tex=0.0,
            translate_frame_v=0.0,
            translate_frame_v_tex=0.0,
            uv_set_name='',
            uvw_channel=0,
            uvw_channel_tex=None,
            uvwgen=None,
            wrap_u=1,
            wrap_v=1,
        )
        scene['place2dTexture3'].set(
            coverage_u=1.0,
            coverage_u_tex=1.0,
            coverage_v=1.0,
            coverage_v_tex=1.0,
            mirror_u=0,
            mirror_v=0,
            noise_u=0.0,
            noise_u_tex=0.0,
            noise_v=0.0,
            noise_v_tex=0.0,
            nsamples=1,
            offset_u=0.0,
            offset_u_tex=0.0,
            offset_v=0.0,
            offset_v_tex=0.0,
            repeat_u=1.0,
            repeat_u_tex=1.0,
            repeat_v=1.0,
            repeat_v_tex=1.0,
            rotate_frame=0.0,
            rotate_frame_tex=0.0,
            rotate_uv=0.0,
            rotate_uv_tex=0.0,
            stagger=0,
            translate_frame_u=0.0,
            translate_frame_u_tex=0.0,
            translate_frame_v=0.0,
            translate_frame_v_tex=0.0,
            uv_set_name='',
            uvw_channel=0,
            uvw_channel_tex=None,
            uvwgen=None,
            wrap_u=1,
            wrap_v=1,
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
        return self._get_plugin(cook_context, 'VRayMtl2@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'VRayMtl2@diffuse')