'''



'''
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
        self._cmd_collection_type = None # Will be set by the CmdCollectionType
        self._cmd_type = cmd_type
        
    def __eq__(self, other):
        try:
            return self._cmd_type == other._cmd_type and self._cmd_collection_type is other._cmd_collection_type
        except:
            return False
    
    def __call__(self, *args, **kwargs):
        cmd = self._cmd_type(*args, **kwargs)
        cmd.cmd_collection = self._cmd_collection_type.instance()
        cmd.app = self.app()
        cmd.app.push_cmd(cmd) # app will call self._cmd.doit() when appropriate

        # NB: we would need to return a "FutureResult" here to be asynchronous
        ret = cmd.result()
        return ret
    
    def app(self):
        return self._cmd_collection_type.instance()._app
        
    def cmd_type(self):
        return self._cmd_type
    
    def cmd(self):
        return self._cmd
                
class CmdCollectionType(type):

    def __new__(cls, class_name, bases, class_dict):
        class_dict['_INSTANCE'] = None # we need one per class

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

class CmdCollection(object):
    __metaclass__ = CmdCollectionType
    
    _INSTANCE = None

    @classmethod
    def instance(cls):
        if cls._INSTANCE is not None:
            return cls._INSTANCE
        raise RuntimeError('Could not find a %r CmdCollection.'%(cls.__name__,))
        
    def __init__(self, app):
        if self.__class__._INSTANCE is not None:
            if self.__class__._INSTANCE._app == app:
                raise RuntimeError('Cannot instantiate a CmdCollection (%r) more than once per app.'%(self.__class__.__name__,))
            else:
                # This is ugly and we could fix it but we will more SLOP and VRAK to Kabaret.core framework and it handles it better anyway:
                print('WARNING: A new instance of CmdCollection (%r) is create for a new app, the old app cannot be used anymore!!!'%(self.__class__.__name__,) )
        super(CmdCollection, self).__init__()
        self._app = app
        self.__class__._INSTANCE = self
        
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
    
    