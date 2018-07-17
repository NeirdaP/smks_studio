from __future__ import absolute_import


# lib imports
import traceback

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ..utils.python import get_call_script
from qtpy import QtGui, QtWidgets

class MayaToolActionScript(flow.Action):

    def get_pyscript(self, func, *args, **kwargs):
        def_script, call_script = get_call_script(
            func,
            [], None, None,
            *args,
            **kwargs
        )
        return def_script +'\n ' +call_script

def supa_save(publish_action, publish_message_value, also_validate):
    try:
        import maya.cmds  # @UnresolvedImport
    except ImportError:
        QtWidgets.QMessageBox.critical(
            None, 'Supa Save',
            'Please run this in Maya\nError:\n' +
            traceback.format_exc()
        )
        return

    try:
        maya.cmds.file(save=True)
    except Exception as err:
        QtWidgets.QMessageBox.critical(
            None, 'Supa Save',
            'Something went wrong while saving:\n   %s\n\nPublish aborted. ' %err
        )
        return

    publish_message = publish_action.publish_message
    validate = publish_action.validate
    publish_message.set(publish_message_value)
    validate.set(also_validate)

    publish_action.run('Publish')

class SupaSaveClientAction(MayaToolActionScript):

    _scene_parent = flow.Parent(2)

    publish_message = flow.Param('').ui(editor='textarea', wrap=True, editable=True)
    validate = flow.Param(True).ui(editor='bool')

    def get_buttons(self):
        self.message.set('Save you work!\nClick "Validate" to trigger pipeline actions.')
        return ['Run', 'Close']

    def _get_publish_action(self ,):
        return self._scene_parent.scene.publish

    def run(self, button):
        if button == 'Close':
            return self.get_result(close=True)

        if button == 'Run':
            publish_action = self._get_publish_action()
            supa_save(publish_action, self.publish_message.get(), self.validate.get())
            return self.get_result(close=True)
