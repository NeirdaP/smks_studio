import getpass

from kabaret import flow

from smks_kabaret.utils import copy_child

from smks_studio.flow.common.project import SmksProject
from smks_studio.flow.common.task.tasks import Tasks, AddTask

from smks_studio.flow.supa_nexus.dpa.task import ProductTask


def register_work_files():
    from smks_studio.flow.common.file import (
        maya, nuke, afterfx, photoshop, krita, rumba
    )
    ProductTask.register_work_file_class(maya.MayaScene)
    ProductTask.register_work_file_class(nuke.NukeScript)
    ProductTask.register_work_file_class(afterfx.AfterFXScript)
    ProductTask.register_work_file_class(photoshop.PhotoshopDocument)
    ProductTask.register_work_file_class(krita.KritaDocument)


class Productions(Tasks):

    ICON = 'supa_prod'
    _project = flow.Parent()

    add_production = flow.Child(AddTask)

    def available_task_types(self):
        from smks_studio.flow.supa_nexus.project.production import Production

        return {
            Production.TYPE: Production,
        }

    def available_user_names(self):
        return self._project.users.mapped_names()

    def get_user(self, name):
        return self._project.users.get_mapped(name)


class NexusProject(SmksProject):
    welcome = flow.Computed().ui(editor='label').ui(label="")
    productions = flow.Child(Productions).ui(expanded=True)

    def __init__(self, parent, name):
        super(NexusProject, self).__init__(parent, name)
        register_work_files()

    def compute_child_value(self, child_value):
        if child_value is self.welcome:
            current_user = self.root().session().cmds.Flow.current_user()
            self.welcome.set("<h3>Welcome %s</h3>" % current_user["name"])
        else:
            super(NexusProject, self).compute_child_value(child_value)

