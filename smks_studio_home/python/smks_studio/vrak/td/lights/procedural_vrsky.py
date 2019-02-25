from vrak.entities._base_entities import Light
from vrak.entities._base_entities import Param, BoolParam
from vrak.entities.value_types import Color


class VRAKSky(Light):

    turbidity = Param(2.5)
    ozone = Param(0.35)
    intensity_multiplier = Param(1)
    size_multiplier = Param(1)
    filter_color = Param(Color(1, 1, 1))
    ground_albedo = Param(Color(0.5, 0.5, 0.5))
    blend_angle = Param(5.739171)
    horizon_offset = Param(0)
    horiz_illum = Param(25000)
    sky_model = Param(3)
    sun_dir_only = Param(0)
    bg_visibility = BoolParam(True)

    def get_report(self, app):
        report = super(VRAKSky, self).get_report(app)
        report += '<br>'.join((
            'VraySky.',
            '',
            'The <b>targets</b> parameter accepts a space separated list of node name patterns and @selector references.',
            '',
            '.'
        ))
        return report

    def post_cook(self, cook_context):

        sun = None
        suns = cook_context.get_vray().utils.findByType('SunLight')

        for plugin in suns:
            if plugin.get('enabled') == 1:
                sun = plugin

        sky = cook_context.get_vray().utils.create('TexSky', self.eid+'__VRAKSky')
        sky.set('sun', sun)
        cook_context.log('Create sky %s connected to sun %s' % (sun, sky))
        for name, value in self.iter_params():
            if 'bg_visibility' not in name:
                try:
                    value = value.to_vray()
                except AttributeError:
                    pass
                cook_context.debug_log('setting %s: %r', name, value)
                sky.set(name, value)

        envs = cook_context.get_vray().utils.findByType('SettingsEnvironment')
        if len(envs) > 0:
            env = envs[0]
        else:
            env = cook_context.get_vray().utils.create('SettingsEnvironment', self.eid+'__VRAKEnv')

        if env:
            cook_context.log('Setting environment...')
            if self.bg_visibility:
                env.set('bg_tex', sky)
            env.set('gi_tex', sky)
            env.set('reflect_tex', sky)
            env.set('refract_tex', sky)
