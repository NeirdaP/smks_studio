from vrak.entities.vrak_entities.shadnet import SN_BaseEntity
from vrak.entities._base_entities import ChoiceParam, Param, FileParam
from vrak.entities.vrak_entities.maya_to_vrak import VRSceneObject


class Nodal_Bitmap(SN_BaseEntity):
    filename = FileParam()

    _GAMMA_NAMES = ['Linear', 'sRGB']
    _GAMMA_VALUES = [1, 0.45454543828964233]
    gamma = ChoiceParam(_GAMMA_NAMES, _GAMMA_NAMES[1])

    uv = Param(None)

    def _get_gamma(self):
        g_name = self.gamma
        return dict(zip(self._GAMMA_NAMES, self._GAMMA_VALUES))[g_name]

    @SN_BaseEntity.exec_name
    def create_ColorOffset(self, exec_context):
        exec_context.app.cmds.item.change_kind(self.eid + '/ColorOffset', [], None, 'SN_Color')

    @classmethod
    def create_plugin(cls, scene, namespace, filename, gamma_value, uv, color_offset_plugin=None):

        gamma = gamma_value

        bitmap_plugin = VRSceneObject(scene, 'BitmapBuffer', 'bitmapBuffer_' + namespace)
        bitmap_plugin.set(
            allow_negative_colors=1,
            color_space=1,
            file=filename,
            filter_blur=1.0,
            filter_type=0,
            frame_number=0,
            frame_offset=0,
            frame_sequence=None,
            gamma=gamma,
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

        if color_offset_plugin is None:
            color_offset_plugin = scene.vray.color.Color(0, 0, 0)

        uvwgen = VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', 'uvwgen_' + namespace)
        uvwgen.set(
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
            repeat_u_tex=1,
            repeat_v=1.0,
            repeat_v_tex=1,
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

        if uv is not None:
            uvwgen = uv

        tex = VRSceneObject(scene, 'TexBitmap', 'SN_BitmapTex' + namespace)
        tex.set(
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            bitmap=bitmap_plugin,
            color=None,
            color_mult=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=color_offset_plugin,
            compatibility_with=1,
            h=1.0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            nouvw_color=scene.vray.color.Color(0.500000, 0.500000, 0.500000),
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
            uvwgen=uvwgen,
            v=0.0,
            w=1.0,
        )
        return tex

    def get_plugin(self, scene, cook_context):

        offset_ent = self.get_sub_entity(cook_context, 'ColorOffset')

        if offset_ent is None:
            color_offset_plugin = None
        else:
            color_offset_plugin = offset_ent.get_plugin(scene, cook_context)

        uv_plugin = None
        if self.uv is not None:
            uv = self.get_entity_from_path(cook_context.app, self.uv)
            uv_plugin = uv.get_plugin(scene, cook_context)

        return self.create_plugin(scene, self.eid, self.filename.get(), self._get_gamma(), uv_plugin, color_offset_plugin)

