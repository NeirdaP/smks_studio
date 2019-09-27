import os

from slop.app.input import FormInput
from slop.edk.gui import GuiPlugin


class BDSGuiPlugin(GuiPlugin):

    def install(self, slop_app, main_window):
        super(BDSGuiPlugin, self).install(slop_app, main_window)

        toolbar = main_window.get_toolbar('BDS')
        if toolbar is None:
            toolbar = main_window.add_toolbar('BDS')
        toolbar.addAction('[Next Shd Entity]', self.next_shading_entity)

    def next_shading_entity(self):

        curr = self.app.cmds.item.current.get()

        if 'ASSIGN' in curr:
            next = curr.replace('ASSIGN', 'SELECTORS')
        elif 'SELECTORS' in curr:
            next = curr.replace('SELECTORS', 'SHADERS')
        elif 'SHADERS' in curr:
            next = curr.replace('SHADERS', 'ASSIGN')
        else:
            FormInput.message_box(self.app,
                                  'Oops, What do you want to do ?',
                                  'Current selection is not a shading network one')
            return
        self.app.cmds.item.current.set(next)
