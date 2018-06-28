'''



'''


from .scene import Scene
from . import values
from . import plugins


def load_plugin(vray, scene, plugin):

    try:
        return scene[plugin.name()]
    except KeyError:
        pass
    else:
        raise Exception('A Plugin %r already exists in this pyvrscene'%(plugin.name(),))
    
    # This registers o in self._objects
    PluginClass = plugins.get_class_from_vray_plugin_type_name(plugin.type())
    pyplugin = PluginClass(plugin.name())
    scene.add_plugin(pyplugin)
    
    def translate_param(pyplugin, name, value, value_index=None):
        if isinstance(value, vray.plugin.Plugin):
            to_plugin = pyplugin.scene().plugin(value.name())
            if to_plugin is None:
                to_plugin = load_plugin(vray, pyplugin.scene(), value)
            value = values.PluginRef(pyplugin, name, value_index, to_plugin)
        elif isinstance(value, vray.pluginoutput.PluginOutput):
            to_plugin = pyplugin.scene().plugin(value.plugin.name())
            if to_plugin is None:
                to_plugin = load_plugin(vray, pyplugin.scene(), value.plugin)
            value = values.PluginRef(pyplugin, name, value_index, to_plugin, value.param)
        elif isinstance(value, list):
            value = [ translate_param(pyplugin, name, v, i) for i, v in enumerate(value) ]
        return value
    
    # for debug, when some plugin crash vray on plugin.params(getValues=True)
    param_names = plugin.params(getValues=False, onlyExisting=False)
    for name in param_names:
        if name in []:#('hue_types', 'saturation_types', 'value_types'):
            print('--> %s.%s'%(plugin.name(), name))
            print('!!!!!!!!!!!!!!!!!!!!! GET VALUE SKIPED TO AVOID CRASH !!!!!!!!!!!!!!!!!!!!!')
            continue
        if name == 'positions':
            print('\n\n\n\n\n')
            print(plugin.name(), 'positions:', plugin.get(name))
            print(plugin.name(), 'raw', vray.pluginmodifier._getParam(plugin._name, 'positions'))
            
        pyplugin.set(name, translate_param(pyplugin, name, plugin.get(name)))

    return pyplugin
