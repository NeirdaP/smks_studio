"""
Crowd FX module (Golaem)
"""
from kabaret import flow
from smks_kabaret.flow import SmksMap, SmksAction
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.utils.flow_utils import ActionMirror
from smks_studio.flow.common.action.maya_client_actions import MayaContext

from .fx_task import FXTask
from .crowd_scene import CrowdFXScene


class OpenCrowdFXSceneActionShortcut(ActionMirror):
    ICON = "maya"

    _task = flow.Parent()

    def __init__(self, parent, name):
        super(OpenCrowdFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.maya_edit)


class InitCrowdFXSceneActionShortcut(ActionMirror):
    ICON = "maya"
    _task = flow.Parent()

    def __init__(self, parent, name):
        super(InitCrowdFXSceneActionShortcut, self).__init__(parent, name)
        self.set_mirrored_action(self._task.scene.initialize)


class CrowdFXContext(MayaContext):

    def on_maya_load(self):
        from smks_studio.flow.common.dcc_scripts.maya import utils
        utils.ensure_golaem_loaded()


class CrowdFX(FXTask):

    scene = flow.Child(CrowdFXScene)
    init_scene = flow.Child(InitCrowdFXSceneActionShortcut).ui(hidden=True)
    open_scene = flow.Child(OpenCrowdFXSceneActionShortcut).ui(hidden=True)
    maya_tools = flow.Child(CrowdFXContext).ui(hidden=True)

    def get_context_node(self):
        return self.maya_tools

    def on_validate(self, rvs_file):
        super(CrowdFX, self).on_validate(rvs_file)

    def summary(self):
        return self.scene.summary()


class AddCrowdFXAction(SmksAction):
    ICON = 'add'
    _map = flow.Parent()
    crowd_name = flow.SessionParam("")

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.crowd_name.set("%s%03d" % (self._map.mapped_type().__name__, len(self._map) + 1))
        return super(AddCrowdFXAction, self).get_buttons()

    def run(self, button):
        if button is self.CANCEL:
            return
        self._map.add(self.crowd_name.get())
        self._map.touch()


class CrowdFXMap(SmksMap, FolderMixin):
    ICON = 'golaem'

    add_crowd = flow.Child(AddCrowdFXAction)

    @classmethod
    def mapped_type(cls):
        return CrowdFX
