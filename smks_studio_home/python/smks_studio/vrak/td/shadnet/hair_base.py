from vrak.entities.value_types import Color, AColor                    #@UnusedImport for convenient import in modules using this one
from vrak.entities._base_entities import VRAKEntity, Shader, Param     #@UnusedImport for convenient import in modules using this one
from vrak.entities.vrak_entities.factory import VRAKShadNetFactory                    #@UnusedImport for convenient import in modules using this one

from vrak.entities.vrak_entities.shaders._maya_to_vrak import VRScene, VRSceneObject, VRSceneObjectOutput #@UnusedImport for convenient import in modules using this one
from vrak.entities.vrak_entities.shadnet._sn_entity import SN_BaseEntity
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

class Hair_Base(Shader):

    #--- Declaring Params

    diffuse_amount = Param(1)
    specular_amount = Param(0.5)
    specular_glossiness = Param(0.98)
    random_color = Param(0.17)
    darken_roots = Param(1)
    darken_level_tip = Param(0)
    darken_level_root = Param(1)
    transmission_amount = Param(1)
    opacity = Param('Auto')
    use_cached_gi = Param(1)
    opaque_for_gi = Param(1)
    opaque_for_shadows = Param(1)

    #--- Sub entities fonctions

    def get_sub_entity(self, exec_context, sub_name):
        return _get_sub_entity(self, exec_context, sub_name)

    def create_sub_ent(self, exec_context, name, type_name):
        eid = self.eid+'/'+name
        exec_context.app.cmds.item.change_kind(eid, [], None, type_name)
        exec_context.app.cmds.item.current.set(eid)

    #--- Creating sub entities

    @Shader.exec_name
    def create_color_A(self, exec_context):
        self.create_sub_ent(exec_context, 'Color_A', 'SN_Color')

    @Shader.exec_name
    def create_color_B(self, exec_context):
        self.create_sub_ent(exec_context, 'Color_B', 'SN_Color')

    @Shader.exec_name
    def create_specular_color(self, exec_context):
        self.create_sub_ent(exec_context, 'Specular_Color', 'SN_Color')

    @Shader.exec_name
    def create_transmission_color(self, exec_context):
        self.create_sub_ent(exec_context, 'Transmission_Color', 'SN_Color')

    @Shader.exec_name
    def create_root_color(self, exec_context):
        self.create_sub_ent(exec_context, 'root_color', 'SN_Color')

    #--- Core

    def pre_cook(self, exec_context):
        self._vrscene = None
        self._material = None
        self._texture = None

    def _build_scene(self, scene):

        #--- Preparing sub entites variables

        color_A_ent = self.get_sub_entity(scene.cook_context, 'Color_A')

        color_A = None
        if color_A_ent is None:
            color_A = SN_Color.create_plugin(scene, self.eid+'/Default_color_A', scene.vray.color.Color(0.606000, 0.306650, 0.170286))
        else:
            color_A = color_A_ent.get_plugin(scene)

        color_B_ent = self.get_sub_entity(scene.cook_context, 'Color_B')
        color_B = None
        if color_B_ent is None:
            color_B = SN_Color.create_plugin(scene, self.eid+'/Default_color_B', scene.vray.color.Color(0.417000, 0.196404, 0.084234))
        else:
            color_B = color_B_ent.get_plugin(scene)

        specular_color_ent = self.get_sub_entity(scene.cook_context, 'Specular_Color')
        specular_color = None
        if specular_color_ent is None:
            specular_color = SN_Color.create_plugin(scene, self.eid+'/Default_specular_color', scene.vray.color.Color(0.417000, 0.228377, 0.170970))
        else:
            specular_color = specular_color_ent.get_plugin(scene)

        transmission_color_ent = self.get_sub_entity(scene.cook_context, 'Transmission_Color')
        transmission_color = None
        if transmission_color_ent is None:
            transmission_color = SN_Color.create_plugin(scene, self.eid+'/Default_transmission_color', scene.vray.color.Color(0.417000, 0.228377, 0.170970))
        else:
            transmission_color = transmission_color_ent.get_plugin(scene)

        root_color_ent = self.get_sub_entity(scene.cook_context, 'root_color')

        root_color = None
        if root_color_ent is None:
            root_color = SN_Color.create_plugin(scene, self.eid+'/Default_root_color', scene.vray.color.Color(0, 0, 0))
        else:
            root_color = root_color_ent.get_plugin(scene)


        vray = scene.vray

        #--- Converting Material to python script

        #--- Declaration
        VRSceneObject(scene, 'TexHairSampler', 'VRayHairSampler2')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_color_along_r_')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_color_rand_r1_')
        VRSceneObject(scene, 'UVWGenExplicit', 'explicitUVWGen@hair_transparency_r2_')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_A_gamma1')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_B_gamma')
        VRSceneObject(scene, 'TexRamp', 'hair_color_along_r')
        VRSceneObject(scene, 'TexAColorOp', 'hair_color_along_r@color')
        VRSceneObject(scene, 'TexAColor', 'hair_color_along_r_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_color_along_r_color_1')
        VRSceneObject(scene, 'MayaGamma', 'hair_color_darken_gamma')
        VRSceneObject(scene, 'TexRamp', 'hair_color_rand_r1')
        VRSceneObject(scene, 'TexAColorOp', 'hair_color_rand_r1@color')
        VRSceneObject(scene, 'TexAColor', 'hair_color_rand_r1_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_color_rand_r1_color_1')
        VRSceneObject(scene, 'MayaGamma', 'hair_gamma3')
        VRSceneObject(scene, 'TexRamp', 'hair_transparency_r2')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_0')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_1')
        VRSceneObject(scene, 'TexAColor', 'hair_transparency_r2_color_2')
        VRSceneObject(scene, 'BRDFHair3', 'hair_vr_MtlHair')
        VRSceneObject(scene, 'MtlSingleBRDF', 'hair_vr_MtlHair@mtlsingle')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture2@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture2@texlayer_1')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture2@texlayer_2')
        VRSceneObject(scene, 'TexLayered', 'layeredTexture2@texlayered')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture3@_0')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture3@texlayer_0')
        VRSceneObject(scene, 'TexAColorOp', 'layeredTexture3@texlayer_1')
        VRSceneObject(scene, 'TexLayered', 'layeredTexture3@texlayered')

        VRSceneObject(scene, 'TexFloatOp', 'hair_color_rand_r1_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_rand_r1_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_along_r_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_color_along_r_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos0')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos1')
        VRSceneObject(scene, 'TexFloatOp', 'hair_transparency_r2_pos2')

        scene['hair_transparency_r2_pos0'].set(
            float_a=0.67
        )
        scene['hair_transparency_r2_pos1'].set(
            float_a=1
        )
        scene['hair_transparency_r2_pos2'].set(
            float_a=0.14499999582767487
        )

        #--- Configuration

        scene['hair_color_rand_r1_pos0'].set(
            float_a=self.random_color
        )
        scene['hair_color_rand_r1_pos1'].set(
            float_a=0
        )

        scene['hair_color_along_r_pos0'].set(
            float_a=self.darken_level_tip
        )
        scene['hair_color_along_r_pos1'].set(
            float_a=self.darken_level_root
        )

        scene['VRayHairSampler2'].set(
            distance_along_strand=None,
            hair_color=None,
            hair_incandescence=None,
            hair_transparency=None,
            random_by_strand=None,
        )
        scene['explicitUVWGen@hair_color_along_r_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['distance_along_strand'],
            w=None,
        )
        scene['explicitUVWGen@hair_color_rand_r1_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['random_by_strand'],
            w=None,
        )
        scene['explicitUVWGen@hair_transparency_r2_'].set(
            u=None,
            uvw=None,
            v=scene['VRayHairSampler2']['distance_along_strand'],
            w=None,
        )
        scene['hair_color_A_gamma1'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=color_A,
        )
        scene['hair_color_B_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=color_B,
        )
        scene['hair_color_along_r'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_color_along_r_color_0'], scene['hair_color_along_r_color_1']],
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
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[scene['hair_color_along_r_pos1'], scene['hair_color_along_r_pos0']],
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
            uvwgen=scene['explicitUVWGen@hair_color_along_r_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_color_along_r@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['hair_color_along_r'],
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
        scene['hair_color_along_r_color_0'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['hair_color_along_r_color_1'].set(
            texture=vray.color.Color(self.darken_roots, self.darken_roots, self.darken_roots),
            uvwgen=None,
        )
        scene['hair_color_darken_gamma'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=vray.color.Color(0.255207, 0.120211, 0.051545),
        )
        scene['hair_color_rand_r1'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_color_rand_r1_color_0'], scene['hair_color_rand_r1_color_1']],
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
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[scene['hair_color_rand_r1_pos1'], scene['hair_color_rand_r1_pos0']],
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
            uvwgen=scene['explicitUVWGen@hair_color_rand_r1_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_color_rand_r1@color'].set(
            alpha=None,
            blue=None,
            color_a=scene['hair_color_rand_r1'],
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
        scene['hair_color_rand_r1_color_0'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['hair_color_rand_r1_color_1'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['hair_gamma3'].set(
            color=None,
            gamma=vray.color.Color(0.454000, 0.454000, 0.454000),
            input=vray.color.Color(0.417000, 0.228377, 0.170970),
        )
        scene['hair_transparency_r2'].set(
            alpha_from_intensity=1,
            alpha_mult=1.0,
            alpha_offset=0.0,
            color=None,
            color_mult=vray.color.Color(1.000000, 1.000000, 1.000000),
            color_offset=vray.color.Color(0.000000, 0.000000, 0.000000),
            colors=[scene['hair_transparency_r2_color_0'], scene['hair_transparency_r2_color_1'], scene['hair_transparency_r2_color_2']],
            compatibility_with=1,
            h=1.0,
            hue_noise_amount=0.0,
            hue_noise_frequency=0.5,
            interpolation=1,
            invert=0,
            invert_alpha=None,
            jitter=0.0,
            noise_amount=0.0,
            noise_frequency=0.5,
            nouvw_color=vray.color.Color(0.500000, 0.500000, 0.500000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            placement_type=0,
            positions=[scene['hair_transparency_r2_pos2'], scene['hair_transparency_r2_pos1'], scene['hair_transparency_r2_pos0']],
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
            uvwgen=scene['explicitUVWGen@hair_transparency_r2_'],
            v=0.0,
            v_wave=0.0,
            value_noise_amount=0.0,
            value_noise_frequency=0.5,
            w=1.0,
        )
        scene['hair_transparency_r2_color_0'].set(
            texture=vray.color.Color(0.000000, 0.000000, 0.000000),
            uvwgen=None,
        )
        scene['hair_transparency_r2_color_1'].set(
            texture=vray.color.Color(1.000000, 1.000000, 1.000000),
            uvwgen=None,
        )
        scene['hair_transparency_r2_color_2'].set(
            texture=vray.color.Color(0.359889, 0.359889, 0.359889),
            uvwgen=None,
        )

        if isinstance(self.opacity, int) is True:
            opacity = Param(Color(self.opacity, self.opacity, self.opacity))
        else:
            opacity = scene['hair_transparency_r2']

        scene['hair_vr_MtlHair'].set(
            diffuse_amount=self.diffuse_amount,
            diffuse_color=scene['layeredTexture2@texlayered'],
            light_multiplier=1.0,
            opaque_for_gi=self.opaque_for_gi,
            opaque_for_shadows=self.opaque_for_shadows,
            overall_color=vray.color.Color(0.900000, 0.900000, 0.900000),
            primary_glossiness=self.specular_glossiness,
            primary_specular=scene['layeredTexture3@texlayered'],
            primary_specular_amount=self.specular_amount,
            secondary_glossiness=0.8999999761581421,
            secondary_lock_to_transmission=1,
            secondary_specular=vray.color.Color(0.008100, 0.002500, 0.000100),
            secondary_specular_amount=1.0,
            simplify_for_gi=1,
            transmission=transmission_color,
            transmission_amount=self.transmission_amount,
            transmission_glossiness_length=0.9800000190734863,
            transmission_glossiness_width=0.8700000047683716,
            transparency=opacity,
            use_cached_gi=self.use_cached_gi,
        )
        scene['hair_vr_MtlHair@mtlsingle'].set(
            allow_negative_colors=1,
            brdf=scene['hair_vr_MtlHair'],
            double_sided=1,
            filter=vray.color.Color(1.000000, 1.000000, 1.000000),
        )
        scene['layeredTexture2@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=root_color,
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
            result_alpha=scene['hair_color_along_r@color']['red'],
            result_b=None,
            sum=None,
        )
        scene['layeredTexture2@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=color_A,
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
            result_alpha=scene['hair_color_rand_r1@color']['red'],
            result_b=None,
            sum=None,
        )
        scene['layeredTexture2@texlayer_2'].set(
            alpha=None,
            blue=None,
            color_a=color_B,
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
        scene['layeredTexture2@texlayered'].set(
            alpha=None,
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 1, 6],
            color=None,
            color_mult=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_offset=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 0.000000),
            compatibility_with=0,
            invert=None,
            invert_alpha=None,
            nouvw_color=vray.acolor.AColor(vray.color.Color(0.500000, 0.500000, 0.500000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            textures=[scene['layeredTexture2@texlayer_2'], scene['layeredTexture2@texlayer_1'], scene['layeredTexture2@texlayer_0']],
        )
        scene['layeredTexture3@_0'].set(
            alpha=None,
            blue=None,
            color_a=vray.color.Color(0.000000, 0.000000, 0.000000),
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
        scene['layeredTexture3@texlayer_0'].set(
            alpha=None,
            blue=None,
            color_a=scene['layeredTexture3@_0'],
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
            result_alpha=scene['hair_color_along_r@color']['alpha'],
            result_b=None,
            sum=None,
        )
        scene['layeredTexture3@texlayer_1'].set(
            alpha=None,
            blue=None,
            color_a=specular_color,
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
        scene['layeredTexture3@texlayered'].set(
            alpha=None,
            alpha_from_intensity=0,
            alpha_mult=1.0,
            alpha_offset=0.0,
            blend_modes=[0, 6],
            color=None,
            color_mult=vray.acolor.AColor(vray.color.Color(1.000000, 1.000000, 1.000000), 1.000000),
            color_offset=vray.acolor.AColor(vray.color.Color(0.000000, 0.000000, 0.000000), 0.000000),
            compatibility_with=0,
            invert=None,
            invert_alpha=None,
            nouvw_color=vray.acolor.AColor(vray.color.Color(0.500000, 0.500000, 0.500000), 1.000000),
            out_alpha=None,
            out_intensity=None,
            out_transparency=None,
            textures=[scene['layeredTexture3@texlayer_1'], scene['layeredTexture3@texlayer_0']],
        )



        self._material = scene['hair_vr_MtlHair@mtlsingle']
        self._texture = scene['hair_vr_MtlHair']
        return scene
    
    def _init_vrscene(self, cook_context):
        vray = cook_context.get_vray()

        with cook_context.log_section('Create ShadNet Scene %r', self.eid):

            self._vrscene = VRScene()
            self._vrscene.vray = vray
            self._vrscene.cook_context = cook_context

            try:
                self._build_scene(self._vrscene)
            except:
                import traceback
                print traceback.print_exc()
                raise
            
    def get_material_plugin(self, cook_context):
        if self._material is None:
            self._init_vrscene(cook_context)
        if self._material is None:
            raise Exception('SN Material %r did not build its material plugin'%(self.eid,))

        return self._material.plugin(self.eid.replace('/', '__'), cook_context.get_vray())

    def get_texture_plugin(self, cook_context):
        if self._texture is None:
            self._init_vrscene(cook_context)
        if self._texture is None:
            raise Exception('SN Material %r did not build its texture plugin'%(self.eid,))

        return self._texture.plugin(self.eid.replace('/', '__'), cook_context.get_vray())