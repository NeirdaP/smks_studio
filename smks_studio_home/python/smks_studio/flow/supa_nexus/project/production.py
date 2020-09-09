import os

from kabaret import flow

from smks_studio.flow.common.task.tasks import TasksGroupTask
from smks_studio.flow.common.user import Team

from smks_studio.flow.supa_nexus.dpa.task.tasks import Tasks


class Production(TasksGroupTask):
    TYPE = 'Production'

    head = flow.Computed().ui(editor='label', label="")
    team = flow.Child(Team)
    tasks = flow.Child(Tasks).ui(expanded=True, columns_width=(20, 20, 10, 20), default_height=400, auto_fit=False)

    def __init__(self, parent, name):
        super(Production, self).__init__(parent, name)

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
