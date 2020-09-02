from kabaret import flow
from ..user import User

from smks_kabaret.values.map import MapOfRefs


class AddMemberConnectAction(flow.ConnectAction):
    _team = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects
                            if isinstance(o, (User.ref_type(), User)) and not o.oid().startswith(self._team.oid())]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add %s to %s' % (', '.join(labels), self._team._parent.name())

    def run(self, objects, urls):
        for o in objects:
            user = None
            if not o.oid().startswith(self._team.oid()):
                if isinstance(o, User.ref_type()) or isinstance(o, User):
                    user = o
                if user:
                    self._team.add_user(user)
        self._team.touch()


class RemoveMemberConnectAction(flow.ConnectAction):
    _team = flow.Parent()

    def accept_label(self, objects, urls):
        removable_objects = [o for o in objects if isinstance(o, User) and self._team.has_user(o)]
        if not removable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in removable_objects]
        return 'Remove %s from %s' % (', '.join(labels), self._team._parent.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(o, User) and self._team.has_user(o):
                self._team.remove_user(o)
        self._team.touch()


class AddTeamConnectAction(flow.ConnectAction):
    _team = flow.Parent()

    def accept_label(self, objects, urls):
        dropable_objects = [o for o in objects if isinstance(o, Team)]
        if not dropable_objects:
            return None
        labels = [o.name().rsplit('_', 1)[0] for o in dropable_objects]
        return 'Add all users from %s to %s' % (', '.join(labels), self._team._parent.name())

    def run(self, objects, urls):
        for o in objects:
            if isinstance(object, Team):
                self._team.add_team(o)
        self._team.touch()


class TeamMemberChoices(flow.values.MultiChoiceValue):

    _parent_task = flow.Parent(5)

    def __init__(self, name, parent):
        super(TeamMemberChoices, self).__init__(name, parent)
        self.users = []

    def choices(self):
        if not self.users:
            self.users = self._parent_task.available_user_names()
        return self.users

    def get_users(self):
        return [self._parent_task.get_user(user_name) for user_name in self.get()]


class AddTeamMember(flow.Action):

    _team = flow.Parent()

    CANCEL, OK = "Cancel", "Add"

    new_members = flow.Param([], TeamMemberChoices)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        if self.new_members.choices():
            self.message.set("Add a member:")
            return [self.CANCEL, self.OK]
        else:
            self.message.set("There is no member to add")
            return [self.CANCEL]

    def run(self, button):
        if button == self.OK:
            if self.new_members.get():
                self._team.add_users(self.new_members.get_users())
                self._team.touch()
            else:
                self.message.set("<font color='red'>Please choose a user</font>")
                self.get_result(close=False)
        return self.get_result()


class Users(flow.Map):

    @classmethod
    def mapped_type(cls):
        return User


class Team(MapOfRefs):
    _parent = flow.Parent()
    add_team_member = flow.Child(AddTeamMember)

    _add_member = flow.Child(AddMemberConnectAction)
    _remove_member = flow.Child(RemoveMemberConnectAction)
    _add_team = flow.Child(AddTeamConnectAction)

    @classmethod
    def ref_target_type(cls):
        return User

    def add_user(self, user):
        if isinstance(user, User.ref_type()):
            user = user.get()
        elif isinstance(user, User):
            user = user
        user_ref = self.add(user.name())
        user_ref.set(user)

    def add_users(self, users):
        for user in users:
            self.add_user(user)

    def remove_user(self, user):
        if isinstance(user, User.ref_type()):
            user = user.get()
        elif isinstance(user, User):
            user = user
        user_ref = self.get_mapped(user.name())
        user_ref.user.set(None)
        self.remove(user.name())

    def add_team(self, team):
        raise NotImplementedError


class Groups(flow.Map):

    @classmethod
    def mapped_type(cls):
        return Team


class WithTeam(object):

    team = flow.Child(Team)

    def _get_team(self):
        raise NotImplementedError()

    def available_user_names(self):
        return self._get_team().mapped_names()

    def get_user(self, name):
        return self._get_team().get_mapped(name)
