
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class IrisShader(Shader):

    color = Param('blue')
    iris_color = 'P:/KABARET_PROJECTS/QUICK/WORK/banks/Quick/CHARS/Shared/shad_render/maps/iris_blue-RGB-4K.jpg'

    family_color = {
    'Lila': 'brown',
    'Lucas': 'brown',
    'Hugo': 'blue',
    'Manon': 'blue',
    'Cathy': 'blue',
    'Marco': 'brown'
    }

    def get_report(self, app):
        ret = super(IrisShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>IrisShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Iris Material from QUICK.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Based on VRAK hierachy, if Asset name is found in main family Quick's names, iris color is automatically set.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Using maps from 'P:/PROJECTS/QUICK/_WORK_/Bank/Paint/Shad/ACTORS/Family2/Shared/Shared-Shad-Maps/Shared-Shad-Maps'.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">If asset name is not one of family Quick, then 'color' parameter is used.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">The 'color' parameter is used in the following filename : 'iris_blue-<color>-4K.jpg' </span></p>
        '''
        return ret

    def get_iris_color(self, path):
        asset = self.eid.replace('/', '__').split('__')[3]
        if asset in self.family_color.keys():
            print 'Using value "%s" from main character list'%self.family_color[asset]
            asset_iris_color = path.replace('blue', self.family_color[asset])
            return asset_iris_color
        else:
            print 'Using value "%s" from parameter'%self.color
            param_path = path.replace('blue', self.color)
            return param_path

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
            
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'iris_R_2dT2')
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'iris_R_2dT3')
        VRSceneObject(scene, 'TexBitmap', 'iris_R_file2@iris_R_2dT2')
        VRSceneObject(scene, 'TexBitmap', 'iris_R_file3@iris_R_2dT3')
        VRSceneObject(scene, 'BRDFBump', 'iris_R_vr_Mtl1@bump')
        VRSceneObject(scene, 'BRDFDiffuse', 'iris_R_vr_Mtl1@diffuse')
        VRSceneObject(scene, 'MtlSingleBRDF', 'iris_R_vr_Mtl1@material')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_8_gsRGB')
        VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_9_gsRGB')

        #--- Configuration
        scene['iris_R_2dT2'].set(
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
        scene['iris_R_2dT3'].set(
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
        scene['iris_R_file2@iris_R_2dT2'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_8_gsRGB'],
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
            uvwgen=scene['iris_R_2dT2'],
            v=0.0,
            w=1.0,
        )
        scene['iris_R_file3@iris_R_2dT3'].set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=scene['bitmapBuffer_9_gsRGB'],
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
            uvwgen=scene['iris_R_2dT3'],
            v=0.0,
            w=1.0,
        )
        scene['iris_R_vr_Mtl1@bump'].set(
            additional_bump=None,
            base_brdf=scene['iris_R_vr_Mtl1@diffuse'],
            bump_delta_scale=1.0,
            bump_map_mult=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=scene['iris_R_file3@iris_R_2dT3'],
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=0.009999999776482582,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_map_mult=1.0,
            normal_uvwgen=None,
        )
        scene['iris_R_vr_Mtl1@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=scene['iris_R_file2@iris_R_2dT2'],
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['iris_R_vr_Mtl1@material'].set(
            allow_negative_colors=1,
            brdf=scene['iris_R_vr_Mtl1@bump'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['bitmapBuffer_8_gsRGB'].set(
            allow_negative_colors=1,
            color_space=2,
            file=self.get_iris_color(self.iris_color),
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
        scene['bitmapBuffer_9_gsRGB'].set(
            allow_negative_colors=1,
            color_space=2,
            file='P:/KABARET_PROJECTS/QUICK/WORK/banks/Quick/CHARS/Shared/shad_render/maps/iris-BUMP-4K.jpg',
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
        return self._get_plugin(cook_context, 'iris_R_vr_Mtl1@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'iris_R_vr_Mtl1@diffuse')