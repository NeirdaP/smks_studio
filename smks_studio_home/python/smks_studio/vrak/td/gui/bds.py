import os

from slop.app.input import FormInput
from slop.edk.gui import GuiPlugin

from vrak.entities.value_types import Color, AColor, File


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
            inputs = FormInput('Oops, What do you want to do ?')
            inputs.add_text('Current selection is not a shading network one')
            inputs.add_button('Ok', 1)
            inputs = self.get_inputs(inputs)
            if inputs.result != 1:
                return
        self.app.cmds.item.current.set(next)
