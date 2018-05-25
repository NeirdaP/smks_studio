'''



'''


import os

from vrak.entities._base_entities import Util, Param, BoolParam, Render

from .factories import SmksVrakEntityFactory


@SmksVrakEntityFactory.register
class SceneList(Util):
    
    def cook(self, cook_context):
        
        plugins = cook_context.get_vray().utils.findByType('*')
        with cook_context.log_section('SCENE LIST BY TYPE(%i plugins)', len(plugins)):
            typed_plugins = sorted([ (p.type(), p) for p in plugins ])
            last_type = None
            for plugin_type, plugin in typed_plugins:
                if last_type != plugin_type:
                    cook_context.log('#--- '+plugin_type)
                    last_type = plugin_type
                cook_context.log('   '+plugin.name())
        
        plugins = cook_context.get_vray().utils.findByName('*')
        with cook_context.log_section('SCENE LIST BY NAME(%i plugins)', len(plugins)):
            for plugin in plugins:
                cook_context.log('   %s (%s)', plugin.name(), plugin.type())
        
