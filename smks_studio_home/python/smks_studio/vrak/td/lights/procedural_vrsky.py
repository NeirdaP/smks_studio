'''
SunLight VRaySunShape1 {
  transform=Transform(Matrix(Vector(0.9956424, 6.938893e-018, -0.09325297), Vector(-0.03787204, 0.9138191, -0.4043518), Vector(0.08521634, 0.4061214, 0.909837)), Vector(0.8521635349908353, 4.061214542797878, 9.098370939184607));
  target_transform=Transform(Matrix(Vector(0.9999999, 0, 0), Vector(0, 0.9999999, 0), Vector(0, 0, 0.9999999)), Vector(0, 0, 0));
  turbidity=2.5;
  ozone=0.35;
  intensity_multiplier=0.01;
  size_multiplier=1;
  filter_color=Color(1, 1, 1);
  ground_albedo=Color(0.5, 0.5, 0.5);
  blend_angle=5.739171;
  horizon_offset=0;
  up_vector=Vector(0, 1, 0);
  invisible=0;
  horiz_illum=25000;
  sky_model=3;
  shadows=1;
  atmos_shadows=1;
  shadowBias=0.02;
  shadow_subdivs=8;
  shadow_color_tex=AColor(0, 0, 0, 1);
  photon_radius=50;
  photonSubdivs=500;
  causticSubdivs=1000;
  diffuseMult=1;
  causticMult=1;
  enabled=1;
  affectDiffuse=1;
  affectSpecular=1;
  diffuse_contribution=1;
  specular_contribution=1;
  channels=List(
  );
  channels_raw=List(
  );
  channels_diffuse=List(
  );
  channels_specular=List(
  );
}
SettingsEnvironment vraySettingsEnvironment {
  bg_tex=VRaySky1;
  gi_tex=VRaySky1;
  reflect_tex=VRaySky1;
  refract_tex=VRaySky1;
  num_environment_objects=0;
}
TexSky VRaySky1 {
  turbidity=2.5;
  ozone=0.35;
  intensity_multiplier=1;
  size_multiplier=1;
  filter_color=Color(1, 1, 1);
  ground_albedo=Color(0.5, 0.5, 0.5);
  blend_angle=5.739171;
  horizon_offset=0;
  horiz_illum=25000;
  sky_model=3;
  sun=VRaySunShape1;
  sun_dir_only=0;
}

'''
import fnmatch
import hashlib
import random
import json

from slop.app.input import Input

from vrak.entities._base_entities import Geom, Light, Shader, Util
from vrak.entities._base_entities import Param, ChoiceParam, BoolParam

from vrak.entities.vrak_entities.factory import VRAKToolsFactory
from vrak.entities.value_types import AColor, Color, Transform, Matrix, Vector


class VRAKSky(Geom):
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

        # sky = None
        #
        # skies = cook_context.get_vray().utils.findByType('TexSky')
        # if len(skies) > 0:
        #     sky = skies[0]
        #
        # if not sky:
        sky = cook_context.get_vray().utils.create('TexSky', self.eid+'__VRAKSky')
        sky.set('sun', sun)
        cook_context.log('Create sky %s connected to sun %s'%(sun, sky))
        for name, value in self.iter_params():
            if 'bg_visibility' not in name:
                try:
                    value = value.to_vray()
                except AttributeError:
                    pass
                cook_context.debug_log('setting %s: %r', name, value)
                sky.set(name, value)

        env = None
        envs = cook_context.get_vray().utils.findByType('SettingsEnvironment')

        if len(envs) > 0:
            env = envs[0]
        else:
            env = cook_context.get_vray().utils.create('SettingsEnvironment', self.eid+'__VRAKEnv')

        if env:
            cook_context.log('Setting environment...')
            if self.bg_visibility is True:
                env.set('bg_tex', sky)
            env.set('gi_tex', sky)
            env.set('reflect_tex', sky)
            env.set('refract_tex', sky)