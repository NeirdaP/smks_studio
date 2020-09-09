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

    def __init__(self, parent, name):
        super(TasksGroupTask, self).__init__(parent, name)

    def available_task_types(self):
        from . import ProductTask

        return {
            ProductTask.TYPE: ProductTask,
            TasksGroupTask.TYPE: TasksGroupTask,
        }
