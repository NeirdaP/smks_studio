'''



'''

class Scene(object):

    def __init__(self):
        super(Scene, self).__init__()
        self._plugins = {}
        self._plugin_refs = set()

    def has_plugin(self, plugin_name):
        return plugin_name in self._plugins
    
    def add_plugin(self, plugin):
        if plugin._scene is not None:
            raise ValueError('This plugin is already in a scene.')
        self._plugins[plugin.plugin_name()] = plugin
        plugin._scene = self
        return plugin

    def __len__(self):
        return len(self._plugins)

    def iter_plugins(self):
        return self._plugins.values()

    def plugin(self, plugin_name):
        return self._plugins.get(plugin_name)

    def __getitem__(self,  plugin_name):
        return self._plugins[plugin_name]

    def iter_plugin_refs(self):
        return iter(self._plugin_refs)
    
    def pformat(self):
        ret = []
        for plugin in self.iter_plugins():
            if plugin.is_root():
                ret.extend(plugin.pformat_tree())
        return ret
    
    def to_script(self, indent=0):
        script = ['#---- SCENE', 'scene = Scene()']
        for plugin in self.iter_plugins():
            script += [plugin.to_script(indent)]
        script += ['Connection.resolve_scene(scene)']
        return '\n'.join(script)


class SceneCollection(object):

    @classmethod
    def from_script(cls, script, vray):
        import re
        from . import plugins
        from . import values
        from .vrscene_loader import _create_plugin_class


        context = {
            cls.__name__:cls, 
            'vray':vray,
            'Scene':Scene, 
        }
        class_name_re = re.compile(r"name (\'|\")(\w+)(\'|\")")

        for name in dir(plugins):
            context[name] = getattr(plugins, name)
        for name in dir(values):
            context[name] = getattr(values, name)

        while 1:
            try:
                exec(script, context, context)
            except NameError as e:
                print(e)
                name = class_name_re.search(e.args[0])
                if name:
                    name = name.group(2)
                    plugin_class = _create_plugin_class(name)
                    context[name] = plugin_class
                else:
                    raise
            except:
                import traceback
                traceback.print_exc()
                raise
            else:
                break
        try:
            scene = context['scene_collection']
        except:
            raise Exception('No scene collection found in script! (you must define a "scene_collection" variable name)')
        return scene
    
    def __init__(self):
        super(SceneCollection, self).__init__()
        self._scenes = {} # name to (scene, user_infos)
    
    def create_scene(self, scene_name, **scene_infos):
        scene = Scene()
        self._scenes[scene_name] = (scene, scene_infos)
        return scene
    
    def set_scene(self, scene, scene_name, **scene_infos):
        self._scenes[scene_name] = (scene, scene_infos)
        
    def scene_names(self, **filters):
        '''
        The filter param acts on the scenes scene_infos:
            scene_names(toto=True) -> will match only if scene_infos()['toto'] == True
        ''' 
        def match(infos, filters=filters):
            for k, v in filters.items():
                if infos.get(k) != v:
                    return False
            return True
        return sorted([ name for name, (_scene, infos) in self._scenes.items() if match(infos)])
    
    def has_scene(self, scene_name):
        return scene_name in self._scenes
    
    def get_scene(self, scene_name):
        return self._scenes[scene_name][0]
    
    def scene_infos(self, scene_name):
        return self._scenes[scene_name][1]
    
    def to_script(self, indent=0):
        script = []
        istr = indent * '    '
        script += [istr+'scene_collection = %s()'%(self.__class__.__name__,)]
        script += ['']
        script += [istr+'#--- Scenes']
        for name in sorted(self._scenes.keys()):
            scene, infos = self._scenes[name]
            script += [istr+'#------------ '+name]
            script += [scene.to_script(indent)]
            script += ['scene_collection.set_scene(scene, %r, **%r)'%(name, infos)]
            script += ['']
        script += ['']
        return '\n'.join(script)