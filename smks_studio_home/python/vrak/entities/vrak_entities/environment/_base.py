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
            env_plugin = vray.utils.create('SettingsEnvironment', name)
            return env_plugin

        return env_plugins[0]
