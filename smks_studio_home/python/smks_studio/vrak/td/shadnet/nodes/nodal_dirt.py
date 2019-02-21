
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from ..skin_base import Shader, SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.bitmap_tex import SN_BitmapTex, Param
from vrak.entities.vrak_entities.shadnet.color import SN_Color
from vrak.entities._base_entities import BoolParam


def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent


class Nodal_Dirt(SN_BaseEntity):

    radius = Param(10)
    subdivs = Param(8)
    work_with_transparency = BoolParam(False)
    invert_normal = BoolParam(False)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @SN_BaseEntity.exec_name
    def create_occluded_color(self, exec_context):
        self.create_sub_ent(exec_context, 'occluded_color', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_unoccluded_color(self, exec_context):
        self.create_sub_ent(exec_context, 'unoccluded_color', 'SN_Color')

    @classmethod
    def create_plugin(cls, scene, namespace, occluded_color, unoccluded_color, radius, subdivs, invert_normal, work_with_transparency):

        dirt_tex = VRSceneObject(scene, 'TexDirt', namespace+'dirt_tex')
        dirt_tex.set(
            white_color=unoccluded_color,
            black_color = occluded_color,
            radius = radius,
            distribution = 1,
            falloff = 0,
            subdivs = subdivs,
            bias_x = 0,
            bias_y = 0,
            bias_z = 0,
            ignore_for_gi = 1,
            consider_same_object_only = 0,
            invert_normal = invert_normal,
            double_sided = 0,
            work_with_transparency = work_with_transparency,
            ignore_self_occlusion = 0,
            mode = 0,
            environment_occlusion = 0,
            affect_reflection_elements = 0,
            glossiness = 1,
            render_nodes_inclusive = 0,
            affect_result_nodes_inclusive = 1,
            subdivs_as_samples = 1,
        )

        return dirt_tex

    def get_plugin(self, scene):

        occluded_color = None
        occluded_color_ent = self.get_sub_entity(scene.cook_context, 'occluded_color')
        if occluded_color_ent is None:
            occluded_color = SN_Color.create_plugin(scene, self.eid+'/Default_occluded_color', scene.vray.color.Color(0, 0, 0))
        else:
            occluded_color = occluded_color_ent.get_plugin(scene)

        unoccluded_color = None
        unoccluded_color_ent = self.get_sub_entity(scene.cook_context, 'unoccluded_color')
        if unoccluded_color_ent is None:
            unoccluded_color = SN_Color.create_plugin(scene, self.eid+'/Default_unoccluded_color', scene.vray.color.Color(1, 1, 1))
        else:
            unoccluded_color = unoccluded_color_ent.get_plugin(scene)

        radius = self.radius
        subdivs = self.subdivs
        invert_normal = self.invert_normal
        work_with_transparency = self.work_with_transparency

        return self.create_plugin(scene, self.eid, occluded_color, unoccluded_color, radius, subdivs, invert_normal, work_with_transparency)

def install(factory):

    factory.add_entity_type(SN_DirtTex)