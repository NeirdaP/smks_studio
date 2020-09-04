# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

import os

from kabaret import flow

from smks_kabaret.values.map import MapOfRefs

from smks_studio.flow.common import file

from smks_studio.flow.common.task.user_task import UserTask
from smks_studio.flow.supa_nexus.dpa.file.input import Input
from smks_studio.flow.supa_nexus.dpa.file.work_file import WorkFiles
from smks_studio.flow.supa_nexus.dpa.file.product import ProductRef


class TaskInputs(flow.Map):

    @classmethod
    def mapped_type(cls):
        return Input


class TaskOutputs(MapOfRefs):

    @classmethod
    def ref_target_type(cls):
        return ProductRef


class ProductTask(UserTask):

    TYPE = "Product Creation"

    _tasks = flow.Parent()
    workspace = flow.Param(None)
    input = flow.Child(TaskInputs)
    works = flow.Child(WorkFiles)
    outputs = flow.Child(TaskOutputs)

    def __init__(self, parent, name):
        super(ProductTask, self).__init__(parent, name)
        self.head.set("<h2>%s %s</h2>" % (self.__class__.TYPE, self.title()))
        if not self.workspace.get():
            self.workspace.set(os.path.join(file.find_path(self._tasks), self.name()))

    def available_work_file_types(self):
        raise NotImplementedError()

    def path(self):
        return self.workspace.get()

    def get_inputs(self):
        return self.input.mapped_items()
