'''


'''

from .plugin_manager import PluginManager

from ..model import session

from ..edk.cmd_collection import CmdCollection
from .event import Event


class AbstractApp(object):
    '''
    Manages the Models associated to the various controls
    and the View using them.
    '''
    def __init__(self, resources, title='SLOP', argv=None):
        if argv is None:
            argv = []
        self._app_title = title
        self._session = session.Session(self)
        
        self._message = None
        self._progress = None
        
        self._views = []

        self._argv = argv

        self._cmd_history = []
        self.cmds = CmdCollection(self)
        
        self._plugins = PluginManager(self) 
        self._plugins.set_resources(resources)
               
        self._plugins.init()

    def plugins(self):
        return self._plugins

    def session(self):
        return self._session
    
    def has_gui(self):
        raise NotImplementedError
    
    def on_gui_ready(self):
        # Send various event to ensure view are refreshed
        self.dispatch_event(
            Event(self, Event.TYPES.RESET, 'stage')
        )
        self.dispatch_event(
            Event(self, Event.TYPES.RESET, 'Scene')
        )

        self.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'stage')
        )
        self.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'Scene')
        )

        self.cmds.item.current.set('')
        
    def set_message(self, f):
        self._message = f
    
    def message(self, msg):
        if self._message is not None:
            self._message(msg)
        else:
            print(self._app_title+' Message:', msg)
            
    def set_progress(self, f):
        self._progress = f

    def progress(self, title, step, nb_step):
        if self._progress is not None:
            self._progress(title, step, nb_step)
        else:
            self._message('%s %i/%i'%(title, step, nb_step))
                
    def add_view(self, view):
        self._views.append(view)

    def remove_view(self, view):
        self._views.remove(view)

    def push_cmd(self, cmd):
        # TODO: wrap cmds in bundle to have only one undo to trigger
        #print cmd
        self._cmd_history.append(cmd)
        cmd.doit()
    
    def _on_model_update(self, type_name, id, **data):
        event = Event(self, Event.TYPES.UPDATE, id, **data)
        self.dispatch_event(event)
        
    def dispatch_event(self, event):
        for view in self._views:
            if view.accept_event(event):
                view.receive_event(event)
