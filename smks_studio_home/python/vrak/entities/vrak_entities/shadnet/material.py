from vrak.entities.vrak_entities.maya_to_vrak import VRSceneObject

from ..factory import VRAKShadNetFactory
from ._sn_entity import SN_BaseMaterial

from .color import SN_Color


@VRAKShadNetFactory.register
class SN_Material(SN_BaseMaterial):

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    @SN_BaseMaterial.exec_name
    def create_Diffuse_Color(self, exec_context):
        self.create_sub_ent(exec_context, 'Diffuse', 'SN_Color')

    @SN_BaseMaterial.exec_name
    def create_Diffuse_Texture(self, exec_context):
        self.create_sub_ent(exec_context, 'Diffuse', 'SN_BitmapTex')
        
    @SN_BaseMaterial.exec_name
    def create_Reflection_Color(self, exec_context):
        self.create_sub_ent(exec_context, 'Reflection', 'SN_Color')
        
    @SN_BaseMaterial.exec_name
    def create_Reflection_Texture(self, exec_context):
        self.create_sub_ent(exec_context, 'Reflection', 'SN_BitmapTex')
        
    def create_diff(self, scene, cook_context):
        diff_ent = self.get_sub_entity(cook_context, 'Diffuse')

        color = None
        if diff_ent is None:
            color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_DiffuseColor', scene.vray.color.Color(0, 1, 0))
        else:
            color = diff_ent.get_plugin(scene, cook_context)

        diff = VRSceneObject(scene, 'BRDFDiffuse', 'Default_BRDFDiffuse')
        diff.set(
            color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=color,
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
        return diff

    def create_refl(self, scene, cook_context):
        specular_Amount = .5 # Use a param?
        specular_Glossiness = .7 # Use a param?
        specular_subdivision = 20 # use a param?
        refract_ior = 1.6000000238418579 # use a param?

        refl_ent = self.get_sub_entity(cook_context, 'Reflection')
        if refl_ent is None:
            return None
        
        specular_tex_param = refl_ent.get_plugin(scene, cook_context)
        
        tex_with_amount = VRSceneObject(scene, 'TexAColorOp', self.eid+'_tex_with_amount')
        tex_with_amount.set(
            alpha=None,
            blue=None,
            color_a=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_b=specular_tex_param,
            difference=None,
            division=None,
            green=None,
            intensity=None,
            maximum=None,
            minimum=None,
            mode=0,
            mult_a=None,
            mult_b=specular_Amount,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )

        fresnel = VRSceneObject(scene, 'TexFresnel', self.eid+'_fresnel')
        fresnel.set(
            black_color=tex_with_amount['difference'],
            fresnel_ior=2.0,
            fresnel_ior_tex=None,
            refract_ior=refract_ior,
            refract_ior_tex=None,
            white_color=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )

        blinn = VRSceneObject(scene, 'BRDFBlinn', self.eid+'_refl_blinn')
        blinn.set(
            affect_alpha=0,
            anisotropy=0.0,
            anisotropy_rotation=0.0,
            anisotropy_uvwgen=None,
            back_side=0,
            color=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.0099999997764825821,
            fix_dark_edges=0,
            glossyAsGI=1,
            # gtr_gamma=2.0,
            hilightGlossiness=0.80000001192092896,
            hilightGlossiness_tex=specular_Glossiness,
            hilightGlossiness_tex_mult=1.0,
            imap_color_thresh=0.25,
            imap_max_rate=1,
            imap_min_rate=-1,
            imap_norm_thresh=0.40000000596046448,
            imap_samples=20,
            interpolation_on=0,
            reflect_dim_distance=100.0,
            reflect_dim_distance_falloff=0.0,
            reflect_dim_distance_on=0,
            reflect_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            reflectionGlossiness=0.80000001192092896,
            reflectionGlossiness_tex=specular_Glossiness,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=specular_subdivision,
            trace_depth=5,
            trace_reflections=1,
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=fresnel,
            transparency_tex_mult=1.0,
        )
        
        return blinn

    def create_refr(self, scene, cook_context):
        return None

    def create_brdf(self, scene, cook_context, diff, refl, refr):
        brdfs = []
        if refl is not None:
            brdfs.append(refl)
        if diff is not None:
            brdfs.append(diff)
        if refr is not None:
            brdfs.append(refr)

        if len(brdfs) == 1:
            return brdfs[0]

        plugin = VRSceneObject(scene, 'BRDFLayered', self.eid+'_brdflayered')
        plugin.set(
            additive_mode=None,
            brdfs=brdfs,
            channels=[],
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=None,
            transparency_tex_mult=1.0,
            weights=None,
        )
        return plugin

    def create_bump(self, scene, cook_context, brdf):
        return brdf

    def create_mtl(self, scene, bump):
        plugin = VRSceneObject(scene, 'MtlSingleBRDF', self.eid+'_material')
        plugin.set(
            allow_negative_colors=1,
            brdf=bump,
            double_sided=1,
            filter=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        return plugin

    # -------------------

    def _build_scene(self, scene, cook_context):
        
        diff = self.create_diff(scene, cook_context)
        refl = self.create_refl(scene, cook_context)
        refr = self.create_refr(scene, cook_context)

        brdf = self.create_brdf(scene, cook_context, diff, refl, refr)
        bump = self.create_bump(scene, cook_context, brdf)

        self.create_mtl(scene, bump)

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'Default_BRDFDiffuse')
