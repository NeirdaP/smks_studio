
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from vrak.entities.vrak_entities.shadnet.color import SN_Color, Param
from vrak.entities.value_types import Transform, Matrix, Vector


class Particles_Base(SN_Material):

    reflection_amount = Param(0.5)
    reflection_subdivision = Param(25)
    # anisotropy = Param(0.0)
    # anisotropy_rotation = Param(0.0)
    reflection_ior = Param(1.6000000238418579) # use a param?
    bump_amount = Param(0.13500000536441803)
    additional_pos_0 = Param(0.0)
    additional_pos_1 = Param(1.0)
    additional_mode = Param(1)
    normal_map_type = Param(1)

    def get_report(self, app):
        ret = super(Particles_Base, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<h1>
    Test</h1>
<p>&nbsp;</p>
<p>this is a <span style="color:#ff0000;"><em><strong><span style="background-color:#0000cd;">test</span></strong></em></span></p>

        '''
        return ret

    @SN_Material.exec_name
    def create_additional_Color(self, exec_context):
        self.create_sub_entity(exec_context, 'additional_Color', 'SN_Color')

    @SN_Material.exec_name
    def create_Bump_Map(self, exec_context):
        self.create_sub_entity(exec_context, 'Bump', 'SN_BitmapTex')

    @SN_Material.exec_name
    def create_normal_Map(self, exec_context):
        self.create_sub_entity(exec_context, 'normal', 'SN_BitmapTex')

    @SN_Material.exec_name
    def create_Reflection_Glossiness(self, exec_context):
        self.create_sub_entity(exec_context, 'Reflection_Glossiness', 'SN_Color')

    @SN_Material.exec_name
    def create_anisotropy(self, exec_context):
        self.create_sub_entity(exec_context, 'anisotropy', 'SN_Color')

    @SN_Material.exec_name
    def create_anisotropy_rotation(self, exec_context):
        self.create_sub_entity(exec_context, 'anisotropy_rotation', 'SN_Color')

    @SN_Material.exec_name
    def create_transparency_tex(self, exec_context):
        self.create_sub_entity(exec_context, 'transparency_tex', 'SN_Color')

    @SN_Material.exec_name
    def create_All(self, exec_context):
        self.create_sub_entity(exec_context, 'Specular_Glossiness', 'SN_Color')
        self.create_sub_entity(exec_context, 'Bump', 'SN_BitmapTex')
        self.create_sub_entity(exec_context, 'additional_Color', 'SN_Color')
        self.create_sub_entity(exec_context, 'Diffuse', 'SN_Color')
        self.create_sub_entity(exec_context, 'Reflection', 'SN_Color')

    def create_diff(self, scene, cook_context):
        diff_ent = self.get_sub_entity(cook_context, 'Diffuse')

        diffuse_color = None
        if diff_ent is None:
            diffuse_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_DiffuseColor', scene.vray.color.Color(0.184, 0.184, 0.184))
        else:
            diffuse_color = diff_ent.get_plugin(scene, cook_context)

        additional_color_ent = self.get_sub_entity(cook_context, 'additional_Color')

        additional_color = None
        if additional_color_ent is None:
            additional_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_additionalColor', scene.vray.color.Color(0.0, 0.0, 0.0))
        else:
            additional_color = additional_color_ent.get_plugin(scene, cook_context)

        texlayer_slot_for_ramp = VRSceneObject(scene, 'TexAColorOp', self.eid+'cloth@texlayer_0')
        texlayer_slot_for_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'cloth@texlayer_1')
        tex_layer = VRSceneObject(scene, 'TexLayered', self.eid+'cloth@texlayered')
        ramp = VRSceneObject(scene, 'TexRamp', self.eid+'cloth_mtl_r')
        ramp_color_0 = VRSceneObject(scene, 'TexAColor', self.eid+'cloth_mtl_r_color_0')
        ramp_color_1 = VRSceneObject(scene, 'TexAColor', self.eid+'cloth_mtl_r_color_1')
        ramp_si = VRSceneObject(scene, 'TexSampler', self.eid+'cloth_mtl_si')
        diff = VRSceneObject(scene, 'BRDFDiffuse', self.eid+'cloth_mtl_vr_Mtl@diffuse')
        ramp_pos_0 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_pos_0')
        ramp_pos_1 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_pos_1')
        ramp_to_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'ramp_to_color')
        additional_to_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'additional_to_color')
        particle_sampler = VRSceneObject(scene, 'TexParticleSampler', self.eid+'particleSamplerInfo2')
        particle_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'particle_color')
        particle_uv = VRSceneObject(scene, 'UVWGenExplicit', self.eid+'particle_uv')

        ramp_pos_0.set(
            float_a=self.additional_pos_0
        )
        ramp_pos_1.set(
            float_a=self.additional_pos_1
        )

        ramp.set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[ramp_color_0, ramp_color_1],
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
            nouvw_color=scene.vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[ramp_pos_0, ramp_pos_1],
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
            uvwgen=particle_uv,
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        ramp_color_0.set(
            texture=scene.vray.color.Color(0, 0, 0),
            uvwgen=None,
        )
        ramp_color_1.set(
            texture=scene.vray.color.Color(1, 1, 1),
            uvwgen=None,
        )
        particle_sampler.set(
            acceleration=None,
            age=None,
            def_color_tex=None,
            incandescencePP=None,
            lifespanPP=None,
            opacityPP=None,
            rgbPP=None,
            userScalar1PP=None,
            userScalar2PP=None,
            userScalar3PP=None,
            userScalar4PP=None,
            userScalar5PP=None,
            userVector1PP=None,
            userVector2PP=None,
            userVector3PP=None,
            userVector4PP=None,
            userVector5PP=None,
        )
        particle_color.set(
            alpha=None,
            blue=None,
            color_a=particle_sampler['rgbPP'],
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
        particle_uv.set(
            u=None,
            uvw=None,
            v=particle_color['red'],
            w=None,
        )
        ramp_to_color.set(
            alpha=None,
            blue=None,
            color_a=ramp,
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
        additional_to_color.set(
            alpha=None,
            blue=None,
            color_a=additional_color,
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
        texlayer_slot_for_ramp.set(
            alpha=None,
            blue=None,
            color_a=additional_to_color,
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
            result_alpha=ramp_to_color['red'],
            result_b=None,
            sum=None,
        )
        texlayer_slot_for_color.set(
            alpha=None,
            blue=None,
            color_a=diffuse_color,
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
        tex_layer.set(
            alpha=None,
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, self.additional_mode],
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
            textures=[texlayer_slot_for_color, texlayer_slot_for_ramp],
        )
        diff.set(
            color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=tex_layer,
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

        refl_ent = self.get_sub_entity(cook_context, 'Reflection')
        if refl_ent is None:
            specular_tex_param = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_ReflColor', scene.vray.color.Color(0, 0, 0))
        else:
            specular_tex_param = refl_ent.get_plugin(scene, cook_context)

        specular_glossy_param = None
        specular_glossy_ent = self.get_sub_entity(cook_context, 'Reflection_Glossiness')
        if specular_glossy_ent is None:
            specular_glossy_param = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_ReflectionGlossiness', scene.vray.color.Color(1, 1, 1))
        else:
            specular_glossy_param = specular_glossy_ent.get_plugin(scene, cook_context)

        anisotropy_ent = self.get_sub_entity(cook_context, 'anisotropy')
        if anisotropy_ent is None:
            anisotropy = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_anisotropy', scene.vray.color.Color(0, 0, 0))
        else:
            anisotropy = anisotropy_ent.get_plugin(scene, cook_context)

        anisotropy_rotation_ent = self.get_sub_entity(cook_context, 'anisotropy_rotation')
        if anisotropy_rotation_ent is None:
            anisotropy_rotation = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_anisotropy_rotation', scene.vray.color.Color(0, 0, 0))
        else:
            anisotropy_rotation = anisotropy_rotation_ent.get_plugin(scene, cook_context)
        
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
            mult_b=self.reflection_amount,
            power=None,
            product=None,
            red=None,
            result_a=None,
            result_alpha=None,
            result_b=None,
            sum=None,
        )
        specular_glossiness_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'_specular_glossiness_color')
        specular_glossiness_color.set(
            alpha=None,
            blue=None,
            color_a=specular_glossy_param,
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
        fresnel = VRSceneObject(scene, 'TexFresnel', self.eid+'_fresnel')
        fresnel.set(
            black_color=tex_with_amount['difference'],
            fresnel_ior=self.reflection_ior,
            fresnel_ior_tex=None,
            refract_ior=self.reflection_ior,
            refract_ior_tex=None,
            white_color=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )
        anisotropy_rotation_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'_anisotropy_rotation_color')
        anisotropy_rotation_color.set(
            alpha=None,
            blue=None,
            color_a=anisotropy_rotation,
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
        anisotropy_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'_anisotropy_color')
        anisotropy_color.set(
            alpha=None,
            blue=None,
            color_a=anisotropy,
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
        blinn = VRSceneObject(scene, 'BRDFBlinn', self.eid+'_refl_blinn')
        blinn.set(
            affect_alpha=0,
            anisotropy=anisotropy_color['red'],
            anisotropy_rotation=anisotropy_rotation_color['red'],
            anisotropy_uvwgen=None,
            back_side=0,
            color=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_tex=None,
            color_tex_mult=1.0,
            cutoff=0.001,
            fix_dark_edges=0,
            glossyAsGI=1,
            # gtr_gamma=2.0,
            hilightGlossiness=0.80000001192092896,
            hilightGlossiness_tex=specular_glossiness_color['red'],
            hilightGlossiness_tex_mult=1.0,
            imap_color_thresh=0.25,
            imap_max_rate=1,
            imap_min_rate=-1,
            imap_norm_thresh=0.40000000596046448,
            imap_samples=20,
            interpolation_on=0,
            reflect_dim_distance=1000.0,
            reflect_dim_distance_falloff=1,
            reflect_dim_distance_on=0,
            reflect_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            reflectionGlossiness=0.80000001192092896,
            reflectionGlossiness_tex=specular_glossiness_color['red'],
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=self.reflection_subdivision,
            trace_depth=3,
            trace_reflections=1,
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=fresnel,
            transparency_tex_mult=1.0,
        )
        
        return blinn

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

        transparency_tex_ent = self.get_sub_entity(cook_context, 'transparency_tex')
        if transparency_tex_ent is None:
            transparency_tex = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_transparency_tex', scene.vray.color.Color(1, 1, 1))
        else:
            transparency_tex = transparency_tex_ent.get_plugin(scene, cook_context)

        invert = VRSceneObject(scene, 'TexInvert', 'TexInvert')
        invert.set(
            color=None,
            invert_alpha=None,
            texture=transparency_tex,
        )
        plugin = VRSceneObject(scene, 'BRDFLayered', self.eid+'_brdflayered')
        plugin.set(
            additive_mode=None,
            brdfs=brdfs,
            channels=[],
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=invert,
            transparency_tex_mult=1.0,
            weights=None,
        )
        return plugin

    def create_default_normal_map(self, scene):
        return None 

    def create_normal_with(self, scene, Standard_Base_brdf, normal_map):

        if normal_map is None:
            return Standard_Base_brdf

        defaultUVWGen = VRSceneObject(scene, 'UVWGenChannel', self.eid+'UVWGenChannel')
        defaultUVWGen.set(
          uvw_transform=Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 0, 0)),
          tex_transform=Transform(Matrix(Vector(1, 0, 0), Vector(0, 1, 0), Vector(0, 0, 1)), Vector(0, 0, 0)),
          uvw_channel=0,
        )
        normal = VRSceneObject(scene, 'BRDFBump', self.eid+'normal')
        normal.set(
            base_brdf=Standard_Base_brdf,
            bump_delta_scale=1.0,
            bump_shadows=0,
            bump_tex=None,
            bump_tex_color=normal_map,
            bump_tex_float=None,
            bump_tex_mult=1.0,
            bump_tex_mult_tex=1.0,
            compute_bump_for_shadows=0,
            map_type=self.normal_map_type,
            maya_compatible=1,
            normal_uvwgen=defaultUVWGen,
        )

        return normal

    def create_normal(self, scene, cook_context, brdf):
        normal_ent = self.get_sub_entity(cook_context, 'normal')

        normal_map = None
        if normal_ent is None:
            normal_map = self.create_default_normal_map(scene)
        else:
            normal_map = normal_ent.get_plugin(scene, cook_context)

        return self.create_normal_with(scene, brdf, normal_map)

    def create_default_bump_map(self, scene):
        return None 

    def create_bump_with(self, scene, Standard_Base_brdf, bump_map):

        if bump_map is None:
            return Standard_Base_brdf

        bump = VRSceneObject(scene, 'BRDFBump', self.eid+'bump')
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

    def create_bump(self, scene, cook_context, brdf):
        bump_ent = self.get_sub_entity(cook_context, 'Bump')

        normal = self.create_normal(scene, cook_context, brdf)

        bump_map = None
        if bump_ent is None:
            bump_map = self.create_default_bump_map(scene)
        else:
            bump_map = bump_ent.get_plugin(scene, cook_context)

        return self.create_bump_with(scene, normal, bump_map)