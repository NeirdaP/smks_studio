'''


'''

from ..factory import VRAKEnvironmentFactory   # for sub imports
from ..._base_entities import Settings, Param  # for sub imports

class Environment(Settings):
    
    def get_or_create_environment(self, exec_context):
        vray = exec_context.get_vray()
        env_plugins = vray.utils.findByType('SettingsEnvironment')
        if not env_plugins:
            name = 'VRAK_SettingsEnvironment'
            exec_context.log('Creating SettingEnvironment %r'%(name,))
            env_plugin = vray.utils.create('SettingsEnvironment', name)
            return env_plugin

        exec_context.log('Using existsing SettingEnvironment %r'%(env_plugins[0],))
        return env_plugins[0]