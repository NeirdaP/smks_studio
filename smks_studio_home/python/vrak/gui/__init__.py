

from slop.edk.gui import QtCore, QtGui
from slop.edk.gui import GuiPlugin as _GuiPlugin

from .get_selected_shapes import get_selected_shapes

class VRAKGuiPlugin(_GuiPlugin):
#    def __init__(self):
#        super(VRAKGuiPlugin, self).__init__()
        
    def install(self, slop_app, main_window):
        super(VRAKGuiPlugin, self).install(slop_app, main_window)
        
        toolbar = main_window.get_toolbar('VRAK Render')
        if toolbar is None:
            toolbar = main_window.add_toolbar('VRAK Render')
        
        icon = self.app.plugins().resources().get_icon(('vrak.gui', 'execute'))
        toolbar.addAction(icon, 'Render', self.render)
                
        icon = self.app.plugins().resources().get_icon(('vrak.gui', 're_execute'))
        toolbar.addAction(icon, 'Re-Render', self.re_render)
                
        toolbar = main_window.get_toolbar('VRAK Tools')
        if toolbar is None:
            toolbar = main_window.add_toolbar('VRAK Tools')
        toolbar.addAction('Get Selected Shapes', self.get_selected_shapes)
        
    def render(self):
        render_eid = self.app.cmds.vrak.ctrl.select_render()
        if render_eid is not None:
            self.app.cmds.item.execute(render_eid, [], exec_name='render')
    
    def re_render(self):
        render_eid = self.app.cmds.vrak.ctrl.get_last_render_id()
        if render_eid is None:
            return self.render()

        if render_eid is not None:
            self.app.cmds.item.execute(render_eid, [])
    
    def get_selected_shapes(self):
        get_selected_shapes(self)
            
            
        