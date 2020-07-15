"""
Hair Module
"""

# lib imports

import kabaret.flow as flow

from smks_kabaret.flow import SmksObject

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import SupaSaveClientAction, MayaContext, OpenLibraryBrowserAction

from ...utils.flow_utils import ActionMirror, PublishAll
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
        if not mod.scene.exists.get():
            self.message.set('Mod Scene does not exists!')
            return [self.INIT_EMTPY_TXT]
        else:
            if self._facial.exists.get():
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
        import smks_studio.flow.organ.organ_procs.utils as utils

        scene = self._facial

        if not force and scene.exists.get():
            return
        env = self.root().project().get_environment("Maya")
        filename = scene.filename.get()
        file_content = env.empty_file_content(filename)
        utils.ensure_file_content(filename, file_content, add_to_reversion=True, force=force)
        
    def do_init_from_mod(self, force=False):
        import smks_studio.flow.organ.organ_procs.utils as utils

        scene = self._facial

        if not force and scene.exists.get():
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


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'



class OnValidateParams(SmksObject):

    ICON = 'rvs_valid'

    bakake = flow.Param(True).ui(editor='bool')


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _facial_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._facial_parent.scene.maya_edit


class MayaFacialScene(MayaTaskScene):
    initialize = flow.Child(InitializeFacialAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self._mirrored = self._task.scene.initialize


class Facial(AssetTask):
    HELP_LINK = "https://sites.google.com/supamonks.com/workflows/modeling"
    ICON = 'facial'

    asset = flow.Parent(2).ui(hidden=True)
    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_facial = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    scene = flow.Child(MayaFacialScene)
    publish = flow.Child(PublishAll).ui(hidden=True)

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
