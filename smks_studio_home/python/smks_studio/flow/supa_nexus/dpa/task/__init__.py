# """
#  .. codeauthor:: Steeve VINCENT <https://gitlab.com/firegreen>
# """

from kabaret import flow

from smks_kabaret.values.map import MapOfRefs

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

    AVAILABLE_FILE_TYPES = dict()

    TYPE = "Product Creation"

    _tasks = flow.Parent()
    input = flow.Child(TaskInputs)
    works = flow.Child(WorkFiles).ui(expanded=True)
    outputs = flow.Child(TaskOutputs)

    def __init__(self, parent, name):
        super(ProductTask, self).__init__(parent, name)
        self.head.set("<h2>%s %s</h2>" % (self.__class__.TYPE, self.title()))

    @classmethod
    def register_work_file_class(cls, work_file_class):
        from smks_studio.utils.python.string import titlelized
        file_type = titlelized(work_file_class.__name__)
        cls.AVAILABLE_FILE_TYPES[file_type] = work_file_class
        return work_file_class

    def available_work_file_types(self):
        return self.AVAILABLE_FILE_TYPES

    def default_work_file_type_name(self):
        return next(iter(self.AVAILABLE_FILE_TYPES.keys()))

    def get_inputs(self):
        return self.input.mapped_items()
