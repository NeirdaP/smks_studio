# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import SupaSaveClientAction

from ...objectslib import cases
from .shad_render import VrakTaskStage

# smks_studio.organ imports

import smks_studio.flow.organ.organ_procs.assets as assets_module


class GotoWorkCaseAction(cases.GotoWorkCaseAction):

    CASE_CATEGORY = 'HAIR'

    _hair = flow.Parent()
    
    def _get_asset(self):
        return self._hair.asset

    def _get_log(self):
        return self._hair.log

class GotoUseCaseAction(cases.GotoUseCaseAction):
    
    CASE_CATEGORY = 'HAIR'
    
    _hair = flow.Parent()
    
    def _get_asset(self):
        return self._hair.asset

    def _get_log(self):
        return self._hair.log
            
class InitializeHairAction(flow.Action):
    
    SHOW_IN_PARENT_INLINE = False

    _hair = flow.Parent()
    
    def get_buttons(self):
        self.message.set('')
        
        config = self._hair.asset.asset_config
        if not config.has_hair.get():
            self.message.set('The asset is not configured to have Hair.\n')
            return ['Goto Asset Config']

        scene = self._hair.scene
        stage = self._hair.stage
        exists = (scene.exists.get(), stage.exists.get())
        
        if exists == (True, True):
            self.message.set('Scene and Stage exist.')
            return ['Reset Scene and Reset Stage', 'Reset Scene', 'Reset Stage']

        elif exists == (True, False):
            self.message.set('Stage is missing?')
            return ['Reset Scene', 'Create Stage', 'Reset Scene and Create Stage']
        
        elif exists == (False, False):
            self.message.set('Scene and Stage are missing?')
            return ['Create Scene', 'Create Stage', 'Create Scene and Create Stage']
        
        elif exists == (False, True):
            self.message.set('Scene is missing?')
            return ['Create Scene', 'Reset Stage', 'Create Scene and Reset Stage']

    def needs_dialog(self):
        return True

    def run(self, button):
        if button == 'Goto Asset Config':
            return self.get_result(goto=self._hair.asset.asset_config.oid())
        
        if 'Scene' in button:
            scene = self._hair.scene
            if not scene.exists.get() or 'Reset Scene' in button:
                self._hair.log.add_entry('Initialize', 'Hair Scene Initialization.')
                assets_module.init_maya_scene(
                    scene.filename.get(), 
                    publish_message=button, 
                    messager=self.message.set
                )

        if 'Stage' in button:
            stage = self._hair.stage
            if not stage.exists.get() or 'Reset Stage' in button:
                self._hair.log.add_entry('Initialize', 'Hair Stage Initialization.')
                assets_module.init_file(
                    filename=stage.filename.get(), 
                    publish_message=button, 
                    file_content='# Stage initialized...', 
                    messager=self.message.set
                )
    
        return self.get_result(goto=self._hair.oid())
    
    def submit_from_setup_validation(self):
        config = self._hair.asset.asset_config
        if not config.has_hair.get():
            return
        self.run('Create Scene and Create Stage')

class MayaContextTools(flow.Object):

    ICON = 'maya_tools'

    supa_save  = flow.Child(SupaSaveClientAction)

class OnValidateParams(flow.Object):

    ICON = 'rvs_valid'

    do_nothing = flow.Param(True).ui(editor='bool')

class Hair(AssetTask):

    scene = flow.Child(MayaTaskScene)
    stage = flow.Child(VrakTaskStage)
    
    tools = flow.Child(MayaContextTools).ui(hidden=True)

    initialize = flow.Child(InitializeHairAction)
    on_validate_options = flow.Child(OnValidateParams)
    
    goto_work_case = flow.Child(GotoWorkCaseAction)
    goto_use_case = flow.Child(GotoUseCaseAction)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        if rvs_file is not self.scene:
            raise Exception('Wait Whaaaat??? who\'s that file?!?', rvs_file.filename.get())
        
        do_nothing = self.on_validate_options.do_nothing.get()
        if not do_nothing:
            self.log.add_entry('Validate', 'Nothing to do. Nothing Done.')
            return
