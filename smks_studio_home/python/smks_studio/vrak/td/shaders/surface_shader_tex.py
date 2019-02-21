'''
#--- Converting Material to python script
    
scene = VRScene()

#--- Declaration
VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_0_g1_0')
VRSceneObject(scene, 'BRDFLight', 'ss_sky@light_brdf')
VRSceneObject(scene, 'TexAColorOp', 'ss_sky@light_brdf@color')
VRSceneObject(scene, 'MtlSingleBRDF', 'ss_sky@material')
VRSceneObject(scene, 'MayaMtlMatte', 'ss_sky@matte')
VRSceneObject(scene, 'TexAColorOp', 'ss_sky@matte_color')
VRSceneObject(scene, 'TexAColorOp', 'ss_sky@matte_transp')
VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'ss_sky_2dT')
VRSceneObject(scene, 'TexBitmap', 'ss_sky_file@ss_sky_2dT')

#--- Configuration
scene['bitmapBuffer_0_g1_0'].set(
    allow_negative_colors=1,
    color_space=0,
    file='L:/__TEMP__/MCARON/_Hair/snook_brows_baseHead.tif',
    filter_blur=1.0,
    filter_type=0,
    frame_number=0,
    frame_offset=0,
    frame_sequence=None,
    gamma=1.0,
    ifl_end_condition=0,
    ifl_playback_rate=1.0,
    ifl_start_frame=0,
    interpolation=0,
    load_file=1,
    maya_compatible=1,
    psd_alpha_name=None,
    psd_group_name=None,
    use_data_window=None,
)
scene['ss_sky@light_brdf'].set(
    channels=[],
    color=scene['ss_sky@light_brdf@color'],
    colorMultiplier=1.0,
    compensateExposure=None,
    doubleSided=1,
    emitOnBackSide=None,
    multiplyByOpacity=None,
    transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
)
scene['ss_sky@light_brdf@color'].set(
    alpha=None,
    blue=None,
    color_a=scene['ss_sky_file@ss_sky_2dT'],
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=1.0,
    result_b=None,
    sum=None,
)
scene['ss_sky@material'].set(
    allow_negative_colors=1,
    brdf=scene['ss_sky@light_brdf'],
    double_sided=1,
    filter=vray.color.Color(1.000000, 1.000000, 1.000000),
)
scene['ss_sky@matte'].set(
    alpha_transparency=scene['ss_sky@matte_transp']['intensity'],
    base_mtl=scene['ss_sky@material'],
    matte_opacity=scene['ss_sky@matte_color']['intensity'],
    mode=3,
)
scene['ss_sky@matte_color'].set(
    alpha=None,
    blue=None,
    color_a=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=None,
    result_b=None,
    sum=None,
)
scene['ss_sky@matte_transp'].set(
    alpha=None,
    blue=None,
    color_a=vray.color.Color(0.000000, 0.000000, 0.000000),
    color_b=None,
    difference=None,
    division=None,
    green=None,
    intensity=None,
    maximum=None,
    minimum=None,
    mode=0,
    mult_a=None,
    mult_b=None,
    power=None,
    product=None,
    red=None,
    result_a=None,
    result_alpha=None,
    result_b=None,
    sum=None,
)
scene['ss_sky_2dT'].set(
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
scene['ss_sky_file@ss_sky_2dT'].set(
    alpha_from_intensity=0,
    alpha_mult=1.0,
    alpha_offset=0.0,
    bitmap=scene['bitmapBuffer_0_g1_0'],
    color=None,
    color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
    color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
    compatibility_with=1,
    h=1.0,
    invert=0,
    invert_alpha=None,
    jitter=0.0,
    nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
    out_alpha=None,
    out_intensity=None,
    out_transparency=None,
    placement_type=0,
    tile=1,
    tile_u=None,
    tile_v=None,
    u=0.0,
    un_noise_phase=0.0,
    uv_noise_amount=1.0,
    uv_noise_animate=None,
    uv_noise_levels=1.0,
    uv_noise_on=None,
    uv_noise_size=1.0,
    uvwgen=scene['ss_sky_2dT'],
    v=0.0,
    w=1.0,
)

'''

from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class surfaceTexShader(Shader):
    # diffuse_Color = Param('P:/PROJECTS/BDS/_WORK_/Bank/Paint/Shad/ACTORS/Shared/Theo/Theo-Shad-Maps/Theo-Shad-Maps/CLOTHES_TOP-RGB-4K.jpg')
    diffuse_Color = Param(Color(1, 1, 1))

    def pre_cook(self, exec_context):
        self._vrscene = None

    def _create_vrscene(self, ctx):
        vray = ctx.get_vray()

        with ctx.log_section('creating shding network'):

            # --- Converting Material to python script

            scene = VRScene()

            # --- Declaration
            VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_0_g1_0')
            VRSceneObject(scene, 'BRDFLight', 'ss_sky@light_brdf')
            VRSceneObject(scene, 'TexAColorOp', 'ss_sky@light_brdf@color')
            VRSceneObject(scene, 'MtlSingleBRDF', 'ss_sky@material')
            VRSceneObject(scene, 'MayaMtlMatte', 'ss_sky@matte')
            VRSceneObject(scene, 'TexAColorOp', 'ss_sky@matte_color')
            VRSceneObject(scene, 'TexAColorOp', 'ss_sky@matte_transp')
            VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'ss_sky_2dT')
            VRSceneObject(scene, 'TexBitmap', 'ss_sky_file@ss_sky_2dT')

            try:
                self.diffuse_Color.to_vray()

            except AttributeError:
                tex_param = scene['ss_sky_file@ss_sky_2dT']
                tex_map_param = str(self.diffuse_Color)

            else:
                tex_param = self.diffuse_Color.to_vray()
                tex_map_param = None

                ctx.log("tex_param: %r", tex_param)
                ctx.log("tex_map_param: %r", tex_map_param)

            # --- Configuration
            scene['bitmapBuffer_0_g1_0'].set(
                allow_negative_colors=1,
                color_space=1,
                file=tex_map_param,
                filter_blur=1.0,
                filter_type=0,
                frame_number=0,
                frame_offset=0,
                frame_sequence=None,
                gamma=0.454,
                ifl_end_condition=0,
                ifl_playback_rate=1.0,
                ifl_start_frame=0,
                interpolation=0,
                load_file=1,
                maya_compatible=1,
                psd_alpha_name=None,
                psd_group_name=None,
                use_data_window=None,
            )
            scene['ss_sky@light_brdf'].set(
                channels=[],
                color=scene['ss_sky@light_brdf@color'],
                colorMultiplier=1.0,
                compensateExposure=None,
                doubleSided=1,
                emitOnBackSide=None,
                multiplyByOpacity=None,
                transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            )
            scene['ss_sky@light_brdf@color'].set(
                alpha=None,
                blue=None,
                color_a=tex_param,
                color_b=None,
                difference=None,
                division=None,
                green=None,
                intensity=None,
                maximum=None,
                minimum=None,
                mode=0,
                mult_a=None,
                mult_b=None,
                power=None,
                product=None,
                red=None,
                result_a=None,
                result_alpha=1.0,
                result_b=None,
                sum=None,
            )
            scene['ss_sky@material'].set(
                allow_negative_colors=1,
                brdf=scene['ss_sky@light_brdf'],
                double_sided=1,
                filter=vray.color.Color(1.000000, 1.000000, 1.000000),
            )
            scene['ss_sky@matte'].set(
                alpha_transparency=scene['ss_sky@matte_transp']['intensity'],
                base_mtl=scene['ss_sky@material'],
                matte_opacity=scene['ss_sky@matte_color']['intensity'],
                mode=3,
            )
            scene['ss_sky@matte_color'].set(
                alpha=None,
                blue=None,
                color_a=vray.color.Color(1.000000, 1.000000, 1.000000),
                color_b=None,
                difference=None,
                division=None,
                green=None,
                intensity=None,
                maximum=None,
                minimum=None,
                mode=0,
                mult_a=None,
                mult_b=None,
                power=None,
                product=None,
                red=None,
                result_a=None,
                result_alpha=None,
                result_b=None,
                sum=None,
            )
            scene['ss_sky@matte_transp'].set(
                alpha=None,
                blue=None,
                color_a=vray.color.Color(0.000000, 0.000000, 0.000000),
                color_b=None,
                difference=None,
                division=None,
                green=None,
                intensity=None,
                maximum=None,
                minimum=None,
                mode=0,
                mult_a=None,
                mult_b=None,
                power=None,
                product=None,
                red=None,
                result_a=None,
                result_alpha=None,
                result_b=None,
                sum=None,
            )
            scene['ss_sky_2dT'].set(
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
            scene['ss_sky_file@ss_sky_2dT'].set(
                alpha_from_intensity=0,
                alpha_mult=1.0,
                alpha_offset=0.0,
                bitmap=scene['bitmapBuffer_0_g1_0'],
                color=None,
                color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
                color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
                compatibility_with=1,
                h=1.0,
                invert=0,
                invert_alpha=None,
                jitter=0.0,
                nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
                out_alpha=None,
                out_intensity=None,
                out_transparency=None,
                placement_type=0,
                tile=1,
                tile_u=None,
                tile_v=None,
                u=0.0,
                un_noise_phase=0.0,
                uv_noise_amount=1.0,
                uv_noise_animate=None,
                uv_noise_levels=1.0,
                uv_noise_on=None,
                uv_noise_size=1.0,
                uvwgen=scene['ss_sky_2dT'],
                v=0.0,
                w=1.0,
            )

        return scene

    def _get_plugin(self, cook_context, name):
        if self._vrscene is None:
            with cook_context.log_section('Create Python VRay Scene %r', self.eid):
                self._vrscene = self._create_vrscene(cook_context)
        try:
            plugin = self._vrscene[name].plugin(self.eid.replace('/', '__'), cook_context.get_vray())
        except KeyError:
            raise KeyError('Unknown plugin %r in %r' % (name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'ss_sky@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'ss_sky_file@ss_sky_2dT')
