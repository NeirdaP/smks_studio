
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


class Nodal_Triplanar(SN_BaseEntity):

    random_texture_offset = BoolParam(False)
    random_texture_rotation = BoolParam(False)
    random_axis = BoolParam(False)
    random_frame_rotation = BoolParam(False)
    ref_space = Param(1)
    scale = Param(0.01)

    _RANDOM_NAMES = ['By Face ID', 'By Render ID']
    _RANDOM_VALUES = [0, 1]

    random_mode = ChoiceParam(_RANDOM_NAMES, _RANDOM_VALUES[0])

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
    def create_plugin(cls, scene, namespace, color, random_texture_offset, random_texture_rotation, random_axis, random_frame_rotation, random_mode, scale, ref_space):

        triplanar_to_color = VRSceneObject(scene, 'TexAColorOp', namespace+'triplanar_to_color')
        triplanar_to_color.set(
            alpha=None,
            blue=None,
            color_a=color,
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
            result_alpha=None,
            result_b=None,
            sum=None,
        )

        triplanar = VRSceneObject(scene, 'TexTriPlanar', namespace+'TexTriPlanar')
        triplanar.set(
            texture_mode=0,
            texture_x = triplanar_to_color,
            texture_y = scene.vray.acolor.AColor(scene.vray.color.Color(0, 0, 0), 1),
            texture_z = scene.vray.acolor.AColor(scene.vray.color.Color(0, 0, 0), 1),
            scale = scale,
            blend = 0.1,
            frame_offset = Vector(0, 0, 0),
            texture_rotation = Vector(0, 0, 0),
            random_texture_offset = random_texture_offset,
            random_texture_rotation = random_texture_rotation,
            random_axis = random_axis,
            random_frame_rotation = random_frame_rotation,
            random_mode = random_mode,
            ref_space = ref_space,
            node_ref_transform = Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
        )

        return triplanar

    def get_plugin(self, scene):
        color = None
        color_ent = self.get_sub_entity(scene.cook_context, 'color')
        if color_ent is None:
            color = SN_Color.create_plugin(scene, self.eid+'/Default_color', scene.vray.color.Color(0, 0, 0))
        else:
            color = color_ent.get_plugin(scene)

        random_texture_offset = self.random_texture_offset
        random_texture_rotation = self.random_texture_rotation
        random_axis = self.random_axis
        random_frame_rotation = self.random_frame_rotation
        random_mode = self.random_mode
        ref_space = self.ref_space
        scale = self.scale

        return self.create_plugin(scene, self.eid, color, random_texture_offset, random_texture_rotation, random_axis, random_frame_rotation, random_mode, scale, ref_space)

def install(factory):

    factory.add_entity_type(Nodal_Triplanar)