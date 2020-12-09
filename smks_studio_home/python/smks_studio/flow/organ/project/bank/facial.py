"""
Hair Module
"""

import os

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction,
)

from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll
# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module

            
class InitializeFacialAction(flow.Action):
    ICON = 'init-file'
    _facial = flow.Parent()
    
    INIT_EMTPY_TXT = 'Create an empty scene'
    INIT_FROM_MOD_TXT = 'Initialize from Mod scene'

    RESET_EMPTY_TXT = 'Reset to Empty scene'
    RESET_FROM_MOD_TXT = 'Reset from Mod scene'
    
    def get_buttons(self):
        self.message.set('')
        mod = self._facial._asset_task.asset.mod
        if not os.path.exists(mod.scene.path()):
            self.message.set('Mod Scene does not exists!')
            return [self.INIT_EMTPY_TXT]
        else:
            if os.path.exists(self._facial.path()):
                self.message.set('Facial scene exists.\nConfirm initialization?')
                return [self.RESET_FROM_MOD_TXT, self.INIT_EMTPY_TXT]
            else:
                return [self.INIT_FROM_MOD_TXT, self.INIT_EMTPY_TXT]

    def needs_dialog(self):
        return True

    def run(self, button):
        import time
        if button in (self.INIT_EMTPY_TXT, self.RESET_EMPTY_TXT):
            self.do_empty(button==self.RESET_EMPTY_TXT)
        elif button in (self.INIT_FROM_MOD_TXT, self.RESET_FROM_MOD_TXT):
            self.do_init_from_mod(button==self.RESET_FROM_MOD_TXT)
        else:
            self.message.set('Where the hell does that button comes from?!? %r' % (button,))
        time.sleep(1)
        self._facial.touch()
        self._facial._asset_task.touch()
    
    def do_empty(self, force=False):
        scene = self._facial
        scene.add_to_versioning()

        if not force and os.path.exists(scene.path()):
            return

        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)

        with open(filename, 'w') as fd:
            fd.write(file_content)
        
    def do_init_from_mod(self, force=False):

        scene = self._facial

        if not force and os.path.exists(scene.path()):
            return

        mod_filename = self._facial._asset_task.asset.mod.scene.filename.get()
        facial_filename = scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._facial._asset_task.asset.mod.scene.oid(),)
        publish_message = msg
        import sys
        messager = lambda txt: (sys.stdout.write('# INIT FROM MOD: %s\n' % (txt,)) or 1) and self.message.set(txt)
        try:
            assets_module.update_facial(mod_filename, facial_filename, publish_message, messager)
        except Exception as error:
            import traceback
            trace = traceback.format_exc()
            msg = ('ERROR %s:\n' % (error,))+trace

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        scene.trigger_on_validate()


class OnValidateParams(SmksObject):

    ICON = 'rvs_valid'

    bakake = flow.Param(True).ui(editor='bool')


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _facial_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._facial_parent.scene.maya_edit)


class MayaFacialScene(MayaTaskScene):
    initialize = flow.Child(InitializeFacialAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class MayaContextTools(MayaContext):

    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)


class Facial(AssetTask):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"
    ICON = 'facial'

    asset = flow.Parent(2).ui(hidden=True)
    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_facial = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    scene = flow.Child(MayaFacialScene)
    publish = flow.Child(PublishAll)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        pass

    def summary(self):
        return self.scene.summary()

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.MOD, UserDepartments.SETUP]

    def get_work_file(self):
        return self.scene
