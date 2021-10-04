from six import string_types as basestring

from .values import PluginRef


class _VrayPluginWrapper(object):

    # When presenting param in GUI, we group/filter them
    # based on "Interest Level": 0 = interesting, 2 = obscure
    # Subclasses must fill this attribute to have the parameters listed in gui:
    EDIT_PARAMS = {
        0: (),
        1: (),
        2: (),
    }

    # Some plugins cannot be instantiated more than once.
    # Plugins of those type will update the existing instance
    # instead of creating a new one.
    # This list is not complete and will grow each time we encounter the issue...
    _SINGLETON_TYPES = (
        'RenderView',
        'SettingsCamera',
        'SettingsCameraDof',
        'SettingsCaustics',
        'SettingsColorMapping',
        'SettingsDefaultDisplacement',
        'SettingsDMCGI',
        'SettingsDMCSampler',
        'SettingsEnvironment',
        'SettingsEXR',
        'SettingsGI',
        'SettingsImageSampler',
        'SettingsIrradianceMap',
        'SettingsJPEG',
        'SettingsLightCache',
        'SettingsLightLinker',
        'SettingsMotionBlur',
        'SettingsOptions',
        'SettingsOutput',
        'SettingsPhotonMap',
        'SettingsPNG',
        'SettingsRaycaster',
        'SettingsRegionsGenerator',
        'SettingsRenderChannels',
        'SettingsSGI',
        'SettingsTGA',
        'SettingsTIFF',
        'SettingsUnitsInfo',
        'SettingsVRST',
        'SettingsVFB',
    )

    @classmethod
    def vray_plugin_type(cls):
        return cls.__name__
    
    def __init__(self, plugin_name, **params):
        super(_VrayPluginWrapper, self).__init__()
        self._plugin_name = plugin_name
        self._params = params
        self._scene = None

        self._in_plugin_refs = set()
        self._out_plugin_refs = set()
        
        self._created_plugins = {}
        
    def scene(self):
        return self._scene

    def plugin_name(self):
        return self._plugin_name

    def has_param(self, param_name):
        return param_name in self._params
    
    def get(self, param_name):
        return self._params.get(param_name)

    def set(self, param_name, value):
        self._params[param_name] = value

    def params(self):
        return self._params.items()

    def is_root(self):
        if not self._out_plugin_refs:
            return True
        return False

    def is_leaf(self):
        if not self._in_plugin_refs:
            return True
        return False
    
    def input_refs(self):
        return self._in_plugin_refs
    
    def input_plugins(self):
        return [ plugin_ref.to_plugin() for plugin_ref in self._in_plugin_refs ]
    
    def output_refs(self):
        return self._out_plugin_refs
    
    def output_plugins(self):
        return [ plugin_ref.from_plugin() for plugin_ref in self._out_plugin_refs ]
    
    def pformat_tree(self, indent=0):
        ret = ['%s%s(%r)'%(indent*'    ',self.__class__.__name__, '')]#self.plugin_name())]
        for plugin_ref in self._in_plugin_refs:
            ret.extend(plugin_ref.to_plugin().pformat_tree(indent+1))
        return ret

    def to_script(self, indent=0):
        indent_str = indent*'    '
        def value_to_script(v):
            if isinstance(v, list):
                return '[%s]'%(', '.join([value_to_script(i) for i in v]))
            try: 
                return v.to_script(indent=indent+1)
            except AttributeError:
                return repr(v)
            
        script = [indent_str+'scene.add_plugin(%s(%r, '%(self.vray_plugin_type(), self.plugin_name())]
        for k, v in self._params.items():
            print(self.plugin_name(), k, v)
            script += [indent_str+'    %s=%s,'%(k, value_to_script(v))]
        script += [indent_str+'))', '']
        return '\n'.join(script)
    
    def _set_created_plugin_params(self, prefix, vray, plugin, vray_params):
        '''
        This is so b/c some subclasses will want to override this
        to work around some vray scene access bugs
        '''
        for param in plugin.params():
            value = vray_params.get(param)
            if value is not None:
                plugin.set(param, value)
                
    def create(self, prefix, vray):
        plugin_name = "%s$plugin_name" % prefix
        return self.create_with_name(prefix, plugin_name, vray)

    def create_with_name(self, prefix, plugin_name, vray):
        """
        create the vray plugin from VSL
        :param prefix:
        :param plugin_name: name of the created name, use $plugin_name to get original plugin name
        :param vray:
        :return:
        """
        try:
            return self._created_plugins[prefix]
        except KeyError:
            pass

        def to_vray(v, prefix, vray):
            try:
                return v.to_vray(prefix, vray)
            except AttributeError as err:
                if isinstance(v, list):
                    return [to_vray(i, prefix, vray) for i in v]
                elif isinstance(v, basestring):
                    v = str(v)
                return v

        vray_params = {}
        for k, v in self.params():
            vray_params[k] = to_vray(v, prefix, vray)

        plugin_type = self.vray_plugin_type()
        plugin_name = plugin_name.replace('$plugin_name', self.plugin_name())
        if plugin_type in self._SINGLETON_TYPES:
            plugins = vray.utils.findByType(plugin_type)
        else:
            plugins = vray.utils.findByName(plugin_name)

        if plugins:
            plugin = plugins[0]
        else:
            plugin = vray.utils.create(plugin_type, plugin_name)

        self._set_created_plugin_params(prefix, vray, plugin, vray_params)
        
        self._created_plugins[prefix] = plugin
        return plugin
