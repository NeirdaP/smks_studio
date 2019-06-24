

from slop.app.input import FormInput
from slop.app.event import Event

from .. import _base


class SelectRender(_base.VrakCmd):
    
    def run(self):
        inputs = FormInput('Select Render')
        renders = self.app.cmds.item.get_executable_ids('render')
        inputs.add_field('Select a Render', ('select_one', 2), value=renders)
        if self.cmd_collection._LAST_RENDER_EID:
            inputs.add_button('Use Last One (%r)'%(self.cmd_collection._LAST_RENDER_EID,), 1)
        inputs.add_button('Use this one', 2)
        inputs.add_button('Cancel', 0)
        inputs = self.get_inputs(inputs)
    
        if not inputs.result:
            return
        
        if inputs.result == 2:
            render_eid = inputs.get_value('Select a Render')
            self.cmd_collection._LAST_RENDER_EID = render_eid
            self._result = render_eid
        elif inputs.result == 1:
            self._result = self.cmd_collection._LAST_RENDER_EID
        else:
            self._result = None
        
class GetLastRenderId(_base.VrakCmd):
    
    def run(self):
        self._result = self.cmd_collection._LAST_RENDER_EID
        
class CtrlCmds(_base.CmdCollection):
    _LAST_RENDER_EID = None
    
    select_render = SelectRender
    get_last_render_id = GetLastRenderId
    