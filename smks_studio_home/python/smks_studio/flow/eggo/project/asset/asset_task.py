# lib imports
import kabaret.flow as flow

from smks_studio.flow.common.file.maya import MayaScene
from smks_studio.flow.common.file.versioning import VersionHistoryEntry
from smks_studio.flow.eggo.task import Task

from smks_studio.flow.common.action.maya_client_actions import (
    MayaContext, UseCurrentSceneAsWorkAction
)


class TaskUseCurrentSceneAsWorkAction(UseCurrentSceneAsWorkAction):

    _revision = flow.Parent(2)

    def get_work_scene(self):
        return self._revision._file


class MayaContextForRevision(MayaContext):
    _revision = flow.Parent()

    revision_date = flow.Computed().ui(editor="label", label="")
    use_current_scene_as_work = flow.Child(TaskUseCurrentSceneAsWorkAction)  # type: TaskUseCurrentSceneAsWorkAction
    supa_save = flow.Child(MayaContext.supa_save.related_type).ui(hidden=True)

    def compute_child_value(self, child_value):
        import time
        if child_value is self.revision_date:
            time = time.strftime("%a, %d %b %Y %H:%M:%S", time.localtime(self._revision.timestamp.get()))
            self.revision_date.set("<h3>%s</h3>" % time)
        else:
            super(MayaContextForRevision, self).compute_child_value(child_value)


class AssetVersionHistoryEntry(VersionHistoryEntry):

    _file = flow.Parent(3)
    _maya_context = flow.Child(MayaContextForRevision)  # type: MayaContextForRevision

    def get_context_node(self):
        return self._maya_context


class MayaTaskScene(MayaScene):
    
    _asset_task = flow.Parent()

    def version_entry_type(self):
        return AssetVersionHistoryEntry
    
    def path_basename(self):
        ext = self.path_extension()
        ext = ext and ('.'+ext) or ''
        task_name = self._asset_task.name()
        asset_name = self._asset_task.asset.name()
        return asset_name+'_'+task_name+ext

    def get_on_validate_options(self):
        return None


class AssetTask(Task):
    
    asset = flow.Parent(2).ui(hidden=True)

    def get_environment_namespace(self):
        return self.name().title()

    def get_library(self):
        return self.asset.get_library()

    def title(self):
        return "%s %s" % (self.asset.name().title(), self.name().title())
