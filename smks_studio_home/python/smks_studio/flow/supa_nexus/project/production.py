import os

from kabaret import flow

from smks_studio.flow.common.task.tasks import TasksGroupTask
from smks_studio.flow.common.user import Team

from smks_studio.flow.supa_nexus.dpa.task.tasks import Tasks


class Production(TasksGroupTask):
    TYPE = 'Production'

    head = flow.Computed().ui(editor='label', label="")
    workspace_path = flow.Param(None)
    team = flow.Child(Team)

    with flow.group('planning'):
        start = flow.Param(0, flow.values.IntValue).ui(editor='date')
        duration = flow.Computed().ui(label="Duration (in days)")

    tasks = flow.Child(Tasks).ui(expanded=True)

    def __init__(self, parent, name):
        super(Production, self).__init__(parent, name)
        if not self.workspace_path.get():
            self.workspace_path.set(os.path.join(self.root().project().path(), self.name()))

    def path(self):
        return self.workspace_path.get()

    def path_basename(self):
        return os.path.dirname(self.workspace_path.get())

    def get_team(self):
        return self.team

    @classmethod
    def available_work_file_types(cls):
        return dict()

    def available_users(self):
        return dict(
            (name, self.team.get_mapped(name).get()) for name in self.team.mapped_names()
        )

    def available_task_types(self):
        from smks_studio.flow.supa_nexus.dpa.task.tasks import TasksGroupTask

        return {
            TasksGroupTask.TYPE: TasksGroupTask,
        }

    def path(self):
        return self.workspace_path.get()


class ProductionObject(object):
    """
    Should be coupled with a flow.Object which is under a Production
    """

    def __init__(self):
        self._production_root = None

    def production(self):

        if self._production_root:
            return self._production_root
        parent = self._mng.parent
        while parent:
            if isinstance(parent, Production):
                self._production_root = parent
                return self._production_root
            elif isinstance(parent, ProductionObject):
                self._production_root = parent.production()
                return self._production_root
            parent = parent._mng.parent
        raise RuntimeError("No production root found !")
