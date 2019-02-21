
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from skin_base import Shader, SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.bitmap_tex import SN_BitmapTex, Param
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


class SN_LayerTex(SN_BaseEntity):

    layer01_mode = Param(1)
    layer02_mode = Param(1)
    base_mode = Param(0)

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @SN_BaseEntity.exec_name
    def create_baselayer(self, exec_context):
        self.create_sub_ent(exec_context, 'baselayer', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_layer01(self, exec_context):
        self.create_sub_ent(exec_context, 'layer01', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_layer02(self, exec_context):
        self.create_sub_ent(exec_context, 'layer02', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_layer01_alpha(self, exec_context):
        self.create_sub_ent(exec_context, 'layer01_alpha', 'SN_Color')

    @SN_BaseEntity.exec_name
    def create_layer02_alpha(self, exec_context):
        self.create_sub_ent(exec_context, 'layer02_alpha', 'SN_Color')

    @classmethod
    def create_plugin(cls, scene, namespace, baselayer, layer01, layer02, layer01_mode, layer02_mode, layer01_alpha, layer02_alpha, base_mode):

        layer02_alpha_to_color = VRSceneObject(scene, 'TexAColorOp', namespace+'SN_layer02_alpha')
        layer02_alpha_to_color.set(
            alpha=None,
            blue=None,
            color_a=layer02_alpha,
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

        layer02_slot = VRSceneObject(scene, 'TexAColorOp', namespace+'SN_layer02')
        layer02_slot.set(
            alpha=None,
            blue=None,
            color_a=layer02,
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
            result_alpha=layer02_alpha_to_color['red'],
            result_b=None,
            sum=None,
        )

        layer01_alpha_to_color = VRSceneObject(scene, 'TexAColorOp', namespace+'SN_layer01_alpha')
        layer01_alpha_to_color.set(
            alpha=None,
            blue=None,
            color_a=layer01_alpha,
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

        layer01_slot = VRSceneObject(scene, 'TexAColorOp', namespace+'SN_layer01')
        layer01_slot.set(
            alpha=None,
            blue=None,
            color_a=layer01,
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
            result_alpha=layer01_alpha_to_color['red'],
            result_b=None,
            sum=None,
        )

        baselayer_slot = VRSceneObject(scene, 'TexAColorOp', namespace+'SN_baselayer')
        baselayer_slot.set(
            alpha=None,
            blue=None,
            color_a=baselayer,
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

        layers_list = [baselayer_slot]
        layers_modes = [base_mode]
        if layer01:
            layers_list = layers_list+[layer01_slot]
            layers_modes = layers_modes+[layer01_mode]
        if layer02:
            layers_list = layers_list+[layer02_slot]
            layers_modes = layers_modes+[layer02_mode]

        tex_layer = VRSceneObject(scene, 'TexLayered', namespace+'SN_texlayered')
        tex_layer.set(
            alpha=None,
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=layers_modes,
            color=None,
            color_mult=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_offset=scene.vray.acolor.AColor(scene.vray.color.Color(0.000000, 0.000000, 0.000000), 0.000000),
            compatibility_with=0,
            invert=None,
            invert_alpha=None,
            nouvw_color=scene.vray.acolor.AColor(scene.vray.color.Color(0.500000, 0.500000, 0.500000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            textures=layers_list,
        )

        return tex_layer

    def get_plugin(self, scene):


        baselayer = None
        baselayer_ent = self.get_sub_entity(scene.cook_context, 'baselayer')
        if baselayer_ent is None:
            print 'here'
            baselayer = SN_Color.create_plugin(scene, self.eid+'/Default_baselayer', scene.vray.color.Color(0.0, 1, 0.0))
        else:
            baselayer = baselayer_ent.get_plugin(scene)

        layer01_ent = self.get_sub_entity(scene.cook_context, 'layer01')
        if layer01_ent is None:
            layer01 = None
        else:
            layer01 = layer01_ent.get_plugin(scene)

        layer02_ent = self.get_sub_entity(scene.cook_context, 'layer02')
        if layer02_ent is None:
            layer02 = None
        else:
            layer02 = layer02_ent.get_plugin(scene)

        layer01_alpha_ent = self.get_sub_entity(scene.cook_context, 'layer01_alpha')
        if layer01_alpha_ent is None:
            layer01_alpha = SN_Color.create_plugin(scene, self.eid+'/Default_baselayer', scene.vray.color.Color(1, 1, 1))
        else:
            layer01_alpha = layer01_alpha_ent.get_plugin(scene)

        layer02_alpha_ent = self.get_sub_entity(scene.cook_context, 'layer02_alpha')
        if layer02_alpha_ent is None:
            layer02_alpha = SN_Color.create_plugin(scene, self.eid+'/Default_baselayer', scene.vray.color.Color(1, 1, 1))
        else:
            layer02_alpha = layer02_alpha_ent.get_plugin(scene)

        return self.create_plugin(scene, self.eid, baselayer, layer01, layer02, self.layer01_mode, self.layer02_mode, layer01_alpha, layer02_alpha, self.base_mode)

def install(factory):

    factory.add_entity_type(SN_LayerTex)