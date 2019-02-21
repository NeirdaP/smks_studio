
from vrak.entities.vrak_entities.shaders._vray_shading_network import VrayShadingNetwork

from vrak.entities.value_types import Color, AColor
from vrak.entities._base_entities import Shader, Param
from vrak.entities.vrak_entities.factory import VRAKShadersFactory

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput
from vrak.entities.vrak_entities.shadnet._sn_entity import SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.color import SN_Color

def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent


@VRAKShadersFactory.register
class EyeballMapShader(Shader):

    pos0 = Param(0.960106372833252)
    pos1 = Param(1)
    subdivs = Param(150)
    type = Param(1)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @Shader.exec_name
    def create_diffuse(self, exec_context):
        self.create_sub_ent(exec_context, 'diffuse', 'SN_Color')

    def get_report(self, app):
        ret = super(EyeballShader, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p><span style="text-decoration: underline;"><span style="font-size: medium;"><strong>EyeballShader</strong></span></span></p>
<p>&nbsp;</p>
<p style="padding-left: 30px;"><span style="font-size: medium;">Eyeball material from QUICK.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">FastSSS.</span></p>
<p style="padding-left: 30px;"><span style="font-size: medium;">No maps. Prepass mode.</span></p>
        '''
        return ret

    def pre_cook(self, exec_context):
        self._vrscene = None
        self._material = None
        self._texture = None
    
    def _create_vrscene(self, scene):

        #--- Converting Material to python script

        vray = scene.vray

        # scene = VRScene()

        diffuse_ent = self.get_sub_entity(scene.cook_context, 'diffuse')
        diffuse = None
        if diffuse_ent is None:
            diffuse = SN_Color.create_plugin(scene, self.eid+'/Default_diffuse', scene.vray.color.Color(0.9, 0.9, 0.9))
        else:
            diffuse = diffuse_ent.get_plugin(scene)  

        #--- Declaration
        VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'eyeball_R_2dT1')
        VRSceneObject(scene, 'TexRamp', 'eyeball_R_r2')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_r2_color_0')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_r2_color_1')
        VRSceneObject(scene, 'TexRamp', 'eyeball_R_r3')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_r3_color_0')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_r3_color_1')
        VRSceneObject(scene, 'BRDFLayered', 'eyeball_R_vrBl_Mtl1@brdf')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_vrBl_Mtl1@brdf_base_blend_color')
        VRSceneObject(scene, 'TexAColor', 'eyeball_R_vrBl_Mtl1@brdf_blend_amount_0_color')
        VRSceneObject(scene, 'MtlSingleBRDF', 'eyeball_R_vrBl_Mtl1@mtl')
        VRSceneObject(scene, 'BRDFLayered', 'eyeball_R_vr_Mtl1@brdflayered')
        VRSceneObject(scene, 'BRDFDiffuse', 'eyeball_R_vr_Mtl1@diffuse')
        VRSceneObject(scene, 'VolumeFog', 'eyeball_R_vr_Mtl1@fog')
        VRSceneObject(scene, 'BRDFGlass', 'eyeball_R_vr_Mtl1@glass')
        VRSceneObject(scene, 'BRDFSSS2Complex', 'eyeball_R_vr_fSSS1@sss')

        VRSceneObject(scene, 'TexFloatOp', 'r2_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'r2_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'r3_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'r3_pos1')

        scene['r2_pos0'].set(
            float_a=self.pos0
        )
        scene['r2_pos1'].set(
            float_a=self.pos1
        )

        scene['r3_pos0'].set(
            float_a=self.pos0
        )
        scene['r3_pos1'].set(
            float_a=self.pos1
        )

        #--- Configuration
        scene['eyeball_R_2dT1'].set(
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
        scene['eyeball_R_r2'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['eyeball_R_r2_color_0'], scene['eyeball_R_r2_color_1']],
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
            positions=[scene['r2_pos1'], scene['r2_pos0']],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=None,
            tile_v=None,
            type=self.type,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['eyeball_R_2dT1'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['eyeball_R_r2_color_0'].set(
            texture=vray.color.Color(0.62, 0.62, 0.62),
            uvwgen=None,
        )
        scene['eyeball_R_r2_color_1'].set(
            texture=diffuse,
            uvwgen=None,
        )
        scene['eyeball_R_r3'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['eyeball_R_r3_color_0'], scene['eyeball_R_r3_color_1']],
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
            positions=[scene['r3_pos1'], scene['r3_pos0']],
            saturation_noise_amount=0.0,
            saturation_noise_frequency=0.5,
            tile_u=None,
            tile_v=None,
            type=1,
            u=0.0,
            u_wave=0.0,
            un_noise_phase=0.0,
            uv_noise_amount=1.0,
            uv_noise_animate=None,
            uv_noise_levels=1.0,
            uv_noise_on=None,
            uv_noise_size=1.0,
            uvwgen=scene['eyeball_R_2dT1'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['eyeball_R_r3_color_0'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['eyeball_R_r3_color_1'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )

        diff = VRSceneObject(scene, 'BRDFDiffuse', self.eid+'eyeball_mtl_vr_Mtl@diffuse')
        diff.set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=vray.color.Color(1, 1, 1),
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )

        scene['eyeball_R_vrBl_Mtl1@brdf'].set(
            additive_mode=0,
            brdfs=[scene['eyeball_R_vr_Mtl1@brdflayered'], scene['eyeball_R_vr_fSSS1@sss']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=[scene['eyeball_R_vrBl_Mtl1@brdf_blend_amount_0_color'], scene['eyeball_R_vrBl_Mtl1@brdf_base_blend_color']],
        )
        scene['eyeball_R_vrBl_Mtl1@brdf_base_blend_color'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['eyeball_R_vrBl_Mtl1@brdf_blend_amount_0_color'].set(
            texture=scene['eyeball_R_r3'],
            uvwgen=None,
        )
        scene['eyeball_R_vrBl_Mtl1@mtl'].set(
            allow_negative_colors=1,
            brdf=scene['eyeball_R_vrBl_Mtl1@brdf'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['eyeball_R_vr_Mtl1@brdflayered'].set(
            additive_mode=None,
            brdfs=[scene['eyeball_R_vr_Mtl1@diffuse'], scene['eyeball_R_vr_Mtl1@glass']],
            channels=None,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        scene['eyeball_R_vr_Mtl1@diffuse'].set(
            color=vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=vray.color.Color(0.0, 0.0, 0.0),
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene['eyeball_R_r3'],
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        scene['eyeball_R_vr_Mtl1@fog'].set(
            bias=0.0,
            closed_volume=0,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_mult=1.0,
            color_tex=None,
            emission=vray.color.Color(0.000000, 0.000000, 0.000000),
            ior=1.0,
        )
        scene['eyeball_R_vr_Mtl1@glass'].set(
            affect_alpha=2,
            affect_shadows=1,
            color=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.009999999776482582,
            exit_color_on=0,
            ior=1.0,
            ior_tex=None,
            reflect_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            refract_exit_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            trace_depth=3,
            trace_refractions=1,
            transparency=vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            volume=scene['eyeball_R_vr_Mtl1@fog'],
        )
        scene['eyeball_R_vr_fSSS1@sss'].set(
            auto_density=0,
            back_scatter=1,
            background_color=vray.color.Color(0.000000, 0.000000, 0.000000),
            channels=None,
            color_mode=0,
            cutoff_threshold=0.009999999776482582,
            diffuse_amount=0.8,
            diffuse_color=scene['eyeball_R_r2'],
            front_scatter=1,
            geometry_based_sampling=0,
            interpolation_accuracy=1.0,
            ior=1.5,
            linear_workflow=1,
            max_distance=0.10000000149011612,
            opacity=1.0,
            overall_color=diffuse,
            phase_function=-0.25,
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
            scatter_radius=vray.color.Color(0.850940, 0.556610, 0.395130),
            scatter_radius_mult=1.0,
            single_scatter=1,
            specular_amount=0.0,
            specular_color=vray.color.Color(1.000000, 1.000000, 1.000000),
            specular_glossiness=0.699999988079071,
            specular_subdivs=self.subdivs,
            sub_surface_color=scene['eyeball_R_r2'],
            subdivs=self.subdivs,
            surface_offset=0.0010000000474974513,
            trace_reflections=1,
        )

        self._material = scene['eyeball_R_vrBl_Mtl1@mtl']
        self._texture = scene['eyeball_R_vr_Mtl1@diffuse']

        return scene
    
    def _init_vrscene(self, cook_context):
        vray = cook_context.get_vray()

        with cook_context.log_section('Create ShadNet Scene %r', self.eid):

            self._vrscene = VRScene()
            self._vrscene.vray = vray
            self._vrscene.cook_context = cook_context

            try:
                self._create_vrscene(self._vrscene)
            except:
                import traceback
                print traceback.print_exc()
                raise
            
    def get_material_plugin(self, cook_context):
        if self._material is None:
            self._init_vrscene(cook_context)
        if self._material is None:
            raise Exception('SN Material %r did not build its material plugin'%(self.eid,))

        return self._material.plugin(self.eid.replace('/', '__'), cook_context.get_vray())

    def get_texture_plugin(self, cook_context):
        if self._texture is None:
            self._init_vrscene(cook_context)
        if self._texture is None:
            raise Exception('SN Material %r did not build its texture plugin'%(self.eid,))

        return self._texture.plugin(self.eid.replace('/', '__'), cook_context.get_vray())