'''


'''

class interpolate(object):

    def __init__(self, *args):
        super(interpolate, self).__init__()
        self._args = args


class Connection(object):
    '''
    This class is only used in the saved pyvrscene to help the creation of PluginRef values.
    '''
    @classmethod
    def resolve_scene(cls, scene):
        for plugin in scene.iter_plugins():
            for name, value in plugin.params():
                if isinstance(value, cls):
                    # This will update the plugin param and remove the Connection
                    value.create_plugin_ref(scene, plugin, name)
                elif isinstance(value, list):
                    for index, v in enumerate(value):
                        if isinstance(v, cls):
                            v.create_plugin_ref(scene, plugin, name, index)
                            
    def __init__(self, to_plugin_name):
        super(Connection, self).__init__()
        self.to_plugin_name = to_plugin_name
        self.to_output = None

    def __getattr__(self, output_name):
        self.to_output = output_name
        return self

    def create_plugin_ref(self, scene, from_plugin, from_param, list_param_index=None):
        to_plugin = scene[self.to_plugin_name]
        plugin_ref = PluginRef(
            from_plugin, from_param, list_param_index,
            to_plugin, self.to_output
        )
        return plugin_ref

class PluginRef(object):

    def __init__(self, from_plugin, from_param, from_param_index, to_plugin, to_output=None):
        super(PluginRef, self).__init__()
        scene = from_plugin.scene()
        if to_plugin.scene() is not scene:
            raise ValueError("Cannot Reference Plugin from different scene.")
        self._from_plugin = from_plugin
        self._from_param = from_param
        self._to_plugin = to_plugin
        self._to_output = to_output

        scene._plugin_refs.add(self)
        from_plugin._in_plugin_refs.add(self)
        to_plugin._out_plugin_refs.add(self)

        if from_param_index is None:
            from_plugin.set(from_param, self)
        else:
            list_value = from_plugin.get(from_param)
            if not list_value:
                list_value = (from_param_index+1)*[None]
            elif len(list_value) < from_param_index+1:
                list_value += ((from_param_index+1)-len(list_value))*[None]
            list_value[from_param_index] = self
            from_plugin.set(from_param, list_value)

    def from_plugin(self):
        return self._from_plugin
    
    def from_param(self):
        return self._from_param
    
    def to_plugin(self):
        return self._to_plugin
        
    def to_output(self):
        return self._to_output
    
    def to_script(self, indent=0):
        output = '' 
        if self._to_output is not None:
            output = '.%s'%(self._to_output,)
        return '%s(%r)%s'%(Connection.__name__, self._to_plugin.plugin_name(), output)

    def as_label(self):
        o = '' 
        if self._to_output:
            o = '.'+self._to_output
        return '%s%s'%(self._to_plugin.plugin_name(), o)
    
    def to_vray(self, prefix, vray):
        to_plugin = self.to_plugin().create(prefix, vray)
        if not self.to_output():
            return to_plugin
        return to_plugin.output(self.to_output())

class _VrayValueWrapper(object):

    def __init__(self, *args):
        super(_VrayValueWrapper, self).__init__()
        self._args = args

    def to_vray(self, prefix, vray):
        raise RuntimeError()
    
    def as_label(self):
        return '%s(%s)'%(self.__class__.__name__, ', '.join([ repr(i) for i in self._args ]))
    
class Color(_VrayValueWrapper):

    def __init__(self, r, g, b):
        super(Color, self).__init__(r, g, b)

    def to_vray(self, prefix, vray):
        return vray.utils.Color(*self._args)
    
class AColor(_VrayValueWrapper):

    def __init__(self, r, g, b=None, a=None):
        if b is None and a is None:
            r, g, b = r._args
            a = g
        super(AColor, self).__init__(r, g, b, a)

    def to_vray(self, prefix, vray):
        return vray.utils.AColor(*self._args)
    
class Vector(_VrayValueWrapper):

    def __init__(self, x, y, z):
        super(Vector, self).__init__(x, y, z)

    def to_vray(self, prefix, vray):
        return vray.utils.Vector(*self._args)
    
class Matrix(_VrayValueWrapper):

    def __init__(self, v1, v2, v3):
        super(Matrix, self).__init__(v1, v2, v3)

    def to_vray(self, prefix, vray):
        return vray.utils.Matrix(*[ i.to_vray(prefix, vray) for i in self._args ])
    
class Transform(_VrayValueWrapper):

    def __init__(self, matrix, offset):
        super(Transform, self).__init__(matrix, offset)

    def to_vray(self, prefix, vray):
        return vray.utils.Transform(*[ i.to_vray(prefix, vray) for i in self._args ])

class TransformHex(_VrayValueWrapper):
    def __init__(self, data):
        super(TransformHex, self).__init__(data)

    def to_vray(self, prefix, vray):
        return vray.utils.TransformHex(*self._args)

class List(_VrayValueWrapper):
    def __init__(self, *items):
        super(List, self).__init__(items)

    def to_vray(self, prefix, vray):
        return vray.utils.List(*self._args)
    
class ListInt(_VrayValueWrapper):
    def __init__(self, *ints):
        super(ListInt, self).__init__(ints)

    def to_vray(self, prefix, vray):
        return vray.utils.ListInt(*self._args)

class ListIntHex(_VrayValueWrapper):
    def __init__(self, data):
        super(ListIntHex, self).__init__(data)

    def to_vray(self, prefix, vray):
        return vray.utils.ListIntHex(*self._args)

class ListString(_VrayValueWrapper):
    def __init__(self, *strings):
        super(ListString, self).__init__(strings)

    def to_vray(self, prefix, vray):
        return vray.utils.ListString(*self._args)

class ListStringHex(_VrayValueWrapper):
    def __init__(self, data):
        super(ListStringHex, self).__init__(data)

    def to_vray(self, prefix, vray):
        return vray.utils.ListStringHex(*self._args)

class ListVector(_VrayValueWrapper):
    def __init__(self, *vectors):
        super(ListVector, self).__init__(vectors)

    def to_vray(self, prefix, vray):
        return vray.utils.ListVector(*self._args)

class ListVectorHex(_VrayValueWrapper):
    def __init__(self, data):
        super(ListVectorHex, self).__init__(data)

    def to_vray(self, prefix, vray):
        return vray.utils.ListVectorHex(*self._args)
