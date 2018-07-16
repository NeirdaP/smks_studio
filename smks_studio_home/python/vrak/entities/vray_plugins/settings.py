'''


'''


from .._base_entities import Settings, Util, Param, BoolParam
from .factory import VrayPluginFactory

from ..value_types import AColor, Color, Matrix, Vector

class _VraySettingEntity(Settings):
    
    def _get_plugin_of_type(self, exec_context, plugin_type_name, name_salt=''):
        vray = exec_context.get_vray()
        plugins = vray.utils.findByType(plugin_type_name)
        if not plugins:
            exec_context.log('No %s found, creating a new instance', plugin_type_name)
            plugin = vray.utils.create(plugin_type_name, 'vrak_'+name_salt+plugin_type_name.lower())
        else:
            plugin = plugins[0]
            exec_context.log('Plugin found, using %r', plugin.name())
        return plugin
    
    def pre_cook(self, exec_context):
        plugin_type_name = self.__class__.__name__
        with exec_context.log_section('Apply Settings %r', plugin_type_name):
            plugin = self._get_plugin_of_type(exec_context, plugin_type_name)
            for k, v in self.get_params().iteritems():
                plugin.set(k, v)
        return plugin

@VrayPluginFactory.register
class SettingsRenderChannels(_VraySettingEntity):
    unfiltered_fragment_method = Param(0)
    deep_merge_mode = BoolParam(False)
    deep_merge_coeff = Param(1)

@VrayPluginFactory.register
class SettingsOutput(_VraySettingEntity):
    img_width = Param(80)
    img_height = Param(80)
    img_pixelAspect = Param(1)
    img_file = Param("_tmp_vrak_render.png")
    img_dir = Param("E:/images/")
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
    #Added by Max
    #mtl_SSSEnabled gives the ability to enable or disable sss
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
    type = Param(1)
    min_shade_rate = Param(2)
    fixed_subdivs = Param(1)
    dmc_minSubdivs = Param(1)
    dmc_maxSubdivs = Param(4)
    dmc_threshold = Param(0.01)
    #dmc_show_samples = Param(0)
    subdivision_minRate = Param(-1)
    subdivision_maxRate = Param(2)
    subdivision_jitter = Param(1)
    subdivision_threshold = Param(0.15)
    subdivision_edges = Param(1)
    subdivision_normals = Param(1)
    subdivision_normals_threshold = Param(0.1)
    #subdivision_show_samples = Param(0)
    progressive_minSubdivs=Param(1)
    progressive_maxSubdivs=Param(100)
    progressive_threshold=Param(0)
    progressive_maxTime=Param(1)
    progressive_bundleSize=Param(128)
    progressive_showMask=0


@VrayPluginFactory.register
class SettingsCamera(_VraySettingEntity):
    auto_fit = BoolParam(True)
    curve = Param(1.0)
    dist = Param(2.0)
    dont_affect_settings = Param(None)
    fov = Param(-1.0)
    height = Param(400.0)
    image_planes = Param(None)
    type = Param(0)

@VrayPluginFactory.register
class SettingsCameraDof(_VraySettingEntity):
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
    #Max modif : add moblur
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

'''
Added 05.04.16
SettingsDMCSampler vraySettingsDMCSampler {
  time_dependent=0;
  adaptive_amount=0.85;
  adaptive_threshold=0.01;
  adaptive_min_samples=16;
  subdivs_mult=1;
  div_shade_subdivs=1;
  random_seed=0;
  use_local_subdivs=0;
}
'''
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
#    filter_type = Param(1)
#    filter_samples = Param(5)
#    filter_size = Param(0.06)
#    prefilter = Param(0)
#    prefilter_samples = Param(10)
#    depth = Param(100)
    show_calc_phase = Param(0)
#    store_direct_light = Param(1)
#    world_scale = Param(0)
#    mode = Param(0)
#    file = Param("")
#    dont_delete = Param(1)
#    auto_save = Param(1)
#    auto_save_file = Param("")
#    num_passes = Param(8)
    use_for_glossy_rays = Param(0)
#    adaptive_sampling = Param(0)
#    multiple_views = Param(0)
    retrace_enabled = Param(0)
    retrace_threshold = Param(1)

@VrayPluginFactory.register
class RenderChannelLights(Util):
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
        
        light_type_patterns = ('Light*', 'SunLight', 'MayaLight*')
        all_lights = sum([ vray.utils.findByType(LT) for LT in light_type_patterns ], []) 
                
        for i, light in enumerate(all_lights):
            if self.diffuse:
                self._create_light_select(vray, light, i, 'channels_diffuse')
            
            if self.specular:
                self._create_light_select(vray, light, i, 'channels_specular')
                
            if self.raw:
                self._create_light_select(vray, light, i, 'channels_raw')
                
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
    matte_shadow = BoolParam(True)
    GI = BoolParam(True)
    SSS = BoolParam(True)

    class Preset(object):
        def __init__(self, **kwargs):
            self.params = kwargs
        
        def __getitem__(self, name):
            return self.params[name]
        
        def __iter__(self):
            return self.params.iteritems()
                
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
        
            if self.specular:
                exec_context.log(' + %s', 'specular')
                self._update_render_channel_color(exec_context, plugins, 'specular')
    
            if self.reflection:
                exec_context.log(' + %s', 'reflection')
                self._update_render_channel_color(exec_context, plugins, 'reflection')
    
            if self.diffuse:
                exec_context.log(' + %s', 'diffuse')
                self._update_render_channel_color(exec_context, plugins, 'diffuse')
    
            if self.shadow:
                exec_context.log(' + %s', 'shadow')
                self._update_render_channel_color(exec_context, plugins, 'shadow')
    
            if self.raw_shadow:
                exec_context.log(' + %s', 'raw_shadow')
                self._update_render_channel_color(exec_context, plugins, 'raw_shadow')
    
            if self.matte_shadow:
                exec_context.log(' + %s', 'matte_shadow')
                self._update_render_channel_color(exec_context, plugins, 'matte_shadow')
    
            if self.GI:
                exec_context.log(' + %s', 'GI')
                self._update_render_channel_color(exec_context, plugins, 'GI')
    
            if self.SSS:
                exec_context.log(' + %s', 'SSS')
                self._update_render_channel_color(exec_context, plugins, 'SSS')

            if self.selfIllum:
                exec_context.log(' + %s', 'selfIllum')
                self._update_render_channel_color(exec_context, plugins, 'selfIllum')

            if self.rawGI:
                exec_context.log(' + %s', 'rawGI')
                self._update_render_channel_color(exec_context, plugins, 'rawGI')

            if self.rawLight:
                exec_context.log(' + %s', 'rawLight')
                self._update_render_channel_color(exec_context, plugins, 'rawLight')

            if self.refraction:
                exec_context.log(' + %s', 'refraction')
                self._update_render_channel_color(exec_context, plugins, 'refraction')

            if self.lighting:
                exec_context.log(' + %s', 'lighting')
                self._update_render_channel_color(exec_context, plugins, 'lighting')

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
            exec_context.log('Using existing TexBitmap %r', plugin.name())
            return plugin
    
        vray = exec_context.get_vray()
        
        place_env = vray.utils.create('UVWGenEnvironment', 'vrak_ENV_PLACE_'+pname)
        exec_context.log('Creating UVWGenEnvironment %r', place_env.name())
        plugin_params = dict(
            uvw_matrix=Matrix(Vector(0.3302792, -0.9438833, 0), Vector(0, 0, 1), Vector(-0.9438833, -0.3302792, 0)),
            mapping_type="spherical",
        )
        for k, v in plugin_params.iteritems():
            place_env.set(k, v)
        
        bitmap_buffer = vray.utils.create('BitmapBuffer', 'vrak_ENV_BITMAPBUFF_'+pname)
        exec_context.log('Creating Bitmap Buffer %r', bitmap_buffer.name())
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
        for k, v in plugin_params.iteritems():
            bitmap_buffer.set(k, v)

        plugin = vray.utils.create('TexBitmap', 'vrak_ENV_TEXBITMAP_'+pname)
        exec_context.log('Creating TexBitmap %r', plugin.name())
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
        for k, v in plugin_params.iteritems():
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
            exec_context.log('Using bg_tex %s', bg)

            gi = self.gi_tex
            try:
                gi = gi.to_vray()
            except:
                gi = self.get_tex_bitmap(gi, exec_context, 'gi')
            plugin.set('gi_tex', gi)
            exec_context.log('Using gi_tex %s', gi)
            
            reflect = self.reflect_tex
            try:
                reflect = reflect.to_vray()
            except:
                reflect = self.get_tex_bitmap(reflect, exec_context, 'reflect')
            plugin.set('reflect_tex', reflect)
            exec_context.log('Using reflect_tex %s', reflect)
            
            refract = self.refract_tex
            try:
                refract = refract.to_vray()
            except:
                refract = self.get_tex_bitmap(refract, exec_context, 'refract')
            plugin.set('refract_tex', refract)
            exec_context.log('Using refract_tex %s', refract)

        return plugin
