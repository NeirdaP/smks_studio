
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput


@VRAKShadersFactory.register
class VelvetShader(Shader):

    diffuse_color = Param(Color(0.500000, 0.500000, 0.500000))
    velvet_intensity = Param(0.5)

    def pre_cook(self, exec_context):
        self._vrscene = None
    
    def _create_vrscene(self, vray):
        
        #--- Converting Material to python script
            
        scene = VRScene()

        #--- Declaration
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@velvet_r_')
        VRSceneObject(scene, 'MayaGamma', 'velvet_gamma')
        VRSceneObject(scene, 'TexAColorOp', 'velvet_layeredT@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'velvet_layeredT@texlayer_1')
        VRSceneObject(scene, 'TexLayered', 'velvet_layeredT@texlayered')
        VRSceneObject(scene, 'TexRamp', 'velvet_r')
        VRSceneObject(scene, 'TexAColor', 'velvet_r_color_0')
        VRSceneObject(scene, 'TexAColor', 'velvet_r_color_1')
        VRSceneObject(scene, 'TexSampler', 'velvet_si')
        VRSceneObject(scene, 'BRDFDiffuse', 'velvet_vr_Mtl@diffuse')
        VRSceneObject(scene, 'MtlSingleBRDF', 'velvet_vr_Mtl@material')

        VRSceneObject(scene, 'TexFloatOp', 'velvet_r_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'velvet_r_pos1')

        scene['velvet_r_pos0'].set(
            float_a=0.0
        )
        scene['velvet_r_pos1'].set(
            float_a=1
        )

        #--- Configuration
        scene['explicitUVWGen@velvet_r_'].set(
            u=None,
            uvw=None,
            v=scene['velvet_si']['facing_ratio'],
            w=None,
        )
        scene['velvet_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=self.diffuse_color.to_vray(),
        )
        scene['velvet_layeredT@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=scene['velvet_r'],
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
            result_alpha=self.velvet_intensity,
            result_b=None,
            sum=None,
        )
        scene['velvet_layeredT@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=scene['velvet_gamma'],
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
        scene['velvet_layeredT@texlayered'].set(
            alpha=None,
            alpha_from_intensity=0,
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
            textures=[scene['velvet_layeredT@texlayer_1'], scene['velvet_layeredT@texlayer_0']],
        )
        scene['velvet_r'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['velvet_r_color_0'], scene['velvet_r_color_1']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=3,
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
            positions=[scene['velvet_r_pos1'], scene['velvet_r_pos0']],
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
            uvwgen=scene['explicitUVWGen@velvet_r_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['velvet_r_color_0'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['velvet_r_color_1'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['velvet_si'].set(
            bumpNormal=None,
            bumpNormalCamera=None,
            bumpNormalObject=None,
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
            random_by_renderID=None,
            rayDirection=None,
            ray_depth=None,
            ray_time=None,
            speed=None,
            tangentUCamera=None,
            tangentVCamera=None,
            uvCoord=None,
            # uv_index=-1,
            uv_set_name='',
            velocity=None,
            view_dir=None,
        )
        scene['velvet_vr_Mtl@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=scene['velvet_layeredT@texlayered'],
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['velvet_vr_Mtl@material'].set(
            allow_negative_colors=1,
            brdf=scene['velvet_vr_Mtl@diffuse'],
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
        return self._get_plugin(cook_context, 'velvet_vr_Mtl@material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'velvet_vr_Mtl@diffuse')