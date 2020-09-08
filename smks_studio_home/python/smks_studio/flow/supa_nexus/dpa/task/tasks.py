import os

from kabaret import flow

from smks_studio.flow.common import file
from smks_studio.flow.common.file.path import FolderMixin
from smks_studio.flow.common.task import tasks


class Tasks(tasks.Tasks, FolderMixin):

    def path(self):
        return self.path_dirname()

    def available_task_types(self):
        from . import ProductTask

        types = super(Tasks, self).available_task_types()
        types.update({
            ProductTask.TYPE: ProductTask
        })
        return types


class TasksGroupTask(tasks.TasksGroupTask):

    _parent = flow.Parent()
    workspace_name = flow.Param(None)

    def __init__(self, parent, name):
        super(TasksGroupTask, self).__init__(parent, name)
        if not self.workspace_name.get():
            self.workspace_name.set(self.name())

    def path(self):
        parent_path = file.find_path(self._parent)
        return os.path.join(parent_path, self.workspace_name.get())

    def available_task_types(self):
        from . import ProductTask

        return {
            ProductTask.TYPE: ProductTask,
            TasksGroupTask.TYPE: TasksGroupTask,
        }
