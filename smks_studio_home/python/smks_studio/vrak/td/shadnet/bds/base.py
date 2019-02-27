
from vrak.entities.vrak_entities.shadnet.material import VRSceneObject, SN_Material
from vrak.entities.vrak_entities.shadnet.color import SN_Color, Param


class Base(SN_Material):

    specular_Amount = .5 # Use a param?
    specular_Glossiness = .7 # Use a param?
    specular_subdivision = 25 # use a param?
    anisotropy = 0.0
    anisotropy_rotation = 0.0
    ior = 1.6000000238418579 # use a param?
    bump_amount = Param(0.13500000536441803)
    velvet_pos_0 = 0
    velvet_pos_1 = 1
    velvet_alpha = 0.4

    def get_report(self, app):
        ret = super(Base, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<h1>
    Test</h1>
<p>&nbsp;</p>
<p>this is a <span style="color:#ff0000;"><em><strong><span style="background-color:#0000cd;">test</span></strong></em></span></p>

        '''
        return ret

    @SN_Material.exec_name
    def create_velvet_Color(self, exec_context):
        self.create_sub_entity(exec_context, 'Velvet', 'SN_Color')

    @SN_Material.exec_name
    def create_Bump_Map(self, exec_context):
        self.create_sub_entity(exec_context, 'Bump', 'SN_BitmapTex')

    def create_diff(self, scene, cook_context):
        diff_ent = self.get_sub_entity(cook_context, 'Diffuse')

        color = None
        if diff_ent is None:
            color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_DiffuseColor', scene.vray.color.Color(1, 0, 1))
        else:
            color = diff_ent.get_plugin(scene, cook_context)

        velvet_ent = self.get_sub_entity(cook_context, 'Velvet')

        velvet_color = None
        if velvet_ent is None:
            velvet_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_VelvetColor', scene.vray.color.Color(0.5, 0.5, 0.5))
        else:
            velvet_color = velvet_ent.get_plugin(scene, cook_context)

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
            texture=velvet_color,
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
        texlayer_slot_for_ramp.set(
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
            result_alpha=self.velvet_alpha,
            result_b=None,
            sum=None,
        )
        texlayer_slot_for_color.set(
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
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        tex_layer.set(
            alpha=None,
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 4],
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
            specular_tex_param = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_ReflColor', scene.vray.color.Color(1, 1, 1))
        else:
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
            mult_b=self.specular_Amount,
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
            fresnel_ior=self.ior,
            fresnel_ior_tex=None,
            refract_ior=self.ior,
            refract_ior_tex=None,
            white_color=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
        )

        blinn = VRSceneObject(scene, 'BRDFBlinn', self.eid+'_refl_blinn')
        blinn.set(
            affect_alpha=0,
            anisotropy=self.anisotropy,
            anisotropy_rotation=self.anisotropy_rotation,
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
            hilightGlossiness_tex=self.specular_Glossiness,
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
            reflectionGlossiness_tex=self.specular_Glossiness,
            reflectionGlossiness_tex_mult=1.0,
            soften_edge=0.0,
            subdivs=self.specular_subdivision,
            trace_depth=3,
            trace_reflections=1,
            transparency=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            transparency_tex=fresnel,
            transparency_tex_mult=1.0,
        )
        
        return blinn

    def create_default_bump_map(self, scene):
        return None 

    def create_bump_with(self, scene, base_brdf, bump_map):

        if bump_map is None:
            return base_brdf

        bump = VRSceneObject(scene, 'BRDFBump', self.eid+'bump')
        bump.set(
            base_brdf=base_brdf,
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

        bump_map = None
        if bump_ent is None:
            bump_map = self.create_default_bump_map(scene)
        else:
            bump_map = bump_ent.get_plugin(scene, cook_context)

        return self.create_bump_with(scene, brdf, bump_map)




#########################################################################################################################################################
#
#
#            CLOTH
#
#
#########################################################################################################################################################




class Cloth(Base):

    bump_amount = Param(0.135)

    def create_default_bump_map(self, scene):

        uv_noise = VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', self.eid+'2dT1')
        noise = VRSceneObject(scene, 'TexNoiseMaya', self.eid+'noise')

        uv_noise.set(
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
                repeat_u=3.0,
                repeat_u_tex=1.0,
                repeat_v=3.0,
                repeat_v_tex=1.0,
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
        noise.set(
                alpha_from_intensity=0,
                alpha_mult=1.0,
                alpha_offset=0.0,
                amplitude=0.17499999701976776,
                color=None,
                color1=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                color1_tex=None,
                color1_tex_mult=1.0,
                color2=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                color2_tex=None,
                color2_tex_mult=1.0,
                color_mult=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                color_offset=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                compatibility_with=1,
                density=1.0,
                depth_max=7.0,
                dimensions=2,
                falloff=2.0,
                frequency=25.0,
                frequency_ratio=10.0,
                h=1.0,
                implode=0.0,
                implode_center=scene.vray.color.Color(0.500000, 0.500000, 0.000000),
                inflection=0,
                invert=0,
                invert_alpha=None,
                jitter=0.0,
                noise_type=0,
                nouvw_color=scene.vray.color.Color(0.500000, 0.500000, 0.500000),
                num_waves=5.0,
                origin=scene.vray.acolor.AColor(scene.vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
                out_alpha=None,
                out_intensity=None,
                out_transparency=None,
                placement_type=0,
                randomness=1.0,
                ratio=1.0,
                scale=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
                size_rand=0.0,
                spottyness=0.10000000149011612,
                threshold=0.0,
                tile_u=None,
                tile_v=None,
                time=0.0,
                u=0.0,
                un_noise_phase=0.0,
                use_3d_mapping=0,
                uv_noise_amount=1.0,
                uv_noise_animate=None,
                uv_noise_levels=1.0,
                uv_noise_on=None,
                uv_noise_size=1.0,
                uvwgen=uv_noise,
                v=0.0,
                w=1.0,
                wrap=None,
            )
        return noise 




#########################################################################################################################################################
#
#
#            PLASTIC
#
#
#########################################################################################################################################################



class Plastic(Base):

    specular_Amount = Param(0.3)
    specular_Glossiness = Param(0.87)

    specular_subdivision = Param(20)

    velvet_pos_1 = Param(0.8)
    velvet_alpha = Param(0.2)

    bump_amount = Param(1)

    def get_report(self, app):
        ret = super(Plastic, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Plastic</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.3</li>
<li>specular_Glossiness = 0.87</li>
<li>specular_subdivision = 20</li>
<li>velvet_pos_1 = 0.8</li>
<li>velvet_alpha = 0.2</li>
<li>bump_amount = 1</li>
</ul>
        '''
        return ret




#########################################################################################################################################################
#
#
#            SILK
#
#
#########################################################################################################################################################




class Silk(Base):

    specular_Amount = 0.16
    specular_Glossiness = 0.7
    specular_subdivision = 40
    anisotropy = -0.5
    anisotropy_rotation = 83

    bump_amount = Param(1)

    def get_report(self, app):
        ret = super(Silk, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Silk</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.16</li>
<li>specular_Glossiness = 0.7</li>
<li>specular_subdivision = 40</li>
<li>anisotropy = -0.5</li>
<li>anisotropy_rotation = 83</li>
<li>bump_amount = 1</li>
</ul>
        '''
        return ret



#########################################################################################################################################################
#
#
#            METAL
#
#
#########################################################################################################################################################


class Metal(Base):

    specular_Amount = 0.5
    specular_Glossiness = 0.94
    anisotropy = 0.61
    ior = 5.0

    specular_subdivision = 10

    velvet_pos_1 = 0.6
    velvet_alpha = 0.2

    bump_amount = Param(1)

    def get_report(self, app):
        ret = super(Metal, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Metal</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.5</li>
<li>specular_Glossiness = 0.94</li>
<li>specular_subdivision = 10</li>
<li>ior = 5.0</li>
<li>anisotropy = 0.61</li>
<li>velvet_pos_1 = 0.6</li>
<li>velvet_alpha = 0.2</li>
<li>bump_amount = 1</li>
</ul>
        '''
        return ret



#########################################################################################################################################################
#
#
#            HAIR
#
#
#########################################################################################################################################################




class Hair(Base):

    specular_Amount = 0.2
    specular_Glossiness = 0.65
    specular_subdivision = 20
    anisotropy = -0.5
    anisotropy_rotation = 83
    velvet_alpha = 0.3
    bump_amount = Param(0.064)

    def create_default_bump_map(self, scene):

        uv_noise = VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', self.eid+'2dT1')
        noise = VRSceneObject(scene, 'TexNoiseMaya', self.eid+'noise')

        uv_noise.set(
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
                repeat_u=0.5,
                repeat_u_tex=1.0,
                repeat_v=500.0,
                repeat_v_tex=1.0,
                rotate_frame=-0.78539818525314331,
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
        noise.set(
                alpha_from_intensity=0,
                alpha_mult=1.0,
                alpha_offset=0.0,
                amplitude=0.17499999701976776,
                color=None,
                color1=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                color1_tex=None,
                color1_tex_mult=1.0,
                color2=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                color2_tex=None,
                color2_tex_mult=1.0,
                color_mult=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
                color_offset=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
                compatibility_with=1,
                density=1.0,
                depth_max=7.0,
                dimensions=2,
                falloff=2.0,
                frequency=25.0,
                frequency_ratio=10.0,
                h=1.0,
                implode=0.0,
                implode_center=scene.vray.color.Color(0.500000, 0.500000, 0.000000),
                inflection=0,
                invert=0,
                invert_alpha=None,
                jitter=0.0,
                noise_type=0,
                nouvw_color=scene.vray.color.Color(0.500000, 0.500000, 0.500000),
                num_waves=5.0,
                origin=scene.vray.acolor.AColor(scene.vray.color.Color(0.000000, 0.000000, 0.000000), 1.000000),
                out_alpha=None,
                out_intensity=None,
                out_transparency=None,
                placement_type=0,
                randomness=1.0,
                ratio=1.0,
                scale=scene.vray.acolor.AColor(scene.vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
                size_rand=0.0,
                spottyness=0.10000000149011612,
                threshold=0.0,
                tile_u=0,
                tile_v=0,
                time=0.0,
                u=0.0,
                un_noise_phase=0.0,
                use_3d_mapping=0,
                uv_noise_amount=1.0,
                uv_noise_animate=0,
                uv_noise_levels=1.0,
                uv_noise_on=0,
                uv_noise_size=1.0,
                uvwgen=uv_noise,
                v=0.0,
                w=1.0,
                wrap=None,
            )
        return noise 

    def get_report(self, app):
        ret = super(Hair, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Hair</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Bump noise.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.2</li>
<li>specular_Glossiness = 0.65</li>
<li>specular_subdivision = 20</li>
<li>anisotropy = -0.5</li>
<li>anisotropy_rotation = 83</li>
<li>velvet_alpha = 0.2</li>
<li>velvet_alpha = 0.3</li>
<li>bump_amount = Param(0.064)</li>
</ul>
        '''
        return ret



#########################################################################################################################################################
#
#
#            HAIR
#
#
#########################################################################################################################################################



class Brows(Hair):

    bump_amount = Param(0.025)

    def get_report(self, app):
        ret = super(Brows, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Brows</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>bump_amount = Param(0.025)</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            SHOES
#
#
#########################################################################################################################################################

class Shoes(Hair):

    specular_Amount = 0.138
    specular_Glossiness = 0.6
    specular_subdivision = 25

    bump_amount = Param(0.15)

    def get_report(self, app):
        ret = super(Shoes, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Shoes</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.138</li>
<li>specular_Glossiness = 0.6</li>
<li>specular_subdivision = 25</li>
<li>bump_amount = Param(0.025)</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            ZIP
#
#
#########################################################################################################################################################



class Zip(Hair):

    specular_Amount = 0.5
    specular_Glossiness = 0.8
    specular_subdivision = 15

    velvet_alpha = 0.2

    ior = 14

    bump_amount = Param(0.085)

    def get_report(self, app):
        ret = super(Zip, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Shoes</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.5</li>
<li>specular_Glossiness = 0.8</li>
<li>specular_subdivision = 15</li>
<li>ior = 14</li>
<li>bump_amount = Param(0.085)</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            WATER
#
#
#########################################################################################################################################################



class Water(Base):

    specular_Amount = 0.8
    specular_Glossiness = 0.98
    specular_subdivision = 20

    ior = 2.5

    bump_amount = Param(1)
    velvet_alpha = 0.2
    velvet_pos_1 = 0.6

    def get_report(self, app):
        ret = super(Water, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Metal</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.8</li>
<li>specular_Glossiness = 0.98</li>
<li>specular_subdivision = 20/li>
<li>ior = 3</li>
<li>bump_amount = 1</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            GRASS
#
#
#########################################################################################################################################################



class Grass(Base):

    specular_Amount = .1 
    specular_Glossiness = .65 # Use a param?
    specular_subdivision = 30 # use a param?
    anisotropy = 0.0
    anisotropy_rotation = 0.0
    ior = 1.6000000238418579 # use a param?

    velvet_pos_0 = 0
    velvet_pos_1 = 0.6
    velvet_alpha = 0.4

    ramptile_u = Param(4)
    ramptile_v = Param(4)
    ramprotate_uv = Param(0)

    def create_diff(self, scene, cook_context):
        diff_ent = self.get_sub_entity(cook_context, 'Diffuse')

        color = None
        if diff_ent is None:
            color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_DiffuseColor', scene.vray.color.Color(0.000000, 0.3, 0.15))
        else:
            color = diff_ent.get_plugin(scene, cook_context)

        velvet_ent = self.get_sub_entity(cook_context, 'Velvet')

        velvet_color = None
        if velvet_ent is None:
            velvet_color = SN_Color.create_plugin(scene, cook_context, self.eid+'/Default_VelvetColor', scene.vray.color.Color(0.1, 0.2, 0.25))
        else:
            velvet_color = velvet_ent.get_plugin(scene, cook_context)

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

        ramp_for_mult_uv = VRSceneObject(scene, 'UVWGenMayaPlace2dTexture', self.eid+'explicitUVWGen@Grass_r_')
        ramp_for_mult = VRSceneObject(scene, 'TexRamp', self.eid+'ramp_for_mult')
        black_color = VRSceneObject(scene, 'TexAColor', self.eid+'Grass_r1_color_0')
        white_color = VRSceneObject(scene, 'TexAColor', self.eid+'Grass_r1_color_1')
        texlayer_slot_for_ramp_mult = VRSceneObject(scene, 'TexAColorOp', self.eid+'mult@texlayer_0')

        ramp_mult_pos_0 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_mult_pos_0')
        ramp_mult_pos_1 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_mult_pos_1')
        ramp_mult_pos_2 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_mult_pos_2')
        ramp_mult_pos_3 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_mult_pos_3')
        ramp_mult_pos_4 = VRSceneObject(scene, 'TexFloatOp', self.eid+'ramp_mult_pos_4')


        ramp_mult_pos_0.set(
            float_a=0.0,
        )
        ramp_mult_pos_1.set(
            float_a=0.41499999165534973,
        )
        ramp_mult_pos_2.set(
            float_a=0.15000000596046448,
        )
        ramp_mult_pos_3.set(
            float_a=0.6850000023841858,
        )
        ramp_mult_pos_4.set(
            float_a=0.9300000071525574,
        )        


        ramp_for_mult_uv.set(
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
            repeat_u=self.ramptile_u,
            repeat_u_tex=self.ramptile_u,
            repeat_v=self.ramptile_v,
            repeat_v_tex=self.ramptile_v,
            rotate_frame=0.0,
            rotate_frame_tex=0.0,
            rotate_uv=self.ramprotate_uv,
            rotate_uv_tex=self.ramprotate_uv,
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
        ramp_for_mult.set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[black_color, black_color, white_color, white_color, black_color],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=0,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_amount=0.009999999776482582,
            noise_frequency=1.0,
            nouvw_color=scene.vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[ramp_mult_pos_0, ramp_mult_pos_1, ramp_mult_pos_2, ramp_mult_pos_3, ramp_mult_pos_4],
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
            uvwgen=ramp_for_mult_uv,
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        black_color.set(
            texture=scene.vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        white_color.set(
            texture=scene.vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )

        texlayer_slot_for_ramp_mult.set(
            alpha=None,
            blue=None,
            color_a=ramp_for_mult,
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
            result_alpha=0.15000000596046448,
            result_b=None,
            sum=None,
        )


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
            texture=velvet_color,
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
        texlayer_slot_for_ramp.set(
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
            result_alpha=self.velvet_alpha,
            result_b=None,
            sum=None,
        )
        texlayer_slot_for_color.set(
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
            result_alpha=1.0,
            result_b=None,
            sum=None,
        )
        tex_layer.set(
            alpha=None,
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 6, 4],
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
            textures=[texlayer_slot_for_color, texlayer_slot_for_ramp_mult, texlayer_slot_for_ramp],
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

    # def create_refl(self, scene):
    #     return None

    def get_report(self, app):
        ret = super(Water, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Metal</strong></u></p>
<p>Inherit attributes values from base material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.1</li>
<li>specular_Glossiness = 0.65</li>
<li>specular_subdivision = 30/li>
<li>ior = 1.6</li>
</ul>
        '''
        return ret

#########################################################################################################################################################
#
#
#            Wood
#
#
#########################################################################################################################################################



class Wood(Base):

    specular_Amount = 0.2
    specular_Glossiness = 0.8
    specular_subdivision = 15

    velvet_alpha = 0.2

    ior = 2

    bump_amount = Param(0.085)

    def get_report(self, app):
        ret = super(Wood, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Shoes</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.2</li>
<li>specular_Glossiness = 0.8</li>
<li>specular_subdivision = 15</li>
<li>ior = 2</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            Concrete
#
#
#########################################################################################################################################################



class Concrete(Base):

    specular_Amount = Param(0.2)
    specular_Glossiness = Param(0.65)
    specular_subdivision = Param(30)

    velvet_alpha = 0.2

    ior = 2

    bump_amount = Param(0.1)

    def get_report(self, app):
        ret = super(Concrete, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Shoes</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.2</li>
<li>specular_Glossiness = 0.65</li>
<li>specular_subdivision = 30</li>
<li>ior = 2</li>
<li>bump_amount = Param(0.1)</li>
</ul>
        '''
        return ret


#########################################################################################################################################################
#
#
#            Rock
#
#
#########################################################################################################################################################



class Rock(Base):

    specular_Amount = 0.1
    specular_Glossiness = 0.65
    specular_subdivision = 30

    velvet_alpha = 0.2

    ior = 2

    bump_amount = Param(0.1)

    def get_report(self, app):
        ret = super(Concrete, self).get_report(app)
        # see http://www.html.am/html-editors/html-text-editor.cfm
        ret += '''
<p style="text-align: center;"><u><strong>Shoes</strong></u></p>
<p>Inherit attributes values from hair material.</p>
<p>Override base value for the following attributes:</p>
<ul>
<li>specular_Amount = 0.2</li>
<li>specular_Glossiness = 0.65</li>
<li>specular_subdivision = 30</li>
<li>ior = 2</li>
<li>bump_amount = Param(0.1)</li>
</ul>
        '''
        return ret