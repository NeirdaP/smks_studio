
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from vrak.entities.vrak_entities.shadnet.color import SN_Color, Param
from vrak.entities.value_types import Transform, Matrix, Vector


class Standard_Base(SN_Material):

    reflection_amount = Param(0.5)
    reflection_subdivision = Param(25)
    # anisotropy = Param(0.0)
    # anisotropy_rotation = Param(0.0)
    reflection_ior = Param(1.6000000238418579) # use a param?
    refraction_ior = Param(1.6000000238418579) # use a param?
    bump_amount = Param(0.13500000536441803)
    velvet_pos_0 = Param(0.0)
    velvet_pos_1 = Param(1.0)
    velvet_mode = Param(4)
    normal_map_type = Param(1)
    normal_amount = Param(1)

    def get_report(self, app):
        ret = super(Standard_Base, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<h1>
    Test</h1>
<p>&nbsp;</p>
<p>this is a <span style="color:#ff0000;"><em><strong><span style="background-color:#0000cd;">test</span></strong></em></span></p>

        '''
        return ret

    @SN_Material.exec_name
    def create_Velvet_Color(self, exec_context):
        self.create_sub_entity(exec_context, 'Velvet_Color', 'SN_Color')

    @SN_Material.exec_name
    def create_Velvet_Alpha(self, exec_context):
        self.create_sub_entity(exec_context, 'Velvet_Alpha', 'SN_Color')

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
    def create_refraction(self, exec_context):
        self.create_sub_entity(exec_context, 'refraction', 'SN_Color')

    @SN_Material.exec_name
    def create_refraction_glossiness(self, exec_context):
        self.create_sub_entity(exec_context, 'refraction_glossiness', 'SN_Color')

    @SN_Material.exec_name
    def create_self_illumination_color(self, exec_context):
        self.create_sub_entity(exec_context, 'Self_Illumination', 'SN_Color')

    @SN_Material.exec_name
    def create_self_illumination_texture(self, exec_context):
        self.create_sub_entity(exec_context, 'Self_Illumination', 'SN_BitmapTex')

    @SN_Material.exec_name
    def create_All(self, exec_context):
        self.create_sub_entity(exec_context, 'Specular_Glossiness', 'SN_Color')
        self.create_sub_entity(exec_context, 'Bump', 'SN_BitmapTex')
        self.create_sub_entity(exec_context, 'Velvet_Alpha', 'SN_Color')
        self.create_sub_entity(exec_context, 'Velvet_Color', 'SN_Color')
        self.create_sub_entity(exec_context, 'Diffuse', 'SN_Color')
        self.create_sub_entity(exec_context, 'Reflection', 'SN_Color')
        self.create_sub_entity(exec_context, 'Self_Illumination', 'SN_BitmapTex')

    def create_diff(self, scene, cook_context):
        diff_ent = self.get_sub_entity(cook_context, 'Diffuse')

        diffuse_color = None
        if diff_ent is None:
            diffuse_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_DiffuseColor',
                                                   scene.vray.color.Color(0.184, 0.184, 0.184))
        else:
            diffuse_color = diff_ent.get_plugin(scene, cook_context)

        velvet_color_ent = self.get_sub_entity(cook_context, 'Velvet_Color')

        velvet_color = None
        if velvet_color_ent is None:
            velvet_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_VelvetColor',
                                                  scene.vray.color.Color(0.0, 0.0, 0.0))
        else:
            velvet_color = velvet_color_ent.get_plugin(scene, cook_context)

        velvet_alpha_ent = self.get_sub_entity(cook_context, 'Velvet_Alpha')

        velvet_alpha = None
        if velvet_alpha_ent is None:
            velvet_alpha = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_VelvetAlpha',
                                                  scene.vray.color.Color(0.0, 0.0, 0.0))
        else:
            velvet_alpha = velvet_alpha_ent.get_plugin(scene, cook_context)

        texlayer_slot_for_ramp = VRSceneObject(scene, 'TexAColorOp', self.eid+'cloth@texlayer_0')
        texlayer_slot_for_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'cloth@texlayer_1')
        tex_layer = VRSceneObject(scene, 'TexLayered', self.eid+'cloth@texlayered')
        ramp = VRSceneObject(scene, 'TexRamp', self.eid+'cloth_mtl_r')
        ramp_color_0 = VRSceneObject(scene, 'TexAColor', self.eid+'cloth_mtl_r_color_0')
        ramp_color_1 = VRSceneObject(scene, 'TexAColor', self.eid+'cloth_mtl_r_color_1')
        ramp_si = VRSceneObject(scene, 'TexSampler', self.eid+'cloth_mtl_si')
        diff = VRSceneObject(scene, 'BRDFDiffuse', self.eid+'cloth_mtl_vr_Mtl@diffuse')
        ramp_uv = VRSceneObject(scene, 'UVWGenExplicit', self.eid+'explicitUVWGen@cloth_mtl_r_')
        ramp_pos_0 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_pos_0')
        ramp_pos_1 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_pos_1')
        ramp_to_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'ramp_to_color')
        velvet_to_color = VRSceneObject(scene, 'TexAColorOp', self.eid+'velvet_to_color')

        ramp_pos_0.set(
            float_a=self.velvet_pos_0
        )
        ramp_pos_1.set(
            float_a=self.velvet_pos_1
        )

        ramp_uv.set(
            u=None,
            uvw=None,
            v=ramp_si['facing_ratio'],
            w=None,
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
            uvwgen=ramp_uv,
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        ramp_color_0.set(
            texture=velvet_alpha,
            uvwgen=None,
        )
        ramp_color_1.set(
            texture=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        ramp_si.set(
            bumpNormal=None,
            bumpNormalCamera=None,
            bumpNormalObject=None,
            camToWorld=None,
            cameraFarClipPlane=None,
            cameraNearClipPlane=None,
            facing_ratio=None,
            flipped_normal=None,
            frame_time=None,
            gnormal=None,
            material_id=None,
            normal=None,
            normalCamera=None,
            normalObject=None,
            normalReference=None,
            object_id=None,
            parent_object_id=None,
            path_length=None,
            pixelCenter=None,
            point=None,
            pointCamera=None,
            pointObject=None,
            pointReference=None,
            random_by_renderID=None,
            rayDirection=None,
            ray_depth=None,
            ray_time=None,
            speed=None,
            tangentUCamera=None,
            tangentVCamera=None,
            uvCoord=None,
            uv_set_name='',
            velocity=None,
            view_dir=None,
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
        velvet_to_color.set(
            alpha=None,
            blue=None,
            color_a=velvet_color,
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
            color_a=velvet_to_color,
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
            blend_modes=[0, self.velvet_mode],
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

        refraction_ent = self.get_sub_entity(cook_context, 'refraction')
        refraction = None
        if refraction_ent is None:
            refraction = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_refraction',
                                                scene.vray.color.Color(0.0, 0.0, 0.0))
        else:
            refraction = refraction_ent.get_plugin(scene, cook_context)

        diff.set(
            color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            color_tex=tex_layer,
            color_tex_alpha_as_transparency=None,
            color_tex_mult=1.0,
            roughness=0.0,
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=refraction,
            transparency_tex_mult=1.0,
            use_irradiance_map=1,
        )
 
        return diff

    def create_refl(self, scene, cook_context):

        refl_ent = self.get_sub_entity(cook_context, 'Reflection')
        if refl_ent is None:
            specular_tex_param = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_ReflColor',
                                                        scene.vray.color.Color(0, 0, 0))
        else:
            specular_tex_param = refl_ent.get_plugin(scene, cook_context)

        specular_glossy_param = None
        specular_glossy_ent = self.get_sub_entity(cook_context, 'Reflection_Glossiness')
        if specular_glossy_ent is None:
            specular_glossy_param = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_ReflectionGlossiness',
                                                           scene.vray.color.Color(1, 1, 1))
        else:
            specular_glossy_param = specular_glossy_ent.get_plugin(scene, cook_context)

        anisotropy_ent = self.get_sub_entity(cook_context, 'anisotropy')
        if anisotropy_ent is None:
            anisotropy = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_anisotropy',
                                                scene.vray.color.Color(0, 0, 0))
        else:
            anisotropy = anisotropy_ent.get_plugin(scene, cook_context)

        anisotropy_rotation_ent = self.get_sub_entity(cook_context, 'anisotropy_rotation')
        if anisotropy_rotation_ent is None:
            anisotropy_rotation = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_anisotropy_rotation',
                                                         scene.vray.color.Color(0, 0, 0))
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

        blinn = VRSceneObject(scene, 'BRDFBlinn', self.eid+'_refl_blinn')
        blinn.set(
            affect_alpha=0,
            anisotropy=anisotropy['red'],
            anisotropy_rotation=anisotropy_rotation['red'],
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

    def create_self_illum(self, scene, cook_context):
        self_illumination_ent = self.get_sub_entity(cook_context, 'Self_Illumination')
        if self_illumination_ent is None:
            return None
        self_illumination = self_illumination_ent.get_plugin(scene, cook_context)

        self_illumination_color = VRSceneObject(scene, 'BRDFLight', self.eid + '_self_illumination_color')
        self_illumination_color.set(
            color=self_illumination,
            colorMultiplier=1,
            doubleSided=True,
            emitOnBackSide=True,
            channels=[],
            compensateExposure=False,
            affect_gi=True,
            transparency=scene.vray.color.Color(1.000000, 1.000000, 1.000000)
        )
        return self_illumination_color

    def create_refr(self, scene, cook_context):

        fog = VRSceneObject(scene, 'VolumeFog', 'VRayMtl1@fog')
        fog.set(
            bias=0.0,
            closed_volume=0,
            color=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_mult=1.0,
            color_tex=None,
            emission=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            ior=self.refraction_ior,
        )

        refraction_glossiness_ent = self.get_sub_entity(cook_context, 'refraction_glossiness')
        if refraction_glossiness_ent is None:
            glass = VRSceneObject(scene, 'BRDFGlass', self.eid + '_glass')
            glass.set(
                affect_alpha=1,
                affect_shadows=1,
                color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                color_tex=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                color_tex_mult=1.0,
                cutoff=0.0010000000474974513,
                exit_color_on=0,
                ior=self.refraction_ior,
                ior_tex=self.refraction_ior,
                reflect_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                refract_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                trace_depth=5,
                trace_refractions=1,
                transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                transparency_tex=None,
                transparency_tex_mult=1.0,
                volume=fog,
            )
        else:
            refraction_glossiness = refraction_glossiness_ent.get_plugin(scene, cook_context)

            refraction_glossiness_color = VRSceneObject(scene, 'TexAColorOp', self.eid + '_refraction_glossiness_color')
            refraction_glossiness_color.set(
                alpha=None,
                blue=None,
                color_a=refraction_glossiness,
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

            glass = VRSceneObject(scene, 'BRDFGlassGlossy', self.eid + '_glass')
            glass.set(
                color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                color_tex=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                ior = self.refraction_ior,
                cutoff = 0.001,
                affect_shadows = 1,
                affect_alpha = 1,
                trace_refractions = 1,
                trace_depth = 5,
                exit_color_on = 0,
                reflect_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                refract_exit_color=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                volume = fog,
                glossiness = refraction_glossiness_color['red'],
                glossiness_tex = refraction_glossiness_color['red'],
                subdivs = 8,
            )
        return glass

    def create_brdf(self, scene, cook_context, brdfs):
        if len(brdfs) == 1:
            return brdfs[0]

        transparency_tex_ent = self.get_sub_entity(cook_context, 'transparency_tex')
        if transparency_tex_ent is None:
            transparency_tex = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_transparency_tex',
                                                      scene.vray.color.Color(1, 1, 1))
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
            coverage=Vector(1.000000, 1.000000, 1.000000),
            crop_u=0,
            crop_v=0,
            crop_w=0,
            duvw_scale=1.0,
            nsamples=0,
            tex_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            use_double_sided_mode=None,
            uvw_channel=0,
            uvw_coords=None,
            uvw_transform=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvw_transform_tex=Transform(Matrix(Vector(1.000000, 0.000000, 0.000000), Vector(0.000000, 1.000000, 0.000000), Vector(0.000000, 0.000000, 1.000000)), Vector(0.000000, 0.000000, 0.000000)),
            uvwgen=None,
            wrap_mode=0,
            wrap_u=0,
            wrap_v=0,
            wrap_w=0,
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
            bump_tex_mult_tex=self.normal_amount,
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

    def _build_scene(self, scene, cook_context):
        brdfs = []

        self_illum = self.create_self_illum(scene, cook_context)
        if self_illum:
            brdfs.append(self_illum)

        diff = self.create_diff(scene, cook_context)
        if diff:
            brdfs.append(diff)
        refl = self.create_refl(scene, cook_context)
        if refl:
            brdfs.append(refl)

        refraction_ent = self.get_sub_entity(cook_context, 'refraction')
        if refraction_ent is None:
            refr = None
        else:
            refr = self.create_refr(scene, cook_context)
        if refr:
            brdfs.append(refr)
        cook_context.log(str(brdfs))

        brdf = self.create_brdf(scene, cook_context, brdfs)
        bump = self.create_bump(scene, cook_context, brdf)

        self.create_mtl(scene, bump)

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, self.eid+'cloth_mtl_vr_Mtl@diffuse')
