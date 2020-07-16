"""
Hair Module
"""


# lib imports

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from ...event_log import EventLog
from ...action.maya_client_actions import MayaContext, OpenLibraryBrowserAction, SupaSaveClientAction

from ...utils.flow_utils import ActionMirror, PublishAll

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
    ICON = 'init-file'

    _scene = flow.Parent()
    _hair = flow.Parent(2)
    _asset = flow.Parent(4)

    def get_buttons(self):
        self.message.set('')
        
        config = self._asset.asset_config
        if not config.has_hair.get():
            self.message.set('The asset is not configured to have Hair.\n')
            return ['Goto Asset Config']

        scene = self._scene

        if scene.exists.get():
            self.message.set('Scene already exists...')
            return ['Reset Scene', 'Cancel']
        return super(InitializeHairAction, self).get_buttons()

    def needs_dialog(self):
        config = self._asset.asset_config
        if not config.has_hair.get():
            return True

        scene = self._scene

        if scene.exists.get():
            return True
        return False

    def run(self, button):
        if button == 'Goto Asset Config':
            return self.get_result(goto=self._asset.asset_config.oid())
        
        if button == 'Cancel':
            return self.get_result()

        scene = self._scene
        if not scene.exists.get() or 'Reset Scene' in button:
            import smks_studio.flow.organ.organ_procs.utils as utils

            self._hair.log.add_entry('Initialize', 'Hair Scene Initialization.')
            env = self.root().project().get_environment("Maya")
            filename = scene.filename.get()
            file_content = env.empty_file_content(filename)
            utils.ensure_file_content(filename, file_content, add_to_reversion=True,
                                      force=button and 'Reset' in button)
            scene.touch()

        return self.get_result(goto=self._hair.oid())
    
    def submit_from_setup_validation(self):
        config = self._asset.asset_config
        if not config.has_hair.get():
            return
        self.run('Create Scene and Create Stage')


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)
    open_library = flow.Child(OpenLibraryBrowserAction)


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _hair_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self._mirrored = self._hair_parent.scene.maya_edit


class HairMayaScene(MayaTaskScene):

    initialize = flow.Child(InitializeHairAction)


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _mod = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self._mirrored = self._mod.scene.initialize


class Hair(AssetTask):

    ICON = 'hair'

    asset = flow.Parent(2).ui(hidden=True)

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_hair = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    scene = flow.Child(HairMayaScene)
    publish = flow.Child(PublishAll).ui(hidden=True)

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    goto_work_case = flow.Child(GotoWorkCaseAction)
    goto_use_case = flow.Child(GotoUseCaseAction).ui(hidden=True)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def get_maya_context(self):
        return self.tools

    def on_validate(self, rvs_file):
        pass

    def summary(self):
        return self.scene.summary()

    def get_work_file(self):
        return self.scene

    @classmethod
    def departments(cls):
        from smks_studio.flow.common.user import UserDepartments
        return [UserDepartments.SETUP, UserDepartments.MOD]
