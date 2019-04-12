# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import SupaSaveClientAction, MayaContext, OpenLibraryBrowserAction

# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module

            
class InitializeFacialAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False

    _facial = flow.Parent()
    
    INIT_EMTPY_TXT = 'Create an empty scene'
    INIT_FROM_MOD_TXT = 'Initialize from Mod scene'

    RESET_EMPTY_TXT = 'Reset to Empty scene'
    RESET_FROM_MOD_TXT = 'Reset from Mod scene'
    
    def get_buttons(self):
        self.message.set('')
        mod = self._facial.asset.mod
        if not mod.scene.exists.get():
            self.message.set('Mod Scene does not exists!')
            return [self.INIT_EMTPY_TXT]
        else:
            if self._facial.scene.exists.get():
                self.message.set('Facial scene exists.\nConfirm initialization?')
                return [self.RESET_FROM_MOD_TXT, self.INIT_EMTPY_TXT]
            else:
                return [self.INIT_FROM_MOD_TXT, self.INIT_EMTPY_TXT]

    def needs_dialog(self):
        return True

    def run(self, button):
        if button in (self.INIT_EMTPY_TXT, self.RESET_EMPTY_TXT):
            self.do_empty(button==self.RESET_EMPTY_TXT)
        elif button in (self.INIT_FROM_MOD_TXT, self.RESET_FROM_MOD_TXT):
            self.do_init_from_mod(button==self.RESET_FROM_MOD_TXT)
        else:
            self.message.set('Where the hell does that button comes from?!? %r' % (button,))
    
    def do_empty(self, force=False):
        if not force:
            if self._facial.scene.exists.get():
                self._facial.log.add_entry('Initialize', 'Init Aborted: scene exists!')
        publish_message = 'Facial Init to empty scene'
        assets_module.init_maya_scene(self._facial.scene.filename.get(), publish_message)
        self._facial.log.add_entry('Initialize', 'Init with empty scene.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        # Prevent pipeline process because the scene is empty
        # self._facial.scene.trigger_on_validate()
        
    def do_init_from_mod(self, force=False):
        if not force:
            if self._facial.scene.exists.get():
                self._facial.log.add_entry('Initialize', 'Init Aborted: scene exists!')
        mod_filename = self._facial.asset.mod.scene.filename.get()
        facial_filename = self._facial.scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._facial.asset.mod.scene.oid(),)
        publish_message = msg
        import sys
        messager = lambda txt: (sys.stdout.write('# INIT FROM MOD: %s\n' % (txt,)) or 1) and self.message.set(txt)
        try:
            assets_module.update_facial(mod_filename, facial_filename, publish_message, messager)
        except Exception as error:
            print('#################################### facial.initalize.do_init_from_mod() error')
            import traceback
            trace = traceback.format_exc()
            print(trace)
            msg = ('ERROR %s:\n' % (error,))+trace
            print('####################################')
        self._facial.log.add_entry('Initialize', msg)
        
        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._facial.scene.trigger_on_validate()


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    open_library = flow.Child(OpenLibraryBrowserAction)

class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    bakake = flow.Param(True).ui(editor='bool')


class OpenSceneAction(flow.Action):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _facial_parent = flow.Parent()

    def needs_dialog(self):
        return self._facial_parent.scene.maya_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._facial_parent.scene.maya_edit.get_buttons()
        self.message.set(self._facial_parent.scene.maya_edit.message.get())
        return buttons

    def run(self, button):
        return self._facial_parent.scene.maya_edit.run(button)


class Facial(AssetTask):

    open_facial = flow.Child(OpenSceneAction).ui(default=True)

    scene = flow.Child(MayaTaskScene)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeFacialAction)
    on_validate_options = flow.Child(OnValidateParams)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        
        bakake = self.on_validate_options.bakake.get()
        if bakake:
            self.log.add_entry('Validate', 'BAKAKEEEEEE !!!')
        else:
            self.log.add_entry('Validate', 'Nothing to do. Nothing Done.')

    def summary(self):
        return self.scene.summary()