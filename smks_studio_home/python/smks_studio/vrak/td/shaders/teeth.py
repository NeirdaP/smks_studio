from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class TeethShader(Shader):

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'Teeth_2dT')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'Teeth_2dT1')
        VRSceneObject(scene, 'BRDFBlinn', 'Teeth_Mtl@blinn')
        VRSceneObject(scene, 'BRDFLayered', 'Teeth_Mtl@brdflayered')
        VRSceneObject(scene, 'BRDFBump', 'Teeth_Mtl@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'Teeth_Mtl@diffuse')
        VRSceneObject(scene, 'TexFresnel', 'Teeth_Mtl@fresnel')
        VRSceneObject(scene, 'TexAColorOp', 'Teeth_Mtl@fresnel_black_color@tex_with_amount')
        VRSceneObject(scene, 'MtlSingleBRDF', 'Teeth_Mtl@material')
        VRSceneObject(scene, 'TexBitmap', 'Teeth_file1@Teeth_2dT1')
        VRSceneObject(scene, 'TexBitmap', 'Teeth_file@Teeth_2dT')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_2_g1_0')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_3_g1_0')

        #--- Configuration
        scene['Teeth_2dT'].set(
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
        scene['Teeth_2dT1'].set(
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
        scene['Teeth_Mtl@blinn'].set(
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
            hilightGlossiness_tex=0.800000011920929,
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
            reflectionGlossiness_tex=0.800000011920929,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=32,
            trace_depth=3,
            trace_reflections=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['Teeth_Mtl@fresnel'],
            transparency_tex_mult=1.0,
        )
        scene['Teeth_Mtl@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['Teeth_Mtl@blinn'], scene['Teeth_Mtl@diffuse']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['Teeth_Mtl@bump'].set(
            additional_bump=None,
            base_brdf=scene['Teeth_Mtl@brdflayered'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['Teeth_file1@Teeth_2dT1'],
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=0.0010000000474974513,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=None,
        )
        scene['Teeth_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=scene['Teeth_file@Teeth_2dT'],
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['Teeth_Mtl@fresnel'].set(
            black_color=scene['Teeth_Mtl@fresnel_black_color@tex_with_amount']['difference'],
            fresnel_ior=1.399999976158142,
            fresnel_ior_tex=None,
            refract_ior=1.600000023841858,
            refract_ior_tex=None,
            white_color=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )
        scene['Teeth_Mtl@fresnel_black_color@tex_with_amount'].set(
            alpha=None,
            blue=None,
            color_a=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_b=vray.color.Color(1.000000, 1.000000, 1.000000),
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=0.800000011920929,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        scene['Teeth_Mtl@material'].set(
            allow_negative_colors=1,
            brdf=scene['Teeth_Mtl@bump'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['Teeth_file1@Teeth_2dT1'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_3_g1_0'],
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
            uvwgen=scene['Teeth_2dT1'],
            v=0.0,
            w=1.0,
        )
        scene['Teeth_file@Teeth_2dT'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_2_g1_0'],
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
            uvwgen=scene['Teeth_2dT'],
            v=0.0,
            w=1.0,
        )
        scene['bitmapBuffer_2_g1_0'].set(
            allow_negative_colors=1,
            color_space=1,
            file='P:/KABARET_PROJECTS/QUICK/SYSTEM/RVS/REPO/banks/Quick/CHARS/Shared/shad_render/maps/TEETH_RGB.jpg',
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
        scene['bitmapBuffer_3_g1_0'].set(
            allow_negative_colors=1,
            color_space=0,
            file='P:/KABARET_PROJECTS/QUICK/SYSTEM/RVS/REPO/banks/Quick/CHARS/Shared/shad_render/maps/TEETH_BUMP.jpg',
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
        return self._get_plugin(cook_context, 'Teeth_Mtl@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'Teeth_Mtl@diffuse')