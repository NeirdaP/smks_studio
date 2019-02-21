from vrak.entities.vrak_entities import Shader
from vrak.entities.value_types import Transform, Matrix, Vector
from vrak.entities.vrak_entities.shadnet import SN_BaseEntity
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material, SN_BaseMaterial
from vrak.entities.vrak_entities.shadnet.color import SN_Color, Param


def _get_sub_entity(ent, exec_context, sub_name):
    try:
        item = exec_context.app.session().stage().scene().get(ent.eid+'/'+sub_name, auto_create=False)
    except KeyError:
        return None

    ent = item.entity()
    if not isinstance(ent, SN_BaseEntity):
        return None
    return ent


class Blend_Base(SN_BaseMaterial):

    bump_amount = Param(0.5)
    additive_mode = Param(0)
    base_mat = Param(None)
    layer01_mat = Param(None)
    layer02_mat = Param(None)
    normal_map_type = Param(1)
    normal_amount = Param(1)

    def get_report(self, app):
        ret = super(Standard_Base, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
    <h1>
        Test</h1>
    <p>&nbsp;</p>
    <p>this is a <span style="color:#ff0000;"><em><strong><span style="background-color:#0000cd;">Blend material</span></strong></em></span></p>

            '''
        return ret

    #--- Sub entities fonctions

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @SN_Material.exec_name
    def create_layer01_blendvalue(self, exec_context):
        self.create_sub_ent(exec_context, 'layer01_blendvalue', 'SN_Color')

    @SN_Material.exec_name
    def create_layer02_blendvalue(self, exec_context):
        self.create_sub_ent(exec_context, 'layer02_blendvalue', 'SN_Color')

    @SN_Material.exec_name
    def create_Bump_Map(self, exec_context):
        self.create_sub_ent(exec_context, 'Bump', 'SN_BitmapTex')

    @SN_Material.exec_name
    def create_normal_Map(self, exec_context):
        self.create_sub_ent(exec_context, 'normal', 'SN_BitmapTex')


    def create_brdf(self, scene, base, layer01, layer02):

        layer01_blendvalue_ent = self.get_sub_entity(scene.cook_context, 'layer01_blendvalue')
        if layer01_blendvalue_ent is None:
            layer01_blendvalue_param = SN_Color.create_plugin(scene, self.eid + '/Default_layer01_blendvalue',
                                                        scene.vray.color.Color(0.5, 0.5, 0.5))
        else:
            layer01_blendvalue_param = layer01_blendvalue_ent.get_plugin(scene)

        layer02_blendvalue_ent = self.get_sub_entity(scene.cook_context, 'layer02_blendvalue')
        if layer02_blendvalue_ent is None:
            layer02_blendvalue_param = SN_Color.create_plugin(scene, self.eid + '/Default_layer02_blendvalue',
                                                              scene.vray.color.Color(0.5, 0.5, 0.5))
        else:
            layer02_blendvalue_param = layer02_blendvalue_ent.get_plugin(scene)

        brdfs = [layer02, layer01, base]
        if layer01 is None:
            brdfs.remove(layer01)
        if layer02 is None:
            brdfs.remove(layer02)

        if len(brdfs) == 1:
            return brdfs[0]

        base_blend = VRSceneObject(scene, 'TexAColor', self.eid + '_base_blendvalue')
        base_blend.set(
            texture=scene.vray.acolor.AColor(scene.vray.color.Color(1, 1, 1), 1),
        )
        layer01_blend = VRSceneObject(scene, 'TexAColor', self.eid + '_layer01_blendvalue')
        layer01_blend.set(
            texture=layer01_blendvalue_param,
        )
        layer02_blend = VRSceneObject(scene, 'TexAColor', self.eid + '_layer02_blendvalue')
        layer02_blend.set(
            texture=layer02_blendvalue_param,
        )

        blend_values = [layer02_blend, layer01_blend, base_blend]
        if layer01 is None:
            blend_values.remove(layer01_blend)
        if layer02 is None:
            blend_values.remove(layer02_blend)

        plugin = VRSceneObject(scene, 'BRDFLayered', self.eid + '_brdflayered')
        plugin.set(
            additive_mode=self.additive_mode,
            brdfs=brdfs,
            weights=blend_values,
        )
        return plugin

    def create_default_normal_map(self, scene):
        return None

    def create_normal_with(self, scene, Standard_Base_brdf, normal_map):

        if normal_map is None:
            return Standard_Base_brdf

        defaultUVWGen = VRSceneObject(scene, 'UVWGenChannel', self.eid + 'UVWGenChannel')
        defaultUVWGen.set(
            coverage=Vector(1.000000, 1.000000, 1.000000),
            crop_u=0,
            crop_v=0,
            crop_w=0,
            duvw_scale=1.0,
            nsamples=0,
            tex_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000),
                                           Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            use_double_sided_mode=None,
            uvw_channel=0,
            uvw_coords=None,
            uvw_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000),
                                           Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvw_transform_tex=Transform(
                Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000),
                       Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvwgen=None,
            wrap_mode=0,
            wrap_u=0,
            wrap_v=0,
            wrap_w=0,
        )
        normal = VRSceneObject(scene, 'BRDFBump', self.eid + 'normal')
        normal.set(
            base_brdf=Standard_Base_brdf,
            bump_delta_scale=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=normal_map,
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=self.normal_amount,
            compute_bump_for_shadows=0,
            map_type=self.normal_map_type,
            maya_compatible=1,
            normal_uvwgen=defaultUVWGen,
        )

        return normal

    def create_normal(self, scene, brdf):
        normal_ent = self.get_sub_entity(scene.cook_context, 'normal')

        normal_map = None
        if normal_ent is None:
            normal_map = self.create_default_normal_map(scene)
        else:
            normal_map = normal_ent.get_plugin(scene)

        return self.create_normal_with(scene, brdf, normal_map)

    def create_default_bump_map(self, scene):
        return None

    def create_bump_with(self, scene, Standard_Base_brdf, bump_map):

        if bump_map is None:
            return Standard_Base_brdf

        bump = VRSceneObject(scene, 'BRDFBump', self.eid + 'bump')
        bump.set(
            base_brdf=Standard_Base_brdf,
            bump_delta_scale=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=bump_map,
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=self.bump_amount,
            compute_bump_for_shadows=0,
            map_type=0,
            maya_compatible=1,
            normal_uvwgen=None,
        )
        return bump


    def create_bump(self, scene, brdf):

        bump_ent = self.get_sub_entity(scene.cook_context, 'Bump')

        normal = self.create_normal(scene, brdf)

        bump_map = None
        if bump_ent is None:
            bump_map = self.create_default_bump_map(scene)
        else:
            bump_map = bump_ent.get_plugin(scene)

        return self.create_bump_with(scene, normal, bump_map)

    def create_mtl(self, scene, bump):
        plugin = VRSceneObject(scene, 'MtlSingleBRDF', self.eid+'_material')
        plugin.set(
            allow_negative_colors=1,
            brdf=bump,
            double_sided=1,
            filter=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        return plugin

    def _build_scene(self, scene):
        base, layer01, layer02 = None, None, None

        if self.base_mat is not None:
            base_mtl = self.get_entity_from_path(scene.cook_context.app, self.base_mat)
            base = base_mtl.get_material_plugin(scene.cook_context)
        if self.layer01_mat is not None:
            layer01_mtl = self.get_entity_from_path(scene.cook_context.app, self.layer01_mat)
            layer01 = layer01_mtl.get_material_plugin(scene.cook_context)
        if self.layer02_mat is not None:
            layer02_mtl = self.get_entity_from_path(scene.cook_context.app, self.layer02_mat)
            layer02 = layer02_mtl.get_material_plugin(scene.cook_context)

        brdf = self.create_brdf(scene, base, layer01, layer02)
        bump = self.create_bump(scene, brdf)

        self._material = self.create_mtl(scene, bump)
        self._texture = brdf
