import getpass

from kabaret import flow

from smks_kabaret.utils import copy_child

from smks_studio.flow.common.project import SmksProject

from smks_studio.flow.common.user import Team
from smks_studio.flow.common.task.tasks import TasksGroup


class GoToCurrentUser(flow.Action):

    _project = flow.Parent()

    def needs_dialog(self):
        return None

    def run(self, button):
        return self.get_result(goto=self._project.current_user.oid())


class Productions(TasksGroup):

    ICON = 'supa_prod'

    _project = flow.Parent()

    tasks = copy_child(TasksGroup.tasks).ui(expanded=True, label='')
    add_task = flow.Child(TasksGroup.add_task.related_type).ui(label='Add Production')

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

    go_to_current_user = flow.Child(GoToCurrentUser).ui(label="Go To Your User Space")

    def compute_child_value(self, child_value):
        if child_value is self.welcome:
            current_user = self.root().session().cmds.Flow.current_user()
            self.welcome.set("<h3>Welcome %s</h3>" % current_user["name"])
        else:
            super(NexusProject, self).compute_child_value(child_value)

