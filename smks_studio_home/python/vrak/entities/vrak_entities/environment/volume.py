

'''

SettingsEnvironment vraySettingsEnvironment {
  bg_tex=AColor(0, 0, 0, 1);
  environment_volume=VRayEnvironmentFog1;
  num_environment_objects=0;
}

EnvironmentFog VRayEnvironmentFog1 {
  gizmos=List(
  );
  color=Color(0.85, 0.85, 0.85);
  emission=Color(0, 0, 0);
  emission_mult=1;
  distance=100;
  density=1;
  subdivs=8;
  height=100;
  yup=1;
  deep_output=0;
  ior=1;
  fade_out_mode=0;
  fade_out_radius=0;
  per_object_fade_out_radius=0;
  scatter_gi=0;
  scatter_bounces=1;
  simplify_gi=0;
  step_size=1;
  max_steps=1000;
  tex_samples=4;
  cutoff_threshold=0.001;
  light_mode=1;
  affect_background=1;
  affect_reflections=1;
  affect_refractions=1;
  affect_shadows=1;
  affect_gi=1;
  affect_camera=1;
}
'''



from ._base import Environment, Param, VRAKEnvironmentFactory
from ...value_types import AColor, Color, Transform, Matrix, Vector

@VRAKEnvironmentFactory.register
class EnvironmentVolume(Environment):
    #Add params by Max ;) <3
    
    ENABLED = Param(True)

    color = Param(Color(0.85, 0.85, 0.85))
    emission = Param(Color(0, 0, 0))
    emission_mult = Param(1.0)
    distance = Param(100)
    density = Param(1)
    subdivs = Param(8)
    height = Param(100)
    #->yup=1;
    #->deep_output=0;
    #->ior=1;
    #->fade_out_mode=0;
    #->fade_out_radius=0;
    #->per_object_fade_out_radius=0;
    scatter_gi = Param(True)
    scatter_bounces = Param(1)
    #->simplify_gi=0;
    step_size = Param(1)
    #->max_steps=1000;
    #->tex_samples=4;
    #->cutoff_threshold=0.001;
    #->light_mode=1;
    affect_background = Param(1)
    affect_reflections = Param(1)
    affect_refractions = Param(1)
    affect_shadows = Param(1)
    affect_gi = Param(1)
    affect_camera = Param(1)

    def create_env_volume(self, exec_context, env_plugin):
        vray = exec_context.get_vray()
        name = 'VRAK_Fog_'+self.eid.replace('/', '_')
        
        exec_context.log('Creating Env Volume: %r'%(name))

        volume_plugin = vray.utils.create('EnvironmentFog', name)
        
        return volume_plugin
    
    def configure_volume(self, exec_context, volume_plugin):

        volume_plugin.set('color', self.color.to_vray())
        volume_plugin.set('emission', self.emission.to_vray())
        volume_plugin.set('emission_mult', self.emission_mult)
        volume_plugin.set('distance', self.distance)
        volume_plugin.set('density', self.density)
        volume_plugin.set('subdivs', self.subdivs)
        volume_plugin.set('height', self.height)
        
        volume_plugin.set('yup', 1)
        volume_plugin.set('deep_output', False)
        volume_plugin.set('ior', 1)
        volume_plugin.set('fade_out_mode', 0)
        volume_plugin.set('fade_out_radius', 0)
        volume_plugin.set('per_object_fade_out_radius', 0)
        
        volume_plugin.set('scatter_gi', self.scatter_gi)
        volume_plugin.set('scatter_bounces', self.scatter_bounces)
        
        volume_plugin.set('simplify_gi', 0)
        
        volume_plugin.set('step_size', self.step_size)
    
        volume_plugin.set('max_steps', 1000)
        volume_plugin.set('tex_samples', 4)
        volume_plugin.set('cutoff_threshold', 0.001)
        volume_plugin.set('light_mode', 1)
        volume_plugin.set('affect_background', self.affect_background)
        volume_plugin.set('affect_reflections', self.affect_reflections)
        volume_plugin.set('affect_refractions', self.affect_refractions)
        volume_plugin.set('affect_shadows', self.affect_shadows)
        volume_plugin.set('affect_gi', self.affect_gi)
        volume_plugin.set('affect_camera', self.affect_camera)

        
    def cook(self, exec_context):
        
        env_plugin = self.get_or_create_environment(exec_context)
        
        volume_plugin = env_plugin.get('environment_volume')
        if self.ENABLED:
            if volume_plugin is not None:
                exec_context.log('Env Volume exists: %r'%(volume_plugin.name()))
                self.configure_volume(exec_context, volume_plugin)
                
            else:
                volume_plugin = self.create_env_volume(exec_context, env_plugin)
                self.configure_volume(exec_context, volume_plugin)
                env_plugin.set('environment_volume', [volume_plugin])

        else:
            if volume_plugin is not None:
                exec_context.log('Env Volume exists, disabling it.')
                #volume_plugin.set('density', 0)
                #volume_plugin.set('max_steps', 0)
                env_plugin.set('environment_volume', [])
            
            else:
                exec_context.log('No Env Volume exists. Nothing to do.')
            
            
            
            