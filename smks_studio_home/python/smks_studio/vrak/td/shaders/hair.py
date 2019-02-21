
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class HairShader(Shader):

    hair_color_light = Param(Color(0.417000, 0.248338, 0.084234))
    hair_color_mid = Param(Color(0.417000, 0.196404, 0.084234))
    hair_color_dark = Param(Color(0.255207, 0.120211, 0.051545))
    transmission_color = Param(Color(0.29, 0.18, 0.14))
    transparency = Param(1)
    opacity = 1
    specular_amount = Param(0.7)
    specular_color = Param(Color(0.125000, 0.071899, 0.055500))
    specular_glossiness = Param(0.89)

    def get_report(self, app):
        ret = super(HairShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>HairShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Hair material.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No maps use.</span></p>
        '''
        return ret

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        #--- Converting Material to python script
    
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'TexHairSampler', 'VRayHairSampler2')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_color_along_r_')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_color_rand_r1_')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_transparency_r2_')
        VRSceneObject(scene, 'TexRamp', 'hair_color_along_r')
        VRSceneObject(scene, 'TexAColor', 'hair_color_along_r_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_color_along_r_color_1')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_dark_gamma2')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_light_gamma1')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_mid_gamma')
        VRSceneObject(scene, 'TexRamp', 'hair_color_rand_r1')
        VRSceneObject(scene, 'TexAColor', 'hair_color_rand_r1_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_color_rand_r1_color_1')
        VRSceneObject(scene, 'MayaGamma', 'hair_gamma3')
        VRSceneObject(scene, 'TexRamp', 'hair_transparency_r2')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_1')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_2')
        VRSceneObject(scene, 'BRDFHair3', 'hair_vr_MtlHair')
        VRSceneObject(scene, 'MtlSingleBRDF', 'hair_vr_MtlHair@mtlsingle')

        VRSceneObject(scene, 'TexFloatOp', 'hair_color_along_r_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_along_r_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_rand_r1_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_rand_r1_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos2')
        VRSceneObject(scene, 'TexFloatOp', 'opacity')
        VRSceneObject(scene, 'MayaGamma', 'hairspec_gamma')

        scene['hair_color_along_r_pos0'].set(
            float_a=0
        )
        scene['hair_color_along_r_pos1'].set(
            float_a=1
        )

        scene['hair_color_rand_r1_pos0'].set(
            float_a=1
        )
        scene['hair_color_rand_r1_pos1'].set(
            float_a=0
        )

        scene['hair_transparency_r2_pos0'].set(
            float_a=0.67
        )
        scene['hair_transparency_r2_pos1'].set(
            float_a=1
        )
        scene['hair_transparency_r2_pos2'].set(
            float_a=0.14499999582767487
        )

        scene['opacity'].set(
            float_a=self.opacity
        )
        scene['hairspec_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.specular_color.to_vray(),
        )


        #--- Configuration
        scene['VRayHairSampler2'].set(
            distance_along_strand=None,
            hair_color=None,
            hair_incandescence=None,
            hair_transparency=None,
            random_by_strand=None,
        )
        scene['explicitUVWGen@hair_color_along_r_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['distance_along_strand'],
            w=None,
        )
        scene['explicitUVWGen@hair_color_rand_r1_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['random_by_strand'],
            w=None,
        )
        scene['explicitUVWGen@hair_transparency_r2_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['distance_along_strand'],
            w=None,
        )
        scene['hair_color_along_r'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_color_along_r_color_0'], scene['hair_color_along_r_color_1']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=1,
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
            positions=[scene['hair_color_along_r_pos1'], scene['hair_color_along_r_pos0']],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=None,
            tile_v=None,
            type=0,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['explicitUVWGen@hair_color_along_r_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_color_along_r_color_0'].set(
            texture=scene['hair_color_rand_r1'],
            uvwgen=None,
        )
        scene['hair_color_along_r_color_1'].set(
            texture=scene['hair_color_dark_gamma2']['color'],
            uvwgen=None,
        )
        scene['hair_color_dark_gamma2'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.hair_color_dark.to_vray(),
        )
        scene['hair_color_light_gamma1'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.hair_color_light.to_vray(),
        )
        scene['hair_color_mid_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.hair_color_mid.to_vray(),
        )
        scene['hair_color_rand_r1'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_color_rand_r1_color_0'], scene['hair_color_rand_r1_color_1']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=1,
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
            positions=[scene['hair_color_rand_r1_pos1'], scene['hair_color_rand_r1_pos0']],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=None,
            tile_v=None,
            type=0,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['explicitUVWGen@hair_color_rand_r1_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_color_rand_r1_color_0'].set(
            texture=scene['hair_color_mid_gamma']['color'],
            uvwgen=None,
        )
        scene['hair_color_rand_r1_color_1'].set(
            texture=scene['hair_color_light_gamma1']['color'],
            uvwgen=None,
        )
        scene['hair_gamma3'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.transmission_color.to_vray(),
        )
        scene['hair_transparency_r2'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_transparency_r2_color_0'], scene['hair_transparency_r2_color_1'], scene['hair_transparency_r2_color_2']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=1,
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
            positions=[scene['hair_transparency_r2_pos2'], scene['hair_transparency_r2_pos1'], scene['hair_transparency_r2_pos0']],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=None,
            tile_v=None,
            type=0,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['explicitUVWGen@hair_transparency_r2_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_transparency_r2_color_0'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['hair_transparency_r2_color_1'].set(
            texture=vray.color.Color(1.00000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['hair_transparency_r2_color_2'].set(
            texture=vray.color.Color(0.359889, 0.359889, 0.359889),
            uvwgen=None,
        )
        scene['hair_vr_MtlHair'].set(
            diffuse_amount=1.0,
            diffuse_color=scene['hair_color_along_r'],
            light_multiplier=1.0,
            opaque_for_gi=1,
            opaque_for_shadows=1,
            overall_color=vray.color.Color(0.900000, 0.900000, 0.900000),
            primary_glossiness=0.8999999761581421,
            primary_specular=scene['hairspec_gamma'],
            primary_specular_amount=self.specular_amount,
            secondary_glossiness=self.specular_glossiness,
            secondary_lock_to_transmission=1,
            secondary_specular=vray.color.Color(0.008100, 0.002500, 0.000100),
            secondary_specular_amount=1.0,
            simplify_for_gi=1,
            transmission=scene['hair_gamma3']['color'],
            transmission_amount=1.0,
            transmission_glossiness_length=0.9800000190734863,
            transmission_glossiness_width=0.8700000047683716,
            transparency=scene['hair_transparency_r2'],
            #transparency=scene['opacity'],
            use_cached_gi=1,
        )
        scene['hair_vr_MtlHair@mtlsingle'].set(
            allow_negative_colors=1,
            brdf=scene['hair_vr_MtlHair'],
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
        return self._get_plugin(cook_context, 'hair_vr_MtlHair@mtlsingle')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'hair_vr_MtlHair')