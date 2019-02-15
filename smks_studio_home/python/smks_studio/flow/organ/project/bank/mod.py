# lib imports

import kabaret.flow as flow
import smks_studio.flow.organ.organ_procs.assets as assets_module
# smks_studio.flow.organ imports
from .asset_task import AssetTask, MayaTaskScene
from ...action.maya_client_actions import (
    SupaSaveClientAction, AddToBKSNAction, RemoveFromBKSNAction,
    AddToStaticBKSNAction, RemoveFromStaticBKSNAction
)
from ...event_log import EventLog


# smks_studio.organ imports


class InitializeModAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False
    CANCEL_BTN = 'Cancel'

    _mod = flow.Parent()
    _publish_message = flow.Param('Initialization.')
    
    def get_buttons(self):
        self.message.set('')
        if self._mod.scene.exists.get():
            self.message.set('Mod Scene exists! Reset?')
            return ['Reset the Mod scene', InitializeModAction.CANCEL_BTN]
        else:
            return ['Create the Mod scene']

    def needs_dialog(self):
        if self._mod.scene.exists.get():
            self.message.set('Mod Scene exists! Reset?')
            return True
        else:
            return False
        
    def run(self, button):
        if button != InitializeModAction.CANCEL_BTN:
            self._mod.log.add_entry('Initialize', 'Running Mod scene initialization.')
            assets_module.init_maya_scene(self._mod.scene.filename.get(), self._publish_message.get(), self.message.set)
            self._mod.scene.touch()
        
#class UpdateSetupAction(flow.Action):
#    
#    _mod = flow.Parent()
#    
#    def get_buttons(self):
#        setup_scene = self._mod.asset.setup.scene
#        if setup_scene.exists.get():
#            self.message.set('Setup exists! You may lose some work.')
#            return ['Overwrite the setup scene.']
#        else:
#            return ['Run']
#            
#    def run(self, button):
#        import smks_studio.flow.organ.organ_procs.assets as assets
#        mod_filename = self._mod.scene.filename.get()
#        setup_filename = self._mod.asset.setup.scene.filename.get()
#        publish_message = 'Updated from Mod scene %r' % (self._mod.scene.oid(),)
#        assets.update_setup(mod_filename, setup_filename, publish_message, self.message.set)

class MayaContextTools(flow.Object):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)


class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    initialize_missing_setup = flow.Param(True).ui(editor='bool').ui(label='Init Setup if it does not exists')


class OpenSceneAction(flow.Action):

    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _mod_parent = flow.Parent()

    def needs_dialog(self):
        return self._mod_parent.scene.maya_edit.needs_dialog()

    def get_buttons(self):
        buttons = self._mod_parent.scene.maya_edit.get_buttons()
        self.message.set(self._mod_parent.scene.maya_edit.message.get())
        return buttons

    def run(self, button):
        return self._mod_parent.scene.maya_edit.run(button)


class Mod(AssetTask):

    open_mod = flow.Child(OpenSceneAction).ui(default=True)

    scene = flow.Child(MayaTaskScene)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeModAction)
    on_validate_options = flow.Child(OnValidateParams)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        
        do_init_setup = self.on_validate_options.initialize_missing_setup.get()
        if not do_init_setup:
            self.log.add_entry('Validate', 'Configured to not init setup.')
            return 
        
        setup = self.asset.setup
        if setup.scene.exists.get():
            self.log.add_entry('Validate', 'Setup already exists, nothing to do.')
        else:
            self.log.add_entry('Validate', 'Running Setup Initialization.')
            setup.initialize.do_init_from_mod()

    def summary(self):
        return self.scene.summary()