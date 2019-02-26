from ..._base_entities import Shader


class VrayShadingNetwork(Shader):
    '''
    This class is a useful base to implement a Shader entity that creates
    a bunch of vray plugins on demand.
    
    Subclass must re-define the class attribute _PLUGINS and implement
    the _create_plugins(self, render_context) method.
    
    NB: when filling the _PLUGINS class attribute, remind that the 'material' and 'texture'
    plugins will be returned by the get_material_plugin() and get_texture_plugin() respectively.
    Those method will be called by other entities (ShaderAssign, ExtraTex, ...)
    If you need a different behavior, you can re-implement those methods.
    
    NOTES:
        In _create_plugins you will use:
        To access the vray modules:
            vray = render_context.get_vray()
            
        To create on of the plugins defined in the _PLLUGINS class attribute:
            my_plugin = self._create(vray, plugin_name, param1='Toto', param2='tata')
        
        To use one of the created plugins as the value of another plugin param:
            self._create(vray, other_plugin_name, brdf=my_plugin)
        
        To user an output of a plugin as param value:
            self._create(vray, other_plugin_name, opacity=my_plugin.output('intensity')
            
        To get the output of a plugin created outside of this network you can do:
            output = vray.utils.PluginOutput('TEXTURE_si', 'facing_ratio')
    '''
    
    _PLUGINS = {} # a map of {name: plugin_type} for each plugin to create
    
    def __init__(self, eid, **param_values):
        super(VrayShadingNetwork, self).__init__(eid, **param_values)
        # A common prefix for all plugins created by this entity:
        self._plugin_prefix = self.eid.replace('/', '_')
        try:
            self._plugin_prefix = str(self._plugin_prefix)
        except:
            raise Exception('THE ENTITY %r cant have its eid converted to string ?!? (unicode anyone?)')
        
        # The created plugins:
        self._plugins = {} 
    
    def pre_cook(self, cook_context):
        self._plugins.clear()

    def _plugin_info(self, name):
        plugin_type = self._PLUGINS[name]
        return plugin_type, self._plugin_prefix+'__'+name+'@'+plugin_type

    def _create(self, vray, name, **params):
        plugin_type, full_name = self._plugin_info(name)
        plugin = vray.utils.create(plugin_type, full_name)
        self._plugins[name] = plugin
        for name, value in params.items():
            plugin.set(name, value)
        return plugin

    def _create_plugins(self, render_context):
        raise NotImplementedError()

    def _get_plugin(self, cook_context, name):
        if not self._plugins:
            self._create_plugins(cook_context)
        try:
            plugin = self._plugins[name]
        except KeyError:
            raise KeyError('Unknown plugin %r in %r' % (name, self.eid))
        return plugin

    def get_material_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'material')

    def get_texture_plugin(self, cook_context):
        return self._get_plugin(cook_context, 'texture')
