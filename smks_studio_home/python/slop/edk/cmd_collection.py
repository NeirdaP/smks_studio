import six

from .cmd import Cmd


class CmdCaller(object):
    '''
    A Callable object that returns the result of a command when
    called. 
    The arguments are passed to the command call.
    
    The command type is accessible by the cmd_type() method.
    '''
    
    def __init__(self, cmd_type):
        super(CmdCaller, self).__init__()
        self._cmd_collection_type = None  # Will be set by the CmdCollectionType
        self._cmd_type = cmd_type
        
    def __eq__(self, other):
        if not isinstance(other, CmdCaller):
            return
        return self._cmd_type is other._cmd_type and self._cmd_collection_type is other._cmd_collection_type
    
    def __call__(self, *args, **kwargs):
        cmd = self._cmd_type(*args, **kwargs)
        cmd.cmd_collection = self._cmd_collection_type.instance()
        cmd.app = self.app()
        cmd.app.push_cmd(cmd)
        ret = cmd.result()
        return ret
    
    def app(self):
        return self._cmd_collection_type.instance().app()
        
    def cmd_type(self):
        return self._cmd_type


class CmdCollectionType(type):

    def __new__(cls, class_name, bases, class_dict):
        callers = []
        for n, o in class_dict.items():
            try:
                is_cmd = issubclass(o, Cmd)
            except TypeError:
                is_cmd = False
            if is_cmd:
                caller = CmdCaller(o)
                callers.append(caller)
                class_dict[n] = caller 

        cmd_collection_type = super(CmdCollectionType, cls).__new__(cls, class_name, bases, class_dict)
        for caller in callers:
            caller._cmd_collection_type = cmd_collection_type
            
        return cmd_collection_type


class CmdCollection(six.with_metaclass(CmdCollectionType, object)):

    _INSTANCES = dict()

    @classmethod
    def instance(cls):
        if cls.__name__ in cls._INSTANCES:
            return cls._INSTANCES[cls.__name__]
        raise RuntimeError('Could not find a %r CmdCollection.' % (cls.__name__,))

    def __new__(cls, app):
        import logging
        if cls.__name__ in cls._INSTANCES:
            instance = cls._INSTANCES[cls.__name__]
            if instance._app is app:
                return instance
            else:
                logging.getLogger("slop").warning('WARNING: A new instance of CmdCollection (%r) is '
                                                  'create for a new app, '
                                                  'the old app cannot be used anymore!!!' %(cls.__name__,))
        cmds = super(CmdCollection, cls).__new__(cls)
        cls._INSTANCES[cls.__name__] = cmds
        return cmds
        
    def __init__(self, app):
        super(CmdCollection, self).__init__()
        self._app = app

    def add_cmds(self, name, cmd_collection_type):
        try:
            getattr(self, name)
        except AttributeError:
            setattr(self, name, cmd_collection_type(self._app))
        else:
            raise ValueError('The CmdCollection type %r cannot be added to %r under the name %r (name already in use).'%(
                    cmd_collection_type, self, name
                )
            )
            
    def app(self):
        return self._app
