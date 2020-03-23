'''


'''

from ._plugin_wrapper import _VrayPluginWrapper

class BRDFDiffuse(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: ('color_tex', 'roughness', 'transparency_tex'),
        1: (),
        2: (),
    }

class CameraDefault(_VrayPluginWrapper): pass
class FilterArea(_VrayPluginWrapper): pass
class GeomStaticMesh(_VrayPluginWrapper): pass
class MayaLightDirect(_VrayPluginWrapper): pass
class MtlSingleBRDF(_VrayPluginWrapper): pass
class Node(_VrayPluginWrapper): pass
class RenderView(_VrayPluginWrapper): pass
class SettingsCamera(_VrayPluginWrapper): pass
class SettingsCameraDof(_VrayPluginWrapper): pass
class SettingsCaustics(_VrayPluginWrapper): pass
class SettingsColorMapping(_VrayPluginWrapper): pass
class SettingsDefaultDisplacement(_VrayPluginWrapper): pass
class SettingsDMCGI(_VrayPluginWrapper): pass
class SettingsDMCSampler(_VrayPluginWrapper): pass
class SettingsEnvironment(_VrayPluginWrapper): pass
class SettingsEXR(_VrayPluginWrapper): pass
class SettingsGI(_VrayPluginWrapper): pass
class SettingsImageSampler(_VrayPluginWrapper): pass
class SettingsIrradianceMap(_VrayPluginWrapper): pass
class SettingsJPEG(_VrayPluginWrapper): pass
class SettingsLightCache(_VrayPluginWrapper): pass
class SettingsLightLinker(_VrayPluginWrapper): pass
class SettingsMotionBlur(_VrayPluginWrapper): pass
class SettingsOptions(_VrayPluginWrapper): pass
class SettingsOutput(_VrayPluginWrapper): pass
class SettingsPhotonMap(_VrayPluginWrapper): pass
class SettingsPNG(_VrayPluginWrapper): pass
class SettingsRaycaster(_VrayPluginWrapper): pass
class SettingsRegionsGenerator(_VrayPluginWrapper): pass
class SettingsRenderChannels(_VrayPluginWrapper): pass
class SettingsRTEngine(_VrayPluginWrapper): pass
class SettingsSGI(_VrayPluginWrapper): pass
class SettingsTGA(_VrayPluginWrapper): pass
class SettingsTIFF(_VrayPluginWrapper): pass
class SettingsUnitsInfo(_VrayPluginWrapper): pass
class SettingsVRST(_VrayPluginWrapper): pass
class SettingsVFB(_VrayPluginWrapper): pass
class SunLight(_VrayPluginWrapper): pass
class LightRectangle(_VrayPluginWrapper): pass
class TexSky(_VrayPluginWrapper): pass
class GeomStaticSmoothedMesh(_VrayPluginWrapper): pass
class BRDFLayered(_VrayPluginWrapper): pass
class TexOCIO(_VrayPluginWrapper): pass
class TexFresnel(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'fresnel_ior',
            'refract_ior',
        ),
        1: (),
        2: (),
    }

class TexAColorOp(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'result_alpha',
            'color_a',
            'mult_a',
            'color_b',
            'mult_b',
        ),
        1: (),
        2: (),
    }

class BRDFBlinn(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'hilightGlossiness_tex',
            'reflectionGlossiness_tex',
            'subdivs',
            'anisotropy',
            'anisotropy_rotation',
            'cutoff',
            'back_side',
            'trace_reflections',
            'trace_depth',
            'affect_alpha',
        ),
        1: (),
        2: (),
    }

class BRDFBump(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: ('bump_tex_mult_tex'),
        1: (),
        2: (),
    }

class UVWGenMayaPlace2dTexture(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'coverage_u',
            'coverage_v',
            'translate_frame_u',
            'translate_frame_v',
            'rotate_frame',
            'mirror_u',
            'mirror_v',
            'wrap_u',
            'wrap_v',
            'repeat_u',
            'repeat_v',
            'offset_u',
            'offset_v',
            'rotate_uv',
        ),
        1: (),
        2: (),
    }

    # def _set_created_plugin_params(self, prefix, vray, plugin, vray_params):
    #     '''
    #     We must sync the value of repeat_[u/v]_tex with repeat_[u/v].
    #     Don't ask me why...
    #     '''
    #     auto_tex = (
    #         'coverage_u',
    #         'coverage_v',
    #         'translate_frame_u',
    #         'translate_frame_v',
    #         'rotate_frame',
    #         'repeat_u',
    #         'repeat_v',
    #         'offset_u',
    #         'offset_v',
    #         'noise_u',
    #         'noise_v',
    #     )
    #     skipped = [ i+'_tex' for i in auto_tex ]
    #     for k, v in vray_params.items():
    #         if k in skipped:
    #             continue
    #         if k in auto_tex:
    #             plugin.set(k+'_tex', v)
    #         plugin.set(k, v)

    def _set_created_plugin_params(self, prefix, vray, plugin, vray_params):
        '''
        We must sync the value of repeat_[u/v]_tex with repeat_[u/v].
        Don't ask me why...
        '''
        auto_tex = (
            'coverage_u',
            'coverage_v',
            'translate_frame_u',
            'translate_frame_v',
            'rotate_frame',
            'repeat_u',
            'repeat_v',
            'offset_u',
            'offset_v',
            'noise_u',
            'noise_v',
            'rotate_uv',
        )
        skipped = [ i+'_tex' for i in auto_tex ]
        done = set()
        for k, v in vray_params.items():
            if k in skipped:
                try:
                    int(v)
                    continue
                except TypeError:
                    plugin.set(k, v)
                    done.add(k)
                    plugin.set(k.split('_tex')[0], v)
                    done.add(k.split('_tex')[0])
                    continue
            if k in done:
                continue
            if k in auto_tex:
                plugin.set(k+'_tex', v)
                done.add(k+'_tex')
            plugin.set(k, v)
            done.add(k)

class BitmapBuffer(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'file',
            'color_space',
            'gamma',
        ),
        1: (),
        2: (),
    }

class TexClamp(_VrayPluginWrapper): pass
class TexBitmap(_VrayPluginWrapper): pass
class TexAColor(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'texture',
        ),
        1: (),
        2: (),
    }

class BRDFSSS2Complex(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'scale',
            'diffuse_amount',
            'overall_color',
            'subdivs',
            'geometry_based_sampling',
            'subdivs',
            'scatter_gi',
            'ior',
        ),
        1: (),
        2: (),
    }

class MtlMaterialID(_VrayPluginWrapper): pass
class UVWGenChannel(_VrayPluginWrapper): pass
class UVWGenExplicit(_VrayPluginWrapper): pass
class TexSampler(_VrayPluginWrapper): pass
class TexRamp(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'positions',
        ),
        1: (),
        2: (),
    }

    def _set_created_plugin_params(self, prefix, vray, plugin, vray_params):
        '''
        The TextRamp position parameter is bugged in vray scene access.
        We must encapsulate the positions in TexFloatOp plugins
        '''
        for k, v in vray_params.items():
            if k == 'positions':
                new_v = []
                for n, i in enumerate(v):
                    try:
                        float(i)
                    except Exception as err:
                        new_v.append(i)
                        continue
                    tex_float = TexFloatOp(self.plugin_name()+'_ramp_pos_bugg_workaround_%i'%(n,))
                    tex_float.set('float_a', i)
                    tex_float_plugin = tex_float.create(prefix, vray)
                    new_v.append(tex_float_plugin)
                v = new_v
            plugin.set(k, v)

class TexLayered(_VrayPluginWrapper): pass
class BRDFMirror(_VrayPluginWrapper): pass
class TexVectorToColor(_VrayPluginWrapper): pass
class BRDFGlass(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'color_tex',
            'ior',
            'affect_shadows',
            'affect_alpha',
        ),
        1: (),
        2: (),
    }

class TexBlend(_VrayPluginWrapper): pass
class VolumeScatterFog(_VrayPluginWrapper): pass
class VolumeFog(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'emissio',
            'color',
            'ior',
        ),
        1: (),
        2: (),
    }

class TexFloat(_VrayPluginWrapper): pass
class TexFloatOp(_VrayPluginWrapper): pass
class MtlRenderStats(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'camera_visibility',
            'reflections_visibility',
            'refractions_visibility',
            'gi_visibility',
            'shadows_visibility',
            'shadows_receive',
            'visibility',
        ),
        1: (),
        2: (),
    }

class TexNoiseMaya(_VrayPluginWrapper): pass
class TexPlusMinusAverage(_VrayPluginWrapper): pass
class BRDFWard(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'hilightGlossiness_tex',
            'reflectionGlossiness_tex',
            'subdivs',
            'anisotropy',
            'anisotropy_rotation',
            'cutoff',
            'back_side',
            'trace_reflections',
            'trace_depth',
            'affect_alpha',
        ),
        1: (),
        2: (),
    }

class ColorCorrect(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'hsv_on',
            'hsv_hue_offset',
            'hsv_hue_gain',
            'hsv_saturation_offset',
            'hsv_saturation_gain',
            'hsv_value_offset',
            'hsv_value_gain',
        ),
        1: (),
        2: (),
    }

class TexInvert(_VrayPluginWrapper): pass
class TexRemap(_VrayPluginWrapper): pass
class FloatToTex(_VrayPluginWrapper): pass
class BRDFPhong(_VrayPluginWrapper): pass
class BRDFLight(_VrayPluginWrapper): pass

class LightMesh(_VrayPluginWrapper): pass
class BRDFFlakes(_VrayPluginWrapper): pass
class MayaGamma(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'input',
            'gamma',
        ),
        1: (),
        2: (),
    }

class TexSetRange(_VrayPluginWrapper): pass
class TexVectorProduct(_VrayPluginWrapper): pass
class RenderChannelBumpNormals(_VrayPluginWrapper): pass

class RenderChannelNodeID(_VrayPluginWrapper): pass
class RenderChannelNormals(_VrayPluginWrapper): pass
class RenderChannelZDepth(_VrayPluginWrapper): pass
class MayaMtlMatte(_VrayPluginWrapper): pass
class RenderChannelExtraTex(_VrayPluginWrapper): pass
class TexDirt(_VrayPluginWrapper): pass
class TexMarble(_VrayPluginWrapper): pass
class RenderChannelRenderID(_VrayPluginWrapper): pass
class RenderChannelColor(_VrayPluginWrapper): pass
class RenderChannelCoverage(_VrayPluginWrapper): pass
class Float3ToAColor(_VrayPluginWrapper): pass

class BRDFGGX(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'hilightGlossiness_tex',
            'reflectionGlossiness_tex',
            'subdivs',
            'anisotropy',
            'anisotropy_rotation',
            'cutoff',
            'back_side',
            'trace_reflections',
            'trace_depth',
            'affect_alpha',
        ),
        1: (),
        2: (),
    }

class BRDFSkinComplex(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'scale',
            'max_sss_amount',
            'max_reflection_amount',
            'primary_reflecton_color',
            'primary_reflection_amount',
            'primary_reflection_glossiness',
            'primary_reflection_subdivs',
            'secondary_reflecton_color',
            'secondary_reflection_amount',
            'secondary_reflection_glossiness',
            'secondary_reflection_subdivs',
            'scatter_gi',
            'raytraced_scatter_textures',
            'raytraced_subdivs',
        ),
        1: (),
        2: (),
    }

class BRDFHair3(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'overall_color',
            'transparency',
            'diffuse_color',
            'diffuse_amount',
            'primary_specular',
            'primary_specular_amount',
            'primary_glossiness',
            'secondary_specular',
            'secondary_specular_amount',
            'secondary_specular_amount',
            'transmission',
            'transmission_amount',
            'transmission_glossiness_length',
            'transmission_glossiness_length',
            'opaque_for_shadows',
            'opaque_for_gi',
            'simplify_for_gi',
            'use_cached_gi',
            'light_multiplier',
        ),
        1: (),
        2: (),
    }

class SettingsHair(_VrayPluginWrapper): pass
class SettingsTextureCache(_VrayPluginWrapper): pass

class TexCloth(_VrayPluginWrapper):
    EDIT_PARAMS = {
        0: (
            'gap_color',
            'u_color',
            'v_color',
            'u_width',
            'v_width',
            'u_wave',
            'v_wave',
            'randomness',
            'width_spread',
            'bright_spread',
        ),
        1: (),
        2: (),
    }

class TexVRayFurSampler(_VrayPluginWrapper): pass
class MtlWrapper(_VrayPluginWrapper): pass

class TexUserColor(_VrayPluginWrapper): pass
class TexTriPlanar(_VrayPluginWrapper): pass
class BRDFGlassGlossy(_VrayPluginWrapper): pass
class MtlMulti(_VrayPluginWrapper): pass
class Mtl2Sided(_VrayPluginWrapper): pass
class TexBerconNoise(_VrayPluginWrapper): pass
class TexRGBToHSV(_VrayPluginWrapper): pass
class TexNoise(_VrayPluginWrapper): pass
class TexDistance(_VrayPluginWrapper): pass
class TexUserScalar(_VrayPluginWrapper): pass
class TexUserInteger(_VrayPluginWrapper): pass
class TexCurvature(_VrayPluginWrapper): pass
class BRDFVRayMtl(_VrayPluginWrapper): pass
class UVWGenPlanarWorld(_VrayPluginWrapper): pass
class BRDFCarPaint(_VrayPluginWrapper): pass
class Netmarboule(_VrayPluginWrapper): pass
class BRDFVRayMtl(_VrayPluginWrapper): pass
class UVWGenEnvironment(_VrayPluginWrapper): pass
class BRDFAlSurface(_VrayPluginWrapper): pass
class Baka_with_both_eyelids(_VrayPluginWrapper): pass
class MayaMultiplyDivide(_VrayPluginWrapper): pass
class TexGrid(_VrayPluginWrapper): pass
class TexHairSampler(_VrayPluginWrapper): pass
class TexLuminance(_VrayPluginWrapper): pass
class MtlRoundEdges(_VrayPluginWrapper): pass
class ColorCorrection(_VrayPluginWrapper): pass
class TexBulge(_VrayPluginWrapper): pass
class UVWGenProjection(_VrayPluginWrapper): pass
class MayaProjectionTex(_VrayPluginWrapper): pass
class TexRaySwitch(_VrayPluginWrapper): pass
class TexChecker(_VrayPluginWrapper): pass
class TexSurfaceLuminance(_VrayPluginWrapper): pass
class TexRock(_VrayPluginWrapper): pass
class TexEdges(_VrayPluginWrapper): pass
class TexGranite(_VrayPluginWrapper): pass
class TexLeather(_VrayPluginWrapper): pass
class VRayStochasticFlakesMtl(_VrayPluginWrapper): pass
class BRDFStochasticFlakes(_VrayPluginWrapper): pass
class TexUVWGenToTexture(_VrayPluginWrapper): pass


class StickerFace_CubeTexture(_VrayPluginWrapper): pass
class StickerFace_SphereTexture(_VrayPluginWrapper): pass
class StickerFace_PlaneTexture(_VrayPluginWrapper): pass


def _create_plugin_class(plugin_class_name):
    code = 'class %s(_VrayPluginWrapper): pass' % (plugin_class_name,)
    ctx = {'_VrayPluginWrapper':_VrayPluginWrapper}
    exec(code, ctx)
    plugin_class = ctx[plugin_class_name]
    import sys
    setattr(sys.modules[__name__], plugin_class_name, plugin_class)
    return plugin_class


def get_class_from_vray_plugin_type_name(plugin_type_name, allow_auto_create=True):
    import logging
    try:
        plugin_class = eval(plugin_type_name)
    except NameError:
        if allow_auto_create:
            logging.warning("auto-creating PluginWrapper subclass: \n"
                            "class " + plugin_type_name + "(_VrayPluginWrapper): pass")
            plugin_class = _create_plugin_class(plugin_type_name)
        else:
            raise TypeError('Undefined PluginWrapper class %r (and auto-create disabled).' % (plugin_type_name,))
    return plugin_class


