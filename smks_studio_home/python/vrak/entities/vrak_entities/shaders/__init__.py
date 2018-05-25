

from ..._base_entities import Shader, Param

from ..factory import VRAKShadersFactory

from ._vray_shading_network import VrayShadingNetwork

from . import basic # needed to register the BasicShader entity
from . import surface_shader # needed to register the BasicShader entity
from . import ambiant_occlusion # needed to register the BasicShader entity
#MOVED TO PROJECT SHADERS: from skin import SkinShader # needed to register the BasicShader entity

#TEMP:
from . import _maya_to_vrak # needed to register the ExportMaterial, ExportTexture, PythonShader entities
from . import p # needed to register the PWorldShader and PCamShader entities
from . import uv # needed to register the UVShader and UVRefract entities
from . import facing_ratio # needed to register the FacingRatioShader entity
from . import normals # needed to register the CNormShader entity

@VRAKShadersFactory.register
class SyntheticShader(VrayShadingNetwork):
    '''
    Fully parametric Vray Shader.
    '''
    
    _PLUGINS = {
        # Materials
        'blinn':'BRDFBlinn',
        'diffuse': 'BRDFDiffuse',
        'brdflayered': 'BRDFLayered',
        'bump': 'BRDFBump',
        'material': 'MtlSingleBRDF',
    
        # Textures
        'fresnel': 'TexFresnel',
        'fresnel_black_color': 'TexAColorOp',
        'texture_2d': 'UVWGenMayaPlace2dTexture',
        'texture_file': 'TexBitmap',

        'texture_ramp_uvwgen': 'UVWGenExplicit',
        'texture_ramp': 'TexRamp',
        'texture_ramp_color_0': 'TexAColor',
        'texture_ramp_color_1': 'TexAColor',
        
        'noise_bump': 'TexNoiseMaya',
        'noise_bump_uvwgen': 'UVWGenMayaPlace2dTexture',

        # Bitmap
        'bitmap_buffer': 'BitmapBuffer',
    }
                        
    def _create_plugins(self, render_context):
        vray = render_context.get_vray()
        
        if not vray.utils.findByName('TEXTURE_si'):
            vray.utils.create('TexSampler', 'TEXTURE_si')

        texture_2d = self._create(
            vray, 'texture_2d',
            uvw_channel=0,
            coverage_u=1,
            coverage_v=1,
            translate_frame_u=0,
            translate_frame_v=0,
            rotate_frame=0,
            mirror_u=0,
            mirror_v=0,
            wrap_u=1,
            wrap_v=1,
            stagger=0,
            repeat_u=1,
            repeat_v=1,
            offset_u=0,
            offset_v=0,
            rotate_uv=0,
            noise_u=0,
            noise_v=0,
            nsamples=1,
        )

        fresnel_black_color = self._create(
            vray, 'fresnel_black_color',
            color_a=vray.acolor.AColor(1, 1, 1, 1),
            color_b=vray.acolor.AColor(0.8656667, 1, 0.74, 1),
            mult_b=0.425,
        )

        fresnel = self._create(
            vray, 'fresnel',
            fresnel_ior=2,
            refract_ior=1.6,
            black_color=fresnel_black_color.output('difference'),
        )

        blinn = self._create(
            vray, 'blinn',
            transparency_tex=fresnel,
            cutoff=0.01,
            back_side=0,
            trace_reflections=1,
            trace_depth=3,
            reflect_exit_color=vray.acolor.AColor(0, 0, 0, 1),
            reflect_dim_distance=100,
            reflect_dim_distance_on=0,
            reflect_dim_distance_falloff=0,
            hilightGlossiness_tex=0.6,
            reflectionGlossiness_tex=0.6,
            subdivs=16,
            soften_edge=0,
            anisotropy=-0.2,
            anisotropy_rotation=45,
        )

        diffuse = self._create(
            vray, 'diffuse',
            color=vray.color.Color(0, 0, 1),#),
            color_tex=texture_2d,
            transparency_tex=vray.acolor.AColor(0, 0, 0, 1),
            roughness=0,
            use_irradiance_map=1,
        )

        brdflayered = self._create(
            vray, 'brdflayered',
            brdfs=[
                blinn,
                diffuse,
            ],
            transparency=vray.color.Color(0, 0, 0),
            channels=[],
        )

        noise_bump_uvwgen = self._create(
            vray, 'noise_bump_uvwgen',
            uvw_channel=0,
            coverage_u=1,
            coverage_v=1,
            translate_frame_u=0,
            translate_frame_v=0,
            rotate_frame=0,
            mirror_u=0,
            mirror_v=0,
            wrap_u=1,
            wrap_v=1,
            stagger=0,
            repeat_u=3,
            repeat_v=3,
            offset_u=0,
            offset_v=0,
            rotate_uv=0,
            noise_u=0,
            noise_v=0,
            nsamples=1,
        )

        noise_bump = self._create(
            vray, 'noise_bump',
            compatibility_with=1,
            alpha_from_intensity=0,
            invert=0,
            color_mult=vray.acolor.AColor(1, 1, 1, 1),
            color_offset=vray.acolor.AColor(0, 0, 0, 1),
            alpha_mult=1,
            alpha_offset=0,
            nouvw_color=vray.acolor.AColor(0.5, 0.5, 0.5, 1),
            use_3d_mapping=0,
            uvwgen=noise_bump_uvwgen,
            dimensions=2,
            amplitude=0.175,
            ratio=1,
            threshold=0,
            depth_max=7,
            frequency=25,
            frequency_ratio=10,
            inflection=0,
            time=0,
            noise_type=0,
            density=1,
            spottyness=0.1,
            size_rand=0,
            randomness=1,
            falloff=2,
            num_waves=5,
            implode=0,
            #implode_center=vray.acolor.AColor(0.5, 0.5, -1.#QNAN, 1),
            implode_center=vray.acolor.AColor(0.5, 0.5, -1, 1),
        )
        
        bump = self._create(
            vray, 'bump',
            base_brdf=brdflayered,
            bump_tex_color=noise_bump,
            bump_tex_mult=1,
            bump_tex_mult_tex=0.135,
            bump_shadows=0,
            map_type=0,
            maya_compatible=1,
            compute_bump_for_shadows=0,
            bump_delta_scale=1,
        )

        self._create(
            vray, 'material',
            brdf=bump,
            double_sided=1,
            allow_negative_colors=1,
        )
                
        texture_ramp_uvwgen = self._create(
            vray, 'texture_ramp_uvwgen',
            v=vray.utils.PluginOutput('TEXTURE_si', 'facing_ratio'),
        )

        texture_ramp_color_0 = self._create(
            vray, 'texture_ramp_color_0',
            texture=vray.acolor.AColor(0.3, 0.3, 0.3, 1),
        )
        
        texture_ramp_color_1 = self._create(
            vray, 'texture_ramp_color_1',
            texture=vray.acolor.AColor(0, 0, 0, 1),
        )

        texture_ramp = self._create(
            vray, 'texture_ramp',
            compatibility_with=1,
            alpha_from_intensity=1,
            invert=0,
            color_mult=vray.acolor.AColor(1, 1, 1, 1),
            color_offset=vray.acolor.AColor(0, 0, 0, 1),
            alpha_mult=1,
            alpha_offset=0,
            nouvw_color=vray.acolor.AColor(0.5, 0.5, 0.5, 1),
            uvwgen=texture_ramp_uvwgen,
            positions=[0, 1],
            colors=[
              texture_ramp_color_0,
              texture_ramp_color_1,
            ],
            type=0,
            interpolation=4,
            u_wave=0,
            v_wave=0,
            noise_amount=0,
            noise_frequency=0.5,
            hue_noise_amount=0,
            hue_noise_frequency=0.5,
            saturation_noise_amount=0,
            saturation_noise_frequency=0.5,
            value_noise_amount=0,
            value_noise_frequency=0.5,
        )

        bitmap_buffer = self._create(
            vray, 'bitmap_buffer',
            filter_type=0,
            filter_blur=1,
            color_space=1,
            gamma=0.4545454,
            maya_compatible=1,
            allow_negative_colors=1,
            file="P:/PROJECTS/BDS/AWAY/MayaProjects/None/",
            ifl_start_frame=0,
            ifl_playback_rate=1,
            ifl_end_condition=0,
        )
        
        texture_file = self._create(
            vray, 'texture_file',
            compatibility_with=1,
            alpha_from_intensity=0,
            invert=0,
            color_mult=vray.acolor.AColor(1, 1, 1, 1),
            color_offset=texture_ramp,
            alpha_mult=1,
            alpha_offset=0,
            nouvw_color=vray.acolor.AColor(0.5, 0.5, 0.5, 1),
            tile=1,
            uvwgen=texture_2d,
            bitmap=bitmap_buffer,
        )
        