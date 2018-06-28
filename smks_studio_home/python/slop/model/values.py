'''



'''


class NameSpace(object):
    FORBIDEN_NAMES = ('add', 'as_context', 'as_map', 'has_object')
    
    def __init__(self):
        self._names = set()
        
    def __repr__(self):
        return '<NameSpace: %s>'%(repr(self.as_context()),)
    
    def as_context(self):
        return dict([ (name, getattr(self, name)) for name in self._names ])
    
    def as_map(self, parent_namespace=None):
        '''
        Returns a 2D dict like {'name.with.namespaces': object}
        '''
        ret = {}
        for name in self._names:
            o = self._get(name)
            if isinstance(o, self.__class__):
                ret.update(o.as_map(name))
            else:
                name = parent_namespace and parent_namespace+'.'+name or name
                ret[name] = o
        return ret
    
    def has_object(self, o):
        for name in self._names:
            mine = self._get(name)
            if isinstance(mine, self.__class__):
                if mine.has_object(o):
                    return True
            elif mine == o:
                return True
        return False
    
    def _get_namespace(self, names):
        if not names:
            return self
        name = names.pop(0)
        
        try:
            ns = self._get(name)
        except AttributeError:
            ns = self.__class__()
            self._set(name, ns)
        return names and ns._get_namespace(names) or ns
        
    def _get(self, name):
        return getattr(self, name)
    
    def _set(self, name, o):
        if name.startswith('_'):
            raise Exception('Invalid name in Value Type NameSpace %r: cannot start with an underscore.'%(name,))
        if name in self.__class__.FORBIDEN_NAMES:
            raise Exception('Invalid name in Value Type NameSpace %r: reserved.'%(name,))
        
        self._names.add(name)
        setattr(self, name, o)
        
    def add(self, name, klass):
        try:
            type_name = klass._VALUE_TYPE_NAME
        except AttributeError:
            raise Exception(
                'Could not register value type %r: interface not compatible '
                '(You should probably inherit slop.sdk.Value)'%(
                    klass
                )
            )
        if type_name is not None:
            if type_name != name:
                raise Exception(
                    'The value type %r is already registered as %r, '
                    'you can\'t register it as %r.'%(
                        klass, type_name, name
                    )
                )
            else:
                # already registered, we will override the previous type.
                pass
        else:
            klass._VALUE_TYPE_NAME = name
                    
        try:
            namespace, name = name.rsplit('.', 1)
        except ValueError:
            namespace = None
        else:
            namespace = namespace.split('.')
        
        namespace = self._get_namespace(namespace)
        namespace._set(name, klass)


class Value(object):
    _VALUE_TYPE_NAME = None # will be set upon value type registration
    
    class NotEditableError(TypeError):
        pass
    
    @classmethod
    def default(cls):
        return cls()

    @classmethod
    def convert_from(cls, other):
        raise NotImplementedError
        
    @classmethod
    def from_value(cls, other):
        if other.__class__ == cls:
            return other
        try:
            return cls.convert_from(other)
        except:
            import traceback
            traceback.print_exc()
            return cls.default()
    
    def __init__(self, *args, **kwargs):
        self._args = args
        self._kwargs = kwargs

    def __repr__(self):
        return '%s(%s)'%(
            self.__class__._VALUE_TYPE_NAME,
            ', '.join(
                [ repr(i) for i in self._args ]
                +
                [ '%s=%r'%(k, v) for k, v in self._kwargs.items() ]
            )
        )    

    def get_editor_type(self):
        '''
        Subclasses must return None to make the value read only in GUI.
        The default is to return '_DEFAULT_' which should generate
        the default value editor.
        '''
        return '_DEFAULT_'
    
    def evaluated(self):
        return self
    
    def to_string(self):
        return repr(self)
    
    def to_hex_color(self):
        raise NotImplementedError
    
    def to_edit_value(self):
        return self
            
class Expression(Value):
    _CONTEXT_GETTER = None
    
    @classmethod
    def set_eval_context_getter(cls, f):
        cls._CONTEXT_GETTER = f
        
    @classmethod
    def from_string(cls, string):
        if string.startswith('='):
            string = string[1:]
        return cls(string)
        
    @classmethod
    def convert_from(cls, other):
        expression = str(other)
        return cls(expression)
        
    @classmethod
    def from_value(cls, other):
        return cls(str(other))

    def __init__(self, string):
        super(Expression, self).__init__(str(string))
        self._result = None
        self._error = None
        self._dirty = True
        self._result = None
        
    def evaluated(self):
        if self._dirty:
            context = self.__class__._CONTEXT_GETTER and self.__class__._CONTEXT_GETTER() or {}
            try:
                self._result = eval(self._args[0], context)
            except Exception as err:
                self._error = err
            self._dirty = False
        return self._result
    
    def to_string(self):
        if self._error is not None:
            return str(self._error)
        return repr(self.evaluated())
    
    def to_edit_value(self):
        return '='+str(self._args[0])

#
#        NODE CONNECTION/REFERENCING IS NOW DELEGATED TO PLUGINS...
#
#class Ref(Value):
#    _SCENE_GETTER = None
#    
#    @classmethod
#    def set_scene_getter(cls, f):
#        cls._SCENE_GETTER = f
#        
#    @classmethod
#    def default(cls):
#        return cls('', None)
#
#    @classmethod
#    def from_string(cls, string):
#        if string.startswith('@'):
#            string = string[1:]
#        if '::' in string:
#            item_path, property_name = string.split('::')
#        else:
#            item_path = string
#            property_name = None
#        return cls(item_path, property_name)
#        
#    def __init__(self, item_path, property_name=None):
#        self._dirty = True
#        self._item = None
#        if property_name is not None:
#            super(Ref, self).__init__(item_path, property_name)
#        else:
#            super(Ref, self).__init__(item_path)
#
#    def get_editor_type(self):
#        return 'Ref'
#    
#    def to_string(self):
#        ret = '@'+str(self._args[0])
#        try:
#            ret += '::'+str(self._args[1])
#        except IndexError:
#            pass
#        return ret 
#
#    def evaluated(self):
#        if self._dirty:
#            self._error = None
#            scene = self.__class__._SCENE_GETTER and self.__class__._SCENE_GETTER() or None
#            if scene is None:
#                result = None
#                self._error = ValueError('No scene found!?!') # should not be possible, created on demand!
#            else:
#                try:
#                    item = scene.get(self._args[0], auto_create=False)
#                except Exception as err:
#                    self._item = None
#                    self._error = err
#                    result = None
#                else:
#                    try:
#                        property_name = self._args[1]
#                    except IndexError:
#                        self._item = item
#                        result = item
#                    else:
#                        result = item.properties().get(property_name)
#            self._dirty = False
#        return self._result
#    
#    def item(self):
#        self.evaluated()
#        return self._item
#    
#    def entity(self):
#        return self.item().entity()
    

def get_value_types():
    return {
        'Slop.Expression': Expression,
        #'Slop.Ref': Ref,
    }
    