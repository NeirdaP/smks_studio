# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import MayaToolActionScript, SupaSaveClientAction
from ...objectslib import cases

# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module


def _do_add_selection_to_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.add_selection_to_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


def _do_remove_selection_from_set(name):
    import sys
    from smks_studio.flow.organ.organ_procs.assets import maya as maya_assets_module
    maya_assets_module.remove_selection_from_set(name, lambda x: sys.stderr.write('%s\n' % (x,)))


class GotoUseCaseAction(cases.GotoUseCaseAction):
    
    CASE_CATEGORY = 'GYM'
    
    _setup = flow.Parent()
    
    def _get_asset(self):
        return self._setup.asset

    def _get_log(self):
        return self._setup.log

class InitializeSetupAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False

    _setup = flow.Parent()
    
    INIT_EMTPY_TXT = 'Initialize with Empty scene'
    INIT_FROM_MOD_TXT = 'Initialize from Mod scene'

    RESET_EMPTY_TXT = 'Reset to Empty scene'
    RESET_FROM_MOD_TXT = 'Reset from Mod scene'
    
    def get_buttons(self):
        self.message.set('')
        mod = self._setup.asset.mod
        if not mod.scene.exists.get():
            self.message.set('Mod Scene does not exists!')
            return [self.INIT_EMTPY_TXT]
        else:
            if self._setup.scene.exists.get():
                self.message.set('Setup scene exists.\nConfirm initialization?')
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
            if self._setup.scene.exists.get():
                self._setup.log.add_entry('Initialize', 'Init Aborted: scene exists!')
        publish_message = 'Setup Init to empty scene'
        assets_module.init_maya_scene(self._setup.scene.filename.get(), publish_message)
        self._setup.log.add_entry('Initialize', 'Init with empty scene.')

        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._setup.scene.trigger_on_validate()
        
    def do_init_from_mod(self, force=False):
        if not force:
            if self._setup.scene.exists.get():
                self._setup.log.add_entry('Initialize', 'Init Aborted: scene exists!')
        mod_filename = self._setup.asset.mod.scene.filename.get()
        setup_filename = self._setup.scene.filename.get()
        msg = 'Init from Mod scene %r' % (self._setup.asset.mod.scene.oid(),)
        publish_message = msg
        import sys
        messager = lambda txt: (sys.stdout.write('# INIT FROM MOD: %s\n' % (txt,)) or 1) and self.message.set(txt)
        try:
            assets_module.update_setup(mod_filename, setup_filename, publish_message, messager)
        except Exception as error:
            print('#################################### setup.initalize.do_init_from_mod() error')
            import traceback
            trace = traceback.format_exc()
            print(trace)
            msg = ('ERROR %s:\n' % (error,))+trace
            print('####################################')
        self._setup.log.add_entry('Initialize', msg)
        
        # This must be called because smks_studio.organ has validated the scene outside the flow:
        self._setup.scene.trigger_on_validate()
        

class AddToBKSNAction(MayaToolActionScript):
    
    _setup = flow.Parent(2)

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
        return self._setup.asset.asset_config.get_bksn_set_name()


class RemoveFromBKSNAction(MayaToolActionScript):
    _setup = flow.Parent(2)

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
        return self._setup.asset.asset_config.get_bksn_set_name()

class AddToStaticBKSNAction(MayaToolActionScript):
    _setup = flow.Parent(2)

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
        return self._setup.asset.asset_config.get_static_bksn_set_name()


class RemoveFromStaticBKSNAction(MayaToolActionScript):
    _setup = flow.Parent(2)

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
        return self._setup.asset.asset_config.get_static_bksn_set_name()


class MayaContextTools(flow.Object):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    add_to_BKSN = flow.Child(AddToBKSNAction)
    remove_from_BKSN = flow.Child(RemoveFromBKSNAction)
    add_to_Static_BKSN = flow.Child(AddToStaticBKSNAction)
    remove_from_Static_BKSN = flow.Child(RemoveFromStaticBKSNAction)


class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    # update_shad_anim = flow.Param(True).ui(editor='bool')
    force_update_for_anim = flow.Param(True).ui(editor='bool')
    update_shad_render = flow.Param(True).ui(editor='bool')
    init_hair = flow.Param(True).ui(editor='bool')


class OpenSceneAction(flow.Action):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _setup_parent = flow.Parent()

    def needs_dialog(self):
        return False

    def run(self, button):
        self._setup_parent.scene.maya_edit.run(button)


class Setup(AssetTask):
    open_setup = flow.Child(OpenSceneAction).ui(default=True)

    scene = flow.Child(MayaTaskScene)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeSetupAction)
    on_validate_options = flow.Child(OnValidateParams)

    goto_use_case = flow.Child(GotoUseCaseAction)

    log = flow.Child(EventLog).ui(hidden=True)
    
    def get_maya_context(self):
        return self.tools
    
    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        
        if self.on_validate_options.force_update_for_anim.get():
            self.log.add_entry('Validate', 'Shad Anim scene already exists, forcing for-anim update.')
            self.asset.shad_anim.update_for_anim.submit.submit_from_setup()
        else:
            self.log.add_entry('Validate', 'Shad Anim scene already exists, foce for-anim update not requested: nothing to do.')
        
        if self.on_validate_options.update_shad_render.get():
            shad_render = self.asset.shad_render
            if not shad_render.stage.exists.get():
                self.log.add_entry('Validate', 'Shad Render Stage does not exists, submitting initialization.')
                shad_render.initialize.do_init_from_setup()
            else:
                self.log.add_entry('Validate', 'Shad Render Stage already exists, nothing to do')
                
        if self.on_validate_options.init_hair.get():
            hair_task = self.asset.hair
            self.log.add_entry('Validate', 'Submitting Hair Scene and Stage creation.')
            hair_task.initialize.submit_from_setup_validation()

    def summary(self):
        return self.scene.summary()