from vrak.entities.vrak_entities.shadnet import SN_Color, SN_BaseEntity
from vrak.entities._base_entities import ChoiceParam, BoolParam, Param
from vrak.entities.vrak_entities.maya_to_vrak import VRSceneObject


class Nodal_Dirt(SN_BaseEntity):

    radius = Param(10)
    subdivs = Param(8)
    work_with_transparency = BoolParam(False)
    invert_normal = BoolParam(False)

    @SN_BaseEntity.exec_name
    def create_occluded_color(self, exec_context):
        self.create_sub_entity(exec_context, 'occluded_color', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_unoccluded_color(self, exec_context):
        self.create_sub_entity(exec_context, 'unoccluded_color', 'SN_Color')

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

    def get_plugin(self, scene, cook_context):

        occluded_color = None
        occluded_color_ent = self.get_sub_entity(cook_context, 'occluded_color')
        if occluded_color_ent is None:
            occluded_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_occluded_color', scene.vray.color.Color(0, 0, 0))
        else:
            occluded_color = occluded_color_ent.get_plugin(scene, cook_context)

        unoccluded_color = None
        unoccluded_color_ent = self.get_sub_entity(cook_context, 'unoccluded_color')
        if unoccluded_color_ent is None:
            unoccluded_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_unoccluded_color', scene.vray.color.Color(1, 1, 1))
        else:
            unoccluded_color = unoccluded_color_ent.get_plugin(scene, cook_context)

        radius = self.radius
        subdivs = self.subdivs
        invert_normal = self.invert_normal
        work_with_transparency = self.work_with_transparency

        return self.create_plugin(scene, self.eid, occluded_color, unoccluded_color,
                                  radius, subdivs, invert_normal, work_with_transparency)
