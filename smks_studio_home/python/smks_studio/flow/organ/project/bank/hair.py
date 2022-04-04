"""
Hair Module
"""
import os

import kabaret.flow as flow

# smks_studio.flow.organ imports

from .asset_task import AssetTask, MayaTaskScene
from smks_studio.flow.common.event_log import EventLog
from smks_studio.flow.common.action.maya_client_actions import MayaContext, OpenLibraryBrowserAction, SupaSaveClientAction

from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.file.versioning import PublishAll

from ...objectslib import cases


# smks_studio.organ imports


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

        if os.path.exists(scene.path()):
            self.message.set('Scene already exists...')
            return ['Reset Scene', 'Cancel']
        return super(InitializeHairAction, self).get_buttons()

    def needs_dialog(self):
        config = self._asset.asset_config
        if not config.has_hair.get():
            return True

        scene = self._scene

        if os.path.exists(scene.path()):
            return True
        return False

    def run(self, button):
        if button == 'Goto Asset Config':
            return self.get_result(goto=self._asset.asset_config.oid())
        
        if button == 'Cancel':
            return self.get_result()

        scene = self._scene
        if not os.path.exists(scene.path()) or 'Reset Scene' in button:
            self._hair.log.add_entry('Initialize', 'Hair Scene Initialization.')
            env = self.root().project().get_environment("Maya")
            filename = scene.filename.get()
            file_content = env.empty_file_content(filename)
            scene.add_to_versioning()

            with open(filename, 'w') as fd:
                fd.write(file_content)
            scene.touch()

        return self.get_result(goto=self._hair.oid())
    
    def submit_from_setup_validation(self):
        config = self._asset.asset_config
        if not config.has_hair.get():
            return
        self.run('Create Scene and Create Stage')


class MayaContextTools(MayaContext):

    ICON = 'maya_tools'

    supa_save = flow.Child(SupaSaveClientAction)  # type: SupaSaveClientAction
    open_library = flow.Child(OpenLibraryBrowserAction)  # type: OpenLibraryBrowserAction


class OpenSceneAction(ActionMirror):
    ICON = "maya"
    SHOW_IN_PARENT_INLINE = True

    _hair_parent = flow.Parent()

    def __init__(self, parent, name):
        super(OpenSceneAction, self).__init__(parent, name)
        self.set_mirrored_action(self._hair_parent.scene.maya_edit)


class HairMayaScene(MayaTaskScene):

    initialize = flow.Child(InitializeHairAction)  # type: InitializeHairAction


class InitializeShortcut(ActionMirror):
    ICON = 'init-file'

    _mod = flow.Parent()

    def __init__(self, parent, name):
        super(InitializeShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._mod.scene.initialize)


class Hair(AssetTask):

    ICON = 'hair'

    asset = flow.Parent(2).ui(hidden=True)

    initialize = flow.Child(InitializeShortcut).ui(hidden=True)
    open_hair = flow.Child(OpenSceneAction).ui(default=True, hidden=True)

    scene = flow.Child(HairMayaScene)  # type: HairMayaScene
    publish = flow.Child(PublishAll)  # type: PublishAll

    tools = flow.Child(MayaContextTools).ui(hidden=True)

    goto_work_case = flow.Child(GotoWorkCaseAction)  # type: GotoWorkCaseAction
    goto_use_case = flow.Child(GotoUseCaseAction).ui(hidden=True)
    
    log = flow.Child(EventLog).ui(hidden=True)

    def get_context_node(self):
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
