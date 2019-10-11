'''

RenderChannelColor vrayRE_Atmospheric_Effects {
  name="atmosphere";
  alias=100;
  color_mapping=1;
}

'''


from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory

class RenderChannelAtmosphere(Util):
    name = Param('atmosphere')
    alias = 100
    color_mapping = Param(1)

    def get_report(self, app):
        report = super(RenderChannelAtmosphere, self).get_report(app)
        report += '<br>'.join((
            'Assigns an object id to some (vray) Nodes or their connected material.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            'If the <b>object_id</b> parameter is "AUTO", the ID is generated from the node name. If not, it must be an int.',
            'If the <b>object_id</b> parameter is an int and the <b>auto_increment</b> parameter is not False, the id will be '
            'incremented for each node.'
            '',
            'If the <b>set_material_id</b> parameter is not False, the id is set on the material instead of the node. (And the '
            'material name is used to generate "AUTO" ids).'
        ))
        return report

    def pre_cook(self, cook_context):
        matId_element = cook_context.get_vray().utils.create('RenderChannelColor', 'vrak_Atmospheric_Effects')
        matId_element.set('name', self.name)
        matId_element.set('alias', 100)
        matId_element.set('color_mapping', self.color_mapping)

class TD_SettingsOptions(Util):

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
    probabilistic_vol_on = Param(0)
    probabilistic_vol_samples = Param(20)
    probabilistic_vol_gi_samples = Param(3)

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
        plugin_type_name = self.__class__.__name__.split('TD_')[-1]
        with exec_context.log_section('Apply Settings %r', plugin_type_name):
            plugin = self._get_plugin_of_type(exec_context, plugin_type_name)
            for k, v in self.get_params().iteritems():
                plugin.set(k, v)
        return plugin

class TD_SettingsLightCache(Util):
    subdivs = Param(500)
    sample_size = Param(0.02)
    filter_type = Param(1)
    filter_samples = Param(5)
    filter_size = Param(0.06)
    prefilter = Param(0)
    prefilter_samples = Param(10)
    depth = Param(100)
    show_calc_phase = Param(0)
    store_direct_light = Param(1)
    world_scale = Param(0)
    mode = Param(0)
    file = Param("")
    dont_delete = Param(1)
    auto_save = Param(1)
    auto_save_file = Param("")
    num_passes = Param(8)
    use_for_glossy_rays = Param(0)
    adaptive_sampling = Param(0)
    multiple_views = Param(0)
    retrace_enabled = Param(0)
    retrace_threshold = Param(1)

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
        plugin_type_name = self.__class__.__name__.split('TD_')[-1]
        with exec_context.log_section('Apply Settings %r', plugin_type_name):
            plugin = self._get_plugin_of_type(exec_context, plugin_type_name)
            for k, v in self.get_params().iteritems():
                plugin.set(k, v)
        return plugin


class TD_RenderChannelLights(Util):
    exclude_lights = Param(None)
    consider_for_aa = Param(1)
    diffuse = Param(True)
    specular = Param(False)
    raw = Param(False)

    def _create_light_select(self, vray, for_light, i, light_channel):
        name = 'VRAK_lightSelect_%s_%s' % (for_light.name(), light_channel)
        light_select = vray.utils.create('RenderChannelColor',
                                         name)  # Todo: should we check it does not already exists?
        light_select.set('name', str(for_light.name().replace('@','_')) + '_' + light_channel.split('_')[-1])
        light_select.set("consider_for_aa", self.consider_for_aa)
        for_light.set(light_channel, [light_select])

    def post_cook(self, cook_context):
        vray = cook_context.get_vray()

        light_type_patterns = ('Light*', 'SunLight', 'MayaLight*')
        all_lights = sum([vray.utils.findByType(LT) for LT in light_type_patterns], [])

        exclude_lights = self.exclude_lights
        if exclude_lights:
            exclude_lights = exclude_lights.split(' ')
        if isinstance(exclude_lights, basestring):
            exclude_lights = [exclude_lights,]
        cook_context.debug_log('Exclude light list: %r' % (exclude_lights,))

        for i, light in enumerate(all_lights):
            cook_context.debug_log('Working on light %s' % (light.name(),))
            if exclude_lights:
                if any(fnmatch.fnmatch(light.name(), str(x)) for x in exclude_lights):
                    cook_context.debug_log('Skipping light %s'%(light.name(),))
                    continue

            if self.diffuse:
                self._create_light_select(vray, light, i, 'channels_diffuse')

            if self.specular:
                self._create_light_select(vray, light, i, 'channels_specular')

            if self.raw:
                self._create_light_select(vray, light, i, 'channels_raw')
