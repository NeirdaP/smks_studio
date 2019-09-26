import re
import contextlib

from six import string_types as basestring


class Param(object):
    
    # Ordered Class Attr Trick Part1: this counter ups upon each instantiation
    _param_index = 0 # used by EntityType to make params ordered in class definition

    def __init__(self, default=None, enabled=True):
        self.name = None # Will be set by the EntityType using this param
        self.default = default
        self.enabled = enabled
        
        self.index = Param._param_index
        Param._param_index += 1

    def validate_value(self, value):
        return value


class ChoiceParam(Param):
    
    def __init__(self, choices, default=None, enabled=True):
        if choices and default not in choices:
            default = choices[0]
        super(ChoiceParam, self).__init__(default, enabled)
        self.choices = choices

    def validate_value(self, value):
        if value in self.choices:
            return value

        # try to find the first that match:
        if isinstance(value, basestring):
            for c in self.choices:
                if c.lower().startswith(value.lower()):
                    return c
                
        # try to find by index:
        else:
            try:
                index = int(value)
            except ValueError:
                pass
            else:
                try:
                    return self.choices[index]
                except IndexError:
                    pass
        return self.default
        
    
class BoolParam(Param):

    def validate_value(self, value):
        return value and True or False


class EntityType(type):
    
    def __new__(cls, class_name, bases, class_dict):
        Param._param_index = 0 # Ordered Class Attr Trick Part2: reset for each class
        
        # Exec names and preset names are inherited from each bases:
        # TODO: we should store a label and a docstring along with the name 
        # for better user experience... (maybe even a group name)
        exec_names = []
        preset_names = []
        for base in bases:
            # We want to keep order, without duplicate:
            for name in getattr(base, '_EXEC_NAMES', []):
                if name not in exec_names:
                    exec_names.append(name)
            for name in getattr(base, '_PRESET_NAMES', []):
                if name not in preset_names:
                    preset_names.append(name)

        # Params are not inherited:            <- Ok? but WHY????? I kind of need it now...
        params = {}
        
        # Gather params and exec names:
        for n, o in class_dict.items():
            if isinstance(o, Param):
                o.name = n
                params[n] = o
                # Convert Param to ParamDescriptors:
                class_dict[n] = ParamDescriptor(n)
                continue
            try:
                b = o._is_entity_execution
            except AttributeError:
                pass
            else:
                if b:
                    exec_names.append(n)
            try:
                b = o._is_entity_preset
            except AttributeError:
                pass
            else:
                if b:
                    preset_names.append(n)
                    
        class_dict['_EXEC_NAMES'] = exec_names
        class_dict['_PRESET_NAMES'] = preset_names
        class_dict['_PARAMS'] = params

        entity_class = super(EntityType, cls).__new__(cls, class_name, bases, class_dict)
        return entity_class

class ParamDescriptor(object):
    
    def __init__(self, name):
        self.name = name

    def __get__(self, entity, entity_type):
        if entity is None:
            return entity_type._PARAMS[self.name]
        try:
            return entity._param_values[self.name]
        except KeyError:
            return entity_type._PARAMS[self.name].default

    def __set__(self, entity, value):
        if entity is None:
            raise Exception('You cannot set a param on the Entity class.')
            
        try:
            old_value = entity._param_values[self.name]
        except:
            pass
        else:
            if old_value == value:
                return
            
        entity._param_values[self.name] = entity._PARAMS[self.name].validate_value(value)


class Entity(object):
    
    __metaclass__ = EntityType

    class ExecContext(object):
        def __init__(self, app):
            self.debug_log = self.quiet_debug_log
            self._log_indent_str = '    '
            self._log_indent_len = 0
            self.app = app
            
            self._user_data = {}
        
        def set_user_data(self, name, value):
            self._user_data[name] = value
        
        def get_user_data(self, name, default=None):
            return self._user_data.get(name, default)
        
        def verbose(self):
            return self.debug_log is self.verbose_debug_log
        
        def set_verbose(self, verbose):
            if verbose:
                self.debug_log = self.verbose_debug_log
            else:
                self.debug_log = self.quiet_debug_log
            
        @contextlib.contextmanager
        def log_section(self, section_title, *format):
            self.log('#--- %s', section_title%format)
            self._log_indent_len += 1
            try:
                yield
            finally:
                self._log_indent_len -= 1
                    
        def log(self, text, *format_args):
            import logging
            logging.getLogger('slop.cook').info((self._log_indent_len*self._log_indent_str) + text % format_args)
        
        def verbose_debug_log(self, text, *format):
            self.log(text, *format)

        def quiet_debug_log(self, text, *format):
            pass
            
        def get_inputs(self, inputs):
            '''
            Use the app gui to present a dialog to the user
            with the given input requests.
            The inputs parameter must be a slop.app.input.FormInput instance.
            '''
            if not self.app.has_gui():
                raise RuntimeError('No GUI for input')
            return self.app.plugins().get_gui().get_inputs(inputs)

    @classmethod
    def exec_name(cls, method):
        '''
        This decorator declares the decorated method
        as executable.
        The subclass exec_names() method will return
        a list of exec name usable with the execute(exec_name) method.
        
        In this exemple:
            class MyEntity(Entity):
                @entity.exec_name
                def export(self, exec_context):
                    do_something()
        
        Calling my_entity.execute(app, 'export') will end up calling 
        my_entity.export(exec_context)
        
        '''
        method._is_entity_execution = True
        return method

    @classmethod
    def exec_names(cls):
        '''
        Returns a list of names usable as the exec_name
        argument of the execute method.
        '''
        return cls._EXEC_NAMES

    @classmethod
    def preset_name(cls, method):
        '''
        This decorator declares the decorated method
        as a preset provider.
        The subclass preset_names() method will return
        a list of preset name usable with the get_preset(preset_name) method.
        
        In this exemple:
            class MyEntity(Entity):
                @entity.preset_name
                def HI_Q(self, exec_context):
                    return {'active':True, 'factor':2}
        
        Calling my_entity.get_preset(app, 'HI_Q') will return the
        value returned by my_entity.HI_Q(exec_context)
        
        The returned value is used by the command app.cmds.item.apply_preset
        to modify the value of the entity parameters.
        
        The decorated method must return a dict of {param_name: value}
        '''
        method._is_entity_preset = True
        return method

    @classmethod
    def preset_names(cls):
        '''
        Returns a list of names usable as the preset_name
        argument of the get_preset method.
        '''
        return cls._PRESET_NAMES

    @classmethod
    def _create_exec_context(cls, app):
        return cls.ExecContext(app)

    def __init__(self, eid, **param_values):
        super(Entity, self).__init__()
        self._eid = eid
        
        # init entity params
        self._param_values = {}
        for param in self.__class__._PARAMS.values():
            self._param_values[param.name] = param.default
        
        # init user params
        self._user_params = {}

        # set params
        self.update_params(**param_values)

    @classmethod
    def get_kind_and_type(cls):
        return cls.__name__, cls
    
    def _get_eid(self):
        return self._eid
    eid = property(_get_eid)
            
    def update_params(self, **param_values):
        if 0:
            # old way, without user params
            for param in self.__class__._PARAMS.values():
                name = param.name
                try:
                    value = param_values[name]
                except KeyError:
                    continue
                setattr(self, name, value) # use the descriptor!
        else:
            # new way, setting user param if no such param exists
            for param_name, param_value in param_values.items():
                try:
                    param = self.__class__._PARAMS[param_name]
                except KeyError:
                    self._user_params[param_name] = param_value
                else:
                    setattr(self, param_name, param_value) # use the descriptor!

    def get_defaults(self):
        params = sorted(
            self.__class__._PARAMS.values(),
            cmp=lambda a,b: cmp(a._param_index, b._param_index)
        ) 
        return dict([ (p.name, p.default) for p in params ])
    
    def iter_params(self):
        return self._param_values.iteritems()
    
    def get_params(self):
        return self._param_values.copy()
    
    def get_user_params(self):
        return self._user_params.copy()
    
    def get_report(self, app):
        '''
        Returns an html report on the entity state (error, advises, etc...)
        '''
        doc = ''
        if self.__class__.__doc__:
            doc = '<b>Inline Doc:</b><pre>%s</pre>'%(self.__class__.__doc__ ,)
        return (
            '<h2>%s</h2>'
            '%s'
            '<b>eid:</b> %s<br>'
            '<b>kind:</b> %s<br>'%(
                self.__class__.__name__,
                doc,
                self.eid, 
                self.get_kind_and_type()[0]
            )
        )

    def execute(self, app, exec_name):
        exec_method = getattr(self, exec_name)
        exec_context = self._create_exec_context(app)
        return exec_method(exec_context)
    
    def get_preset(self, app, preset_name):
        get_preset_method = getattr(self, preset_name)
        exec_context = self._create_exec_context(app)
        return get_preset_method(exec_context)
    
    def forget(self):
        '''
        Called by the scene when the entity is no longer used.
        (May happen when an item is deleted or desactivated).
        
        The base implementation does nothing but subclasses may want
        to sync stuff or release pointers so that the garbage collector
        can free some memory.
        '''
        pass
    
class EntityFactory(object):
    _KNOWN_TYPES = []
    
    @classmethod
    def register(cls, entity_type):
        cls._KNOWN_TYPES.append(entity_type)
        return entity_type

    class UnknownKindError(ValueError):
        def __init__(self, kind, factory):
            super(EntityFactory.UnknownKindError, self).__init__(
                'Unknown Entity kind %r for EntityFactory %r'%(kind, factory.name)
            )
    
    def __init__(self, name):
        super(EntityFactory, self).__init__()
        self.name = name
        
        if 1:
            # New style, using version in entity kind
            unversioned_kinds = {}
            self._kinds = {}
            patt = '(.+)_V(\d+)$'
            for entity_type in self.__class__._KNOWN_TYPES:
                kind, type = entity_type.get_kind_and_type()
                self._kinds[kind] = type

                if not kind:
                    continue # skip the default "None" kind
                
                match = re.match(patt, kind)
                if match is None:
                    # not version in this kind
                    continue
                
                head_kind = match.group(1)+' [Last Version]'
                version = int(match.group(2))
                if unversioned_kinds.get(head_kind, (0, type))[0] < version:
                    unversioned_kinds[head_kind] = (version, kind)
                    self._kinds[head_kind] = type
                     
        else:
            # Old style, no version in entity kind
            self._kinds = dict([
                entity_type.get_kind_and_type()
                for entity_type
                in self.__class__._KNOWN_TYPES
            ])
        
        self._app = None # will be set by the factory containing this factory (the root factory is configured by the plugin manager)
        
    def add_entity_type(self, entity_type):
        k, t  = entity_type.get_kind_and_type()
        self._kinds[k] = t
        
    def get_kinds(self):
        return {self.name: sorted(self._kinds.keys())}
    
    def handles(self, kind):
        return kind in self._kinds
    
    def create(self, kind, eid, properties):
        try:
            return self._kinds[kind](eid, **properties)
        except KeyError:
            raise EntityFactory.UnknownKindError(kind, self)
    
class DefaultEntityFactory(EntityFactory):
    _KNOWN_TYPES = [] # Needed to not share types with base class

    def __init__(self):
        super(DefaultEntityFactory, self).__init__('Slop')

@DefaultEntityFactory.register
class NoEntity(Entity):
    '''
    This Entity is used for a kind == None.
    It does not declare params and just copy the given 
    param values.
    ''' 
    @classmethod
    def get_kind_and_type(cls):
        return None, cls

    def update_params(self, **param_values):
        self._param_values = param_values

    def iter_params(self):
        return iter(self._param_values)
    
    def get_params(self):
        return self._param_values
    
class EntityFactories(EntityFactory):
    
    def __init__(self, name):
        super(EntityFactories, self).__init__(name)
        self._factories = []

    def add_factory(self, factory):
        factory._app = self._app
        self._factories.append(factory)
        
    def get_kinds(self):
        ret = {}
        for factory in self._factories:
            ret.update(factory.get_kinds())
        return ret
    
    def handles(self, kind):
        for f in self._factories:
            if f.handles(kind):
                return True
            
    def create(self, kind, eid, properties):
        for f in self._factories:
            try:
                return f.create(kind, eid, properties)
            except EntityFactory.UnknownKindError:
                continue
        raise RuntimeError("Cannot Find the entity type %r for %r" % (kind, eid))
