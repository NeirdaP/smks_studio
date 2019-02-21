from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput

import os


@VRAKShadersFactory.register
class skinShader(Shader):

    asset_path = 'P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Shared/Shared-Shad-Maps/Shared-Shad-Maps/'

    spec_path = asset_path+'SKIN_SPEC.<UDIM>.jpg'
    rgb_path = asset_path+'SKIN_RGB.<UDIM>.jpg'
    sss_path = asset_path+'SKIN_SSS.<UDIM>.jpg'

    sss_mult = Color(1, 1, 1)
    max_sss_amount = Param(1)
    sss_offset = Param(Color(0, 0, 0))
    sss_color = Param(Color(0.594000, 0.047520, 0.065936))
    sss_subdivs = Param(20)
    bump_mult = Param(0.35)

    def check_map(self, path):
        asset_path = path.replace('Shared', self.eid.replace('/', '__').split('__')[3])
        if os.path.isfile(asset_path.replace('<UDIM>', '1001')) is True: 
            return asset_path
        else: 
            print 'No texture files for skin in %s, using default texture'%path
            return path

    def get_asset_name(self):
        asset_name = self.eid.replace('/', '__').split('__')[3]
        return asset_name

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'TexInvert', 'TexInvert_file7@place2dTexture18')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_1_gsRGB')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_2_gsRGB')
        VRSceneObject(scene, 'TexBitmap', 'file6@place2dTexture17')
        VRSceneObject(scene, 'TexBitmap', 'file7@place2dTexture18')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture17')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture18')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_2dT')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'skin_2dT1')
        VRSceneObject(scene, 'MayaGamma', 'skin_gamma')
        VRSceneObject(scene, 'MayaGamma', 'skin_gamma1')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@_2')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_1')
        VRSceneObject(scene, 'TexAColorOp', 'skin_layeredT@texlayer_2')
        VRSceneObject(scene, 'TexLayered', 'skin_layeredT@texlayered')
        VRSceneObject(scene, 'TexNoiseMaya', 'skin_noise')
        VRSceneObject(scene, 'TexNoiseMaya', 'skin_noise1')
        VRSceneObject(scene, 'BRDFLayered', 'skin_vrBl_Mtl@brdf')
        VRSceneObject(scene, 'TexAColor', 'skin_vrBl_Mtl@brdf_base_blend_color')
        VRSceneObject(scene, 'TexAColor', 'skin_vrBl_Mtl@brdf_blend_amount_0_color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'skin_vrBl_Mtl@mtl')
        VRSceneObject(scene, 'BRDFGGX', 'skin_vr_Mtl@blinn')
        VRSceneObject(scene, 'BRDFLayered', 'skin_vr_Mtl@brdflayered')
        VRSceneObject(scene, 'BRDFBump', 'skin_vr_Mtl@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'skin_vr_Mtl@diffuse')
        VRSceneObject(scene, 'TexFresnel', 'skin_vr_Mtl@fresnel')
        VRSceneObject(scene, 'BRDFBump', 'skin_vr_fSSS@bump')
        VRSceneObject(scene, 'BRDFSkinComplex', 'SkinMtl')

        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_2b_gsRGB')
        VRSceneObject(scene, 'TexBitmap', 'file2@place2dTexture1')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture1')
        VRSceneObject(scene, 'TexInvert', 'reverse1')
        VRSceneObject(scene, 'TexAColorOp', 'reverse1_color@color')

        VRSceneObject(scene, 'TexAColorOp', 'sss_to_color')


        #--- Configuration
        scene['TexInvert_file7@place2dTexture18'].set(
            color=None,
            invert_alpha=None,
            texture=scene['file7@place2dTexture18'],
        )
        scene['bitmapBuffer_1_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file=self.check_map(self.spec_path),
            filter_blur=1.0,
            filter_type=0,
            frame_number=0,
            frame_offset=0,
            frame_sequence=None,
            gamma=0.45454543828964233,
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
        scene['bitmapBuffer_2_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file=self.check_map(self.rgb_path),
            filter_blur=1.0,
            filter_type=0,
            frame_number=0,
            frame_offset=0,
            frame_sequence=None,
            gamma=0.45454543828964233,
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
        scene['file6@place2dTexture17'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_2_gsRGB'],
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            compatibility_with=1,
            h=1.0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            nouvw_color=vray.color.Color(0.63, 0.28, 0.20),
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
            uvwgen=scene['place2dTexture17'],
            v=0.0,
            w=1.0,
        )
        scene['file7@place2dTexture18'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_1_gsRGB'],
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
            uvwgen=scene['place2dTexture18'],
            v=0.0,
            w=1.0,
        )
        scene['place2dTexture17'].set(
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
        scene['place2dTexture18'].set(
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
        scene['skin_2dT'].set(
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
            repeat_u=200.0,
            repeat_u_tex=200.0,
            repeat_v=200.0,
            repeat_v_tex=200.0,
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
        scene['skin_2dT1'].set(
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
            repeat_u=20.0,
            repeat_u_tex=20.0,
            repeat_v=20.0,
            repeat_v_tex=20.0,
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
        scene['skin_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=vray.color.Color(0.776000, 0.603543, 0.544752),
        )
        scene['skin_gamma1'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.sss_color.to_vray(),
        )
        scene['skin_layeredT@_2'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(0.500000, 0.500000, 0.500000),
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
        scene['skin_layeredT@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_noise'],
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
            result_alpha=0.019999999552965164,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_noise1'],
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
            result_alpha=0.009999999776482582,
            result_b=None,
            sum=None,
        )
        scene['skin_layeredT@texlayer_2'].set(
            alpha=None,
            blue=None,
            color_a=scene['skin_layeredT@_2'],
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
        scene['skin_layeredT@texlayered'].set(
            alpha=None,
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 1, 1],
            color=None,
            color_mult=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_offset=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 0.000000),
            compatibility_with=0,
            invert=None,
            invert_alpha=None,
            nouvw_color=vray.acolor.AColor(vray.color.Color(0.500000, 0.500000, 0.500000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            textures=[scene['skin_layeredT@texlayer_2'], scene['skin_layeredT@texlayer_1'], scene['skin_layeredT@texlayer_0']],
        )
        scene['skin_noise'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude=1.0,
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
            density=1.0,
            depth_max=3.0,
            dimensions=2,
            falloff=2.0,
            frequency=8.0,
            frequency_ratio=2.9787232875823975,
            h=1.0,
            implode=0.0,
            implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
            inflection=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_type=0,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            num_waves=5.0,
            origin=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            randomness=1.0,
            ratio=1.0,
            scale=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            size_rand=0.0,
            spottyness=0.10000000149011612,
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
            uvwgen=scene['skin_2dT'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['skin_noise1'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude=0.7801418304443359,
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
            density=1.0,
            depth_max=3.0,
            dimensions=2,
            falloff=2.0,
            frequency=4.255319118499756,
            frequency_ratio=2.340425491333008,
            h=1.0,
            implode=0.0,
            implode_center=vray.color.Color(0.500000, 0.500000, 0.000000),
            inflection=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_type=1,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            num_waves=5.0,
            origin=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            randomness=1.0,
            ratio=0.9432623982429504,
            scale=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            size_rand=0.3120567500591278,
            spottyness=1.0,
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
            uvwgen=scene['skin_2dT1'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['skin_vrBl_Mtl@brdf'].set(
            additive_mode=1,
            brdfs=[scene['skin_vr_Mtl@bump'], scene['skin_vr_fSSS@bump']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=[scene['skin_vrBl_Mtl@brdf_blend_amount_0_color'], scene['skin_vrBl_Mtl@brdf_base_blend_color']],
        )
        scene['skin_vrBl_Mtl@brdf_base_blend_color'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['skin_vrBl_Mtl@brdf_blend_amount_0_color'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['skin_vrBl_Mtl@mtl'].set(
            allow_negative_colors=1,
            brdf=scene['skin_vrBl_Mtl@brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['skin_vr_Mtl@blinn'].set(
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
            gtr_gamma=2.0,
            gtr_oldGamma=0,
            hilightGlossiness=0.800000011920929,
            hilightGlossiness_tex=0.6000000238418579,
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
            reflectionGlossiness_tex=0.6000000238418579,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=150,
            trace_depth=5,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['skin_vr_Mtl@fresnel'],
            transparency_tex_mult=1.0,
        )
        scene['skin_vr_Mtl@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['skin_vr_Mtl@blinn'], scene['skin_vr_Mtl@diffuse']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['skin_vr_Mtl@bump'].set(
            additional_bump=None,
            base_brdf=scene['skin_vr_Mtl@brdflayered'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['skin_layeredT@texlayered'],
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=1.0,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=None,
        )
        scene['skin_vr_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['skin_vr_Mtl@fresnel'].set(
            black_color=scene['TexInvert_file7@place2dTexture18'],
            fresnel_ior=1.3329999446868896,
            fresnel_ior_tex=None,
            refract_ior=1.3329999446868896,
            refract_ior_tex=None,
            white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )
        scene['skin_vr_fSSS@bump'].set(
            additional_bump=None,
            base_brdf=scene['SkinMtl'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['skin_layeredT@texlayered'],
            bump_tex_float=None,
            bump_tex_mult=self.bump_mult,
            bump_tex_mult_tex=1.0,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=None,
        )
        scene['SkinMtl'].set(
            channels=None,
            deep_amount=0.4000000059604645,
            deep_color=scene['skin_gamma1']['color'],
            deep_radius=2.0,
            diffuse_amount=scene['sss_to_color']['red'],
            diffuse_color=scene['file6@place2dTexture17'],
            geom_auto_density=0,
            geom_background_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            geom_max_distance=0.10000000149011612,
            geom_preview_samples=0,
            geom_samples_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            geom_samples_per_unit_area=16.0,
            geom_surface_offset=0.0010000000474974513,
            max_reflection_amount=1.0,
            max_sss_amount=1.0,
            medium_amount=1.0,
            medium_color=scene['file6@place2dTexture17'],
            medium_radius=0.5,
            multiple_scattering=2,
            opacity=vray.color.Color(1.000000, 1.000000, 1.000000),
            option_reflections_cutoff=0.0010000000474974513,
            option_reflections_maxDepth=5,
            option_reflections_trace=0,
            prepass_id=0,
            prepass_interpolation_accuracy=1.0,
            prepass_rate=-1,
            primary_reflection_amount=0.0,
            primary_reflection_fresnel=1,
            primary_reflection_fresnel_ior=1.3300000429153442,
            primary_reflection_glossiness=0.6000000238418579,
            primary_reflection_subdivs=8,
            primary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            raytraced_scatter_textures=1,
            raytraced_subdivs=self.sss_subdivs,
            scale=1.0,
            scatter_gi=0,
            secondary_reflection_amount=0.0,
            secondary_reflection_fresnel=1,
            secondary_reflection_fresnel_ior=1.3300000429153442,
            secondary_reflection_glossiness=0.800000011920929,
            secondary_reflection_subdivs=8,
            secondary_reflecton_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            shallow_amount=1.0,
            shallow_color=scene['file6@place2dTexture17'],
            shallow_radius=0.10000000149011612,
        )
        scene['bitmapBuffer_2b_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file=self.check_map(self.sss_path),
            filter_blur=1.0,
            filter_type=0,
            frame_number=0,
            frame_offset=0,
            frame_sequence=None,
            gamma=0.45454543828964233,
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
        scene['file2@place2dTexture1'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_2b_gsRGB'],
            color=None,
            color_mult=self.sss_mult.to_vray(),
            color_offset=self.sss_offset.to_vray(),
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
            uvwgen=scene['place2dTexture1'],
            v=0.0,
            w=1.0,
        )
        scene['place2dTexture1'].set(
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

        scene['sss_to_color'].set(
            alpha=None,
            blue=None,
            color_a=scene['file2@place2dTexture1'],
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
        return self._get_plugin(cook_context, 'skin_vrBl_Mtl@mtl')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'SkinMtl')