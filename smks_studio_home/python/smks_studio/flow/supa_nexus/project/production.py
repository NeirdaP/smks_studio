import os

from kabaret import flow

from ..dpa.task.tasks import TasksGroupTask
from ..dpa.user.team import Team, WithTeam

from ..task.tasks import Tasks

from smks_studio.flow.common.action.environment.manager import EnvironmentManager
from smks_studio.flow.common.action.environment import (  # register predefined env
    afterfx_env, nuke_env, maya_env
)


class Production(TasksGroupTask, WithTeam):
    TYPE = 'Production'

    head = flow.Computed().ui(editor='label', label="")
    workspace_path = flow.Param(None)
    team = flow.Child(Team).ui(expanded=True)

    with flow.group('planning'):
        start = flow.Param(0, flow.values.IntValue).ui(editor='date')
        duration = flow.Computed().ui(label="Duration (in days)")

    tasks = flow.Child(Tasks).ui(expanded=True)
    add_task = TasksGroupTask.add_task

    with flow.group('system'):
        environments = flow.Child(EnvironmentManager).ui(label='Env. Managing')

    with flow.group('other'):
        local_store = flow.SessionParam(None).ui(hidden=True)

    def __init__(self, parent, name):
        super(Production, self).__init__(parent, name)
        if not self.workspace_path.get():
            self.workspace_path.set('P:/KABARET_NEXUS/' + self.name())
        if not self.local_store.get():
            self.local_store.set(os.path.join(os.path.expanduser("~"), "K_Nexus", self.name() + "Work"))

    def _get_team(self):
        return self.team

    @classmethod
    def available_work_file_types(cls):
        from ..file import File
        from ..file.maya import MayaScene

        return {
            File.TYPE: File,
            MayaScene.TYPE: MayaScene
        }

    def available_users(self):
        return dict(
            (name, self.team.get_mapped(name).get()) for name in self.team.mapped_names()
        )

    def available_task_types(self):
        from ..task.tasks import TasksGroupTask

        return {
            TasksGroupTask.TYPE: TasksGroupTask,
        }

    def path(self):
        return self.workspace_path.get()

    def local_path(self):
        return self.local_store.get()

    def get_environment(self, env_name):
        return self.environments.get_environment(env_name)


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
