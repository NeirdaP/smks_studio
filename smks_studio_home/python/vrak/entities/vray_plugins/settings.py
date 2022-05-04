import os
from six import string_types as basestring

from .._base_entities import Settings, Util, Param, BoolParam, UtilWithTargets
from .factory import VrayPluginFactory

from ..value_types import AColor, Color, Matrix, Vector

from six import iteritems
from six import string_types

from smks_studio.utils.file import get_user_disk


def get_user_disk():
    try:
        user_path = os.environ["USERPROFILE"]
    except KeyError:
        user_path = os.path.expanduser('~')
    return os.path.splitdrive(user_path)[0]


class _VraySettingEntity(Settings):

    MAYA_TRANSLATE = {}

    def __init__(self, eid, **param_values):
        super(_VraySettingEntity, self).__init__(eid, **param_values)

    @classmethod
    def get_maya_attr(cls, node, vrak_attribute):
        import maya.cmds

        maya_attr = node + '.' + cls.MAYA_TRANSLATE.get(vrak_attribute, vrak_attribute)
        try:
            type = maya.cmds.getAttr(maya_attr, type=True)
        except Exception:
            if '_' not in vrak_attribute:
                return '', None
            maya_attribute = vrak_attribute.split('_')
            maya_attribute = [maya_attribute[0]] + [_attr.title() for _attr in maya_attribute[1:]]
            maya_attribute = ''.join(maya_attribute)
            try:
                maya_attr = node + '.' + maya_attribute
                type = maya.cmds.getAttr(maya_attr, type=True)
            except Exception:
                return '', None
        return maya_attr, type

    @Settings.exec_name
    def Update_From_Maya_Settings(self, exec_context):
        self.apply_from_maya(exec_context)

    @Settings.exec_name
    def Update_Maya_Settings(self, exec_context):
        self.apply_to_maya(exec_context)

    def get_render_settings_nodes(self):
        import maya.cmds

        nodes = []
        vray_settings_nodes = maya.cmds.ls(type='VRaySettingsNode')
        if vray_settings_nodes:
            nodes.append(sorted(vray_settings_nodes)[-1])
        else:
            nodes.append(maya.cmds.createNode('VRaySettingsNode', name='vraySettings'))
        default_settings = maya.cmds.ls('defaultRenderGlobals')
        if default_settings:
            nodes.append(sorted(default_settings)[-1])
        return nodes

    def apply_to_maya(self, exec_context):
        import maya.cmds

        settings_nodes = self.get_render_settings_nodes()
        for settings_node in settings_nodes:
            for attribute, current_value in self.iter_params():
                if not str(current_value):
                    continue

                maya_attr, type = self.get_maya_attr(settings_node, attribute)
                if not maya_attr:
                    continue

                if isinstance(current_value, (Color, AColor)):
                    maya.cmds.setAttr(maya_attr, current_value._args[0], current_value._args[1], current_value._args[2], type=type)
                elif isinstance(current_value, basestring):
                    maya.cmds.setAttr(maya_attr, current_value, type='str')
                else:
                    maya.cmds.setAttr(maya_attr, current_value, type=type)

    def apply_from_maya(self, exec_context):
        import maya.cmds

        settings_nodes = self.get_render_settings_nodes()
        for settings_node in settings_nodes:
            to_apply = {}
            for attribute, current_value in self.iter_params():
                maya_attr, type = self.get_maya_attr(settings_node, attribute)
                if not maya_attr:
                    continue

                maya_value = maya.cmds.getAttr(maya_attr)
                if maya_value == current_value:
                    continue
                exec_context.log("%s (%s)=%r" % (maya_attr, type, maya_value))
                if type in ('double3', 'float3'):
                    to_apply[attribute] = Color(*(maya_value[0]))
                else:
                    to_apply[attribute] = maya_value

            for param, value in to_apply.items():
                setattr(self, param, value)

    def _get_plugin_of_type(self, exec_context, plugin_type_name, name_salt=''):
        vray = exec_context.get_vray()
        plugins = vray.utils.findByType(plugin_type_name)
        if not plugins:
            exec_context.log('No %s found, creating a new instance', plugin_type_name)
            plugin = vray.utils.create(plugin_type_name, 'vrak_'+name_salt+plugin_type_name.lower())
        else:
            plugin = plugins[0]
        return plugin
    
    def pre_cook(self, exec_context):
        plugin_type_name = self.__class__.__name__
        with exec_context.log_section('Apply Settings %r', plugin_type_name):
            plugin = self._get_plugin_of_type(exec_context, plugin_type_name)
            for k, v in self.get_params().items():
                if v is None or (isinstance(v, string_types) and not v):
                    continue
                plugin.set(k, v)
        return plugin


@VrayPluginFactory.register
class SettingsRenderChannels(_VraySettingEntity):
    unfiltered_fragment_method = Param(0)
    deep_merge_mode = BoolParam(False)
    deep_merge_coeff = Param(1)


@VrayPluginFactory.register
class SettingsOutput(_VraySettingEntity):

    MAYA_TRANSLATE = {
        'img_file': 'fileName',
        'img_width': 'width',
        'img_height': 'height',
        'img_dir': 'fileNamePrefix',
        'img_pixelAspect': 'pixelAspect',
        'img_separateAlpha': 'separateAlpha',
        'img_noAlpha': 'noAlpha',
        'img_dontSaveRgbChannel': 'dontSaveRgbChannel',
        'img_deepFile': 'deepFile',
        'img_rawFile': 'rawFile',
        'img_rawFileVFB': 'rawFileVFB',
        'anim_start': 'startFrame',
        'anim_end': 'endFrame',
        'anim_frame_padding': 'fileNamePadding',
        'anim_renumber_on': 'modifyExtension',
        'anim_renumber_start': 'startExtension',
        'anim_renumber_step': 'byExtension',
        'frames': 'animFrames',
        'relements_separate_rgba': 'relements_separateRGBA',
        'relements_divider': 'fileNameRenderElementSeparator',
    }

    img_width = Param(80)
    img_height = Param(80)
    img_pixelAspect = Param(1)
    img_file = Param("_tmp_vrak_render.png")
    img_dir = Param(os.path.join(get_user_disk(), "/images/"))
    img_file_needFrameNumber = Param(0)
    img_separateAlpha = Param(0)
    img_noAlpha = Param(0)
    img_dontSaveRgbChannel = Param(0)
    img_deepFile = Param(0)
    img_rawFile = Param(0)
    img_rawFileVFB = Param(1)
    anim_start = Param(1)
    anim_end = Param(1)
    anim_frame_padding = Param(4)
    anim_renumber_on = Param(0)
    anim_renumber_start = Param(0)
    anim_renumber_step = Param(1)
    anim_ren_frame_start = Param(0)
    frame_start = Param(1)
    frames_per_second = Param(1)
    frames = Param([1])
    rgn_left = Param(0)
    rgn_width = Param(80)
    rgn_top = Param(0)
    rgn_height = Param(80)
    bmp_width = Param(80)
    bmp_height = Param(80)
    r_left = Param(0)
    r_width = Param(80)
    r_top = Param(0)
    r_height = Param(80)
    relements_separateFolders = Param(0)
    relements_separate_rgba = Param(0)
    relements_divider = Param(".")
    film_offset_x = Param(0)
    film_offset_y = Param(0)

@VrayPluginFactory.register
class SettingsOptions(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'geom_displacement': 'globopt_geom_displacement',
        'geom_doHidden': 'globopt_geom_doHidden',
        'light_doLights': 'globopt_light_doLights',
        'light_doDefaultLights': 'globopt_light_doDefaultLights',
        'light_doHiddenLights': 'globopt_light_doHiddenLights',
        'light_doShadows': 'globopt_light_doShadows',
        'light_onlyGI': 'globopt_light_onlyGI',
        'light_disableSelfIllumination': 'globopt_light_disableSelfIllumination',
        'gi_dontRenderImage': 'globopt_gi_dontRenderImage',
        'mtl_reflectionRefraction': 'globopt_mtl_reflectionRefraction',
        'mtl_limitDepth': 'globopt_mtl_limitDepth',
        'mtl_maxDepth': 'globopt_mtl_maxDepth',
        'mtl_doMaps': 'globopt_mtl_doMaps',
        'mtl_filterMaps': 'globopt_mtl_filterMaps',
        'mtl_SSSEnabled': 'globopt_mtl_SSSEnabled',
        'mtl_transpMaxLevels': 'globopt_mtl_transpMaxLevels',
        'mtl_transpCutoff': 'globopt_mtl_transpCutoff',
        'mtl_override_on': 'globopt_mtl_override_on',
        'mtl_glossy': 'globopt_mtl_glossy',
        'geom_backfaceCull': 'globopt_geom_backfaceCull',
        'ray_bias': 'globopt_ray_bias',
        'misc_lowThreadPriority': 'sys_low_thread_priority',
        'gi_texFilteringMultiplier': 'gi_texFilteringMultiplier',
        'misc_abortOnMissingAsset': 'abortOnMissingAsset',
        'misc_transferAssets': 'transferAssets',
        'misc_useCachedAssets': 'useCachedAssets',
        'ray_max_intensity_on': 'globopt_ray_maxIntens_on',
        'ray_max_intensity': 'globopt_ray_maxIntens',
        'probabilistic_lights_on': 'globopt_probabilistic_lights_on',
        'num_probabilistic_lights': 'globopt_num_probabilistic_lights',
    }

    geom_displacement = Param(1)
    geom_doHidden = Param(1)
    light_doLights = Param(1)
    light_doDefaultLights = Param(1)
    light_doHiddenLights = Param(1)
    light_doShadows = Param(1)
    light_onlyGI = Param(0)
    light_disableSelfIllumination = Param(0)
    gi_dontRenderImage = Param(0)
    mtl_reflectionRefraction = Param(1)
    mtl_limitDepth = Param(0)
    mtl_maxDepth = Param(5)
    mtl_doMaps = Param(1)
    mtl_filterMaps = Param(1)
    mtl_SSSEnabled = Param(1)
    mtl_transpMaxLevels = Param(50)
    mtl_transpCutoff = Param(0.001)
    mtl_override_on = Param(0)
    mtl_glossy = Param(1)
    geom_backfaceCull = Param(0)
    ray_bias = Param(0)
    misc_lowThreadPriority = Param(0)
    gi_texFilteringMultiplier = Param(1)
    misc_abortOnMissingAsset = Param(0)
    misc_transferAssets = Param(0)
    misc_useCachedAssets = Param(1)
    ray_max_intensity_on = Param(1)
    ray_max_intensity = Param(20)
    probabilistic_lights_on = Param(1)
    num_probabilistic_lights = Param(8)


@VrayPluginFactory.register
class SettingsImageSampler(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'type': 'samplerType',
        'min_shade_rate': 'minShadeRate',
        'fixed_subdivs': 'fixedSubdivs',
        'dmc_minSubdivs': 'dmcMinSubdivs',
        'dmc_maxSubdivs': 'dmcMaxSubdivs',
        'dmc_threshold': 'dmcThreshold',
        'subdivision_minRate': 'subdivMinRate',
        'subdivision_maxRate': 'subdivMaxRate',
        'subdivision_jitter': 'subdivJitter',
        'subdivision_threshold': 'subdivThreshold',
        'subdivision_edges': 'subdivEdges',
        'subdivision_normals': 'subdivNormals',
        'subdivision_normals_threshold': 'subdivNormalsThreshold',
        'progressive_minSubdivs': 'progressiveMinSubdivs',
        'progressive_maxSubdivs': 'progressiveMaxSubdivs',
        'progressive_threshold': 'progressiveThreshold',
        'progressive_maxTime': 'progressiveMaxTime',
        'progressive_bundleSize': 'progressiveBundleSize',
        'progressive_showMask':'progressiveShowMask'
    }

    type = Param(1)
    min_shade_rate = Param(2)
    fixed_subdivs = Param(1)
    dmc_minSubdivs = Param(1)
    dmc_maxSubdivs = Param(4)
    dmc_threshold = Param(0.01)
    subdivision_minRate = Param(-1)
    subdivision_maxRate = Param(2)
    subdivision_jitter = Param(1)
    subdivision_threshold = Param(0.15)
    subdivision_edges = Param(1)
    subdivision_normals = Param(1)
    subdivision_normals_threshold = Param(0.1)
    progressive_minSubdivs=Param(1)
    progressive_maxSubdivs=Param(100)
    progressive_threshold=Param(0)
    progressive_maxTime=Param(1)
    progressive_bundleSize=Param(192)
    progressive_showMask=Param(0)


@VrayPluginFactory.register
class SettingsCamera(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'auto_fit': 'cam_autoFit',
        'curve': 'cam_curve',
        'dist': 'cam_dist',
        'fov': 'cam_fov',
        'height': 'cam_height',
        'image_planes': 'cam_image_planes',
        'type': 'cam_type',
    }

    auto_fit = BoolParam(True)
    curve = Param(1.0)
    dist = Param(2.0)
    fov = Param(-1.0)
    height = Param(400.0)
    image_planes = Param(None)
    type = Param(0)


@VrayPluginFactory.register
class SettingsCameraDof(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'anisotropy': 'cam_dofAnisotropy',
        'aperture': 'cam_dofAperture',
        'center_bias': 'cam_dofCenter_bias',
        'focal_dist': 'cam_dofFocal_dist',
        'on': 'cam_dofOn',
        'rotation': 'cam_dofRotation',
        'sides_num': 'cam_dofSides_num',
        'sides_on': 'cam_dofSides_on',
        'subdivs': 'cam_dofSubdivs',
    }

    anisotropy = Param(0.0)
    aperture = Param(5.0)
    center_bias = Param(0.0)
    focal_dist = Param(200.0)
    on = Param(False)
    rotation = Param(0.0)
    sides_num = Param(5)
    sides_on = Param(False)
    subdivs = Param(8)

@VrayPluginFactory.register
class SettingsMotionBlur(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'on': 'cam_mbOn',
        'geom_samples': 'cam_mbGeomSamples',
        'low_samples': 'cam_mbPrepassSamples',
        'duration': 'cam_mbDuration',
        'subdivs': 'cam_mbSubdivs',
        'bias': 'cam_mbBias',
        'shutter_efficiency': 'cam_mbShutterEfficiency',
        'interval_center': 'cam_mbIntervalCenter',
        'camera_motion_blur': 'cam_mbCameraMotionBlur',
    }

    on = Param(0)
    geom_samples = Param(2)
    low_samples = Param(1)

    duration = Param(1)
    subdivs = Param(8)
    bias = Param(0)
    shutter_efficiency = Param(1)
    interval_center = Param(0.5)
    camera_motion_blur = Param(1)
    
@VrayPluginFactory.register
class SettingsCaustics(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'auto_save': 'causticsAutoSave',
        'auto_save_file': 'causticsAutoSaveFile',
        'dont_delete': 'causticsDontDelete',
        'file': 'causticsFile',
        'max_density': 'causticsMaxDensity',
        'max_photons': 'causticsMaxPhotons',
        'mode': 'causticsMode',
        'multiplier': 'causticsMultiplier',
        'on': 'causticsOn',
        'search_distance': 'causticsSearchDistance',
        'show_calc_phase': 'showCalcPhase',
    }

    auto_save = Param(True)
    auto_save_file = Param('')
    dont_delete = Param(True)
    file = Param('')
    max_density = Param(0.0)
    max_photons = Param(30)
    mode = Param(0)
    multiplier = Param(1.0)
    on = Param(False)
    search_distance = Param(0.0)
    show_calc_phase = Param(None)

@VrayPluginFactory.register
class SettingsColorMapping(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'adaptation_only': 'cmap_adaptationOnly',
        'affect_background': 'cmap_affectBackground',
        'bright_mult': 'cmap_brightMult',
        'clamp_level': 'cmap_clampLevel',
        'clamp_output': 'cmap_clampOutput',
        'dark_mult': 'cmap_darkMult',
        'gamma': 'cmap_gamma',
        'linearWorkflow': 'cmap_linearWorkflow',
        'subpixel_mapping': 'cmap_subpixelMapping',
        'type': 'cmap_type',
    }

    adaptation_only = Param(0)
    affect_background = Param(1)
    bright_mult = Param(1.0)
    clamp_level = Param(1.0)
    clamp_output = Param(False)
    dark_mult = Param(1.0)
    exposure = Param(Color(1.000000, 1.000000, 1.000000))
    gamma = Param(1.0)
    linearWorkflow = Param(False)
    subpixel_mapping = Param(False)
    type = Param(0)

@VrayPluginFactory.register
class SettingsGI(_VraySettingEntity):
    MAYA_TRANSLATE = {
        'on': 'giOn',
        'refract_caustics': 'refractiveCaustics',
        'reflect_caustics': 'reflectiveCaustics',
        'saturation': 'saturation',
        'contrast': 'contrast',
        'contrast_base': 'contrastBase',
        'primary_engine': 'primaryEngine',
        'primary_multiplier': 'primaryMultiplier',
        'secondary_engine': 'secondaryEngine',
        'secondary_multiplier': 'secondaryMultiplier',
        'ray_distance_on': 'giRayDistOn',
        'ray_distance': 'giRayDist',
        'ao_on': 'aoOn',
        'ao_amount': 'aoAmount',
        'ao_radius': 'aoRadius',
        'ao_subdivs': 'aoSubdivs',
    }
    on = Param(0)
    refract_caustics = Param(1)
    reflect_caustics = Param(0)
    saturation = Param(1)
    contrast = Param(1)
    contrast_base = Param(0.5)
    primary_engine = Param(0)
    primary_multiplier = Param(1)
    secondary_engine = Param(2)
    secondary_multiplier = Param(1)
    ray_distance_on = Param(0)
    ray_distance = Param(100)
    ao_on = Param(0)
    ao_amount = Param(0.8)
    ao_radius = Param(10)
    ao_subdivs = Param(8)

@VrayPluginFactory.register
class SettingsIrradianceMap(_VraySettingEntity):
    min_rate = Param(-3)
    max_rate = Param(0)
    subdivs = Param(50)
    interp_samples = Param(20)
    calc_interp_samples = Param(10)
    interp_frames = Param(2)
    color_threshold = Param(0.3)
    normal_threshold = Param(0.1)
    distance_threshold = Param(0.1)
    detail_enhancement = Param(0)
    detail_radius = Param(60)
    detail_subdivs_mult = Param(0.3)
    detail_scale = Param(0)
    randomize_samples = Param(1)
    interpolation_mode = Param(1)
    lookup_mode = Param(3)
    mode = Param(0)
    dont_delete = Param(1)
    file = Param("")
    show_samples = Param(0)
    show_calc_phase = Param(1)
    show_direct_light = Param(0)
    multiple_views = Param(0)
    multipass = Param(1)
    check_sample_visibility = Param(0)
    auto_save = Param(1)
    auto_save_file = Param("")


@VrayPluginFactory.register
class SettingsDMCGI(_VraySettingEntity):
    depth = Param(3)
    subdivs = Param(8)


@VrayPluginFactory.register
class SettingsDMCSampler(_VraySettingEntity):
    adaptive_amount = Param(0.85000002384185791)
    adaptive_min_samples = Param(8)
    adaptive_threshold = Param(0.0099999997764825821)
    path_sampler_type = Param(2)
    subdivs_mult = Param(1.0)
    time_dependent = Param(0)
    use_local_subdivs = Param(1)
    random_seed = Param(0)

@VrayPluginFactory.register
class SettingsDefaultDisplacement(_VraySettingEntity):
    amount = Param(1.0)
    edgeLength = Param(4.0)
    maxSubdivs = Param(256)
    override_on = Param(1)
    relative = Param(1)
    tightBounds = Param(1)
    viewDependent = Param(1)

@VrayPluginFactory.register
class RenderChannelNodeID(_VraySettingEntity):
    name = Param('objectId')

@VrayPluginFactory.register
class RenderChannelRenderID(_VraySettingEntity):
    name = Param('renderId')

@VrayPluginFactory.register
class RenderChannelColor(_VraySettingEntity):
    name = Param('matId')
    consider_for_aa = Param(0)

    def pre_cook(self, exec_context):
        plugin = super(RenderChannelColor, self).pre_cook(exec_context)
        plugin.set('alias', 115)

@VrayPluginFactory.register
class RenderChannelCoverage(_VraySettingEntity):
    name = Param('coverage')

@VrayPluginFactory.register
class RenderChannelBumpNormals(_VraySettingEntity):
    name = Param("bumpnormals")
    filtering = Param(1)

@VrayPluginFactory.register
class RenderChannelNormals(_VraySettingEntity):
    name = Param("normals")
    filtering = Param(1)


@VrayPluginFactory.register
class RenderChannelZDepth(_VraySettingEntity):
    name = Param("zDepth")
    depth_from_camera = Param(1)
    depth_black = Param(0)
    depth_white = Param(1000)
    depth_clamp = Param(0)
    filtering = Param(1)


@VrayPluginFactory.register
class RenderChannelDenoiser(_VraySettingEntity):
    name = Param("denoiser")
    enableDeepOutput = BoolParam(True)
    strength = Param(1)
    radius = Param(10)
    use_gpu = BoolParam(1)
    generate_render_elements = BoolParam(True)


@VrayPluginFactory.register
class RenderChannelVelocity(_VraySettingEntity):
    name = Param("velocity")
    clamp_velocity = Param(0)
    max_velocity = Param(750)
    ignore_z = Param(1)
    filtering = Param(1)


@VrayPluginFactory.register
class SettingsLightCache(_VraySettingEntity):
    subdivs = Param(500)
    sample_size = Param(0.02)
    show_calc_phase = Param(0)
    use_for_glossy_rays = Param(0)
    retrace_enabled = Param(0)
    retrace_threshold = Param(1)


@VrayPluginFactory.register
class RenderChannelLights(UtilWithTargets):

    targets = Param('*')
    consider_for_aa = Param(1)
    diffuse = Param(True)
    specular = Param(False)
    raw = Param(False)
    
    def _create_light_select(self, vray, for_light, i, light_channel):
        name = 'VRAK_lightSelect_%s_%s'%(for_light.name(), light_channel)
        light_select = vray.utils.create('RenderChannelColor', name) # Todo: should we check it does not already exists?
        light_select.set('name', 'light_'+str(i)+'_'+light_channel)
        light_select.set("consider_for_aa", self.consider_for_aa)
        for_light.set(light_channel, [light_select])
        
    def post_cook(self, cook_context):
        vray = cook_context.get_vray()
        
        all_lights = self.get_nodes_from_pattern(cook_context, self.targets, '*Light|Light*|MayaLight*')
                
        for i, light in enumerate(sorted(all_lights, key=lambda x: x.name())):
            try:
                light.get("channels_diffuse")
            except:
                continue
            if self.diffuse:
                self._create_light_select(vray, light, i, 'channels_diffuse')
            
            if self.specular:
                self._create_light_select(vray, light, i, 'channels_specular')
                
            if self.raw:
                self._create_light_select(vray, light, i, 'channels_raw')


@VrayPluginFactory.register
class RenderChannelLightsFull(UtilWithTargets):
    """
    Create a pass for each light channel
    """

    available_modes = dict({
        1: 'direct_raw',
        2: 'direct_diff',
        3: 'direct_spec',
        4: 'full',
        6: 'indirect_diff',
        7: 'indirect_spec'
    })

    direct_raw = BoolParam(True)
    direct_diff = BoolParam(True)
    direct_spec = BoolParam(True)
    full = BoolParam(True)
    indirect_diff = BoolParam(True)
    indirect_spec = BoolParam(True)

    name = Param('Lights_Full')
    targets = Param('*')

    def post_cook(self, cook_context):
        """
        Create a RenderChannelLightSelect (render pass) plugin for each checked light channel
        and connect all lights to these channels
        """
        vray = cook_context.get_vray()

        all_lights = self.get_nodes_from_pattern(cook_context, self.targets, '*Light|Light*|MayaLight*')

        light_selects = []

        pass_name = str(self.name)
        for value, mode in self.available_modes.items():
            if not getattr(self, mode):
                continue
            name = 'VRAK_LightSelect_%s_%s' % (pass_name, mode)
            light_select = vray.utils.create('RenderChannelLightSelect', name)
            if light_select:
                light_select.set('name', '%s_%s' % (pass_name, mode))
                light_select.set('light_select_mode', value)
                light_selects.append(light_select)
            else:
                cook_context.log("Cannot create RenderChannelLightSelect %s" % name)

        # connect all lights to each channel
        for i, light in enumerate(sorted(all_lights, key=lambda x: x.name())):
            try:
                current_lights_selects = light.get("channels") or []
            except:  # cannot set channel on this light
                continue
            light.set("channels", current_lights_selects+light_selects)


@VrayPluginFactory.register
class EnsureRenderElements(_VraySettingEntity):
    
    specular = BoolParam(True)
    reflection = BoolParam(True)
    refraction = BoolParam(True)
    diffuse = BoolParam(True)
    shadow = BoolParam(True)
    raw_shadow = BoolParam(True)
    rawGI = BoolParam(True)
    selfIllum = BoolParam(True)
    rawLight = BoolParam(True)
    lighting = BoolParam(True)
    sampleRate = BoolParam(False)
    matte_shadow = BoolParam(True)
    GI = BoolParam(True)
    SSS = BoolParam(True)

    class Preset(object):
        def __init__(self, **kwargs):
            self.params = kwargs
        
        def __getitem__(self, name):
            return self.params[name]
        
        def __iter__(self):
            return iteritems(self.params)
                
    _CHANNEL_PRESETS = {
        'specular': Preset(
            name='specular',
            alias=106,
            color_mapping=1,
        ),
        'reflection': Preset(
            name='reflection',
            alias=102,
            color_mapping=1,
        ),
        'refraction': Preset(
            name='refraction',
            alias=103,
            color_mapping=1,
        ),        'diffuse': Preset(
            name='diffuse',
            alias=101,
        ),        
        'shadow': Preset(
            name='shadow',
            alias=105,
            color_mapping=1,
        ),        
        'selfIllum': Preset(
            name='selfIllum',
            alias=104,
            color_mapping=1,
        ),
        'raw_shadow': Preset(
            name='raw_shadow',
            alias=112,
            color_mapping=1,
        ),
        'rawGI': Preset(
            name='rawGI',
            alias=110,
            color_mapping=1,
        ),
        'rawLight': Preset(
            name='rawLight',
            alias=111,
            color_mapping=1,
        ),
        'matte_shadow': Preset(
            name='matte_shadow',
            alias=128,
            color_mapping=1,
        ),        
        'GI': Preset(
            name='GI',
            alias=108,
            color_mapping=1,
        ),        
        'SSS': Preset(
            name='SSS',
            alias=133,
            color_mapping=1,
        ),        
        'lighting': Preset(
            name='lighting',
            alias=107,
            color_mapping=1,
        ),
        'sampleRate': Preset(
            name='sampleRate',
            alias=132,
            enableDeepOutput=1,
            color_mapping=0,
        ),
    }
    
    def _get_render_channel_color_plugins(self, exec_context):
        vray = exec_context.get_vray()
        return vray.utils.findByType('RenderChannelColor')
        
    def _update_render_channel_color(self, exec_context, plugins, preset_name):
        preset = self._CHANNEL_PRESETS[preset_name]
        alias = preset['alias']
        
        to_update = None
        for plugin in plugins:
            if plugin.get('alias') == alias:
                to_update = plugin
                break
        if to_update is None:
            vray = exec_context.get_vray()
            to_update = vray.utils.create('RenderChannelColor', 'vrak_render_element_'+preset_name.title())
        
        for k, v in preset:
            to_update.set(k, v)
            
    def pre_cook(self, exec_context):
        with exec_context.log_section('Creating Render Elements for %r', self.eid):
            plugins = self._get_render_channel_color_plugins(exec_context)

            for k, v in self.get_params().items():
                if v:
                    self._update_render_channel_color(exec_context, plugins, k)


@VrayPluginFactory.register
class SettingsEnvironment(_VraySettingEntity):
    '''
    Use a VRAK.Color or a filepath in params.
    '''
    bg_tex=Param(AColor(0, 0, 0, 1))
    gi_tex=Param(AColor(0, 0, 0, 1))
    reflect_tex=Param(AColor(0, 0, 0, 1))
    refract_tex=Param(AColor(0, 0, 0, 1))

    def get_tex_bitmap(self, path, exec_context, pname):
        try:
            plugin = self._tex_bitmaps[path]
        except KeyError:
            pass
        else:
            return plugin
    
        vray = exec_context.get_vray()
        
        place_env = vray.utils.create('UVWGenEnvironment', 'vrak_ENV_PLACE_'+pname)
        plugin_params = dict(
            uvw_matrix=Matrix(Vector(0.3302792, -0.9438833, 0), Vector(0, 0, 1), Vector(-0.9438833, -0.3302792, 0)),
            mapping_type="spherical",
        )
        for k, v in plugin_params.items():
            place_env.set(k, v)
        
        bitmap_buffer = vray.utils.create('BitmapBuffer', 'vrak_ENV_BITMAPBUFF_'+pname)
        plugin_params = dict(
            filter_type=0,
            filter_blur=1,
            color_space=0,
            gamma=1,
            maya_compatible=1,
            allow_negative_colors=1,
            file=path,
            load_file=1,
            ifl_start_frame=0,
            ifl_playback_rate=1,
            ifl_end_condition=0,
        )
        for k, v in plugin_params.items():
            bitmap_buffer.set(k, v)

        plugin = vray.utils.create('TexBitmap', 'vrak_ENV_TEXBITMAP_'+pname)
        plugin_params = dict(
            compatibility_with=1,
            alpha_from_intensity=0,
            invert=0,
            color_mult=AColor(1, 1, 1, 1),
            color_offset=AColor(0, 0, 0, 1),
            alpha_mult=1,
            alpha_offset=0,
            nouvw_color=AColor(0.5, 0.5, 0.5, 1),
            uvwgen=place_env,
            bitmap=bitmap_buffer,
        )
        for k, v in plugin_params.items():
            plugin.set(k, v)

        self._tex_bitmaps[path] = plugin            
        return plugin 
        
    def pre_cook(self, exec_context):
        self._tex_bitmaps = {}
        
        plugin_type_name = self.__class__.__name__
        with exec_context.log_section('Creating %r', plugin_type_name):
            plugin = self._get_plugin_of_type(exec_context, plugin_type_name)
            
            bg = self.bg_tex
            try:
                bg = bg.to_vray()
            except:
                bg = self.get_tex_bitmap(bg, exec_context, 'bg')
            plugin.set('bg_tex', bg)

            gi = self.gi_tex
            try:
                gi = gi.to_vray()
            except:
                gi = self.get_tex_bitmap(gi, exec_context, 'gi')
            plugin.set('gi_tex', gi)

            reflect = self.reflect_tex
            try:
                reflect = reflect.to_vray()
            except:
                reflect = self.get_tex_bitmap(reflect, exec_context, 'reflect')
            plugin.set('reflect_tex', reflect)

            refract = self.refract_tex
            try:
                refract = refract.to_vray()
            except:
                refract = self.get_tex_bitmap(refract, exec_context, 'refract')
            plugin.set('refract_tex', refract)

        return plugin
