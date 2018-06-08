


from slop.edk.cmd_collection import CmdCollection

from . import scenes
from . import opinions
from . import item_opinions

class CtrlCmds(CmdCollection):
    
    def __init__(self, app):
        super(CtrlCmds, self).__init__(app)
        
        self.add_cmds('scenes', scenes.SceneCtrlCmds)
        self.add_cmds('item_opinions', item_opinions.ItemOpinionsCmds)
        self.add_cmds('opinions', opinions.OpinionsCmds)

