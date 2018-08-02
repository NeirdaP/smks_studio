
import getpass
import os
import json

from kabaret import flow

from . import utils


class UserCards(flow.Map):

    user = flow.Parent()


class UserGroupValue(flow.values.ChoiceValue):

    CHOICES = ['Dev', 'Lead', 'Prod', 'Manager', 'Other']

    @classmethod
    def default(cls):
        return cls.CHOICES[-1]

class User(flow.Object):

    # NB: we can't use anything else than 0 as the default to voting_points or going back to
    # the default value will remove the entry in db and decr will fuck up :/
    voting_points = flow.IntParam(0).ui(editable=False)
    cards = flow.Child(UserCards)

    with flow.group('Config'):
        group = flow.Param(UserGroupValue.default(), UserGroupValue)
        active = flow.Param(True).ui(editor='bool')
        email = flow.Param()

    def to_dict(self):
        return dict(
            voting_points=self.voting_points.get(),
            group=self.group.get(),
            active=self.active.get(),
            email=self.email.get()
        )

class AddUserAction(flow.Action):

    _team = flow.Parent()

    login = flow.Param()
    group = flow.Param(UserGroupValue.default(), UserGroupValue)
    email = flow.Param()

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Create User']

    def run(self, button):
        login = self.login.get().strip()
        if self._team.has_mapped_name(login):
            self.message.set(
                '<font color=red>User %r already exists !</font>'%(login,)
            )
            return self.get_result(close=False)

        user = self._team.add(login)

        group = self.group.get()
        user.group.set(group)

        email = self.email.get().strip() or '%s@supamonks.com'%(login,)
        user.email.set(email)
        self._team.touch()

class Team(flow.Map):

    ICON = ('icons.gui', 'team')

    add_user = flow.Child(AddUserAction)

    def mapped_type(cls):
        return User

    def columns(self):
        return ['Login', 'Group', 'Active', 'EMail', 'Voting Points Left']

    def _fill_row_cells(self, row, item):
        row.update(dict(
            Login=item.name(),
            Group=item.group.get(),
            Active='',
            EMail=item.email.get(),
        ))
        row['Voting Points Left'] = str(item.voting_points.get())

    def _fill_row_style(self, style, item, row):
        group = item.group.get()
        icon = {
            'Lead': 'user-lead',
            'Dev': 'user-md-symbol',
            'Prod': 'user-admin',
            'Manager': 'user-admin',
        }.get(group, 'user')

        active_icon = not item.active.get() and 'check-box-empty' or 'check'

        style['icon'] = ('icons.gui', icon)
        style['Active_icon'] = ('icons.gui', active_icon)

    def to_dict(self):
        users = {}
        for user in self.mapped_items():
            users[user.name()] = user.to_dict()
        return users

class DistributeVotingPointsAction(flow.Action):

    _team = flow.Parent()

    nb_points_per_user = flow.IntParam(10)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        return ['Distribute']

    def run(self, button):
        self._team.do_distribute_voting_points(self.nb_points_per_user.get())

class SetVotingPointsAction(flow.Action):

    _team = flow.Parent()

    nb_point_to_set = flow.IntParam(10)

    def needs_dialog(self):
        return True

    def get_buttons(self):
        self.message.set(
            'This will RESET the number of available voting points for EVERYBODY.\n'
            'Confirm ?'
        )
        return ['Set Points for Everybody']

    def run(self, button):
        self._team.do_set_voting_points_for_all(self.nb_point_to_set.get())

class TeamGroup(flow.Object):

    ICON = ('icons.gui', 'folder-closed-black-shape')

    distribute_voting_points = flow.Child(DistributeVotingPointsAction)
    set_voting_points_for_all = flow.Child(SetVotingPointsAction)

    users = flow.Child(Team)

    def to_dict(self):
        return dict(users=self.users.to_dict())

    def get_current_user_login(self, allow_foreign=False):
        login = getpass.getuser()
        if not self.users.has_mapped_name(login):
            if allow_foreign:
                return '!'+login
            else:
                raise Exception('!!! CURRENT USER (%r) IS NOT IN THE TEAM !!!' % (login,))

        if not allow_foreign:
            user = self.users.get_mapped(login)
            if not user.active.get():
                raise Exception('!!! USER %r IS DESACTIVATED !!!' % (login,))

        return login

    def get_current_user(self):
        login = self.get_current_user_login()
        return self.users.get_mapped(login)

    def get_current_user_voting_points(self):
        return self.get_current_user().voting_points.get()

    def consume_current_user_voting_point(self):
        user = self.get_current_user()
        if user.voting_points.get() > 0:
            user.voting_points.decr()
            return True
        else:
            return False

    def do_distribute_voting_points(self, nb_points_per_user):
        for user in self.users.mapped_items():
            user.voting_points.incr(nb_points_per_user)
            user.touch()

    def do_set_voting_points_for_all(self, nb_points_to_set):
        for user in self.users.mapped_items():
            user.voting_points.set(nb_points_to_set)
            user.touch()

    def current_user_can_edit_weight(self):
        user = self.get_current_user()
        return user.group.get() in ('Dev',)

    def current_user_can_edit_epic(self):
        user = self.get_current_user()
        return user.group.get() in ('Dev', 'Manager')

    def current_user_can_edit_status(self):
        user = self.get_current_user()
        return user.group.get() in ('Dev', 'Manager')

    def get_emails(self, logins, skip_unknown=False):
        emails = []
        for login in logins:
            try:
                user = self.users.get_mapped(login)
            except:
                if skip_unknown:
                    continue
                else:
                    raise
            emails.append(user.email.get())

        return sorted(set(emails))


class ExportTeamAction(utils.ExportAction):

    def _get_export_type(self):
        return 'Team'

    def _get_team(self):
        return self.root().project().admin.team

    def _get_data_to_save(self):
        team = self._get_team()
        team_dict = team.to_dict()
        return team_dict

# class ExportTeamAction(flow.Action):
#
#     filename = flow.Param().ui(editor='file_save')
#     overwrite = flow.BoolParam()
#
#     def needs_dialog(self):
#         return True
#
#     def get_buttons(self):
#         self.overwrite.set(False)
#         self.message.set('Enter the file to save.')
#         return ['Save JSON file']
#
#     def _get_team(self):
#         return self.root().project().admin.team
#
#     def run(self, button):
#         team = self._get_team()
#         team_dict = team.to_dict()
#
#         filename = self.filename.get()
#         if not filename.endswith('.json'):
#             filename += '.json'
#
#         today = datetime.date.today().strftime('%Y%m%d')
#         filename = filename.replace('$today', today)
#
#         if not self.overwrite.get() and os.path.exists(filename):
#             self.message.set('<font color=red>File %r Exists !!!</font>'%(filename,))
#             return self.get_result(close=False)
#         else:
#             dir = os.path.dirname(filename)
#             if not os.path.isdir(dir):
#                 os.makedirs(dir)
#
#         with open(filename, 'w') as fh:
#             json.dump(team_dict, fh)
#
#         print "Team Export Done: ", filename
