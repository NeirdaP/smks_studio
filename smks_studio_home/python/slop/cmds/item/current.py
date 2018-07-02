'''



'''

from slop.model import opinions
from slop.edk.cmd import Cmd
from slop.edk.cmd_collection import CmdCollection

from slop.app.input import Input
from slop.app.event import Event


class _CurrentPathCmd(Cmd):
    
    def notify_update(self):
        self.app.dispatch_event(
            Event(self, Event.TYPES.UPDATE, 'item.current', path=self.cmd_collection.PATH)
        )

class Prev(_CurrentPathCmd):

    def run(self):
        if not self.cmd_collection.PREVS:
            return
        
        if self.cmd_collection.PATH is None:
            return
        
        self.cmd_collection.NEXTS.append(self.cmd_collection.PATH)
        self.cmd_collection.PATH = self.cmd_collection.PREVS.pop()

        self.notify_update()
        
class Next(_CurrentPathCmd):
    
    def run(self):
        if not self.cmd_collection.NEXTS:
            return
        
        if self.cmd_collection.PATH is None:
            return
        
        self.cmd_collection.PREVS.append(self.cmd_collection.PATH)
        self.cmd_collection.PATH = self.cmd_collection.NEXTS.pop()

        self.notify_update()

class Get(_CurrentPathCmd):
    '''
    Returns the current path or None if there is no current
    path set (may happen if no stage is loaded).
    '''
    
    def run(self):
        self._result = self.cmd_collection.PATH
        
class Set(_CurrentPathCmd):
    '''
    Returns True if the current path was changed.
    '''
    
    def run(self, path):
        if path is None:
            path = ''
        
        path = opinions.Opinion.cleanup_path(path)
        
        if self.cmd_collection.PATH == path:
            # We need to skip when already on the path
            # or the path history get messed up.
            self._result = False
            return
        
        if self.cmd_collection.PATH is not None:
            self.cmd_collection.PREVS.append(self.cmd_collection.PATH)
            
        self.cmd_collection.PATH = path
        self.cmd_collection.NEXTS = []
                
        self.notify_update()
        self._result = True

class Reset(_CurrentPathCmd):
    '''
    Resets the current path and the history.
    '''
    def run(self):
        self.cmd_collection.PREVS = []
        self.cmd_collection.PATH = ''
        self.cmd_collection.PREVS = []

        self.notify_update()

class CurrentPathCmds(CmdCollection):
    PREVS = []
    PATH = None
    NEXTS = []
    
    get = Get
    
    prev = Prev
    set = Set
    next = Next
    reset = Reset
