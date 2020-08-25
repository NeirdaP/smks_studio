import getpass

from kabaret import flow

from smks_kabaret.utils import copy_child

from ..dpa.user.team import Users, Groups
from ..dpa.task.tasks import TasksGroup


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


class NexusProject(flow.Object):
    welcome = flow.SessionParam("<h3>Welcome</h3>").ui(editor='label').ui(label="")
    users = flow.Child(Users).ui(hidden=True)
    groups = flow.Child(Groups).ui(hidden=True)
    productions = flow.Child(Productions).ui(expanded=True)

    go_to_current_user = flow.Child(GoToCurrentUser).ui(label="Go To Your User Space")

    def __init__(self, parent, name):
        super(NexusProject, self).__init__(parent, name)
        self.current_user = None
        current_user = getpass.getuser()
        if self.users.has_mapped_name(current_user):
            self.set_user(self.users.get_mapped(current_user))
        else:
            self.set_user(self.users.add(current_user))

    def set_user(self, user):
        self.current_user = user
        self.welcome.set("<h3>Welcome %s</h3>" % self.current_user.name())

