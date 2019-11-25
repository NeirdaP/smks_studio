# lib imports
import kabaret.flow as flow

# smks_studio.flow.organ imports

from ...task import Task
from ...file.maya import MayaScene
from ...action.maya_client_actions import UseCurrentSceneAsWorkAction
from ...file.reversion_file import ReVersionHistoryEntry


class AssetReVersionHistoryEntry(ReVersionHistoryEntry):

    _file = flow.Parent(3)

    def get_maya_context(self):
        return self._file.get_maya_context_for_revision()


class TaskUseCurrentSceneAsWorkAction(UseCurrentSceneAsWorkAction):

    _scene = flow.Parent(2)

    def get_work_scene(self):
        return self._scene


class MayaContextForRevision(flow.Object):

    use_current_scene_as_work = flow.Child(TaskUseCurrentSceneAsWorkAction)


class MayaTaskScene(MayaScene):
    
    _asset_task = flow.Parent()
    _maya_revision_context = flow.Child(MayaContextForRevision)

    def version_entry_type(self):
        return AssetReVersionHistoryEntry

    def get_maya_context_for_revision(self):
        return self._maya_revision_context
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = self._asset_task.name()
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext

    def get_environment_namespace(self):
        return self._asset_task.env_namespace()

    def get_on_validate_options(self):
        return self._asset_task.on_validate_options


class AssetTask(Task):
    
    asset = flow.Parent()

    def get_settings(self):
        return self.asset.get_settings()
    
    def get_maya_settings(self):
        return self.get_settings().maya

    def get_image_settings(self):
        return self.get_settings().image

    def env_namespace(self):
        return self.name().title()

    def get_library(self):
        return self.asset.get_library()

