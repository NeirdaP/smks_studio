from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class TongueShader(Shader):
    specular_subdivs = Param(150)
    sss_subdivs = Param(150)

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'MtlSingleBRDF', 'Tongue_vr_fSSS@mtl')
        VRSceneObject(scene, 'BRDFSSS2Complex', 'Tongue_vr_fSSS@sss')
        VRSceneObject(scene, 'TexBitmap', 'file4@place2dTexture15')
        VRSceneObject(scene, 'TexBitmap', 'file5@place2dTexture16')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture15')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'place2dTexture16')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_0_gsRGB')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_1_gsRGB')

        #--- Configuration
        scene['Tongue_vr_fSSS@mtl'].set(
            allow_negative_colors=1,
            brdf=scene['Tongue_vr_fSSS@sss'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['Tongue_vr_fSSS@sss'].set(
            auto_density=0,
            back_scatter=1,
            background_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            channels=None,
            color_mode=0,
            cutoff_threshold=0.009999999776482582,
            diffuse_amount=0.0,
            diffuse_color=vray.color.Color(0.630000, 0.440000, 0.340000),
            front_scatter=1,
            geometry_based_sampling=2,
            interpolation_accuracy=1.0,
            ior=1.2999999523162842,
            linear_workflow=1,
            max_distance=0.10000000149011612,
            opacity=1.0,
            overall_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            phase_function=0.800000011920929,
            prepass_blur=1.2000000476837158,
            prepass_fileName='',
            prepass_id=0,
            prepass_mode=2,
            prepass_rate=-1,
            preview_samples=0,
            reflection_depth=3,
            refraction_depth=3,
            samples_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            samples_per_unit_area=16.0,
            scale=1.0,
            scatter_gi=0,
            scatter_radius=vray.color.Color(0.482140, 0.169360, 0.109000),
            scatter_radius_mult=1.0,
            single_scatter=1,
            specular_amount=1.0,
            specular_color=scene['file5@place2dTexture16'],
            specular_glossiness=0.800000011920929,
            specular_subdivs=self.specular_subdivs,
            sub_surface_color=scene['file4@place2dTexture15'],
            subdivs=self.sss_subdivs,
            surface_offset=0.0010000000474974513,
            trace_reflections=1,
        )
        scene['file4@place2dTexture15'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_0_gsRGB'],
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
            uvwgen=scene['place2dTexture15'],
            v=0.0,
            w=1.0,
        )
        scene['file5@place2dTexture16'].set(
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
            uvwgen=scene['place2dTexture16'],
            v=0.0,
            w=1.0,
        )
        scene['place2dTexture15'].set(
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
        scene['place2dTexture16'].set(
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
        scene['bitmapBuffer_0_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file='P:/KABARET_PROJECTS/QUICK/SYSTEM/RVS/REPO/banks/Quick/CHARS/Shared/shad_render/maps/TONGUE_RGB.tx',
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
        scene['bitmapBuffer_1_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file='P:/KABARET_PROJECTS/QUICK/SYSTEM/RVS/REPO/banks/Quick/CHARS/Shared/shad_render/maps/TONGUE_SPEC.tx',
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
        return self._get_plugin(cook_context, 'Tongue_vr_fSSS@mtl')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'Tongue_vr_fSSS@sss')