from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class tmpShader(Shader):

    def get_asset_name(self):
        asset_name = self.eid.replace('/', '__').split('__')[3]
        return asset_name

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):

        asset_name = self.get_asset_name()
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT1')
        VRSceneObject(scene, 'TexBitmap', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_file@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT')
        VRSceneObject(scene, 'TexAColorOp', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_1')
        VRSceneObject(scene, 'TexLayered', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayered')
        VRSceneObject(scene, 'TexNoiseMaya', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_noise')
        VRSceneObject(scene, 'TexRamp', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r')
        VRSceneObject(scene, 'TexAColor', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_0')
        VRSceneObject(scene, 'TexAColor', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_1')
        VRSceneObject(scene, 'TexSampler', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_si')
        VRSceneObject(scene, 'BRDFBlinn', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@blinn')
        VRSceneObject(scene, 'BRDFLayered', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@brdflayered')
        VRSceneObject(scene, 'BRDFBump', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@diffuse')
        VRSceneObject(scene, 'TexFresnel', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel')
        VRSceneObject(scene, 'TexAColorOp', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel_black_color@tex_with_amount')
        VRSceneObject(scene, 'MtlSingleBRDF', 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@material')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_2_gsRGB')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_')

        #--- Configuration
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT'].set(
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
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT1'].set(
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
            repeat_u=3.0,
            repeat_u_tex=1.0,
            repeat_v=3.0,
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
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_file@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_2_gsRGB'],
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r'],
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
            tile_u=0,
            tile_v=0,
            u=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=0,
            uv_noise_levels=1.0,
            uv_noise_on=0,
            uv_noise_size=1.0,
            uvwgen=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT'],
            v=0.0,
            w=1.0,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r'],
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
            result_alpha=0.40000000596046448,
            result_b=None,
            sum=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_file@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT'],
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
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayered'].set(
            alpha=None,
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 4],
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
            textures=[scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_1'], scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayer_0']],
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_noise'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            amplitude=0.17499999701976776,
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
            depth_max=7.0,
            dimensions=2,
            falloff=2.0,
            frequency=25.0,
            frequency_ratio=10.0,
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
            tile_u=0,
            tile_v=0,
            time=0.0,
            u=0.0,
            un_noise_phase=0.0,
            use_3d_mapping=0,
            uv_noise_amount=1.0,
            uv_noise_animate=0,
            uv_noise_levels=1.0,
            uv_noise_on=0,
            uv_noise_size=1.0,
            uvwgen=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_2dT1'],
            v=0.0,
            w=1.0,
            wrap=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_0'], scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_1']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=4,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_amount=0.0,
            noise_frequency=0.5,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[0.0, 1.0],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=0,
            tile_v=0,
            type=0,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=0,
            uv_noise_levels=1.0,
            uv_noise_on=0,
            uv_noise_size=1.0,
            uvwgen=scene['explicitUVWGen@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_0'].set(
            texture=vray.color.Color(0.300000, 0.285810, 0.158100),
            uvwgen=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_color_1'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_si'].set(
            camToWorld=None,
            cameraFarClipPlane=None,
            cameraNearClipPlane=None,
            facing_ratio=None,
            flipped_normal=None,
            frame_time=None,
            gnormal=None,
            material_id=None,
            normal=None,
            normalCamera=None,
            normalObject=None,
            normalReference=None,
            object_id=None,
            parent_object_id=None,
            path_length=None,
            pixelCenter=None,
            point=None,
            pointCamera=None,
            pointObject=None,
            pointReference=None,
            rayDirection=None,
            ray_depth=None,
            ray_time=None,
            tangentUCamera=None,
            tangentVCamera=None,
            uvCoord=None,
            view_dir=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@blinn'].set(
            affect_alpha=0,
            anisotropy=-0.20000000298023224,
            anisotropy_rotation=45.0,
            anisotropy_uvwgen=None,
            back_side=0,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.0099999997764825821,
            fix_dark_edges=0,
            glossyAsGI=1,
            hilightGlossiness=0.80000001192092896,
            hilightGlossiness_tex=0.60000002384185791,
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
            reflectionGlossiness_tex=0.60000002384185791,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=32,
            trace_depth=3,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel'],
            transparency_tex_mult=1.0,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@blinn'], scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@diffuse']],
            channels=[],
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@bump'].set(
            base_brdf=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@brdflayered'],
            bump_delta_scale=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_noise'],
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=0.13500000536441803,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_uvwgen=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_layeredT@texlayered'],
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel'].set(
            black_color=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel_black_color@tex_with_amount']['difference'],
            fresnel_ior=2.0,
            fresnel_ior_tex=None,
            refract_ior=1.6000000238418579,
            refract_ior_tex=None,
            white_color=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@fresnel_black_color@tex_with_amount'].set(
            alpha=None,
            blue=None,
            color_a=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_b=vray.color.Color(0.865667, 1.000000, 0.740000),
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=0.42500001192092896,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@material'].set(
            allow_negative_colors=1,
            brdf=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@bump'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['bitmapBuffer_2_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file='P:/PROJECTS/BDS/_WORK_/Bank/Paint/Shad/ACTORS/Shared/Theo/Theo-Shad-Maps/Theo-Shad-Maps/CLOTHES_TOP-RGB-4K.jpg',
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
        scene['explicitUVWGen@BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_r_'].set(
            u=None,
            uvw=None,
            v=scene['BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_si']['facing_ratio'],
            w=None,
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
        return self._get_plugin(cook_context, 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'BDS028_S001_P020_Anim_Cooked__Theo_For_Cooked_id0__JOGGING_TOP_vr_Mtl@diffuse')