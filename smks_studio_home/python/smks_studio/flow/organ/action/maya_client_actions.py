from __future__ import absolute_import


# lib imports
import traceback

import kabaret.flow as flow

# smks_studio.flow.organ imports

from ..utils.python import get_call_script


def _do_add_selection_to_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.add_selection_to_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


def _do_remove_selection_from_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.remove_selection_from_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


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
    from qtpy import QtWidgets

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


class AddToBKSNAction(MayaToolActionScript):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_bksn_set_name():
            _do_add_selection_to_set(self.get_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_bksn_set_name(self):
        return self._scene.asset.asset_config.get_bksn_set_name()


class RemoveFromBKSNAction(MayaToolActionScript):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_bksn_set_name():
            _do_remove_selection_from_set(self.get_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_bksn_set_name(self):
        return self._scene.asset.asset_config.get_bksn_set_name()


class AddToStaticBKSNAction(MayaToolActionScript):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_static_bksn_set_name():
            _do_add_selection_to_set(self.get_static_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_static_bksn_set_name(self):
        return self._scene.asset.asset_config.get_static_bksn_set_name()


class RemoveFromStaticBKSNAction(MayaToolActionScript):
    _scene = flow.Parent(2)

    def needs_dialog(self):
        return False

    def run(self, button):
        if self.get_static_bksn_set_name():
            _do_remove_selection_from_set(self.get_static_bksn_set_name())
        else:
            self.message.set("This asset is not bakable")
            return self.get_result(close=False)
        return self.get_result(close=True)

    def get_static_bksn_set_name(self):
        return self._scene.asset.asset_config.get_static_bksn_set_name()
