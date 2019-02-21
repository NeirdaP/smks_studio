
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from ..skin_base import Shader, SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.bitmap_tex import SN_BitmapTex, Param
from vrak.entities.vrak_entities.shadnet.color import SN_Color
from vrak.entities.value_types import Transform, Matrix, Vector
from vrak.entities._base_entities import BoolParam, ChoiceParam


def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent


class Nodal_ColorCorrect(SN_BaseEntity):

    hsv_on = BoolParam(False)
    hsv_hue_offset = Param(0)
    hsv_hue_gain = Param(1)
    hsv_saturation_offset = Param(0)
    hsv_saturation_gain = Param(1)
    hsv_value_offset = Param(0)
    hsv_value_gain = Param(1)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @SN_BaseEntity.exec_name
    def create_color(self, exec_context):
        self.create_sub_ent(exec_context, 'color', 'SN_Color')

    @classmethod
    def create_plugin(cls, scene, namespace, color, hsv_on, hsv_hue_offset, hsv_hue_gain, hsv_saturation_offset, hsv_saturation_gain, hsv_value_offset, hsv_value_gain):

        colorcorrect = VRSceneObject(scene, 'ColorCorrect', namespace+'colorcorrect')
        colorcorrect.set(
            source_color=scene.vray.acolor.AColor(scene.vray.color.Color(0, 0, 0), 1),
            texture_map = color,
            preprocess = 0,
            pre_brightness = 0,
            pre_contrast = 1,
            pre_gamma = 1,
            pre_mono = 0,
            pre_invert = 0,
            pre_unmult_alpha = 0,
            pre_clamp = 0,
            pre_clamp_min = 0,
            pre_clamp_max = 1,
            pre_clamp_normalize = 0,
            hsl_on = 0,
            hsl_hue_offset = 0,
            hsl_hue_gain = 0,
            hsl_saturation_offset = 0,
            hsl_saturation_gain = 1,
            hsl_lightness_offset = 0,
            hsl_lightness_gain = 1,
            hsv_on = hsv_on,
            hsv_hue_offset = hsv_hue_offset,
            hsv_hue_gain = hsv_hue_gain,
            hsv_saturation_offset = hsv_saturation_offset,
            hsv_saturation_gain = hsv_saturation_gain,
            hsv_value_offset = hsv_value_offset,
            hsv_value_gain = hsv_value_gain,
            rgba_on = 0,
            red_channel = 0,
            red_offset = 0,
            red_gain = 1,
            green_channel = 0,
            green_offset = 0,
            green_gain = 1,
            blue_channel = 0,
            blue_offset = 0,
            blue_gain = 1,
            alpha_channel = 0,
            alpha_offset = 0,
            alpha_gain = 1,
            premultiply_new_alpha = 0,
            postprocess = 0,
            post_mono = 0,
            post_invert = 0,
            post_clamp = 0,
            post_clamp_min = 0,
            post_clamp_max = 1,
            post_clamp_normalize = 0,
        )

        return colorcorrect

    def get_plugin(self, scene):
        color = None
        color_ent = self.get_sub_entity(scene.cook_context, 'color')
        if color_ent is None:
            color = SN_Color.create_plugin(scene, self.eid+'/Default_color', scene.vray.color.Color(0, 0, 0))
        else:
            color = color_ent.get_plugin(scene)

        hsv_on = self.hsv_on
        hsv_hue_offset = self.hsv_hue_offset
        hsv_hue_gain = self.hsv_hue_gain
        hsv_saturation_offset = self.hsv_saturation_offset
        hsv_saturation_gain = self.hsv_saturation_gain
        hsv_value_offset = self.hsv_value_offset
        hsv_value_gain = self.hsv_value_gain

        return self.create_plugin(scene, self.eid, color, hsv_on, hsv_hue_offset, hsv_hue_gain, hsv_saturation_offset, hsv_saturation_gain, hsv_value_offset, hsv_value_gain)

def install(factory):

    factory.add_entity_type(Nodal_ColorCorrect)