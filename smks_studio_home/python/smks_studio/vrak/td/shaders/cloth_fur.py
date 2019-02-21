
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class ClothFurShader(Shader):

    texture_path = Param('P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Hugo/Hugo-Shad-Maps/Hugo-Shad-Maps/GREY.jpg')
    offset_color = Param(Color( 0, 0, 0))
    transparency = Param(Color(0.540810, 0.540810, 0.540810))

    def get_report(self, app):
        ret = super(ClothFurShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>ClothFurShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Simple hair material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No repeat UV. Gamma corrected color map.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Locked glossinesses.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_5_gsRGB')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'cloth_2dT')
        VRSceneObject(scene, 'MayaGamma', 'cloth_diffuse_gamma')
        VRSceneObject(scene, 'TexBitmap', 'cloth_file@cloth_2dT')
        VRSceneObject(scene, 'MayaGamma', 'cloth_spec_gamma')
        VRSceneObject(scene, 'BRDFHair3', 'cloth_vr_MtlHair')
        VRSceneObject(scene, 'MtlSingleBRDF', 'cloth_vr_MtlHair@mtlsingle')
        VRSceneObject(scene, 'MtlRenderStats', 'cloth_vr_MtlStats@renderStats')

        #--- Configuration
        scene['bitmapBuffer_5_gsRGB'].set(
            allow_negative_colors=1,
            color_space=1,
            file=self.texture_path,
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
        scene['cloth_2dT'].set(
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
        scene['cloth_diffuse_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.offset_color.to_vray(),
        )
        scene['cloth_file@cloth_2dT'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_5_gsRGB'],
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=scene['cloth_diffuse_gamma']['color'],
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
            uvwgen=scene['cloth_2dT'],
            v=0.0,
            w=1.0,
        )
        scene['cloth_spec_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=vray.color.Color(0.310000, 0.310000, 0.310000),
        )
        scene['cloth_vr_MtlHair'].set(
            diffuse_amount=1.0,
            diffuse_color=scene['cloth_file@cloth_2dT'],
            light_multiplier=1.0,
            opaque_for_gi=0,
            opaque_for_shadows=0,
            overall_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            primary_glossiness=0.8999999761581421,
            primary_specular=scene['cloth_spec_gamma']['color'],
            primary_specular_amount=0.25,
            secondary_glossiness=0.800000011920929,
            secondary_lock_to_transmission=1,
            secondary_specular=vray.color.Color(0.008100, 0.002500, 0.000100),
            secondary_specular_amount=1.0,
            simplify_for_gi=1,
            transmission=scene['cloth_spec_gamma']['color'],
            transmission_amount=1.0,
            transmission_glossiness_length=0.949999988079071,
            transmission_glossiness_width=0.8500000238418579,
            transparency=self.transparency.to_vray(),
            use_cached_gi=1,
        )
        scene['cloth_vr_MtlHair@mtlsingle'].set(
            allow_negative_colors=1,
            brdf=scene['cloth_vr_MtlHair'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['cloth_vr_MtlStats@renderStats'].set(
            base_mtl=scene['cloth_vr_MtlHair@mtlsingle'],
            camera_visibility=1,
            gi_visibility=0,
            reflections_visibility=0,
            refractions_visibility=0,
            shadows_receive=0,
            shadows_visibility=0,
            visibility=1.0,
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
        return self._get_plugin(cook_context, 'cloth_vr_MtlStats@renderStats')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'cloth_vr_MtlHair')